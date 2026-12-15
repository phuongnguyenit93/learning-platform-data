# Security Key

## 1. Security Keys in an IAM System

A **security key** is typically an external authentication device that a user carries and connects to a computer or phone to log in. In this article, the focus is on keys supporting FIDO/WebAuthn, which use public-key credentials to prove control over the authenticator.

Users may plug in a key via USB or interact via NFC, depending on the device and platform. The connection interface is merely the transport medium; what produces authentication evidence is the protocol and credential being used.

For example, the Harbor admin portal requires users to use a registered key at login. Plugging in an arbitrary USB device is not enough: Harbor must verify a cryptographic response using the public key bound to the right account.

A security key is not a flash drive holding a "shared password" file. In a properly designed FIDO flow, the private key used to generate authentication evidence is managed by the authenticator; the service stores the public key and binding data needed for verification.

## 2. Device, Credential, and Account Are Distinct Objects

| Object | Meaning in the Harbor Example |
|---|---|
| Physical security key | The device the user connects or touches to use |
| Authenticator | The component performing authentication operations and managing keys |
| Credential for a service | Key material and identifier established for that service's scope |
| Credential ID | Identifier helping the service locate the matching credential record |
| Public key | Data allowing the server to verify signatures |
| Private key | Secret data used by the authenticator to create evidence |
| Account | Internal identity to which the credential has been bound |
| Relying Party, abbreviated RP | Service relying on the authentication result |

One security key can serve many accounts or many services depending on its capacity. That does not mean every website receives the same public key or the same global user identifier.

Conversely, an account should be able to register multiple permitted credentials, such as from a primary key and a backup key. A backup key must be registered to the account; having the same manufacturer or form factor does not make it a drop-in replacement for a lost key.

A Credential ID is not proof of possession. Knowing an ID only locates a record; the person logging in still needs to produce a valid cryptographic response for the current request.

## 3. FIDO, WebAuthn, Passkeys, and Other Modes

### 3.1. Role of WebAuthn and Key Communication

Conceptually, a website uses WebAuthn through a client such as a browser; the client coordinates with the authenticator to create or use a public-key credential. With external keys, client–authenticator communication can use FIDO protocols such as CTAP.

Do not write web applications that directly read private keys off the device. Proper integration sits at the protocol APIs and libraries, plus server-side verification.

A device sold as a "security key" may support multiple modes. Check which mechanism the application actually uses:

| Mode | Evidence to Evaluate |
|---|---|
| FIDO/WebAuthn | Public-key credential and WebAuthn ceremony response |
| Device outputting an OTP string | One-time code under the corresponding OTP protocol |
| Smart card or PIV | Certificate, keys, and implemented protocol |
| Key used for SSH | Evidence under SSH protocol and server policy |

A product supporting FIDO does not give all of its modes FIDO properties. In particular, an OTP string typed out by a device is not bound to the website the way WebAuthn is.

### 3.2. Is a Security Key a Passkey?

