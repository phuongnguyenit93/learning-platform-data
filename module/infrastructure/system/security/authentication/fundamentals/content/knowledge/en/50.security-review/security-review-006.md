# Secret review

**Secret review** is the evaluation of how a system generates, stores, distributes, uses, rotates, and revokes confidential information. The goal is to ensure only authorized principals can use a secret, within the right scope and timeframe; that secrets are not leaked via source code, logs, build artifacts, user devices, or support workflows; and that the organization can respond if a secret is suspected of compromise.

In the **SECURITY_AUTHENTICATION_FUNDAMENTALS** module, secrets directly underpin credentials and trust boundaries. Passwords, API keys, OAuth client secrets, token-signing private keys, decryption keys, TOTP seeds, and recovery codes can all grant authentication or access recovery. A leaked secret can allow an attacker to impersonate users, services, or token issuers. Therefore, evaluating secrets must examine confidentiality, integrity, revocability, privilege scope, and audit evidence.

A secret is not secure merely because it is encrypted in a database. If the decryption key resides in the same place, an application account can read all secrets, values are logged, or secrets persist indefinitely in pipelines, the protection boundary is broken. Secret review must trace the full lifecycle and path of every secret from generation to destruction.

## 1. What is a secret and what must be protected?

A secret is data whose disclosure to an unauthorized principal compromises confidentiality or permits performing a protected action. Secrets typically prove ownership, grant privileges, decrypt data, or create digital signatures.

Common secret types in authentication systems:

| Type | Purpose | Impact of Exposure |
|---|---|---|
| Password | Proves the user knows a registered value | Account takeover if no additional controls exist |
| API key | Authenticates an application or client calling an API | API calls under the key owner's identity, quota abuse, or data access |
| OAuth client secret | Authenticates a confidential client to an authorization server | Client impersonation and potential token issuance under client privileges |
| Token-signing private key | Signs JWTs or assertions | Forging tokens that appear valid to verifiers |
| TLS/mTLS private key | Proves server or workload identity | Endpoint or workload impersonation |
| TOTP seed | Generates time-based authentication codes | Generating MFA codes for the account given related details |
| Recovery code | Restores access when an authentication factor is lost | Bypassing MFA or account recovery flows |
| Refresh token | Issues new access tokens | Long-lived access persistence until revoked |
| Data encryption key | Unlocks protected data | Reading data or decrypting backups |
| Webhook signing secret | Proves a webhook originated from the sender | Spoofing events sent to receiving systems |

Not all sensitive data is a secret. Emails, usernames, tenant IDs, issuers, key IDs, public certificates, public JWKS, and public keys may need privacy or integrity protection, but they do not share the same properties as private keys or passwords. Misclassifying data can lead to wrong controls: encrypting a value meant only for verification, or storing a recoverable value in plaintext.

### 1.1. Distinguishing Related Concepts

- **Identity:** the identity a system recognizes, such as a user or workload.
- **Credential:** data or an artifact used to prove identity or ownership, such as a password, passkey, certificate, or API key.
- **Authenticator:** the means performing authentication, such as a security key, TOTP app, or passkey on a device.
- **Secret:** confidential information kept from unauthorized principals, such as a TOTP seed or private key.
- **Token:** a carrier of authentication information or granted privileges. Some tokens are bearer secrets: whoever holds them can use them until expiry or revocation.
- **Public key/certificate:** public information used to verify signatures or certificate identities; only the corresponding private key is a secret.

A WebAuthn passkey typically keeps the private key inside the authenticator or the device's protected environment. The server stores the credential ID, public key, and metadata required to verify signatures. The server never needs to store the passkey's private key. This is a critical example of reducing centralized secrets.

## 2. Threat Model and Trust Boundaries

Secret review starts by identifying who can obtain a secret, via what paths, and what they can do with it. Do not consider only external hackers. Insiders, CI/CD accounts, browser extensions, third-party libraries, compromised workloads, backups, and observability systems can all become leak paths.

### 2.1. Assets to Inventory

For each secret, record at minimum:

- Purpose and secret type.
- Business owner and operational team.
- Authorized applications, environments, tenants, and workloads.
- Generation source and authoritative storage location.
- Copies, caches, backups, and distribution destinations.
- Read, use, rotation, and revocation permissions.
- Expiration, issuance timestamp, last used time, and current status.
- Leak detection mechanisms and incident response procedures.

Never record actual secret values in inventories. Use identifiers, fingerprints, or non-sensitive prefixes for reference. Fingerprints must be computed in ways that do not reveal low-entropy secrets.

### 2.2. Identifying Actors and Attack Paths

Key threat modeling questions:

1. Who can read the secret in the runtime environment?
2. Who can modify pipelines, images, manifests, or configs to extract the secret?
3. Who holds administrative permissions over the secret manager, KMS, or HSM?
4. Do secrets appear in logs, tracing, crash dumps, telemetry, or support tickets?
5. Are secrets shared across development, staging, and production environments?
6. Can a compromised workload read another workload's secrets?
7. Can the secret be used from personal devices or untrusted networks?
8. If leaked, can the organization determine where it was used and revoke it within target timeframes?

