# Login Flow Through External Identity Providers

A learning platform may serve employees logging in with corporate identities, learners using social accounts, and partners using their own SSO systems. If every application connects directly to each provider, callback configurations, attribute mappings, and session handling become scattered across many places.

Keycloak can sit between applications and external identity providers, acting as an **identity broker**. Applications trust Keycloak; Keycloak verifies authentication results from external providers, links them to users in the realm, and issues login results to applications. This architecture applies to any application platform supporting suitable protocols.

This lesson belongs to the **System Architecture** chapter, tracing a complete login round-trip and pointing out account, permission, MFA, and session decisions needed before putting a broker into production.

## 1. Objectives and Terminology

After this lesson, learners should be able to explain:

- Why brokering involves two trust relationships and two distinct client configurations.
- How the callback from an external provider to Keycloak differs from the callback from Keycloak to the application.
- How first-time login handles account creation and account linking.
- Why matching email addresses alone are not sufficient to prove two accounts belong to the same subject.
- How to separate incoming claims, realm accounts, and outgoing tokens for applications.
- The limits of relying on MFA, attribute synchronization, and logout across multiple systems.

| Term | Meaning in this lesson |
|---|---|
| External IdP | Authentication system that Keycloak connects to |
| Identity broker | Keycloak's intermediary role between applications and IdPs |
| Realm | Scope containing identity configuration, clients, users, and configured IdPs |
| Identity link | Relationship between a realm user and an account at an IdP |
| First broker login | Flow executed when an external identity does not yet have a matching link in the realm |
| Post login flow | Additional flow that can run after login via an IdP |
| Provisioning | Creating or managing account and permission lifecycles; broader than a single authentication |

Do not equate identity brokering with directly querying a user directory. For example, a corporate identity system might authenticate employees against LDAP behind the scenes, yet for Keycloak in a broker architecture, the direct contract can still be OIDC or SAML with that IdP.

## 2. Two Independent Authentication Legs

Consider the example:

```text
Learning application → Keycloak acme realm → Corporate IdP
```

In the first leg, Keycloak acts as the identity provider for the application. In the second leg, Keycloak acts as an OIDC client or SAML Service Provider toward the external IdP.

```mermaid
flowchart LR
    APP[Learning application] -->|Trusts Keycloak issuer or metadata| KC[Keycloak / acme realm]
    KC -->|Trusts corporate issuer or metadata| IDP[External IdP]
    U[User and browser] --- APP
    U --- KC
    U --- IDP
```

The two legs may use the same protocol or different protocols. For instance, the application integrates OIDC with Keycloak while Keycloak connects via SAML to a partner's IdP. This spares the application from directly consuming the partner's SAML assertions.

### 2.1. Two Client Registrations

| Relationship | Where configuration resides | Who owns the callback |
|---|---|---|
| Application ↔ Keycloak | Application client in the realm | Application |
| Keycloak ↔ External IdP | Identity Provider in Keycloak and corresponding registration at the IdP | Keycloak |

An illustrative configuration set:

```text
Keycloak realm: acme
Application client in Keycloak: learning-web
IdP alias in realm: corporate-oidc
Keycloak client registered at external IdP: keycloak-acme-broker
```

`learning-web` and `keycloak-acme-broker` are not a shared client. They have distinct issuers, recipients, and credential policies.

Sharing a display name does not make the two clients the same object either. When troubleshooting errors, always specify "the client in Keycloak" versus "the client Keycloak uses at the external IdP."

### 2.2. Two Callbacks

Suppose Keycloak is exposed at `https://sso.example.com`, the realm is `acme`, and the IdP alias is `corporate-oidc`. For OIDC broker integration, the return URL to Keycloak typically takes the form:

```text
https://sso.example.com/realms/acme/broker/corporate-oidc/endpoint
```

The callback to the application might be:

```text
https://learn.example.com/oidc/callback
```

