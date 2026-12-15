# Authenticated identity

## 1. What is an authenticated identity?

An **authenticated identity** is an identity that a component has accepted after verifying authentication evidence according to a configured mechanism and trust relationship. In an application, this result is typically represented by a **principal** together with an authentication context, which is then attached to the active session or request being processed.

For example, a request self-declaring `userId = usr_710` does not prove that the sender is authorized to use that identity. Only after checking valid credentials, a session, or a token does the application have grounds to bind the request to `usr_710`.

This concept answers a clearly scoped question: **which subject has the system accepted, based on what evidence, and in what context?** It does not by itself answer what the subject is allowed to do, nor does it guarantee that the person currently using the credentials is their legitimate owner if those credentials were stolen.

In an IAM platform, authenticated identity serves as the bridge between authentication and access control. RBAC, ABAC, session management, SSO, OAuth/OIDC, workload identity, and auditing all need a trustworthy representation of the subject before using that information.

After this lesson, learners should be able to distinguish a claimed identity from an accepted identity, understand the facts that must be preserved in an authentication context, and recognize when information about a user is not yet trustworthy enough to feed into authorization decisions.

## 2. Distinguishing states of identity information

A system may observe many pieces of identity information before authentication succeeds. Those pieces of information do not carry the same trust value.

| Concept | Meaning | Example | Can it be used as an authenticated principal? |
| --- | --- | --- | --- |
| Claimed identity | Identity self-declared by the sender | Username in a form | Not yet |
| Identity record | Profile stored in the system | Account record `usr_710` | Mere existence of the record is not enough |
| Presented evidence | Evidence submitted for verification | Session cookie, password, token, certificate | Not simply because it was presented |
| Authenticated identity | Identity accepted after appropriate verification | Principal created after a valid session | Yes, within the defined trust scope |
| Authorization decision | Permission conclusion for a specific request | Allowing reading one's own profile | Must be evaluated separately |

A token with a `sub` field does not by itself create an authenticated identity. Neither does a certificate containing a service name. The relying party must verify the evidence and determine how to map it to a subject within its own management domain.

It is also necessary to distinguish **identity proofing** from authentication. Identity proofing verifies information about a human during registration or when raising the identity assurance level. Authentication verifies evidence bound to an identity at sign-in or access time. An account verified via email may prove control over a mailbox under the process used, yet does not by itself prove legal identity or an employment relationship.

## 3. Authenticated identity always has scope

### 3.1. Authenticated by whom and accepted where?

Suppose an enterprise uses an IdP to sign in to multiple applications. The IdP authenticates the user, yet each application still needs to verify the received result according to its protocol and configuration.

You cannot infer that "authenticated in one place" means "every system must trust it." An application needs to know:

- Which provider is trusted to authenticate the subject.
- Which audience the evidence was issued for.
- Which internal account the external identity maps to.
- Which authentication methods and conditions were satisfied.
- Whether the result is still valid at the time of use.

A valid signature from an issuer that is not configured as trusted is not sufficient for an application to accept a token. Similarly, a token issued for application A does not automatically become valid evidence for application B to use.

### 3.2. Subjects must be identified in the right domain

Display names, usernames, and emails can change or collide across systems. Therefore, they should not be the sole basis for identifying a stable subject.

For identities federated via OIDC, applications typically use the `iss` and `sub` pair to identify the external subject and then map it to an internal identifier:

```text
(issuer, externalSubject) -> internalSubjectId
```

For example:

```text
("https://id.example.test", "opaque-subject-42") -> "usr_710"
```

Do not assume that the same `sub` value issued by two issuers refers to the same person. Nor should you assume one person has the same `sub` across every application, because how subject identifiers are issued can depend on configuration and federation scope.

Linking two accounts requires a dedicated process. A matching email is not enough to automatically merge accounts and combine permissions.

### 3.3. Tenant is a different constraint from subject identification

One person can participate in multiple organizations on the same platform. Correctly identifying `usr_710` does not determine what standing that person has in `org_alpha` or `org_beta`.

The tenant a user selects is a request regarding operational scope. The server must check membership and corresponding policies before using that scope. Do not take a `tenantId` from the request and treat it as verified membership.

An authenticated identity can provide information supporting this step, yet the decision to grant access within a tenant still requires constraints on permissions and membership status.

## 4. From evidence to request principal

A processing flow can be broken down into logical steps:

1. Receive the request and determine which authentication mechanism the endpoint accepts.
2. Extract evidence from the designated location, such as a session cookie or a header containing a token.
3. Verify the evidence according to that mechanism.
4. Extract identifiers from the verified result.
5. Map the external subject to an internal subject when needed.
6. Apply the application's account and session acceptance conditions.
7. Construct the principal context for the request.
8. Evaluate permissions before executing the protected action.

