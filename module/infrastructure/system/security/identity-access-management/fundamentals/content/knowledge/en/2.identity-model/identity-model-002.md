# Claimed identity

## Lesson objectives

When a user enters `lan@example.test` on a sign-in screen, the system has only received a declaration that the person interacting wants to sign in with that identity. The entered address alone does not prove that the person controls Lan's account.

In the IAM identity model, a **claimed identity** is the identity that a party declares or presents in order to be identified in a transaction. Understanding the trust level of this declaration helps a system avoid confusing input data with an authenticated identity, and avoid confusing an authenticated identity with access permissions.

After this lesson, you can:

- Recognize claimed identities in forms, APIs, federated sessions, and workload calls.
- Distinguish a declared identifier, a resolved account, an authenticated identity, and a real-world verified identity.
- Explain how to bind authentication evidence to the right subject and the right identifier scope.
- Design processing flows that do not grant permissions based on unverified claims.

## 1. What is a claimed identity?

In a transaction, a subject may declare an identity using a username, email, employee ID, account ID, or a service identifier. These values help the system know which account or subject is being referenced.

For example:

```text
User enters:
  username = "lan@example.test"

Meaning at the moment input is received:
  "I want to be authenticated against the account with this identifier."

What has not been proven:
  "I have proven that I control that account."
```

A claim may be accurate, incorrect, mistyped, or deliberately spoofed. A claimed identity by itself is not authentication evidence. It may simply be data that helps select an account, sign-in domain, or subsequent authentication method.

The word "claimed" does not necessarily imply that the claimant is lying. It describes the state and source of the information: an identity has been put forward, but its degree of acceptance depends on the evidence and verification process of the receiving party.

### Do not look only at the format of the data

A UUID, a well-formed email address, or a valid employee ID can still be an unauthenticated claim. An unpredictable identifier does not become a secret proving identity. Nor does a header named `X-Authenticated-User` carry authority by itself if the client is allowed to send it directly.

Conversely, an identity provided by a trusted authentication system can be accepted after the receiving party properly verifies the protocol and trust relationship. You must examine the origin and evidence, not just the field name.

## 2. Concepts to keep distinct

| Concept | Question addressed | Example | What is not automatically inferred |
|---|---|---|---|
| Identifier | Which record or subject is being referred to within a scope? | Login email, subject ID | Whether the sender controls the account |
| Claimed identity | Who does the sender want to be identified as? | Entering Lan's account into a form | Whether the claim has been proven |
| Resolved account | Which record did the system find matching the claim? | Found account-801 | That the sender is the account owner |
| Authenticated identity | Which subject has valid evidence been bound to? | Session established for account-801 after authentication | That the subject can access all resources |
| Identity proofing | Has the declared identity been verified against a real-world person or organization under the required process? | Verifying records upon account opening per business rules | That every future sign-in is valid |
| Authorization | What is the subject allowed to do with which resource in the current context? | Allowing reading invoices in tenant A | That checks on other access paths can be skipped |

Authenticating an account usually proves that the caller possesses or can use accepted evidence for that account. This does not by itself prove the legal name or real-world identity of the person operating it. A service that allows email registration can authenticate an account without performing real-world identity proofing.

MFA increases the assurance level of authentication according to the factors used. It does not turn a self-declared name in a profile into a verified name, nor does it grant an administrative role.

## 3. Where does claimed identity appear?

### 3.1. Sign-in forms

A username or email usually serves to select the account. A password, security key, or another authentication method supplies the evidence for the system to verify the relationship with that account.

These two steps can appear on the same screen or across multiple screens. Transitioning from entering an email to entering a password does not mean the user has been authenticated.

### 3.2. API headers, bodies, and paths

Fields such as `userId`, `email`, `tenantId`, or `actingUser` sent by the client are typically inputs that must be validated. They must not overwrite the identity that the server has authenticated.

```http
POST /invoices/INV-42/approve
Authorization: Bearer <credential>
Content-Type: application/json

{
  "userId": "account-801",
  "tenantId": "tenant-A"
}
```

In this example, the server must determine the caller from the properly verified credential. If the credential belongs to account-916, the field `userId=account-801` does not make the caller account-801.

If an API has an administrative function to act on behalf of someone else, that must be a specifically designed business operation with delegation permissions and an audit trail. Do not turn an optional field in a request into an impersonation mechanism.

### 3.3. Login hints and organization selection

A pre-filled email, `login_hint`, organization name, or email domain can help route to the right identity provider. These are hints for the flow, not authentication results.

Similarly, a person selecting tenant A in the UI does not prove they are a member of tenant A. The server must check membership and permissions within that tenant.

### 3.4. Workloads and client applications

A service can send a service name, `client_id`, or environment name. These values help indicate which identity is being referenced, yet not all of them are secrets or proof of identity control.

For example, knowing an application's `client_id` does not prove the caller is that application. Evidence depends on the client type and mechanism used, such as client authentication with keys, certificates, or a configured workload federation relationship.

## 4. A claim only has meaning in the right scope

The username `lan` can exist in multiple organizations. User ID `u-123` from identity provider A can be completely different from `u-123` from identity provider B. Therefore, an identifier string should not be treated as unique across all systems.

