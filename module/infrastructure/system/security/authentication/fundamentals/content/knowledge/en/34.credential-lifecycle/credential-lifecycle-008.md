# Credential Destruction — Secure Credential Revocation and Destruction

> **Chapter:** Credential lifecycle  
> **Topic:** Credential destruction

**Credential destruction** is the process of terminating a credential's usability and safely handling every copy, secret key, or verification artifact associated with it when the credential is no longer needed, is lost, exposed, expired, or when an account reaches end of life. A credential can be a password verifier, passkey registration, TOTP seed, recovery code, API key, refresh token, private key, certificate binding, or workload secret. Each type requires distinct revocation and destruction techniques.

Destroying a credential is more than deleting a row in a database. A credential might still be accepted by caches, issued tokens, replicas, backups, queues, devices, secret managers, or external services. For signed self-contained tokens, copies can continue verifying until expiry even if the issuer's record was deleted. For passkeys, the server normally stores only the public key; the private key resides in the authenticator and cannot be remotely wiped by the server. For certificates, the certificate itself is typically public data, whereas the private key is the secret needing protection.

This lesson belongs to the **SECURITY_AUTHENTICATION_FUNDAMENTALS** module, connecting credential destruction to passwords, MFA, passkeys, certificates, tokens, sessions, SSO, recovery, and account lifecycles. The focus is distinguishing revoke, disable, rotate, and destroy; locating everywhere credentials exist; choosing appropriate destruction methods; handling distributed state; and proving destroyed credentials no longer grant access.

## 1. Learning Outcomes

After this lesson, learners will be able to:

1. Distinguish revocation, disablement, rotation, logical deletion, and physical destruction/crypto-erasure.
2. Inventory credentials and locate primary stores, verifiers, copies, caches, and backups.
3. Select destruction methods appropriate for password verifiers, tokens, API keys, passkeys, TOTP seeds, certificates, and private keys.
4. Revoke sessions, refresh tokens, access tokens, and related credentials based on compromise severity.
5. Design a revoke-first, purge-later sequence to shrink lingering access windows.
6. Handle replicas, caches, queues, backups, logs, secret managers, and third-party systems.
7. Apply cryptographic erasure, secure media sanitization, and zeroization within their real technical limits.
8. Maintain retention, legal holds, audits, and destruction evidence without retaining secrets.
9. Test replay, stale credentials, race conditions, and post-destruction reuse.

## 2. Why Does Credential Destruction Matter?

Credentials are proofs allowing a principal to authenticate or a system to access resources. Once a credential should no longer be permitted, every still-valid copy becomes attack surface.

Examples:

- An employee leaves, yet an old API key keeps running in an automated job;
- A user loses a phone, yet the old passkey registration is still accepted by the RP;
- A password leaks and the user changes it, yet a stolen refresh token remains active;
- A certificate expires, yet its private key remains inside an old container image;
- A TOTP authenticator is removed in the UI, yet its seed persists in database backups;
- A JWT access token carrying an old role keeps getting accepted by APIs after permissions were revoked.

Proper destruction reduces credential reuse, limits attacker dwell time, and supports data retention compliance.

## 3. Distinguishing Revoke, Disable, Rotate, and Destroy

These operations are frequently lumped together as "deleting a credential," yet they yield different outcomes.

| Operation | Meaning | Example |
| --- | --- | --- |
| **Disable** | Temporarily pause credential acceptance, potentially reversible | Temporarily locking an API key during investigation |
| **Revoke** | Mark a credential or grant permanently invalid | Revoking a refresh-token family or certificate |
| **Rotate** | Replace an old credential with a new one | Replacing an API secret, signing key, or TOTP seed |
| **Logical delete** | Remove/hide a record from normal usage paths | Deleting a passkey registration from an account |
| **Destroy** | Render credential or key material unusable per storage model | Deleting encryption keys or sanitizing storage media |
| **Expire** | Credential loses validity automatically over time | Access token reaching expiry |

Revoke and destroy are not synonymous. A certificate can be revoked while copies of the certificate still exist; the private key must be handled separately. A JWT may be marked revoked in a system while copies still sit on clients. A database row can be logically deleted while data remains in backups.

