# Key storage

## 1. Why is API key storage a security problem?

An **API key** is typically a bearer credential: anyone who obtains the valid secret value can present it to call the API on behalf of the principal bound to the key. Therefore, where API keys are generated, displayed, stored, backed up, used, and logged all become part of the trust boundary.

A common incident is an API key being placed into source code, configuration files, CI/CD logs, screenshots, or terminal history. When that happens, even if the server verifies keys using a strong algorithm, others can use the copied key until it is restricted or revoked.

Storage design must answer two distinct questions:

1. **What does the API key issuing service need to store to verify keys sent by callers?** With high-entropy random keys, the server typically only needs to store a one-way derived value for matching; it does not need to store the secret in readable form.
2. **What does the client application need to store to call a third-party API?** The application must retrieve the secret to send in requests, so it needs to store the secret in a way that can be decrypted or fetched from a secret manager/HSM; one-way hashes cannot meet this need.

These two roles have different goals. Confusing them can lead to storing unnecessary plaintext secrets on the issuing server, or breaking the integration because the client hashed away the key it needed to use.

## 2. Distinguishing key ID, secret, and metadata

An API key can take an illustrative form:

~~~text
ak_live_<key-id>.<secret>
         |         |
         |         +-- Secret value, shown only upon issuance
         +------------ Identifier to look up record, grants no permissions alone
~~~

- **Key ID:** used for fast record lookup and identifying the key in admin UIs and logs. It is not a secret and must not be treated as authentication proof.
- **Secret:** high-entropy random string, the portion that must be protected like a password/bearer token.
- **Metadata:** principal, tenant, scope, environment, creator, purpose, creation date, expiration date, revocation status, and last-used timestamp.

Do not store the full secret in metadata, display names, or notes fields. The management UI only needs to display the key ID or last few characters so operators can tell keys apart. Those characters must not be used in place of identity verification or to support secret recovery.

## 3. Secret generation and show-once display

API keys should be generated from a **cryptographically secure pseudorandom number generator (CSPRNG)**, never using timestamps, incrementing IDs, application names, or non-cryptographic random functions.

Node.js example:

~~~ts
import { randomBytes } from "node:crypto";

function generateApiKey() {
  const keyId = randomBytes(12).toString("base64url");
  const secret = randomBytes(32).toString("base64url");
  return {
    keyId,
    secret,
    presentedKey: "ak_live_" + keyId + "." + secret
  };
}
~~~

32 random bytes correspond to 256 bits of entropy before Base64URL encoding. String length does not create entropy on its own; quality depends on the randomness source. Environment prefixes like `ak_live_` help with recognition and secret scanning, but are not a security mechanism.

The issuance workflow should:

1. Verify the requester has permission to create keys for the corresponding principal/tenant.
2. Select least-privilege scopes, purpose, environment, and expiration.
3. Generate key ID and secret using a CSPRNG.
4. Store metadata together with a one-way verification value on the server (if this is an API you issue).
5. Display the secret **once** over a protected channel, allowing the user to copy it directly into a secret manager.
6. Never resend the secret via email, logs, notifications, or a later “show key” feature.

If a user loses the secret, the proper procedure is usually to create a new key and revoke the old key. There is no need to recover plaintext from the issuing system's database.

## 4. Storage on the issuing server: hash or HMAC?

When the server receives an API key, it needs to verify whether the presented secret matches the issued secret. Because random API keys have high entropy, the server can store a **cryptographic hash** or an **HMAC with a server-side secret key** instead of the original secret.

### 4.1. One-way hash for random secrets

The server can store a digest of the random secret, such as SHA-256, then compute the digest of the received secret and compare. This differs from user-chosen passwords:

- Human passwords typically have low entropy; they require slow, salted password hashing like Argon2id to raise guessing costs.
- Randomly generated API keys with high entropy are not easily brute-forced like passwords; an appropriate cryptographic hash can serve as a verifier.