```mermaid
flowchart TD
    A["Request and access evidence"] --> B["Verify per configured mechanism"]
    B --> C{"Evidence accepted?"}
    C -->|"No"| X["Deny protected request"]
    C -->|"Yes"| D["Identify trusted issuer and subject"]
    D --> E["Map to internal subject"]
    E --> F["Apply account and session conditions"]
    F --> G{"Eligible to proceed?"}
    G -->|"No"| X
    G -->|"Yes"| H["Create request security context"]
    H --> I["Check permissions on action and resource"]
    I --> J{"Permitted?"}
    J -->|"No"| K["Deny access"]
    J -->|"Yes"| L["Execute action"]
```

These steps can be implemented in middleware, libraries, or across multiple services. This should not be read as a mandatory call order for a specific framework.

An IdP may authenticate successfully, yet the application may still refuse to establish a session because the internal account is locked or not yet permitted to use the application. Keep the distinction clear between the authentication result at the IdP and access acceptance conditions at the application.

If an endpoint allows anonymous access, the system must represent that state explicitly. Do not turn an anonymous user into an authenticated account merely to avoid null values in code.

## 5. Verification by evidence type

### 5.1. Session cookies

In a server-side session model, a cookie typically carries a reference value. The server uses that value to look up session state, check validity, and retrieve the corresponding principal.

A cookie containing `userId=usr_710` that a client can modify is not sufficient to prove identity. If session state is stored client-side, the system needs appropriate protection and verification mechanisms; you cannot trust content merely because it resides in a cookie.

Sessions must have a clear lifecycle: lifetime, inactivity timeout where applicable, session termination, and behavior when account status changes. Losing a cookie does not mean the server deleted the session; deleting one session does not automatically terminate all sessions in other SSO applications.

### 5.2. Tokens

For signed JWTs, reading the payload only tells you what content is being presented. The receiving party must verify the signature with a trusted key, allowed algorithm, issuer, audience, and time constraints along with requirements of the token type being used.

Opaque tokens may require server-side state lookup or mapping mechanisms. How verification works depends on the protocol and architecture; not every access token can be decoded locally.

Once a token is accepted, you must understand which subject the token is talking about:

- An access token may be bound to a user and an authorized client.
- An access token may represent only the permissions of an application or workload.
- `client_id` does not automatically become a user ID.
- A token lacking user information does not allow the application to infer a user from extra client-submitted data.

An OIDC ID token and an access token serve different purposes. The ID token serves the client in the user authentication flow; do not default to using it as an access token for APIs. Nor does a valid access token by itself prove that an interactive human sign-in occurred.

### 5.3. Certificates and workload identities

A service can authenticate using a certificate, a proof-of-key-possession mechanism, or a platform-supported method. A human entering a password is not required to form an authenticated identity.

When using mTLS, the system needs to verify the certificate and map the identity according to an appropriate trust configuration. Do not merely read a name string in the certificate and accept it while skipping verification or proof-of-key-possession checks.

If TLS terminates at a proxy, the backend application does not directly observe the same mTLS connection with the client. Passing identity from the proxy to the application introduces an additional trust boundary that must be protected separately.

## 6. Representing a sufficient authenticated identity

An illustrative context might look like:

```json
{
  "principal": {
    "subjectId": "usr_710",
    "type": "human"
  },
  "externalIdentity": {
    "issuer": "https://id.example.test",
    "subject": "opaque-subject-42"
  },
  "authentication": {
    "authenticatedAt": "2026-11-25T02:00:00Z",
    "evidenceValidatedAt": "2026-11-25T02:05:00Z",
    "methods": ["password", "security-key"],
    "assurancePolicyId": "workforce-policy-v2"
  },
  "session": {
    "expiresAt": "2026-11-25T10:00:00Z"
  }
}
```

This is an illustrative application model. The field names and method values in the example are not a mandatory OAuth/OIDC claims contract or a specific library's schema.

Facts worth retaining include:

| Fact | Purpose |
| --- | --- |
| Stable subject identifier | Links the request to the internal record |
| Principal type | Distinguishes humans, workloads, and supported types |
| Authentication source or external identifier | Preserves trust scope and supports tracing |
| Authentication timestamp | Evaluates freshness of the authentication event when needed |
| Evidence validation timestamp | Records when the request's evidence was accepted |
| Method or assurance level | Enforces policies requiring step-up authentication |
| Session and delegation constraints, if any | Preserves lifecycle and acting-on-behalf-of relationships |

Not every system supplies all of these facts. If a source does not provide a trustworthy piece of information, do not fabricate placeholder values just to make the context look complete.

### 6.1. Token check time differs from user authentication time

