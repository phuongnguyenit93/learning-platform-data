# Client Key Management and Key Loss

## Context and Objectives

This lesson belongs to the `SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC` module, in the **Sender-Constrained Tokens** chapter. The module helps learners distinguish OAuth 2.0 used for authorization from OpenID Connect used for authentication, covering authorization codes, PKCE, scopes, access tokens and ID tokens, token verification, session management, consent, refresh, revocation, and attack defenses for web, mobile, and service applications.

This is protocol-level security knowledge applicable across multiple platforms. The content does not depend on Java, Spring, or Spring Security.

A sender-constrained access token is bound to a key or certificate for which the client must prove possession when using the token. This reduces the risk of an attacker simply stealing the access token string and using it from another device. Two common OAuth mechanisms are DPoP and mutual TLS (mTLS).

Protection effectiveness depends directly on managing the private key or certificate private key. If a key is exported, copied, lost, corrupted, abused by malware, or revoked without updating token bindings, the sender constraint can lose effectiveness or lock legitimate clients out of APIs.

Key management is therefore a lifecycle encompassing key generation, storage, usage, rotation, revocation, destruction, and service recovery. Upon key loss, the secure principle is to register a new key through a re-authentication flow and issue appropriate new tokens; never assume old tokens can be recovered by substituting a different key.

After this lesson, learners will be able to:

- Distinguish DPoP keys from mTLS certificate private keys and understand their corresponding token bindings.
- Design client key generation, storage, and usage under the principle of least privilege.
- Manage key/certificate rotation without confusing old tokens with new tokens.
- Distinguish key loss, key corruption, and suspected key compromise.
- Revoke tokens, grants, certificates, or client bindings when necessary.
- Design re-enrollment and access recovery after a device loses its key.
- Independently manage multiple devices/installations and test incident response workflows.

## What Do Sender-Constrained Tokens Rely On?

A bearer access token can be used by any party holding the token. A sender-constrained token adds proof demonstrating that the client holds the key or certificate linked to the token.

| Mechanism | Key/Certificate Used | Common Token Binding | Proof When Calling API |
|---|---|---|---|
| DPoP (RFC 9449) | Asymmetric key pair managed by the client | `cnf.jkt`: public JWK thumbprint | DPoP proof JWT signed per HTTP request using the corresponding private key. |
| mTLS certificate-bound token (RFC 8705) | Client certificate private key | `cnf.x5t#S256`: X.509 certificate thumbprint | TLS handshake proving the client holds the certificate's private key. |

With DPoP, the public key is carried in the proof's `jwk` header; the resource server computes the thumbprint and compares it against the binding in the access token. With mTLS, the server compares the thumbprint of the client certificate in the TLS connection against the binding in the token.

Token binding does not turn an access token into an encrypted secret. The token still requires protection like a bearer credential; sender constraints add a usage condition rather than eliminating the need for TLS, short token lifetimes, revocation, and authorization policies.

## Distinguishing DPoP Keys and mTLS Keys

### DPoP Keys

DPoP uses a signing key pair for proofs. The client generates a private key and keeps it within its environment; the public key goes into the DPoP proof. When the Authorization Server issues a DPoP-bound access token, the token may carry a `cnf.jkt` confirmation claim matching the JWK thumbprint.

A DPoP private key is not a shared client secret. It should belong to a specific installation or security principal. Each device/installation should have its own dedicated key so that losing or revoking one device does not impact all users.

### mTLS Keys

mTLS uses X.509 certificates issued by a trusted CA or PKI. The client holds the private key corresponding to the certificate; when opening a TLS connection, the client proves key possession. The Authorization Server can issue access tokens bound to the certificate thumbprint, typically via `cnf.x5t#S256`.

Certificates have their own lifecycle: key pair generation, CSR creation, CA certificate issuance, deployment, renewal, revocation, and expiration. Replacing a certificate can change its thumbprint, even if the organization reuses the same public key in the new certificate. Thus, a token bound to an old certificate does not automatically bind to the new certificate.

### Client Authentication and Token Binding Are Two Different Purposes