Scope can be established by organization, issuer, login domain, or the application's identity model. With OIDC, the verified issuer and subject pair is the basis for identifying a subject under the protocol:

```text
(verified_issuer, verified_sub) -> local_principal

(Issuer A, u-123) -> principal-801
(Issuer B, u-123) -> principal-916
```

The application only uses these values as trusted input after validating the token or response according to the protocol and acceptance configuration. Reading `iss` and `sub` from an unverified token does not create an authenticated identity.

### Email is an alias with a lifecycle

Emails can change or be reassigned. An account can also have multiple login aliases. Applications should use a stable internal identifier for ownership, authorization, and auditing rather than using a display email as a long-term identity key.

Input normalization must follow the rules of the identity system. Arbitrarily stripping dots, dropping characters, or lowercasing all identifier types can merge two distinct accounts. Comparison rules, uniqueness checks, and alias management must be clearly defined.

Do not automatically link two accounts merely because they share the same email. Account linking must verify control according to policy, handle conflicts, and ensure permissions are not transferred to the wrong subject.

## 5. From claimed identity to authenticated identity

A username-based sign-in flow can be described conceptually as follows:

```mermaid
flowchart TD
    A[Receive declared identifier] --> B[Validate input and determine scope]
    B --> C[Look up account or authentication route]
    C --> D[Perform and verify authentication evidence]
    D --> E{Evidence valid and bound to right subject?}
    E -->|No| F[Deny authentication]
    E -->|Yes| G[Check account status and sign-in conditions]
    G --> H[Establish server-side principal and session]
    H --> I[Evaluate permissions on each protected request]
```

This is not a specific protocol. The actual implementation depends on passwords, WebAuthn, OIDC, certificates, or other mechanisms.

The critical point is that **evidence must be bound to the right account and the right transaction**. Authenticating Minh's account and then establishing a session for Lan simply because a username field still held Lan's value is a severe identity-binding flaw.

If a flow allows the user to switch accounts at the IdP, the application needs to handle the result according to a clear policy. For a flow requiring re-confirmation of the exact account performing a sensitive operation, successfully authenticating a different account must not count as confirming the original account.

### Not every flow requires declaring a name first

Some mechanisms, such as signing in with a WebAuthn discoverable credential, can identify the account based on the credential the user selects instead of requiring a username upfront.

Therefore, "entering a claimed identity as text" should not be treated as a mandatory step for every authentication method. Regardless of how the identity is presented, the system must still verify evidence and map the correct subject.

### Pseudocode for account and evidence binding

```text
function login(request):
    loginIdentifier = validateLoginIdentifier(request.identifier)
    identityScope = resolveAllowedLoginScope(request.organizationHint)

    candidateAccount = lookupAccount(identityScope, loginIdentifier)

    result = authenticateWithConfiguredMechanism(
        candidateAccount,
        request.authenticationResponse,
        serverAuthenticationTransaction
    )

    if result is not successful:
        return genericAuthenticationFailure()

    if result.authenticatedAccountId != candidateAccount.id:
        return genericAuthenticationFailure()

    account = loadCurrentAccount(result.authenticatedAccountId)
    requireLoginAllowed(account, result.authenticationContext)

    session = establishSession(
        principalId = account.principalId,
        authenticationContext = result.authenticationContext
    )

    return session
```

This pseudocode illustrates a flow requiring authentication of the exact claimed account. The underlying authentication mechanism must handle non-existent accounts, invalid transactions, and appropriate anti-abuse requirements. A failed lookup must not be implemented in a way that immediately reveals the account does not exist or bypasses transaction checks.

The session is created from the authentication result and authoritative account data, not from a `userId` or role self-declared in the request. When upgrading an unauthenticated session to an authenticated session, the system must properly manage and rotate the session identifier to prevent session fixation.

## 6. Is a "claim" in a token the same as a claimed identity?

The word **claim** in JWT or OIDC refers to a statement represented inside a token, such as `iss`, `sub`, `aud`, or a user attribute. Claimed identity is a concept describing the identity put forward in a transaction. The two uses are related, not identical.

A token can contain many claims. Some serve token validation; some describe the subject; some can be used as input to authorization policies. The trustworthiness of each claim depends on the issuer, the validation method, and the issuer's authority over the information in question.

```text
Decoding a token:
  learns what values the token contains.

Verifying a token in context:
  checks evidence, issuer, audience,
  validity, and protocol constraints.

Evaluating authorization:
  decides what operations the subject may perform on a specific resource.
```

These three tasks do not substitute for one another. A payload with `sub=account-801` is not sufficient to establish a session for account-801. Even for a signed token, a valid signature is not sufficient if the token is expired, comes from an unaccepted issuer, or is intended for another audience.

Even an accepted token does not turn every attribute into a verified fact. For example, a display name may be self-declared user data that the IdP merely forwards. The application must know the origin and verification level of an attribute before using it for sensitive decisions.

In OIDC, an ID token helps the client application process the authentication result according to the protocol. It does not automatically replace an access token intended for APIs. An access token accepted by an API still requires resource permission checks according to policy.

