# Credentials in Authentication: Authentication Evidence and Secure Lifecycle Management

An IAM account can be created from an HR record, linked to the right employee, and granted the right permissions. Yet to use the account, the user or application must **prove control over the declared identity**. The evidence and mechanism used to prove this are called a **credential**. A credential can be a password, cryptographic key, passkey, certificate, API key, or token, depending on the subject and protocol.

Credentials sit at the core of **Authentication**, yet follow a different lifecycle than identity records, accounts, and entitlements. A departing employee may already have SSO locked yet still hold an active Personal Access Token (PAT) in an external application. Conversely, changing a password does not necessarily invalidate already-issued access sessions. Therefore, IAM must manage credentials from **enrollment, issuance, protection, usage, replacement, and recovery through revocation**.

This lesson belongs to the **Authentication** chapter of the **SECURITY_IDENTITY_ACCESS_MANAGEMENT_IDENTITY_LIFECYCLE** module, covering identity lifecycle management under **Joiner–Mover–Leaver (JML)**: verification, account creation, access provisioning and review, through revocation upon role changes. Content connects **IdP, SSO, SCIM, RBAC/ABAC, service accounts, auditing**, and reducing residual access.

After this lesson, learners can:

- Distinguish **credential**, **authenticator**, **identity**, **account**, **authentication factor**, **session**, and **entitlement**.
- Explain how different credential types prove control over an identity, along with exposure or spoofing risks.
- Compare passwords, OTPs, push, passkeys/WebAuthn, certificates, and machine credentials at the IAM design level.
- Describe how credentials are issued, bound, replaced, recovered, and revoked across Joiner–Mover–Leaver events.
- Design principles for secret storage, MFA, phishing resistance, handling still-live sessions/tokens, and retaining audit evidence.

## 1. What is a Credential?

In authentication, a **credential** is an object or piece of information used by a party to provide evidence of control over an identity or to participate in an authentication protocol. The exact meaning varies by protocol: some systems use the term credential for a secret key, while others use it for a key pair, certificate, or an object registered with an identity provider.

To be clear, separate three roles:

1. **Claimant**: the user or workload claiming to be an identity.
2. **Verifier**: the component checking the authentication evidence, typically at the IdP or authentication service.
3. **Authenticator**: the means controlled by the claimant to generate or present evidence, such as a security key, OTP generator app, or device holding a private key.

For example, employee Lan uses a passkey to log in. The authenticator on her device holds the **private key** and signs a challenge issued by the service. The server has the registered **public key** to verify the signature. The service does not need to know the private key and does not authenticate Lan merely because her email appears on screen.

**Having a valid credential does not mean being permitted to access every resource.** After authentication, the system still must verify account status, roles, attributes, policies, and target resource permissions.

### Terms not to conflate

| Term | Question Answered | Example |
| --- | --- | --- |
| **Identity / subject** | Who is the subject? | `subjectId=person-1042`. |
| **Account** | Which access object does the subject have in a system? | IdP account or SaaS account. |
| **Authenticator** | Which means generates authentication evidence? | Security key, phone holding passkey, TOTP app. |
| **Credential** | Which information/key/certificate is used in the protocol? | Password, private key, API key, client certificate. |
| **Authentication** | Does the evidence prove control over the declared identity? | Checking password and second factor; verifying WebAuthn signature. |
| **Authorization** | What is the authenticated subject allowed to do? | Allowed to read a report based on role or attributes. |
| **Session / access token** | State or bearer object used after an authentication/grant? | Session cookie, OAuth access token. |
| **Entitlement** | What permission is granted? | Report view permission, admin group membership. |

A **session cookie** or access token acts as a **bearer** credential when merely presenting it grants use; however, its issuance usually happens *after* an authentication flow. Therefore, both login credentials **and** tokens/sessions that allow continued post-login access must be managed.

## 2. Authentication Factors and Credential Types

Authentication factors are commonly described as:

- **Something you know**: information to remember, such as a password or PIN.
- **Something you have**: an object or device holding keys/evidence, such as a security key, authenticator app, or device holding a passkey.
- **Something you are**: biometric characteristics used to verify the person using a device, such as a fingerprint or face.

**MFA (Multi-Factor Authentication)** requires evidence from appropriate independent factors per policy. Two different passwords do not automatically become MFA simply because they must be entered twice. A TOTP code is typically a possession factor, but if the seed is stolen and cloned, an attacker can generate codes just like the user.