mTLS can authenticate the client at the Token Endpoint, bind the access token to a certificate, or both. Configuring certificate-based client authentication does not automatically ensure that issued access tokens are sender-constrained; token binding must be issued by the Authorization Server and verified by the Resource Server per RFC 8705.

Similarly, a DPoP proof proves key possession for a request but does not replace all client authentication mechanisms at the Token Endpoint. Clearly define which key authenticates the client, which key binds the token, and which profile applies.

## Client Key Management Lifecycle

A secure key lifecycle needs an owner, states, and audit events at every stage:

```mermaid
stateDiagram-v2
    [*] --> Planned
    Planned --> Generated
    Generated --> Active
    Active --> RotationPending
    RotationPending --> ActiveNewKey
    Active --> SuspectedCompromise
    Active --> LostOrUnavailable
    SuspectedCompromise --> Revoked
    LostOrUnavailable --> Revoked
    ActiveNewKey --> RetiredOldKey
    Revoked --> ReEnrolled
    RetiredOldKey --> Destroyed
    ReEnrolled --> Active
    Destroyed --> [*]
```

Core stages:

1. **Inventory and ownership:** know which client, user, device, workload, or certificate identity owns the key.
2. **Generation:** generate keys using a cryptographic random generator and an algorithm permitted by the profile.
3. **Registration/binding:** register the public key/certificate or let the Authorization Server observe it in the flow; link tokens to the right key.
4. **Secure storage:** keep private keys in appropriate protected storage, restricting export and usage.
5. **Use:** sign proofs or perform TLS handshakes strictly within the intended client context.
6. **Rotation:** provision new keys/certificates and transition tokens/traffic to the new binding according to plan.
7. **Revocation:** block keys, certificates, tokens, or grants when lost/compromised.
8. **Retirement/destruction:** delete old keys per procedure and retain necessary audit metadata.

Never store private keys, seeds, or secrets in config files, source control, logs, telemetry, or support tickets. Public keys/thumbprints can be stored for identification, but never confuse a public key with a private key.

## Key Generation and Client Registration

### DPoP Key Generation

The client generates an asymmetric key pair using a trusted cryptographic library and an algorithm supported by the Authorization Server/Resource Server. DPoP proofs must use an allowed signing algorithm; never use `alg: none` or invent custom algorithms.

Design rules:

- Generate dedicated keys per installation/device or appropriate security principal.
- Use the platform's cryptographic random number generator.
- Prefer non-exportable keys if supported by the platform and recovery workflows are designed.
- Never send the private key to the Authorization Server; only the necessary public JWK/thumbprint appears in proofs/bindings.
- Record key identifier, creation time, algorithm, owner, and status; never record private material.
- If pre-registering public keys, verify the user/client and prevent registering a key onto another account.

In DPoP, the public JWK is embedded in the proof JWT. The Authorization Server can bind the access token to the public key's thumbprint; the Resource Server validates the proof and compares `cnf.jkt`. Clients must never alter the `cnf` claim inside a token.

### mTLS Certificate Enrollment

With mTLS, the client generates a private key and CSR inside a protected environment. The CA/PKI checks identity, policies, and issuance permissions before signing the certificate.

The certificate profile should define:

- Subject/SAN or URI identity bound to the client/workload.
- Key usage and extended key usage appropriate for client authentication.
- Algorithm, key length, and certificate validity period per policy.
- CA chain/trust anchors and certificate distribution method.
- Renewal, revocation, and certificate status checking workflows.

Do not share one certificate/private key across multiple organizations or workloads without an approved justification and risk controls. Granular identities enable scoped revocation and clear request attribution.

## Storing and Protecting Private Keys

The right level of protection depends on the client type:

| Environment | Protection Approaches to Consider | Risks to Address |
|---|---|---|
| Browser/SPA | Avoid leaving private keys or long-lived tokens in storage readable by arbitrary scripts; evaluate BFF and browser key APIs per threat model | XSS can invoke signing APIs or steal tokens even if keys are non-extractable. |
| Mobile/native | OS keystore/keychain, hardware-backed keys when available; bind to app/device and enforce access control | Root/jailbreak, malware, backup/restore, reinstall, and device loss. |
| Desktop/CLI | OS credential store, TPM, or hardware tokens where appropriate; restrict file/process permissions | Same-user malware, bad file permissions, profile copying, and shared machines. |
| Server workload | HSM/KMS, secret manager, or workload identity; restrict signing permissions per service | Credential leakage in CI/CD, images, environment variables, debug endpoints, or runtime compromise. |
| mTLS gateway/service mesh | Centrally managed certificate/key store, automated rotation, and issuance policies | TLS termination, header spoofing, and insecure certificate propagation. |