### 3.1. Revoke First, Destroy Later

In many scenarios, the safe order is:

1. Stop accepting the credential at authorization/verification checkpoints;
2. Revoke related sessions, tokens, and credentials;
3. Update caches, replicas, and integrated systems;
4. Confirm no legitimate usage paths remain;
5. Destroy key material or credential data per retention policy;
6. Record completion evidence.

Deleting data before consistent revocation is in place allows another service holding a copy to keep accepting the credential.

## 4. Scoping Credentials for Destruction

Before destroying anything, identify who owns the credential, where it is used, and what access it can grant.

### 4.1. Inventory

An inventory may include:

- Principal/account/tenant or workload owner;
- Credential type and identifier;
- Issuer or issuing system;
- Purpose, scope, and audience;
- Storage locations for verifiers, private keys, or secrets;
- Devices or applications actively using it;
- Creation, expiration, and last-used timestamps;
- Dependent sessions, tokens, or services;
- Status (`active`, `disabled`, `revoked`, or `destroyed`);
- Requester, approver, and destruction reason.

Never store plaintext secrets in the inventory. Use credential IDs, key IDs, or protected references.

### 4.2. Identifying Dependencies

One credential may serve multiple services. Before rotating or destroying, identify:

- Which APIs/clients use it;
- Which jobs, scheduled tasks, containers, or mobile apps depend on it;
- Which tokens were minted from it;
- Which keys encrypt or sign other data;
- Which third-party services require revocation notices;
- Whether backup credentials or recovery paths need updating.

During an active compromise, prioritize blocking usage first and then deal with service disruption. During scheduled changes, deploy the new key, migrate consumers, verify, and then revoke the old key.

## 5. Data Layers to Consider During Destruction

Credentials can reside across multiple layers:

~~~mermaid
flowchart TD
    C["Credential / key material"] --> A["Primary store: database / vault / HSM"]
    C --> B["Application memory / process"]
    C --> D["Cache / replica / read model"]
    C --> E["Client device / authenticator"]
    C --> F["Issued tokens / sessions"]
    C --> G["Backups / snapshots / exports"]
    C --> H["Logs / telemetry / support artifacts"]
    C --> I["Third-party providers / integrations"]
    A --> J["Revoke and destruction workflow"]
    B --> J
    D --> J
    E --> J
    F --> J
    G --> J
    H --> J
    I --> J
~~~

### 5.1. Primary Store

Databases, secret managers, HSMs, or KMS may hold verifiers, secrets, or key references. Delete or invalidate via the platform's lifecycle APIs. Deleting a primary record does not necessarily purge backups or replicas.

### 5.2. Caches and Read Replicas

Caches can continue returning a stale `active` status. Implement invalidation or versioning/fencing mechanisms, enforce appropriate TTLs, and verify every API instance. When caches cannot be invalidated instantaneously, policy must define maximum staleness windows and which actions must fail closed.

### 5.3. Clients and Authenticators

Passkey/security key private keys typically live inside authenticators. An RP can remove the credential registration and reject that credential ID, yet cannot remotely erase the private key from the user's device. Guide users to remove the credential from their device/ecosystem when a device is lost or resold.

### 5.4. Tokens and Sessions

An originating credential may have minted sessions or tokens. Destroying a password or API key does not automatically destroy previously issued sessions/tokens. Maintain dependency maps and separate revocation rules.

### 5.5. Backups, Snapshots, and Exports

Data can persist in backups per retention schedules. When deleting an individual record from immutable backups is infeasible or prohibited by retention policies, restrict backup access, encrypt backups, enforce retention limits, and apply approved purge/crypto-erasure procedures.

### 5.6. Logs and Telemetry

Never logging secrets in the first place is the best control. If a credential ever appeared in logs, scope all copies, indexes, exports, and retention; restrict access and handle under incident/data-retention policies. Never alter audit history in ways that break forensic integrity.

## 6. Destroying Passwords and Password Verifiers

Servers typically do not store plaintext passwords; they store password verifiers produced via password hashing/KDF with unique salts and configured parameters.

### 6.1. When Passwords Change or Accounts Close

