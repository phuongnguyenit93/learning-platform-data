# Never Log Keys – Preventing Key Material Leaks Through Logs and Observability Systems

**Never log keys** is the principle of **never writing secret cryptographic key material**—such as **DEKs, KEKs, private keys, HMAC keys, seeds, password peppers, or recovery secrets**—into application logs, audit logs, traces, metrics, error records, CI/CD output, or any observability channel not designed to protect the key material itself. Instead of printing secret bytes, systems must log **classified events, appropriate key identifiers, actions, outcomes, error codes, and request/correlation IDs**.

Within the **Key storage** chapter of the **SECURITY_KEY_MANAGEMENT_FUNDAMENTALS** module, this rule applies directly across the entire lifecycle—**generation → provisioning → storage → usage → rotation → revocation → destruction**—connecting symmetric/asymmetric cryptography, digital signatures, **KMS/HSM**, envelope encryption, access control, and auditing.

> **Core takeaway:** Even a key well protected inside a KMS/HSM can still be exposed if **copies of plaintext DEKs**, imported private keys, MAC secrets, or signing-authorized tokens are written to logs. **Logs are data stores with their own lifecycles, replicas, access permissions, and third-party vendors**; never treat logs as temporary "debug-only" scratchpads.

## 1. Why Is Logging Keys Dangerous?

Suppose Billing Service uses **AES-256-GCM** with a KMS-issued DEK. To debug a decryption error, a developer adds:

~~~java
// WRONG: risks exposing the data-encryption key.
logger.info("Generated DEK: " + java.util.Base64.getEncoder()
        .encodeToString(plaintextDek));
~~~

Logs ship from containers to log agents, centralize in observability backends, appear in dashboards, export to third-party services, get pasted into support tickets, and sit in backups for long periods. **A few minutes of debug logging can create countless durable copies of a key.**

The impact goes beyond one request's confidentiality:

- If it is a **DEK**, anyone obtaining both the key and corresponding ciphertext can decrypt the data.
- If it is a **KEK/wrapping key**, exposure can compromise many DEKs wrapped under that KEK.
- If it is a **private signing key**, holders can mint valid cryptographic signatures, forcing trust re-evaluation and audits of signatures issued in the window.
- If it is an **HMAC key/PSK**, outsiders can forge MACs or impersonate a secret holder.
- If it is a **seed or recovery material**, one leaked value can regenerate many keys.
- If it is a **KMS workload credential/token**, attackers can call `Sign`/`Decrypt`/`Unwrap` APIs within granted permissions and token lifetimes even without raw keys.

### 1.1. How Security Boundaries Break

~~~mermaid
flowchart TD
    APP["App holding temporary plaintext DEK"] --> KMS["KMS/HSM protecting KEK"]
    APP --> GOOD["Use DEK strictly to encrypt/decrypt"]
    APP --> BAD["BUG: log DEK or KMS response"]
    BAD --> AGENT["Log agent / stdout / collector"]
    AGENT --> STORE["Log storage, APM, SIEM"]
    STORE --> BACKUP["Archives, exports, backups"]
    STORE --> USERS["Dashboard viewers / support"]
    BACKUP --> ATTACKER["Copy/compromise exposure"]
    USERS --> ATTACKER
~~~

**KMS IAM governs key usage at KMS; that IAM does not extend to key copies written into log storage.** If a developer prints a raw DEK, someone holding only log-read permissions gains a secret they were **never authorized to fetch from KMS**.

### 1.2. Especially Dangerous Because Logs Often Outlive Keys

A DEK session may live in RAM for milliseconds; logs containing that DEK may be retained for **90 days or years** per operational policy. **Rotating or disabling the KEK** afterward does not erase the DEK already sitting in logs.

**Key length does not mitigate this risk.** An exposed AES-256 key is a compromised secret—it is not safer because it has 256 bits.

## 2. Classifying Values: What Must Never Be Logged vs. What Requires Care?

Not everything key-related is **key material**, yet not all metadata should be public either.

| Value | Should It Be Logged? | Reason and Alternative |
| --- | --- | --- |
| **Raw DEK/AES secret** | **No.** | Directly decrypts data; log key ID/version and operation instead. |
| **Raw KEK/master/wrapping key** | **No.** | Can unwrap many DEKs; never export merely to debug. |
| **RSA/ECDSA/Ed25519 private keys, PKCS#8 PEM/DER** | **No.** | Can forge signatures or decrypt per key usage. |
| **HMAC/KMAC keys, PSKs, password peppers** | **No.** | Recipients can forge/verify illicitly or attack related data. |
| **Seeds, entropy states, recovery shares** | **No.** | Can regenerate key material; recovery shares belong in privileged workflows. |
| **KMS tokens, cloud credentials, secret manager values** | **No.** | Even when not crypto keys, they grant access to KMS/secrets. |
| **Plaintext data, passwords, bearer JWTs/session tokens** | **No by default.** | Sensitive data/credentials enabling user impersonation. |
| **Wrapped DEKs/ciphertexts** | **Avoid logging whole blobs.** | Not plaintext DEKs, yet potentially sensitive, huge, and tied to personal data. |
| **Nonces/IVs, tags, salts** | **Non-secret, yet minimize.** | Stored properly alongside ciphertexts/verifiers; unnecessary in logs. |
| **Public keys/certificates** | **Permitted per need and policy.** | Public keys are non-secret; check provenance/identity and avoid noisy cert-chain dumps. |
| **Public-key fingerprints** | **Typically safe in protected audits.** | E.g., SHA-256 of SPKI DER; does not prove ownership or trust alone. |
| **Key IDs, aliases, material versions** | **Conditionally.** | Metadata that can reveal tenants, architecture, or asset names; use classified references. |
| **Operations, outcomes, reason codes, request IDs** | **Recommended.** | Essential for security/ops under approved schemas free of free-form secrets. |
| **Encryption context/AAD** | **Never log verbatim.** | May embed tenants, object IDs, and PII; some KMSs log context in audits too. |

**Classification principle:** distinguish **cryptographic secrets**, **authentication secrets**, **cryptographic metadata**, and **business data**. Never rely solely on a regex matching `key`: `keyId` is normally an identifier, `privateKey` is a secret, and `apiKey` can be a confidential credential.

