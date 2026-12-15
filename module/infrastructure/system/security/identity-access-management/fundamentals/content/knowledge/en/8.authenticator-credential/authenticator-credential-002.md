# What Is a Credential?

When logging into an application, a user may enter a password, use a passkey, or prove control over a private key. When calling an API, a service may present an access token or use a digital certificate during authentication. These mechanisms are often described using the word **credential**, yet they do not share the same structure, verification method, or protection requirements.

In IAM, understanding credentials helps distinguish data used to identify an account from evidence accepted by the system to establish trust. This distinction directly affects login, MFA, session management, account provisioning, and workload access.

## 1. Two Common Uses of the Term "Credential"

In everyday technical communication, **credential** is often understood broadly as information or means used to authenticate when interacting with a system. As a result, we encounter phrases such as "database credentials," "API credentials," or "username/password credentials."

In NIST's digital identity model, the term has a more specific meaning: a credential is an object or data structure that authoritatively binds an identity, via an identifier, to at least one authenticator possessed and controlled by a subscriber; the binding may also include additional attributes. This is the usage presented in the glossary of [NIST SP 800-63B-4](https://pages.nist.gov/800-63-4/sp800-63b.html#def-credential).

The two usages differ in scope. When implementation documentation calls a password a credential, it may be referring to the data used to log in. When describing architecture, you must also clarify which account that data is bound to and which party is responsible for that binding.

For example:

```text
Operational phrasing:
    "Rotate the database account credential."

Questions to clarify:
    Which password should be rotated?
    Of which principal?
    In which database system?
    Which applications are using it?
    When does the old value expire?
```