- Mark the old password verifier unacceptable;
- Replace with a new verifier after verifying the right user;
- Revoke sessions/refresh tokens per policy;
- Delete old verifiers from primary stores per retention;
- Handle replicas, backups, and logs per policy;
- Never write old or new passwords into audit records.

### 6.2. Password Hashes Remain Sensitive Data

Hashes are not plaintext passwords, yet remain vulnerable to offline cracking if the database leaks. Protect them like credential material: access controls, encryption at rest, backup protection, and retention limits. When an account is no longer needed, delete verifiers per policy and address copies.

### 6.3. You Cannot Make an Attacker Forget a Known Password

If an attacker already knows a password, deleting the server-side verifier stops login with that password on this system, yet cannot erase the secret from the attacker's knowledge. The user may have reused that password on other services. Alert users and advise changing passwords elsewhere when reuse or compromise is evident.

## 7. Destroying API Keys, Client Secrets, and Workload Secrets

API keys and client secrets are typically bearer credentials. Anyone possessing the secret can exercise its associated permissions.

### 7.1. Revocation Workflow

1. Identify key ID, owner, scope, consumers, and environment;
2. Block the key at the authorization layer or secret validation service;
3. Revoke tokens minted from that key if policy requires;
4. Update vaults, caches, and consumers;
5. Delete old secrets from storage per retention;
6. Verify requests using the old key are rejected;
7. Log an audit event and notify the owner.

### 7.2. Controlled Rotation

For periodic rotation:

- Generate a new key with minimal scope;
- Store it in the secret manager;
- Migrate consumers to the new key;
- Verify operation;
- Revoke the old key;
- Purge the old version per retention.

Upon compromise, immediate revocation—accepting downtime—may be required instead of keeping an overlap.

### 7.3. Workloads and Container Images

Never embed secrets in source code, container image layers, or build logs. If a secret ever entered an image, publishing a new image does not purge old layers from registry caches. Revoke the secret, handle images/tags/layers per registry policy, and inspect related artifacts and logs.

## 8. Destroying Access Tokens, Refresh Tokens, and Sessions

Tokens and sessions have lifecycles independent of the credentials that created them.

### 8.1. Refresh Tokens

Refresh tokens can typically be revoked at the authorization server. When using rotation, reuse detection can trigger revoking the entire token family. Upon account compromise or deprovisioning, revoke refresh tokens and related families per policy.

### 8.2. Opaque Access Tokens

Opaque tokens can be checked via introspection or server-side state. Revoking the token record/reference causes resource servers to reject it once state updates and caches expire or invalidate.

### 8.3. Self-Contained JWT Access Tokens

Signed JWTs can continue verifying offline until `exp` if resource servers validate only signatures and claims. Deleting a record at the authorization server does not make existing JWT copies disappear.

Mitigations:

- Short TTLs aligned with risk;
- Introspection or online status checks for sensitive actions;
- Denylists or revocation references where needed;
- Session/authorization version checks at APIs;
- Revoking a signing key only when the key itself is compromised or when all tokens signed by it must be invalidated.

Never rotate a system-wide signing key just to revoke one user's token if doing so causes excessive blast radius. Choose revocation mechanisms matched to scope.

### 8.4. Session Cookies

Revoke sessions server-side, increment session versions, or mark sessions revoked; clearing the browser cookie is only a UX step. Stolen cookies can still be sent to the server unless the server-side session is invalidated.

## 9. Destroying Passkey and WebAuthn Registrations

For passkeys/WebAuthn, an RP typically stores the credential ID, public key, sign counter/metadata, and account binding. The private key lives in the authenticator or sync ecosystem.

### 9.1. RP-Side Destruction

- Mark the registration revoked or remove it from the active credential list;
- Reject assertions bearing revoked credential IDs;
- Revoke related sessions/tokens if the credential was compromised;
- Record the credential reference and revocation timestamp;
- Notify the user and advise removing the credential from the device if needed.

### 9.2. Limits of Remote Deletion

An RP cannot delete a private key from a user's authenticator. Removing the registration at the RP stops that server from trusting the credential, yet private key copies may still live on the device, in a cloud sync account, or in platform backups.