### 2.1. Is Hashing a Key Before Logging Safe?

Do not treat **`SHA-256(secretKey)`** as a safe logging technique by default:

- For low-entropy secrets, hashes enable **offline guessing**.
- Deterministic hashes correlate activity across tenants or systems unintentionally.
- If hashing requires **exporting a raw key**, the act of hashing introduces an exposure path.
- Public-key fingerprints and hashes of **symmetric secrets** are fundamentally different cases.

Instead, log **pre-assigned opaque key references or inventory IDs** and restrict read permissions. For non-exportable keys, **never export keys just to compute fingerprints**. When public-key lookup fingerprints are needed, hash the **canonical public-key representation**.

### 2.2. Why Wrapped DEKs Should Not Be Logged Arbitrarily Either

A wrapped DEK is **ciphertext protecting a key**, normally safe beside encrypted data. It is **not a plaintext DEK**, yet:

- Logging wrapped DEKs multiplies copies of encrypted key material and can leak metadata.
- If a KEK or KMS credential later compromises, logged copies become inputs to recover DEKs.
- Provider blobs may embed key references, contexts, or sensitive bindings.
- Large wrapped DEK blobs bloat logs and complicate data retention/erasure.

**Log an identifier of the encrypted object or backup manifest**, not the raw wrapped-key blob. Only under an approved specialized diagnostic procedure should blobs go to a **protected evidence store** with dedicated permissions/retention—never normal logs.

## 3. Direct and Indirect Leak Paths

Developers commonly watch for `logger.info(secret)` yet miss many indirect vectors.

### 3.1. Application Logs

~~~java
// WRONG: println, formatting, and debug logs all reach collectors.
System.out.println("AES key = " + secretKey);
logger.fine("KMS result = " + response);
logger.warning("decrypt failed, dek=" + java.util.Arrays.toString(dek));
~~~

Innocuous names like `payload`, `credentials`, `material`, and `context` can also hold secrets. **Never expect variable names to tell a logging framework what to redact.**

### 3.2. `toString()`, JSON Serialization, and Request/Response Logging

~~~text
UNSAFE:
  log.debug("request={}", entireRequest)
  log.debug("response={}", kmsResponse)
  log.error("failed: " + exception)
  trace.setAttribute("kms.response", serialize(response))

SAFER:
  log eventType + registry keyRef + operation + result + reasonCode
  correlate via requestId for authorized investigation systems
~~~

A KMS record/DTO can hold both `plaintextDek` and `wrappedDek`. Logging objects or JSON-serializing full responses lets frameworks dump more fields than intended.

**Never rely on a library's current `toString()` implementation** for safety: newer SDK versions can add fields, alter formatters, or expose hidden attributes. Better yet: **never pass secret-holding DTOs into logging APIs at all**.

### 3.3. Exceptions and Stack Traces

Failures can leak secrets via:

- `exception.getMessage()` generated by providers or app code.
- `Throwable.toString()`, `printStackTrace()`, and logger calls passed exception objects.
- HTTP client exceptions embedding request bodies, headers, or URLs.
- Wrapper exceptions built from key values or `Base64(secret)`.
- Error pages returning stack traces directly to clients.

**Not every stack trace contains secrets**, yet you cannot guarantee free-form SDK/HTTP error strings are always sanitized. Around key material operations, **map errors to approved reason codes** and record correlation IDs for investigation via restricted secure channels.

### 3.4. Distributed Tracing and APM

Observability agents often auto-capture:

- HTTP request/response bodies, headers, query strings.
- Exception events and stack traces.
- Method arguments or return values via instrumentation.
- Tracing span attributes and baggage.
- Database queries, job queue payloads, or workflow variables.

**Never place secrets into span attributes, baggage, metric labels, or request tags.** Traces and metrics frequently have different access controls and retention than app logs. If APM agents auto-capture bodies on key-management endpoints, **exclude them at the source**—do not rely solely on dashboard masking.

### 3.5. CI/CD, Debugging, and Operational Environments

Keys can leak via:

- Pipelines enabling `set -x`, echoing env vars, or printing secret-manager responses.
- Build artifacts packing `.env`, keystores, private PEMs, or config files.
- IaC state/plan output containing raw secrets when misused.
- Container startup logs dumping full configurations.
- HTTP wire logging inside KMS/secret-manager SDKs.
- Crash dumps, heap dumps, debugger snapshots, or profilers—**not traditional logs, yet capable of capturing in-memory keys**.
- Test failure reports printing expected/actual plaintext keys.

**Enabling debug logging "temporarily" does not protect secrets.** Even one debug request can replicate across pipelines and outlive the toggle.

## 4. Right Mindset: Log Events, Not Secret Objects

With KMS/HSM, most operational questions ask only:

- Which workload called the API?
- Which key reference was targeted?
- Was the action `GenerateDataKey`, `DecryptDataKey`, `Sign`, `Rotate`, or `Disable`?
- Was the outcome **success, denied, or infrastructure failure**?
- Which policy/version applied, and when?
- Which incident/request/correlation ID links to authorized data sources?
- Are there anomalies in rate, principal, environment, or data type?

**None of these questions ever requires printing plaintext DEKs or private signing keys into logs.**

### 4.1. Creating an Audit Field Allowlist

An **allowlist** defines strictly permitted fields upfront, rather than ingesting everything and hunting for secrets to scrub afterward.

| Recommended Field | Example | Requirements |
| --- | --- | --- |
| `eventType` | `KEY_OPERATION` | Server-defined enum/canonical value. |
| `operation` | `DECRYPT_DATA_KEY` | Never accept unchecked raw operation strings from inputs. |
| `outcome` | `DENIED` | Normalized values: `SUCCESS`/`DENIED`/`FAILED`. |
| `reasonCode` | `POLICY_DENIED` | Free of arbitrary exception messages. |
| `actorRef` | `billing-prod-workload` | Derived from authenticated identity, filtered by access level. |
| `keyRef` | `billing-kek` | Approved reference; pseudonymize if classification requires. |
| `requestId` | Server-issued UUID | Free of tokens, user inputs, or PII. |
| `policyVersion` | `billing-key-policy-v3` | Enables tracing authorization decisions during incidents. |
| `timestamp` | ISO-8601 UTC | Synchronized, governed time source. |

