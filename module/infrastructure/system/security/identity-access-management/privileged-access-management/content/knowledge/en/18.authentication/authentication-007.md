# Passwordless admin authentication

## Lesson Objectives

**Passwordless admin authentication** is authenticating an administrator without requiring them to enter an account password into that authentication flow. In PAM, the goal is not merely removing an input field, but reducing risks from passwords that are reused, phished, shared, or having to be revealed to operators.

A passwordless design still involves private keys, tokens, cookies, and other secrets that must be protected. It also still requires permission controls, approvals, JIT/JEA, session lifecycles, and traceability.

After this lesson, you will be able to:

- Distinguish passwordless, MFA, phishing resistance, and non-disclosure of target credentials.
- Describe how public key authentication works for an administrative identity.
- Compare device-bound keys, synced credentials, and certificate mechanisms.
- Design enrollment, usage, recovery, and revocation of authenticators.
- Connect passwordless authentication with scoped, time-bound PAM permissions.
- Establish verification criteria without equating successful login with secure administration.

## 1. Where are passwords eliminated?

In a PAM system, there are multiple distinct authentication hops:

1. The user unlocks their workstation.
2. The user logs into PAM or the IdP.
3. PAM checks conditions prior to sensitive operations.
4. The broker authenticates to the target system.
5. The target system checks permissions for the action.

Eliminating passwords at hop 2 does not automatically eliminate passwords at hop 4. A user may log into PAM with a security key while the broker still uses an administrative password stored in a vault to connect to a legacy device.

Conversely, PAM may authenticate via password and MFA, then issue a short-lived SSH certificate for the target. The authentication path to the target uses no password, yet PAM login itself is not passwordless.

Describe the scope accurately:

| Description | What must be verified |
|---|---|
| Passwordless into PAM | The PAM authentication flow does not rely on the user's account password |
| Passwordless to target | The target accepts a passwordless mechanism such as appropriate keys or certificates |
| Target credentials not revealed to users | The broker holds credentials and mediates sessions; credentials may still exist |
| No password fallback remaining | No alternative password path outside policy within the declared scope |
| Zero secrets remaining | This is a different claim; passwordless does not prove this |

### End-to-end example

Lan manages staging services. Lan uses an enrolled authenticator to authenticate to the IdP, then enters PAM with her personal identity.

After meeting conditions and receiving approval, Lan receives a 15-minute JIT grant to operate a service. The system can:

- Issue a short-lived certificate for a permitted connection.
- Use a broker to open a session without returning credentials to Lan.
- Link the identity to a role in the target application.

In every case, enforced permissions must remain the narrow approved permissions. Using a security key does not grant Lan cluster-wide administrative rights.

## 2. Passwordless does not automatically mean MFA or phishing-resistant

**Passwordless** describes not using a password in the evaluated flow. **MFA** describes combining independent authentication factors by design. **Phishing resistance** relates to the ability to prevent evidence from being used with an impostor party or forwarded to the real party.

These properties are related but not identical.

| Mechanism | Can operate without passwords? | Points to evaluate |
|---|---|---|
| Email magic link | Yes | Email access control and risk of tricked clicks or link forwarding |
| One-time code | Possibly | Codes can be entered on a fake page and relayed |
| Push confirmation | Possibly | Context, notification fatigue, and accidental approval risk |
| Properly deployed WebAuthn/passkey | Yes | Relying party binding, user verification, and credential lifecycle |
| Client certificate or smart card | Yes | Private key possession, user verification, identity mapping, and revocation |
| SSH key | Yes | Private key protection, target authorization, lifetime, and agent management |

Do not choose an administrative mechanism solely because of a "passwordless" label. Define the required properties and how they are proven across the entire lifecycle.

### Local PIN is not a password sent to the server

An authenticator may use a PIN or biometrics to authorize use of a private key. In a proper public key authentication design, the server verifies cryptographic proof; the local PIN is not sent as an account password to the server.

However, do not infer every touch or unlock action is MFA. Know how the authenticator verified user presence versus user verification, and whether the application actually requires and checks that exact property.

## 3. Public key authentication model

The core idea is that the server stores the public key or corresponding trust information, while the authenticator controls the private key.

A conceptual flow:

1. PAM or the IdP generates a fresh challenge bound to the pending login session.
2. The authenticator verifies key-usage conditions, such as user verification if required.
3. The authenticator creates cryptographic proof over the challenge and protocol context.
4. The server checks the proof, origin, validity period, and mandatory attributes.
5. The server maps the credential to the right identity and creates a session.

The private key is not sent to the server to log in. However, whether the key can be copied, synced, or exported depends on the authenticator type and deployment policy.