If a device is lost, revoke the registration at the RP immediately; then instruct the user to delete the passkey from their device/ecosystem when possible. Never wait for physical deletion on the device before revoking server-side.

### 9.3. Credential IDs and Backup Passkeys

An account may hold multiple passkeys. Destroying one credential must not accidentally wipe all remaining credentials. Match exact credential IDs and avoid confusing multiple devices or synced passkeys.

## 10. Destroying TOTP, Push Authenticators, and Recovery Codes

### 10.1. TOTP Seeds

Servers store TOTP secrets to verify codes. When an authenticator is lost or replaced:

- Mark the old seed revoked;
- Reject all future TOTP codes from that seed;
- Delete or crypto-erase the secret per retention;
- Revoke related sessions/tokens upon compromise;
- Enroll a new seed through a sufficiently strong authentication flow.

If the secret is encrypted with envelope encryption, deleting the Data Encryption Key (DEK) can crypto-erase the ciphertext, provided every copy of the DEK, backups, replicas, and Key Encryption Key (KEK) is accounted for.

### 10.2. Push Authenticators

Revoke the device binding, push subscription, and device-verification key material. Remove the subscription from the notification provider if supported. Do not merely delete a device's display name from the UI.

### 10.3. Recovery Codes

Mark codes used or revoked; when issuing a new batch, invalidate the entire prior batch. If stored as hashes, purge records/verifiers per retention. Never retain plaintext in audit logs as proof of destruction.

## 11. Certificates and Private Keys

Certificates and private keys play different roles:

- A certificate holds a public key and identity metadata; it is not secret;
- A private key is confidential material used to sign or prove control;
- Certificate revocation informs relying parties the certificate is no longer trusted;
- Destroying a private key prevents generating new signatures with it, though it does not erase existing signatures.

### 11.1. Revoking Certificates

In PKI, use appropriate revocation mechanisms such as CRL or OCSP per profile and infrastructure. Relying parties must check status per policy; checking only the chain and validity window without revocation checks lets revoked certificates remain accepted in some deployments.

### 11.2. Destroying Private Keys

Private keys may live in HSMs, TPMs, smart cards, keystores, files, or secret managers. Use device or platform zeroize/destroy commands. With HSMs, confirm the key object is destroyed and cannot be restored from backups or replicas outside policy.

### 11.3. Key Compromise

If a private key leaks:

1. Revoke the certificate/key identity;
2. Update CRL/OCSP or trust registries;
3. Rotate the key pair and issue a new certificate;
4. Identify which signatures, tokens, or data may have been affected;
5. Revoke dependent sessions/credentials;
6. Preserve forensic evidence and sanitize copies per incident policy.

## 12. Destroying Signing Keys, Encryption Keys, and KMS Material

Not every key is an end-user credential, yet key material can authenticate systems, sign tokens, or protect other credentials.

### 12.1. Signing Keys

If a signing key signs JWTs, SAML assertions, or artifacts, destroying it can affect everything signed by it. Determine scope, overlap duration, key IDs, verifier caches, and token lifetimes.

If compromised, stop signing with that key, remove it from JWKS/metadata trust per procedure, issue a new key, and evaluate already-signed tokens. During routine rotation, maintain policy-defined overlap to avoid breaking unexpired valid tokens.

### 12.2. Encryption Keys and Crypto-Erasure

If data is encrypted with a DEK, destroying all copies of the DEK can render ciphertexts unrecoverable. This is cryptographic erasure. It is effective only when:

- Encryption algorithms and key management are sound;
- No key copies remain in backups, exports, memory dumps, or other systems;
- The KEK cannot reconstruct the DEK;
- Key versions and mappings are tracked accurately;
- No plaintext copies exist elsewhere.

Deleting a key reference from a database while leaving the key material in KMS or backups is not complete crypto-erasure.

### 12.3. Never Destroy Shared Keys Without Assessment

One key might protect multiple accounts or tenants. Destroying a shared key can permanently break legitimate data access for many users. Analyze blast radius, migration, backups, and recovery workflows before destruction.

## 13. Data and Media Destruction Methods

Methods depend on storage type, sensitivity, and organizational requirements.