Keep schemas **consistent** without ad hoc field names. Pair provider-side KMS audits with application-side data-authorization audits, linked via a **safe correlation ID**.

### 4.2. Example of a Permitted Event

~~~json
{
  "eventType": "KEY_OPERATION",
  "service": "billing-service",
  "environment": "production",
  "operation": "DECRYPT_DATA_KEY",
  "keyRef": "billing-kek",
  "outcome": "DENIED",
  "reasonCode": "POLICY_DENIED",
  "policyVersion": "billing-key-policy-v3",
  "requestId": "4d37bc85-9c28-40ea-9b11-5562b5be0e7a"
}
~~~

**The sample above uses synthetic data, not a real KMS log.** It suffices to reveal **which service was denied under which policy**, while containing zero key material, encrypted key blobs, request bodies, or plaintext.

### 4.3. How Should Events Distinguish Tenants?

In multi-tenant systems, avoid logging real tenant IDs, emails, or account numbers by default. Log an **opaque tenant reference** or organization-approved partition code, keeping the reverse mapping in an independently protected system.

If a key alias embeds a **customer name**, logging that alias leaks PII too. Log classified **inventory IDs** or resource handles rather than raw user-chosen labels.

## 5. Java 17: Safe Audit Logging for KMS Operations

The following **Java 17** example uses `java.util.logging`. It focuses on **typed events and field allowlists**, never passing KMS responses, secret `byte[]` arrays, or exception messages into the logger.

- `Action`, `Outcome`, `Reason`, and `KeyPurpose` are closed enums with known values.
- `requestId` is a server-generated UUID.
- `keyRef` logged is a **logical key purpose**, never raw keys or endpoints.
- `KmsClient` is a placeholder adapter: real deployments use an official SDK and authorized workload identity.
- The code **never logs KMS data key responses**; it records only operation status and clears the temporary DEK array afterward.

This is a **compilable snippet**, not a production monitoring/audit platform: it lacks RBAC, tamper-resistant audit sinks, persistence, retries, and a real KMS adapter.

~~~java
import java.security.SecureRandom;
import java.time.Instant;
import java.util.Arrays;
import java.util.Objects;
import java.util.UUID;
import java.util.logging.Level;
import java.util.logging.Logger;
import javax.crypto.Cipher;
import javax.crypto.spec.GCMParameterSpec;
import javax.crypto.spec.SecretKeySpec;

public final class SafeKmsLoggingExample {
    private static final Logger AUDIT =
            Logger.getLogger("security.key.audit");

    private static final SecureRandom RNG = new SecureRandom();

    enum Action { GENERATE_DATA_KEY, ENCRYPT_RECORD, DECRYPT_RECORD, SIGN }
    enum Outcome { SUCCESS, DENIED, FAILED }
    enum Reason { OK, POLICY_DENIED, KMS_UNAVAILABLE,
                  INVALID_RESPONSE, CRYPTO_OPERATION_FAILED }
    enum KeyPurpose { BILLING_DATA_ENCRYPTION, PAYMENT_EVENT_SIGNING }

    // All fields are controlled values or approved references.
    // Never add raw keys, plaintext, wrapped keys, or exceptions here.
    record AuditEvent(
            Instant at, UUID requestId,
            Action action, Outcome outcome,
            Reason reason, KeyPurpose keyPurpose) {}

    // Provider API integrated elsewhere; never pass key bytes
    // to loggers. IAM/workload identity must be enforced at KMS.
    interface KmsClient {
        DataKey generateDataKey() throws Exception;
    }

    // CONTAINS SECRET: never log/toString/serialize this object.
    record DataKey(byte[] plaintextDek, byte[] wrappedDek) {}

    // Adapter throws this only when the real provider denies access.
    static final class KmsAccessDeniedException extends Exception {}
    static final class InvalidKmsResponseException extends Exception {}

    record EncryptedPayload(
            byte[] nonce, byte[] ciphertextWithTag, byte[] wrappedDek) {}

    static void log(AuditEvent event) {
        Objects.requireNonNull(event);
        // Type-enforced allowlist. Never pass a secret-holding DTO.
        // Enum/UUID/Instant fields never come from arbitrary request bodies.
        String line = "event=KEY_OPERATION"
                + " timestamp=" + event.at()
                + " requestId=" + event.requestId()
                + " action=" + event.action()
                + " outcome=" + event.outcome()
                + " reason=" + event.reason()
                + " keyPurpose=" + event.keyPurpose();
        AUDIT.log(Level.INFO, line);
    }

    static void audit(UUID requestId, Action action,
                      Outcome outcome, Reason reason) {
        log(new AuditEvent(
                Instant.now(), requestId, action, outcome,
                reason, KeyPurpose.BILLING_DATA_ENCRYPTION));
    }

    static EncryptedPayload encryptWithKms(
            KmsClient kms, byte[] plaintext, UUID requestId)
            throws Exception {
        Objects.requireNonNull(kms);
        Objects.requireNonNull(plaintext);
        Objects.requireNonNull(requestId);

        DataKey reply = null;
        byte[] dek = null;
        try {
            reply = kms.generateDataKey();
            dek = reply == null ? null : reply.plaintextDek();
            if (dek == null || dek.length != 32
                    || reply.wrappedDek() == null
                    || reply.wrappedDek().length == 0) {
                throw new InvalidKmsResponseException();
            }
            // Never log reply, dek, plaintext, or wrapped DEK.
            audit(requestId, Action.GENERATE_DATA_KEY,
                    Outcome.SUCCESS, Reason.OK);

            byte[] nonce = new byte[12];
            RNG.nextBytes(nonce);
            Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");
            cipher.init(Cipher.ENCRYPT_MODE,
                    new SecretKeySpec(dek, "AES"),
                    new GCMParameterSpec(128, nonce));
            byte[] ciphertextWithTag = cipher.doFinal(plaintext);
            audit(requestId, Action.ENCRYPT_RECORD,
                    Outcome.SUCCESS, Reason.OK);
            return new EncryptedPayload(
                    nonce, ciphertextWithTag, reply.wrappedDek().clone());
        } catch (InvalidKmsResponseException e) {
            audit(requestId, Action.GENERATE_DATA_KEY,
                    Outcome.FAILED, Reason.INVALID_RESPONSE);
            throw new IllegalStateException(
                    "Invalid KMS response; requestId=" + requestId);
        } catch (KmsAccessDeniedException e) {
            // Never log e.getMessage() or full SDK exceptions.
            audit(requestId, Action.ENCRYPT_RECORD,
                    Outcome.DENIED, Reason.POLICY_DENIED);
            throw new SecurityException(
                    "Key operation denied; requestId=" + requestId);
        } catch (Exception e) {
            // Infrastructure/crypto errors use normalized codes, never
            // passing raw exceptions or KMS responses to loggers.
            audit(requestId, Action.ENCRYPT_RECORD,
                    Outcome.FAILED, Reason.CRYPTO_OPERATION_FAILED);
            throw new IllegalStateException(
                    "Encryption failed; requestId=" + requestId);
        } finally {
            if (dek != null) Arrays.fill(dek, (byte) 0);
        }
    }

