# Relying Party

## 1. Who Is the Relying Party?

A **Relying Party**, abbreviated **RP**, is the party that consumes an authentication result provided by another party to identify the user and establish access to its service. In federation, the RP relies on a trusted **Identity Provider — IdP**, rather than directly verifying the user's authenticator in that federated sign-in transaction.

For example, an expense management portal allows employees to sign in using their corporate identity. The corporate identity system authenticates the employee and provides a result according to a federation protocol. The expense management portal is the RP: it verifies the result, locates the right internal account, and decides which functions in the application the person is allowed to use.

NIST describes federation as the IdP providing a verifiable assertion while the RP verifies the assertion and creates a session for the user. This division of labor ensures the RP does not need to issue a separate authenticator for the same transaction. [NIST SP 800-63C-4 — Introduction](https://pages.nist.gov/800-63-4/sp800-63c/introduction/).

The word "relying" does not mean trusting all received data. The RP accepts results only from the right issuer, for the right recipient, within the right transaction, and under established conditions. A token-like string or a page saying "login successful" does not satisfy those conditions.

## 2. RP, IdP, Client, and Service Provider

| Term | Role in This Context |
|---|---|
| User | Person wishing to sign in and use the service |
| IdP | Party that authenticates the user and provides federated authentication information |
| RP | Party that verifies the federated result and establishes access to its own service |
| OpenID Provider — OP | Term for the authentication-providing side in OpenID Connect |
| OIDC client | Application participating in OpenID Connect; acts as an RP toward the OP |
| SAML Service Provider — SP | Party providing the service and consuming assertions in SAML; corresponds to the RP side at the federation role level |
| Resource Server | API or resource receiving access tokens and enforcing access rights in OAuth |

Specific terminology varies by protocol. One should not take OpenID Connect field names, endpoints, or rules and apply them verbatim to SAML simply because both have a party relying on authentication results.

A single product can assume multiple roles. A reporting portal can be an RP when signing in users, and simultaneously an OAuth client when calling a sales API. The sales API is the Resource Server in that call. These roles must be distinguished to know which token is used where and which party needs to check what.

An identity broker can also be an RP to an upstream IdP and an IdP to downstream applications. In that case, there are multiple trust relationships and separate transactions, rather than one sign-in result passing through every system without verification.

## 3. How Far Does the RP's Responsibility Extend?

An RP is typically responsible for the following areas:

- Selecting and configuring trust relationships with appropriate IdPs.
- Initiating and tracking sign-in transactions according to the protocol.
- Handling callbacks, verifying authentication evidence, and preventing transaction confusion.
- Mapping federated identities to the right internal accounts.
- Checking account status, onboarding eligibility, and application policies.
- Creating, protecting, expiring, and terminating sessions at the application.
- Enforcing permissions for each function and piece of data.
- Monitoring events, protecting identity attributes, and handling the access lifecycle.

The IdP authenticating a user does not remove the RP's authorization responsibility. An employee may sign in validly at the IdP yet not be granted access to the finance application. The RP must deny or limit access according to its own policies.

Similarly, an RP may require an appropriate authentication level for a sensitive operation. Receiving a sign-in result does not automatically prove the user just performed MFA or just re-authenticated. The RP needs sufficiently clear information and rules to evaluate that requirement.

## 4. Trust Relationships Must Be Clearly Established

Before accepting users, the RP needs to know whom it trusts and what it trusts them for. For an enterprise application, this typically includes:

| Component | Question to Answer |
|---|---|
| Accepted issuer | Which IdP or issuer has authority to provide identities? |
| Application identifier | Which RP must the evidence be intended for? |
| Response receiving point | Which endpoint are responses permitted to return to? |
| Keys and verification method | Which key source is trusted, and which algorithms are allowed? |
| Organizational scope | Which tenants, partners, or user groups are accepted? |
| Attributes | Which data does the RP need to receive and for what purpose? |
| Authentication level and freshness | Which transactions require fresh authentication or additional conditions? |
| Lifecycle | How are account creation, account locking, and session termination coordinated? |

In a typical OIDC configuration, the RP registers a `client_id` and redirect URIs with the OP. The `client_id` is an application identifier, not a password. For clients capable of keeping secrets on a backend, the client authentication mechanism must be managed per configuration; never place a client secret in JavaScript code sent to the browser.

Metadata and public key information help the RP process the protocol, but being able to fetch metadata does not create trust on its own. An RP must not allow an arbitrary issuer value from a user request to become a trusted configuration merely because that URL returns properly formatted data.

Multi-tenant applications need additional policies specifying which organizations are permitted to participate and which identities belong to which organization. Accepting a signature from a large identity platform does not equate to accepting every account of every customer on that platform.

## 5. Example of an OIDC Sign-In at an RP

Consider a web application with a backend using the Authorization Code Flow with PKCE. This is an illustrative model; mobile apps, SPAs, or another federation protocol have their own implementation details.

```mermaid
sequenceDiagram
    participant U as User Browser
    participant R as RP Application
    participant I as OP / IdP
    U->>R: Choose sign in
    R->>R: Create transaction context
    R-->>U: Redirect to OP
    U->>I: Authentication request
    I->>I: Authenticate or use valid session per policy
    I-->>U: Redirect back to RP with code and state
    U->>R: Deliver response to callback
    R->>R: Verify response belongs to pending transaction
    R->>I: Exchange code at token endpoint with PKCE
    I-->>R: Token response
    R->>R: Verify ID Token and map account
    R-->>U: Establish application session if permitted
```

The RP must retain context to know which response corresponds to which request: selected IdP, start time, transaction-binding value, PKCE information, and a validated internal return path. This context must be protected and time-bounded.

In this model, `state` binds the response to the initiating transaction, `nonce` is checked against the ID Token when sent in the request, and PKCE binds code exchange to the party holding the corresponding verifier. These values must be unique per transaction and securely bound to the initiating browser or session. They are not three different names for the same secret.

RFC 9700 states requirements for protecting redirect-based flows, preventing CSRF, preventing authorization server mix-ups, and preventing authorization code abuse; PKCE is a key mechanism in this scope. Libraries and configurations matching the client type must be used, rather than merely adding a few parameters to a URL and considering the flow secure. [RFC 9700 — Protecting Redirect-Based Flows](https://www.rfc-editor.org/rfc/rfc9700.html#section-2.1).

After processing, the transaction should not continue to be usable to create additional sessions with the same response. The post-login redirect path must also be appropriately constrained so it does not become an open redirect to an arbitrary address.

## 6. Verifying Results Before Using Identity

### 6.1. Right Evidence and Right Context

The RP must process the response using the validator built for the expected protocol and token type. In OIDC, the ID Token carries information about the authentication event for the client; the access token serves resource access. Do not treat all JWTs with the same signature as interchangeable.

A payload read after Base64url decoding is still untrusted data. A parser returning `sub` or `email` does not prove the token is valid. Account and session decisions may only be made after the validator finishes.

### 6.2. Typical Checks in OIDC

For a configuration using signed ID Tokens, validation checks must include:

- Cryptographic verification using the key and algorithm configured for the trusted issuer.
- `iss` exactly matches the expected issuer.
- `aud` contains the RP's `client_id`; reject mismatched audiences.
- Token is unexpired; apply relevant time conditions per protocol and policy.
- If `nonce` was sent, require the corresponding claim to match the transaction.
- Evaluate `auth_time`, `acr`, or additional conditions when policy and the request use them.

These are directional points, not a list replacing the full standard algorithms or active extensions. [OpenID Connect Core — ID Token Validation](https://openid.net/specs/openid-connect-core-1_0.html#IDTokenValidation).

For example, the same issuer issues tokens for an HR portal and an expense portal. A token intended for the HR portal must not become a sign-in ticket for the expense portal merely because the signature is valid. Audience validation protects the boundary between those applications.

### 6.3. Selecting Keys Safely

The `kid` field helps locate a key within an already trusted context; it does not prove which key is valid on its own. Do not arbitrarily fetch keys from a URL specified by an unverified token, or allow new algorithms merely because a header requests them.

RFC 8725 addresses algorithm restrictions, binding keys to issuers, audience verification, and the risks of fetching data from untrusted URLs in headers. These checks must be reflected in the verification library configuration, not only in a payload-reading step. [RFC 8725 — JWT Best Current Practices](https://www.rfc-editor.org/rfc/rfc8725.html#section-3).

During key rotation, the RP needs controlled update and caching mechanisms. If an unknown key is encountered, it may refresh according to policy and appropriate rate limits, but must not skip signature verification to keep sign-in working. Key-fetching failures must be distinguished from a token having been proven valid.

## 7. Mapping Federated Identities to Internal Accounts

### 7.1. Distinguishing External Identity from Application Account

An RP typically has an internal account identifier serving data and permissions. The federated identity is a means to locate that right account, not necessarily the primary key of every business table.

In OIDC, a common design uses the issuer and subject pair to reference a federated identity:

```text
federatedIdentity:
    issuer  = https://login.company.example
    subject = opaque-subject-7842

localAccountId = account-19073
```

Two issuers can use the same subject string for two different people. Therefore, storing only `subject = 7842` while discarding the issuer context can lead to merging the wrong accounts. Similarly, a broker or an identifier-change mechanism requires a clear migration plan, rather than automatically repairing links based on display names.

### 7.2. Email Is Not a Default Linking Key

Emails can change, be reassigned, or carry different meanings across sources. Do not automatically merge accounts holding sensitive data and permissions merely because a new IdP sends an email matching an existing account.

Suppose the RP already has an administrator account using `admin@company.example`. A response from another source with the same email does not prove that source has authority to confirm the same administrator. Automatically merging could hand the old account's permissions to the wrong identity.

Linking an additional sign-in method requires a process proving account control or an authoritative administrative workflow. Having an attribute stating an email is verified still needs to be evaluated within the specific trust relationship; it does not establish a global identifier across all IdPs.

### 7.3. Creating Accounts at Sign-In Does Not Mean Granting All Permissions

An RP may receive pre-provisioned accounts or create accounts upon first sign-in per policy. When creating at sign-in, entry conditions, minimal data, default permissions, and accountability must be defined.

Do not let an unsafely mapped claim become administrative permissions. For example, an attribute named `role` from a partner IdP should not automatically map every value to an internal role of the same name. Only approved sources and values may be used under specific rules.

## 8. The RP Still Decides Permissions Inside the Application

Once the user has been identified, the RP needs to check whether the account is still active, has been granted access to the application, and is authorized to perform the specific action. Roles or attributes from the IdP can serve as inputs, but how they are used must be determined by the RP's policy.

For example, the IdP indicates Minh belongs to the `sales` group. The expense portal may allow Minh to create his own expense claims. That does not imply Minh is allowed to approve every employee's claims or read invoices across every unit.

Business-level processing steps can be visualized as follows:

```text
Verified federation result
    → Locate the right internal account
    → Check status and entry conditions
    → Establish session with appropriate context
    → Check permissions for each action and resource
```

Do not check permissions once on the sign-in screen and trust every subsequent request. Enforcement must cover APIs, background operations, and other application access paths.

In multi-tenant applications, permissions must be bound to the right tenant. Someone with a manager role in tenant A must not view tenant B's data merely by changing a resource identifier in the URL. Federation provides identity; data boundaries must still be enforced by the RP.

## 9. RP Sessions Are Independent of IdP Sessions

A user may simultaneously hold sessions at the IdP and at multiple RPs. They serve different systems and do not automatically share the same lifecycle.

After sign-in, a web application may create an internal session and use cookies to identify subsequent requests. The RP must protect cookies, rotate session identifiers when needed to prevent session fixation, and control idle and maximum lifetimes based on risk. Attributes such as `Secure`, `HttpOnly`, and `SameSite` must be configured appropriately for the web model and redirect flows.

NIST distinguishes assertion lifetime from session lifetimes at the IdP and RP. Expiration of the evidence used to establish a session or termination of the IdP session does not automatically end sessions across all applications. [NIST SP 800-63C-4 — Federation and Assertions](https://pages.nist.gov/800-63-4/sp800-63c.html).

For example, an employee signs in to the expense portal and then signs out of the IdP page in another tab. Without a coordinated session-termination mechanism, the expense portal may still retain its internal session. The RP must clearly specify whether sign-out is application-only or coordinated with other systems, and must not promise global sign-out unless that is supported and verified.

When handling sensitive operations, the RP may need to require fresh authentication per policy rather than relying solely on a long-lived session. If re-authentication is requested, the result must be verified to satisfy the requested condition; a newly issued token does not automatically prove the user just re-entered credentials.

## 10. Identity Lifecycle, Incidents, and Privacy

### 10.1. Federation Does Not Replace Deprovisioning

When a user leaves the company, disabling at the IdP may prevent new sign-ins per configuration, but existing sessions, internal accounts, and other access methods at the RP must also be evaluated. An application account with a local password or API keys may still require separate handling.

The RP needs appropriate mechanisms to update identity and permission states: provisioning, verified events, reconciliation, or operational procedures. Do not create a less-controlled fallback sign-in path merely to bypass federation errors without proper design and authorization.

When using permission attributes embedded at sign-in time, change latency must be understood. If a job title or permission is revoked mid-session, the RP must have a policy to update or terminate access according to risk level; do not assume stale claims always reflect current state.

### 10.2. Distinguishing Error Types

Errors such as mismatched issuer, wrong audience, expired token, transaction mismatch, or locked internal account must be logged sufficiently for operations without exposing sensitive data to external users.

When the IdP is down or the RP cannot retrieve needed keys, do not lower verification standards to turn integration failures into successful sign-ins. Caching mechanisms and designed session continuity may be used, provided their rationale and limits are clearly understood.

System clocks must be synchronized. If clock skew tolerance exists, it must be small and intentional; do not fix clock errors by disabling expiration checks.

### 10.3. Receive and Store Only Necessary Attributes

The RP should define which data serves sign-in, account linking, and authorization. Do not request full profiles, phone numbers, or organizational details if the application only needs a federated identifier.

Logs should support tracing transactions and root causes without writing full tokens, cookies, or client secrets. Claim data may contain personal information; log access permissions, retention periods, and cross-application correlation potential must be managed appropriately.

## 11. Self-Check Scenarios

**Signature is valid, but the token is intended for another application. Should the RP accept it?**

No. A valid signature addresses only part of verification. The RP also needs the right recipient, issuer, timestamp, and transaction context. A token intended for another application is not sign-in evidence for the current RP.

**The user signs in successfully at the IdP, but their internal account is locked. Must the RP let them in?**

No. The IdP's authentication result does not override account status and access policies at the RP. The RP must deny or handle according to defined procedures.

**Two responses have the same email from two different issuers. Are they the same account?**

Insufficient basis. Trust relationships and identity-linking workflows must be checked. Do not use matching emails as the sole evidence to merge accounts, especially when accounts hold sensitive permissions or data.

**Once the IdP session is cleared, can all RPs be declared signed out?**

Only within the scope that coordinated mechanisms actually support and have processed. RP sessions have their own lifecycles; one must know which systems received and executed the session-termination request.

**Can an RP turn an access token into a user identity by reading an arbitrary `sub` field?**

A sign-in protocol should not be inferred that way. Purpose-built, model-appropriate evidence and validators must be used. A token that is readable or even valid for an API does not automatically become a valid ID Token for the application.

The RP is the junction between external authentication results and internal accounts, sessions, and permissions. The quality of this boundary depends on properly verifying evidence, correctly linking identities, and enforcing the service's own policies.
