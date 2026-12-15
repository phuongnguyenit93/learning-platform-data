# API Credentials

An API credential is authentication information that an application, service, or workload sends when calling an API to prove its identity or granted access rights. Credentials can be API keys, client secrets, access tokens, request-signing keys, or certificate-and-private-key pairs for mutual TLS. Each type has different issuance, storage, verification, and revocation mechanisms.

In cryptographic key management, credentials must be distinguished from cryptographic keys. An API key is often a high-entropy secret used like a client password. It is not automatically an AES key, RSA key, or digital signing key. A cryptographic key is structured input to a cryptographic algorithm and typically has its own controlled purpose, algorithm, length, access rights, and lifecycle. Properly distinguishing the two concepts prevents misusing secret material and ensures the right protection mechanisms are selected.

## 1. Learning Objectives

After this lesson, you will be able to:

- Explain how API credentials authenticate clients and the relationship between authentication and authorization.
- Distinguish API keys, client secrets, access tokens, HMAC signing keys, and certificate private keys.
- Choose credential provisioning approaches based on client type, lifetime, and sensitivity level.
- Design storage, transmission, verification, rotation, and revocation for credentials.
- Identify risks when placing credentials in source code, logs, URLs, client-side applications, or shared environments.
- Connect API credential management with KMS, secret managers, HSMs, access control, and auditing.

## 2. What Is an API Credential?

An API credential is evidence presented by an API caller so the system can identify the client or verify that the client holds an access right. A credential is typically tied to a server-side management record containing metadata such as owner, application, environment, permission scopes, expiration time, and status.

For example, a payment service calls a provider's API:

~~~http
POST /v1/payments HTTP/1.1
Host: api.example.test
Authorization: Bearer <access-token>
Content-Type: application/json

{"amount": 250000, "currency": "VND"}
~~~

The access token in the header is the credential. The server receives the token, verifies its signature or looks up its status, and then evaluates the token's permissions for the payment creation operation. A valid token only indicates that the request carries valid authentication evidence; the system must still verify whether the token is authorized to create payments for the correct account, tenant, and environment.

A credential can represent:

- An application or project calling an API.
- A workload running in a server environment.
- A registered OAuth client.
- A time-bounded access session with specific scopes.
- A principal holding a private key capable of signing requests or completing a TLS handshake.

Credentials do not necessarily identify a human user. A backend's API key typically identifies an application or workload. If end users must be identified, the system needs a separate user identity mechanism and must bind user actions to the service's requests.

## 3. Distinguishing Secrets, API Credentials, and Cryptographic Keys

These terms are related but not synonymous.

| Concept | Meaning | Examples | Typical Management Approach |
|---|---|---|---|
| Secret | Data that must be kept confidential because obtaining it can grant access or expose information | Passwords, tokens, client secrets, connection strings | Secret manager, encryption at rest, restricted read access, rotation |
| API credential | Evidence accepted by an API to identify or verify a client | API keys, access tokens, client secrets | Bound to client, scopes, expiration, status, and revocation policy |
| Cryptographic key | Input material for a cryptographic algorithm with a defined usage purpose | AES keys, HMAC keys, RSA or EC private keys | KMS/HSM, cryptographic operation controls, versioning, rotation cycles, and destruction |
| Public identifier | Value used to look up a record or identify a credential, not requiring secrecy | Key IDs, client IDs, token prefixes | Can be stored and displayed, but must not be treated as authentication proof |

An API key is often a secret random string. In that case, it is a type of secret and can act as a bearer credential: anyone holding the valid string can exercise the privileges attached to it. However, this string does not become an encryption key merely because its name contains the word "key".

An HMAC key can serve as a credential when a client proves possession by signing requests. In that role, the key is both cryptographic material and part of the authentication mechanism. An AES key used to encrypt data should never be sent to an API as an API key. Every key must be restricted to its intended purpose.

A client ID is typically an application's public identifier; a client secret is the confidential part used to authenticate the client. Both values commonly appear together in OAuth but serve distinct roles. Similarly, an access token is usually treated as a bearer credential, whereas a refresh token can mint new access tokens and therefore requires very high protection.

## 4. Common Types of API Credentials

### 4.1. Static API Keys

A static API key is a string issued to an application and sent with each request. Providers may use it to identify a project, enforce quotas, restrict APIs, or grant service-level access.

The advantages of API keys are ease of implementation and verification. The drawbacks are that the credential is typically long-lived, easy to copy, and hard to bind to a single session or user. If a key is exposed, others can use it until it is revoked or expires.