```mermaid
sequenceDiagram
    participant U as Lan
    participant A as Authenticator
    participant I as IdP or PAM
    participant P as PAM Policy
    participant T as Target System

    U->>I: Initiate authentication
    I-->>U: Challenge and allowed context
    U->>A: Authorize credential usage
    A-->>I: Authentication proof
    I->>I: Verify and map identity
    I->>P: Verified identity and context
    P->>P: Check permissions, approvals, and JIT
    P->>T: Grant permission or open scoped session
```

If PAM uses federation, the IdP performs the key authentication part; PAM verifies the federation result. PAM does not automatically hold proof of the method merely because the user was redirected to a passkey-capable IdP.

## 4. WebAuthn, passkeys, and critical checks

WebAuthn is a way of performing public key authentication in a web context. Passkey is commonly used to refer to credentials supporting passwordless login experiences; implementations may be device-bound or synced according to provider mechanisms.

Critical relying-party checks include:

- Challenge matches the pending request and has not expired.
- Origin and relying party context match configuration.
- Credential is permitted and public key matches.
- Signature and signed data are valid.
- User presence or user verification flags meet policy.
- Identity is accurately mapped before creating or elevating a session.
- Results cannot be reused across the wrong flow.

Do not build a custom "send a string to sign" mechanism and call it fully equivalent to WebAuthn. Use a proper protocol implementation and understand the checks the server actually executes.

### User presence and user verification

User presence may be demonstrated by a touch gesture. User verification may require a PIN or another local mechanism supported by the authenticator.

A mere touch does not necessarily prove who is using the authenticator. For administrative accounts requiring user verification, policy must demand it and the server must verify the corresponding outcome; do not merely show a prompt in the frontend.

### Attestation is not administrative permission

Attestation can assist in evaluating authenticator provenance or properties per the deployed mechanism. It does not replace personnel identity verification, approvals, or authorization.

Accepting an authenticator type must also weigh privacy, manageability, and organizational policy. Do not assume every flow must collect attestation or that any attestation payload alone proves every security property.

### Do not use signature counters as sole evidence

Signature counter availability and semantics can vary across credential types, especially with synced mechanisms. Do not design cloning detection assuming every authenticator always maintains identically monotonic counters.

Technical signals must be interpreted according to the credential type and the data the deployment provides. An anomaly may warrant investigation, yet should neither be ignored nor judged arbitrarily.

## 5. Device-bound credentials and synced credentials

| Property to consider | Device-bound credential | Synced credential |
|---|---|---|
| Key usage scope | Tied to an authenticator or device per design | Usable across multiple devices via sync mechanism |
| Convenience on device swap | Requires migration plan or backup authenticator | Can be more convenient if sync recovery succeeds |
| Risks to govern | Lost device, key protection, backup registration | Sync account, added devices, and recovery mechanism |
| Properties not to assume | Not all device-bound keys share identical hardware protection | Not all sync mechanisms carry identical assurance levels |
| Basis for acceptance | Verifiable properties and account policy | Verifiable properties, governance, and recovery chain |

For sensitive administration, the organization must decide which credential types are accepted for each action rather than relying on a generic "passkey" label.

An option suited for general users may fail specific requirements around controlling administrative keys. Conversely, rigid requirements without backups can push users toward weak recovery paths or device sharing.

Evaluate the full lifecycle: who can add devices, which account can recover credentials, what evidence exists, and how a lost device is removed from the trust scope.

## 6. Passwordless to target systems

### SSH with short-lived keys or certificates

A system may authenticate the user at PAM and then issue an SSH certificate with appropriate principals and validity. The target must trust the right CA, validate certificate contents, and map only into permitted accounts.

A certificate does not by itself prove the user possesses the private key; the authentication flow must still include proof of using the corresponding key. Do not treat a public certificate file as a secret equivalent to a private key, yet manage it according to its purpose and avoid over-scoped issuance.

JEA also depends on account configuration, allowed commands, sudo rights, or target enforcement mechanisms. A certificate permitting login does not automatically restrict every post-login command.

Certificate expiration typically limits starting new authentications, not automatically closing every already-open SSH connection. Appropriate session termination and revocation mechanisms are needed if operations require them.

Do not assume agent forwarding is safe merely because the private key is not copied directly. An agent accessed from an untrusted host can become an unintended signing or authentication path, depending on mechanism and configuration.

### Client certificates and smart cards

Client certificate authentication can prove ability to use the corresponding private key within a protocol context. Mapping the certificate to a subject, verifying the trust chain, validity period, and applicable revocation mechanisms are also required.