    public static void main(String[] args) {
        UUID requestId = UUID.randomUUID();
        // Demo logging typed event without key bytes.
        audit(requestId, Action.GENERATE_DATA_KEY,
                Outcome.DENIED, Reason.POLICY_DENIED);

        // Do not call encryptWithKms without a real KMS SDK/adapter.
        // In production: tenant/object authorization must execute
        // before the app invokes GenerateDataKey.
    }

    private SafeKmsLoggingExample() {}
}
~~~

### 5.1. Interpreting the Example Accurately

1. **Zero sensitive data logged by design:** logger accepts only an `AuditEvent` composed of enums, UUIDs, and timestamps.
2. **Never prints `DataKey` or KMS DTOs:** crucial since `DataKey` carries raw DEK bytes.
3. **Never logs raw `Exception`s:** maps to normalized codes and propagates correlation via request ID.
4. **Keeps raw keys out of audits** even on successful runs.
5. **Zeros `dek` in `finally`:** shortens lifetime in that specific array, **without proving all JVM/provider copies were wiped**.
6. **DEK still enters app RAM** because this models envelope encryption. If policy forbids keys from leaving an HSM, perform operations inside HSM/KMS per provider capability.
7. **KMS policy and business authorization sit outside the logger:** safe logging alone does not stop authorized callers from misusing `Decrypt`/`Sign`.

**Intentional simplifications:** this minimal example **omits AAD/encryption context and full versioning**; production requires adding your encryption format, authorization checks, key reference/provider versioning, atomic persistence of wrapped DEKs and ciphertexts, KMS audit correlation, and negative tests. Never deploy this snippet verbatim as a complete encryption system.

### 5.2. Improving Exception Handling to Avoid Misclassification

Here, the adapter throws `KmsAccessDeniedException` strictly on real provider access denial and `InvalidKmsResponseException` on malformed responses. **Real systems must cleanly separate IAM denials, malformed payloads, KMS timeouts, disabled keys, and invalid GCM tags using explicit SDK/adapter error classes**—never treating every `SecurityException` as `AccessDenied`.

At the same time, **never lose troubleshooting visibility**: sanitized diagnostics can route to a restricted security channel after classification and filtering, or link to provider audits via correlation IDs. Never dump `e.toString()` into general logs.

### 5.3. Why Enum/Allowlist Outperforms Generic Redaction

If a logger accepts arbitrary `Map<String, Object>` and tries replacing keys matching `secret` with `***`, leaks still slip through fields named `dataKey`, `material`, `response`, `payload`, or newly added SDK attributes.

**Type-level allowlists at event creation** let reviewers verify exactly what **can** appear in logs. Pipeline redaction serves as a **secondary defense layer**, never the sole guard.

## 6. Redaction, Masking, and Multi-Layer Controls

Even when prioritizing **never logging secrets**, maintain layered defenses in case dependencies, SDKs, or agents emit unexpected output.

### 6.1. Controls at the Source

- Provide `auditKeyOperation(...)` helpers with **fixed schemas**.
- Never serialize **KMS requests/responses** or `SecretKey`, `PrivateKey`, `KeyPair`, or secret `byte[]` values.
- Disable **HTTP body/wire-level logging** on secret-bearing APIs—even at DEBUG/TRACE levels.
- Never dump raw KMS decryption contexts or plaintext into events.
- Strip raw secrets from `toString()`, debug `equals()` output, exception messages, and test failure output.
- Use **classification annotations/taint tracking** where supported, without relying on annotations alone.
- Restrict environment/config dumps during service startup or error handling.

### 6.2. Controls in the Log Pipeline

- Redact sensitive fields **before network egress** wherever possible.
- Configure log forwarders/collectors to **strip bodies, headers, queries, and environments**.
- Encrypt log transport and storage, and isolate read permissions.
- Restrict exports, downloads, dashboard sharing, and log-storage APIs.
- Set retention per sensitivity; backups, archives, and third-party sinks stay in scope.
- Inspect permitted sample logs and alert on signs of key leaks.

**Regex redaction alone cannot catch every secret shape**: keys vary in encoding, wrap across lines, split into chunks, compress, or embed inside stack traces. Pipeline scrubbing is **defense in depth** only.

### 6.3. Masking Does Not Equal Absolute Safety

Avoid patterns like:

~~~text
key=abcd****************
keyPrefix=abcd1234
keySuffix=...f00d
sha256(secret)=...
base64(secret)=...
hex(secret)=...
~~~

Even prefixes/suffixes shrink search spaces, leak structure, or link objects. **There is no ordinary operational reason to log partial raw KEKs/DEKs/private keys.** To identify keys, log **registry-issued opaque key IDs** and restrict metadata access.

## 7. KMS/HSM and APIs Prone to Log Leakage

### 7.1. `GenerateDataKey` or DEK Unwrapping

KMS APIs may return simultaneously:

- **Plaintext data key** for temporary application use.
- **Encrypted/wrapped data key** for storage alongside ciphertext.
- Metadata such as key ID, algorithm, or context.

**Never log the entire response** just to verify the API works. Logging `operation=GenerateDataKey`, logical key purpose, outcome, request ID, and timestamp suffices in nearly all cases.

To check DEK length, log the **validation result** (`KEY_LENGTH_VALID` / `INVALID_KEY_LENGTH`), not key bytes.

### 7.2. `ImportKeyMaterial`, BYOK, and Secure Backups

With **BYOK** or key imports, requests/responses involve:

- Wrapped key material.
- Wrapping public keys and import parameters.
- Import tokens or credentials.
- HSM recovery data, backup blobs, or attestations.

Not all carry identical secrecy, **yet never log raw blobs or tokens without classification and approval**. Never export private keys or KEKs from an HSM just to debug import failures.

Audit events should record **import request ID, target key ref, actor, policy/approval, and outcome**; key-wrapping payloads travel strictly through provider-defined secure channels.

### 7.3. `Sign` and `Verify`

A KMS/HSM can execute **`Sign`** without ever exporting private keys. Still:

- Never log **private key bytes** or signing seeds.
- Avoid logging **signed messages** if they hold PII, tokens, or sensitive transaction data.
- Log **artifact digests/references, release IDs, signer key IDs, workflow IDs, and statuses** per policy; evaluate digests of low-entropy sensitive inputs too.
- Never log full JWT access tokens—tokens act as **bearer credentials**.
- At verifiers, record **signature verification and issuer/audience/permission checks** rather than full private payloads.

**Non-exportable HSM keys do not remove `Sign` abuse risk.** If KMS logs say only `Sign=SUCCESS` without workflow and authorized actor bindings, investigating invalid business signatures becomes difficult.

### 7.4. Encryption Context and Automatic Provider Logging

Many KMS services copy **encryption context** into audit logs or observability metadata. Never place **passwords, raw DEKs, API tokens, invoice contents, card numbers, or unnecessary personal data** into context.

AAD and encryption context serve **context binding**, not secret transport. Include only fields needed and safe under provider logging policies.

## 8. Role of Application Authorization and Tenant Isolation

An application that never logs keys can still **misuse keys**. Combine:

~~~mermaid
flowchart TD
    REQUEST["User / workload request"] --> AUTHN["Authenticate identity"]
    AUTHN --> AUTHZ["Tenant/object and purpose authorization"]
    AUTHZ --> POLICY["Select approved key reference"]
    POLICY --> KMS["KMS/HSM checks IAM and key state"]
    KMS --> CRYPTO["Protocol-compliant AEAD Decrypt / Sign"]
    AUTHZ --> EVENT["Audit allowlist: actorRef, keyRef, operation, outcome"]
    KMS --> EVENT
    CRYPTO --> RESULT["Return authorized result"]
    EVENT --> LOGSTORE["Protected audit store"]
~~~

### 8.1. Why Logging Key IDs Alone Cannot Support Investigations

Suppose KMS grants Billing Service `Decrypt` on a shared KEK. Logs show `Decrypt=SUCCESS, keyId=billing-kek`, without revealing **whether the API caller was truly permitted to read Tenant A's invoice**.

Correlate **application authorization audits** with **KMS audits**. Yet respect **data classification**: never print full invoice records just for investigation convenience.

### 8.2. Never Take Audit Metadata from Unverified User Input

If callers freely pass `keyId`, `tenant`, `reasonCode`, or `actor`, logs suffer:

- **Log injection:** injecting newlines or control characters to forge log entries.
- **Misattribution:** impersonating another principal.
- **High-cardinality abuse:** spawning millions of metric labels/tags.
- **Metadata leakage:** smuggling secrets/PII into logged fields.

Derive **actors from verified session/workload identities**, key references from trusted registries/configs, and event types from closed enums. Validate formats/lengths and normalize any string fields before logging.

## 9. Never Logging Keys Across the Full Lifecycle

| Stage | Common Logging Trap | Safe Logging Practice |
| --- | --- | --- |
| **Generate** | Printing key bytes, seeds, entropy states, KMS responses. | Key ref, algorithm, purpose, actor, outcome, creation event ID. |
| **Register/Provision** | Logging import requests holding private keys or credentials. | Registration ID, key type, ownerRef, provenance check outcome. |
| **Store** | Dumping keystores, secret-manager values, backup key blobs. | Scoped storage reference, custody state, policy ID. |
| **Use** | Logging plaintext DEKs, plaintext data, signed payloads, raw MAC secrets. | Operation, key ref, outcome, request ID, policy decision. |
| **Rotate** | Printing old and new keys to compare bytes. | Old/new **key IDs/versions**, predecessor link, approval, outcome. |
| **Retire/Revoke** | Logging tokens/private material during incident debugging. | Affected key refs, trust decision, reason code, timestamp. |
| **Backup/DR** | Logging HSM backup blobs, escrow shares, recovery credentials. | Backup reference, restore test status, approvers, key-version coverage. |
| **Destroy** | Exporting key one last time to "prove deletion." | Destruction event, evidence reference, verified dependencies. |

**No lifecycle stage ever requires logging raw secrets to prove success.** Verifying creation or destruction relies on authoritative provider evidence, controlled operational tests, supported attestations, or provider audits—never logged key bytes.

### 9.1. Key IDs, Versions, and Predecessors

A solid inventory tracks:

~~~text
keyFamily = billing-kek
version = v4
predecessor = v3
state = ACTIVE
purpose = WRAP/UNWRAP
ownerRef = billing-security
dependencyIndexRef = billing-dek-catalog
~~~

All of these are **illustrative metadata**, not key material. Audits can log versions/predecessors under approved read permissions, identifying ciphertexts still tied to v3 **without printing raw KEKs**.

## 10. Troubleshooting Without Raw Keys in Logs

A practical question: "Without logging keys, how do we debug KMS failures?"

Separate **observable checks** from secret material.

| Debug Question | Never Log | Safe to Log / Check |
| --- | --- | --- |
| Did KMS return the right DEK type? | Plaintext DEK. | Algorithm, key-size validation status, request ID. |
| Does the workload hold permissions? | Access tokens or credentials. | Principal ref, key ref, action, IAM decision/error code. |
| Was context mismatched? | Raw context holding PII/secrets. | Context schema version, mismatch reason code, filtered object ref. |
| Did AES-GCM fail on tag check? | DEK, plaintext, entire ciphertext. | Authentication failure, record ID, format version, request ID. |
| Is the key disabled? | Raw keys or backup material. | Key ID, KMS lifecycle state, verified timestamp. |
| Is rotation out of sync? | Old/new key bytes. | Old/new key versions, consumer readiness, alias history. |
| Was the signing key misused? | Private key or full sensitive messages. | Signer key ref, workflow, approved artifact reference/digest. |
| Did restore fail? | HSM recovery shares or raw KEKs. | Backup ID, restore phase, key-version coverage, error code. |