### Comparison of common methods

| Method | How It Proves | Strengths | Risks and Notes |
| --- | --- | --- | --- |
| **Password** | Proves knowledge of a shared secret. | Ubiquitous, easy to deploy in many systems. | Phishing, reuse, credential stuffing, guessing, and verifier leaks. |
| **TOTP** | One-time code computed from secret seed and time. | Works when the device lacks Internet connectivity. | Seed can be cloned; codes can be phished in real time; requires clock and seed protection. |
| **SMS/voice OTP** | Code sent to a phone number. | Accessible. | SIM swap, call/SMS forwarding, telecom interception, or phishing; generally weaker than phishing-resistant methods. |
| **Push approval** | User confirms a challenge in an app. | Convenient; can include context info and number matching. | Fatigue/bombing and accidental approval; depending on design, can still be phished. |
| **Passkey/WebAuthn** | Authenticator signs challenge bound to relying party/origin using private key. | Phishing-resistant via domain binding; no secret shared with websites. | Requires handling device loss, passkey sync/recovery, and appropriate device policies. |
| **Client certificate / mTLS** | Proves possession of private key bound to a certificate. | Suited for machines, apps, or users in managed environments. | PKI lifecycle, private keys, expiration, trust, and revocation must be controlled. |
| **API key/PAT** | Presents a secret string or token to an API. | Common for integrations and automation tools. | Easy to copy/leak, overly broad scopes, hard to track ownership and expiration. |
| **Workload identity token** | Credential issued based on workload identity and context. | Reduces long-lived secrets, enables automated rotation. | Must control issuer, audience, trust, lifetime, and workload permissions. |

**Biometrics are not necessarily the credential sent to the server.** In many passkey deployments, Face ID/fingerprint only unlocks usage of the private key **locally on the device**; the server receives a cryptographic signature, not fingerprint/face templates. This distinction matters for both security and privacy.

## 3. How Are Credentials Used to Authenticate?

### 3.1. Password login

Simplified flow:

~~~mermaid
sequenceDiagram
    participant U as User
    participant C as App / browser
    participant I as IdP / verifier
    U->>C: Provide identity and password
    C->>I: Send authentication data over protected channel
    I->>I: Check against securely stored password verifier
    alt Valid and policy requires MFA
        I-->>C: Request additional factor
        C->>I: Respond to MFA challenge
    end
    I-->>C: Authentication result or denial
~~~

The server **should not store plaintext passwords** for direct comparison. Systems are designed to store a **password verifier** using a slow password hashing algorithm with per-password salt and proper cost parameters, such as Argon2id or mechanisms recommended by current standards and platforms. Passwords must also never be written to access logs, APM traces, message queues, or debug dumps.

Additional measures: blocking common/breached passwords per policy, rate limiting, anomalous login detection, appropriate MFA, TLS channels, and secure recovery flows. Do not rely solely on forced periodic password rotation as a protection measure, especially without evidence of compromise or corresponding risk policy.

### 3.2. Passkey/WebAuthn login

WebAuthn uses **public-key cryptography** and does not require websites to receive private keys.

~~~mermaid
sequenceDiagram
    participant U as User
    participant B as Browser / client
    participant A as Authenticator
    participant I as IdP / relying party
    I-->>B: Challenge + RP ID + options
    B->>A: Request authentication for RP
    A->>U: Verify presence / user verification if policy requires
    A->>A: Sign challenge and bound data
    A-->>B: Assertion + credential ID + signature
    B->>I: Send WebAuthn result
    I->>I: Verify RP/origin, challenge, signature, policy
    I-->>B: Authentication success or denial
~~~

Key characteristics:

1. Upon **registration**, the authenticator generates or uses an appropriate key pair; the relying party stores the **public key** and needed metadata.
2. Upon **authentication**, the relying party issues a fresh challenge; the authenticator signs data bound to the RP/origin, defending against entering credentials on phishing sites.
3. If policy requires **user verification**, the authenticator verifies a PIN/biometric or equivalent local check before using the key.
4. There are **device-bound passkeys** and **synced passkeys** managed by ecosystem providers; risk policies must evaluate sync mechanisms, recovery, and device management.
5. When a device is lost, the system needs a recovery flow or ability to add another authenticator with appropriate verification; **a weak recovery path undermines strong authentication**.

Passkeys typically offer stronger phishing resistance than passwords + manually typed OTP codes. However, not every passkey deployment meets identical governance requirements: synced keys, corporate-managed devices, user verification, and recovery procedures must all be evaluated against policy.