| Method | How It Works | Limitations |
| --- | --- | --- |
| **Logical deletion** | Deletes record or marks deleted | Copies may persist in logs, replicas, backups |
| **Cryptographic erasure** | Destroys key so ciphertext is undecryptable | Must control all key copies and plaintext copies |
| **Overwrite/sanitization** | Overwrites or runs media sanitize functions | Depends on media type and controller |
| **Secure erase / sanitize command** | Device-supported storage sanitization command | Must verify implementation and completion |
| **Physical destruction** | Physically destroys media via approved process | Requires chain of custody and verification |
| **Memory zeroization** | Overwrites memory regions holding secrets | Runtimes/compilers/GC may leave uncontrolled copies |

### 13.1. SSDs and Wear Leveling

Overwriting a file on an SSD does not guarantee every physical block that once held the data was overwritten due to wear leveling, over-provisioning, and controller remapping. Use vendor-supported sanitize/secure-erase commands or crypto-erasure with proper encryption design; follow organizational media sanitization procedures.

### 13.2. Managed Runtimes

In runtimes with garbage collectors, immutable strings, or copy-on-write semantics, applications struggle to guarantee a secret exists in only one memory location. Zeroization is best-effort if the runtime or library lacks reliable primitives. Minimize secret lifetime in memory, use dedicated secret types/APIs, avoid logging, and clear buffers per platform guidance.

### 13.3. Cloud Storage

Deleting an object might only create a delete marker or leave older versions intact. Check versioning, replication, snapshots, lifecycle rules, retention locks, and provider deletion semantics. Never claim complete deletion solely because a delete API call returned success.

## 14. Backups, Replicas, and Immutable Retention

Credentials may sit inside backups used for disaster recovery. Deleting a single record from immutable backups may be impossible or prohibited by retention policy.

### 14.1. Handling Copies

- Identify backup sets and their expiration dates;
- Restrict backup restore and access permissions;
- Encrypt backups using separately managed keys;
- During restore, run tombstone/revocation reconciliation before serving traffic;
- Never allow revoked credentials to resurrect after a restore;
- Purge backups on the approved retention schedule.

### 14.2. Tombstones and Revocation Ledgers

When older backups might contain destroyed credentials, systems need a newer source of truth such as a revocation ledger, account version, or tombstones. During backup recovery, replay the ledger to strip revoked credentials before permitting authentication.

### 14.3. Legal Hold and Retention

Certain data must be preserved for investigations, litigation, or retention mandates. Under a legal hold, never delete audit evidence arbitrarily. Instead, separate preserved evidence from secrets usable for authentication. Retain credential identifiers, hashes, event metadata, and chain of custody while revoking active keys/secrets.

## 15. Destroying Credentials in Distributed Systems

A credential may be checked across many services, regions, and caches. Revoking only in the primary database is rarely enough.

### 15.1. Revocation Propagation

A workflow may:

1. Persist `revoked` status and increment credential/account version at the authoritative source;
2. Emit an event via a transactional outbox;
3. Consumers update caches, replicas, and authorization services;
4. Resource servers check version/status or introspection;
5. Integrated services receive revocation events/API calls;
6. Reconciliation confirms all consumers applied the update;
7. Only then purge key material per retention.

### 15.2. Fencing and Stale Caches

Monotonically increasing versions allow APIs to reject stale state. For example, if a request/token carries a lower credential version than current, reject it. This works only if every verification point checks the version and caches enforce clear invalidation/TTLs.

### 15.3. Event Delivery

Events may arrive late, duplicated, or out of order. Consumers need idempotency and version checks. If a revocation event is lost, reconciliation must catch it. For compromised credentials, online deny checks for sensitive actions may be required instead of waiting on an event bus.

### 15.4. In-Flight Requests

A request might pass authentication before revocation yet commit afterward. For sensitive operations, recheck account/credential/session versions at commit time. Do not allow pre-revocation requests to complete post-revocation if policy demands immediate blocking.

## 16. Destruction on Offboarding, Device Loss, or Compromise

### 16.1. Employee Offboarding