### Non-Exportable Does Not Mean Unabusable

A non-exportable private key can still be abused if an attacker gains permission to invoke signing operations on the device or process holding the key. For example, XSS cannot read a non-extractable private key, yet it can call application functions to generate valid requests if additional controls are lacking.

Therefore, combine:

- Authentication and authorization before sensitive signing operations.
- User presence/biometric confirmation when commensurate with risk.
- Restricting key usage and callable APIs.
- Runtime protection, XSS/malware defenses, and platform patching.
- Monitoring for anomalous key usage behavior.
- Revoking tokens/bindings when a device or workload is compromised.

Biometric/OS unlock typically unlocks only local key usage; never assume every individual request carries strong user verification unless the protocol and platform provide corresponding proof.

## Rotating DPoP Keys

DPoP-bound access tokens are tied to the thumbprint of a specific public key. If the client creates a new key pair, the thumbprint changes; old tokens remain bound to the old key.

A standard rotation workflow:

1. Generate a new DPoP key pair in secure storage.
2. Re-authenticate the client/user per policy and request a new token bound to the new public key.
3. Verify the new token contains `cnf.jkt` matching the new public key.
4. Switch new requests to the new token and proofs signed with the new private key.
5. Monitor errors/traffic still using the old token during the approved overlap window.
6. Revoke old tokens/grants or let them expire per policy; delete the old key when no longer needed.
7. Audit the rotation, key identifiers, and verification outcomes.

Never swap the private key in place and continue sending the old token. The Resource Server will observe that the proof thumbprint does not match `cnf.jkt` and must reject it.

If the Authorization Server supports token exchange or a workflow to reissue tokens for a new key, follow that exact profile/policy. Do not assume refresh tokens can automatically migrate sender bindings; verify what the provider supports and whether the refresh token is bound to the same key.

## Renewing and Rotating mTLS Certificates

Certificates have finite lifetimes. Before expiration, the system must issue a new certificate, distribute it, and transition connections to the new certificate.

When the new certificate has a different thumbprint, access tokens bound to the old certificate do not automatically become valid with the new certificate. A rotation plan must specify:

- When to issue new tokens bound to the new certificate.
- Whether overlapping two certificates is allowed during the transition window.
- During which window Resource Servers trust both certificate bindings.
- When to revoke the old certificate and associated tokens.
- How to handle connection pools/TLS sessions still using the old certificate.

Even if the same private key is retained while the CA issues a new certificate, the certificate thumbprint can still change. If the key pair changes as well, deploy the new public key and validate the CA chain. Never extend expired certificates or disable certificate status checks to avoid outages.

### Revoking Certificates

When a certificate's private key is lost or suspected of exposure, the CA/PKI must mark the certificate revoked per procedure. Verifying components can use CRL, OCSP, or the deployed certificate status mechanism.

Revoking the certificate alone may not block already-issued access tokens if the Resource Server fails to check certificate binding on every connection or if tokens are used in a TLS-termination architecture that fails to propagate identity properly. Address simultaneously:

- Revoking the certificate at the CA/PKI.
- Blocking the certificate thumbprint at the gateway/Resource Server if rapid response is required.
- Revoking associated access tokens/refresh tokens/grants per Authorization Server capabilities.
- Clearing or invalidating certificate/token binding caches.
- Issuing a new certificate after re-verifying the workload/client.

## Key Loss: Distinguishing Loss of Availability from Compromise

Not all key incidents are identical. The response depends on whether the key simply became inaccessible or an attacker might be able to use it.

