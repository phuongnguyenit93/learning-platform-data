# Identity Provider

## 1. What Is an Identity Provider?

An **Identity Provider — IdP** is the party that provides identity information in an identity federation relationship. In a federated sign-in flow, the IdP authenticates the user or relies on a still-valid authentication session, and then issues evidence so the receiving application knows who the user is along with the attributes permitted to be shared.

For example, an employee signs in to the company's identity system and then opens an expense management application. The application does not need to receive the employee's corporate password. Instead, it receives and verifies evidence issued by a trusted IdP, links that identity to the application's usage context, and creates its own session.

An IdP is an architectural role, not necessarily a single server. One platform may simultaneously provide multiple roles; conversely, authentication, directory, policy management, and evidence issuance may reside across multiple coordinating components.

In IAM, an IdP helps centralize controls such as sign-in policies, MFA, and trust relationship management. However, the application still must verify the evidence properly and enforce its own access permissions.

## 2. Components to Distinguish

| Component | Primary Responsibility | Relationship to the IdP |
|---|---|---|
| Identity source or directory | Stores accounts, attributes, groups, or identity state | May supply data to the IdP |
| IdP | Authenticates and provides identity evidence in federation | The issuer trusted by receiving parties per configuration |
| Service Provider — SP | Provides services and consumes federated authentication results | Terminology commonly used in SAML |
| Relying Party — RP | Relies on information from the identity provider | In OIDC, the client application consuming authentication results |
| Authorization Server | Issues tokens for access authorization under OAuth | May share a platform with the IdP, but is a distinct role |
| Resource Server | Receives requests to access protected resources, typically an API | Verifies access tokens per the deployed model |

A directory does not automatically become an IdP merely because it holds a list of users. Authentication, evidence issuance and reception mechanisms, and an appropriate trust relationship are required.

Similarly, an application with a local sign-in page does not automatically become an IdP for other applications. It acts as an IdP only when it actually provides federated identity capabilities and has receiving parties configured to trust it.

### An IdP Is Not Necessarily the Origin of Every Identity

An IdP may authenticate against an internal directory, an account database, or an upstream IdP. In an identity broker model, an intermediary party receives identities from multiple organizations and then supplies information to downstream applications.

In that case, it is necessary to know who performed the initial authentication, where attributes originated, and which policies were applied. Passing through a broker does not automatically give every identity source the same trustworthiness or the same authentication assurance level.

## 3. Trust Relationships Matter More Than Being Able to Read a Token

Federation allows an application to rely on another party to know an identity. This is a delegation of part of the authentication responsibility across a trust boundary.

The application must know in advance information such as:

- Which issuers are accepted.
- Which identifier the application is registered with and which callback address receives responses.
- Which keys or metadata are used to verify evidence.
- Which time, transaction, and recipient conditions must be verified.
- Which attributes are permitted to be used and for what purpose.

In OIDC, the identity-providing party is commonly called the **OpenID Provider — OP**. In SAML, the IdP and SP exchange information based on their respective identifiers, endpoints, and trust configurations. Terminology differs, but the general principle is that the receiving party must verify the right source and the right context.

Acceptance can be separated into three questions:

| Question | Verification Example |
|---|---|
| Who issued this evidence? | Verify signature and match against configured issuer |
| Is the evidence intended for this application and transaction? | Verify audience, receiving destination, and binding to the request per protocol |
| Is the evidence still valid and sufficient for the intended use? | Verify timestamps, replay protection, and relevant authentication requirements |

A token that can be decoded or is well-formed does not answer those three questions. A valid signature is also insufficient if the application accepts the wrong issuer or a token issued for another application.

Metadata and public keys must come from a configured trusted source. Do not take an arbitrary key URL from data sent by an untrusted party and treat any signature verified against it as valid.

## 4. What Does an IdP Do During a Sign-In?

The following flow illustrates a web application using the OIDC Authorization Code Flow. This is a conceptual sequence; implementation requires using an appropriate protocol library and verifying all flow conditions.