Register the first URL at the external IdP; register the second URL in the application client configuration in Keycloak. Actual URLs also depend on base path and exposure settings; copy the callback displayed in the provider configuration to verify rather than guessing.

Keycloak uses the alias to construct redirect URIs for providers requiring a callback. Therefore, changing the alias after deployment can alter the URL contract with the external IdP. [Identity Provider Configuration](https://github.com/keycloak/keycloak/blob/main/docs/documentation/server_admin/topics/identity-broker/configuration.adoc).

## 3. One OIDC Login Round-Trip Through a Broker

The diagram below uses Authorization Code Flow on both legs. It illustrates a web application with a backend handling callbacks; other application types may place protocol handlers elsewhere.

```mermaid
sequenceDiagram
    participant B as Browser
    participant A as Learning application
    participant K as Keycloak
    participant I as Corporate IdP
    B->>A: Open resource requiring login
    A-->>B: Redirect to Keycloak
    B->>K: Authorization request from learning-web
    K-->>B: Select provider or redirect per policy
    B->>I: Authorization request generated by Keycloak
    I-->>B: Login / MFA / IdP session reuse
    I-->>B: Redirect to broker callback with code
    B->>K: Broker callback
    K->>I: Exchange code and validate response per config
    I-->>K: Tokens and appropriate identity info
    K->>K: Verify IdP, look up link, process account
    K->>K: Map data, run extra steps per policy
    K-->>B: Redirect to application callback with code
    B->>A: Application callback
    A->>K: Exchange application-leg code
    K-->>A: Tokens issued by Keycloak
    A->>A: Validate OIDC result and create application session
    A-->>B: Return authorized content
```

Keycloak describes brokering as a sequence: the application sends the user to Keycloak, the user authenticates at the provider, Keycloak validates the response and handles the account, and then returns the result to the application. [Identity Broker Overview](https://github.com/keycloak/keycloak/blob/main/docs/documentation/server_admin/topics/identity-broker/overview.adoc).

### 3.1. What Passes Through the Browser?

The browser traverses pages and redirects. In code-based examples, the browser carries authorization codes back to callbacks; exchanging codes for tokens takes place in the party responsible for handling the protocol.

Do not describe code flows as if the external IdP drops an arbitrary access token into the application's final URL. Each leg has its own code and security context. `state`, `nonce`, and PKCE are used according to protocol requirements, client type, and support on both sides; values from the application leg must not arbitrarily substitute for context on the broker leg.

These checks should be performed by protocol libraries and broker features according to configuration. Do not write a custom callback that merely reads an `email` parameter and treats the user as authenticated.

### 3.2. Where Do Passwords Belong?

When authentication is delegated to an external IdP, users enter credentials at the IdP, or the IdP uses another method such as a passkey. The learning application does not need to collect corporate passwords.

Keycloak may require an additional local step per policy, such as proving ownership of an existing account to link it or completing additional MFA. Clearly explain the purpose of that screen to users; it is not a reason for the application to collect external system credentials itself.

### 3.3. Which Token Does the Application Trust?

The application is configured to trust the Keycloak realm's issuer. It receives and verifies tokens issued by Keycloak, with audience and claims appropriate to the target client or API.

Illustrative example of two ID tokens across the two legs, with other claims omitted:

```json
{
  "id_token_from_external_IdP_to_Keycloak": {
    "iss": "https://identity.corp.example",
    "sub": "corp-subject-742",
    "aud": "keycloak-acme-broker"
  },
  "id_token_from_Keycloak_to_application": {
    "iss": "https://sso.example.com/realms/acme",
    "sub": "keycloak-user-319",
    "aud": "learning-web"
  }
}
```

These subject strings only illustrate identifiers. Do not assume the subject in Keycloak equals the external IdP's subject. Nor should this ID token example be used as the audience rule for access tokens calling business APIs.

If the application needs to call the external provider's APIs, that is a separate authorization requirement. Do not infer permission to call external APIs simply because the user logged in via that provider, and do not enable storing or reading external tokens without a specific need.

## 4. Choosing a Provider: Routing Is Not Authentication Proof

Users can be directed to a provider by displaying choices on the login page, configuring a default provider, or using supported flow hints. Keycloak includes the `Identity Provider Redirector` mechanism; the `kc_idp_hint` parameter can participate in this decision depending on configuration. [Admin Guide on Identity Provider Routing](https://www.keycloak.org/docs/latest/server_admin/).

Conceptual example of an authorization request from an application:

```text
client_id=learning-web
response_type=code
scope=openid
redirect_uri=https://learn.example.com/oidc/callback
kc_idp_hint=corporate-oidc
```

This snippet lists only a few parameters to illustrate provider hints and is not a complete login request.

A provider hint is not proof that the user is a company employee. Likewise, a user entering an email address ending in `corp.example` is only routing data. Identity and permissions must be decided only after validating the response from a trusted provider and applying realm policies.

In multi-tenant systems, clearly specify which providers are accepted for which tenants. Do not use a browser-supplied tenant or provider parameter as the sole source of truth for granting membership or data access.

## 5. First Login: Resolving Identity in the Realm

Successful authentication at the IdP only answers the question: "Which subject did this IdP confirm?" Keycloak still needs to determine which user in the realm corresponds to that subject.

```mermaid
flowchart TD
    R[Verified IdP response] --> L{Identity link already exists?}
    L -->|Yes| U[Use linked user]
    L -->|No| F[First broker login]
    F --> E{Matching existing account?}
    E -->|No| C{Policy allows creating new account?}
    C -->|Yes| N[Create account and link]
    C -->|No| D[Reject or route to provisioning process]
    E -->|Yes| V[Prove ownership and link per policy]
    U --> P[Checks and additional steps]
    N --> P
    V --> P
    P --> O[Complete login if conditions met]
```

This diagram is a decision model for analysis, not an exact replica of the default authenticator order across all versions.

### 5.1. Already Linked Identity

Keycloak looks up the link between the account at the provider and a user in the realm. If the link exists and remaining conditions are satisfied, the system can proceed with that account.

Linking should rely on an external identifier suited to the protocol and provider context, not simply on display names. An email change after an earlier login should not be interpreted as a completely new person if the external identifier remains stable and mappers are properly configured.

### 5.2. No Link and No Existing Account

One policy may allow creating users when they log in for the first time, commonly called just-in-time provisioning. Another policy permits only pre-provisioned users.

Choose based on the usage model:

| Model | Question to answer |
|---|---|
| Self-registered learners | Which providers are accepted, and what minimal permissions do new users receive? |
| Corporate employees | Does a valid IdP account always mean access to the learning platform? |
| Invited partners | How is the logged-in user matched to the invitation and right tenant? |
| Pre-provisioned accounts | Which rule determines which internal user should be linked? |

Do not infer that disabling self-registration on the login page disables all account creation through brokers. User creation policy in broker flows must be reviewed separately.

### 5.3. No Link, but Duplicate Email or Username

This is the branch most frequently mishandled. An internal account has email `lan@example.com`; an external IdP also returns that string. You cannot yet conclude both identities belong to the same person.

You must know:

- Whether the provider controls and verifies emails, or accepts user-declared values.
- Whether the organization allows reassigning or recycling email addresses.
- Whether users can change their email at the provider without verification.
- Whether the existing account is protected by a trustworthy authentication method.
- How the linking mechanism proves control over the existing account.

Keycloak provides the **First Login Flow** to handle this case; it can require profile completion or proof of ownership before linking. Official documentation warns against automatically linking accounts solely by attributes users can freely register. [First Broker Login Flow](https://github.com/keycloak/keycloak/blob/main/docs/documentation/server_admin/topics/identity-broker/first-login-flow.adoc).

Risk example: a test provider allows anyone to register an arbitrary email. If the realm auto-links by email without verifying ownership, someone registering an administrator's email at that provider could get linked to an already-privileged account.

Therefore, "removing the verification screen to make login faster" is a change to the trust model, not merely a UI experience tweak.

### 5.4. Linking Multiple Providers to One User

A person may need to log into the same platform account using a corporate IdP and another provider. Link only when the workflow proves they control the accounts involved.

When allowing unlinking, check whether the user still has a valid login method remaining. Accidentally removing the sole link can lock the user out even though their business account still exists.

Do not delete and recreate accounts to fix every linking error. Doing so can change the subject that applications use as a linking key, create duplicate business accounts, or break data relationships.

## 6. From Provider Claims to Application Permissions

Data passes through at least three layers:

```text
External IdP claims/assertions
        ↓ Broker mappers and policies
Realm users, attributes, roles/groups
        ↓ Client scopes and protocol mappers
Keycloak tokens/assertions sent to applications
```

The two arrows perform two distinct mappings. Data appearing at the IdP does not automatically appear intact in application tokens; nor does having a role in the realm mean every token for every client contains that role.

### 6.1. Building an Attribute Contract

Illustrative contract example:

| Input data | Intended use | Required checks |
|---|---|---|
| Stable provider subject | External identity linking | Right provider and issuer context |
| Email and verification status | Communication or profile | Authoritative source and trust rules |
| Employee ID | Business linking attribute | Uniqueness and edit controls at source |
| Staff groups | Input to bounded mapping | Which groups may produce which permissions |
| Display name | UI presentation | Do not use as a security key |

Do not freely map arbitrary external group names into internal roles. If a self-created group at a provider can turn into `platform-admin`, the trust boundary has expanded far beyond login.

Mapping designs should specify accepted value sets and maximum permissions that a provider may influence. Identity system administrative rights should be considered separately from ordinary learning permissions.

### 6.2. Importing and Updating on Subsequent Logins

Identity provider mappers have synchronization modes such as `import`, `force`, or inheriting provider configuration. `import` and `force` differ in whether attributes are imported only on first login or updated on subsequent logins; final behavior also depends on mapper type. [Identity Provider Mappers Documentation](https://github.com/keycloak/keycloak/blob/main/docs/documentation/server_admin/topics/identity-broker/mappers.adoc).

From this property, establish a data ownership matrix:

```text
Work email: managed by corporate IdP
Display name: pick one authoritative source
Learning progress: managed by business application
Privileged roles: controlled administrative workflow
```

If an attribute is edited by a user in Keycloak and then overwritten by the provider on the next login, that may be the expected result of the sync setting rather than a persistence bug.

Conversely, attribute or group changes at the IdP do not mean every existing token and session updates immediately. Do not rely on login-time synchronization as a promise of real-time permission revocation.

### 6.3. Trust Email Is a Scoped Decision

Do not enable trusting email merely because the provider returns an `email` field. Evaluate the provider's verification rules, how it conveys verification status, and the realm configuration applied to that data.

A tightly controlled corporate provider may warrant a different policy than a provider allowing self-declared info. Even when email is considered verified, that does not replace the entire step of proving ownership of an existing account during linking.

## 7. MFA and Assurance Levels Through a Broker

There are two places where MFA can occur:

1. The external IdP enforces strong authentication before returning the result to Keycloak.
2. Keycloak requires an additional step before completing login for the application.

Do not equate "the provider supports MFA" with "this login used MFA." A user might have reused an old session, passed through a different policy, or belonged to an MFA-exempt group.

To rely on assurance levels from an external provider, agree on how to request, represent, and verify that level. Claims such as `acr` or `amr`, when present, must be interpreted under a specific contract; the mere presence of a claim name does not prove policy compliance.

Keycloak provides **Post Login Flow** to execute additional authentication actions after logging in via a provider, such as prompting for OTP per configuration. [Post Login Flow Documentation](https://github.com/keycloak/keycloak/blob/main/docs/documentation/server_admin/topics/identity-broker/post-login-flow.adoc).

A design point to verify carefully is the actual path of the browser flow. Do not place an extra step in one spot and assume every broker path automatically traverses it. Test each provider across states: first login, already linked, active IdP session, and active Keycloak session.

For sensitive operations such as changing sign-in methods or administering permissions, re-authentication requirements should be designed around timing and required assurance rather than relying solely on the user having previously logged in via a broker.

## 8. Sessions and Logout Have Multiple Owners

After a successful login, the following may exist:

| State | Owner | Example |
|---|---|---|
| External IdP session | IdP | Corporate session in the browser |
| Realm SSO session | Keycloak | Reused when opening another client in the realm |
| Application session | Application | Login cookie of the learning platform |
| Issued tokens | Issuer and consumer per protocol | Access token with validity period |

### 8.1. Why Can Someone Log Back In Immediately After Logout?

A scenario that can occur:

1. The application ends its local session and the Keycloak session per the implemented flow.
2. The session at the external IdP still exists.
3. The user clicks login again.
4. Keycloak redirects the user to the IdP.
5. The IdP reuses its session and returns a result without prompting for credentials.

This alone does not prove Keycloak bypassed authentication. It shows the system reused a session at another layer.

Clarify product requirements: should logout end only the application session, realm SSO, or the external IdP session too? Feasibility depends on protocol, provider, and logout configuration on each leg. Do not promise "logout from everywhere" without thorough verification.

### 8.2. Disabling at the Source May Not Stop Existing Sessions

When an employee is disabled at the IdP, new authentications may be blocked. However, already-issued tokens or active Keycloak sessions are not necessarily re-checked against the IdP on every request.

A revocation policy matching the risk is needed: session and token lifetimes, HR offboarding event pipelines, session termination, permission removal, and API-level permission checks. Brokered login is one part of the identity lifecycle and does not automatically replace offboarding procedures.

Similarly, refreshing a token on the application leg should not be assumed to force user re-authentication at the external IdP. Check supported behavior and actual session policies before making guarantees about authentication freshness.

## 9. Availability Design and Trust Scope

Brokering centralizes integration but also introduces dependencies. A new login may require the browser to reach both Keycloak and the IdP, while Keycloak needs outbound connectivity to IdP endpoints to complete the protocol.

Operational questions that must be answered:

- Do DNS, HTTPS, and callbacks for both legs work from the right network zones?
- Does Keycloak have outbound access to required IdP endpoints?
- Are system clocks consistent enough to validate token/assertion timestamps?
- When IdP signing keys or certificates change, how is the update mechanism tested?
- How are broker client credentials stored, permission-scoped, and rotated?
- When the IdP is down, which user groups cannot perform new logins?
- Does an emergency admin account have a controlled and tested access path?

Do not automatically lower authentication requirements when a provider fails. For example, letting users merely type their corporate email to enter the system breaks the original trust boundary.

With multiple tenants, a misconfigured provider can impact the entire set of users within its scope. Define provider boundaries per tenant design, verify membership mappings, and prevent a valid identity from organization A from accessing organization B's data.

## 10. Diagnosing by Leg

| Symptom | Leg to check first | Points to verify |
|---|---|---|
| Expected provider not visible | Application → Keycloak | Realm, provider status, display policies, and routing |
| IdP reports invalid callback | Keycloak → IdP | Broker callback, alias, hostname, and client registration at IdP |
| IdP login completes, but Keycloak rejects | IdP response → Keycloak | Issuer/entity ID, signature, audience, timestamps, and request context |
| Always prompted to link account | Realm identity processing | External identifier, stored links, and first broker login |
| Name or email gets overwritten | Incoming mappers | Data source and sync mode |
| Login succeeds, but permissions missing | Mapping and outgoing tokens | Realm groups/roles, client scopes, protocol mappers, and API policy |
| Fails only after renaming alias | Broker-leg configuration | Callback and provider-related links/settings |
| Clicking logout then returning does not prompt password | Session chain | Where application, Keycloak, and IdP sessions remain active |
| Account locked at IdP, but app still usable | Session/token lifecycle | Active sessions, revocation method, and API checks |

When reading logs, distinguish errors before the broker callback, account-processing errors, and errors returned to the application. A generic login error message in the application does not tell you which leg failed.

Use appropriate correlation to trace events without logging codes, tokens, cookies, or credentials. If sharing traces or browser network captures is necessary, sanitize sensitive data before taking them outside the operational boundary.

## 11. Lab Exercise in a Test Environment

### 11.1. Prepare the Two-Leg Contract

Create an expected configuration table without placing secrets into shared documents:

```text
Realm: acme-lab
Application client at Keycloak: learning-web-lab
Application callback: https://learn-lab.example.com/oidc/callback
Provider alias: corporate-lab
IdP issuer or metadata: test lab trusted source
Broker client at IdP: keycloak-acme-lab
Broker callback: taken from Keycloak provider configuration
```

If using a test OIDC IdP, a separate test realm can serve as the provider. Clearly distinguish the realm issuing external identities from the realm acting as broker; avoid naming them similarly to keep logs readable.

### 11.2. Define Policy Before Testing

Document expected outcomes for each group:

| Case | Outcome to decide |
|---|---|
| New user, no existing account | Create with minimal permissions or reject |
| Link already exists | Use the exact linked account |
| Email matches existing account | Require proof of ownership per policy |
| Missing required attribute | Prompt for additional info or reject |
| External group not in mapping | Produce no unapproved permissions |
| Login succeeds, but lacks business permissions | Reject appropriate resources |

Writing expected outcomes separates integration errors from undecided policy.

### 11.3. Trace First Login and Subsequent Logins

Execute using a test account:

1. Start login from the application, do not open the callback directly.
2. Confirm the user reaches the right provider.
3. Observe the callback returning to Keycloak before returning to the application.
4. Verify the realm account and external link created according to policy.
5. Log in again and confirm the same user is recognized.
6. Change an allowed attribute at the source and test the chosen update rule.
7. Inspect outgoing tokens using an appropriate tool, keeping tokens within test scope; verify issuer and required claims.

Do not conclude success merely because the screen displays the user's name. Results must cover the right identity, right tenant, and right minimal permissions.

### 11.4. Test Negative Branches

Use test data to check:

- Provider returns an email matching another account without sufficient linking evidence.
- User belongs to a different organization than the tenant the application is accessing.
- External group is unmapped or was just removed at the source.
- IdP session persists after application logout.
- Account is disabled at the source while an application session already existed.
- Provider is unavailable or broker credentials are invalid.

For each case, record state in all three places: IdP, Keycloak, and the application. Do not use bulk account deletion to reset the environment.

## 12. Self-Check Questions

1. Why can an application that integrates only with Keycloak still let users log in with SAML at a corporate IdP?
2. What evidence is missing when two systems share an email address, preventing safe account linking?
3. Why can a provider hint and email domain assist routing without being sufficient to grant tenant membership?
4. Which two distinct steps do provider mappers and client protocol mappers solve?
5. If an IdP enforces MFA, what must be verified before claiming all application sessions carry that assurance level?
6. When an employee leaves, besides disabling the account at the IdP, which sessions, tokens, and permissions must be reviewed?
7. Which legs break when the broker callback is wrong versus when the application callback is wrong?

A complete broker design must describe both message paths and identity-handling rules. Connecting to an IdP is only the starting point; consistency across accounts, permissions, and session lifecycles determines the behavior users actually receive.