It does not by itself prove a human was just present or every key use was verified. Those properties depend on the authenticator and key-usage policy.

### SSO and tickets in enterprise environments

An SSO experience can enable administration without re-entering passwords. However, tickets or tokens still carry authentication value and must be protected, time-bounded, audience-restricted, and scoped.

Do not measure passwordlessness merely by how often users see a password prompt. Identify which evidence is used at each hop and how it is issued, refreshed, and revoked.

### Legacy targets still requiring passwords

If a device supports no other mechanism, PAM can hold passwords in a vault, broker sessions, and rotate them per policy. In that case, administrators can have an experience without entering or viewing target passwords.

State explicitly that passwords still exist at the target and broker. Do not announce "all passwords eliminated" if only user disclosure was removed.

## 7. Authenticator enrollment is a privileged operation

If an attacker adds their own credential to an administrative account, subsequent authentications can be completely valid cryptographically.

Therefore, enrollment must answer:

- Which identity is being enrolled?
- Is initial evidence sufficient to bind that person to the account?
- Who is allowed to add or replace authenticators?
- Is a managed device or permitted key type required?
- Are notifications and audits generated for changes?
- Can a stolen session add a new credential on its own?

### First-time bootstrap

Initial enrollment can use a managed personnel verification and provisioning workflow. If temporary activation information exists, it needs short expiration, narrow scope, and usage limits by design.

Do not send a forwardable link and assume whoever opens the link is guaranteed to be the administrator meant to receive credentials. Define appropriate verification evidence and channels.

### Adding backup keys

Backup keys reduce lockout risk, yet are also real login mechanisms. They must be enrolled to the right person, protected independently, and lifecycle-managed like primary keys.

Do not use one shared security key for an entire team as a substitute for individual identity. Sharing PINs or physical devices undermines individual attribution and targeted revocation.

### Changes must be detectable

Log additions, deletions, renames, or credential policy changes. Send appropriate notifications to the account owner and management team, without putting unnecessary sensitive details in alerts.

If an enrollment action carries high impact, it may require fresh authentication, approval, or independent verification per policy. Do not let a single weak session log in and immediately elevate itself with a strongly trusted administrative credential.

## 8. Recovery and lost authenticators

The practical strength of the system cannot be separated from its recovery path. A well-protected credential can be bypassed as a control if a helpdesk can add a new key based on an easily spoofed phone call.

### Distinguishing scenarios

| Scenario | What needs handling |
|---|---|
| User forgets local PIN | Handle per authenticator capability; do not assume private key extraction |
| Lost one key while holding backup key | Authenticate with remaining valid method, report loss, and revoke lost credential |
| Lost all methods | Recovery workflow with re-verified identity and controlled re-issuance |
| Suspected account compromise | Incident response, revoking related sessions and credentials before or alongside re-issuance |
| Unauthorized synced device added | Address the entire sync ecosystem and resulting sessions/grants |

Recovery must have sufficiently strong grounds for administrative accounts, with clear accountability and evidence. If multiple independent parties are required, enforce genuine independence rather than two clicks from the same person.

### Recovery codes and fallbacks

Recovery codes are valuable secrets. If used, generate and store them securely, limit uses, protect storage, and revoke when needed.

Do not enable an easy fallback password across all endpoints and merely call it "emergency." Fallback paths must be inventoried, strictly conditioned, and tested like primary flows.

A break-glass procedure may need to exist for authentication infrastructure outages, yet must remain separate from automatic fallbacks: small scope, explicit time limit, audit, and post-use review per organizational policy.

## 9. Binding passwordless to IAM and PAM

An administrative authorization decision must combine:

```text
Authenticated identity
    + method and freshness conditions
    + requester eligibility
    + version-matched approval
    + permitted assets and roles
    + work window and JIT duration
    + enforcement capability on target
```

Do not turn a strong credential into an unchecked standing administrative role.

### Personal identity and administrative identity

Organizations may separate daily-use accounts from administrative accounts. If separated, map them to the same accountable person while preserving session and permission boundaries.

Do not let self-asserted display names or emails decide which administrative account is used. Identifiers, sources, and mappings must be authoritative.

For shared target accounts managed by a broker, audits must connect authenticating human → request → approval → session → target account. Using passwordless at entry does not automatically turn a shared-account log into an individual-identity log.

### Step-up for sensitive actions

One passwordless login at the start of the day does not necessarily satisfy requirements to open the vault or alter policies late in the day. Consider freshness, assurance level, and reuse scope.

Step-up evidence must bind to the right person, session, and action by design. Do not use a global flag to unlock everything after one authentication.

## 10. Limits to include in the threat model

