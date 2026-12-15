# Service Provider

## 1. Who Is the Service Provider in Federation?

In federated identity management, a **Service Provider (SP)** is the party that provides the application or service a user wants to access, while relying on authentication information issued by a trusted **Identity Provider (IdP)**.

For example, the company's expense management portal is an SP. Employees sign in at the company's IdP and then return to the expense portal. The portal does not need to directly verify the employee's password in that federated transaction; it verifies the message from the IdP, identifies the corresponding account, and applies its own access policies.

In the SAML Web SSO model, IdP and SP are two protocol roles; the SP consumes assertions to support resource access according to its policies. [OASIS — SAML Technical Overview](https://docs.oasis-open.org/security/saml/Post2.0/sstc-saml-tech-overview-2.0.html).

The key point to remember is that the SP **delegates part of authentication, without abandoning its responsibility to protect the application**. The SP must still validate inputs, manage sessions, link the right identity, and enforce permissions on every business action.

"Service Provider" in this article is a role in federation. It is not necessarily an Internet service provider, cloud provider, or external company. An internal application can also be an SP.

## 2. Division of Responsibility Among IdP, SP, and Browser

| Component | Primary Responsibility in the Federated Sign-In Example |
|---|---|
| User | Initiates access and completes required authentication steps |
| Browser | Handles redirects and carries messages and cookies per the protocol |
| IdP | Authenticates the user per IdP policy and issues results for the appropriate recipient |
| SP | Verifies results, links to an application identity, creates sessions, and enforces access control |
| Access governance source | Determines which accounts, roles, or permissions are allowed to exist per governance processes |

The browser is a message transport medium, not a source of authority. A payload appearing at a sign-in endpoint does not prove that payload is valid.

The IdP typically knows how the user was authenticated. The SP understands the application's resources and business operations. For instance, the IdP can confirm Lan is a company employee; the expense application is the place that decides whether Lan is allowed to create requests, view reports, or approve reimbursements.

### SP and Relying Party

In OpenID Connect, the application side consuming authentication results is called the **Relying Party (RP)**, which is also an OpenID Connect Client. The ID Token contains information about the authentication result; the RP must process and validate the token according to the flow used. [OpenID Connect Core — Authentication](https://openid.net/specs/openid-connect-core-1_0.html#Authentication).

One can use "the application party relying on an IdP" to understand the role relationship, but SAML SP and OIDC RP configurations should not be treated as the same format or the same protocol.

| Context | Party Issuing Authentication Result | Application Party Consuming Result |
|---|---|---|
| SAML Web SSO | Identity Provider | Service Provider |
| OpenID Connect | OpenID Provider | Relying Party/Client |

An API receiving access tokens to protect resources also serves the resource server role. An ID Token used for an RP's sign-in result should not by default be used as an access token for an API. An application can perform multiple roles, but each message type must be processed for its proper purpose.

## 3. The SP's Trust Relationship Must Be Established in Advance

Federation is not "whoever sends user information, the SP trusts them." The SP needs a configuration specifying which IdP is trusted and within what scope.

Items needing agreement typically include:

- Identifiers of the IdP and the application.
- Endpoints used for exchange steps.
- Keys or mechanisms for verifying messages from the IdP.
- Supported protocol, profile, and protection options.
- User identifiers along with the semantics of sent attributes.
- Which organizations, tenants, or user groups are permitted to participate.
- Requirements for authentication, timing, and session management.
- Procedures for key updates, configuration changes, and incident handling.

### Identifiers Are Not Endpoints

In SAML, an entity ID identifies an entity, whereas the Assertion Consumer Service (ACS) is where the SP receives messages per configuration. Both values may look like URLs, which does not mean they are interchangeable.

In OIDC, issuer, client ID, and redirect URI also have distinct roles. "Sign-in address" should not be used as a catch-all name for every configuration field.

Getting a single value wrong can cause the application to accept results intended for another system, fail to correlate transactions, or link the wrong organization.

### Keys Must Be Bound to a Trusted IdP

A message carrying a public key does not mean that key is authorized to represent the IdP. If the SP trusts any key appearing inside a payload, a sender can generate their own key and self-sign the message.

Verification material must be obtained through an established trust mechanism. Metadata or trust relationship configurations must also be protected, origin-verified, and change-managed.

HTTPS protects the connection within its scope, but does not replace checking message contents, the issuing party, and the intended recipient.

## 4. SP-Initiated SSO Flow from the Application's Perspective

An SP-initiated SAML flow can be understood conceptually:

```text
1. User opens a resource at the SP.
2. SP lacks a suitable session and initiates a sign-in request.
3. Browser redirects the user to the configured IdP.
4. IdP authenticates or uses an IdP session still meeting requirements.
5. Result is delivered to the SP's receiving endpoint.
6. SP verifies the message and correlates the transaction.
7. SP links the account, applies policy, and creates an application session.
8. User proceeds to the permitted resource.
```

Exact message transport depends on the profile and binding. This description is a conceptual flow, not a guide to implementing the protocol from scratch.

### The SP Must Maintain Transaction Context

Context may include the expected IdP, pending transaction, authentication requirements, and post-login destination. Returned values must be verified according to protocol rules, rather than merely decoded to read a username.

The post-login redirect target must be managed to prevent sending users to arbitrary externally supplied URLs. Redirect state is also not authentication evidence.

### When Sign-In Starts from the IdP

Some SAML environments allow users to click an application tile on an IdP portal and send a result to the SP without a prior request created by the SP.

This differs from a flow with request–response correlation. The SP must clearly decide whether to support it and have corresponding protections. Do not disable checks on all responses merely to support a flow without a pending request.

If the design requires the SP to initiate and track transactions, responses not belonging to a matching transaction must be handled according to that policy. A valid signature does not solve a message being injected into the wrong browser session.

## 5. What Must the SP Check Before Creating a Session?

The SP should not treat being able to read an assertion or token as successful authentication. A basic set of checks includes:

| Question | Protection Goal |
|---|---|
| Who issued it? | Right IdP trusted for this relationship |
| How is the content protected? | Valid signature or protection mechanism per protocol and configuration |
| Who is the message for? | Right intended recipient/audience |
| Is it still valid? | Within the permitted acceptance time window |
| Which transaction does it belong to? | Avoid attaching a response to the wrong sign-in process |
| Has it been reused? | Prevent message reuse contrary to flow rules |
| Which subject is it about? | Link the right identity within the right trust domain |

NIST describes assertion protections to mitigate forgery, reuse, and use at the wrong relying party; audience is a critical constraint that the receiving party must check. [NIST SP 800-63C-4 — Common Federation Requirements](https://pages.nist.gov/800-63-4/sp800-63c/Federation/).

### A Valid Signature Is Only One Condition

A properly signed assertion can still be intended for another application, expired, or unsuitable for the current transaction.

The verification key must also match the expected IdP. Do not pick an arbitrary issuer from the payload and automatically trust that issuer's key.

With SAML/XML, the elements used to identify the subject and permissions must be the content verified strictly per the profile, not another element merely because it appears in the same document. This is why a maintained and properly configured protocol library should be used instead of combining signature verification with ad-hoc XML lookups.

### Correlation and Replay Protection

Specific mechanisms depend on the protocol and flow, potentially involving request IDs, nonces, or message identifiers. When an SP runs multiple instances, transaction-tracking and anti-replay data must operate consistently across that architecture.

Time limits help shrink the risk window, but do not replace transaction checks or replay protection. Conversely, recording a message as used does not fix an application accepting the wrong audience.

### Example from the OIDC RP Side

ID Token validation includes conditions such as the right issuer, audience containing the matching client ID, valid lifetime, and flow-specific checks. If the request included a nonce, the returned value must be checked per applicable rules. Signature, algorithm, and key checks must also follow the protocol, rather than relying solely on decoding the JWT. [OpenID Connect Core — ID Token Validation](https://openid.net/specs/openid-connect-core-1_0.html#IDTokenValidation).

These examples help clarify the receiving party's responsibilities; implementation must follow the full requirements of the profile and library used.

## 6. Linking Identity to an Account Inside the SP

Once the message is valid, the SP still must determine which application account the external subject corresponds to.

### Identity Must Sit Within the Issuer Context

Two IdPs can issue the same subject value for two different people. Therefore, a subject string should not be used detached from its issuer or trust domain.

In OIDC, the issuer and subject pair is a key basis for identifying a subject in the RP's context. With SAML, the agreed identifier format and scope must be understood; do not assume every NameID is stable and suitable as a long-term linking key.

A conceptual linking model:

```text
External identity:
    trust relationship + subject from IdP

Managed link:
    external identity → internal account

Internal account:
    active state + permissions + history + business data
```

Emails can change, collide across uncontrolled sources, or be reused. A matching email claim is insufficient to automatically take over ownership of an existing internal account.

### Account Linking Requires Controls

If the application permits linking an additional IdP to an existing account, there must be a mechanism proving account control and verifying the linking relationship per policy. Do not join two accounts merely because the user sends the same display name.

When changing IdPs, changing tenants, or changing identifier formats, a migration plan is required. Simply turning on a new configuration can cause users to get duplicate accounts created or be linked into someone else's data.

### Just-in-Time Provisioning

An SP may create an internal account when a user signs in validly for the first time. This approach is commonly called JIT provisioning.

JIT still needs conditions: who is allowed to get an account created, which organization they belong to, which default permissions are allowed, and which fields are mandatory. Successful account creation does not mean granting every permission the IdP sends in a claim.

JIT also does not solve deprovisioning on its own. If the user does not sign in again, permission information at the SP may not be updated via the sign-in flow. The account and permission lifecycle requires an appropriate management mechanism beyond waiting for the next sign-in.

## 7. The SP Remains Responsible for Authorization

Federation helps the SP know which subject it is dealing with under a trust relationship. Deciding what that person is allowed to do still requires the application's policy.

A conceptual expression:

```text
Allow action =
    session meets authentication requirements
    AND internal account is permitted to operate
    AND policy permits the action on the specific resource
    AND other necessary conditions are satisfied
```

Actual conditions depend on the application model; the expression only illustrates that authentication is not the sole condition.

### Group and Role Mapping

The SP can use attributes or groups from the IdP as inputs for RBAC/ABAC. It must clearly specify:

- Which IdP has authority to supply that attribute.
- Within which organization or tenant values are interpreted.
- Which values are permitted to map to internal permissions.
- Which permissions require separate approval or management.
- How to handle missing, incorrect, or no-longer-applicable attributes.

For example, a group claim with value `admin` from a partner organization must not by default become system-wide application administration. Meaning must be tied to the approved source and scope.

If data is insufficient to grant a sensitive permission, the SP must deny or handle according to policy. Do not grant broad permissions to avoid UX errors.

### Suspended Internal Accounts

The IdP may authenticate successfully while the account at the SP is suspended for business or security reasons. The SP must respect application-side conditions and not automatically reopen the account merely upon receiving a valid sign-in result.

Reactivation must belong to an authorized workflow. If a provisioning mechanism continually re-enables locked accounts, conflicts over the authoritative source of state must be resolved.

### MFA and Step-Up

A sensitive action may require a higher authentication level or freshness than the current session. The SP needs to understand the meaning of authentication context information supplied by the IdP and request additional verification when needed.

Do not treat a claim with a name suggesting "MFA" as sufficient evidence without an agreement on semantics and verification methods. Similarly, signing in from an IdP that supports MFA does not mean the specific transaction used MFA as required by the SP.

## 8. SP Sessions Differ from IdP Sessions

In SSO, at least two session contexts typically exist:

```text
Browser ↔ IdP: session at the IdP
Browser ↔ application: session managed by the SP
```

Because of the IdP session, the user can enter another application without re-entering credentials if policy allows. However, each SP still maintains its own session state and lifetime.

### Message Expiration Does Not Necessarily End the Session

An assertion or ID Token has an acceptance window for authentication purposes. After the SP creates an internal session, the session lifecycle must be managed separately.

Sessions should not be extended indefinitely merely because initial sign-in succeeded. Absolute lifetime, idle timeout, re-authentication requirements, and resource risk must be considered.

### Sign-Out Does Not Always Propagate Everywhere

Signing out of the SP usually terminates the session at the SP according to the application's capabilities. Signing out of the IdP also does not guarantee every SP immediately destroys its sessions.

Federated logout mechanisms or lifecycle signals can help, but must be implemented, configured, and verified by both sides. Locking an IdP account primarily affects authentication steps requiring the IdP; existing sessions or other access methods at the SP still require evaluation.

For emergency access revocation, it is necessary to know how the application architecture can terminate sessions, update active permissions, or invalidate tokens.

### Protecting Application Sessions

After authentication, the SP must securely create or update session identifiers, prevent continued use of an unsuitable session identifier, and protect cookies.

Cookie attributes and callback behavior must be chosen appropriately for cross-domain redirect or form-post flows. Do not apply a rigid configuration and then disable security checks when callbacks break.

Business endpoints still need session checks, permission checks, and relevant application protections. Federation does not replace protection against XSS, CSRF, or resource access controls.

## 9. SP in Multi-IdP and Multi-Tenant Environments

An SP may serve internal employees, enterprise customers, and partners. Each group may use a different IdP.

### Sign-In Routing Does Not Create Trust

Email domains, tenant hints, or screen selections can assist in choosing a sign-in flow. They do not prove the user belongs to an authorized organization or that the returned issuer is valid.

The SP must bind the transaction to the expected trust relationship and verify the result in that context. Do not accept a different IdP merely because a user alters a URL parameter.

### Separating Tenant Scopes

If an application is multi-tenant, ensure account linking and permissions both carry the proper tenant scope. A user validly signed in under tenant A does not automatically have rights to tenant B's resources.

Configuring the same IdP for multiple tenants also does not mean every account from that IdP is permitted into all tenants. Membership conditions, account links, and application permissions must still be checked.

### Roles Shift by Relationship

An identity broker can be an SP or RP to an upstream IdP while simultaneously acting as an IdP to downstream applications.

```text
Origin IdP → Broker → Application
             ↑            ↑
   recipient on hop 1   SP on hop 2
   issuer on hop 2
```

Downstream applications must trust the right direct issuer according to the designed architecture. Do not assume one can bypass the broker to interpret or trust everything from upstream on its own.

Each hop must define responsibilities regarding identifiers, attributes, keys, and forwarded authentication levels.

## 10. Example: Expense Management Application as an SP

The company deploys an expense portal with three permissions: create claims, view reports, and approve reimbursements. Employees authenticate at the corporate IdP.

A responsibility design can look like:

| Decision or Operation | Responsible Party |
|---|---|
| Verify credentials and MFA per sign-in policy | IdP |
| Accept results only from the IdP configured for the company | SP |
| Link subject to the right expense portal account | SP together with the link management source |
| Determine whether reimbursement approval permission remains appropriate | Access governance policy and process |
| Block approval actions when the account lacks permission | SP at the business endpoint |
| Manage expense portal sessions | SP |
| Update accounts when employees leave | Lifecycle workflow coordinating IdP, IAM, and SP |

Lan signs in successfully, but only holds permission to create claims. If Lan invokes the reimbursement approval function, the SP must deny it even though the authentication result is completely valid.

When Lan transfers departments and loses approval permission, the SP needs to receive or recompute permission state per governance mechanisms. A stale assertion or old session should not become a reason to maintain permissions against policy.

If the IdP suffers an outage, the SP must execute its designed availability and session policies. Do not resolve it by accepting unverified messages or enabling an uncontrolled privileged sign-in path.

## 11. Failure Scenarios and Reasoning

| Symptom | Causes to Check | Direction to Handle |
|---|---|---|
| Response goes to the wrong endpoint | Wrong callback/ACS configuration, domain, environment, or proxy | Match registered values against actual public address |
| Signature fails verification | Wrong key, key rotation, wrong issuer, or invalid message | Check trust relationship and key schedule; keep security checks intact |
| Mismatched audience | Using another application's configuration or wrong SP/client identifier | Fix configuration for the right environment and recipient |
| Message treated as expired | Clock skew, latency, or validity configuration | Check clocks and root cause; do not extend windows arbitrarily |
| Account not found | Missing provisioning or wrong identity link | Handle per linking source and defined JIT policy |
| Signs in but lacks permissions | Group, role mapping, or permission sync misaligned | Inspect authorization separately from authentication |
| Fails on only one instance | Transaction or session state not shared properly | Inspect state storage design when scaling across multiple instances |
| User enters the wrong tenant | Routing and linking fail to preserve organization scope | Inspect issuer, transaction, account, and per-tenant permissions |

If there is a reverse proxy, the SP needs to know the right external address, but must not trust arbitrary client-supplied headers. Proxy trust configuration must match the infrastructure, avoiding uncontrolled inputs altering URLs used in checks.

### Logging and Verification

Logs should include transaction correlation IDs, trust relationship, timestamp, check outcome, and appropriate error codes. Do not log full assertions, tokens, session cookies, or secrets merely for diagnostic convenience.

When verifying an integration, include both cases accepting valid inputs and cases rejecting invalid ones: wrong issuer, wrong audience, expired, wrong correlation, reuse, or suspended account.

A single successful sign-in case does not prove all rejection checks are working. Similarly, "access denied" messages should be categorized so one knows whether the failure occurred at message verification, account linking, or authorization.

## 12. Managing SPs in IAM Operations

An SP needs an application owner and someone accountable for the federation relationship. Critical configurations should be managed like security changes.

### Rotating Keys and Updating Metadata

Key rotation requires coordinating both parties' capabilities, effective times, and how verification information is updated. If there is a transition window, accept only keys still within trust policy during that period.

Do not keep old keys indefinitely, and do not disable signature verification when errors occur after a key change. When key compromise is suspected, an incident response process is needed to evaluate potentially affected messages and sessions in the actual architecture.

### Account and Permission Lifecycle

Federation must coordinate with provisioning, deprovisioning, role management, and access reviews. The SP should clearly identify which system is authoritative for account state, attributes, and each permission group.

If a manual change at the SP is repeatedly overwritten by a synchronization system, that is a sign the authoritative-source model or exception mechanism is unclear.

### Minimizing Shared Data

An SP should only request attributes needed for a defined purpose. There is no need to receive an entire HR profile just to know whether a user may access a reporting portal.

Received information must also be protected at the application. Having the IdP transmit data in a valid message does not remove the SP's responsibility for data management and read permissions.

### Points to Keep Clear

- Which IdP is trusted, for which organization, and based on which configuration.
- Whether messages have been verified for the right purpose.
- Which account external identities are linked to.
- Which permissions are decided by the SP or received from a governance source.
- How session termination, permission changes, and offboarded accounts are handled.
- Which evidence suffices to confirm each step within the actual scope.

The Service Provider is where federated authentication results become an application session and concrete access decisions. A well-designed SP preserves the boundaries between IdP trust, account identification, and action authorization, while managing the permission and session lifecycle according to the service's needs.