### 2.3. Trust Boundaries to Diagram

A minimal diagram can depict the secret path:

~~~mermaid
flowchart LR
    A[Secret issuer or KMS] -->|Issue secret| B[Secret manager]
    B -->|Deliver via workload identity| C[Authentication application]
    C -->|In-memory use| D[IdP or dependent service]
    C -->|Redacted logs| E[Observability platform]
    F[CI/CD identity] -->|Deploy workload| C
    G[Approved operator] -->|Lifecycle admin| B
~~~

The diagram must show where secrets are generated, where they are stored, how workload identity is verified, copies, administrative access, and places where secrets might inadvertently enter. If an arrow carries a plaintext secret through a system that does not need to know its value, revisit the design.

## 3. Classification and Storage Selection

No single storage method fits all secret types. Determine whether the system needs to **compare**, **use to derive/sign values**, or **recover the original value**.

| Data | What the System Needs to Do | Typically Appropriate Protection |
|---|---|---|
| User password | Verify entered value | Store password verifier via dedicated password hashing with unique salt |
| Random API key, verification-only | Match presented key | Store hash/HMAC of key; display full secret once on creation |
| Random one-time recovery code | Verify and mark consumed | Store verifier/hash, usage state, and expiry |
| TOTP seed | Generate time-based auth codes | Authenticated encryption; restrict decryption rights and audit access |
| OAuth client secret sent to IdP | Retrieve value to authenticate client | Store in secret manager or access-controlled encrypted vault |
| Token-signing private key | Sign data | Prefer signing operations inside HSM/KMS; minimize key export |
| Data decryption key | Decrypt data | KMS/HSM and envelope encryption; separate key management from data |
| Public key or public certificate | Verify signatures or trust chains | Can be public; protect integrity, origin, and trust configuration |

### 3.1. Passwords Must Not Be Stored in Decryptable Form

User passwords usually need only verification, not recovery of the plaintext. Store using dedicated password hashing functions like Argon2id, scrypt, or bcrypt with a unique per-account salt and appropriate cost parameters. Consider a separately protected pepper if the architecture can operate and rotate it safely.

Never use reversible encryption to store password verifiers. Never use bare MD5, SHA-1, or SHA-256 to hash passwords because they are far too fast against offline guessing attacks. During verification, apply rate limits, credential stuffing detection, and consistent error responses.

### 3.2. Random Secrets Can Use Verifiers

High-entropy API keys or recovery codes generated by a cryptographic random generator and used solely for comparison upon presentation can be stored as hashes or HMACs. Because the system does not need to recover the original value, keeping a decryptable copy adds unnecessary risk.

An API key should have a public identifier or prefix for record lookup paired with a strong random secret portion. Illustrative structure:

~~~text
ak_live_<public-id>.<random-secret>
~~~

`public-id` only routes to the record; it is not authentication proof. The system stores only a verifier of `random-secret`, never the full string. When verifying, enforce rate limits, constant-time comparison, and log the key ID without logging the secret.

### 3.3. Recoverable Secrets Must Be Encrypted

TOTP seeds, OAuth client secrets, and certain encryption keys must be retrieved to perform operations. These values must be encrypted at rest using authenticated encryption (AEAD) with independently managed encryption keys.

Do not invent custom encryption algorithms. Use maintained libraries and key management services. Store required metadata such as key version, nonce/IV, authentication tag, and key identifier. Never reuse a nonce with the same key when the algorithm requires nonce uniqueness.

### 3.4. Private Keys Should Stay Inside Protection Boundaries

For token-signing keys or TLS keys, prefer generating and using keys inside an HSM/KMS or appropriate secure hardware. Grant the application permission to invoke signing operations rather than reading the private key into memory when the architecture allows.

If backup or key migration is required, enforce protection, access controls, auditing, and restore testing. Exporting a private key should be treated as a high-risk exception with clear justification.

## 4. Generating Secrets Properly

Secrets must be generated with a cryptographically secure pseudorandom number generator (CSPRNG). Never use timestamps, sequence numbers, usernames, emails, hashes of public data, or non-cryptographic RNGs as secrets.

### 4.1. Entropy and Predictability

Entropy measures how unpredictable a value is. For a secret chosen uniformly from a space of \(N\) possibilities, ideal entropy is:

\[
H = \log_2(N) \text{ bits}
\]

A long string constructed from predictable patterns still has low entropy. For example, combining a service name with a deployment date does not produce a strong secret. Conversely, a sufficiently long random string from a CSPRNG can achieve high entropy even if less human-readable.

For API keys or bearer tokens, use random values with at least ~128 bits of entropy; many systems choose 256 bits for wide safety margins. Exact sizes depend on lifetime, online guessing capability, privilege level, and rate limiting. For human-chosen passwords, enforce length policies, common/breached password blocklists, and proper password hashing; real entropy cannot be inferred purely from character count.