### Phishing decreases, yet sessions can still be stolen

A method bound to a relying party can resist credential use on fake sites, yet post-login session cookies or tokens can still leak through other paths.

Protect applications and endpoints: defend against XSS/CSRF, protect cookies, enforce lifetimes, control sessions, and revoke. Do not treat cookies issued after passwordless login as harmless.

### Compromised administrative workstation

Malware can tamper with operations, capture displayed data, or abuse open sessions. A strong authenticator does not make a workstation clean.

For sensitive permissions, an administrative workstation model and appropriate access conditions are needed. Those attributes must be verified through trusted sources, not user-checked checkboxes.

### Authentication does not prove intent for every transaction

A user touching a key to log in does not mean they approved every subsequent configuration change. Binding authentication to server actions helps, yet does not automatically mean the authenticator displayed and signed full business contents.

If specific transaction confirmation is required, design corresponding display and content-binding mechanisms. Do not call every security-key tap an approval for a production change.

### Synced accounts and recovery are part of trust

For synced credentials, evaluate adding devices and recovering the sync account. For device-bound credentials, evaluate provisioning, device loss, and backups.

No credential type is exempt from lifecycle governance. Each model shifts part of the risk to different components.

## 11. Revocation must traverse multiple layers

Removing a public key or credential from an account can block new authentications using that credential. It does not automatically close existing PAM sessions, federation tokens, target connections, or JIT grants.

A lost-key procedure may include:

1. Identify the credential, user, and related sessions.
2. Block or revoke the credential at the authentication source.
3. Invalidate related sessions or tokens per platform capability.
4. Prevent receiving additional target credentials or opening new sessions.
5. Remove JIT grants and close target sessions when needed.
6. Reconcile and record unrevoked portions.
7. Reissue after verification and inspect for signs of unauthorized use.

With short-lived certificates, certificate lifetime is only one layer's limit. Understand when the target checks revocation and how running sessions are handled.

If revocation fails at one component, do not record "completed" merely because the account was disabled at the IdP. Maintain pending states, alerts, and remediation ownership.

## 12. Illustrative policy

```yaml
# Requirements description, not a configuration loadable directly.
identity:
  human_admin_identity: individual_and_traceable
  account_linking: authoritative_mapping
authentication:
  accepted_methods: organization_defined_public_key_methods
  user_verification: required_for_sensitive_admin_actions
  identity_provider_result: server_verified
  freshness: defined_per_action
enrollment:
  initial_identity_check: required
  add_authenticator: protected_sensitive_action
  backup_authenticator: individually_registered
  shared_team_authenticator: not_allowed
authorization:
  eligibility_check: required
  approval: according_to_asset_and_action_policy
  target_role: least_privilege
  grant: time_limited
recovery:
  verified_identity_and_authority: required
  silent_password_fallback: not_allowed
  emergency_access: separately_controlled
revocation:
  credential: required
  related_sessions_and_grants: evaluated_and_revoked_as_needed
audit:
  lifecycle_and_access_events: required
  private_keys_and_recovery_secrets_in_logs: forbidden
```

Each line requires an enforcement component and verification test cases. For example, `user_verification` is not enforced merely by a prompt saying "please use a PIN"; the server must receive and verify evidence matching the method.

`accepted_methods` also needs specific mapping from the authentication source. A client-sent label or user-entered device name does not prove the credential type meets policy.

## 13. Audit and data requiring protection

Record events for:

- Credential enrollment, replacement, deactivation, and revocation.
- Changes to accepted methods and recovery paths.
- Successful, failed, or non-compliant authentications.
- Step-up events and associated action scope.
- Requests, approvals, grants, and created sessions.
- Fallback or break-glass usage.
- Incomplete revocations and reconciliation results.

```json
{
  "event_type": "pam.admin.authentication_accepted",
  "actor_reference": "principal-example-lan",
  "authentication_source": "idp-example-corporate",
  "method_context": "admin-public-key-accepted",
  "credential_reference": "credential-example-41",
  "user_verification_result": "accepted",
  "session_reference": "session-example-901",
  "policy_version": "admin-auth-example-v4",
  "result": "accepted"
}
```

This is an illustrative schema; actual data depends on where the method is verified. PAM using federation should log only attributes verified through the integration rather than fabricating authenticator details.

Do not log private keys, PINs, recovery codes, raw tokens, or biometric data. Credential IDs or metadata may also require restricted access even though they are not secrets like private keys.

Protect log integrity, restrict viewing permissions, and apply appropriate retention policies. Link authentication events with permissions and sessions, without inferring that a successful login proves every business operation was approved.

## 14. Verifiable transition roadmap