Another important point: credentials do not appear only in user authentication. [RFC 6749, Sections 1.4 and 1.5](https://www.rfc-editor.org/rfc/rfc6749.html#section-1.4) refer to an access token as a credential for accessing protected resources, and a refresh token as a credential used to obtain access tokens. Therefore, you should not define a credential as "a user's password" or "something that always proves a human logged in."

In this article, the term credential is used consistently with this engineering context, and when precision is needed, the article will distinguish separately among secrets, authenticators, binding records, and tokens.

## 2. Distinguishing Related Concepts

| Concept | Question Answered | Example | What Not to Infer |
| --- | --- | --- | --- |
| Identity | Who or what is the subject modeled by the system? | Employee, order-processing service | Having an identity record does not mean it has been authenticated |
| Identifier | Which subject is the system selecting or referencing? | User ID, username, client ID | Knowing an identifier does not prove control of the account |
| Authenticator | What means does the subject use during authentication? | Password, device holding an authentication key | Having a device does not imply all protocol conditions were met |
| Authentication secret | Which secret value needs protection? | Password, private key, OTP seed | Not every component of a credential is secret |
| Authenticator output | Which value is generated or provided for an authentication attempt? | Current OTP, signature over a challenge | An output is not necessarily the underlying secret |
| Credential | Which binding or authentication credential is accepted in this context? | Record binding a key to an account; token in an access context | The label "credential" alone does not specify how to verify it |
| Authorization | What is the subject allowed to do on which resource? | View invoices of tenant Alpha | Successful authentication does not automatically grant all permissions |

The email `linh@example.test` is usually an identifier or contact attribute. It can help the system look up Linh's account, but someone who knows that address has not proven they control the account.

Similarly, `client_id=report-service` is usually not a secret. It states who the client claims to be; the client authentication method determines what evidence is required.

A field named `credentialId` is also typically a reference identifier. If an application receives this ID and immediately grants login, it has confused a credential identifier with authentication evidence.

## 3. Credentials Bind Trust to a Context

A credential has value because of a verification mechanism and a trust relationship, not because its data looks complex.

When describing a credential, at a minimum you need to answer:

1. **Subject:** Which user, device, client, or workload is the credential bound to?
2. **Issuer or binding authority:** Which party confirms that the credential belongs to that subject?
3. **Verification method:** Checking a secret, signature, challenge, or state lookup?
4. **Scope of use:** Which service, relying party, or purpose is it valid for?
5. **Validity:** Is it active, unexpired, and unrevoked?
6. **Evidence required:** Is merely holding a bearer value enough, or must key control be proven?

For example, a public key does not by itself state which account is allowed to use it. The server needs a properly established binding between that public key and the corresponding account.

A certificate with a valid signature from a CA is also not automatically accepted by every application. The application must have a policy trusting that CA, accept the certificate type, and verify the intended purpose and related constraints.

Responsibilities can be visualized in the following diagram:

```mermaid
flowchart LR
    A["Account or principal"] --> B["Managed credential binding"]
    B --> C["Verification method and state"]
    D["Subject uses authenticator"] --> E["Evidence for authentication attempt"]
    C --> F["Verifier checks"]
    E --> F
    F --> G["Authenticated context"]
    G --> H["Permission check on resource"]
```

Evidence accepted for one system is not necessarily valid in another system. "Valid credential" must always be paired with the question "valid to which verifier and for what purpose?".

## 4. Common Types of Credentials

### 4.1. Username and Password

In password-based applications, the username helps look up the account; the password is the secret used in authentication. The server keeps verification data bound to the account instead of keeping the original password in readable form.

Conceptual example:

```text
Account:
    subjectId = user-1042

Verification data:
    type = PASSWORD
    password verifier = protected derived data
    state = ACTIVE

Login attempt:
    look up account
    verify password using an appropriate mechanism
    check account state and additional requirements
```

You should not equate a credential with a username/password string pair. Doing so makes the design hard to extend to multiple authenticators, passkeys, or workloads that do not log in with passwords.

### 4.2. OTP and OTP Generation Secrets

With TOTP, an authenticator app generates time-based codes from a shared secret. You must distinguish:

- **Seed:** The long-lived secret used to generate codes.
- **Current OTP code:** The short-lived output used in a single authentication attempt.
- **Binding record:** Data indicating which seed or authenticator is bound to which account.

A QR code used to enroll TOTP usually contains enough information to set up the code generator. Therefore, leaking the enrollment image can expose future code-generation capability, not just a single current OTP.

Two consecutive codes generated from the same seed are not two independent authentication factors. They are two outputs of the same mechanism.

### 4.3. Public Key, Private Key, and Digital Certificates

With asymmetric cryptography, the subject keeps the private key to produce evidence; the verifying party uses the corresponding public key to verify it.

An X.509 certificate contains information about the subject and the public key, signed by a certificate issuer. The structure and certificate chain verification are described in [RFC 5280](https://www.rfc-editor.org/rfc/rfc5280.html).

Two tasks must be separated:

```text
Certificate verification:
    Which subject did a trusted party bind the public key to?
    Does the certificate satisfy the acceptance policy?

Proof verification:
    Does the communicating party control the corresponding private key?
    Is the proof bound to this specific communication?
```

A copy of a public certificate is not enough to prove control of the private key. If an application merely accepts a certificate file and allows login, it may be skipping the most important part of the proof.

A private key must not be sent to the verifier like a password. The protocol uses the key to generate evidence, such as a signature bound to an appropriate challenge or transcript.

### 4.4. Passkeys and Public-Key Credentials

In WebAuthn, a public-key credential has a key pair bound to a relying party. The server uses registration data and the public key to verify evidence during authentication. `Credential ID` helps reference the credential; it does not replace the signature or protocol checks. These concepts are defined in the [WebAuthn specification](https://www.w3.org/TR/webauthn-3/).

For example, the server does not conclude "authenticated" simply because the client sent back the right `credentialId`. It must also verify the response using the proper library and protocol flow, including the challenge and relying party context.

Unlocking via biometrics or PIN may happen locally on the device. The application should not infer that it received the user's fingerprint sample simply because the login used a passkey.

Nor should you assume every passkey exists on only a single physical device. Credential management or synchronization depends on the authenticator type and deployment environment.

### 4.5. API Keys and Client Secrets

An API key or client secret may be a long-lived secret of a client or workload. Simply calling it a "key" does not determine whether it is used only for identification, for authentication, or directly to authorize access.

One provider may make a key ID public to select a record while keeping the secret portion private. Another provider may issue a single bearer string. You must read the system contract rather than inferring secrecy from a field name.

When one credential is shared by multiple applications, the system has difficulty identifying who performed an action and revoking a single application independently. Therefore, binding credentials to the right workload is part of the identity model, not just a matter of secret naming.

### 4.6. Access Tokens, Refresh Tokens, and Session Tokens

An access token serves resource access within its granted scope and lifetime. A refresh token is used with the authorization server to obtain access tokens; it is not something sent to every API in place of an access token. This distinction is made in [RFC 6749](https://www.rfc-editor.org/rfc/rfc6749.html#section-1.5).

A session token maintains the association between requests and an established session. In designs using bearer session tokens, whoever holds a valid value can use the session under conditions accepted by the server.

These token types may be credentials in an operational sense, but they do not serve the same purpose. Do not use an access token for one API as login evidence for another application without a protocol and verification policy designed for that purpose.

The name "JWT" only indicates a token representation format. It does not by itself tell you whether the token is used for login, resource access, or session maintenance. Signed data is also not automatically encrypted for confidentiality.

## 5. A Credential Is Not Necessarily a Secret

Within an authentication mechanism, components may have different protection requirements:

| Component | Needs to Be Kept Secret? | Other Important Requirements |
| --- | --- | --- |
| Username or reference credential ID | Usually not designed as an authentication secret | Protect privacy and avoid mapping to the wrong account |
| Password | Yes | Limit guessing, leakage, and reuse |
| OTP seed | Yes | Protect future code-generation capability |
| Private key | Yes | Protect signing or key-usage capability |
| Public key or certificate | Usually no | Protect integrity, binding, and trust source |
| Bearer access token or session token | Yes in a bearer usage model | Limit scope, lifetime, and where it is presented |
| Server-side password verifier | Must be protected | Can be used for offline guessing attacks if leaked |

"Not secret" does not mean "needs no protection." An attacker who replaces the public key in Linh's record with their own public key can cause the application to accept evidence generated by the attacker themselves.

Conversely, "already hashed" does not mean the data can be put into public logs. Password verifiers still need protection because they can enable offline password guessing.

You must also distinguish the raw secret from the right to use the secret. An application may be unable to read a private key inside an HSM yet still have permission to ask the HSM to sign. If the permission to invoke the signing operation is compromised, an attacker can generate evidence even without extracting the key.

## 6. Credential Registration and Usage Process

### 6.1. Establishing the Binding

Suppose Linh has account `user-1042` and wants to add a new credential. The server must determine whether the request to add a credential was initiated by Linh or an authorized administrative process.

A conceptual flow:

1. Verify the subject performing the add-credential operation.
2. Check the policy allowing registration of that credential type.
3. Execute the registration procedure for that credential type.
4. Verify the required registration evidence or data.
5. Record the binding with the right account, scope, and state.
6. Log the event and notify according to policy.

If the first step is skipped, someone who knows a user ID could register their own key to another person's account. Subsequent authentications would still have valid signatures, but the initial binding would be wrong.

Registering an additional credential is a sensitive operation. Simply having an existing session is not always enough to permit adding a long-lived login method; the application needs a level of verification suited to its policy.

### 6.2. Verification on Use

When a credential is used, the application must verify the right type of evidence and check applicable conditions. The flow below is architectural pseudocode only:

```text
authenticate(request):

    candidate = identifyCredentialUsingProtocol(request)
    if candidate is absent:
        rejectWithoutDisclosingUnnecessaryAccountDetails()

    if accountIsDisabled(candidate.subjectId):
        reject()

    if credentialIsInactiveOrExpired(candidate):
        reject()

    if requestContextIsNotAccepted(candidate, request):
        reject()

    result = verifierFor(candidate.type).verify(request, candidate)
    if result is not valid:
        recordFailedAttemptWithoutSecrets()
        reject()

    enforceRequiredAuthenticationPolicy(result)
    return authenticatedContext(candidate.subjectId, result)
```

`identifyCredentialUsingProtocol` does not mean every protocol receives a credential ID from the client. Passwords, certificates, tokens, and passkeys have different ways of selecting verification data.

The snippet is also not instructions for writing cryptographic algorithms yourself. Verification must use appropriate protocol implementations and libraries.

### 6.3. Permission Decisions After Authentication

Suppose Linh authenticates successfully and then requests to view someone else's payroll sheet. The system must still check Linh's permissions on that resource.

```text
Credential accepted
    → establish principal and authentication context
    → check membership, roles, or permission attributes
    → check resource and action
    → allow or deny
```

When Linh switches from tenant Alpha to Beta, her login identity may remain unchanged, but permissions must be evaluated within the new tenant. Do not use a valid credential as a reason to bypass tenant boundaries.

## 7. Credential Lifecycle Management

A credential has its own lifecycle separate from the account and session. An account may have multiple credentials, and one credential can be revoked while others remain permitted for use.

An illustrative state model:

```text
PENDING → ACTIVE → SUSPENDED
              ↘ REVOKED
              ↘ EXPIRED

SUSPENDED → ACTIVE only through an authorized process.
REVOKED does not automatically return to ACTIVE.
```

This is a model for an illustrative application, not a mandatory set of states for every standard.

Events that typically must be handled include registration, activation, expiration, suspension, suspected secret exposure, device loss, replacement, and revocation. A new credential should have its own binding and audit trail; do not simply overwrite the old value and lose history.

For example, when Linh loses a security key:

- Mark that key's credential as no longer accepted.
- Verify Linh through an appropriate recovery method.
- Register a replacement credential.
- Review sessions and tokens issued from previous authentications.
- Record the event for investigation if there are signs of unauthorized use.

Revoking a credential does not automatically ensure every issued session or token becomes invalid immediately. The application must separately design session termination, token lifetimes, state-checking mechanisms, and acceptance windows for old information.

Similarly, removing a credential from an admin UI is insufficient if the verifier still accepts a stale record in cache.

## 8. Store According to Usage, Not One Formula for Every Type

### 8.1. Passwords

The server generally does not need to recover the original password to log a user in. Therefore, passwords must be processed using a dedicated password derivation or hashing mechanism with a salt and appropriate cost parameters, rather than storing plaintext or using a single pass of a fast hash.

The [OWASP Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html) explains how to protect password verification data and how it differs from reversible encryption. When implementing, choose settings appropriate for the environment rather than copying a fixed cost value across all systems.

### 8.2. OTP Seeds and Secrets the System Must Reuse

The verifier for a shared-secret OTP mechanism must be able to use the seed to verify codes. Storing only a one-way hash and deleting the seed without an alternative design will prevent the verification mechanism from working.

Secrets that must be reused typically need protection via encryption or a key/secrets management service with restricted access. The protecting key also needs its own policy; leaving the decryption key alongside data readable by every component undermines the purpose of encryption.

### 8.3. Private Keys and Workload Credentials

Private keys can be kept in a key store, HSM, or corresponding protected environment. Both the permission to read/export the key and the permission to request key-usage operations must be controlled.

Application secrets should not reside in source code, logs, configuration snapshots, or files shared with many people. Issuance, usage, rotation, and revocation of secrets must be tied to a clear owner; this scope is discussed in the [OWASP Secrets Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Secrets_Management_Cheat_Sheet.html).

If a design uses workload identity to obtain short-lived credentials, you must still protect how the workload proves its initial identity and the scope granted. Short lifetimes change the risk window; they do not eliminate all protection requirements.

### 8.4. Public Keys, Certificates, and Metadata

Public keys may not need encryption for confidentiality, but binding records must be protected against unauthorized modification. Certificates must be checked within the context of a trust policy, not merely checked that the file is readable.

Metadata such as owner, state, and revocation timestamp also carry security impact. An attacker changing `REVOKED` to `ACTIVE` can allow a revoked credential to be used again.

## 9. Record Model for Managing Credentials

A credential management record can separate metadata from verification material. The following example is an illustrative application schema, not a standard format:

```json
{
  "credentialId": "cred-demo-203",
  "subjectId": "user-1042",
  "type": "PUBLIC_KEY",
  "state": "ACTIVE",
  "boundAt": "2026-01-15T09:00:00Z",
  "expiresAt": null,
  "verifierMaterialRef": "public-key-record-demo-203",
  "boundBy": "registration-flow",
  "version": 3
}
```

In this example:

- `credentialId` is the management record ID, not a secret for logging in.
- `subjectId` is the bound principal.
- `type` determines the appropriate verification mechanism.
- `verifierMaterialRef` references data the server needs, such as a public key; it is not a requirement to store private keys on the server.
- `expiresAt: null` is appropriate only if the credential type and application policy allow no fixed expiration time.
- `version` supports change management, though it does not by itself create an instant revocation mechanism.

Do not create a generic `value` field and store everything—from passwords to public keys and refresh tokens—the same way. Different data types have different protection requirements, lifetimes, and verification methods.

If the application supports multiple issuers or identity domains, subject and credential identifiers must avoid collisions across domains. A string `user-1042` from two independent sources does not automatically prove it is the same person.

## 10. User Credentials and Workload Credentials

Both an employee and a background service can be principals, yet how their credentials are issued and used usually differs.

| Aspect | User | Workload |
| --- | --- | --- |
| Subject | Individual in an application context | Service, job, agent, or application |
| Usage pattern | Can involve interactive confirmation | Usually must be automated |
| Examples | Password, passkey, security key | Client secret, certificate, short-lived credential |
| Recovery | Verify the account owner | Verify the workload and re-issuance authority |
| Traceability | Who logged in and acted? | Which workload, which environment, which deployment version? |

Do not let a report-export job use an operator's personal account password. When that person leaves or changes their password, the job can break; if the job is compromised, it is hard to distinguish the job's actions from the person's actions.

Instead, design a dedicated principal for the workload and grant credentials and permissions as needed. When a workload performs work on behalf of a user, keep the workload identity and the user's delegation context distinct; do not merge both concepts into a single shared account.

Permission to manage credentials must also be separated from permission to use credentials. A service allowed to call an API should not thereby be allowed to issue additional credentials for itself.

## 11. Misconceptions That Easily Lead to Flawed Designs

### "Having a username is enough to prove identity"

A username selects the account. Authentication evidence comes from a mechanism accepted by the system. Do not turn a user ID, email, or client ID into a secret merely by hiding it from the screen.

### "Every credential must be a secret string"

Certificates and public keys show that public components play an important role. Keep the right parts secret while protecting the integrity and bindings of the remaining parts.

### "A valid credential means the right real-world person"

Authentication typically proves control over a means bound to an account, under the assumptions of the protocol. How confidently the system knows which real-world person owns that account also depends on identity proofing and account management processes. Someone who steals a credential can also produce a usage that the system accepts.

### "Two credentials equal MFA"

MFA depends on factor categories and how they are used, not merely the number of records. A password and a PIN both belong to the knowledge category; a certificate and its private key are parts of one mechanism, not automatically two independent factors.

### "Changing a password logs out all sessions"

This depends on session and token management design. Rotating a long-lived secret and invalidating previously granted access are related operations, not identical ones.

### "Signed data is safe to make public"

A signature helps verify integrity and origin under a trust relationship. It does not guarantee that the data is encrypted, non-sensitive, or safe from misuse.

### "Credential recovery is just a convenience feature"

A recovery process that lets an attacker bind a new credential to an account undermines even strong login mechanisms. Recovery, adding authentication methods, and binding administration must all be inside the security design scope.

## 12. End-to-End Example in an IAM System

Suppose a system has three entities:

```text
Employee Linh:
    principal = user-1042
    credential A = password
    credential B = public-key credential used for login
    membership = employee of tenant Alpha

Report export service:
    principal = workload-report-7
    credential = certificate/key for service authentication
    permissions = export reports granted within a specific scope

Linh's browser session:
    session = session-demo-9
    created after a successful authentication
```

When Linh logs in with her public-key credential, the application verifies the evidence and establishes the context for `user-1042`. When Linh views an Alpha report, the application checks her membership and permissions for that report.

When the report export service calls an API, the API verifies the workload's principal and checks the workload's permissions. If acting on Linh's behalf, verified delegation context must be added; do not automatically assume all of Linh's permissions just because Linh's name appears in the payload.

When Linh loses her device, an administrator revokes credential B. The account, credential A, and the existing session do not necessarily share the same state. Each must be handled according to policy: one credential may be revoked, the account locked, certain sessions terminated, or reauthentication required.

A clear IAM design will always be able to answer: **which principal does the credential belong to, how was the binding established, what evidence must be verified, in what scope is it accepted, and when does the credential cease to be trusted?** Those answers connect the concept of a credential to the entire identity and access lifecycle.