An API may validate a token at 09:00, whereas the user authenticated at 07:00. You must not take 09:00 as the time the user just re-entered an authentication factor.

Similarly, issuing a new access token with a refresh token does not by itself prove the user just re-authenticated. Token freshness and authentication event freshness are two distinct attributes.

### 6.2. Authentication methods must be interpreted per trust contract

Some protocols or providers supply information such as `amr` and `acr`. Applications must interpret those values according to the configured contract and policy; do not inspect an arbitrary string and conclude "strong MFA was used."

Biometrics can be used locally to unlock an authenticator. The relying party may observe cryptographic proof or that an assurance level was satisfied, without necessarily receiving biometric data.

Method information helps assess authentication trust level. It does not automatically grant an administrative role or data access permissions.

## 7. Preserving provenance and trust level of attributes

An authenticated identity may carry many attributes, yet not every attribute can be used to make authorization decisions.

| Attribute | Illustrative source | What needs to be determined |
| --- | --- | --- |
| Subject ID | Authentication result and internal mapping | Is it stable, from the right issuer, and for the right account? |
| Email | IdP or user profile | Is it verified, and can it change? |
| Display name | Self-service profile | Usually for display, does not prove privileges |
| Department | HR system | Is this source authoritative and is the data fresh enough? |
| Application role | Authorization store or group mapping | Who granted it, within what scope, and is it still valid? |
| Selected tenant | Request parameter | Has membership been verified on the server? |

For example, a signed claim `department = finance` only tells you that the issuer emitted that value in verified evidence. The application must also know whether the issuer has authority to confirm departments or is merely forwarding a self-declared user value.

Therefore, it is necessary to distinguish:

- Facts identifying the subject.
- Facts describing the authentication event.
- Profile attributes for display.
- Attributes used for authorization decisions.

They can reside in the same technical data structure, yet their responsibilities and trust levels must remain clear. Do not dump the entire profile into the principal and assume every field was verified with the same assurance.

## 8. Propagating security context across components

### 8.1. Within an application

The security context should be constructed by a trusted authentication component and clearly scoped to each request or session. Business code reads the principal from that context, rather than accepting a client-chosen `userId` as the acting identity.

Illustrative pseudocode:

```text
function getOwnProfile(request):
    context = trustedAuthenticationContext(request)
    if context.authenticatedPrincipal is absent:
        return unauthenticatedResponse()

    subjectId = context.authenticatedPrincipal.subjectId

    decision = profilePolicy.canReadOwnProfile(
        subjectId,
        trustedAccountState(subjectId)
    )
    if decision is not allow:
        return deniedResponse()

    return profileRepository.findBySubjectId(subjectId)
```

Even an operation like "view my own profile" needs an appropriate policy on account status and returned data. A principal is a trusted input to a decision, not a command to automatically bypass authorization.

Do not place a user's principal in a global variable shared across requests. When using thread-local or task-scoped context storage, propagation and cleanup must be managed to prevent identity bleed across requests, especially in asynchronous processing.

### 8.2. Through a gateway or proxy

Headers such as `X-User-Id` do not carry authentication value by themselves. If clients can send that header directly to the backend, an attacker can self-declare another person's identity.

If an architecture uses a proxy to pass identity, it must at minimum establish:

- Which exact proxies the backend authenticates and trusts.
- That the proxy strips or overwrites identity headers sent by external clients.
- That the transport channel and context payload are appropriately protected.
- That no direct path exists allowing bypassing the proxy and spoofing context.
- That the backend still enforces the authorization checks within its responsibility.

In an architecture passing tokens across multiple services, tokens must fit the audience and intended purpose. Do not forward every token to every service by habit.

### 8.3. Through queues and background jobs

A job may be initiated by a user yet executed later by a workload. It is necessary to distinguish:

- The user who requested the work.
- The workload authenticating to execute it.
- The permissions or delegation allowing the workload to act on the user's behalf.
- When permissions need to be re-checked before reading, modifying, or distributing data.

A `requestedBy` field in a message is not by itself authentication evidence. The message source, queue write permissions, and context integrity must also be controlled.

## 9. Multiple identities and acting on behalf of others

### 9.1. One person can have multiple accounts

The same person can have a day-to-day work account and an administrative account. Both accounts may belong to the same human profile yet still have separate credentials, sessions, and permissions.

Do not automatically merge their permissions after recognizing the same owner. If the user wants to switch to a privileged role or account, the system needs clear processes for authorization, step-up authentication, and auditing.

### 9.2. Actor and subject can differ

In a customer support flow, a support agent may be permitted to perform certain operations on behalf of a user. In that case, you must record who actually acted and on whom the operation took effect.

```text
actor              = support agent usr_support_12
effective subject  = customer usr_customer_88
delegation scope   = view order status
```