- Revoke memberships and roles;
- Disable/revoke corporate passwords, passkeys, certificates, and API keys;
- Revoke sessions, refresh tokens, and service credentials;
- Remove devices from MDM/IdP per policy;
- Transition mailboxes, data ownership, and running workloads;
- Synchronize SSO/SCIM and downstream applications;
- Retain audits and completion evidence.

### 16.2. Lost Devices

- Revoke passkey registrations or device-bound credentials at the RP;
- Revoke sessions and refresh tokens on that device;
- Remove device bindings and push subscriptions;
- Assess data/secrets stored on the device;
- Guide removing ecosystem-synced credentials when the user is still able;
- Issue backup credentials through a sufficiently strong recovery flow.

### 16.3. Compromised Credentials

Prioritize containment:

1. Block the credential at verifiers/resource servers;
2. Revoke tokens/sessions minted from that credential;
3. Rotate dependent credentials if the same secret/key was used elsewhere;
4. Determine exposure start time and scope;
5. Locate copies in logs, artifacts, backups, and external systems;
6. Notify and recover per policy;
7. Destroy key material/copies after preserving required evidence.

Never delay revoking access until every purge step finishes.

## 17. Evidence and Verifying Destruction

A successful delete call does not prove a credential can no longer be used. Verify according to credential type and system scope.

### 17.1. Recordable Evidence

- Credential ID/key ID;
- Principal/tenant reference;
- Operation type: disabled, revoked, rotated, destroyed;
- Actor, approver, and reason;
- Start and completion timestamps;
- Confirmed systems, replicas, and providers;
- Policy/retention version;
- Negative test outcome confirming old credential rejection;
- Exceptions or copies remaining under retention.

Never store raw secrets as proof of destruction. Never screenshot or export private keys or recovery codes to prove they existed.

### 17.2. Negative Testing

Attempt using the old credential in a test environment or controlled check and verify rejection. For self-contained JWTs, verify resource servers enforce revocation/version/introspection or that tokens expired per policy. For passkeys, send an assertion with the revoked credential ID and verify RP rejection.

### 17.3. Verifying All Consumers

Use inventory and acknowledgements to confirm each service processed the revocation event. If a consumer fails to respond, record a `pending` state and apply containment rather than reporting full completion.

## 18. Authorization and Separation of Duties

Destroying credentials can disrupt operations or permanently lock out data. Permissions must be proportional.

- Users may self-revoke their own credentials after authentication;
- Admins manage credentials only within assigned scopes;
- Destroying shared signing keys or KMS keys requires approval and impact review;
- Break-glass revocation requires independent auditing;
- Requester and approver may need separation for large blast-radius changes;
- Never let clients submit another user's credential ID for deletion without verifying ownership.

During active compromise, emergency revocation may proceed rapidly per policy; follow up with post-incident review, justification, and auditing.

## 19. Pseudocode: Revoke and Destroy

~~~text
revoke_credential(credential_ref, actor, reason):
    require actor_is_authorized_for_scope(actor, credential_ref)
    require reason_is_recorded(reason)

    begin transaction
    credential = load_credential_for_update(credential_ref)
    require credential exists
    if credential.status in [REVOKED, DESTROYED]:
        return existing_result

    credential.status = REVOKED
    credential.version = credential.version + 1
    credential.revoked_at = now
    write_audit_event_without_secret(credential, actor, reason)
    write_outbox_event("CREDENTIAL_REVOKED", credential.ref, credential.version)
    commit

    notify_dependents_and_revoke_derived_sessions(credential)
    verify_old_credential_is_rejected(credential)
    return REVOCATION_PENDING_OR_CONFIRMED
~~~

~~~text
destroy_credential_material(credential_ref, retention_policy):
    require credential.status == REVOKED
    require dependent_services_acknowledged_or_exception_approved()
    require retention_policy_allows_destruction()
    require legal_hold_checked()

    identify_all_key_and_secret_copies(credential_ref)
    destroy_or_crypto_erase_material_using_platform_api()
    verify_no_active_key_reference_remains()
    record_destruction_evidence_without_secret()
    return DESTROYED_OR_EXCEPTION_RECORDED
~~~

This pseudocode shows conceptual ordering. Production implementations require idempotency, transactional outboxes, retries, timeouts, provider-specific deletion APIs, approvals, retention checks, and partial-failure handling. Never mark `DESTROYED` if only one service revoked while copies or other consumers remain unverified.