### 10.1. Correlation IDs Are Not Secrets

A **random request ID free of user data** links layers:

~~~text
Billing app audit:
  requestId=R, operation=DECRYPT_INVOICE, tenantRef=T, outcome=DENIED

KMS provider audit:
  requestId=R or providerRequestId=P, keyRef=K, action=Decrypt, outcome=DENIED

Incident timeline:
  R -> P -> policyVersion -> deployment/change request
~~~

**Correlation IDs work only when generated and propagated consistently**; some providers assign their own request IDs, so store **safe mappings** rather than assuming KMS reuses application request IDs.

### 10.2. Dedicated Tests and Test Logs

When debugging crypto bugs, build **test vectors with synthetic test keys having zero production value**, logging test diagnostics strictly inside isolated test environments per policy. **Never copy production keys into tests** to reproduce failures.

To prove invalid-tag handling, run negative tests flipping bytes in dummy ciphertext/AAD and confirming the API rejects them. Never turn production logs into dumps capable of reconstructing secrets.

## 11. Governing Permissions and Lifecycles of Logs Themselves

Logs need more than **sensitive-field filtering**; the logging infrastructure itself must be secured.

### 11.1. Least Privilege and Separation of Duties

| Role | Typically Suitable Access | Should Not Have by Default |
| --- | --- | --- |
| **Developer** | Read sanitized logs for permitted apps/environments. | Bulk export of all prod KMS audits or raw secret views. |
| **SRE/on-call** | Analyze errors/metrics; access incident-scoped events. | Alter/delete historical audits or obtain key material. |
| **Security incident responder** | Query audits, correlate KMS and apps per incident. | Invoke `Decrypt`/`Sign` outside runbooks. |
| **KMS administrator** | Manage key policies/operations in scope. | Delete logs proving their own actions. |
| **Auditor** | Read protected sanitized evidence and full history. | Access plaintext data or recovery shares. |
| **Support/third party** | Minimal operational info per contract. | Raw keys, credentials, PII, or full key inventories. |

**To investigate KMS admin abuse, audit logs must sit beyond that admin's ability to alter or delete** under supported architecture. Use write-once/immutable retention or export to an independently governed store alongside data protection and retention controls.

### 11.2. Retention, Exports, and Backups

- Define retention windows across app logs, KMS audits, traces, SIEMs, and export/backup copies.
- Restrict who can take **snapshots, exports, or share dashboards**.
- Once a log is flagged as containing a secret, trace **every copy** across ingestion paths and retention.
- Never merely tweak logger permissions in the app: older logs already replicated.
- Erasure/redaction plans must balance **forensic evidence, legal holds, compliance, and secret containment** under approved procedures.

**Never "resolve a leak" by wiping entire audit trails** prior to preserving needed evidence under security/incident-commander approval. Proper handling simultaneously restricts secret exposure and preserves legally/operationally valid evidence.

### 11.3. Metadata Remains Sensitive

Even free of raw keys, logs expose **key names, IAM principals, trust relationships, backup paths, tenant references, and rotation schedules**—an attacker roadmap. Apply **RBAC/ABAC, query limits, log-access auditing, encryption at rest/in transit, and export controls**.

## 12. If Keys Are Found Logged: Response Workflow

Once key material may have entered logs, **never merely patch code and close the ticket**. Treat it as a potential secret exposure requiring assessment.

~~~mermaid
flowchart TD
    DETECT["Logged secret detected"] --> STOP["Stop new copies and restrict access"]
    STOP --> CLASSIFY["Classify DEK/KEK/private key/token and validity"]
    CLASSIFY --> SCOPE["Identify key IDs, versions, log pipelines, retention"]
    SCOPE --> CONTAIN["Isolate credentials/key usage per incident decision"]
    CONTAIN --> ROTATE["Rotate/revoke and assess impacted data/signatures"]
    ROTATE --> CLEAN["Handle log copies, backups, and evidence per policy"]
    CLEAN --> VERIFY["Reconcile KMS audits, inventory, consumers, negative tests"]
    VERIFY --> REVIEW["Postmortem, fix logging/SDK/collectors"]
~~~

### 12.1. Step 1 – Stop the Leak and Preserve Evidence

1. Disable or fix the leaking logger; **never log the secret again to confirm**.
2. Immediately restrict read/export access on logs holding the secret.
3. Scope timestamps, apps, environments, and all pipelines/collectors/replicas.
4. Preserve sanitized or protected evidence per incident workflow; never paste raw keys into tickets, chats, or emails.
5. Distinguish **real exposed secrets** from harmless key IDs, public keys, or dummy vectors to gauge true severity.

### 12.2. Step 2 – Analyze Key Type and Consequences

| Logged Data | Risk and Primary Action |
| --- | --- |
| **Plaintext DEK** | Identify related ciphertexts/datasets and who accessed logs; replace DEK and re-encrypt as needed. |
| **Plaintext KEK** | Identify wrapped DEKs and blast radius; evaluate rotating KEK, rewrapping, potential DEK exposure, and re-encryption. |
| **Private signing key** | Stop signing with old key, generate new key, update verifier trust, audit signatures in exposure window. |
| **HMAC/PSK secret** | Rotate and update sharing parties, tighten old-key acceptance windows, check for forgery. |
| **Seed or recovery secret** | Evaluate every derivable key; coordinate with recovery/backup policies. |
| **KMS token/credential** | Revoke token/identity, inspect KMS audits for abused `Sign`/`Decrypt`/`Unwrap`. |
| **Wrapped DEK/ciphertext** | Classify data and decrypt paths; evaluate metadata/PII leakage and blob sensitivity. |
| **Non-secret key ID/public key** | Not a key-material compromise by itself; assess metadata leakage/trust integrity per policy. |

**Important:** **Rewrapping the same DEK under a new KEK does not protect old ciphertexts if the DEK itself leaked.** If a private signing key leaked, deleting logs or destroying the key does not erase forged signatures already issued.

### 12.3. Step 3 – Address Historical Logs and Backups