A passkey is a FIDO credential for passwordless login. Passkeys can be synced across devices or bound to a single device; a security key is one place where a device-bound passkey can be managed. [FIDO Alliance — Passkeys](https://fidoalliance.org/passkeys/).

Therefore, distinguish the physical device from the credential residing on the device. Not every authenticator is a USB key, and not every security-key login is configured as a username-less passkey flow.

When choosing an approach for a system, state requirements clearly regarding syncability, recovery, and key protection. Simply writing "passkey" or "hardware" is not enough to express those requirements.

## 4. Registration and Usage Mechanisms

### 4.1. Registration Binds a Credential to the Right Account

Before using a key to log in, Harbor must establish a trusted binding between the account and the new credential. This is a sensitive operation: if an attacker can add their key to a victim's account, subsequent signature verifications will still succeed.

Conceptual flow:

1. The user satisfies Harbor's conditions permitting adding an authenticator.
2. The server generates a registration request with an appropriate challenge and context.
3. The client prompts the user to use the security key.
4. The authenticator creates a credential for the RP scope per supported parameters.
5. The server verifies the result using a WebAuthn library and chosen policy.
6. The server stores the public key and ownership relationship after all conditions pass.

The challenge ties the result to a server-generated request. In Harbor, challenges are randomly generated, time-limited, and bound to the account, tenant, operation session, and registration purpose.

The server must not accept an arbitrary `accountId` from the client and attach the new credential to that account. The target being modified must come from an authorized context.

### 4.2. Login Answers a Fresh Request

```mermaid
sequenceDiagram
    participant U as User
    participant B as Client or Browser
    participant K as Security Key
    participant S as Authentication Service
    U->>B: Start login
    B->>S: Request authentication options
    S-->>B: Challenge and RP policy
    B->>K: Request use of matching credential
    K->>U: Prompt for interaction or local verification
    U->>K: Touch, enter PIN, or biometric per capability
    K-->>B: Assertion
    B->>S: Submit assertion
    S->>S: Verify and apply account policy
    S-->>B: Login outcome
```

At login, the server verifies an assertion using the registered public key rather than asking the user to send a static secret for comparison.

WebAuthn specifies checking the challenge, origin, RP ID, required flags, and signature during verification. Use a library that executes the full ceremony rather than calling a single signature check over hand-assembled data. [W3C WebAuthn Level 2 — Verifying an Authentication Assertion](https://www.w3.org/TR/webauthn-2/#sctn-verifying-assertion).

A captured assertion is not a reusable credential across logins. Harbor accepts it only within a valid, unconsumed challenge context.

## 5. Touching a Key Differs from User Verification

Two key concepts are:

- **User presence (UP):** an interaction showing a user is present, such as touching the key.
- **User verification (UV):** the authenticator checks a local factor, such as a PIN or biometric.

A simple touch does not prove a PIN or fingerprint was checked. The RP must check the UV flag when policy requires it; setting `userVerification: "preferred"` is not equivalent to requiring UV. [W3C WebAuthn Level 2 — User Verification](https://www.w3.org/TR/webauthn-2/#user-verification).

Consider these configurations:

| Configuration | What to Conclude |
|---|---|
| Password and touch-only key | Can combine knowledge and possession if both mechanisms are properly verified |
| Key and touch interaction only | Does not automatically add another factor from the touch |
| Key using local PIN and server enforcing UV | Can use a multi-factor authenticator per capability and verified contract |
| Touch-only key on a route requiring UV | Must reject or guide the user to an authenticator meeting policy |

A local PIN is used to activate the authenticator, not a password Harbor should collect in a separate web form. UI guidance must help users tell platform prompts apart from requests to type secrets into a fake website.

Local biometrics do not mean the website received a fingerprint image. Nor do they by themselves prove legal identity. If multiple people know the PIN or are enrolled to unlock the authenticator, attributing an action to a distinct human still depends on device management.

A single successful UV also does not automatically prove the user read and approved every detail of a financial transaction. Login authentication and transaction-content approval must be designed per their own requirements.

## 6. Why Can It Resist Phishing Better Than OTP?

### 6.1. Evidence Bound to the Recipient

With passwords or OTPs typed on a fake site, an attacker can capture and relay the data to the real site. A WebAuthn credential is scoped to an RP, and the client mediates interaction against the corresponding origin.

NIST describes WebAuthn as an example of phishing resistance via **verifier name binding**: authentication evidence is cryptographically bound to the verifier's identity. [NIST SP 800-63B-4 — Phishing Resistance](https://pages.nist.gov/800-63-4/sp800-63b.html#phishing).

In the Harbor example, users visit `login.harbor.example`. A look-alike website at `harbor-login.attacker.example` does not become the same RP merely by copying logos and colors.

The design must preserve the relationship among domain, RP ID, and origin. Arbitrarily expanding an allowed-origins list widens the trust boundary beyond intent.

### 6.2. Remaining Risks

Security keys do not close every account-takeover path:

| Risk | Why Separate Controls Remain Necessary |
|---|---|
| Physical key loss | Others could reach the authenticator; protection depends on policy and key capability |
| Compromised endpoint | Attackers can act inside a valid environment or steal post-login sessions |
| Vulnerability on the legitimate origin | Malicious code in the app can affect flows on that origin |
| Stolen session cookie | An issued session can be reused within its session protections |
| Unauthorized key addition | An attacker's credential could be technically valid yet wrongfully bound |
| Weak recovery | A fallback path can bypass the security key's benefits |
| Misconfigured authorization | Properly authenticated users could still access out-of-scope resources |

Phishing resistance of a FIDO flow must not be generalized to the whole system if the system permits falling back to a weaker login path without appropriate controls.

## 7. Attestation and Hardware Trust Levels

### 7.1. What Do You Need to Know About the Device?

There are two distinct questions:

1. Can the current credential generate valid authentication evidence?
2. Was the credential created and protected by an authenticator type meeting organizational requirements?

A successfully registered public key does not by itself fully answer the second question. If an enterprise requires devices from an approved model set or a specific hardware protection level, appropriate policy and evidence are required.

Attestation can help evaluate the provenance or model of an authenticator when supported and properly verified. Do not treat a client-sent device description string as hardware certification.

Harbor may choose a policy without requiring attestation for regular users, while applying a stricter policy for high-risk administrative groups. Without the necessary evidence, the system must not label a key "certified" simply because the browser showed a USB icon.

### 7.2. Do Not Confuse Identifiers

Credential IDs locate credentials. An AAGUID can help identify the authenticator model, but it is neither a user identifier nor a unique serial number for every key.

User-chosen names like "Home key" are management labels only. They carry no proof that the device in use is a backup key, a company-issued key, or a specific hardware model.

If relying on metadata or attestation, operators must define trust sources, update processes, and how to respond when an authenticator model receives an advisory. This is part of lifecycle policy, not a one-time check to forget.

## 8. Discoverable Credentials and Login Experience

Some flows require the user to enter a username first so the server can select allowed credentials. Other flows let the authenticator help locate matching credentials during login, often called using discoverable credentials.

Credential discovery does not replace server-side account ownership checks. Harbor must still map the result to the right account record and check that account's state.

Nor should you assume a key supports every login mode simply because it works as a second factor on one website. Discoverable credential support, UV, credential storage capacity, and platform communication are properties that must be evaluated individually.

Poor UX can make users think a key is broken when in fact they chose the wrong method, used an incompatible platform for the current flow, or timed out. Messages should guide the next step without silently relaxing policy.

## 9. Illustrative Design for Harbor

### 9.1. Scope and Configuration

Harbor uses a shared identity service:

```yaml
relyingParty:
  id: "login.harbor.example"
  allowedOrigins:
    - "https://login.harbor.example"
adminAuthentication:
  requireUserVerification: true
  challengeLifetimeSeconds: 300
  allowPasswordOnlyFallback: false
```

This is a conceptual configuration chosen for the lesson, not a specific library schema or universal WebAuthn timeout requirement.

Tenants share the identity service and therefore cannot rely solely on RP ID for tenant isolation. The server must maintain tenant, account, and credential relationships in data and request context.

Harbor's minimal record might include:

```text
RegisteredCredential
  credential_id
  account_id
  tenant_id
  public_key
  algorithm
  state
  created_at
  last_used_at
  metadata_required_by_validation_library
```

The server does not take `account_id` or `tenant_id` from a client response as proof of ownership. It checks against established records.

### 9.2. Registering a New Key

Harbor permits adding a key only within a context authorized for authenticator management. For an account that already has MFA, an open session cookie is not automatically enough to register anyone's new key.

The process may require reauthentication with an existing method per policy, or an approved onboarding or recovery flow. Permission to register the first key must be described separately; do not pretend an account without an authenticator already passed a check using that authenticator.

After verifying registration, Harbor stores the credential and emits a change notification. If policy requires immediate usage testing, the system can require a separate authentication with the new credential before completing the application workflow.

Final steps must re-check account state and context. If the account was just disabled, a cryptographically valid registration response must not be used to activate access.

### 9.3. Login Verification

The following pseudocode shows responsibility boundaries, not a ready-to-use implementation API:

```text
authenticate(assertion, flowReference):
    flow = loadServerManagedAuthenticationFlow(flowReference)
    require flow is active and not expired

    credential = findCredentialInAllowedAccountAndTenantContext(
        assertion.credentialId,
        flow
    )
    require credential is ACTIVE

    result = webauthnLibrary.verifyAuthentication(
        assertion,
        credential.publicKey,
        flow.expectedChallenge,
        configuredRpId,
        configuredAllowedOrigins,
        flow.validationPolicy
    )

    require result satisfies required user verification and other policy
    require account and credential remain enabled at completion

    atomically consume flow and persist authentication outcome
    create session with the assurance context actually established
```

In a real implementation, the library also needs full metadata and profile checks. Never treat a valid signature as a substitute for the remaining steps.

If signature counter data exists, handle it according to authenticator behavior and library guidance. Do not assume every credential has a strictly increasing counter, or that a single counter value proves a key was cloned. Concurrent requests and anomaly policies must also be considered.

The issued session must reflect the evidence actually established. A principal with a valid session still requires role, tenant, and per-resource permission checks.

## 10. Lifecycle: Backup, Key Loss, and Revocation

### 10.1. Preparing Before Losing Access

A backup key is useful when already registered and stored in a way that reduces the chance of losing it along with the primary key. Putting both keys on the same keyring and losing the whole ring does not solve device loss well.

Each key generates its own credential; there is no need to copy the primary key's private key to the backup key. The system needs a UI letting users see authorized credentials and recent usage times at an appropriate level of detail.

### 10.2. When a Key Is Lost

Harbor's sample process:

1. Identify credentials associated with the reported-lost key within the service's scope.
2. Authenticate the requester via another valid method or policy-compliant recovery.
3. Disable the lost key's credential.
4. Register a replacement method if permitted.
5. Handle sessions, tokens, and incident signals under dedicated policy.
6. Notify and retain an audit trail of changes.

A key used across multiple services may require separate handling at each service. Disabling a credential in Harbor does not automatically remove credentials at another service.

The server does not need to hold the private key to revoke credential usage. It blocks the credential during verification. If status caching exists, publish and control propagation latency across all nodes.

### 10.3. When No Authenticator Remains

Recovery must be planned upfront. OWASP highlights lost factors and MFA changes as critical scenarios needing controlled handling. [OWASP Multifactor Authentication Cheat Sheet — Resetting MFA](https://cheatsheetseries.owasp.org/cheatsheets/Multifactor_Authentication_Cheat_Sheet.html#resetting-mfa).

Do not turn support tickets into an "MFA bypass" button based merely on a caller reading a name or email. High-protection accounts require matching recovery paths.

If a key is reset or credential data on it is wiped, the server's stored public key cannot recreate the lost private key. Resetting, deleting, or managing credentials depends on the device and tooling; there is no single uniform recovery action across all security keys.

Revoking a credential also does not automatically end previously created sessions. Those two effects must be linked by explicit policy and enforcement mechanisms.

## 11. Testing a Security Key Integration

The matrix below suggests test design cases for Harbor:

| Scenario | What to Prove |
|---|---|
| Registered key, valid response, policy satisfied | Creates session for the right account |
| Valid Credential ID but response lacks valid signature | Does not create session |
| Assertion from an old or already-used challenge | Fails context check |
| Valid challenge belonging to another flow or account | Does not transfer authentication across contexts |
| Origin not in allowed list | Rejected |
| Mismatched RP ID | Rejected |
| UP present but UV absent on a route requiring UV | Does not downgrade requirement to allow login |
| Credential disabled on another node | Blocked within published propagation limits |
| Account locked between challenge creation and completion | Does not create a new session |
| Key lacks capability required by flow | Guides to suitable method, keeps policy intact |
| Recovery lacks sufficient evidence | Does not permit registering a replacement key |
| Pre-existing session after credential revocation | Behavior matches dedicated session revocation policy |

Use a passing case as a control. If every response fails because RP ID is misconfigured, you cannot yet conclude the attack tests are working properly.

Logic tests can use test authenticators. Compatibility with USB, NFC, PINs, browsers, and physical devices requires integration testing suited to the deployment environment.

Logs should record correlation IDs, outcomes, and policy versions needed for investigation. Do not log PINs, full sensitive responses, or unnecessary personal data for debugging convenience.

## 12. Misconceptions to Avoid

**"Just plugging in a key proves the account owner."** No. The server must verify evidence from a properly bound credential; policy may also require UV.

**"Touching a key means a fingerprint was verified."** No. A touch may indicate only user presence.

**"Security keys always make every login path phishing-resistant."** No. Check the protocol in use, verifier configuration, and fallback or recovery paths.

**"If the public key leaks, an attacker can log in."** The public key is used for verification, not in place of the private key. However, altering the database to bind an attacker's public key is a separate risk to guard against.

**"If a physical key is lost, there is no way to revoke it."** The server can disable the credential without holding the physical device.

**"Since a security key was used, skip permission checks."** Stronger authentication does not replace authorization. Users may still perform only actions within their granted scope.

A security key delivers value when the entire credential lifecycle is managed properly: binding keys to the right accounts, verifying the ceremony correctly, enforcing per-flow requirements, and handling key loss through a controlled recovery path.