## 4. Lifecycle of a Credential

A credential does not remain permanently in an "issued" state. It goes through state transitions and controlled events.

~~~mermaid
stateDiagram-v2
    [*] --> PENDING: Enrollment request
    PENDING --> ACTIVE: Verified and enrolled successfully
    ACTIVE --> SUSPENDED: Suspected risk / temporary hold
    SUSPENDED --> ACTIVE: Re-verified + approved
    ACTIVE --> REPLACED: Rotation / device replacement
    ACTIVE --> REVOKED: Leaver / lost access / secret exposed
    SUSPENDED --> REVOKED: Confirmed revocation required
    REPLACED --> REVOKED: Invalidate old credential
    ACTIVE --> EXPIRED: Reached expiration
    EXPIRED --> [*]
    REVOKED --> [*]
~~~

These states and transitions are an **illustrative model**; specific products may use different names. Every reactivation must be based on **current verification conditions and policy**, preventing an old event from automatically re-enabling a revoked credential.

### Phase-by-phase workflow

| Phase | Activity | Control Point |
| --- | --- | --- |
| **Enrollment** | Verify identity and account association; determine method to enroll. | Prevent binding person A's credential to person B's identity. |
| **Issuance / registration** | Create or register credential; bind to subject/account and issuer. | Verified subject; issuance channel protected against hijacking. |
| **Activation** | Allow credential to participate in authentication per date/conditions. | Wait for Start date, HRIS status, and required approvals. |
| **Use** | Verify challenge, signature, secret, or token; establish session if valid. | Rate limiting, replay protection, MFA/reauthentication policy. |
| **Maintenance** | Review, update metadata, add backup authenticator, rotate when needed. | Detect stale keys, unowned devices, changed owners. |
| **Recovery / replacement** | Replace password/passkey/device or recover after credential loss. | Sufficiently strong verification, mitigate social engineering, maintain audit trail. |
| **Suspension / revocation** | Lock or disable credential due to risk, Mover, Leaver. | Verify at IdP and APIs/applications with separate access paths. |
| **Disposal** | Destroy secrets, remove active copies, retain audit metadata per schedule. | Never retain usable credentials solely for investigations. |

**Remember:** losing the ability to use **one credential** does not necessarily lock **all credentials** on the same account; conversely, locking an account **does not always** stop all existing sessions/tokens immediately. IAM must explicitly define the scope of effect for each operation.

## 5. Binding Credentials to the Right Identity and Account

Before registering a credential, IAM needs a trusted chain of linkage:

~~~text
HRIS / authoritative source
    -> Verified human or workload record
    -> Stable subjectId
    -> IdP / application account bound to subjectId
    -> Authenticator / credential registered to the right account
    -> Current authentication policy and permissions
~~~

Example management **metadata** for a credential, containing no secrets:

~~~json
{
  "credentialId": "cred-8f21",
  "credentialType": "PASSKEY",
  "issuer": "corporate-idp",
  "subjectId": "person-1042",
  "accountId": "idp-account-721",
  "state": "ACTIVE",
  "createdAt": "2026-11-20T09:20:00Z",
  "lastVerifiedAt": "2026-11-23T02:00:00Z",
  "policyId": "workforce-authentication",
  "policyVersion": "5"
}
~~~

This is an **illustrative governance schema**, not a universal standard across IdPs. With WebAuthn, store additional registration info such as credential ID and public key per protocol; metadata about the authenticator, user verification capability, or device posture should only be relied upon when genuinely provided and needed.

Do not use **full name or email** as the sole unique key binding credentials. Emails can change or be reassigned; use a stable ID scoped by the issuer's namespace. For OIDC accounts, applications typically identify users via the **`iss` + `sub` pair**, rather than assuming `sub` is a global ID across all identity providers.

### One person having multiple credentials is normal

An Employee may enroll multiple passkeys on different devices, use a backup MFA method, and hold a separate administrative account. Each credential must be managed individually regarding registered device/target, usage, expiration, or status. When replacing a device, do not accidentally delete still-authorized credentials; upon Leaver, handle **all related credentials and accounts**, including secondary administrative accounts.

## 6. Secure Credential Enrollment for Joiners

When the HRIS confirms a new employee, IAM can prepare the identity and account before the Start date without necessarily permitting immediate login. **Credential enrollment** is vulnerable to attack if an outsider can intercept an activation link or register an authenticator on the employee's behalf.