Static API keys suit simple integrations when the provider does not support better workload identity mechanisms. Issue a separate key per application, environment, and purpose; restrict permissions, quotas, and allowed origins if the platform supports them.

### 4.2. Client ID and Client Secret

In OAuth 2.0, the client ID identifies a registered application. The client secret is the secret that a confidential client uses to prove its identity to the authorization server. A client secret is not an access token and should not be sent to resource APIs in place of an access token.

With the Client Credentials flow, a server-side service authenticates the client using a configured method and then receives an access token with a specific lifetime and scope. Resource APIs validate the access token. This separates long-lived client credentials from short-lived tokens used in requests.

Applications running entirely in a browser or mobile applications distributed to users generally cannot keep a client secret secure. Application code and configuration can be extracted by users. Do not embed shared client secrets into public-client applications; use an OAuth flow suited for public clients, such as Authorization Code with PKCE where appropriate.

### 4.3. Access Tokens and Refresh Tokens

An access token is the credential sent to resource APIs. A token can be an opaque string requiring server-side lookup or a structured token such as a JWT verified via signature and claims.

A refresh token is used to obtain new access tokens without requiring the user or client to repeat the full authorization process. Because refresh tokens have extended lifetimes and the ability to generate further access, they must be tightly stored, usage-restricted, revocable, and considered for refresh token rotation.

Never assume a JWT is secure simply because it is signed. Resource servers must still verify allowed algorithms, signature, issuer, audience, expiration, not-before time, scopes, and revocation conditions or policy versions. Never accept an algorithm chosen by the token outside a configured allowlist.

### 4.4. HMAC Request-Signing Credentials

Some APIs require clients to sign request contents using a shared secret key. The server recomputes the signature and compares it with the received signature. The HMAC key in this model is a symmetric cryptographic key and simultaneously serves to authenticate the client.

The signature should cover security-relevant components such as HTTP method, canonicalized path, body hash, timestamp, and nonce. The server validates the timestamp within an allowed window and stores or detects previously used nonces to mitigate replay attacks. Both parties must agree precisely on request canonicalization; differences in encoding, parameter ordering, or whitespace can cause signature mismatches.

### 4.5. Client Certificates and Mutual TLS

With mutual TLS (mTLS), the client presents a certificate during the TLS handshake and proves possession of the corresponding private key. The server verifies the certificate chain, validity period, intended key usage, identity in the certificate, and trust policy.

The private key must be protected in an appropriate keystore, KMS, or HSM depending on risk level. The public certificate can be distributed for verification; the private key must never be sent to the server. Certificate renewal or replacement must be accompanied by a deployment and old-certificate revocation plan.

### 4.6. Public Keys for Client-Side Applications

Some providers call a value a publishable key or public API key because it is allowed to appear in browser-side code. This value is safe to publish only when the provider designs it as a public identifier with appropriately restricted permissions. It must never grant access to private data or sensitive operations solely based on the caller knowing that value.

Restrictions such as domain allowlists, bundle identifiers, quotas, and API allowlists help reduce abuse, but do not turn an embedded secret in a client app into a secure secret. All sensitive operations must be controlled on the backend.

| Credential Type | Typical Lifetime | Primary Risk | Recommended Controls |
|---|---|---|---|
| Static API key | Long-lived or until revoked | Copied and reused | Dedicated key per client, narrow scopes, quotas, expiration, rotation |
| Client secret | Longer-lived than access token | Exposure of client identity | Secret manager, appropriate client authentication, rotation |
| Access token | Short-lived | Stolen during validity window | TLS, scopes, audience, expiry, issuer and signature verification |
| Refresh token | Medium or long-lived | Can mint new access tokens | Protected storage, rotation, reuse detection, revocation |
| HMAC signing key | Per key version | Key exposure allows signature forgery | KMS/HSM, key ID, replay protection, rotation |
| mTLS private key | Per certificate lifecycle | Client impersonation if key is exposed | Keystore/HSM, certificate issuance, revocation, and auditing |

Exact names and actual behavior depend on the provider. Always read the service's API contract and authentication documentation rather than inferring from names like "API key", "secret", or "token".

## 5. Common Threats and Design Mistakes

Credentials are attractive targets because they can turn an application's privileges into an attacker's privileges. Common scenarios include:

- Committing API keys or client secrets to Git, even in private repositories. Commit history, forks, caches, and CI copies can retain values after a file is deleted.
- Passing tokens in URL query strings. URLs can appear in access logs, proxy logs, browser history, analytics, referer headers, or monitoring systems.
- Logging full `Authorization` headers, cookies, or sensitive payloads in logs, traces, exceptions, or support tickets.
- Sharing a single credential across multiple services, tenants, environments, or staff members. During an incident, it becomes difficult to determine scope and revoke without disrupting other parties.
- Granting administrative privileges to a key that only needs to read a dataset. Exposed credentials cause far greater damage than necessary.
- Embedding secrets in JavaScript, mobile apps, container images, or packaged configuration files. Anyone receiving the artifact can extract the value.
- Omitting expiration, failing to record owners, and not knowing which keys are actively used. Stale credentials easily outlive actual need.
- Encrypting the database alone while allowing too many services to decrypt secrets. Encryption at rest does not replace read and usage access controls.
- Rotating keys without checking consumers, background jobs, deployment replicas, or caches still using the old key.
- Treating an API key as an end-user identity. A backend key may represent an entire system, and is therefore insufficient to prove that a specific user performed an action.

The threat model must consider everywhere a credential is created, transmitted, stored, used, backed up, and revoked. Attackers can obtain credentials from developer machines, pipelines, artifacts, servers, logs, browsers, or third-party providers.

## 6. Secure Credential Provisioning

Secret credentials should be generated using a cryptographically secure pseudorandom number generator (CSPRNG). Never use timestamps, service names, sequential numbers, custom UUIDs, or predictable data as secrets. For system-issued bearer tokens, use at least 128 bits of entropy, and commonly 256 bits for a wide security margin. Actual length must fit protocol formats and limits.

An operationally friendly format can combine a public identifier part and a secret part:

~~~text
ak_live_<key-id>.<random-secret>
~~~

The prefix helps identify the environment or credential type; the key ID helps look up the record. Neither should be used as authentication proof. The secret portion must be randomly generated, sufficiently long, and displayed to the creator only once at issuance if the system has no requirement to display it again.

Each credential should have minimum metadata:

| Field | Purpose |
|---|---|
| Credential ID | Record identifier, containing no secret |
| Owner and service | Identifies the responsible team |
| Consumer or client | Identifies the application permitted to use it |
| Environment | Separates development, staging, and production |
| Scopes and resources | Restricts actions, data, and tenants |
| Created at, expires at | Tracks lifecycle |
| Status | Active, suspended, revoked, or expired |
| Version or key ID | Supports multiple versions during rotation |
| Last used at | Detects credentials no longer needed |
| Created by and approved by | Traces authorization decisions |

Never put secret values into metadata, filenames, tags, URLs, or audit contents. Store only a fingerprint or non-authenticating identifier when correlation is needed.

The provisioning process should establish owner, purpose, scopes, environment, lifetime, and approver before issuance. Production credentials require stricter controls than test credentials. Issue a separate credential per consumer so incidents can be isolated and revoked independently.

## 7. Transmitting Credentials Over the Network

Always use properly configured TLS when transmitting credentials. TLS protects data in transit and authenticates the server according to certificate configuration; it does not protect credentials from logs, endpoint malware, browser extensions, or unauthorized endpoint access.

Place credentials in headers per the provider's protocol, for example:

~~~http
Authorization: Bearer <access-token>
~~~

Or a dedicated header per the API contract:

~~~http
X-API-Key: <api-key>
~~~

Never send credentials in query strings, paths, hostnames, or error messages. Avoid sending the same secret across multiple channels unnecessarily. Where supported by the API, prefer short-lived tokens bound to a specific audience and scope.

On the server side, proxies and API gateways must have policies to mask or strip sensitive headers before logging. Inspect application logs, access logs, distributed traces, APM, crash reports, and analytics systems; masking headers at one layer does not guarantee the remaining layers are safe.

## 8. Storing and Protecting Credentials

Storage depends on whether the system needs to retrieve the original secret or only verify the secret sent by the client.

### 8.1. System-Issued Credentials That Only Require Verification

If the server only needs to compare an API token sent by a client against an issued token, plaintext storage is unnecessary. For high-entropy random tokens, you can store a cryptographic hash of the token. Upon receiving a request, the server hashes the presented token and compares it with the stored value. An HMAC with a pepper key held separately in a KMS can be used to increase resistance against direct use of a leaked database copy.

One organizational approach is to store key ID, status, scopes, and hash/HMAC; when a request arrives, use the key ID to look up the record, compute the verification value from the received secret, and compare using a constant-time comparison. Never write the raw token to the database or logs.