This is a logical expression, not a standard token format. Authority to act on someone's behalf must be granted and verified; do not accept a client-sent `effectiveSubjectId` and swap the principal.

If logs record only the customer, an audit might mistakenly conclude the customer performed the operation themselves. If logs record only the support agent, information about whose behalf the action was taken on is lost. The system must preserve both the delegation relationship and its limits when this requirement exists.

## 10. Authenticated identity has a lifecycle and limits

### 10.1. Successful authentication does not last indefinitely

An accepted identity in a session does not mean that context remains valid forever. Events such as session expiration, sign-out, device loss, factor reset, account locking, or trust relationship changes may require terminating or re-evaluating the context.

When an event takes effect depends on session mechanisms, tokens, synchronization, and status checks. Locking an account in one system does not automatically guarantee all issued access tokens are immediately rejected elsewhere.

### 10.2. Re-authentication does not mean gaining more permissions

An application may require step-up authentication before changing MFA or performing a sensitive operation. After step-up authentication succeeds, authorization must still check whether that person is allowed to perform that operation on that object.

Conversely, a person with an appropriate role whose authentication context fails current requirements may also need to re-authenticate before continuing.

### 10.3. Stolen evidence limits the meaning of "authenticated"

When an attacker uses an acceptable bearer token, the API can establish the principal of the compromised account. The technical result is that valid evidence was presented, not absolute proof that the legitimate account owner is directly acting.

Therefore, beyond authentication checks, a system also needs credential, session, and token protection, revocation capability, and anomaly monitoring aligned with risk requirements. An `authenticated = true` flag should not be interpreted as absolute certainty about the human behind the device.

## 11. Common modeling mistakes

| Mistake | Consequence | Better modeling approach |
| --- | --- | --- |
| Taking `userId` in the request as the actor | Enables impersonation | Obtain principal from verified context |
| Decoding JWT and immediately using `sub` | Trusts unverified content | Verify token and constraints before mapping |
| Using email as an immutable identity key | Binds wrong account when email changes or is reassigned | Use stable internal ID and scoped links |
| Sharing the same `sub` across all issuers | Subject collision across domains | Keep issuer together with subject when mapping |
| Treating every access token as a user session | Confuses application identity with human user | Distinguish principals and token semantics |
| Using token validation time as login time | Bypasses recent-authentication requirements | Keep authentication time separate from evidence validation time |
| Grouping all attributes into "verified" | Uses self-asserted data to grant permissions | Track attribute provenance and authority |
| Treating authenticated principal as permitted for all actions | Bypasses resource and tenant controls | Evaluate authorization for each action |
| Logging only subject during delegation | Loses track of who actually acted | Record actor, subject, and delegation scope |
| Retaining old context when switching accounts or jobs | Identity bleed across executions | Manage security context scope and lifecycle |

## 12. Scenarios for self-analysis

### Scenario 1: valid token but wrong audience

An API receives a JWT with a valid signature from a known issuer, yet the audience is not intended for that API.

**Analysis:** there are insufficient grounds for the API to accept the evidence for the current purpose. Do not create a principal merely because the signature is valid; enforce constraints for the token type and intended audience.

### Scenario 2: new user has the same email as an old user

An employee leaves, and later the old email is assigned to a new person. The application looks up the account by email and reopens the old person's profile and permissions.

**Analysis:** the application used a reassignable attribute as a durable identifier. Subject mapping and account lifecycle must be handled through an explicit process, without inheriting permissions just because the email matches.

### Scenario 3: refresh token mints a new access token

A user authenticated many hours ago. The client uses a refresh token to obtain a new access token and then requests changing an MFA factor.

**Analysis:** a new token does not prove the user just authenticated. If policy requires recent or step-up authentication, the application must check appropriate facts or require re-authentication.

### Scenario 4: workload additionally sends a username

A reporting service authenticates with a workload identity and sends JSON containing `userId = usr_710`.

**Analysis:** the authenticated principal is the workload. A field in JSON does not turn the request into a user's action. If acting on behalf of a user is needed, a delegation mechanism and corresponding permission checks must exist.

## 13. Tying authenticated identity to auditing

A useful access record must tie the request to the principal, subject type, authentication source or context when needed, along with the action and accessed object. With delegation, both actor and subject must be preserved.

Do not log the entire security context by habit. It can contain personal data, tokens, or sensitive session information. Log only necessary fields, protect logs, and control access to logs.

When analyzing an event, distinguish three conclusions:

1. What evidence did the system accept?
2. Which identity was bound to the request?
3. Which policy allowed or denied the action?

Authenticated identity clarifies the first two questions; authorization supplies the third. Keeping this boundary clear ensures that authorization, session management, identity federation, and incident investigation rest on solid grounds rather than relying on a simple "logged in" flag.