Reference Joiner flow:

1. **Verify source data:** HRIS provides accurate employee ID, relationship status, Start date, manager, and authoritative source.
2. **Resolve identity:** match against existing person/engagement records, avoiding name collisions, mislinked rehires, or recycled old accounts.
3. **Create IdP account in appropriate state:** can pre-provision and wait until effective date; preboarding access, if any, must be strictly scoped.
4. **Verify registrant:** use a verified channel and risk-appropriate identity proofing before allowing authenticator binding.
5. **Enroll primary and backup methods:** prioritize phishing-resistant methods for sensitive privileges where capable; establish policies for backup authenticator count/types.
6. **Activate at the right time:** re-verify HRIS status, MFA rules, conditional access policies, and approvals.
7. **Traceability:** record account creation, registered credentials, actor/system, verification state, and IdP outcome.

### Avoiding enrollment attack paths

| Risk | Example | Control |
| --- | --- | --- |
| **Forwarded activation link** | Someone else receives the credential enrollment email. | Verified delivery channel, short-lived link, recipient binding, and additional verification step. |
| **Bound to wrong account** | Two employees with the same name are provisioned the same account. | Correlate using stable source IDs; manual review for ambiguous matches. |
| **Rogue authenticator enrollment** | Attacker logs into an old session and adds their own passkey. | Require recent authentication/step-up, notify, and monitor authenticator addition events. |
| **Initial password leaked** | Temporary password sent over multiple channels or valid for too long. | Deliver via protected process, restrict time/usage, force setup of user-controlled credential. |
| **Strong MFA but weak recovery** | Helpdesk resets authenticator over a phone call without sufficient verification. | Recovery flow with multi-signal verification, approval, and risk-based auditing. |

## 7. Credentials in Mover: Role and Risk-Level Changes

A **Mover** event occurs when a person changes department, position, manager, responsibilities, or relationship type with the organization. Personal credentials do not necessarily need replacement every time a manager changes. However, IAM must re-evaluate **permissions and authentication requirements** tied to the new job.

For example, engineer Lan transfers from production operations to QA testing:

- Her primary IdP account and personal passkey may continue to be used if employment and device remain valid.
- Production permissions and PATs used for old deployments must be reviewed/revoked per policy.
- Access to QA environments is granted after approval; sensitive permissions may require step-up authentication.
- Admin accounts, service accounts, and secrets Lan previously managed must be inspected separately; shared keys may need rotation.
- Sessions/tokens holding old permissions must be evaluated for potential continued use before expiration.

### Distinguishing metadata updates from authentication strengthening

| Mover Event | Reasonable Impact |
| --- | --- |
| Manager change while keeping role and device. | Update approval routing; primary credential may remain if still valid. |
| Granted production administrative privileges. | May require phishing-resistant authenticator, step-up, or separate privileged account/session. |
| Leaves a team with sensitive API access. | Revoke PATs/API keys and direct permissions tied to the old role. |
| Converts from Contractor to Employee. | Verify new relationship, re-evaluate credentials/accounts, and provision from the new source; do not auto-restore old permissions. |
| Device lost or no longer policy-compliant. | Invalidate related credential, recover/re-enroll with verification. |

**Do not mechanically rotate every password solely for a department transfer**, yet promptly revoke credentials that lack a valid principal, secrets previously shared outside scope, or access no longer needed by the new role.

## 8. Credentials in Leaver: Blocking Every Valid Authentication Path

When an Employee/Contractor leaves the organization, the **Leaver lifecycle** must terminate access based on the timestamp confirmed by the authoritative source. The task goes far beyond setting `disabled=true` in the IdP.

### Steps to coordinate

1. **Receive trusted Leaver event** from HRIS/contract source, including subject ID, engagement ID, and effective timestamp.
2. **Lock IdP/Directory login** per policy; mark the relationship invalid to block issuing new credentials.
3. **Disable or revoke personal authenticators/credentials** per IdP and application mechanisms, including passkeys, password verifiers, certificates, or managed authentication devices in scope.
4. **Revoke sessions and refresh tokens** where supported; evaluate issued OAuth access tokens, application cookies, and self-contained tokens still alive.
5. **Use SCIM/API or dedicated admin mechanisms** to disable target accounts and revoke PATs, API keys, cloud keys, and tokens in applications not fully tied to the IdP.
6. **Handle secondary admin accounts, delegations, and shared credentials**, including secrets the Leaver knew or could have copied.
7. **Transfer service account/workload ownership** or decommission services per policy, rotating needed credentials without causing unplanned outages to legitimate systems.
8. **Read back status and reconcile** across each system; record remaining access paths and unclosed exceptions.