| Scenario | Indicators | Initial Response |
|---|---|---|
| Device lost | Device is no longer under the owner's control | Mark the device/key binding as lost, revoke related sessions/tokens, and require re-enrollment on a new device. |
| Hardware failure or keystore reset | Key no longer exists or OS cannot access it | Treat the key as unavailable; re-authenticate and generate a new key. |
| Reinstall/restore without key migration | App reinstalled but keystore did not restore the old key | Never assume the old key can be recreated; re-enroll and issue new tokens. |
| Forgotten PIN/biometric lockout | User cannot unlock the keystore | Use OS/platform recovery; if the key is wiped or reset, perform re-enrollment. |
| Private key copied/exposed | Signs of export, malware, credential leak, or anomalous activity | Treat as compromise; revoke binding/certificate, tokens/grants, and rotate keys immediately. |
| Signing privilege abused | Key not exported, yet attacker can call signing APIs | Isolate device/process, revoke tokens, investigate runtime, and recover only after cleanup. |

### DPoP Key Loss

If a DPoP private key is permanently lost, the client can no longer generate valid proofs for tokens bound to that key. The client cannot simply create a new key and continue using old access tokens.

Recovery workflow:

1. Verify the user or workload via a recovery method independent of the lost key.
2. Mark the old device/key binding as lost or revoked.
3. Revoke associated access tokens, refresh tokens, or grants if identifiable; otherwise, apply a deny/revocation state scoped to the client/device/principal.
4. Generate a new DPoP key pair on the current device/installation.
5. Perform authorization/re-enrollment so the Authorization Server issues new tokens bound to the new key.
6. Verify `cnf.jkt` and test requests to the Resource Server.
7. Delete or disable old data/key metadata; audit the reason and timestamp.

If the old private key could be held by an attacker, do not wait for tokens to expire before blocking them. Revoke/deny the binding as soon as possible and audit activity that occurred during the suspected window.

### mTLS Private Key Loss

If a certificate's private key is lost without signs of exposure, the workload cannot complete an mTLS handshake with that certificate. Provision a new key pair and certificate, update client registration/trust chains, and issue new access tokens bound to the new certificate.

If the key is exposed, revoke the certificate immediately via CA/PKI procedures, block the thumbprint at Resource Servers/gateways, and revoke related tokens. Never issue a new certificate while leaving the old certificate accepted.

## Secure Re-Enrollment and Recovery

Recovery is the process of establishing a new credential/binding after the old credential is lost or revoked. Recovery is not an operation to "restore" a private key by trusting a claim from a new device.

A secure workflow should include:

1. **Identity proofing:** verify the user/workload using an independent, sufficiently strong method.
2. **Risk assessment:** inspect the new device, location, timing, recovery info changes, and fraud signals.
3. **Old binding revocation:** invalidate the old key/certificate binding, sessions, and related tokens.
4. **New key generation:** generate a new key on the new device/workload; private keys never traverse support channels.
5. **Registration:** bind the new public key/certificate to the verified principal/client.
6. **Token issuance:** issue new tokens with the new sender binding, least-privilege audience/scope, and appropriate lifetime.
7. **Notification and audit:** notify the user of credential changes, log who/which device/when, and provide a fraud-reporting path.

Never allow support staff to ask users to send private keys, seeds, certificate bundles containing private keys, or DPoP proofs for "inspection." Never transmit keys over email/chat/tickets.

### Recovery Codes and Backup Keys

Recovery codes can restore account access, but they should never contain or recreate sender-constrained private keys. When using a recovery code to verify a user, the system should still generate a new key and issue new tokens.

If an organization requires multiple devices, each device should have its own binding. Never copy a shared private key across every device to simplify recovery; doing so enlarges the blast radius and makes revoking a single device difficult.

## Managing Multiple Devices and Multiple Keys

A user may log in from a phone, laptop, and tablet. Each installation should have its own key identifier and independent status:

| Attribute | Example |
|---|---|
| Principal | Verified `(issuer, subject)` |
| Device/installation ID | `device-72a1` |
| Key ID | `dpop-key-2026-04` or certificate thumbprint |
| Binding type | DPoP or mTLS |
| Created/last used | Creation timestamp and most recent usage timestamp |
| Status | Active, rotation-pending, lost, suspected, revoked |
| Token/grant reference | Grants/tokens issued with that binding if linkable |