## 7. End-to-end example: caller claims to be an invoice approver

Suppose Lan has permission to approve invoices for the Sales department in tenant A. Minh only has permission to create invoices in the same tenant.

Minh sends a request with the following values:

```text
Valid credential: belongs to Minh's account
userId in body: Lan
role in body: invoice-approver
tenantId in body: tenant-A
Requested resource: invoice INV-42
Action: approve
```

A properly processing system follows this sequence:

1. Verify the credential and establish Minh's principal.
2. Do not use `userId=Lan` to replace the caller's principal.
3. Do not treat `role=invoice-approver` from the request as an authoritative permission.
4. Check whether Minh belongs to tenant A and is allowed to perform the approve action on INV-42.
5. Deny the operation because Minh does not have approval permission, and log the event according to policy.

If Minh only knows Lan's email without valid authentication evidence for Lan's account, the system must not authenticate Minh as Lan. If Minh's credential is valid, Minh being signed in still does not turn a self-asserted role claim into a real permission.

Authorization decisions may use RBAC to check roles and ABAC to check tenant, department, limits, or relationship to the invoice. Inputs for both models must come from accepted sources with appropriate scope and freshness.

## 8. Claimed identity for workloads

A workload is a service, pipeline, or automated task. It too can declare "I am the production report-export service," yet a service name string or environment variable is not enough to prove that claim.

A platform can verify a workload using certificates, keys, or assertions from a trusted issuer. When using federation for CI/CD, the authorizing party may need to check constraints such as repository, environment, and execution context according to policy. Checking only the issuer and accepting every workload from that issuer can grant overly broad permissions.

| Input | Initial interpretation | What is required before acceptance |
|---|---|---|
| `serviceName=report-exporter` in body | Self-declared service name | Evidence bound to the workload identity |
| `client_id` | Client application identifier | Authentication mechanism or flow appropriate for the client type |
| Presented certificate | Presented credential | Verification of trust chain, validity, purpose, and proof of key possession per protocol |
| Assertion from CI/CD platform | Statement about the workload from a source | Verification of assertion and approved workload-identification conditions |

After authentication, the workload is granted only the permissions it needs. A valid service identity does not automatically permit accessing every tenant or acting on behalf of any user. If delegation rights exist, the system must represent and check that relationship separately.

## 9. Lifecycle, self-asserted data, and auditing

Claimed identity must be handled within the context of the identity lifecycle. Emails can change; accounts can be deactivated; partner accounts can expire; workload credentials can be revoked. A previously successful mapping does not guarantee every future access is valid.

The system must maintain stable internal identifiers, manage aliases, and determine how current status affects sessions, tokens, and caches. Effective revocation latency depends on design; changing a field in an account store does not automatically invalidate all sessions or tokens instantaneously.

### Keep attribute provenance clear

For profile data, it may be necessary to distinguish:

- Values self-asserted by the user.
- Values provided by an administrator or authoritative business system.
- Values verified by a specific process.
- The time and scope for which the verification remains appropriate.

For example, a user editing their own "job title" in their profile must not cause the system to automatically grant department-head permissions. An email address confirmed via a mailbox verification flow does not automatically prove an employment relationship or authority to represent an organization.

### Audit without leaking data

During investigations, it is necessary to distinguish the identifier the caller claimed from the principal the system actually authenticated. If the system chooses to log the claim, it must treat it as untrusted input: limit length, prevent log injection/forging, and store only the necessary amount of data.

Do not log passwords, OTPs, access tokens, refresh tokens, or session cookies. Emails, external identifiers, and login claims can also be sensitive data; minimization, access protection, and retention policies must be applied. Reference codes or reduced representations can be used when they satisfy investigative needs.

## 10. Design flaws to recognize

| Flaw | Why it is wrong | Appropriate handling |
|---|---|---|
| Finding a username and marking as signed in | Looking up a record does not prove control of the account | Complete and verify authentication evidence |
| Trusting `userId` from request over authenticated principal | Allows callers to substitute their identity | Take principal from server-side authentication result |
| Decoding JWT and immediately using `sub` | Reads data whose issuer and validity have not been verified | Verify token per protocol before mapping subject |
| Merging accounts by matching email | Emails can change, be reassigned, or differ in authority | Use scoped identifiers and a verified linking process |
| Letting users self-update groups and using them for permissions | Self-asserted attributes unexpectedly become authoritative inputs | Separate profile data from authorization facts |
| Trusting workload name or environment sent in request | A self-declared string does not prove execution origin | Verify credentials and workload bindings |
| Returning different messages to reveal whether an account exists | Assists account enumeration | Design consistent responses, timing, and attempt limits |

Generic responses help reduce disclosure, though they do not replace all protections against account enumeration and credential stuffing. The system also needs rate limiting, anomaly monitoring, and an account recovery process that does not create an authentication bypass.

Whenever you encounter an identifier in an IAM flow, trace three points: who supplied that value, what evidence binds it to the subject, and what the receiving party has verified. Only after establishing the right principal and context should the system evaluate access permissions under the principle of least privilege.