### 4.2. Generation and Provisioning

A secure secret generation process needs:

- Generation via platform CSPRNG or trusted service.
- Avoiding custom PRNGs or cryptographic primitives.
- Never sharing one secret across multiple customers, tenants, or environments.
- Attaching identifier, owner, purpose, creation time, and expiration.
- Displaying secrets to recipients over secure channels, the minimum number of times needed.
- Never placing secrets in URLs, query strings, file names, branch names, or commit messages.
- Having revocation state and replacement workflows ready from creation.

The example below shows a secret placeholder in a config file. Real values must be injected by the secret manager at deployment:

~~~yaml
authentication:
  issuer: "https://identity.example.invalid"
  client_id: "workforce-api"
  client_secret_ref: "secret://production/workforce-api/client-secret"
~~~

The application receives only the reference and the identity required to retrieve the secret. Never commit real values to repositories, even private ones.

## 5. Storing and Encrypting Secrets

### 5.1. Use Dedicated Secret Managers or Key Vaults

A secret manager centralizes storage, distribution, access control, auditing, and rotation. HSMs/KMS suit encryption and signing keys. Selected services should provide capabilities the system actually needs: identity-based access control, audit logs, versioning, rotation, replication, backups, and revocation.

A secret manager does not automatically guarantee security. If every workload can read every secret, centralization merely creates a high-blast-radius target. Every secret needs scoped access policies per workload, environment, and purpose.

### 5.2. Envelope Encryption

For secret data requiring recoverable storage, envelope encryption can be used:

1. Generate a data encryption key (DEK) for the data or data group per design.
2. Use the DEK to encrypt data with AEAD.
3. Use a key encryption key (KEK) inside KMS/HSM to protect the DEK.
4. Store ciphertext, nonce, authentication tag, algorithm version, and wrapped DEK.
5. When decryption is needed, an authenticated and authorized workload requests KMS to unwrap the DEK, then decrypts the data.

DEK and KEK serve distinct purposes. Never store the KEK in the same database as the ciphertext. Strictly control who has permission to invoke `decrypt`, as that permission can equate to reading the secret.

### 5.3. Managing Nonces, Tags, and Metadata

With AEAD such as AES-GCM or ChaCha20-Poly1305, follow the algorithm and library's nonce/IV requirements. Never generate nonces from timestamps or unsynchronized counters. Never ignore the authentication tag during decryption. Decrypted data is accepted only after authentication verification succeeds.

Non-secret metadata still needs integrity protection. Bind ciphertext to context using associated data (AAD) when appropriate—such as tenant ID, secret ID, data type, and schema version. This prevents swapping ciphertext across records or tenants.

### 5.4. Protecting Backups

Backups frequently contain old secrets, revoked secret versions, and key-wrapping keys. Ensure:

- Backups are encrypted with independently protected decryption keys.
- Strict limits on who can create, download, restore, or delete backups.
- Immutable backups or controls against unauthorized modification/deletion.
- Logging of restore operations and integrity verification.
- Defined retention policies and secure deletion per requirements.
- Assessment of whether revoked secrets could be resurrected from backups.

After a restore, never automatically reactivate old secrets. Reconcile revocation state, versions, and expiration timestamps against the authoritative source.

## 6. Authorizing and Distributing Secrets

Secrets should be provided only to workloads or operators with a genuine need. Permission to read a secret and permission to use a secret are distinct. For instance, a service may need to invoke a signing operation inside an HSM without ever reading the private key.

### 6.1. Workload Identity Instead of Shared Credentials

Prefer authenticating workloads using short-lived platform identities or federation. For example, CI/CD can use OIDC federation to obtain temporary credentials from a cloud provider rather than keeping long-lived access keys in repository secrets.

A sound distribution workflow typically involves:

1. Workload proves its identity via platform mechanisms.
2. Secret manager verifies workload identity, environment, and attributes.
3. Policy determines the specific secrets the workload may receive.
4. Secrets are issued with appropriate lifetimes and scopes.
5. Every read or use is audited without logging the secret value.
6. When a workload is deleted, renamed, or suspected of compromise, secret access is revoked.

### 6.2. Least Privilege and Separation of Duties

Never use a single admin account with permission to read, write, delete, and grant all secrets across all applications. Separate roles such as:

- Business owner approving purpose and scope.
- Operations team managing configuration and lifecycle.
- Running service holding read-only or use-only rights for specific secrets.
- Security team monitoring, investigating, and approving exceptions.
- KMS/HSM administrators managing root keys under dedicated controls.

For high-impact signing keys, consider multi-party approval (dual control or quorum) for sensitive operations like activation, export, recovery, or revocation.

### 6.3. Secrets in Environment Variables, Files, and Containers

Environment variables are convenient for apps yet can surface in diagnostics, process inspection, crash dumps, or admin tools. Secret files can be safe if file permissions, mount rights, lifecycles, and cleanup are controlled. Secret volumes or agents avoid baking secrets into images, but runtime read permissions still require protection.