Do not apply rules for storing random API keys to storing passwords. Nor should a fast hash be used for predictable or user-chosen secrets.

### 4.2. HMAC with a server-side pepper/secret

Another option is storing the HMAC of the secret using a server-side secret key (often called a pepper or verifier key). The HMAC key is stored in a KMS/HSM or secret manager, separated from the database holding API key records.

Benefit: if the database is copied while the pepper remains protected, an attacker cannot compute verifiers for guessed values solely from database records. HMAC also helps manage verification key versions.

Limitation: if both the database and pepper are exposed, this additional benefit is lost. The pepper must be protected, access-controlled, backed up/restored under control, and rotated on schedule. Never hard-code the pepper in source code or place it in the same data table.

### 4.3. Illustrative verification record

| Field | Purpose |
| --- | --- |
| `keyId` | Look up the record without scanning secrets. |
| `secretMac` or `secretHash` | One-way verification value, not the original secret. |
| `verifierKeyVersion` | Select the right pepper/HMAC key version. |
| `principalId`, `tenantId` | Bind the key to the right principal and organization. |
| `scopes`, `resourceConstraints` | Restrict permissions. |
| `createdAt`, `expiresAt`, `revokedAt` | Manage lifecycle. |
| `createdBy`, `purpose`, `environment` | Trace accountability and usage scope. |
| `lastUsedAt`, `lastUsedFrom` | Support monitoring; must weigh privacy and IP accuracy. |

Application data structure example:

~~~json
{
  "keyId": "base64url-key-id",
  "secretMac": "hex-hmac-digest",
  "verifierKeyVersion": "api-key-verifier-v3",
  "principalId": "svc-reporting",
  "tenantId": "tenant-a",
  "scopes": ["reports:read"],
  "createdAt": "2026-11-22T10:00:00Z",
  "expiresAt": "2027-02-22T10:00:00Z",
  "revokedAt": null
}
~~~

Do not place plaintext secrets in this record. Write permissions must be protected because an attacker modifying principal, tenant, scope, or verifier digest can alter privileges without knowing the original secret.

## 5. Example creating and verifying an HMAC verifier

The example below illustrates the **issuing service** side. The secret is generated randomly and returned to the user only at creation. The database stores the HMAC digest and pepper version.

~~~ts
import {
  createHmac,
  randomBytes,
  timingSafeEqual
} from "node:crypto";

type IssuedKey = {
  keyId: string;
  presentedKey: string; // Returned only once upon issuance
  secretMacHex: string; // Stored server-side only
};

function macSecret(secret: string, pepper: Buffer): Buffer {
  return createHmac("sha256", pepper)
    .update("api-key-verifier-v1:", "utf8")
    .update(secret, "utf8")
    .digest();
}

function issueKey(pepper: Buffer): IssuedKey {
  const keyId = randomBytes(12).toString("base64url");
  const secret = randomBytes(32).toString("base64url");
  const secretMacHex = macSecret(secret, pepper).toString("hex");

  return {
    keyId,
    presentedKey: "ak_live_" + keyId + "." + secret,
    secretMacHex
  };
}

function verifySecret(
  presentedSecret: string,
  storedMacHex: string,
  pepper: Buffer
): boolean {
  const candidate = macSecret(presentedSecret, pepper);
  const stored = Buffer.from(storedMacHex, "hex");
  if (stored.length !== candidate.length) return false;
  return timingSafeEqual(candidate, stored);
}
~~~

This is an illustrative core; real systems need record lookup by key ID, format/length validation, revocation status, expiration, principal, tenant, and scope checks. When comparing digests, check lengths before calling a constant-time comparison function. Do not use ordinary string comparisons for MACs if timing differences could leak.

When issuing, store `secretMacHex` alongside the pepper version in the record. When verifying, the server must load the right pepper version from the secret store, never accepting a version name chosen by the client. If the pepper cannot be loaded or the database cannot verify status, sensitive endpoints should reject by following the **fail-closed** principle.