A device management page can allow users to view and revoke a single device. Revocation must occur server-side, update token/grant state, and propagate to Resource Servers within SLA. Removing a device row from the UI without invalidating the server-side binding is not revocation.

Never use a single key across all of a user's devices. If one device is lost, the organization must be able to revoke that specific binding without disrupting all remaining devices, unless there are signs of widespread account compromise.

## Token Lifecycle When Keys Change

Sender-constrained access tokens are tied to a specific key. When a key changes, check which tokens still depend on the old key:

- Active access tokens: work only while the client proves the old binding.
- Refresh tokens: may be bound to the client/key per policy; never assume a new key can be used unless a defined rebind mechanism exists.
- Token exchange: may be an option to issue tokens for another resource/audience, but does not resolve recovery if the subject/client no longer holds a valid credential.
- RP sessions: may persist independently of the DPoP key, but assurance level and device posture must be re-evaluated after an incident.

When a key is compromised, revoke all potentially affected credentials rather than just the single observed token. Scope includes refresh token families, authorization grants, client assertion keys, mTLS certificates, and sessions depending on actual relationships.

### Overlap During Rotation vs. Compromise

Planned rotation may require a brief overlap window to shift traffic. Compromise is an emergency: never extend overlap merely to avoid disruption. Distinguish clearly:

| Case | Overlap | Action |
|---|---|---|
| Planned rotation | Short-term allowed, with a hard end date | Issue new token, shift traffic, monitor, revoke old key/token. |
| Key lost without signs of exposure | Assess scope; old binding is generally unusable | Mark lost, re-enroll, issue new token; revoke per policy. |
| Key suspected of compromise | Maintain zero unnecessary overlap | Isolate, revoke immediately, rotate/re-enroll, and investigate. |

## Responding to a Compromised Key Incident

When a private key is suspected of compromise, treat it as a credential incident:

1. Identify the affected key ID, certificate thumbprint, client, principal, device/workload, and resource servers.
2. Isolate the device/process or workload to prevent continued use of the key.
3. Revoke the certificate at the CA/PKI for mTLS; block the key binding at the Authorization Server/Resource Server for DPoP.
4. Revoke related access tokens, refresh token families, grants, or sessions as supported.
5. Invalidate caches and broadcast revocation events to all gateways/replicas/resource servers.
6. Audit logs for issuance, token exchange, introspection, DPoP proofs, TLS certificate identities, and API requests.
7. Identify unauthorized requests and business side effects; coordinate with resource owners to remediate.
8. Generate a new key/certificate after verifying the device/workload is clean and the principal is safely recovered.
9. Monitor post-recovery activity and re-test sender binding.

Do not merely delete the public key from a client registry and assume tokens are invalidated. Resource Servers may continue accepting tokens if binding/revocation state is not updated.

## Testing the Key Lifecycle

Testing should cover both normal and failure scenarios:

- Generate a new DPoP key, request a token, and verify `cnf.jkt` matches the thumbprint.
- Send a request with a proof signed by a different key; the Resource Server must reject it.
- Generate a new key yet continue sending the old token; the server must reject due to binding mismatch.
- Rotate the DPoP key, issue new tokens, and verify old tokens are handled per policy.
- Renew an mTLS certificate with a different thumbprint; old tokens must not be accepted automatically with the new certificate.
- Expired or revoked certificate; connections/tokens must be rejected according to checked status.
- Device loss, reinstall, or keystore reset; recovery generates a new key and revokes the old binding.
- Simulate private key compromise; verify revocation, cache invalidation, and propagation to all replicas.
- Attempt API access with a copied token lacking the corresponding private key/certificate.
- Test multi-device: revoking one device does not impact other devices unless policy requires full account revocation.
- Replay a DPoP proof and verify `jti`/nonce/replay cache enforcement.
- Verify logs, crash reports, backups, and telemetry contain no private keys or raw tokens.

Measure the time from reporting loss/compromise until every Resource Server rejects tokens tied to the old binding. This is a critical operational metric, not merely a unit test outcome.

## Common Mistakes and Defenses