When assessing, ask:

- Are secrets baked into container images or layers?
- Do secrets appear in build arguments, command lines, or process lists?
- Are volumes unnecessarily mounted to every container in a pod?
- Do files have overly broad permissions or persist on disk longer than needed?
- Can debug endpoints, shell access, or crash dumps read secrets?
- Can co-located workloads on the same node access files or memory?
- When a pod/container is replaced, do old secrets remain in caches or volumes?

No single distribution mechanism is automatically safe. Choose based on the platform threat model and verify actual permissions.

## 7. Scoping Secret Usage Properly

Even a well-generated secret can be abused if the system permits using it in too many places or for too long.

### 7.1. Constraining Privileges and Lifetimes

- Grant the minimum privileges needed for each secret.
- Separate production, staging, development, and sandbox environments.
- Separate tenants or customers where boundaries demand.
- Use short-lived access tokens and refresh tokens with rotation/reuse detection where appropriate.
- Restrict scopes, audiences, and permitted operations for each secret.
- Apply quotas, rate limits, and anomaly detection.
- Never use a single all-powerful API key across all integrations.
- Revoke privileges when workloads, employees, or partners no longer need them.

### 7.2. Never Put Secrets on the Client Side

Web apps running in browsers and mobile apps distributed to user devices cannot keep a shared secret confidential from device owners or anyone analyzing the app. Obfuscation, binary encryption, or placing secrets in JavaScript bundles does not establish a trustworthy confidentiality boundary.

For OAuth/OIDC:

- Public clients like SPAs or native apps cannot rely on an embedded client secret to prove client identity.
- Use the Authorization Code Flow with PKCE for public clients per protocol guidance.
- Server-side confidential clients can hold private credentials in controlled environments.
- Consider `private_key_jwt` or mTLS for client authentication where supported and operable.
- Never place access tokens, refresh tokens, or recovery codes in URLs.
- Use exact redirect URIs and verify `state`/`nonce` per protocol.

If a secret must be shipped to every installation, treat it as public data and design authentication around other mechanisms.

### 7.3. Bearer Secrets and Tokens

Bearer tokens carry a core property: whoever holds the token can use it within its validity scope. Therefore:

- Never write tokens to logs or telemetry.
- Never transmit them in URLs or referrers.
- Restrict audience and scope.
- Use short lifetimes aligned with the user journey.
- Protect refresh tokens with rotation, reuse detection, and revocation by design.
- Consider sender-constrained tokens or mTLS/DPoP where appropriate.
- Revoke tokens or sessions upon leak detection, lost devices, or major security changes.

Signed JWTs are not automatically encrypted. Claims in a JWS are typically readable by anyone holding the token. Never place passwords, MFA seeds, internal secrets, or unnecessary sensitive data inside payloads.

### 7.4. Do Not Reuse Secrets Across Protocols

A secret used to sign webhooks should never simultaneously act as a JWT signing key, data encryption key, or account password. Reuse expands blast radius and complicates rotation.

Use independent keys per purpose and algorithm. If multiple keys must be derived from a root key, use a standard KDF with explicit context/labels and protect the root key within a secure boundary.

## 8. Secret Lifecycle: Creation, Provisioning, Rotation, and Revocation

A secret lacking an owner, expiration date, or revocation workflow is lingering risk. Secret review must assess the entire lifecycle.

### 8.1. Creation and Registration

When creating a secret, the system should record:

- Secret ID or key ID.
- Secret type, owner, purpose, and authorized workloads.
- Environment, tenant, and privilege scope.
- Algorithm or key version, if applicable.
- Creation timestamp, expiration, rotation schedule, and status.
- Provisioning method and verifier/ciphertext storage location.
- Revocation procedure and accountable contact.

Never record the secret value in metadata or audit events.

### 8.2. Distribution and Onboarding

Recipients should see secrets only when strictly necessary. For API keys or recovery codes, display once and require storage in an approved password manager or secret store. For service secrets, deliver directly to workloads via authenticated identities. Avoid sending secrets via email, chat, issue trackers, or unprotected attachments.

### 8.3. Rotation

Rotation replaces an old secret with a new one via a controlled workflow. A typical rotation sequence:

1. Generate a new secret and register the new version.
2. Deliver the new secret to authorized workloads.
3. Update consumers and verify functionality with the new secret.
4. Monitor to detect any consumers still using the old secret.
5. Revoke the old secret after the defined transition window.
6. Verify no copies or dependencies still rely on the old version.
7. Record the result and update the rotation schedule.

Not all secret types can coexist in parallel. For token-signing keys, you may need to publish the new public key first, sign with the new key, and keep the old public key available while old tokens remain valid. User password changes differ from automated API key rotation. Rotating a TOTP seed requires enrolling a new authenticator and revoking the old seed.

### 8.4. Emergency Revocation

When a secret is suspected of exposure:

- Treat the secret as compromised until proven otherwise.
- Revoke or disable the secret at the authoritative source.
- Rotate or issue a replacement secret from a trusted source.
- Revoke derived tokens, sessions, or credentials as needed.
- Inspect usage logs, IPs/devices, scopes, and accessed resources.
- Determine exposure window, last usage time, and impact scope.
- Notify responsible parties per incident workflows.
- Preserve evidence without copying raw secret values into reports.
- Check whether the secret remains in caches, backups, artifacts, images, or repository history.

Simply deleting a secret file from the current branch does not resolve the incident. Secrets can persist in Git history, forks, caches, artifacts, logs, and user copies. The priority is revoking the exposed value and verifying all consumers have switched to the replacement.

### 8.5. Expiration and Secure Destruction

When a secret is no longer needed, revoke permissions, purge stored copies per policy, destroy or disable associated keys, and ensure backups follow retention rules. For HSM/KMS keys, use platform disable/destroy operations; understand that destroying a key may render encrypted data unrecoverable.

Never delete a decryption key before confirming dependent data, backups, and retention obligations are addressed. Conversely, do not retain keys indefinitely merely because usage is unknown; identify owners and dependencies to retire them cleanly.

## 9. Common Leak Points

Secrets often leak in places not considered secret stores. Reviews must inspect the entire data path.

| Location | How Leaks Happen | Controls to Consider |
|---|---|---|
| Git repository | Committing `.env` files, private keys, tokens, or configs | Secret scanning, pre-commit hooks, CI scans, immediate revocation on detection |
| CI/CD | Command logs, build args, artifacts, caches | Masking, OIDC federation, least-privilege pipelines, artifact hygiene |
| Container image | Secrets baked into layers or history | Never pass secrets into image layers; mount at runtime |
| Application logs | Printing `Authorization` headers, cookies, exceptions, or request bodies | Source redaction, field allowlists, log testing |
| APM/tracing | Recording URLs, headers, span attributes, or payloads | Scrub sensitive data and restrict access |
| Browser/mobile | Secrets in bundles, source maps, binaries, or local storage | Never embed shared secrets; use public-client flows |
| Crash dumps | Memory containing tokens, keys, or passwords | Restrict dumps, control access, manage retention and post-incident cleanup |
| Tickets/chat/email | Staff pasting secrets for troubleshooting | Guidance against sharing, time-limited secret-sharing tools |
| Backups/exports | Copies holding old secrets or wrapping keys | Encryption, separate permissions, retention, restore verification |
| Metrics/analytics | Secrets accidentally placed in labels or event properties | Exclude secrets from labels, filter before emission |
| Shell/process lists | Secrets passed in arguments or command history | Avoid CLI secret arguments, protect shell history |
| Test fixtures | Production credentials used in tests | Synthetic fixtures, per-environment secrets, automated cleanup |

### 9.1. Logs and Telemetry

Never log passwords, MFA seeds, API keys, OAuth client secrets, access/refresh tokens, session cookies, private keys, or recovery codes. When needed for investigation, log safe metadata such as secret ID, actor ID, action, result, timestamp, source, and correlation ID.

Redaction must happen as close to the data source as possible. Relying solely on filters at the final log sink leaves copies exposed inside message queues, agents, or trace exporters. Allowlist permitted fields rather than logging entire objects and attempting to strip sensitive keys.

Test error paths as well. Exceptions, retry logs, debug modes, and audit events frequently contain data scrubbed from normal logs.

### 9.2. Repositories and Commit History

Secret scanners catch common patterns but cannot prove a repository is secret-free. Combine scanners with review rules, write permissions, branch protection, and history checks when needed. When a scanner flags a real secret:

1. Confirm secret type and owner without spreading the value.
2. Revoke or rotate the secret immediately.
3. Inspect logs and usage activity.
4. Identify affected artifacts, forks, caches, and readers.
5. Purge data from storage per process, but never treat history rewriting as a substitute for revocation.
6. Add controls to prevent recurrence.

### 9.3. Pipelines and Artifacts

Pipelines typically carry high privileges across multiple environments. Reviews must examine who can edit pipelines, dependencies, runners, and workflows. Untrusted pull requests must never access production secrets merely because the pipeline holds those rights.

Never pass secrets via Docker build args or image layers. Never dump full environments during debugging. Never distribute artifacts holding `.env` files, keystores, or real configs. Consider ephemeral runners, short-lived credentials, and separating build pipelines from production deploy pipelines.

## 10. Protecting Secrets at Runtime

A secret can still leak after legitimate delivery. While running, values can sit in the heap, native memory, temp files, swap, crash dumps, or debugging tools.

Questions to ask:

- Is the secret loaded at startup or fetched on demand?
- How long does the value remain in memory?
- Is it cached? Do caches have expirations and eviction mechanisms?
- Is the secret copied across multiple objects or threads?
- Do debug/actuator endpoints expose configuration dumps?
- Who can attach a debugger or read process memory?
- Where are crash dumps stored, who can download them, and when are they deleted?
- When a workload stops, do secrets linger in volumes or temp files?
- Are secrets serialized into sessions, queues, or retry payloads?