```mermaid
sequenceDiagram
    participant U as User and Browser
    participant A as Application RP
    participant I as IdP / OpenID Provider
    U->>A: Open page requiring sign-in
    A->>A: Create sign-in transaction and correlation data
    A-->>U: Redirect to IdP sign-in endpoint
    U->>I: Send authentication request via browser
    I->>I: Check session, policy, and MFA if needed
    I-->>U: Redirect to registered redirect URI with authorization code
    U->>A: Send code and response parameters
    A->>I: Exchange code per client configuration and PKCE
    I-->>A: Return ID token and related tokens for valid request
    A->>A: Verify result, map identity, and create application session
    A-->>U: Allow continued use according to application permissions
```

Points to understand:

1. The application initiates a sign-in transaction and stores data needed to match the response. It must not accept a detached result and treat it as the result of the current sign-in.
2. The user enters authentication credentials at the party responsible for authentication, typically the IdP in this flow. The RP application does not need to receive the IdP password.
3. If the IdP session qualifies, the IdP may not require re-entering the password. If policy or the application's request demands it, the IdP may require fresh or stepped-up authentication.
4. The authorization code is exchanged according to the client's mechanism. Confidential clients must protect credentials if used; public clients must not treat a secret embedded in the application as confidential.
5. The application verifies the ID token and transaction result before creating a local session. Relevant controls include issuer, audience, signature, timestamps, and flow bindings such as state, nonce, and PKCE according to how they are used.
6. After authentication, the application still decides what the user is permitted to view or perform.

State, nonce, and PKCE serve different purposes in protecting the transaction; do not use one field and assume it replaces all other checks. Implementation details belong to the protocol contract and the library in use, and should not be inferred simply by decoding a JWT.

With SAML, the IdP can provide assertions and authentication responses to the SP according to the deployed binding and configuration. The SP verifies the signature, issuer, intended recipient, conditions, and appropriate transaction binding before creating a session. OIDC token handling rules must not be applied verbatim to SAML.

## 5. What Information Does an IdP Issue?

Identity evidence can contain a subject identifier and shared attributes. In OIDC, this information is typically represented as **claims** in an ID token or via mechanisms allowed by the protocol. In SAML, an assertion may contain subject, authentication, and corresponding attribute information.

Common groups of information include:

| Group | Example | Notes on Use |
|---|---|---|
| Issuer | Issuer or IdP identifier | Must be matched against the configured trust relationship |
| Subject | Subject identifier | Meaningful only within the relevant scope and identifier contract |
| Audience | Audience | Do not use evidence intended for another party |
| Time conditions | Issuance time, expiration time, or authentication time | Each timestamp has a distinct meaning |
| Profile attributes | Name, email, department | Can change; not assumed to be immutable identifiers |
| Authentication context | Method or assurance level per agreement | Requires proper understanding of the issuer's semantics and policies |
| Policy attributes | Groups or roles permitted to be shared | Not automatically synonymous with administrative rights in every application |

Received information is only trustworthy within the bounds of the agreed source and process. Having an email in a token does not automatically prove the user underwent high-assurance identity proofing. Account authentication, email address verification, and real-world identity proofing are different concepts.

### Signatures and Encryption Have Different Purposes

A signature supports verifying integrity and issuing source against a trusted key. It does not make the content secret. A signed but unencrypted JWT ID token can have a readable payload.

Send only necessary attributes to the recipient, protect transport and storage appropriately, and avoid putting intact tokens into URLs or uncontrolled logs. When message-level encryption is used, all other validity conditions must still be verified.

### ID Tokens Differ from Access Tokens

An ID token serves the client in learning the result of user authentication. An access token serves resource access according to the authorization model and the conditions accepted by the resource server.

Do not send an ID token as a bearer token to an API just because it has a signature and a username. An API needs the type of evidence designed for it, with the right issuer, audience, and relevant permissions or access conditions.

OAuth provides an access authorization mechanism; receiving an access token alone does not constitute a sign-in protocol for an application. OIDC adds an identity layer on top of OAuth for authentication purposes.

## 6. Mapping External Identities into the Application

After verifying the evidence, the application must know which internal object the federated identity corresponds to. This is where mistakes can lead to accessing the wrong account or the wrong organization.

In OIDC, applications typically use the **issuer and subject** pair, namely `iss` and `sub`, to distinguish external identities. A single `sub` is not unique across all issuers. How subjects are assigned can also cause the same user to have different subjects across different clients or contexts.