## 6. Storing API keys on the client application side

A backend application calling a third-party API needs to reuse the secret on every request. Therefore, the consuming application must keep the secret somewhere it can be supplied to authorized workloads.

Prioritize in architectural suitability order:

1. **Dedicated secret manager:** secret management service offering workload-level access control, auditing, versioning, rotation, and runtime secret injection.
2. **KMS/HSM or envelope encryption:** the application stores ciphertext; the data encryption key (DEK) is protected by a root key (KEK) in KMS/HSM.
3. **Runtime platform secret mechanism:** such as an orchestrator or cloud service secret store, with RBAC and auditing properly configured.
4. **Protected local configuration file:** use only when the environment has no better option; restrict ACLs, read permissions, backups, expiration, and operators.

Do not store secrets in source code, committed config files, frontend bundles, URLs, wikis, tickets, chats, or environment variables recorded in logs. Environment variables can be convenient for applications, yet can still be read via process inspection, dumps, crash reports, or runtime administrative privileges; protect the runtime environment and limit who can view them.

### 6.1. Envelope encryption when ciphertext must be stored

If an application must store decryptable API keys to call upstream services, use envelope encryption:

~~~mermaid
flowchart TD
    K["KMS/HSM holds KEK"] --> W["Unwrap or generate DEK"]
    W --> E["DEK encrypts API key -> ciphertext"]
    E --> DB["Database stores ciphertext + wrapped DEK + metadata"]
    DB --> R["Authorized workload reads record"]
    R --> K
    K --> D["KMS unwraps DEK per permissions"]
    D --> P["Decrypt secret in process memory"]
    P --> API["Call upstream over TLS"]
~~~

The workflow must:

- Never keep the KEK in the same database as the ciphertext.
- Allow each workload to decrypt only the secrets it needs.
- Bind encryption context/AAD with secret ID, tenant, and purpose to prevent ciphertext swapping across records or tenants.
- Version algorithms and keys to support rotation/re-encryption.
- Minimize how long the secret stays in memory; avoid logging or writing to temporary files.
- Audit decrypt operations, logging only necessary metadata and never plaintext.

Encryption at rest does not eliminate risks while the application is actively using the secret. If an attacker compromises a process with decrypt privileges, they can extract the secret from memory or call KMS as the workload. Thus, runtime authorization and endpoint hardening remain critical.

## 7. Managing access permissions to the secret store

Not every employee or service needs to read every API key. Apply **least privilege** at both the management and runtime layers:

| Subject | Recommended Permissions |
| --- | --- |
| Key creator | Create keys for permitted principals/tenants; view secret exactly once upon issuance. |
| Integration admin | View metadata, scopes, and status; revoke or rotate per procedure. |
| Consuming workload | Read only the exact secrets required for the workload's function. |
| Support staff | View key ID and limited metadata; never view plaintext secrets. |
| Security/audit | View events, issuer, timestamps, and access activity; no need for secrets. |
| Database operator | Manage database without implicitly having access to pepper/KEK. |

Separate duties between those who can create keys, those who approve elevated permissions, and system operators when risk requires. For API keys with sensitive scopes like billing or administration, add step-up authentication, independent approval, shorter lifetimes, or environment bindings.

The secret manager must verify workload identity. Avoid sharing a single administrative credential across many machines; if one machine is compromised, every shared secret can be exposed and pinpointing the incident source becomes difficult.

## 8. Preventing API keys from leaking into logs, telemetry, and backups

Leak paths often lie outside the primary database:

- HTTP access logs recording full `Authorization` or `X-API-Key` headers.
- Debug logs printing request objects, exceptions, or configurations.
- APM, tracing, crash reports, and error analytics capturing headers/bodies.
- CI/CD logs printing environment variables or command lines.
- Browser history, URLs, proxies, shell history, and temporary files.
- Dashboard screenshots or support tickets containing secrets.
- Database backups, volume snapshots, and dumps stored in different accounts.