### Why is locking SSO insufficient?

SSO enables applications to rely on authentication at the **IdP**, yet an application may:

- Have local login accounts bypassing SSO.
- Retain issued application sessions or cookies.
- Accept independently issued API keys/PATs.
- Accept unexpired JWTs without checking revocation status at call time.
- Use certificates, SSH keys, or machine credentials bound to permissions not managed by the IdP.

**SCIM primarily handles provisioning and managing Users/Groups**, and is not a universal protocol for revoking every passkey, API key, refresh token, or session. Therefore, maintain a matrix of **target system × credential/session type × revocation method × verification result**.

### Still-active tokens and sessions

| Object | Problem | Available Controls |
| --- | --- | --- |
| **IdP session** | Central login session still within lifetime. | Revoke session per IdP capabilities. |
| **Application session** | App maintains its own cookie. | Destroy session at the app, change policy, or require re-authentication. |
| **Refresh token** | Can request new access tokens. | Revoke grant/token family per authorization server mechanism. |
| **Opaque access token** | Resource server queries token status. | Introspection or current status check, handling cache. |
| **Self-contained JWT access token** | May be accepted until `exp` if only signature and expiry are checked. | Short token TTL, denylist, online permission check, or token version where supported. |
| **PAT/API key** | Separate provider may still accept it. | Revoke directly at provider, verify target API and logs. |

Never claim "all access revoked immediately" when a resource server does not support invalidating issued tokens prior to expiry. Clearly state the **possible residual access window** and risk-mitigation measures.

## 9. Service Account and Workload Credentials

Not all credentials are used directly by humans. **Service accounts**, application identities, CI/CD jobs, servers, and workloads may hold private keys, client secrets, API keys, or short-lived credentials for machine-to-machine access.

### Distinguishing principal and owner

- **Technical principal**: the account or workload that the API actually authenticates.
- **Owner**: the team or person responsible for the purpose, scope, secrets, and credential lifecycle.
- **Operator**: the person/system deploying or using the service, who may differ from the owner.

For example, a pipeline uses `service-principal-deploy-prod`, owned by the Platform team. When the developer who originally created the secret leaves, the principal may still need to exist; the organization must transfer responsibility if needed, assess exposure of known secrets, rotate them, and verify the pipeline continues running with least privilege.

### Principles for managing machine credentials

1. **Prefer workload identities and short-lived credentials** where supported, avoiding non-expiring API keys scattered across config files.
2. **Keep secrets out of source code, logs, and container images**; manage them in an appropriate secrets manager with access controls.
3. **Define issuer, owner, workload, environment, and scope** for each credential; limit permissions to needed resources.
4. **Rotate secrets systematically** upon exposure, owner loss, trust changes, or scheduled lifecycle; verify services use the new credential before revoking the old one.
5. **Bind technical identity to the actual workload**: prevent impersonation of a client/role by another job or environment.
6. **Track certificates and keys**: expiration dates, issuers, key protection, revocation/renewal, and whether target systems actually check revocation.
7. **Decommission**: when a service shuts down, revoke credentials and permissions at APIs/resource servers, retaining audit metadata per lawful retention schedules.

### Example workload metadata

~~~json
{
  "credentialId": "workload-cred-902",
  "principalId": "svc-deploy-production",
  "ownerTeamId": "platform-engineering",
  "workloadId": "release-pipeline",
  "environment": "production",
  "issuer": "corporate-workload-identity",
  "credentialType": "SHORT_LIVED_TOKEN",
  "scope": ["deploy:approved-service"],
  "maxLifetimeSeconds": 900,
  "state": "ACTIVE",
  "policyVersion": "4"
}
~~~

Values are illustrative only, not safe defaults for every system. The **900 seconds** value is an example TTL, which should be chosen based on technical capabilities, performance, and actual risk assessment.

## 10. Credentials, IdP, SSO, SCIM, and Access Permissions