### Step 1 — Inventory access paths

List PAM, IdP, vault, target consoles, APIs, SSH, local accounts, and support paths. Note which paths use passwords, keys, certificates, or tokens, and which fallbacks exist.

If only the web UI is inventoried, a legacy password-based API endpoint may remain a privileged entry path.

### Step 2 — Finalize target properties

Define accepted methods per permission type, device conditions, user verification requirements, freshness, and credential manageability.

Clearly define the scope of any passwordless claim: PAM entry, target access, or both.

### Step 3 — Test enrollment and recovery first

Enroll credentials, simulate lost keys, use backups, recover, and revoke. These paths must work operationally before removing legacy methods.

Do not judge testing solely by one person logging in successfully once.

### Step 4 — Roll out by scope

Start with suitable groups and assets, monitoring authentication errors, support load, and remaining access paths. Expand after required properties are verified.

Remove in-scope fallbacks only after verified recovery and emergency capabilities are in place. Do not leave a broad fallback active indefinitely without governance ownership.

### Step 5 — Reconcile permissions and evidence

Inspect roles, JIT, sessions, and target audits. Passwordless succeeding while granting the wrong role is still a mis-scoped PAM deployment.

Monitor changes to the IdP, authenticators, and recovery mechanisms because they can alter initial trust conditions.

## 15. Practical lab exercise

Use a lab environment, test identities, and mock assets. Do not use production private keys or recovery codes for illustration.

### Preparation

Create administrator A, insufficiently privileged user B, and a staging asset. Prepare a primary authenticator, an approved backup method, a narrow role, and a mock legacy access path using a vault.

Document the authentication source, passwordless mechanism, user verification requirement, identity mapping, and grant lifetime.

### Test cases

| Case | Action | Expected result |
|---|---|---|
| Valid authentication | A uses enrolled credential | Receives exact identity and verified context |
| Wrong credential | B tries credential of another identity | Not linked to A's account via self-asserted name or email |
| Requirements unmet | Use insufficient method or miss mandatory verification | Does not receive sensitive permissions |
| Stale challenge | Replay response from a prior authentication | Does not create an unauthorized new session |
| Wrong context | Use result not belonging to valid relying party or flow | Rejected at verification point |
| Add credential | Try adding a key with an insufficiently verified session | Cannot enroll a new authentication path |
| Backup | Use managed backup method | Preserves exact identity, policy, and audit |
| Lost key | Revoke primary credential | No new auth with that credential; evaluate related sessions/grants |
| Recovery | Execute lab recovery workflow | Has verification, authority, and evidence; no silent fallback |
| Missing approval | A authenticates strongly without sufficient approval | No permissions granted on target |
| Least privilege | A receives narrow operations role | Cannot perform admin operations outside role |
| Legacy target | Broker uses vault credential for mock target | User does not receive secret; report accurately notes passwords still exist |
| Alternative API | Call legacy path or direct endpoint | Does not bypass authentication and authorization policies |
| Session revocation | Disable credential while session is open | Behaves per policy, with per-layer checks and pending state |
| Audit | Inspect success, failure, and recovery events | Correlatable; contains no secrets or biometric data |

For revocation cases, test new authentication, PAM sessions, tokens, grants, and target sessions separately. For synced credentials, inspect devices and recovery paths belonging to the lab model.

Reports must state verified properties and limits. Do not conclude "passwords eliminated" merely because the user did not type a password during one access attempt.

## 16. Self-check questions

1. Why do magic links not automatically provide the same phishing resistance as a relying-party-bound mechanism?
2. How does a PIN used to unlock an authenticator differ from a password sent to a server?
3. Why must enrolling an additional authenticator be treated as a sensitive operation?
4. Is deleting a credential from the IdP sufficient to end all administrative permissions?
5. If PAM uses passkey login while the broker uses a vault password, what can be claimed?

### Suggested reference answers

1. Links or codes can be relayed and depend on receiving-channel security; evaluate the concrete mechanism rather than only the "passwordless" label.
2. A local PIN authorizes key usage in corresponding designs; the server verifies cryptographic proof rather than receiving the PIN as an account password.
3. Anyone able to add a credential can create a valid future login path, requiring identity, authority, and evidence checks.
4. No. Sessions, tokens, grants, and target connections have separate lifecycles requiring revocation or reconciliation.
5. Passwordless applies at PAM entry and target credentials may not be revealed to users; passwords at the vault and target still exist.

Passwordless admin authentication succeeds when it removes password risks within a defined scope while preserving individual identity, narrow permissions, controlled recovery, and verifiable revocation. Implementation quality is determined by that entire lifecycle, not merely the login experience.