## 20. Testing Credential Destruction

Test in staging or dedicated test environments of your secret manager/HSM. Use synthetic credentials, test keys, and non-sensitive data.

| Category | Scenario | Expected Result |
| --- | --- | --- |
| Password | Login with old password after reset | Rejected |
| Password verifier | Account deleted per policy | Old verifier can no longer be used |
| API key | API call with revoked key | Rejected |
| Secret rotation | Consumers migrate to new secret | Old secret revoked after cutover |
| Refresh token | Use revoked refresh token | Token endpoint rejects |
| JWT access token | Old token after role/credential revocation | Resource server rejects per version/revocation/expiry policy |
| Session | Use revoked cookie | Server rejects even though cookie remains in browser |
| Passkey | Assertion using revoked credential ID | RP rejects |
| TOTP | Use revoked seed | Codes no longer valid |
| Recovery code | Reuse consumed/revoked code | Rejected |
| Certificate | Use revoked certificate | Relying party detects revocation per policy |
| Private key | Sign with HSM-destroyed key | Device rejects operation |
| Cache | Cache holds stale active status | Versioning/invalidation prevents accepting stale state |
| Replica | Read replica lags behind | Sensitive action fails closed or waits for sync |
| Event loss | Revocation event misses consumer | Reconciliation detects and retries |
| Out-of-order | Old event arrives after newer revoke event | Consumer does not restore active state |
| Backup restore | Old snapshot containing revoked credential restored | Tombstone/revocation ledger applied before serving |
| Object versions | Delete marker created while old versions remain | Lifecycle/sanitization enforces retention |
| Legal hold | Credential evidence must be retained | Necessary metadata retained while secret stays revoked |
| In-flight request | Request passes auth pre-revoke, commits post-revoke | Version rechecked at commit per policy |
| Partial failure | One provider fails to confirm destruction | Do not report full completion; log exception and contain |
| Audit | Credential destroyed | Records actor, scope, reason, and evidence without secrets |

### 20.1. Security Invariants

- Revoked credentials must not be accepted at any verifier within SLA;
- Deleting a database row must not be treated as destroying all copies;
- Self-contained JWTs and sessions must have appropriate revocation/expiry controls;
- Authenticator private keys must not be assumed remotely erasable;
- Public certificates and private keys must be handled separately;
- Backup restores must never resurrect revoked credentials;
- Shared keys must never be destroyed without blast-radius/retention analysis;
- Audits must prove actions without storing secrets.

## 21. Common Implementation Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Deleting a DB row and considering it done | Caches, backups, or tokens stay active | Revocation propagation and destruction inventory |
| Clearing only client cookies | Copied session cookies still work | Revoke server-side sessions |
| Assuming JWTs vanish when records are deleted | Self-contained tokens verify until `exp` | Short TTLs, introspection, versioning, or denylists |
| Hiding passkeys in UI without revoking verifiers | RP still accepts assertions | Revoke credential ID server-side |
| Assuming passkey private keys can be remotely wiped | Overestimates device control | Revoke at RP and instruct deletion on authenticator |
| Revoking certificate while ignoring private key | Exposed key can still sign | Revoke cert and destroy/rotate private key |
| Logging secrets | Secrets persist in indexes/exports | Never log secrets; run incident response if leaked |
| Deleting object leaving prior versions | Data copies remain accessible | Handle versioning/retention/lifecycle |
| Backup restore reviving old credentials | Revoked credentials accepted again | Tombstones/revocation ledger |
| Failing to revoke derived sessions/tokens | Attacker retains access | Dependency mapping and policy-based revocation |
| Deleting shared KMS key without review | Multi-tenant data loss | Impact review, approval, and staged migration |
| Zeroizing managed strings leaving copies | Secret remains in memory | Minimize lifetime, use right APIs, avoid absolute guarantees |
| Marking `DESTROYED` without provider confirmation | Inaccurate status reporting | Partial states, acknowledgements, and exceptions |

## 22. Production Checklist