Controls should include:

1. Redact credential-bearing headers and fields at gateways, proxies, application loggers, and APM.
2. Never log raw requests/responses when they may contain secrets; use a safe field allowlist.
3. Scan for secrets in repositories and pipelines; when a real key is found, revoke/rotate rather than merely deleting the string from a new commit.
4. Control access to logs, backups, and snapshots; encrypt, audit, set retention limits, and maintain copy-deletion procedures.
5. Never pass secrets on command lines where they can leak via process lists or shell history; use appropriate secret injection.
6. Check HTTP client redirects and never forward authentication headers to another origin.

Masking the secret in the UI after creation only reduces visual exposure; it does not revoke copies that were already copied or written elsewhere.

## 9. Rotation, versioning, and revocation

Key storage must support replacing keys without creating security gaps or unplanned service outages.

~~~mermaid
stateDiagram-v2
    [*] --> Created: Generate secret and store verifier
    Created --> Active: Distribute securely
    Active --> Rotating: Create new key
    Rotating --> Active: Workload switched
    Active --> Revoked: Revoke
    Rotating --> Revoked: Revoke old key
    Active --> Expired: Expired
    Expired --> [*]
    Revoked --> [*]
~~~

Controlled rotation procedure:

1. Create a new key with appropriate metadata and scopes; distribute via secret manager.
2. Configure workloads to use the new version; verify connection succeeds.
3. Monitor the old key's last use and authentication errors.
4. Revoke the old key as soon as migration completes; never keep two keys valid indefinitely.
5. Update documentation, owners, and the next rotation schedule.

If a key is leaked, **revoke first, then investigate and issue a replacement** per incident response procedures. Search for leak points across repos, logs, CI, backups, runtime hosts, and tickets; inspect anomalous requests; restrict permissions or lock the principal when needed.

If using an HMAC pepper or KEK, manage versions separately:

- Verifier records store the pepper version used to create the MAC.
- The server loads only permitted versions from the secret manager/KMS.
- Pepper rotation may require keeping multiple versions during a transition period or recomputing verifiers if plaintext secrets exist at a trusted source; a new HMAC cannot be derived from an old digest.
- KEK rotation can rewrap DEKs without decrypting all API keys, depending on envelope encryption design.
- API key revocation and encryption key rotation are two distinct processes; do not confuse one with the other.

## 10. Backup, restore, and availability

Metadata databases, HMAC verifiers, ciphertexts, wrapped DEKs, and secret managers have different backup requirements:

- **Server-side verifiers:** back up the database and ensure pepper versions remain accessible to verify active keys.
- **Client ciphertext secrets:** back up ciphertext, wrapped DEKs, and metadata; also ensure KMS/KEK has a recovery plan and decrypt permissions are controlled.
- **Secret manager:** provide regional redundancy or appropriate recovery procedures, without creating ad-hoc plaintext copies.
- **Revocation state:** restoring an old snapshot must not resurrect revoked keys. Persist/synchronize revocation state or reconcile change logs after the backup timestamp.

Restore testing must include verifying that a revoked key remains rejected. If a previously compromised key starts working again after restoring an old backup, the backup/restore process has broken security guarantees.

## 11. Architecture example: API key calling a payment service

An e-commerce backend needs an API key to call a payment provider.

**At the provider (issuer/verifier):**

- Generate a random secret and key ID.
- Store the HMAC verifier along with principal, merchant ID, scope, expiry, and revocation-state metadata.
- Display the secret only once upon issuance.
- Authenticate every request, verifying permissions on the merchant/resource, rate limits, and key status.

**At the e-commerce application (consumer):**