Illustrative internal mapping example:

```yaml
internalUserId: user-842
externalIdentity:
  issuer: "https://login.example.org/workforce"
  subject: "subject-6f23c1"
organizationId: organization-a
accountState: ACTIVE
```

This is a data example, not a required product configuration or schema. The application uses issuer and subject only after verifying the evidence. The internal organization or tenant must also be determined according to trust configuration and policy, rather than taken solely from a browser parameter.

### Do Not Use Email to Automatically Merge Every Account

Email addresses can change, be reassigned, or have different semantics across identity sources. Two issuers sending the same email does not mean the two accounts carry the same trust level or represent the same subject under application policy.

If an existing account needs to be linked to an identity from a new IdP, there must be a process proving control and proper authority. Do not automatically merge into a privileged account merely because email strings match.

In SAML, federated identification can rely on NameID or attributes as agreed. Do not assume every NameID is immutable or usable as a global identifier. The integration contract must define scope, stability, and how identifier changes or reuse are handled.

### Federation Does Not Automatically Provide the Full Account Lifecycle

An application may create a profile upon first sign-in, often called just-in-time provisioning, or receive accounts and attributes through a separate provisioning workflow. Mechanisms like SCIM can support lifecycle management, but have a different scope than sign-in evidence.

Allowing an issuer to authenticate users does not mean everyone belonging to that issuer gets an account created and receives broad default permissions. Entry conditions, organization, status, and initial permissions must be controlled.

## 7. Boundary Between Centralized Authentication and Authorization

An IdP may issue groups, roles, or attributes for the application to use as inputs. The application remains responsible for deciding what that information means for its own resources.

For example, the `finance-employees` group can help identify finance staff. It does not automatically mean permission to approve payments, read all HR records, or administer production.

An application must define:

- Which claims are accepted from which issuers.
- Which internal roles a claim maps to.
- Which resource or tenant scopes are permitted.
- Additional conditions such as account status, duration, or separation of duties.
- How updates and revocations occur when attributes or trust relationships change.

For multi-tenant applications, accepting the signature of an identity platform is not enough to accept every organization using that platform. The right issuer, tenant, and permitted customer relationship must be checked according to the integration model.

Do not trust an `admin` role from any IdP and map it directly to system-wide administration. The trust scope for attributes must be designed separately from accepting the identity.

## 8. What Limitations Do MFA, SSO, and Sessions Have?

### Authentication Level Must Meet Application Requirements

An IdP may enforce MFA, risk-based sign-in controls, or other authentication methods. However, "signing in via an IdP" does not automatically prove the user used MFA, just re-authenticated, or used a phishing-resistant method.

Sensitive applications need clear requirements and must check results according to semantics agreed upon with the IdP. Authentication context or methods can be conveyed through appropriate protocol fields, but merely reading a field name or a generic label is not enough.

Token issuance time must be distinguished from when the user actually authenticated. A new token can be issued from an existing IdP session; do not treat it as proof that the user just re-entered credentials.

### IdP Sessions and Application Sessions Are Independent

Upon successful sign-in, the browser may hold a session at the IdP and another session at the application. SSO leverages the IdP session to reduce how often users must re-authenticate when entering federated applications.

```text
Session at IdP
  -> supports sign-in to application A
       -> A's own session
  -> supports sign-in to application B
       -> B's own session
```

Expiring session A does not necessarily expire session B. Signing out locally from A does not necessarily terminate the IdP session. When returning to A, a still-valid IdP session may allow creating a new session A.

Single Logout, when supported and integrated, must be designed alongside error handling and practical limitations. Do not assume a sign-out button revokes every token, every session, and every credential across all systems.

### Disabling an Identity Does Not Automatically Revoke All Access Immediately

Blocking sign-in at the IdP usually helps prevent new sign-ins under that relationship. Local application sessions or already-issued tokens may remain valid depending on the architecture.

Offboarding and incident response workflows need to coordinate account status, session or token revocation where supported, deprovisioning at the application, and reconciliation of remaining permissions. Do not rely solely on a "disabled" flag at the IdP to claim all systems have blocked access.