~~~mermaid
flowchart TD
    HR["HRIS / authoritative source<br/>JML + relationship status"] --> IGA["IAM / IGA<br/>Lifecycle orchestration"]
    IGA -->|"Create/disable account"| IDP["IdP / verifier<br/>Credential enrollment, MFA, authentication"]
    U["User / workload<br/>Authenticator, private key, token"] -->|"Prove control"| IDP
    IDP -->|"SSO: OIDC/SAML"| APP["Application"]
    IGA -->|"SCIM / API provisioning"| APP
    APP -->|"Access decision"| POLICY["RBAC / ABAC<br/>Policy + entitlements"]
    IGA -->|"Revoke/rotate credential per provider"| API["API / secrets / cloud provider"]
    IDP --> AUD["Audit and reconciliation"]
    APP --> AUD
    API --> AUD
    POLICY --> AUD
~~~

**Separation of responsibilities**:

- **HRIS/contract system**: confirms whether a subject has a valid relationship and effective change dates.
- **IAM/IGA**: orchestrates enrollment, account provisioning, access review, and lifecycle revocation.
- **IdP/verifier**: enrolls authentication methods, verifies evidence, and may issue sessions or tokens to applications.
- **SSO/OIDC/SAML**: conveys trusted authentication results to applications; does not by itself decide all business entitlements.
- **SCIM**: provisions/updates/disables Users and Groups in supported applications; does not equate to revoking every token or independent API credential.
- **RBAC/ABAC**: makes access decisions based on roles, subject attributes, resource, and context; can require stronger authentication for sensitive actions.
- **Audit/reconciliation**: traces source events, enrolled/revoked credentials, sessions, policies, and target-system outcomes.

**Authentication and authorization are complementary controls.** Having a valid passkey proves account control at login; reading sensitive data still requires an authorized role/attribute. Conversely, a revoked role must cause the API to deny access even if an old session or token still exists, provided the application architecture supports checking current permissions.

## 11. Storing and Protecting Credentials

### 11.1. Passwords and shared secrets

For user passwords:

- Transmit only over protected channels and never display/log passwords.
- Store **password verifiers** using salted password hashing with appropriate cost parameters; protect the authentication database and additional pepper/keys if used.
- Defend against guessing and credential stuffing via rate limiting, risk detection, suitable password policies, and MFA.
- Support password change/recovery through secure verification flows, never sending back the original password.

For API keys, refresh tokens, client secrets, and private keys:

- Store in an appropriate secrets manager or protected vault; restrict which humans/workloads can read them.
- Scope access by environment and application; separate issuance, usage, and revocation duties where needed.
- Avoid transmitting secrets via tickets, chat, email, or URL parameters that can appear in logs.
- Prefer hardware-backed keys or platform-managed mechanisms when risk levels require.
- Maintain rotation/revocation policies, measure lifetimes, and monitor for usage of invalidated keys.

**Do not store all credential types like passwords.** Passwords can be verified via a hashed verifier; some keys/tokens must be used by a service to call APIs, requiring a secrets manager or suitable signing/matching mechanism. A WebAuthn public key is data for signature verification, not a secret needing "password hashing."

### 11.2. Preventing leakage in logs and telemetry

Never write passwords, OTPs, recovery codes, private keys, API keys, bearer tokens, refresh tokens, session cookies, or full assertions containing sensitive data into logs/traces. Systems may store **credential ID, type, issuer, principal, timestamp, outcome, reason code, and evidence reference** as needed for auditing.

Example of a safe record:

~~~json
{
  "eventId": "auth-evt-20261123-015",
  "eventType": "AUTHENTICATOR_REGISTERED",
  "subjectId": "person-1042",
  "accountId": "idp-account-721",
  "credentialId": "cred-8f21",
  "authenticatorType": "PASSKEY",
  "issuer": "corporate-idp",
  "outcome": "SUCCESS",
  "occurredAt": "2026-11-23T02:00:00Z",
  "verificationPolicyVersion": "5"
}
~~~

Keeping raw credentials is unnecessary to account for enrollment or revocation events.

## 12. Credential Recovery: The Link That Can Undermine All MFA

A strong phishing-resistant method can still be bypassed if an attacker calls the helpdesk and impersonates a user to register another device. **Account recovery** must be governed as a sensitive authentication flow, not a simple administrative task.

### Recovery governance steps

1. Confirm the subject and current relationship status from an authoritative source; **never recover a Leaver account** on personal request.
2. Check risk level, held privileges, recent recovery attempts, and compromise indicators.
3. Perform appropriate identity proofing; do not blindly trust an email/phone number supplied in the request if it may be compromised.
4. Revoke or suspend lost/compromised authenticators per policy.
5. Enroll the new authenticator via a trusted channel, controlling step-up and high-risk activities during the transition period.
6. Notify the account owner via a verified channel, retain an audit trail, and alert on anomalous operations.