1. **Inventory:** Are credential ID, owner, scope, issuer, consumers, and storage locations identified?
2. **Classification:** Is this a password verifier, bearer secret, token, public key, private key, or encryption key?
3. **Dependencies:** Are dependent sessions, tokens, caches, services, devices, and third parties listed?
4. **Revocation:** Can the credential be blocked at every verifier before purging?
5. **Derived access:** Are dependent sessions, refresh/access tokens, API keys, or certificates handled?
6. **Propagation:** Do replicas, caches, event consumers, and providers support acknowledgements/reconciliation?
7. **Client side:** Are remote-deletion limitations for device/authenticator credentials accurately accounted for?
8. **Storage:** Are databases, vaults, HSMs, KMS, object versions, and container images covered by destruction plans?
9. **Backups:** Are retention, immutable backups, restores, and tombstones controlled?
10. **Crypto-erasure:** Are all copies of DEKs/KEKs and plaintext accounted for?
11. **Media:** Do sanitization methods fit SSD/HDD/flash/HSM media and organizational procedures?
12. **Memory/logs:** Are secrets excluded from logs; are memory-handling constraints understood?
13. **Retention/legal hold:** Is preserved evidence separated from secrets usable for authentication?
14. **Authorization:** Are actor, approver, and scope valid; do shared keys undergo impact review?
15. **Verification:** Are old credentials rejected across all consumers within SLA?
16. **Audit:** Are evidence, exceptions, policy version, and partial/complete state recorded?
17. **Recovery:** Are new credentials issued through strong flows and old sessions handled?
18. **Testing:** Are replay, stale caches, backup restores, races, partial failures, and in-flight requests tested?

## 23. Case Study Exercise

An employee leaves the company. An admin deletes the account from the database and clears cookies from the corporate browser. The employee previously held a passkey on a personal phone, an API key in a CI secret store, a refresh token in a mobile app, and a client certificate installed on a laptop. Several APIs accept self-contained JWT access tokens with an 8-hour TTL; role caches have a 30-minute TTL. Database backups are retained for 90 days.

**Requirements:**

1. List all credentials, verifiers, tokens, sessions, and copies requiring action.
2. Distinguish revoke, disable, rotate, and destroy actions for each item.
3. Design the containment and revocation sequence to block access even while backups remain within retention.
4. Propose how to handle the passkey on the personal phone and the certificate on the laptop.
5. Design mechanisms to handle existing JWTs, refresh tokens, and stale role caches.
6. Describe how to apply tombstones/revocation ledgers during backup restoration.
7. Identify which evidence must be kept for audits and which secret data must be destroyed.
8. Write tests proving every old credential is rejected once the workflow completes.

**Reference Solution:** First revoke the account/membership and credentials at the authoritative source; revoke refresh tokens and sessions; APIs require versioning/introspection/appropriate TTLs for JWTs; revoke passkey registration at the RP and instruct deletion on the authenticator; revoke the certificate and handle the private key; purge the API secret from vault/CI; invalidate caches; restores must apply tombstones; backup retention must never resurrect credentials.

## 24. Key Takeaways

- **Credential destruction** ends a credential's usability and safely handles copies and key material; it spans far beyond deleting a single record.
- Distinguish disable, revoke, rotate, logical delete, and destroy. Normally revoke first, then purge/destroy per retention.
- Each credential type requires tailored handling: password verifiers, tokens, API secrets, passkey registrations, TOTP seeds, recovery codes, certificates, and private keys.
- Self-contained JWTs can stay accepted until `exp`; derived sessions and tokens must be revoked separately.
- RPs can revoke passkey registrations yet cannot remotely erase private keys from authenticators. Public certificates and private keys must be handled separately.
- Backups, replicas, caches, object versions, logs, container images, and third-party systems can all retain copies.
- Cryptographic erasure works only when every copy of key material and plaintext is controlled; deleting a key reference alone is insufficient.
- Backup restores must apply revocation ledgers/tombstones so destroyed credentials never come back to life.
- Destruction evidence must log actor, scope, reason, and outcome without storing secrets.

Credential destruction is secure when a system can prove **the credential is rejected at every verification point, permissions derived from it have been handled, key material and copies are destroyed per retention, and backup restoration cannot resurrect the old credential**.
