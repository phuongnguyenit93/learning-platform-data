# Authentication process — Identity Verification Workflow

When someone enters an account name, the system only knows who that person claims to be. To accept this claim, the system must verify evidence bound to that identity: a password, a response from an authenticator device, a signature from a private key, or an authentication result from a trusted party. That processing sequence forms the authentication process.

In IAM, the authentication process connects a managed identity to a specific interaction. It is not merely password comparison, nor does it end at a “login successful” message. The system must know whom the result is bound to, in what context it is valid, how it is maintained, and when reauthentication is required.

## 1. What question does authentication answer?

Authentication checks whether the interacting subject controls the authenticator bound to the claimed identity. NIST describes digital authentication in terms of verifying possession and control of one or more authenticators associated with an account. See [NIST Digital Identity Guidelines — Authentication and Authenticator Management](https://pages.nist.gov/800-63-4/sp800-63b.html).

For example, an application receives the claim “I am account `user-427`”. If the evidence is verified as valid according to policy, the application can create an authenticated context for `user-427`. This does not yet prove that the person currently using the device holds the account owner's legal name in all circumstances, nor does it allow them to read all data.

| Activity | Primary question | Example |
| --- | --- | --- |
| Identification — identity claim | Who does the subject want to be recognized as? | Entering a username or selecting an account |
| Identity proofing — initial identity verification | Which person or organization is the account bound to, based on what evidence? | Registration process and information verification per service requirements |
| Authentication | Does the current subject control the account's authenticator? | Verifying a password and an additional factor's response |
| Authorization | Which actions may this principal perform on which resources? | Allowed to view but not edit invoices |
| Session management | How is the authentication result maintained and terminated? | Validating session cookies, expiration, and revocation |

A person may authenticate successfully yet be denied permission to edit an invoice because they lack authorization. Conversely, a request without a user identity may still be permitted to view a public resource. Therefore, “logged in” and “authorized” are two different conditions.

## 2. Participating components

### 2.1. Subject and claimed identity

A subject can be a user, a process, or a workload. An account name, email, or client ID helps the system select the right identity or authentication mechanism. These are typically identifiers, not secrets sufficient to prove identity.

You should not rely on a display name to correlate security operations because display names can change or collide. Internal contexts typically use a stable identifier such as a subject ID, along with an identity domain or issuer when needed to distinguish multiple sources.

### 2.2. Authenticator and authentication evidence

An authenticator is the means a subject uses to authenticate. Evidence is the data or response that the protocol delivers to the verifying party. Depending on the method, evidence may be a secret sent over a protected channel or a signature proving control of a private key.

| Factor category | Meaning | Examples and caveats to remember |
| --- | --- | --- |
| Something you know | Something the subject knows | Password; can be guessed, leaked, or reused |
| Something you have | Something the subject controls or possesses | Device or security key; possession proof must be verified per protocol |
| Something you are | Biometric characteristic | Typically used within a mechanism with a corresponding device and verifier; not sent directly to a server by default |

Two passwords do not by themselves form two independent factor categories. A biometric action to unlock a device can be part of a multi-factor authentication method, but you must evaluate the complete mechanism and what the verifier actually checks.

### 2.3. Verifier and relying party

The verifier checks the evidence. The relying party is the service that relies on the authentication result to serve the user. In a direct-login application, both roles may reside in the same system. With SSO, an IdP performs authentication and the application receives a result protected according to the protocol.

In addition, there are the account store, authentication policy, login attempt limiting mechanisms, session system, and audit logging. Looking only at the login screen misses most of the server-side process.

## 3. Prerequisite: the authenticator is properly bound to the account

Before login, the system must have a relationship between the account and the authenticator. This is usually the result of registration, account provisioning, device enrollment, or federation configuration.

For example:

- For passwords, the system holds appropriately protected password verification data.
- For public keys, the system holds key information and binds the credential to the account.
- For federation, the application knows which issuers are trusted and which identity binding rules are accepted.
- For workloads, the platform establishes a trust relationship between an approved workload and a machine identity.

If an attacker manages to bind their own authenticator to someone else's account, a subsequent authentication may be technically valid, yet the initial binding was compromised. Therefore, enrollment, authenticator replacement, and account recovery are critical parts of the authentication lifecycle, not unrelated side tasks.

Do not treat knowing an account's email address as sufficient evidence to change a password or enroll a new factor. The verification level for these operations must match the risk of account takeover.

## 4. General authentication flow

A flow may not require the user to enter a username first—for example, a protocol that looks up the account from a selected credential. However, the system still needs to identify the correct identity and verify the corresponding evidence.

```mermaid
flowchart TD
    A[Start interaction] --> B[Receive request and identify identity or credential]
    B --> C[Apply policy and authentication attempt controls]
    C --> D[Collect and verify evidence]
    D --> E{Evidence valid?}
    E -- No --> F[Reject and record event]
    E -- Yes --> G{All authentication requirements satisfied?}
    G -- Not yet --> H[Request additional evidence in pending transaction]
    H --> D
    G -- Satisfied --> I[Complete authentication and create trusted context]
    I --> J[Create session or issue protocol-appropriate result]
    J --> K[Check authorization for each resource request]
```

### Step 1 — Receive request over a protected channel

The client must communicate with the intended service and use appropriate transport protection, typically TLS. On the server side, validate request structure, size limits, and required context. Do not put passwords or tokens in URLs because they can end up in browser history, logs, or referrer headers.

TLS protects communication with the connected endpoint. It does not by itself guarantee the user avoided a phishing site on a different domain that also uses TLS, nor does it eliminate the risk of secrets being stolen from the endpoint device.

### Step 2 — Identify the account or credential

The system looks up the account according to defined identification rules. If multiple organizations or multiple IdPs are allowed, bind to the correct identity domain. Seeing the same display email in two systems does not automatically mean it is the same account.

Client data at this step is still untrusted input. A client sending `userId`, `tenantId`, or `isAdmin` does not make those values authenticated attributes.

### Step 3 — Determine applicable policy

Policy may require a specific method, MFA, reauthentication, or rejection because the account has been disabled. The decision may also depend on the operation type, account status, and evaluated risk signals.

Signals such as network address, new device, or unusual location can assist the decision, but are not by themselves sufficient evidence to establish identity. The system must also control attempt counts to limit credential guessing and abuse of verification resources.

### Step 4 — Verify evidence according to the method

For passwords, use the verification function of the chosen library or identity system based on an appropriate password storage mechanism. Do not store plaintext, do not log passwords, and do not replace password verification with string comparison or a custom fast hash.

For challenge-response, the verifier checks whether the response matches the bound credential and belongs to the right pending transaction. A valid signature over an arbitrary message is not enough: the protocol must bind the message, intended recipient, and context to prevent reuse or misuse of evidence.

For one-time codes, check validity conditions and replay protection according to that mechanism. Do not accept an indefinite code merely because it once matched the account.

### Step 5 — Complete additional requirements

If the password is correct but policy also requires MFA, the current state is only a pending transaction. Do not issue a fully authenticated session and then rely on the UI to prompt the user for the second factor.

A pending transaction needs an expiration time, attempt limits, and binding to both the account and the initiating flow. The request completing MFA must not be able to arbitrarily choose another account or reuse an already completed transaction. Completion marking must prevent two concurrent requests from using the same evidence when the protocol forbids it.

### Step 6 — Create the authenticated context

Once all requirements are met, the server establishes the principal, the authentication methods used, the authentication timestamp, and relevant context. Only verified data or data retrieved from an authoritative source may enter the trusted context.

Illustrative context example:

```json
{
  "subject": "user-example-427",
  "identitySource": "corporate-idp-example",
  "authenticatedAt": "<server-generated-time>",
  "authenticationMethod": "<verified-method>",
  "sessionRef": "<internal-reference>"
}
```

This illustrates internal data, not a token that a client can fabricate to log in. Business permissions must still be determined and enforced by policy; never infer them from a client-supplied field.

### Step 7 — Maintain the result and check access

The application may create a session or use credentials/tokens according to the chosen architecture. Subsequent requests must present valid session maintenance evidence or credentials. After identifying the principal, the server continues by checking authorization for the requested action and resource.

If the verification step cannot complete due to a dependency error, the system must not treat the evidence as valid by default. Distinguish service errors from invalid credentials operationally, while ensuring external responses do not leak unnecessary information.

## 5. How is the authentication result maintained?

### 5.1. Server-side sessions

A web application can store session state on the server side and send the browser an unpredictable session identifier. The browser sends that identifier in subsequent requests; the server looks up the session, checks validity, and attaches the principal to request processing.

After transitioning from unauthenticated to authenticated, the application must issue a new session identifier or rotate it using the framework's mechanism to reduce session fixation risk. OWASP also recommends regenerating the session ID upon privilege-level changes. See [OWASP Session Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html).

Session cookies require appropriate protection settings such as `Secure`, `HttpOnly`, domain/path scoping, and `SameSite` tailored to the application flow. Also enforce CSRF controls for state-changing operations. A single cookie attribute does not replace complete session management or XSS defense.

Sessions need policies for expiration, termination, revocation, and reauthentication. Do not store the raw password in the session for use in later requests.

### 5.2. Credentials and tokens

In a token-based architecture, the target system validates tokens according to their contract. For signed tokens, validation typically includes trusted key source, signature, issuer, audience, and appropriate expiration. For opaque tokens, lookup or validity checking via a configured mechanism may be required.

| Data type | Common role | What must not be inferred |
| --- | --- | --- |
| Session ID | Reference to session state | Having a session ID string does not prove the session is still active |
| ID token in OIDC | Conveys authentication result to the intended client | Does not automatically become a credential accepted by every API |
| Access token | Allows a client to present access rights to a resource server per contract | A valid signature is not enough if audience, issuer, or permissions are wrong |
| Refresh token | Allows requesting new tokens per issuer policy | Not used like an access token to call business APIs |

JWT is a format, not a guarantee that authentication was implemented correctly. Decoding the payload only reads the data; it does not prove the signature, issuer, or intended usage is valid.

Similarly, a validly signed token does not mean the permissions inside the token still match current state. If permissions were revoked or the account was locked, the design must define how and within what timeframe target systems receive that change.

### 5.3. Logout and revocation are not the same operation

Deleting a cookie from one browser only removes the reference in that browser. If the server-side session remains active or a token was copied, access capability may still exist. Distinguish local session termination, IdP session termination, refresh token revocation, and handling of already issued access tokens.

For locally validated access tokens, blocking new token issuance does not immediately invalidate old tokens. Revocation mechanisms may require status checks, blocklists, updated policies, or waiting for expiration according to the documented model. Do not claim “locking an account stops all access immediately” without verifying every credential usage path.

## 6. Example: password, MFA, then invoice access

Suppose user Lan has account `user-427` with role `viewer` in tenant A. Application policy requires a password and an additional factor before creating a full session.

| Time | Event | Application state |
| --- | --- | --- |
| T0 | Lan opens the login page | Unauthenticated |
| T1 | Lan declares the account | Identity claim present, no valid evidence yet |
| T2 | Password is verified | Transaction pending additional factor |
| T3 | Additional factor is valid in the right transaction | Requirements met to complete authentication |
| T4 | Server creates a new session for `user-427` | Authenticated principal established |
| T5 | Lan requests to view tenant A's invoices | Server checks authorization and allows if policy matches |
| T6 | Lan requests to edit an invoice | Server denies because viewer lacks edit permission |

At T2, business endpoints must not treat Lan as having completed authentication. At T6, denying invoice edits does not negate that Lan authenticated properly; that is an authorization decision.

The following pseudocode illustrates separating the two states; it does not replace a complete authentication library or protocol:

```text
beginAuthentication(request):
    validateRequest(request)
    enforceAttemptPolicy(request)
    account = resolveAccountInTrustedIdentityDomain(request.identifier)

    if account is unavailable or account is not eligible:
        recordInternalFailureWithoutSecrets()
        return genericFailure

    if not passwordVerifier.verify(account, request.password):
        recordFailedAttempt(account)
        return genericFailure

    if authenticationPolicy.requiresAdditionalProof(account):
        transaction = createBoundExpiringTransaction(account)
        return additionalProofRequired(transaction.reference)

    return completeAuthenticationWithNewSession(account)

finishAdditionalProof(request):
    transaction = loadAndCheckPendingTransaction(request.reference)
    enforceTransactionAttemptPolicy(transaction)
    verifyAdditionalProof(transaction, request.proof)
    recheckAccountEligibilityAndRequiredPolicy(transaction.account)
    consumeTransactionAtomically(transaction)
    return completeAuthenticationWithNewSession(transaction.account)
```

Validation functions in the completion branch must halt when a condition is invalid, rather than proceeding to create a session. The “additional proof required” state only grants permission to continue the authentication transaction, not permission to call invoice APIs.

The non-existent account branch and wrong password branch in the pseudocode must be implemented so they do not create an easily exploitable account enumeration channel via response content, status codes, or clear timing differences. Handling may include appropriate dummy verification work; this must be balanced with resource limits and anti-abuse controls, rather than merely adding a fixed delay.

## 7. When authentication is performed via SSO

In federated login, the application does not necessarily see the user's password or authenticator. The IdP performs verification and returns a result according to the federation protocol.

High-level flow:

1. The application creates a login transaction and redirects the user to the configured IdP.
2. The IdP authenticates according to its policy or evaluates an existing authentication session.
3. The application receives the response and verifies validity, issuer, and binding to the initial transaction.
4. The application maps the subject from the trusted source to an appropriate account.
5. The application creates a local context or session and enforces its own authorization.

With OIDC or SAML, verification details depend on the protocol, client type, and profile used. Use a maintained library configured according to the contract, rather than accepting a JSON object containing an `email` field or an assertion merely because it contains the expected username.

SSO does not mean “trust every user from any IdP”, nor does it automatically grant tenant permissions. If the application requires a specific authentication level or sufficiently recent authentication time, it must verify the result and semantics that the IdP actually guarantees. Do not arbitrarily interpret a claim name as proof that MFA was used.

Account linking must also be governed. Simply seeing two matching emails is not sufficient basis to merge accounts from two issuers. An identity mapping flaw can lead to account takeover even when authentication at each IdP works properly.

## 8. Reauthentication, step-up, and account lifecycle

### 8.1. Why is reauthentication needed?

An authentication result has a timestamp and a context. A user who logged in hours ago does not automatically prove that the person currently interacting still controls the authenticator, especially if a device was left unattended or a session was stolen.

The application may require reauthentication before changing authenticators, updating recovery information, elevating privileges, or performing sensitive operations. The requirement must match the risk and chosen method; do not turn every request into a fresh password prompt.

Step-up authentication is requiring additional evidence to meet a higher requirement for a context or operation. After step-up, the user still only holds the permissions granted by policy. A successful MFA check does not automatically turn a viewer into an administrator.

### 8.2. Authenticator changes and loss

When a device is lost, a password is leaked, or credential theft is suspected, the system needs proper recovery and invalidation workflows. Enrolling a new factor must be controlled because it can grant long-term access to whoever enrolls it.

Changing a password, removing a factor, locking an account, and logging out can affect existing sessions differently. Policy must clearly state the expected impact, then test it using sessions or tokens issued before the change.

Removing permissions when changing teams or leaving an organization must also be coordinated with target systems. Authentication is part of the identity lifecycle; it does not replace provisioning, entitlement revocation, or privilege reviews.

## 9. User authentication and workload authentication

The principle of “verifying evidence bound to an identity” applies to both humans and machines, though the implementation differs.

| Context | Evidence example | What must be established |
| --- | --- | --- |
| Interactive user | Password, authenticator device, or public-key method | Subject, MFA requirement, session, and recovery |
| Application calling an API | Client authentication or protocol-based credential | Which client, which audience, expiration, and scope |
| Platform-managed workload | Verified workload attestation, certificate, or short-lived token | Which workload receives the machine identity and which resources it may call |

Do not force automated jobs to use an employee's personal account and then disable MFA for that account. Use a machine identity with an owner, least privilege, and appropriate credential issuance/revocation mechanisms.

A shared-secret API key can help identify a caller under the service's model, but once copied, the recipient typically cannot distinguish the legitimate holder from someone who obtained the key. That credential does not by itself prove a specific user is present. Understand the evidence type and its limits before using the result for sensitive decisions.

## 10. Failure handling and event logging

### 10.1. External response and internal diagnostics

Login errors should avoid unnecessarily disclosing whether an account exists, is locked, or had the wrong password. The system still needs sufficiently clear internal reasons for operations and investigation. OWASP recommends handling messages and response differences to reduce account enumeration risk; see [OWASP Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html).

For example, a generic response may be “Unable to complete authentication with the provided information”. Internal logs can classify wrong credential, expired transaction, disabled account, or unavailable dependency. The level of detail returned to users must balance security and supportability, without exposing internal causes directly to every caller.

### 10.2. Attempt limits and anti-abuse

Mechanisms may include limits by account, access source, device, or overall behavior. Do not rely solely on IP address because many people may share a network address, while an attack may come from many sources.

Locking accounts too easily can be abused to block legitimate users. Appropriate retry, support, alerting, and recovery policies are required. In particular, sending MFA notifications or verification codes must also be controlled to curb abuse and nuisance.

### 10.3. Audit content

Useful events include authentication start and completion, failures, limit breaches, adding/removing authenticators, account recovery, and session revocation. Each event needs a timestamp, service source, correlation identifier, and principal if reliably established.

Do not log passwords, still-valid one-time codes, private keys, session cookies, or bearer tokens. Device information and network addresses also require access control and retention aligned with their intended use.

If login succeeds but session creation fails, the system must not tell the client that an active session exists. If auditing is required for a sensitive operation, behavior when audit logging is unavailable must be clearly defined rather than silently skipped.

## 11. Common misconceptions

**“Knowing the username means the user is authenticated.”** A username only selects an identity; evidence of controlling an authenticator is what must be verified.

**“If the password is correct, a session can be created even if MFA is not done.”** When policy requires MFA, that is only a partially authenticated state. Business APIs must wait until all requirements are completed.

**“Any token from the IdP works on every API.”** The recipient must validate the token's issuer, intended audience, type, and purpose according to its contract.

**“Once login succeeds, permission checks are no longer needed.”** Authentication establishes a principal; authorization still evaluates action, resource, tenant, and relevant conditions for every access.

**“MFA prevents every form of account takeover.”** Effectiveness depends on the method, enrollment/recovery, protocol bindings, and session protection. A stolen session or a weak recovery path can still lead to unauthorized access.

**“Deleting the cookie revokes all access.”** You must account for server-side sessions, issued tokens, other devices, and sessions at federated systems.

**“Using a good library means there is no need to inspect the flow.”** Libraries implement protocols, but trust configuration, account mapping, MFA requirements, and session lifecycle remain the responsibility of the integrating system.

## 12. How to read and design an authentication process

When reviewing a flow, trace the identity claim, the source of evidence, where verification happens, and where the principal is established. Identify what is trusted before and after each step. If a client-supplied value can turn directly into a principal or permission attribute, a trust boundary may be bypassed.

Next, separate pending state from completed state. Check whether the transaction is bound to the right account, expires, and can be replayed. Verify whether failures at any step can cause the system to issue a session unintentionally or misuse evidence from another transaction.

Finally, follow the authentication result through to resource requests and up to revocation. A complete process must connect four tasks: verifying evidence, creating a trustworthy context, maintaining the result within proper bounds, and terminating access capability according to policy. A clear boundary between authentication and authorization enables IAM to fulfill each responsibility without assuming a single successful login solves every access problem.