For low-entropy or user-chosen tokens, a fast hash like SHA-256 is insufficient against offline guessing. In those cases, use an appropriate password hashing mechanism or replace it with a high-entropy random credential. Slow password hashing is unnecessary for sufficiently strong random tokens, but is more suitable for human-chosen secrets.

### 8.2. Third-Party Secrets That the System Must Re-Send

An integration service may need to retain a provider's API key to send requests later. Because the system must recover the original secret, one-way hashing does not work. Store the secret in a secret manager or encrypt it using envelope encryption with encryption keys managed by a KMS/HSM.

Envelope encryption typically uses a data encryption key (DEK) to encrypt the secret, then protects the DEK with a key encryption key (KEK) managed by the KMS. Applications are permitted to request decryption only when workload identity and access policies allow it. Never place KEKs or plaintext secrets in repositories or packaged configuration files.

### 8.3. Environment Variables and Configuration Files

Environment variables can serve as a mechanism to pass secrets from a deployment platform to a process, but environment variables themselves are not a vault. Values can leak via process dumps, diagnostic configurations, server access, startup scripts, or logs if mismanaged.

Prefer workload identity or secret manager integration so workloads fetch secrets at runtime. If environment variables must be used, restrict process and deployment configuration read permissions, never print environments to logs, never bake secrets into images, and control access to the orchestration system.

### 8.4. Read and Usage Authorization

Separate metadata administration permissions from secret read permissions. A service that only needs to call an API should only be granted access to retrieve that exact credential, in the right environment, for the required duration. Developers do not inherently need read access to production secrets. Decryption or key usage permissions should be restricted by workload identity, operation, and resource.

An HSM is appropriate when high-assurance protection for private keys or cryptographic keys is needed and cryptographic operations must occur within a controlled hardware boundary. Not every API key needs to be placed in an HSM; a secret manager combined with KMS and IAM may be more suitable for many types of application credentials.

## 9. Verifying Credentials on the API Side

A verification workflow should execute the following steps:

1. Extract the credential from the location permitted by the protocol and reject requests missing a credential when the endpoint requires authentication.
2. Parse the format, extracting key ID or client ID if present. Do not trust client-supplied fields before verification.
3. Look up the credential record using the public identifier.
4. Verify the secret, signature, or certificate using the corresponding mechanism. For secret values, use an appropriate comparison to prevent timing side-channel leaks.
5. Check active status, expiration, issuer, audience, not-before time, and policy version where applicable.
6. Check scopes, tenant, resource, action, and other binding constraints.
7. Apply rate limits, quotas, and anomaly detection.
8. Record an audit event without including the raw credential.

Example API token verification logic:

~~~text
record = lookupByKeyId(keyId)
if record does not exist:
    reject

if record.status is not ACTIVE or record.expiresAt <= now:
    reject

candidate = HMAC(serverPepper, presentedSecret)
if not constantTimeEqual(candidate, record.secretMac):
    reject

if requestedAction is not allowed by record.scopes:
    reject

allow request and attach authenticated client identity
~~~

This snippet only illustrates the processing flow. In production implementations, safely handle lookup errors, timeouts, status caching, revocation synchronization, and pepper versioning. Do not return error messages indicating whether the key ID exists or the secret is wrong if that distinction helps attackers enumerate credentials.

If using JWTs, verify signatures with trusted keys and algorithms from the system's allowlist. Verify at minimum issuer, audience, expiration, and required privilege claims. If using opaque tokens, look up status and privileges at the authorization server or a trusted data store. Never assume a syntactically valid token is valid in terms of permissions.

## 10. Separating Authentication and Authorization

Authentication answers the question "which client or principal sent the request?" Authorization answers "what is that principal allowed to do on which resource?" Both steps must be performed separately.

A valid API key may authenticate project A, yet project A may only read data for tenant A. If a request attempts to delete data, the system must check scopes and policies for the delete operation. Never infer administrative rights solely from successful credential authentication.

Apply the principle of least privilege:

- Grant only the scopes required for the client's job.
- Separate read, write, administrative, and sensitive operations.
- Bind credentials to the appropriate tenant, project, audience, or resource.
- Isolate credentials by environment and never use production credentials in testing.
- Enforce per-client quotas and rate limits to curb abuse.
- Prefer workload identities and short-lived tokens over long-lived static secrets where supported by the platform.

If an API key is shared across multiple end users, the backend must authenticate the user and check the user's permissions before executing operations. Audit logs should record both the authenticated user identity and the workload identity that called the service, when both are relevant.