Example: a user loses a phone holding a passkey. Recovery may rely on a backup security key, a synced account with trustworthy recovery mechanisms, or the organization's verification process. **There is no single recovery path suited to all passkey types**, especially between personal devices and corporate-managed devices.

### Risks to monitor

| Scenario | Risk |
| --- | --- |
| Helpdesk resets MFA after merely hearing employee name and date of birth. | Easily gathered info, high social engineering risk. |
| Former employee submits a recovery request for their old account. | Unauthorized post-Leaver access. |
| New authenticator added from an old compromised session. | Attacker gains persistent login access. |
| Passkey lost without a verified backup method. | Operational recovery friction; leads to insecure exceptions. |
| Recovery codes sent via unprotected email or stored in logs. | Loss of recovery channel confidentiality. |

## 13. Common Implementation Mistakes

| Mistake | Consequence | Mitigation |
| --- | --- | --- |
| Binding credentials based solely on email. | Email changes/reassignments can bind to the wrong identity. | Stable IDs, source mapping, and registrant verification. |
| Treating two OTP codes as strong MFA. | Factors may lack independence and both be phished. | Understand factors properly; prefer phishing-resistant authenticators where appropriate. |
| Allowing new MFA enrollment from a risky session without re-verification. | Attacker adds their own authenticator. | Reauthentication/step-up, notifications, and monitoring. |
| Storing plaintext passwords or fast hashes without proper policy. | Amplifies impact of database breaches. | Salted password hashing with cost factors and source controls. |
| Changing password while keeping all old refresh tokens/sessions. | Stolen sessions can continue operating. | Session/token revocation rules by event type and IdP capabilities. |
| Disabling IdP without handling SaaS PATs/API keys. | Departing user continues calling APIs. | Per-provider inventory, revocation, and target API verification. |
| Rotating client secret and assuming old tokens are invalidated. | Access tokens remain valid until expiry or separate blocking. | Evaluate token TTL, resource servers, grants, and caches. |
| Using an employee's PAT for long-running production jobs. | Outage upon Leaver or over-aged keys. | Migrate to owned workload identities/service principals. |
| Credentials lacking owners or untracked expirations. | Orphaned keys, residual access, and outage incidents. | Inventory, alerting, rotation, and governance ownership. |
| Concluding revocation succeeded solely from HTTP success. | Target provider or API may not have stopped accepting it. | Status reconciliation, lifetime bounds, and access path testing. |
| Pasting secrets into tickets for investigation. | Wider exposure of the secret. | Record only credential IDs, outcomes, metadata, and safe references. |

## 14. Real-World Example: Departed Employee Still Calling an API

**Context:** Huy is an operations engineer with a passkey for IdP login, a cloud admin account, and a PAT used in a reporting script. Huy leaves at 17:00 on Nov 30. His IdP account is locked, yet at 17:20 the API system logs a successful call using Huy's PAT.

| Simulated Timestamp | Evidence | Interpretation |
| --- | --- | --- |
| **16:45** | HRIS/IGA records Leaver effective 17:00. | Basis to initiate timely processing. |
| **17:00** | IdP disables account and blocks new logins. | Controls the central authentication path. |
| **17:02** | IGA requests revocation of IdP sessions and managed admin privileges. | In progress; outcomes must be verified at each provider. |
| **17:20** | API gateway logs a successful request from old PAT credential ID. | An API access path persists outside initial control. |
| **17:24** | App owner identifies the PAT, permission scope, and workload holding it. | Sufficient basis to handle credential and service impact. |
| **17:27** | PAT is revoked at issuer; status verified at target API. | Revocation evidence exists within verified scope. |
| **Post-incident** | Reporting script migrated to a service principal with proper owner/TTL. | Reduces recurrence of personal credential dependency. |

### How to handle

1. Start from the API log using the **credential ID or safe reference**, identifying issuer, principal, timestamp, and accessed API.
2. Correlate to `subjectId` and the Leaver event; check whether personal, shared, or machine keys are affected.
3. Revoke the credential at the issuer, review roles/scopes, and lock remaining access paths per policy.
4. Check whether other access tokens, sessions, caches, or apps still use credentials issued from the same grant.
5. Migrate legitimate tasks to a principal independent of the departed user; restrict scope and test operation.
6. Fully record the event, verified outcome, unclosed gaps, and why inventory missed the PAT.