| Mistake | Consequence | Defense |
|---|---|---|
| Sharing a private key across multiple devices | Losing one device can impact all devices; hard to revoke individually | Give each device/installation its own key binding. |
| Storing private keys in source/configs/logs | Keys get copied and used outside the client | Secure storage, secret manager/HSM, and redaction. |
| Assuming non-exportable keys cannot be abused | Malware/XSS can still invoke signing operations | Protect runtime, gate signing operations, user presence, and monitoring. |
| Swapping DPoP keys while keeping old access tokens | Proof thumbprint fails to match `cnf.jkt` | Issue new tokens bound to the new key; handle old tokens per policy. |
| Issuing a new certificate without handling old tokens | Old tokens may be misused or cause outages | Plan overlap, issue new tokens, and revoke old bindings. |
| Revoking only the certificate while ignoring tokens/caches | Resource Servers may keep accepting tokens via stale state | Revoke certificate, tokens/grants, bindings, and invalidate caches. |
| Recovering by sending private keys through support | Credentials risk further exposure | Re-enroll with a new key; support never handles private keys. |
| Deleting a device from the UI without server-side revocation | Old tokens continue working | Update binding/grant state and verify propagation. |
| Allowing long overlap during key compromise | Attackers keep using the old key | Emergency revoke; overlap is strictly for planned rotation. |
| Using certificates for client auth and assuming tokens are sender-constrained | RS skips token/certificate binding checks | Distinguish client authentication from certificate-bound access tokens. |

## Comprehensive Example

A mobile application uses DPoP-bound access tokens to call account APIs. Each installation has a dedicated DPoP key pair stored in a secure hardware-backed keystore when supported by the device.

1. The user logs in via OIDC Authorization Code + PKCE.
2. The app generates a DPoP key pair and sends matching proofs during token acquisition.
3. The Authorization Server issues an access token with `cnf.jkt` matching the installation's public key.
4. Every API request includes a fresh DPoP proof; the Resource Server verifies the signature, `htm`, `htu`, `iat`, `jti`, `ath`, and key thumbprint.
5. The user loses their phone. They log into the device management portal via an independent recovery flow and report the old installation lost.
6. The backend marks the old device/key binding as lost, revokes related sessions/tokens/grants per policy, and propagates events to Resource Servers.
7. The user logs in on a new phone. The app generates a new key pair, completes re-enrollment, and receives new tokens with the new `cnf.jkt`.
8. Requests using the old token with proofs from the new key are rejected. The old device is also rejected once revocation propagation finishes.
9. Audits record the loss report time, old key binding, new key binding, revoked tokens/grants, and propagation latency.

If there are signs malware used the old key before loss was reported, the incident escalates to a key compromise: investigate requests, side effects, and perform broader revocation matching the impact scope.

## Key Principles to Remember

- Sender-constrained tokens bind access tokens to a key/certificate; tokens must still be protected as credentials.
- DPoP uses `cnf.jkt` to bind tokens to a public JWK; mTLS typically uses `cnf.x5t#S256` to bind tokens to a client certificate.
- mTLS client authentication and certificate-bound access tokens are two distinct goals; verify token binding at the Resource Server.
- Private keys must be generated, stored, used, rotated, revoked, and destroyed under an owned/audited lifecycle; never log or send private material through support.
- Each device/installation should have its own binding to scope revocation and shrink the blast radius.
- When a DPoP key changes, old tokens stay bound to the old thumbprint; issue new tokens for the new key per policy.
- When an mTLS certificate changes, the thumbprint can change; old tokens do not automatically bind to the new certificate.
- Key loss requires re-enrollment; suspected compromise requires isolation and emergency revocation without extended overlap.
- Recovery codes verify account recovery rights rather than restoring private keys; generate a new key and issue new tokens.
- Revocation must update certificate/key bindings, tokens/grants, caches, and all Resource Servers; removing a device from the UI is insufficient.
- Test key loss, key rotation, certificate renewal, multi-device, proof replays, and post-revocation propagation time.

## References

- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449.html)
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705.html)
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700.html)
- [RFC 7517 — JSON Web Key (JWK)](https://www.rfc-editor.org/rfc/rfc7517.html)
- [RFC 7519 — JSON Web Token (JWT)](https://www.rfc-editor.org/rfc/rfc7519.html)