- Trace ingestion paths from applications to agents, SIEM/APM, archives, dashboards, and exports.
- Identify all users/roles and third parties who could access those logs.
- Restrict permissions and handle copies per retention and legal/security approvals.
- Never claim secrets are completely erased while uncontrolled copies remain.
- Update key inventory, incident timelines, and lifecycle/rotation audits.
- Verify the **exposed key is no longer used for unauthorized new operations**.

**Rotating keys usually matters more than scrubbing Git/log traces.** Already-downloaded copies cannot be remotely recalled; assume this in incident scoping and key rollover plans.

### 12.4. Step 4 – Prevent Recurrence

- Add **unit/contract tests** guaranteeing loggers never accept secret DTOs.
- Disable hazardous KMS SDK HTTP wire/body logging.
- Enforce allowlist events plus secondary redaction.
- Audit environments for DEBUG/TRACE flags or startup config dumps.
- Train code reviewers: **never log objects holding key material**, even if `toString()` looks harmless today.
- Monitor secret-leak alerts from scanners or approved DLP without multiplying secret copies.

## 13. Testing: Proving Key Material Never Enters Logs

Proper tests never touch production keys. They inject **synthetic sentinel secrets** or controlled dummy data to detect unintended logging paths.

### 13.1. Test Cases

| Test | Expected Result |
| --- | --- |
| Successful `GenerateDataKey` log | Contains action/outcome/request ID, **zero raw DEKs**. |
| KMS returns error with sensitive payload | Mapped to reason code without leaking raw exception text. |
| Invalid GCM tag | Logs `INVALID_TAG` or normalized reason code, never full plaintext/ciphertext. |
| JSON-serializing `KmsResponse` in log helpers | Blocked or structurally impossible via safe logger API. |
| DEBUG/TRACE HTTP clients | Body/header logging disabled for KMS/secret managers. |
| Request with tenant containing newlines/control chars | Prevents log injection; fields rejected/normalized. |
| User unauthorized for Tenant B requests `Decrypt` | App authorization rejects before KMS; sanitized audit logged. |
| Rotate DEK/KEK | Logs old/new **key refs/versions**, never bytes of either key. |
| HSM backup/restore | Logs status and `evidenceRef`, never backup blobs/recovery shares. |
| Production crashes/exceptions | Secrets absent from error pages, APMs, and log collectors. |
| Failing CI/CD tests | Never echo `.env`, keystore passwords, private keys, or access tokens. |
| Log exports for support | Contain only approved fields under proper permissions and retention. |

### 13.2. Sound Testing Mindset

Enforce that audit events accept only **enums/UUIDs/opaque refs**, and capture test logs to confirm sentinel secrets never appear.

Still, **"no secret found" does not prove every leak vector is closed**: secrets can be re-encoded, split, compressed, or shipped to APMs/crash dumps instead of logs. Combine **code reviews, agent/SDK config audits, data-flow analysis, threat modeling, and integration tests**.

**Never feed production keys into tests merely to verify redaction.**

## 14. Practical Scenario: Billing, Payment, and Ledger

A platform runs:

- **Billing Service:** AES-GCM with KMS-issued temporary DEKs and KEKs in KMS/HSM.
- **Payment Service:** protected Ed25519 private key to sign events.
- **Ledger Service:** public keys from trusted registry/JWKS/PKI to verify signatures and enforce anti-replay.

### 14.1. Billing Service Incident

A developer adds:

~~~text
DEBUG kms.generateDataKey response={
  plaintextDek: "<secret-bytes>",
  wrappedDek: "<encrypted-key-blob>",
  keyRef: "billing-kek",
  context: {tenant: "...", invoiceId: "..."}
}
~~~

This is an **illustrative flaw** with no real secret. KMS granted `GenerateDataKey` strictly to Billing, yet the DEK landed in logs readable by a much wider audience.

**Remediation:** turn off response logging, lock down log permissions, scope affected DEKs/ciphertexts/backups, replace needed key material, re-encrypt if DEKs leaked on confidential data, and add tests for the new logging helper.

**Never conclude rotating the KEK alone suffices**, since the plaintext DEK itself appeared in logs.

### 14.2. Payment Service Incident

A debug exception embedded `privateKey.getEncoded()` encoded as Base64 inside a stack trace. If exportable, **log readers obtain the signing material**. Even if non-exportable, other errors can leak data and **KMS `Sign` permissions still require monitoring**.

**Remediation:** contain and revoke credentials/keys per incident decision, issue S2, update Ledger trust, audit historical signatures, and refactor logging helpers so they never accept `PrivateKey` or raw `KmsSignResponse`.

### 14.3. Ledger Service Incident

Ledger logs full JWT/event bodies whenever `Verify` fails. Even though public keys are non-secret, **tokens or payloads may hold bearer credentials, financial records, and personal data**.

**Remediation:** log `signatureVerification=FAILED`, `issuerRef`, `eventRef`, classified key ID, and reason code—never full tokens/messages. Beyond `Verify`, Ledger must enforce **issuer, audience, authorization, and replay/idempotency**.

### 14.4. Linking to Key Inventory and Lifecycle

When secrets surface in logs, **key inventory** must answer:

1. Which key ID/version matches the exposed material?
2. Was the key used for **`ENCRYPT`/`DECRYPT`, `WRAP`/`UNWRAP`, `SIGN`/`VERIFY`, or `MAC`**?
3. Which ciphertexts, wrapped DEKs, signed events, or backups depend on it?
4. Which owner, service, and tenant hold responsibility?
5. Is the key **`ACTIVE`, `RETIRED`, `DISABLED`, `REVOKED`, or `PENDING_DELETION`**?
6. Can a successor roll out and consumer trust update cleanly?
7. Are copies in logs/archives restricted or cleaned up per severity?

This shows why a lesson on **logging** ties directly into **key storage, rotation, revocation, destruction, and auditing**: logs can silently undo the storage boundaries KMS/HSMs were built to enforce.

## 15. Common Mistakes