**Business takeaway of the example:** an IdP event showing "login locked" does not prove APIs have stopped accepting independent credentials. Leaver workflows must connect **accounts, authenticators, sessions, tokens, API credentials, and effective permissions**.

## 15. Measuring and Auditing the Credential Lifecycle

Metrics should reflect both coverage and outcomes, not merely commands dispatched:

| Metric | Suggested Measurement | Goal |
| --- | --- | --- |
| **Share of credentials with valid owner/principal** | Active credentials linked to a clear subject/workload and owner ÷ total inventoried credentials. | Detect orphaned credentials. |
| **Share of employees with policy-compliant MFA** | Employee accounts with compliant authenticators ÷ in-scope accounts. | Reduce account takeover risk. |
| **Share of privileged logins using phishing-resistant methods** | Compliant privileged logins ÷ total logins in scope. | Strengthen protection of sensitive access paths. |
| **Share of enrollments/recoveries with verification evidence** | Enrollment/recovery actions with source, actor, policy, and outcome ÷ total actions. | Reduce fraudulent enrollments. |
| **Leaver credential revocation latency** | Time from relationship end until verification that credential is no longer accepted at target systems. | Measure residual access. |
| **Still-active Leaver credentials** | Keys/tokens/credentials of terminated subjects still accepted after mandatory revocation time. | Detect missed providers or stale tokens. |
| **Share of service credentials with compliant TTL/rotation** | Machine credentials meeting lifecycle policy ÷ in-scope machine credentials. | Reduce long-lived secrets. |
| **Share of verified revocations** | Tasks with evidence at the appropriate issuer/API/resource server ÷ total due tasks. | Distinguish requested from completed. |
| **Overdue exception rate** | Overdue enrollment, revocation, recovery, or decommission tasks ÷ total tasks due. | Reduce security debt. |

**A "100% revoked" figure is meaningless if a group of SaaS apps or API keys sits outside inventory.** Reports must clearly state provider scope, verification method, token lifetimes, caching behavior, and unconfirmed exceptions.

### Required audit evidence

For major credential events, retain:

- **Source:** HRIS/JML event or access request, subject ID, and account.
- **Decision:** authentication policy, approving role, reason for enrollment/replacement/revocation.
- **Action:** credential ID, issuer, type, executing actor, and timestamp.
- **Outcome:** IdP/provider response and verification result at target apps/APIs.
- **Exceptions:** providers not yet verifiable, owner, remediation deadline, and closure outcome.

Retain logs per approved retention schedules and access controls; protect integrity, mask sensitive personal data, and never store raw secrets in audit trails.

## 16. Self-Assessment Checklist

1. Have you clearly distinguished **identity, account, credential, authenticator, session/token, and entitlement**?
2. Is every credential bound to the right subject/account, issuer, owner, and lifecycle status?
3. Does enrollment verify the right person and block attackers from registering their own authenticators?
4. Have you identified which methods are phishing-resistant vs. OTP/push only, and the protection level required for privileged access?
5. Are passwords, private keys, tokens, and API keys stored via appropriate mechanisms, avoiding logs/source code?
6. Do reset/recovery workflows enforce verification commensurate with the original credential and keep an audit trail?
7. Does Mover evaluate changes to permissions, assurance requirements, PATs/keys, and admin accounts outside the IdP?
8. Does Leaver block new credential issuance, revoke credentials, sessions/refresh tokens, and address non-SSO apps?
9. Do you recognize that SCIM can disable a User yet **does not automatically revoke every application API key or token**?
10. For still-live JWTs/access tokens, do you know how the resource server checks status and revocation limits?
11. Do service accounts/workloads have separate principals and owners, short-lived credentials/rotation, handover plans, and decommissioning?
12. Do you verify actual state at the IdP, providers, and target APIs before marking revocation complete?
13. Are there metrics and alerts for orphaned credentials, anomalous MFA enrollments, overdue keys, and residual access?

**Remember:** A credential is **evidence of identity control during authentication**, whereas **authorized access** still depends on account, lifecycle status, and authorization policies. A sound IAM design enrolls credentials for the **right subject**, protects and verifies them via appropriate methods, supports secure replacement/recovery, and revokes **related credentials, tokens, sessions, and permissions** when Joiner–Mover–Leaver demands. Only when target-system outcomes are verified can an organization meaningfully reduce and account for residual access.