Minimize copies, bound lifetimes, keep secrets out of exceptions, and avoid retaining values in long-lived objects. Zeroizing memory in managed runtimes like the JVM cannot guarantee wiping every copy due to garbage collection, string immutability, and runtime optimizations. Consequently, process access controls, restricting dumps, and shortening lifetimes are often more reliable than claiming an app completely “zeroizes” memory.

## 11. Key Governance and Algorithms

Secret review must evaluate algorithms, usage patterns, and key operation permissions. A strong algorithm still fails if nonces are reused, keys leak, or policies permit inappropriate workloads to call `decrypt`.

### 11.1. Separating Keys by Purpose

Use distinct keys for:

- Signing tokens and assertions.
- Encrypting data and backups.
- Authenticating webhooks.
- Authenticating clients or workloads.
- Deriving per-tenant or per-application keys.

Never reuse keys across production and non-production environments. Attach metadata for algorithm, key ID, purpose, owner, expiry, and status. Verifiers must identify key IDs and reject algorithms outside the allowlist.

### 11.2. Managing Token-Signing Keys

For JWTs or assertions:

- Signing private keys must reside inside appropriate protection boundaries.
- Verifiers obtain public keys from trusted sources.
- Validate `alg` against allowed configurations; never trust token-asserted algorithms.
- Verify `iss`, `aud`, `exp`, `nbf`, and required claims.
- Maintain processes for issuance, publication, rotation, and revocation.
- Do not drop old public keys before valid tokens expire if design requires verifying existing tokens.
- If a private key leaks, revoke the key, issue a new one, and address tokens signed by the old key.

Never put private keys into JWKS. Public JWKS endpoints hold only public keys and necessary public metadata.

### 11.3. Encryption Keys and Decryption Permissions

Decryption permission is often more sensitive than ciphertext read access. An application might not need KEK management rights yet still need permission to request decryption for a data class. Scope permissions by resource, context, tenant, and purpose.

Audit encrypt/decrypt, rotate, disable, and destroy operations. Alert when a workload reads anomalous secret volumes, accesses outside normal hours, or calls KMS from unexpected locations.

### 11.4. Key Rotation and Data Compatibility

Rotating a KEK may only require re-wrapping DEKs without re-encrypting all data, depending on architecture. Rotating DEKs or data keys may require re-encrypting data. Plan for active data, backups, caches, and un-upgraded consumers.

Never delete old key versions before confirming data requiring decryption has been migrated or is no longer needed. Conversely, never keep a compromised key version active merely to preserve compatibility.

## 12. Executing a Secret Review

A review can follow these steps:

### Step 1: Define Scope

Specify applications, environments, tenants, authentication journeys, and secret types under review. Include external systems such as IdPs, KMS, CI/CD, log platforms, and MFA providers where relevant.

### Step 2: Gather Diagrams and Inventories

Request secret flow diagrams, lists of secret IDs, owners, consumer workloads, access policies, storage locations, expiries, and rotation methods. Never ask for actual secret values to be sent to the reviewer.

### Step 3: Inspect Storage Design

Identify which data needs recovery versus verification only. Inspect password hashing, AEAD encryption, nonce management, KMS/HSM usage, key separation, decryption permissions, and backups.

### Step 4: Inspect Permissions and Distribution Paths

Evaluate workload identities, IAM policies, operator rights, CI/CD, secret managers, containers, and development environments. Check whether one workload can fetch another workload's secrets.

### Step 5: Inspect Usage

Check whether secrets are embedded in clients, used with overly broad audiences/scopes, shared across environments, or retained longer than needed. Review bearer tokens, client authentication, and signing/verification flows.

### Step 6: Inspect Leak Points

Use secret scanners and inspect configs for logs, traces, crash dumps, repositories, artifacts, tickets, backups, and test fixtures. Never copy discovered secrets into reports.

### Step 7: Inspect Lifecycle

Verify owners, expirations, rotation, revocation, break-glass procedures, leak response runbooks, and cleanup of old copies. Test rotation or revocation drills in safe environments.

### Step 8: Document Findings and Verify Remediation

Each finding needs redacted evidence, affected assets, attack paths, impact, severity, owner, and due date. After fixes, verify through live behavior and audit logs.

## 13. Example: Reviewing a Confidential Client

Suppose a backend calls an authorization server to obtain API access tokens. The backend is a confidential client holding a client secret.

### 13.1. Problematic Design

~~~yaml
oauth:
  client_id: workforce-api
  client_secret: "REAL_SECRET_VALUE"
~~~

If this file is committed to a repository, the secret can persist in Git history, forks, CI caches, and artifacts. If the same value is shared across staging and production, a staging incident can compromise production. If the backend logs its full configuration at startup, the secret also enters logs.

### 13.2. Improved Design