## 11. Credential Rotation

Rotation replaces an active credential with a new credential on a schedule or in response to an event. The goal is to reduce the window during which an exposed secret can be used and to support credential replacement upon personnel, vendor, or policy changes.

A low-disruption rotation workflow typically includes:

1. Identify owner, consumers, scopes, environment, and all locations using the old credential.
2. Create a new credential with equivalent or narrower permissions, clear expiration, and metadata.
3. Store the new credential in the secret manager and grant read access to the right workloads.
4. Roll out consumers to read the new version. If the API supports two concurrent credentials, keep the old credential active during a bounded transition period.
5. Verify new requests use the new credential via metrics or masked audit events.
6. Revoke the old credential after confirming consumers have migrated.
7. Check whether background jobs, workers, old deployments, caches, and recovery tasks still reference the old credential.
8. Record the timestamp, operator, new version, and verification results.

Do not let the transition window extend indefinitely. If the provider only allows one active key, coordinate the deployment schedule and key-change timing to avoid disruption. For HMAC keys or signing keys, use a key ID so the server can verify signatures using both the current and transitional versions during a defined period.

Rotation frequency depends on credential type, lifetime, risk level, automation capability, and provider requirements. Frequent rotation that is poorly executed can cause outages; observability, a rollback plan, and clear revocation procedures are essential.

## 12. Revocation and Compromised Credential Response

Revocation invalidates a credential prior to its scheduled expiration. Common triggers include employee or vendor offboarding, application decommissioning, orphaned credentials lacking an owner, suspected exposure, or anomalous activity detection.

When credential exposure is suspected:

1. Identify the credential, owner, consumers, scopes, and potentially accessed resources.
2. Revoke or suspend the credential based on urgency. Do not wait for a full investigation to finish if risk is ongoing.
3. Issue a replacement credential through a controlled channel and update legitimate consumers.
4. Inspect logs, audit events, quotas, source addresses, and actions executed during the exposure window.
5. Identify the leak source: repository, pipeline, logs, workstation, artifacts, secret manager, or third party.
6. Remove or restrict exposed copies where controllable; remember that deleting a file does not erase Git history or downloaded copies.
7. Assess accessed data and resources, perform remediation, and notify according to the organization's incident procedure.
8. Document root cause, time to detect, time to revoke, and remediation evidence.

Revocation must take effect across cache layers and replicas. With self-contained JWTs, resource servers may continue accepting a token until it expires if there is no revocation check or denylist mechanism. Risk can be mitigated with short-lived access tokens, version or status checks where needed, and audience restrictions. With opaque tokens, revocation status is typically checked at the server or introspection endpoint.

Never include the exposed secret in incident reports, tickets, or communication channels as an illustration. Use the credential ID, a controlled fingerprint, or a masked value.

## 13. Logging, Monitoring, and Auditing

Audit logs must show who issued, approved, read, used, rotated, disabled, or revoked a credential; when the action occurred, from which workload, and under which request. Logs must support investigation without exposing the credential itself.

Useful fields can include:

- Non-secret credential ID or key ID.
- Client, owner, service, and environment.
- Action performed and outcome.
- Timestamp, request ID, and caller source at an appropriate level of detail.
- Relevant scopes or policy version.
- User or workload performing the change.

Never log plaintext tokens, client secrets, private keys, `Authorization` headers, or sensitive request bodies. If events must be correlated by credential, use a stable ID or a fingerprint designed so it cannot be used as a credential.

Monitor signals such as keys unused for long periods, sudden request spikes, anomalous authentication failures, usage from unexpected environments or regions, out-of-scope actions, and credential usage after expected revocation. Alerts must be routed to an owner for action.

Periodically audit the credential inventory to find ownerless secrets, non-expiring credentials, overly broad scopes, keys duplicated across environments, unused legacy keys, and accounts with excessive secret read permissions.

## 14. Integration with KMS, Secret Manager, and HSM

These systems address different parts of the problem:

| Component | Role in API Credential Management |
|---|---|
| Secret manager | Stores, distributes, controls read access, and tracks lifecycle of API keys, client secrets, or tokens requiring retrieval |
| KMS | Manages keys used to encrypt secrets, compute HMACs, sign, or decrypt under policy |
| HSM | Protects sensitive cryptographic keys and executes cryptographic operations within a controlled hardware boundary |
| IAM/workload identity | Determines which workloads are permitted to fetch secrets or invoke KMS operations |
| API gateway | Authenticates requests, enforces quotas, rate limits, policies, and masks sensitive data in logs |
| Audit platform | Collects administrative and usage events for investigation, alerting, and auditing |

