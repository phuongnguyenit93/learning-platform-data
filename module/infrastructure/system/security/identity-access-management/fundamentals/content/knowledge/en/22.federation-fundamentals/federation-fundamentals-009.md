# Single Sign-On

## 1. What Problem Does Single Sign-On Solve?

**Single Sign-On**, abbreviated **SSO**, is the ability to use a single authentication or a still-valid sign-in context to access multiple applications participating in that mechanism, reducing the need for users to authenticate separately at each place.

For example, an employee signs in to the company's identity system, and then opens the HR portal, expense application, and document portal. If sessions and policies permit, the applications can establish their own sessions without asking the employee to re-enter a password at every application.

SSO does not mean a user authenticates strictly once in an account's entire lifetime or an entire workday. The system can still require re-authentication when sessions expire, risk changes, the user switches devices, or a sensitive operation is performed.

The goal is to reduce unnecessary repeated sign-ins while still meeting each service's authentication requirements. An experience with an additional authentication step for a funds-transfer operation can still be a valid SSO design.

In the context of federation, NIST describes users receiving services from multiple Relying Parties without maintaining separate authenticators at each; this mechanism is commonly called SSO. Federation can also be applied within a single administrative domain. [NIST SP 800-63C-4 — Introduction](https://pages.nist.gov/800-63-4/sp800-63c/introduction/).

## 2. Concepts to Distinguish

| Concept | Meaning | Relationship to SSO |
|---|---|---|
| SSO | Experience and mechanism reducing separate authentication across participating applications | The outcome users and systems aim to achieve |
| Federation | Trust relationship and protocols exchanging authentication info across parties | A common way to implement SSO |
| Password reuse | User enters the same password at multiple applications | Not SSO; each application can still authenticate separately |
| Password synchronization | Copying or coordinating password values across systems | Does not automatically create shared sessions or federation flows |
| Password manager | Stores and fills credentials for individual services | Reduces typing but does not turn applications into a federation relationship |
| Provisioning | Creates accounts, updates attributes, and maintains permission relationships | Prepares and maintains accounts; does not replace sign-in flows |
| Authorization | Decides what a user may do with which resources | Still must be performed after authentication |

SSO can be implemented using multiple mechanisms, not only web-based federation. An internal environment may use integrated authentication mechanisms to reduce repeated credential entry. In this article, the focus is federation-based SSO, with an IdP and applications relying on the IdP's authentication results.

Nor should one assume that having federation means no sign-in screen ever appears during access. An IdP may re-authenticate at an application's or policy's request even within a valid federation transaction.

## 3. Components in Federation-Based SSO

**Identity Provider — IdP** manages or uses an identity source, authenticates users, and supplies authentication evidence per protocol. In OpenID Connect, this side is called the **OpenID Provider — OP**.

**Relying Party — RP** is the application that verifies results from the IdP, links to an internal account, and establishes an application session. In SAML, the service-providing side consuming assertions is called the **Service Provider — SP**.

**Browser or user agent** moves the user between points in the sign-in flow. A response passing through the browser does not make the response inherently trustworthy; the application still must verify it per protocol.

**Trust relationship** specifies which issuers are accepted, which applications are recipients, which callback addresses are valid, which keys are used, and which attributes are exchanged.

SSO does not require all applications to share a session database or use the same cookie. In the typical model, the IdP holds its own session and each application holds its own session. Coordination happens through the protocol, not by handing application A's cookie to application B.

## 4. What Happens When Opening Two Applications?

Suppose employee Linh uses the same browser and two applications A and B both trust the company's IdP. Initially, Linh has no session in any of the three places.

### 4.1. Signing In to the First Application

1. Linh opens application A. A finds no valid internal session.
2. A initiates a sign-in transaction and redirects the browser to the IdP.
3. The IdP authenticates Linh per policy, potentially including MFA, and establishes an IdP session.
4. The IdP provides the result to A per protocol, bound to the corresponding recipient and transaction.
5. A verifies the result, locates Linh's account, checks access conditions, and creates session A.

### 4.2. Opening the Second Application

1. Linh opens B. B has no internal session yet and therefore still must initiate its own sign-in transaction.
2. The browser is redirected to the IdP.
3. The IdP recognizes Linh's session is still valid and evaluates B's request.
4. If policy permits using the existing context, the IdP does not ask to re-enter the password and issues a result intended for B.
5. B verifies the result and creates session B if Linh meets access conditions.

```mermaid
sequenceDiagram
    participant U as Linh's Browser
    participant A as Application A
    participant I as IdP
    participant B as Application B
    U->>A: Open application A
    A-->>U: Redirect to IdP
    U->>I: Sign-in request for A
    I->>I: Authenticate Linh, create IdP session
    I-->>U: Protocol result intended for A
    U->>A: Complete A sign-in transaction
    A->>A: Verify and create session A
    U->>B: Open application B
    B-->>U: Redirect to IdP
    U->>I: Sign-in request for B
    I->>I: Evaluate existing session and B's policy
    I-->>U: Protocol result intended for B
    U->>B: Complete B sign-in transaction
    B->>B: Verify and create session B
```

The diagram illustrates at a conceptual level. With OIDC Authorization Code Flow, what returns through the browser is an authorization code and related parameters, while receiving tokens occurs via the token endpoint. With SAML, message packaging and transport differ.

The important point is that B has its **own transaction and evidence**. B does not take the raw token intended for A to sign in. An IdP can issue multiple results for multiple applications from one valid authentication session, yet each result still requires the right recipient and right conditions.

## 5. Three Lifecycles That Should Not Be Merged Into One

### 5.1. Session at the IdP

The IdP session allows the IdP to recognize an existing sign-in context when handling requests from applications. This session carries IdP-side policies regarding lifetime, re-authentication, device, and risk.

The IdP having a valid session does not mean every new request is approved. An application with stricter requirements or a user not permitted into the application may still not receive the desired result.

### 5.2. Evidence of a Federation Transaction

An assertion or ID Token has a time window and usage conditions for the RP to verify the transaction. It is not a shared session cookie across all applications.

The RP must verify the right issuer, recipient, integrity, timestamps, and protocol transaction constraints. Unexpired evidence intended for another application holds no sign-in value for the current RP.

### 5.3. Session at Each Application

After accepting the result, each RP manages its internal session per its own policies. Session A may expire before session B; an application may also terminate a session when the internal account is locked or a risk event occurs.

NIST distinguishes assertion lifetime from session lifetimes at the IdP and RP; they are not automatically identical. Therefore, do not take a single token expiration timestamp to infer that all related sessions have ended. [NIST SP 800-63C-4 — Federation and Assertions](https://pages.nist.gov/800-63-4/sp800-63c.html).

If an application also uses access tokens and refresh tokens to call APIs, those objects likewise have their own lifecycles and revocation mechanisms. Succeeding at UI sign-in, maintaining a browser session, and being authorized to call an API are related states, yet not equivalent.

## 6. SSO Does Not Grant Access to Every Application

Linh may hold a valid identity at the IdP yet only be permitted to use A. When opening B, the IdP or B may deny access due to lacking an assignment, an unprovisioned account, or unmet policy criteria.

Even when signed in to B, Linh is still only permitted to perform authorized actions. SSO does not turn a regular user into an administrator and does not eliminate permission checks on individual data records.

An IAM design must separate the questions:

```text
Has the identity been appropriately authenticated?
    → Is the account eligible to enter the application?
    → What may it do within which resource scope?
    → Is that permission still valid at the time of use?
```

Groups or roles received from the IdP can serve as inputs for authorization, yet require controlled mapping. Do not accept a claim from any partner IdP and automatically assign an internal role of the same name, especially for administrative privileges.

If accounts are created upon first sign-in, the application still needs appropriate onboarding policies and default permissions. Creating accounts at sign-in time does not replace access approvals, contractor management, or permission lifecycle controls.

## 7. Protocols and Implementation Approaches

### 7.1. OpenID Connect

OIDC provides a user-identification layer built on OAuth 2.0. In the SSO model, the application acts as an RP, while the OP supplies authentication results to the application. One should not call an access-token-only flow an OIDC sign-in if the user-identification part has not been properly implemented.

A web application can use the Authorization Code Flow with PKCE, verify transactions, and use an appropriate OIDC library. Redirect URIs, issuer, audience, keys, and context storage must be configured accurately. SSO is a user experience; security lies in the concrete protocol steps and session management.

RFC 9700 presents practices for protecting OAuth redirect flows, including CSRF prevention, code abuse prevention, and using PKCE by client type. When deploying OIDC, apply the relevant requirements alongside OIDC rules, rather than building a flow solely by reading a JWT. [RFC 9700 — Protecting Redirect-Based Flows](https://www.rfc-editor.org/rfc/rfc9700.html#section-2.1).

### 7.2. SAML

SAML is also commonly used for federated sign-in between IdPs and enterprise applications. The RP at the federation role level corresponds to the SP side in the protocol. Message processing, signatures, assertion conditions, and callback endpoints must follow the deployed profile.

One IdP can integrate with application A via OIDC and B via SAML. The SSO experience can still work via the IdP session, even though each application uses a different protocol and separate trust configuration.

A protocol should not be chosen merely by a label like "modern" or "legacy." Application capabilities, client types, libraries, security requirements, operations, and lifecycle coordination capabilities must all be evaluated.

### 7.3. Legacy Applications and Access Gateways

Some applications lacking direct federation support can be placed behind an authentication gateway under an appropriate design. In that case, one must specify how the gateway proves identity to the application and whether any access paths bypass the gateway.

If the application trusts an HTTP header containing a username, that header must be set and protected by a controlled trust path; values sent directly by external users must never be accepted. Adding a gateway does not automatically fix authorization flaws in the backend application.

## 8. Benefits and Concentration Risk

SSO can reduce the number of separate credentials users must manage, provide a consistent enforcement point for authentication policies, and aid investigation of sign-in events. Operations teams also gain a clearer focal point for managing authentication methods and account recovery.

These benefits accompany risk concentration. If an account, IdP session, or federation configuration rights are compromised, the impact can spread across many applications accessible to that subject.

Controls should be selected according to risk, such as:

- Protecting the IdP and administrative accounts with appropriate authentication methods, prioritizing phishing resistance for needed groups.
- Restricting who can modify applications, keys, redirect URIs, claim mappings, and policies.
- Separating sensitive administrative privileges from regular work roles when policy requires.
- Checking re-authentication or step-up authentication conditions for critical operations.
- Monitoring anomalous sign-ins, configuration changes, and signs of session hijacking.
- Testing incident plans and managed emergency access mechanisms.

SSO does not automatically protect against phishing or cookie theft. MFA must also be appropriately selected and deployed; one should not infer that all MFA methods offer equal phishing resistance.

Session durations should reflect risk and usage needs. Extending every session indefinitely just so users never see a sign-in screen can amplify impact if a device or session is compromised.

## 9. Sign-Out and Access Revocation

### 9.1. Local Sign-Out

Signing out of A typically ends session A as implemented by the application. If the IdP session remains active, when Linh chooses to sign back in, A may execute a new transaction via the IdP without asking for a password again.

Therefore, returning to an application and getting right back in does not prove the old session A was never deleted. Keeping the old session must be distinguished from creating a new session based on a still-valid IdP session.

### 9.2. IdP Sign-Out and Multi-Application Coordination

Signing out at the IdP does not automatically close all sessions created at RPs. Coordination depends on protocol, support capabilities, configuration, and whether notifications are received and processed.

OIDC provides dedicated mechanisms such as RP-Initiated Logout, Front-Channel Logout, and Back-Channel Logout. RP-Initiated Logout allows an RP to request the OP to sign out the user, and can coordinate with other mechanisms. Merely using OIDC for sign-in does not mean those logout mechanisms are enabled or fully supported. [OpenID Connect RP-Initiated Logout 1.0](https://openid.net/specs/openid-connect-rpinitiated-1_0.html).

On shared devices, the UI should help users understand which sessions an action ends. Do not announce "signed out of all systems" if the application only confirmed ending its own session.

### 9.3. Departing Employees

Disabling an identity at the IdP is an important part of offboarding, yet application accounts, permissions, sessions, tokens, and alternative sign-in paths in scope must also be handled.

If an application still has local accounts or API keys, blocking new SSO sign-ins may not stop those paths. Deprovisioning workflows need to specify actions and deadlines for each system, followed by reconciliation or verification of outcomes.

When permission attributes are placed into a session at sign-in time, a policy is needed to update them if permissions change mid-session. Do not assume data read at session start remains accurate until the user manually signs out.

## 10. Points to Clarify During Implementation

### 10.1. Application and Identity Scope

Inventory applications, environments, and user groups before deployment. It is necessary to know which applications support which protocols, which still have local passwords, who owns configurations, and which tenants or partners are accepted.

Identity mapping must use identifiers with a trusted context. Do not automatically merge accounts from two IdPs merely because they share an email address; emails can change or be reassigned. For users who already have data before migrating to SSO, clear linking and conflict-resolution procedures are needed.

### 10.2. Policy and Technical Capabilities

Align on authentication requirements, session durations, step-up authentication steps, default permissions, and access-termination workflows. Applications need to know how to interpret authentication evidence; requiring MFA without checking whether the result satisfies it is a gap that needs closing.

Client secrets, key and metadata updates, clock synchronization, and callback protection must be controlled. Testing and production environments should have distinct identifying configurations to avoid mistakenly accepting evidence across environments.

### 10.3. Browsers and Session Models

SSO does not guarantee identical experiences across normal browsers, private windows, other browser profiles, or other devices. They may not share the same cookies and sign-in context.

Cross-site cookie restrictions can affect silent sign-in or iframe-based session monitoring mechanisms. Flows supported by both applications and browsers should be chosen, handling cases needing interaction and redirects appropriately. Requiring users to disable all cookie protections should not be treated as a default solution.

### 10.4. Verification by Usage Scenario

Scenarios to verify include first sign-in, opening a second application, expired IdP session, expired application session, step-up authentication requirements, locked accounts, users lacking assignments, and identity provider failures.

Local sign-out, coordinated sign-out, offboarding revocation, and application rejection of wrong-issuer or wrong-recipient evidence must also be verified. Success of one happy-path sign-in does not prove rejection and access-termination paths are right.

## 11. Observing and Troubleshooting Common Failures

| Symptom | Points to Inspect |
|---|---|
| Opening each application asks for credentials again | IdP session, re-authentication policy, browser context, and whether apps use the expected same IdP |
| Infinite redirect loop | Callback, RP session cookies, HTTPS or proxy config, verification errors, and account mapping errors |
| IdP authenticates successfully but application denies | Assignment, internal account, status, issuer, audience, and policy conditions |
| Sign out of A and immediately get back in | Did A create a new session via a still-valid IdP session, or was the old session never terminated? |
| Lock user yet application still works | RP sessions, still-valid tokens, local sign-in paths, and revocation coordination capability |
| Errors after key rotation | Metadata, key cache, rotation schedule, and configuration update capability |

Logs need transaction IDs, timestamps, application, issuer, and reason codes at an appropriate level. Do not log full tokens, cookies, or client secrets for debugging convenience.

Useful metrics include sign-in completion rates per application, failure reasons, IdP outage duration, revocation latency, and number of applications retaining unmanaged access paths. Do not optimize solely for the fewest MFA prompts; an additional authentication prompt may be exact policy behavior.

When an IdP suffers an outage, existing application sessions may continue or be constrained per design. New sign-ins and actions requiring re-authentication may be affected. Emergency plans must be prepared and tested, rather than creating an authentication-bypass path during an active incident.

## 12. Self-Check Scenarios

**Is using the same password across five applications SSO?**

Not yet. If each application still prompts for and verifies credentials independently, that may be password reuse or password synchronization. SSO requires a mechanism reducing separate authentication based on an accepted sign-in context.

**Application B asks for MFA again while A did not prompt again. Is SSO broken?**

Not necessarily. B may carry higher risk or stricter authentication requirements. Policies and evidence must be checked, rather than using prompt count as the sole criterion.

**Can one token from the IdP enter every application participating in SSO?**

No. Each application must receive and verify evidence intended for itself per protocol. SSO does not mean removing audience boundaries or passing A's raw token over to B.

**With SSO in place, can application account creation and revocation workflows be dropped?**

No. Accounts, assignments, permissions, data, and alternative access paths still must be managed. SSO focuses on sign-in and does not complete the entire identity lifecycle on its own.

**Does signing out of one application guarantee all sessions have ended?**

No. One must know whether the action ends a local session, an IdP session, or has a mechanism coordinating RPs. Conclude only within the scope actually executed and verified.

A solid SSO design reduces repeated authentication while keeping trust boundaries, authorization responsibilities, and per-system session lifecycles clear.