| Mistake | Consequence | Prevention |
| --- | --- | --- |
| Logging `plaintextDek` to debug AES | Data-decrypting key exposed to broad log readers. | Log key ref/operation/outcome, never raw DEKs. |
| Logging full `GenerateDataKeyResponse` | May hold raw DEK alongside metadata. | Typed allowlist events; never serialize SDK responses. |
| Logging private signing keys or PKCS#8 PEMs | Log readers can forge signatures. | KMS/HSM custody and key-ID-scoped `Sign` audits. |
| Logging HMAC keys/PSKs or hashes of secrets | Leaks secrets or enables correlation/guessing. | Log key version/opaque ID, never secret bytes/fingerprints. |
| Thinking Base64/hex makes a secret safe to log | Trivially reversible encodings. | Log neither raw nor encoded forms. |
| Relying solely on collector regex redaction | Misses new formats, encodings, or SDK outputs. | Prevent at source with allowlists, then defense in depth. |
| Logging exceptions with request bodies and headers | Secrets/tokens surface in stack traces. | Normalized reason codes, correlation IDs, restricted diagnostics. |
| Enabling SDK HTTP wire logging in production | Leaks key imports, credentials, data-key responses. | Disable body/header logging on secret paths. |
| Putting key material into trace spans/metric labels | Spreads secrets into APMs/metrics with broader access. | Log only classified metadata, never arbitrary attributes. |
| Assuming wrapped DEKs are always harmless to log | Multiplies key-ciphertext copies and leaks metadata. | Persist wrapped DEKs only in designated data stores. |
| Logging full encryption contexts containing PII | Leaks tenant/object/customer info. | Minimal context schemas free of secrets/sensitive PII. |
| Printing raw KMS key IDs onto public dashboards | Exposes resource topology or tenant names. | Use opaque references and protect metadata access. |
| Letting KMS admins delete their own audit logs | Conceals privilege abuse. | Separate privileges and protect audit integrity/retention. |
| Deleting only local container logs after DEK leak | Copies remain in SIEM/APM/archives. | Full-pipeline incident response and key rotation. |
| Rotating only KEK after raw DEK logged | Old ciphertexts remain decryptable. | Replace DEKs and re-encrypt within affected scope. |
| Destroying keys before checking backups/dependencies | Causes unrecoverable data loss. | Key inventory, retention checks, restore drills, approvals. |
| Logging production test keys in CI | Secrets leak into job logs/artifacts. | Dedicated test keys and strict no-echo rules. |
| Logging nothing at all "for maximum safety" | Blind during incident investigations. | Structured security events free of secrets. |
| Assuming zeroing one byte array suffices | JVM/SDK may retain other copies. | Minimize exposure, never log, cut lifetimes, review runtime. |

## 16. Implementation Checklist and Self-Check Questions

### 16.1. Checklist for Developers, SREs, and Security

1. Do logging helpers enforce an **allowlist schema** restricted to approved operational fields?
2. Do all **`GenerateDataKey`, `Decrypt`, `Unwrap`, `Sign`, and `ImportKeyMaterial`** paths avoid printing full requests/responses?
3. Are `toString()`, JSON serialization, and exception/log formatters guaranteed free of raw secrets?
4. Are HTTP wire logs, DEBUG/TRACE levels, and APM body/header captures configured safely?
5. Are **DEKs, KEKs, private keys, seeds, MAC keys, PSKs, tokens, and recovery material** blocked from standard logging paths?
6. Are key IDs, versions, `tenantRef`, `actorRef`, and encryption contexts classified and access-restricted?
7. Do **workload identities** and IAM govern KMS access without printing credentials?
8. Does the app enforce **tenant/object authorization before calling KMS**?
9. Does encryption use **proper AEAD nonces/tags/AAD**, logging failures only as safe reason codes?
10. Are **wrapped DEKs** distinguished from **plaintext DEKs**, avoiding unnecessary blob logging?
11. Do correlation IDs connect **application authorization audits** with **KMS provider audits**?
12. Do log collectors, SIEMs, APMs, dashboards, and exports enforce proper ACLs, encryption, retention, and access audits?
13. Can incident workflows trace secret copies across log pipelines and backups?
14. When a DEK leaks, is there a plan to **replace DEKs/re-encrypt** rather than only rotating KEKs?
15. When a signing private key leaks, is there a plan for **revocation/trust updates, signature audits, and rotation**?
16. Before destruction/crypto-shredding, does inventory cover **key copies in logs, archives, and recovery paths**?
17. Do negative tests verify logs contain zero sentinel secrets, even when KMS throws errors?
18. Is an owner assigned to govern logging policy, agent/SDK configs, and secret-leak alerts?

### 16.2. Self-Check Questions

1. Why can a DEK living in app RAM for milliseconds become a long-term risk if logged?
2. How do **key IDs** and **raw KEKs/DEKs** differ in sensitivity?
3. Under what conditions can a public-key fingerprint be logged? Why avoid hashing raw symmetric keys for logs?
4. Does **`Base64(secret)`** protect a secret from log readers?
5. Why should full `GenerateDataKeyResponse` or `ImportKeyMaterialRequest` objects never be logged?
6. Without logging private keys, which metadata helps developers debug `Sign` failures?
7. Why can `logger.error("failed", exception)` be dangerous around KMS calls?
8. How does a logging allowlist differ from collector regex redaction?
9. Why can encryption context/AAD be **non-secret** yet still unsuitable to log verbatim?
10. Does a non-exportable KMS key protect a plaintext DEK that the application logged?
11. After a raw DEK appears in logs, does rotating only the KEK restore security to older ciphertexts?
12. Why is deleting logs inside one container insufficient once SIEM/APM ingested the secret?
13. What must systems audit when key material is strictly kept out of logs?
14. Does a valid signature `Verify` event prove the signer was authorized and the event wasn't replayed?
15. Which inventory metadata is needed to scope impact when a key leaks via logs?
16. Why must audit logs remain beyond the edit/delete reach of KMS administrators?
17. How can tests use dummy secrets without copying production keys into CI?
18. Why can log retention defeat **crypto-shredding** claims if logs contain raw keys?

**Key takeaway:** **Never logging keys** is not merely removing a few `println` statements—it is **engineering the entire observability pipeline to never ingest cryptographic secrets**. Systems still need **clear audit trails of who used which key, which operation ran, the outcome, and under which policy**, without raw DEKs, KEKs, private keys, seeds, tokens, or recovery material. Pairing **event allowlists, KMS/HSM custody, IAM least privilege, data authorization, metadata classification, log/tracing/CI controls, rotation, incident response, and key inventory** protects keys end-to-end while preserving strong forensic evidence.