~~~yaml
oauth:
  issuer: "https://identity.example.invalid"
  client_id: "workforce-api"
  client_secret_ref: "secret://production/workforce-api/oauth-client"
~~~

The backend fetches the secret via workload identity under a policy permitting reads only for that exact secret in production. The secret manager logs an audit event for the read without logging the value. The secret has an owner, expiration, and rotation process. CI/CD deploys using short-lived federated identities and stores no long-lived cloud access keys.

If supported by the authorization server, the organization can evaluate `private_key_jwt` or mTLS for confidential client authentication. Private keys must be protected in KMS/HSM or suitable environments; public keys are registered via governed workflows.

### 13.3. Leak Response Plan

If a secret is discovered in a commit:

1. Identify the affected client ID and secret ID without pasting the value into tickets.
2. Revoke or replace the client secret at the authorization server.
3. Issue a new secret and update the secret manager.
4. Deploy the backend and verify new tokens are issued properly.
5. Revoke potentially affected tokens or grants within system capabilities.
6. Inspect audit logs, token issuance, and API access during the suspected window.
7. Check logs, artifacts, forks, and caches; handle copies per procedure.
8. Add scanners, review rules, and CI/CD permission constraints to prevent recurrence.

Never consider removing a line from a new commit as complete. Any secret committed to a repository must be treated as potentially copied.

## 14. Testing Secret Controls

A design has value only when verifiable. Build the following test suites:

| Test Group | Scenario | Expected Result |
|---|---|---|
| Access control | Workload A requests Workload B's secret | Denied with an audit event |
| Environment | Staging workload requests production secret | Denied |
| Expired secret | Workload uses an expired secret | Denied or re-issuance required per policy |
| Revocation | Secret is revoked while consumer holds cache | Consumer stops accepting within defined bound |
| Rotation | Two versions coexist during transition | Consumers switch to new version; old version revoked on schedule |
| Logging | Send failed request containing `Authorization` header | Logs contain no token or secret |
| CI/CD | Pipeline from untrusted pull request requests production secret | Secret is not granted |
| Container | Scan image and layers post-build | No deployment secrets found |
| Backup | Restore snapshot containing revoked secret | Old secret is not reactivated |
| KMS/HSM | Out-of-policy workload calls decrypt/sign | Operation denied and audited |
| Leak detection | Scanner spots synthetic secret in test repository | Pipeline alerts or blocks per policy |
| Incident recovery | Secret suspected leaked requiring emergency rotation | Can revoke, replace, and verify consumers |

Tests must never use real production secrets. Create dedicated, short-lived, narrowly scoped fixtures with automated cleanup. For access tests, verify both allowed and denied cases; testing only happy paths misses authorization flaws.

## 15. Rating Findings and Severity

Finding severity should reflect exploitability, privilege scope, lifetime, exposure, and business impact.

| Severity | Examples | Suggested Action |
|---|---|---|
| Critical | Production token-signing private key exposed; system-wide admin secret publicly accessible | Revoke/disable immediately, trigger incident response, assess affected tokens and data |
| High | Production client secret shared across environments; unrelated workload can read MFA seeds | Restrict permissions, rotate secrets, audit access, expand investigation scope |
| Medium | Long-lived secret, error-prone manual rotation, or logs exposing partial tokens | Schedule timed remediation, reduce scope, add tests |
| Low | Metadata or management workflow missing owner without unauthorized access path | Add owner, inventory, expiry, and governance workflows |

This is a reference framework. Organizations must apply severity scales and response SLAs aligned with their risk management processes. A low-privilege secret distributed across thousands of devices may still carry a wide blast radius; a high-privilege secret protected inside an HSM with strict controls still needs evaluation against the specific threat model.

### 15.1. Contents of a Good Finding

A finding requires:

- Title describing the issue and asset.
- Brief description of the attack path.
- Redacted or substituted secret evidence.
- Threat actor and required preconditions.
- Impact on authentication, tokens, sessions, or data.
- Blast radius and severity.
- Prioritized remediation and temporary mitigations.
- Accountable owner and due date.
- Post-remediation verification results.

Never include raw secret values, active tokens, or information enabling secret reconstruction in findings. Evidence must suffice to reproduce the issue in a controlled environment without creating another copy of the secret.

## 16. Real-World Scenario: API Key Leaked via Logs

An authentication service calls a risk-scoring system using an API key. When the provider returns HTTP 500, middleware dumps all request headers into logs for debugging. The `Authorization` header contains the API key. Logs are shipped to an observability platform accessible by many engineering teams.

Analysis:

1. The secret was provisioned and stored properly in a secret manager, yet leaked at usage time.
2. Log readers cover a wider audience than principals authorized to use the API key.
3. Logging triggered only on 500 errors meant the leak path surfaced only under anomalous conditions.
4. The API key could remain active after log exposure if it lacked expiration or rotation.
5. One cannot assume the key wasn't abused merely because no alerts fired.

Resolution:

- Revoke or rotate the API key and verify the service uses the new key.
- Inspect the provider's audit logs and internal access logs across the suspected window.
- Restrict log read access, retention, and export capabilities.
- Fix the middleware using an allowlist, always stripping `Authorization` and cookies.
- Test error and retry paths.
- Add secret scanning or rules detecting tokens in logs.
- Record the finding and inspect other services sharing the same middleware.

The lesson is that secret reviews must inspect end-to-end paths, including errors, retries, and observability systems. Protecting the vault while ignoring logs is insufficient to keep secrets safe.

## 17. Secret Review Checklist

Before approving an authentication design, verify:

- [ ] Secrets are inventoried by type, owner, environment, tenant, and workload.
- [ ] Identified which secrets require matching, which require recovery, and which belong in HSM/KMS.
- [ ] Passwords are stored using dedicated password hashing with unique salts; no decryptable copies.
- [ ] Random API keys and recovery codes store only verifiers when plaintext recovery is unneeded.
- [ ] TOTP seeds and recoverable secrets use authenticated encryption with separated protection keys.
- [ ] Token-signing and TLS private keys are kept in appropriate protection boundaries with usage and revocation controls.
- [ ] Secrets are generated via CSPRNG with adequate entropy and never reused across environments.
- [ ] Public clients contain no client secrets or shared keys in browser/mobile bundles.
- [ ] Workloads use dedicated identities and receive only narrowly scoped secrets.
- [ ] Read, use, rotation, administrative, and destruction permissions are properly separated.
- [ ] Secrets do not appear in repositories, images, build artifacts, command lines, or shell histories.
- [ ] Logs, traces, metrics, exceptions, and crash dumps contain no secrets or bearer tokens.
- [ ] Expiration, rotation, revocation, owners, and leak response workflows exist.
- [ ] Backups are encrypted with independent keys, and restores do not reactivate revoked secrets.
- [ ] Audit logs cover read, sign, decrypt, rotate, and revoke operations.
- [ ] Tests cover allow/deny permissions, rotation, revocation, log redaction, and CI/CD.
- [ ] Findings contain no raw secret values; include owner, severity, and verification results.

## 18. Self-Check Questions

**1. Why should user passwords typically be stored with password hashing rather than reversible encryption?**

Because the system only needs to verify the password entered by the user, not recover the original plaintext. Dedicated password hashing raises the cost of offline guessing if the database is leaked.

**2. Why must TOTP seeds be protected differently from password verifiers?**

The server needs the seed to compute TOTP codes, so it must be able to recover the original value. This requires authenticated encryption and strict access controls on decryption.

**3. Does a random API key used strictly for verification need to be stored in plaintext?**

No. You can store a verifier/hash of the random secret part and display the full value only once at creation.

**4. Why can't a client secret be kept safe inside a mobile app?**

The app is distributed to user devices; anyone controlling a device can inspect the binary, memory, or configuration. A shared secret embedded in the app cannot reliably remain confidential.

**5. If a secret was committed to Git and then deleted from the file, is the incident resolved?**

No. The secret may persist in history, forks, caches, artifacts, and other people's copies. Revocation/rotation, usage investigation, and governed cleanup of copies are required.

**6. Why separate permission to read a secret from permission to use a secret?**

A workload may need to sign or decrypt without ever seeing the private key. Restricting operations reduces the risk of key extraction.

**7. How does rotation differ from revocation?**

Rotation replaces an old secret with a new one via a transition workflow. Revocation disables the right to use a secret. When a secret is leaked, emergency revocation and issuing a replacement value are required if the service must keep operating.

**8. Why can't a secret scanner prove a system has no leaked secrets?**

Scanners detect only known patterns across data sources they can inspect. Secrets may be obfuscated, encoded, or located in logs, artifacts, devices, or external systems.

**9. When restoring a backup, why shouldn't all secrets in the snapshot be reactivated automatically?**

The snapshot may contain revoked secrets or outdated versions. Current state must be reconciled from the authoritative source so only approved secrets remain active.

**10. What conditions prove a secret review is complete?**

Inventories, data flows, access controls, storage, distribution, lifecycles, leak points, and tests have been evaluated; findings have safe evidence, owners, and remediation plans; and critical controls have been verified.

## 19. Conclusion

Secret review must follow secrets across their entire lifecycle and every boundary they cross. Each secret type needs protection fitted to its purpose: passwords require password hashing, random verification-only secrets can use verifiers, recoverable secrets require authenticated encryption, and critical private keys belong in HSMs/KMS or equivalent boundaries.

A sound design scopes privileges by workload, environment, and purpose; avoids embedding secrets in clients; prevents leaks across repositories, pipelines, logs, and runtime; enforces rotation, revocation, and auditing; and tests both allowed and denied paths. When an exposed secret is discovered, treat it as compromised, revoke or replace it, investigate usage, and clean up copies. Only when an organization controls where secrets exist, who can use them, and how to disable them can authentication boundaries be trusted.