## 9. Key Management and IdP Operations

The IdP's signing key is a sensitive asset because receiving parties rely on it to verify evidence. Private keys must be protected; public keys can be distributed to verifying parties through appropriate trust mechanisms.

In OIDC, JWKS can provide a set of public keys. Seeing an unknown `kid` is not a reason to trust an arbitrary key. The application needs to look up keys from the configured source, control reloading, and reject if valid verification fails.

During key rotation, parties must coordinate so valid, unexpired evidence is processed as planned while preventing acceptance of out-of-policy keys. When a key is compromised, incident response may require emergency trust removal and handling of related evidence or sessions; this differs from routine key rotation.

Operational areas requiring management include:

| Scope | Risk If Controls Are Lacking |
|---|---|
| IdP administrative accounts | An attacker gaining control can alter policies or trust relationships |
| Client registration and redirect URIs | Sign-in responses can go to the wrong application or wrong destination |
| Attribute mapping changes | Users can receive the wrong roles or wrong tenant |
| Key and metadata management | Valid sign-ins rejected or improper evidence accepted |
| Account status synchronization | Departed personnel may retain access |
| Auditing and monitoring | Difficult to detect configuration changes, anomalous sign-ins, or integration errors |

An IdP can be a critical focal point for both security and availability. Tested fallback and recovery plans are necessary. When an IdP fails, existing application sessions may continue depending on policy, but new sign-ins or actions requiring step-up authentication may fail.

Do not handle incidents by disabling signature checks, accepting any issuer, or creating uncontrolled administrative sign-in paths. If an organization has an emergency access mechanism, that mechanism needs its own scope, owner, controls, and usage evidence.

## 10. Example: Employee Accessing an Expense Management Application

Company A has an IdP for employees and an expense management application acting as an RP. Lan opens the application to view her reimbursement requests.

1. The RP redirects Lan's browser to the right configured IdP within a correlated sign-in transaction.
2. The IdP checks account status and appropriate authentication requirements. If necessary, Lan completes MFA at the IdP.
3. The RP receives the result via the registered flow, completes the exchange, and verifies the evidence.
4. The RP maps the verified issuer and subject to Lan's internal profile.
5. The RP creates an application session, but default permissions allow Lan only to view records within her permitted scope.
6. To approve others' requests, the RP requires a dedicated business role and authorization conditions; successful sign-in is not enough.
7. If Lan transfers departments, application permissions are updated per lifecycle workflows. If Lan leaves the company, both the IdP and related sessions and accounts at the application must be handled.

If an account from company B's IdP has a display email matching Lan's, the RP must not merge the two accounts based solely on the email string. It must follow the trust relationship and identity linking workflow.

If the RP receives a valid token intended for another application, it must still refuse to use that token to establish a session for the expense management application. A "valid signature" check does not replace audience and transaction context checks.

## 11. Common Misconceptions

| Misconception | Accurate Understanding |
|---|---|
| The IdP stores all user data | The IdP may use multiple sources; it is not necessarily the origin of every attribute |
| Sharing an IdP means sharing passwords across applications | Federated applications can rely on evidence without receiving the IdP password |
| Having a signature means all content can be trusted | Requires the right source, recipient, conditions, and attribute semantics |
| Matching emails mean the same account | Requires federated identifiers and a secure account-linking process |
| Signing in via IdP equals having permission | Authorization still must be enforced at the proper resources and scopes |
| Having SSO means signing out or disabling in one place ends all sessions | Sessions and tokens have separate lifecycles, requiring coordinated mechanisms |
| OAuth and OIDC share the same sign-in purpose | OAuth serves authorization; OIDC adds an identity layer for authentication |
| An ID token works for any API | APIs require token types matching their protection model and audience |

## 12. Self-Check

1. In what responsibilities does a directory differ from an IdP?
2. Why must an application still check the audience when a token signature is valid?
3. Why must issuer and subject be evaluated together when mapping OIDC accounts?
4. How can a still-valid IdP session affect signing back in after a local sign-out?
5. Why is blocking an account at the IdP insufficient to confirm deprovisioning across all applications?
6. In the expense management example, which party decides whose reimbursement requests Lan is allowed to approve?