- Store the secret in a secret manager scoped to the production workload.
- Allow only the payment service to read the secret; operators view metadata only.
- Fetch the secret at runtime and send over HTTPS in the provider-specified header.
- Redact the header from logs and tracing.
- Rotate by creating a new key, deploying the new secret version, verifying requests, and revoking the old key.

~~~text
Secret manager
      |
      | supplies secret to workload with valid identity
      v
Payment service
      |
      | HTTPS + API key in header
      v
Payment provider
      |
      | key ID -> verifier record -> principal/merchant/scope
      v
Authentication -> Authorization -> Business rules -> Audit
~~~

If the backend is compromised and an attacker reads the secret from memory, the provider-side HMAC verifier will not stop the attacker from using the key. At that point, revocation/rotation, runtime hardening, scope limits, rate limits, and monitoring are required. One-way verifier storage protects the issuer's database; the secret manager protects the usable secret at the consumer. Both layers address different risks.

## 12. Common storage mistakes

| Mistake | Consequence | Mitigation |
| --- | --- | --- |
| Storing plaintext secrets in the issuing database | A database breach exposes all immediately usable keys. | Store hash/HMAC verifiers with high entropy; show secrets only at issuance. |
| Storing pepper alongside the database | Attacker obtains both verifiers and pepper. | Separate pepper into KMS/HSM/secret manager with separate access controls. |
| Using fast hashes for user-chosen passwords | Vulnerable to offline guessing. | Use slow salted password hashing; distinguish passwords from random API keys. |
| Storing only a hash at a consumer calling upstream | Cannot recover the secret to send requests. | Store ciphertext via envelope encryption or use a secret manager. |
| Embedding API keys in frontend or source code | Users or attackers extract the key. | Use a backend proxy/user authorization and a secret manager. |
| Recording keys in URLs/logs/tracing | Secrets spread across multiple systems. | Protocol-appropriate headers, redaction, and allowlist logging. |
| Sharing one key across multiple services | Difficult to identify leak source and revoke selectively. | Separate keys per workload, tenant, environment, and purpose. |
| Allowing support staff to view plaintext keys | Expands the number of people able to obtain secrets. | Show metadata/key ID; rotate when secrets are lost. |
| Rotating without revoking the old key | Extends the attack window. | Track migration and revoke by deadline. |
| Restoring backups resurrects revoked keys | Compromised credentials become active again. | Synchronize revocation state and test restores. |

## 13. Key storage design checklist

Before deploying API keys to production, check:

1. Is this a **key issuing/verifying** system or a **key consuming** application? Are storage requirements clearly separated?
2. Is the secret generated by a CSPRNG with sufficient entropy?
3. Is the secret displayed only once, with a separate key ID and metadata free of plaintext?
4. Does the issuer store an appropriate one-way verifier (hash/HMAC) instead of a readable secret?
5. Is the pepper/HMAC key kept outside the database, versioned, and access-controlled via KMS/HSM/secret manager?
6. Does the consumer store the secret in a vault or envelope encryption, with workload-scoped read permissions?
7. Does the runtime keep secrets out of logs, URLs, command lines, dumps, telemetry, and temporary files?
8. Are least privilege, separation of duties for creating/approving/reading secrets, and decrypt auditing in place?
9. Are expiry, rotation, revocation, anomalous-usage alerts, and leaked-key response workflows present?
10. Do backups/restores preserve revocation state and pepper/KEK accessibility without resurrecting old keys?
11. Are scope, tenant, principal, and environment checked after key verification?
12. When the secret manager/KMS/database is unavailable, do sensitive endpoints fail closed with a recovery procedure?

**Conclusion:** Secure API key storage begins by identifying whether a system is issuing or consuming keys. Issuers generally only need to store one-way verifiers for random secrets and protect peppers separately; consumers need a secret vault or encrypted ciphertext to retrieve secrets when calling upstream services. Both sides must control access, logs, backups, rotation, and revocation. An API key is only secure when every place where it is generated, stored, used, and operated is protected according to its role.