Not every credential needs to be encrypted directly by a KMS or stored inside an HSM. A random API token that only needs verification can often be stored as a hash/HMAC; third-party secrets that must be re-sent typically require a secret manager or key-managed encryption. HMAC keys, signing keys, and private keys with cryptographic requirements must be managed under their corresponding key policies.

A reference model:

~~~mermaid
flowchart TD
    A[Client or workload] -->|Credential over TLS| B[API Gateway]
    B --> C[Verify credential]
    C --> D[Check status and scopes]
    D --> E[API service]
    C --> F[Credential metadata]
    C --> G[KMS or secret manager]
    F --> H[Audit and monitoring]
    G --> H
    E --> H
~~~

In this model, the gateway or service verifies the credential based on metadata and an appropriate cryptographic mechanism. The secret manager supplies secrets to authorized workloads; the KMS performs encryption or HMAC operations when requested. Auditing captures events without collecting secret values.

## 15. Example: Designing an API Token for an Internal Service

Suppose an Inventory service exposes an API to an Order service. Both services run within the same organization but have independent deployment lifecycles.

A sound design can proceed as follows:

1. Register Order as a distinct workload client in the production environment.
2. Issue a high-entropy random token bound to client ID, owner, only the necessary inventory read and update scopes, and a specific expiration.
3. Display the token only once at issuance. Store the key ID and metadata in the management store; store an HMAC of the secret for verification.
4. Place the token in the secret manager and grant read permission to the Order workload via workload identity.
5. Order sends the token in the `Authorization` header over TLS when calling Inventory.
6. Inventory looks up the record by key ID, verifies the secret, status, and expiration, and then checks request scopes and tenant.
7. The gateway enforces rate limits and logs audit events with client ID, credential ID, request ID, and outcome, without logging the token.
8. Monitor last-used timestamps and alert when the token is used outside expected behavior.
9. Upon rotation, issue a new token, update Order, confirm requests have switched to the new token, and then revoke the old token.

If the platform supports workload identity and automatic short-lived token issuance, consider that option to reduce static secrets. When static tokens are necessary, separating credentials per client and environment limits blast radius if a token is exposed.

## 16. Decisions to Document Clearly in Design

Before bringing API credentials into production, the design should answer:

- Does the credential authenticate an application, a workload, or an end user?
- Which credential type suits the protocol and provider capabilities?
- Is the credential a secret or only a public identifier?
- Where is the secret generated, how much entropy does it have, and to whom is it displayed?
- Does the system need to recover the original secret or only verify it?
- Over what TLS configuration and header is the secret transmitted? Which layers must mask logs?
- Which workloads can read or use the credential? How are permissions restricted by environment, scopes, and resources?
- When does the credential expire, is rotation scheduled or event-driven, and can two versions coexist during transition?
- How fast does revocation take effect across caches, replicas, gateways, and resource servers?
- Who is responsible for handling orphaned credentials or signs of compromise?
- Do audit logs contain sufficient investigative data without containing secrets?

## 17. Operational Checklist

- [ ] Each credential has a clear owner, consumer, purpose, and environment.
- [ ] Secrets are generated using a CSPRNG with sufficient entropy.
- [ ] Each client and environment has its own credential.
- [ ] Scopes, quotas, audience, and resources are restricted to actual needs.
- [ ] Credentials do not appear in source code, Git history, images, URLs, or logs.
- [ ] Secrets are stored in a secret manager or encrypted using KMS-managed keys.
- [ ] Secret read permissions and key usage permissions are granted only to required workloads.
- [ ] The API verifies status, expiration, signature or secret, and request permissions.
- [ ] A rotation procedure exists with a bounded transition window.
- [ ] Credentials can be revoked and revocation effectiveness verified across cache layers.
- [ ] Audit events exist for issuance, access, rotation, and revocation.
- [ ] An incident response procedure exists for exposed credentials and checks for unused credentials.

## Conclusion

API credentials are part of API identification and access control mechanisms. API keys, client secrets, access tokens, HMAC keys, and mTLS private keys may coexist in a system yet serve different roles and require distinct protections. A secure design selects the right credential type, generates unpredictable values, restricts permissions, transmits over TLS, stores according to verification or recovery needs, and supports rotation, revocation, and auditing. When credentials rely on cryptographic keys, manage the keys with KMS or HSM according to their intended usage; when credentials are application secrets, control them via a secret manager and workload identity.
