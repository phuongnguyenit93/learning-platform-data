# Encrypting Stored Data and Securing Connections to the Repository

> **Chapter:** Data Security  
> **Scope:** Spring AI Memory Advisors — protecting `ChatMemory`/`ChatMemoryRepository` history when persisted to a database, transmitted over the network, and reloaded into `ChatClient` by a Memory Advisor. This lesson also covers `VectorStore`, media, key management, multi-tenancy, retention, consistency, and cost.  
> **Audience:** Java/Spring Boot developers who already know how to configure `ChatClient` and want to deploy conversation memory into environments with confidential data.

## Learning Objectives

An internal chatbot might remember that "team A's payment service uses Redis" or store questions containing customer information. If the application uses a persistent `ChatMemoryRepository`, those messages can live inside a JDBC/NoSQL store, backups, replicas, and operational logs. If the connection from the application to the repository does not verify certificates, an attacker on the network can attempt to impersonate the server. If the disk is encrypted yet database credentials are leaked, anyone authorized to query can still read plaintext after the database decrypts it.

The goal is not merely flipping an `ssl=true` flag, but determining **which data must be protected, against which adversaries, with which control layers, and how to verify them**.

After this lesson, you will be able to:

1. Distinguish **in-transit**, **at-rest**, and **application/field-level** encryption, understanding the limits of each layer.
2. Configure and test TLS connections that verify both **CA and hostname** for repositories, rather than merely "enabling TLS."
3. Understand the roles of encryption keys, `keyId`, AES-GCM, nonces, AAD, and KMS/secret managers.
4. Sketch a repository adapter that encrypts payloads prior to storage while honoring the `ChatMemoryRepository` contract.
5. Handle key rotation, backup restores, TTL/retention, deletion, and data outside the repository such as media and vector embeddings.
6. Design ACLs and tenant boundaries so encryption never becomes the sole line of defense.
7. Write tests distinguishing certificate errors, ciphertext tampering, conversation mismatches, missing keys, retries, restarts, and deletion requests.

**Core principle:** encryption protects **confidentiality** and, when using proper authenticated encryption, **integrity** of the encrypted data. It does not grant access rights on its own, ensure business validity of data, eliminate prompt injection, or give `ChatMemoryRepository` cross-model/provider transactions.

## 1. Identify Data and Attack Surfaces Before Choosing Algorithms

A call using a Memory Advisor can create or traverse multiple types of data:

```mermaid
flowchart LR
    U["User / Browser"] -->|HTTPS| A["Spring Boot API"]
    A --> C["ChatClient + Memory Advisor"]
    C --> M["ChatMemory"]
    M --> R["ChatMemoryRepository adapter"]
    R -->|TLS/mTLS| DB[("Database / NoSQL")]
    C -->|TLS| LLM["Model Provider"]
    C -->|TLS + metadata filter| V[("VectorStore")]
    A -->|TLS| O[("Object Storage: media")]
    DB --> B[("Backup / replicas")]
    V --> BV[("Vector snapshots")]
    O --> BO[("Object version / backup")]
```

| Source | Data it may contain | Typical risk |
| --- | --- | --- |
| `ChatMemoryRepository` | User/assistant text, message types, metadata, and certain references | Unauthorized reads if DB, backups, or credentials leak |
| In-RAM `ChatMemory` | Messages currently serving requests | Heap dumps, crash dumps, diagnostic logs |
| `ChatClient` and Advisor context | Prompt, `conversationId`, history, tool data | Logs/tracing accidentally recording plaintext |
| `VectorStore` | Embeddings, source text, metadata, and IDs | Cross-tenant retrieval, copying sensitive text |
| Object storage | Images, audio, uploaded documents | Public URLs, overly broad access tokens, backups |
| Transcript/audit stores | Full history or tool events | Out-of-sync retention, overly broad read access |
| External LLM/provider | Data sent to generate responses | Data-handling/storage location policies differing from internal DB |

**Note:** not every `MessageChatMemoryAdvisor` deployment stores all message types, tool results, or media bytes in the repository. You must observe the **actual** data flowing through `ChatMemory`, serializers, vector stores, media stores, and telemetry. A "memory encryption" policy alone cannot cover stores outside its scope.

### 1.1. Brief Threat Model Table

| Threat | Required layer | Which encryption is **insufficient**? |
| --- | --- | --- |
| Eavesdropping on app–DB network | TLS with server identity verification | TDE only protects disks, not the network |
| Spoofing DB endpoint | TLS checking CA + hostname; mTLS if needed | "TLS with trust-all certificates" |
| Lost snapshot/disk/backup | At-rest encryption, key management, and backup access control | HTTPS at the application layer alone |
| DB account compromised for reads | DB least privilege + consider field-level/app encryption | TDE does not stop DB from returning plaintext to authorized SQL users |
| Swapping ciphertext between two conversations | AEAD + AAD binding tenant/conversation/schema | Unauthenticated encryption or incomplete AAD |
| User B knows A's `conversationId` | Backend ACL + data scoping | AES/TLS does not determine ownership |
| App server compromised | Hardening, least privilege, key access policy, incident detection | App may hold valid decryption permissions |
| Prompt injection from memory/RAG | Separating data from instructions, tool authorization | Encrypting data before/after storage does not make text trustworthy |

Before implementing, classify data (public, internal, confidential, personal data), compliance requirements, and what adversaries can control. Only then decide **whether you need TDE, envelope encryption, mTLS, tenant isolation, or multiple layers combined**.

## 2. Three Encryption Layers: In Transit, At Rest, and Application Level

| Layer | Where it happens | Protects against | Does not protect against on its own |
| --- | --- | --- | --- |
| **TLS in transit** | Connections app ↔ DB/repository, app ↔ vector, app ↔ provider | Network eavesdropping/tampering; server spoofing if properly verified | DB admin or legitimate app process reading plaintext |
| **Storage encryption / TDE** | Disks, volumes, database service, backups per design | Stolen disks, raw snapshots, certain out-of-DB storage access | Valid SQL queries returning plaintext, abused app permissions |
| **Application-level encryption / envelope** | Payload encrypted before handing to repository | Certain DB/backup leaks while app/key store remain uncompromised | App holding the key, decrypted prompts, unencrypted metadata |

These three layers are not mutually exclusive. A high-assurance system may combine **mandatory TLS + disk/backup encryption + authenticated payload encryption + ACLs**.

### 2.1. Why Are Permissions Still Needed Even with TDE Enabled?

When a database performs TDE, data is typically decrypted by the database engine along the normal query path. Any DB user with `SELECT` privilege can read plaintext. Therefore:

- Minimize privileges of the account used by the application.
- Separate read/write accounts from administrative accounts where appropriate.
- Restrict connections via private networks, firewall/network policies, and TLS.
- Audit who can read backups, logs, and snapshots.
- Consider application-level encryption for data that must resist compromised DB read privileges.

### 2.2. TDE Does Not Mean Every Copy Is Automatically Encrypted

A managed database service may encrypt volumes and built-in snapshots, whereas CSV exports, manual SQL dumps, debug logs, queue messages, or temp files may behave differently. Verify **which storage paths fall under the database product's guarantees** and which paths the application manages itself.

## 3. TLS to the Repository: Must Verify Both Certificate and Hostname

**Goal of a TLS client:** verify that the receiving endpoint is truly the trusted server, establish an encrypted channel, and detect tampering in transit.

Enabling encryption **without peer verification** forfeits the core of server authentication. Never use settings like `trustAll=true`, `insecureSkipVerify`, `sslmode=disable`, or a "hostname verifier always returning true" to work around certificate errors in production.

### 3.1. Essential Components to Understand

| Component | Role |
| --- | --- |
| **Server certificate** | Attests endpoint identity, carrying matching hostnames and public key |
| **CA / trust store** | List of CAs the application accepts for the repository |
| **Hostname verification** | Matches the connected hostname against certificate SANs; blocks valid-CA certs from wrong hosts |
| **Client certificate** (mTLS) | Repository additionally requires authenticating the app's identity via certificate |
| **TLS protocol/cipher suite** | Permitted protocol versions/ciphers per runtime capabilities and policy |
| **Pool/reconnect** | Long-lived connections may need recreating after cert/trust-store rotation |

Connection flow:

```mermaid
sequenceDiagram
    participant App as Spring Boot
    participant DB as Repository Endpoint
    participant CA as Trust material in App

    App->>DB: TLS ClientHello, SNI host db.internal.example
    DB-->>App: Server certificate chain
    App->>CA: Verify CA + expiration + hostname + policy
    alt Certificate valid
        App->>DB: Complete TLS handshake
        App->>DB: Authenticate DB user / mTLS if configured
        DB-->>App: Allow queries per permissions
    else Verification failure
        App--xDB: Reject connection, never fall back to plaintext
    end
```

**Regarding hostnames:** if the application connects via an IP or alias missing from the certificate's SAN, the proper fix is updating the endpoint/DNS/certificate within your PKI, not disabling hostname verification.

### 3.2. TLS Termination at a Proxy

Having `app → proxy` over TLS does not guarantee `proxy → database` is also encrypted. If a sidecar, connection proxy, or load balancer sits in between, trace **each hop**:

```text
App --(TLS 1)--> Proxy --(TLS 2 or equivalent protected link)--> DB
```

Who holds the proxy's certificates/keys? Who decrypts data on the proxy? Is end-to-end TLS required? Does traffic cross untrusted subnets or hosts? Never read a client log saying "TLS enabled" and assume the entire path is protected.

## 4. Spring Boot + PostgreSQL JDBC Example: verify-full

Illustrative PostgreSQL JDBC configuration:

```yaml
spring:
  datasource:
    url: "jdbc:postgresql://db.internal.example:5432/chat_memory?sslmode=verify-full&sslrootcert=/etc/app/trust/db-ca.pem"
    username: "${DB_USERNAME}"
    password: "${DB_PASSWORD}"
    hikari:
      maximum-pool-size: 10
```

This is a **directional example**, not a real URL or CA. How root certificates and trust stores are supplied depends on your PostgreSQL JDBC driver version, JDK, and deployment environment.

With PostgreSQL JDBC:

- `sslmode=verify-full` requires a secure connection and checks both the certificate chain and hostname per driver behavior.
- `db.internal.example` must match a certificate SAN; the CA must be trusted by the application.
- `sslrootcert` points to CA trust material that the process can read but not arbitrarily modify.
- `DB_PASSWORD` must come from secret injection/a secret manager—never commit password values to Git.
- HikariCP manages pooling, **not** the driver's certificate verification settings.

**Do not** use a configuration like `sslmode=require` and assume it equals `verify-full`: requiring encryption and requiring **server identity verification** are two separate properties that must be tested on the actual driver.

### 4.1. Checking Active TLS on a Connection

With a suitably privileged account, you can inspect PostgreSQL connections:

```sql
SELECT ssl, version, cipher
FROM pg_stat_ssl
WHERE pid = pg_backend_pid();
```

This query inspects TLS on PostgreSQL's **current backend connection**. It **does not by itself prove** the client verified hostname/CA. Run **negative tests**: an endpoint presenting a mismatched hostname or untrusted CA certificate must be rejected.

### 4.2. Commonly Overlooked Connection Issues

| Issue | Impact | Remediation |
| --- | --- | --- |
| Missing Root CA | TLS handshake fails | Provide proper trusted CA; never trust-all |
| Expired certificate | App cannot connect | Rotation and pre-expiration alerting |
| SAN hostname mismatch | Hostname verification fails | Use matching DNS/cert; never skip verification |
| Pool retains old connections | New cert/secret not yet active | Plan pool drain/recreate during rotation |
| Logging JDBC URLs | May leak sensitive parameters | Keep passwords/tokens out of URLs; redact config |
| Outdated driver | TLS defaults, hostname handling may differ | Test exact version and schedule upgrades |
| Infinite handshake retries | Causes connection storms against DB | Bounded backoff, alerting, fail closed |

In database-as-a-service deployments, use the official trust chain and endpoints published by the provider for your environment. Never treat "any CA downloaded from the Internet" as a safe default.

## 5. MongoDB, Redis, Cassandra: TLS Depends on the Actual Adapter

Each `ChatMemoryRepository` backend uses a different driver and TLS mechanism. Below are **configuration principles**, not a promise that identical properties apply across every Spring Boot/Spring AI version.

| Backend | Common TLS connection path | What must be verified |
| --- | --- | --- |
| **MongoDB** | URI with `tls=true` or implicit TLS via `mongodb+srv` per driver | CA, hostname, DB permissions; never enable `tlsAllowInvalidCertificates`/`tlsAllowInvalidHostnames` |
| **Redis** | `rediss://` or SSL/TLS enabled in client (Lettuce/Jedis) | Verify server cert, hostname, ACLs, and credentials; never trust plaintext proxies |
| **Cassandra** | SSL engine/driver trust store and client auth if needed | Per-node/endpoint TLS, trust chain, authentication policy |
| **Neo4j** | Secure driver URI scheme and appropriate trust strategy | Encryption/verification, server identity, routing URIs; never pick "unverified" schemes |
| **PostgreSQL/JDBC** | Driver TLS config via connection string/properties | `verify-full` or equivalent tested mode |

### 5.1. Redis Illustrated by URI

```text
rediss://redis.internal.example:6380
```

This is an **example** TLS address. A URI alone does not prove peer verification: verify Lettuce/Jedis configuration, trust store, and hostname verification behavior in your running version. Managed Redis services may differ in endpoints, ports, and auth requirements.

When using Spring Boot auto-configuration, check the SSL/Redis properties for your **chosen version** and confirm that an invalid certificate causes connection failure. Never disable `peer verification` to "make it run on a test box" and ship that config to production.

### 5.2. MongoDB and Secrets in Connection Strings

Illustrative URI:

```text
mongodb://db.internal.example:27017/chat_memory?tls=true
```

Username/password can be configured separately or via a secret manager depending on client setup. Never log URIs containing real credentials in application logs, startup errors, or Git repositories. With `mongodb+srv`, verify DNS/SRV, CAs, and trust settings on the real driver instead of assuming changing the scheme suffices.

### 5.3. "Private Networks" Do Not Replace TLS

Kubernetes namespaces, VPCs, internal data centers, and service meshes shrink the attack surface, yet they do not prove traffic cannot be observed or endpoints cannot be spoofed. Private networks, network policies, TLS/mTLS, and DB authentication should complement one another.

## 6. Managing Secrets and Connection Identities

A secure TLS connection can still use leaked credentials. Manage all of the following:

- **DB passwords/tokens:** store in a secret manager, workload identity, or platform-protected injection; avoid hardcoding and never commit to Git.
- **mTLS private keys:** restrict access strictly to authorized apps/services; maintain rotation and revocation plans.
- **Trust stores/CAs:** establish issuance, update, and verification mechanisms; prevent untrusted users from modifying them.
- **Encryption keys:** manage separately from ciphertext, preferring KMS/HSM or a dedicated key management service.
- **Service identities:** separate dev/test/prod credentials and isolate tenant privileges where required.

### 6.1. Principle of Least Privilege

An account used by `ChatMemoryRepository` usually needs only read/write/delete access on memory tables/collections within its schema. It does not normally need to:

- Create/drop databases or alter other users' roles.
- Read arbitrary other schemas/accounts.
- Access backups/snapshots directly.
- Hold system admin rights or create unrestricted extensions.
- Query unrelated financial or business tables.

If a multi-tenant app shares DB credentials, backend ACLs and database row-level security/namespaces (where appropriate) must work together. **Relying solely on `conversationId` being hard to guess is not authorization.**

### 6.2. Rotation Must Never Break Recovery

When rotating DB passwords or certificates:

1. Issue new secrets/certs and update corresponding trust stores.
2. Provide an overlap window supporting both valid old and new credentials where needed.
3. Recycle pools/connections when updated credentials must take effect.
4. Monitor handshake failures, auth failures, and latency.
5. Revoke old secrets/certs only after confirming no required dependencies remain.

Test both failover/restarts and incident recovery. A secure setup without a rotation plan leads straight to outages when certificates expire.

## 7. When Should Payloads Be Encrypted Before Repository Storage?

Disk/TDE encryption protects the storage tier, yet an application may require preventing anyone with database `SELECT` privileges from reading chat text directly. In that case, encrypt payloads **inside the `ChatMemoryRepository` adapter**.

```mermaid
flowchart TD
    C["ChatClient + Memory Advisor"] --> M["ChatMemory"]
    M --> R["Custom EncryptedChatMemoryRepository"]
    R --> SERIAL["Serialize List<Message> with schema version"]
    SERIAL --> ENC["AES-GCM: fresh nonce + tenant/conversation AAD"]
    ENC --> STORE[("Storage: keyId + nonce + ciphertext")]
    KMS["KMS / Key Provider"] --> ENC
    STORE --> DEC["Decrypt + verify tag/AAD"]
    KMS --> DEC
    DEC --> PARSE["Deserialize messages preserving type/order"]
    PARSE --> R
```

**Protection boundary:** the database sees encrypted envelopes instead of plaintext. However, Spring AI and `ChatMemory` still need plaintext in-process to assemble prompts; if the app server itself is compromised, repository-layer encryption cannot stop an attacker from reading data the app is authorized to decrypt.

### 7.1. Choose AEAD Over Plain Encryption

Algorithms like **AES-GCM** provide AEAD (Authenticated Encryption with Associated Data): they encrypt plaintext and compute an authentication tag to detect tampering. Avoid unauthenticated encryption, custom-rolled crypto, AES/ECB, or nonce reuse.

Illustrative envelope:

```json
{
  "schemaVersion": 1,
  "keyId": "tenant-a/k2026-11",
  "nonceBase64": "BASE64_OF_RANDOM_12_BYTE_NONCE",
  "ciphertextBase64": "BASE64_CIPHERTEXT_AND_TAG"
}
```

The JSON above is an **application-defined schema**, not an official Spring AI format. `ciphertextBase64` includes the authentication tag per the sample Java encryption API below.

### 7.2. Data That Should Not Be Bound Unsafely into AAD

AAD is authenticated, **not encrypted**. One approach binds:

```text
AAD = encode(
    immutableTenantId,
    immutableConversationId,
    schemaVersion,
    keyId
)
```

This makes moving ciphertext from conversation A to B or tampering with envelope metadata fail tag verification. However, AAD must match byte-for-byte on decryption. Never put user display names, mutable emails, unstable timestamps, or length-ambiguous concatenated strings into AAD.

**Never store secrets in AAD expecting them to be hidden.** AAD is in principle visible wherever envelope/key metadata is stored.

## 8. Java Example: AES-GCM Envelope for Memory Payloads

The sample below is an **encryption codec component**; it accepts `byte[]` from your application's serializer and does not automatically serialize all `Message` subclasses. You need a versioned serializer with dedicated round-trip tests before feeding message data into it.

### 8.1. Application-Provided Key Contract

```java
import javax.crypto.SecretKey;

// Application-defined. Production implementations use KMS/HSM
// or a key provider with access control, caching, and rotation.
record KeyMaterial(String keyId, SecretKey key) {}

interface MemoryKeyProvider {
    KeyMaterial activeKeyForTenant(String trustedTenantId);
    SecretKey resolveForDecryption(String trustedTenantId, String keyId);
}

record EncryptedEnvelope(
    int schemaVersion,
    String keyId,
    String nonceBase64,
    String ciphertextBase64
) {}
```

`trustedTenantId` must originate from server-side registry/authorization, never from client-supplied text. The key provider must never return keys across tenants merely because a caller passes an arbitrary tenant string.

### 8.2. Encryption/Decryption with Java Cryptography Architecture

```java
import java.io.ByteArrayOutputStream;
import java.io.DataOutputStream;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.SecureRandom;
import java.util.Base64;
import javax.crypto.Cipher;
import javax.crypto.SecretKey;
import javax.crypto.spec.GCMParameterSpec;

final class AesGcmMemoryEnvelopeCodec {
    private static final int SCHEMA_VERSION = 1;
    private static final int NONCE_BYTES = 12; // 96-bit GCM nonce
    private static final int TAG_BITS = 128;
    private static final SecureRandom RNG = new SecureRandom();

    private final MemoryKeyProvider keys;

    AesGcmMemoryEnvelopeCodec(MemoryKeyProvider keys) {
        this.keys = keys;
    }

    EncryptedEnvelope encrypt(
            String tenantId, String conversationId, byte[] plaintext)
            throws GeneralSecurityException {

        KeyMaterial active = keys.activeKeyForTenant(tenantId);
        byte[] nonce = new byte[NONCE_BYTES];
        RNG.nextBytes(nonce); // Must be fresh for EVERY encryption with the same key.

        Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");
        cipher.init(Cipher.ENCRYPT_MODE, active.key(),
            new GCMParameterSpec(TAG_BITS, nonce));
        cipher.updateAAD(aad(
            tenantId, conversationId, SCHEMA_VERSION, active.keyId()));

        byte[] encrypted = cipher.doFinal(plaintext);
        return new EncryptedEnvelope(
            SCHEMA_VERSION,
            active.keyId(),
            Base64.getEncoder().encodeToString(nonce),
            Base64.getEncoder().encodeToString(encrypted));
    }

    byte[] decrypt(
            String tenantId, String conversationId,
            EncryptedEnvelope envelope) throws GeneralSecurityException {

        if (envelope.schemaVersion() != SCHEMA_VERSION) {
            throw new GeneralSecurityException(
                "Unsupported envelope schema version");
        }

        byte[] nonce = Base64.getDecoder().decode(
            envelope.nonceBase64());
        if (nonce.length != NONCE_BYTES) {
            throw new GeneralSecurityException("Invalid nonce length");
        }

        SecretKey key = keys.resolveForDecryption(
            tenantId, envelope.keyId());
        Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");
        cipher.init(Cipher.DECRYPT_MODE, key,
            new GCMParameterSpec(TAG_BITS, nonce));
        cipher.updateAAD(aad(
            tenantId, conversationId,
            envelope.schemaVersion(), envelope.keyId()));

        // Wrong key, wrong AAD, wrong nonce/ciphertext/tag => fails.
        return cipher.doFinal(
            Base64.getDecoder().decode(envelope.ciphertextBase64()));
    }

    private static byte[] aad(
            String tenantId, String conversationId,
            int version, String keyId) {
        try {
            ByteArrayOutputStream bytes = new ByteArrayOutputStream();
            DataOutputStream out = new DataOutputStream(bytes);
            writeField(out, tenantId);
            writeField(out, conversationId);
            out.writeInt(version);
            writeField(out, keyId);
            out.flush();
            return bytes.toByteArray();
        } catch (IOException impossibleForMemoryBuffer) {
            throw new IllegalStateException(impossibleForMemoryBuffer);
        }
    }

    private static void writeField(DataOutputStream out, String value)
            throws IOException {
        byte[] utf8 = value.getBytes(StandardCharsets.UTF_8);
        out.writeInt(utf8.length);
        out.write(utf8);
    }
}
```

**Read the limitations carefully:** this sample shows how to use AES-GCM and AAD, not a complete production crypto library. Add envelope size limits prior to Base64 decoding, input/key validation, exception handling policies, buffer zeroization where appropriate, key-access auditing, and JDK/crypto-provider compatibility tests. **Never log `plaintext`, `SecretKey`, `nonce` alongside raw ciphertext, or stack traces containing sensitive data.**

### 8.3. Why Is a Fresh Nonce Mandatory?

In AES-GCM, reusing the same nonce with the **same key** can severely compromise confidentiality and authenticity. Therefore:

- Generate a new nonce on every encryption, even when re-encrypting the **same** payload on retry.
- Never derive nonces from `conversationId`, timestamps, or a fixed constant.
- At very high throughput under a single key, evaluate ciphertext/nonce-collision bounds and rotation policies per cryptographic guidance.
- A `nonce` is not a secret; it can be stored alongside ciphertext.

A retried `saveAll(...)` call produces different ciphertext because of the fresh nonce even for identical plaintext. **Never use ciphertext equality to check whether a logical turn was duplicated**: idempotency requires a data-layer `turnId`/revision.

### 8.4. Authentication Failures Must Fail Closed

If `decrypt(...)` fails tag verification, AAD matching, or key lookup, **never** return `List.of()` as if the conversation had no messages. Raise a monitorable error and refuse to use the history until resolved.

Silently treating "decryption failed" as "empty conversation" makes the model answer without context and risks creating a new snapshot that overwrites recoverable data.

## 9. Wiring the Envelope Codec into ChatMemoryRepository

`ChatMemoryRepository` reads and writes messages by conversation ID. The encryption adapter belongs **below message serialization and above the storage backend**, so `ChatMemory` and Advisors still receive reconstructed `Message` instances with accurate roles, metadata, and order.

### 9.1. Three Application-Defined Contracts

```java
import java.util.List;
import org.springframework.ai.chat.messages.Message;

// Build a codec with explicit schema versioning and round-trip tests across message types.
interface MemoryPayloadSerializer {
    byte[] encode(List<Message> messages);
    List<Message> decode(byte[] bytes);
}

interface EncryptedConversationStore {
    EncryptedEnvelope load(String conversationId); // null if absent
    void replace(String conversationId, EncryptedEnvelope envelope);
    void delete(String conversationId);
    List<String> listIds(); // Only for authorized admin workflows
}

interface TrustedTenantRegistry {
    // True tenant mapping for the conversation, never derived from client input.
    String requireTenantFor(String conversationId);
}
```

`MemoryPayloadSerializer` must faithfully preserve user/assistant/system/tool roles, content, allowed metadata, tool call IDs, media references, and schema versions. If it only supports text, reject unsupported messages rather than silently dropping data.

### 9.2. Adapter Example Implementing the Spring AI Contract

```java
import java.security.GeneralSecurityException;
import java.util.List;
import java.util.Objects;
import org.springframework.ai.chat.memory.ChatMemoryRepository;
import org.springframework.ai.chat.messages.Message;

final class EncryptedChatMemoryRepository implements ChatMemoryRepository {
    private final EncryptedConversationStore store;
    private final TrustedTenantRegistry tenantRegistry;
    private final MemoryPayloadSerializer serializer;
    private final AesGcmMemoryEnvelopeCodec encryption;

    EncryptedChatMemoryRepository(
            EncryptedConversationStore store,
            TrustedTenantRegistry tenantRegistry,
            MemoryPayloadSerializer serializer,
            AesGcmMemoryEnvelopeCodec encryption) {
        this.store = store;
        this.tenantRegistry = tenantRegistry;
        this.serializer = serializer;
        this.encryption = encryption;
    }

    @Override
    public List<Message> findByConversationId(String conversationId) {
        String tenant = tenantRegistry.requireTenantFor(conversationId);
        EncryptedEnvelope envelope = store.load(conversationId);
        if (envelope == null) {
            return List.of();
        }
        try {
            byte[] plaintext = encryption.decrypt(
                tenant, conversationId, envelope);
            return List.copyOf(serializer.decode(plaintext));
        } catch (GeneralSecurityException e) {
            throw new IllegalStateException(
                "Unable to authenticate/decrypt memory", e);
        }
    }

    @Override
    public void saveAll(String conversationId, List<Message> messages) {
        String tenant = tenantRegistry.requireTenantFor(conversationId);
        byte[] plaintext = serializer.encode(
            List.copyOf(Objects.requireNonNull(messages)));
        try {
            EncryptedEnvelope envelope = encryption.encrypt(
                tenant, conversationId, plaintext);
            // Replace the entire snapshot; never append new ciphertext onto history.
            store.replace(conversationId, envelope);
        } catch (GeneralSecurityException e) {
            throw new IllegalStateException(
                "Unable to encrypt memory for storage", e);
        }
    }

    @Override
    public void deleteByConversationId(String conversationId) {
        tenantRegistry.requireTenantFor(conversationId);
        store.delete(conversationId);
    }

    @Override
    public List<String> findConversationIds() {
        // Interface carries no principal: NEVER expose this API
        // directly to end users. Restrict to admin/authorized callers.
        return List.copyOf(store.listIds());
    }
}
```

**Illustration warning:** the code above shows **where encryption/serialization sits** inside a custom repository; it omits transactions, optimistic locking, tombstoned deletions, key-access auditing, zeroization, and production payload limits. The standard `saveAll` contract carries no `expectedRevision`, so concurrent turns in the same conversation still risk lost updates. Never conclude that encryption solved consistency.

### 9.3. Authorization Responsibility Does Not Live in the Repository Interface

`ChatMemoryRepository.findByConversationId(id)` accepts no principal. `tenantRegistry.requireTenantFor(id)` in the example only resolves the conversation's trusted tenant—it **does not** prove the caller has read permission.

Before calling a Memory-Advisor-enabled `ChatClient`, the backend must:

1. Authenticate the user or service principal.
2. Verify ownership/tenant and role on `conversationId`.
3. Verify the conversation is `ACTIVE`, unexpired, and not marked for deletion.
4. Only then pass `ChatMemory.CONVERSATION_ID` to the Advisor.
5. Coordinate status checks on commit to prevent in-flight writes after deletion.

If batch jobs access the repository directly, they too must hold scoped service authorization and operate within the proper namespace. Never treat per-tenant encryption as a substitute for authorization.

## 10. Connecting with MessageWindowChatMemory and MessageChatMemoryAdvisor

Once an encrypted `ChatMemoryRepository` bean exists, the upper layers can stay unchanged:

```java
import org.springframework.ai.chat.client.ChatClient;
import org.springframework.ai.chat.client.advisor.MessageChatMemoryAdvisor;
import org.springframework.ai.chat.memory.ChatMemory;
import org.springframework.ai.chat.memory.ChatMemoryRepository;
import org.springframework.ai.chat.memory.MessageWindowChatMemory;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class SecureMemoryConfig {
    @Bean
    ChatMemory chatMemory(ChatMemoryRepository repository) {
        return MessageWindowChatMemory.builder()
            .chatMemoryRepository(repository)
            .maxMessages(12)
            .build();
    }

    @Bean
    ChatClient chatClient(ChatClient.Builder builder, ChatMemory memory) {
        return builder.defaultAdvisors(
            MessageChatMemoryAdvisor.builder(memory).build()
        ).build();
    }
}
```

In a real project, register `EncryptedChatMemoryRepository`, serializer, store, trusted registry, and key provider as Spring beans, resolving conflicts if another starter auto-configures a default repository. This example assumes Spring AI dependencies matching the packages/APIs above.

### 10.1. Calling with a Verified Conversation ID

```java
import org.springframework.ai.chat.memory.ChatMemory;

// Issued after the backend verified permissions and state.
String conversationId = authorizedConversation.id();

String answer = chatClient.prompt()
    .user("Remind me of the constraint we agreed on earlier.")
    .advisors(a -> a.param(
        ChatMemory.CONVERSATION_ID, conversationId))
    .call()
    .content();
```

In this example, `authorizedConversation` is an application-verified object, not a built-in Spring AI class. The Memory Advisor does not verify ownership merely by accepting `conversationId`.

### 10.2. Properly Encrypted Yet Still Duplicated

An application that manually calls `chatMemory.add(...)` while also letting an Advisor persist the same turn can end up saving two **validly encrypted** copies of the message. Similarly, calling `.messages(chatMemory.get(id))` alongside a Memory Advisor can put two copies of history into the prompt even though ciphertext holds only one snapshot.

Encryption protects data at rest and in transit; it does not deduplicate history, bound tokens, or enforce idempotency. You still need `turnId`, window policies, a single persistence path per turn, and independent prompt/repository tests.

## 11. KMS, DEK/KEK, and Key Lifecycle

Never place static AES keys in source code, container images, the same database next to ciphertext, or a configuration variable readable by every service. Separate key lifecycle from record lifecycle and database read privileges.

### 11.1. Envelope Encryption with DEK and KEK

- **DEK (Data Encryption Key):** encrypts payloads, scoped per tenant or per conversation depending on policy/cost.
- **KEK (Key Encryption Key):** wraps the DEK, typically managed by a KMS/HSM.
- **Wrapped DEK:** the KMS-encrypted DEK; can sit alongside the envelope, while KMS unwrap calls remain tightly access-controlled.
- **Key ID/version:** identifies which key decrypts data after rotation.

```mermaid
flowchart TD
    D["Message payload"] --> ENC["Encrypt with AES-GCM using DEK"]
    ENC --> CT[("Ciphertext + nonce + tag")]
    GEN["Data key generation per policy"] --> DEK["DEK"]
    DEK --> ENC
    KEK["KMS/HSM: KEK"] --> WRAP["Wrap/unwrap DEK"]
    DEK --> WRAP
    WRAP --> W[("Wrapped DEK + keyId")]
    CT --> DB[("Repository")]
    W --> DB
```

The code sample in section 8 used `MemoryKeyProvider` returning pre-loaded keys to keep AEAD clear. In standard envelope encryption, replace the provider with KMS generate/wrap/unwrap workflows, minimizing plaintext DEK exposure in RAM and logs. Never build a "mini KMS" out of an environment variable holding a master key and treat it as equivalent to a dedicated key management service.

### 11.2. Key Granularity

| DEK scoping | Pros | Trade-offs |
| --- | --- | --- |
| One shared DEK for entire app | Few keys and simple | Huge blast radius on key compromise; cannot delete per user via key |
| One DEK per tenant | Narrows blast radius; per-tenant access control | More keys, rotation, and cache complexity |
| One DEK per conversation | Supports per-conversation key deletion/management | High KMS operation volume, metadata, and operational cost |
| One DEK per record | Tighter isolation, natural per-envelope structure | More keys/wrapped keys and operations |

Choose granularity based on threat model, conversation volume, deletion requirements, KMS limits, and budget. There is no single "one DEK strategy fits all."

## 12. Key Rotation and Backward Compatibility

Rotation involves at least two distinct tasks:

1. **Rotate the key for new writes:** from time T onward, `encrypt` uses the new `keyId`.
2. **Re-encrypt old data:** read the envelope with the old key, verify its tag, re-encrypt with the new key, and replace the snapshot safely.

Example workflow:

```text
Phase 1: Key K1 active for writes and reads.
Phase 2: Issue K2; new encryptions use K2, decryption still supports K1/K2.
Phase 3: Background migration of K1 envelopes -> K2 using versioning/CAS.
Phase 4: Verify active records and backups/replicas per policy.
Phase 5: Retire/revoke K1 only when no legitimate decryption need remains.
```

**Never delete K1 immediately upon enabling K2** if older conversations or valid backups still need to be read. Conversely, do not retain K1 indefinitely without an owner, expiration, and retirement plan.

### 12.1. Race Between Rotation and New Chat Turns

If a re-encryption job reads envelope revision 3 while a live chat turn writes snapshot revision 4, the job must not overwrite revision 4 with re-encrypted revision 3 ciphertext.

Solution: have the store enforce compare-and-set on revision/etag, or serialize writes appropriately. Generate a new envelope with a fresh nonce; after committing, verify by reading/decrypting and matching schema. On CAS conflict, re-read the latest revision and retry with bounds—never force-write stale data.

### 12.2. Backups, Restores, and Keys

An encrypted backup is only useful if the restore workflow also has authorized access to the **matching key version**. Test all of these:

- Restoring a pre-rotation snapshot encrypted with K1.
- Restoring a post-rotation snapshot encrypted with K2.
- Recovering when a key is temporarily unavailable.
- When a key was revoked under a deletion policy: backups must not arbitrarily unlock purged data.

Key availability is part of RTO/RPO. Never store plaintext backup keys in the same uncontrolled location as ciphertext just to make "recovery easier."

## 13. Encryption and Querying: Which Metadata Must Stay Outside?

If the entire conversation JSON is encrypted, the database loses the ability to query inside content, roles, or embedded metadata. This is the **confidentiality vs. searchability trade-off**.

### 13.1. Classifying Metadata Needed Outside Ciphertext

| Field | Needed in plaintext for indexing? | Risk mitigation |
| --- | --- | --- |
| Unguessable internal record ID | Usually yes | Never embed emails, phone numbers, or secret text |
| Tenant/namespace routing | Possibly | Restrict access; consider tokenization per threat model |
| `schemaVersion` and `keyId` | Usually needed to decrypt | Keep secrets out of key names |
| `updatedAt/expiresAt` | Useful for retention | Minimal metadata and access control |
| Full user/assistant text | No when app encryption is required | Keep inside ciphertext |
| Tool results/PII in metadata | Depends on sensitivity | Encrypt or omit when unnecessary |
| Text for semantic search | Needs dedicated search design | Separate `VectorStore`, search encryption/design, and ACL |

If exact matching on a sensitive field is required, consider tokenization or keyed HMAC indexes, noting they can leak patterns/frequency; never roll homegrown "searchable encryption" with plain hashes.

### 13.2. Why You Cannot Search Directly Inside Ciphertext

Encrypting the same sentence twice under AES-GCM with different nonces yields completely different ciphertexts. Keyword searches cannot match ciphertext normally. Never try to "fix" this by reusing a fixed nonce to produce deterministic ciphertext: doing so breaks GCM security.

If the app needs RAG/semantic memory, design a **dedicated retrieval path** and audit which text enters embeddings/models, which metadata stays plaintext, which keys/tenants can query, and how deletion works.

## 14. VectorStore, Embeddings, and Media Also Need Protection

One conversation can create copies outside `ChatMemoryRepository`:

```text
conversation C42
  ├── ChatMemoryRepository: encrypted message snapshot
  ├── VectorStore: text chunks, embeddings, metadata/source IDs
  ├── Object Store: images, audio, attachments
  ├── Transcript/Audit Store: business events with separate retention
  ├── Cache/Redis: temporary summaries or history
  └── Logs/Tracing/Backups: potentially unintended copies
```

### 14.1. Embeddings Are Not "Anonymized" Data

Embeddings are numerical representations of input text. Never assume embeddings cannot leak information or are non-sensitive. Many Vector Stores also store the **original text/chunks** to return alongside search hits.

The system should:

- Use TLS and storage encryption per backend capabilities.
- Enforce metadata filters, ACLs, and tenant isolation on every retrieval path.
- Send only authorized data slices to embedding models/providers.
- Record source `conversationId`/owner and deletion lifecycle so nothing is missed.
- Delete both vector documents and stored text when users request conversation deletion per policy.
- Assess risks when vector indexes/backups outlive the primary repository.

### 14.2. Media Needs Its Own Object Lifecycle

If a `UserMessage` carries images or audio, the repository may store only references. Encrypting chat text **does not** encrypt media bytes in object storage. Enable object-store encryption at rest, HTTPS, least-privilege object permissions, and short-lived URLs; avoid long-lived signed URLs in summaries or logs. Media deletion must consider reference counts and object versions/copies if present.

### 14.3. In What Form Are Prompts Sent to the Model?

The model needs readable content to answer. Even when the repository stores ciphertext, the application **decrypts history before building the prompt** and sends relevant content via the model API. Therefore check the model/provider's data-handling policies (especially for sensitive data), provider-side retention settings if any, and external logging/tool paths. Never market "database encryption" as a guarantee that plaintext is never shared with the model.

## 15. Concurrency, Retries, and Deleting Encrypted Data

Encryption does not turn `saveAll(...)` into a full transaction. Example:

```text
T1: reads history snapshot version 7
T2: reads history snapshot version 7

T1: encodes + encrypts snapshot [U1, A1, U2, A2], writes version 8
T2: encodes + encrypts snapshot [U1, A1, U3, A3], writes version 9

Result: U2/A2 can vanish — lost update even though both
ciphertexts are valid and authenticated by AES-GCM.
```

Solutions belong at the consistency layer: per-conversation gates, CAS/versioning, fencing tokens, or `turnId`-indexed event logs. Also handle:

- **Write retries:** a timeout after `store.replace(...)` may happen after DB commit; never append a duplicate.
- **Encryption retries:** fresh nonces produce different ciphertext; ciphertext comparison is not business deduplication.
- **Memory Advisor:** never both add messages manually and let the Advisor write the same turn.
- **Read failures:** wrong key/AAD must never be treated as empty history and overwritten.
- **Delete races:** an in-flight model request may write memory back after `clear(...)`; block writes via `DELETING/DELETED` status or drain in-flight requests.

### 15.1. Is Crypto-Shredding "Permanent Deletion"?

If a DEK is **exclusively dedicated** to a conversation and every copy of the data is protected solely by that DEK, destroying the ability to decrypt the DEK can support **crypto-shredding**. Proceed with great care:

- If a DEK is shared across conversations, destroying it destroys other users' data.
- If plaintext DEKs, unwrappable wrapped DEKs, caches, exports, or backups still exist, data may still be decryptable.
- If plaintext remains in logs, media, transcripts, vectors, or elsewhere, destroying the repository key does not delete those copies.
- Deletion and retention regulations may require **physical/logical deletion**, backup expiration windows, or other auditable proof.

Never promise "all data deleted solely by deleting the key" without a documented threat model, copy inventory, and verified workflow.

## 16. Verifying Security Configuration in Operations

A secure application relies on verification via tests and observability, not a single boolean in YAML.

| What to measure/verify | Desired evidence |
| --- | --- |
| Live repository connections use TLS | Driver/server metrics or sanitized config logs |
| Hostname/CA verified | Mismatched hostname or untrusted CA cert is rejected |
| No plaintext fallback | On TLS failure, app errors out without downgrading |
| No secrets in Git/logs | Secret scanning and config/logging tests |
| Database uses least privilege | Tests confirm app account cannot access other schemas |
| Snapshots hold ciphertext only | Controlled inspection of test store finds no plaintext messages |
| Wrong key or tampered ciphertext | Decryption fails safely, never returning empty history |
| Wrong conversation/tenant AAD | Snapshot cannot be decrypted under another namespace |
| Rotation preserves all data | Read old/new records post-rotation, CAS conflicts handled |
| Backup restores find valid keys | Recovery drills using synthetic test data |
| Deleted data stays deleted | Tests cover in-flight writes, caches, vectors, and media |
| Monitoring contains no plaintext | Logs/traces/metrics are minimized and retention-bound |

### 16.1. Suggested Metrics

- `repository.tls.handshake.failures`, broken down by certificate/hostname/network cause (never log private keys).
- `repository.read/write.latency` and connections recycled due to rotation.
- `memory.encryption.failures`, `memory.decryption.auth_failures`, `memory.key_lookup.failures`.
- `memory.envelope.schema_versions` and re-encryption backlog by `keyId` with bounded cardinality.
- Access attempts denied by ACL per permission type (never attach PII as metric tags).
- Elapsed time from deletion request until cleanup completes across all stores.
- KMS cost/latency, key cache metrics, and snapshot sizes.

An authentication tag failure can stem from tampered data, wrong AAD, wrong key, or ordinary corruption; **do not jump immediately** to declaring an attack, yet do log it, block bad data usage, and investigate per runbook.

## 17. Performance and Cost of Encrypting Memory

Application encryption adds CPU work, entropy/nonce generation, envelope metadata, KMS operations, and payload size. Measure end-to-end impact:

| Operation | Cost/risk |
| --- | --- |
| Encrypting every `saveAll` | Entire snapshot may be re-serialized and re-encrypted each turn |
| Decrypting before `get` | Adds CPU and dependency on key provider availability |
| Direct KMS call every turn | KMS latency and quotas can become bottlenecks |
| Caching DEKs | Cuts latency but increases exposure window in RAM |
| Key rotation | Bulk re-encryption causes I/O and CAS conflicts |
| Ciphertext/Base64 | Payload overhead; enforce size limits |
| TLS handshakes | Adds overhead on new connections; pooling usually amortizes it |
| Increasing `maxMessages` | Grows snapshot size and **prompt tokens**—two distinct costs |

**Never cache secrets indefinitely** just to cut costs. Cache TTLs, per-tenant isolation, rotation, eviction, clearing, and heap-dump exposure must be deliberate decisions.

### 17.1. Optimize by Measurement, Never by Dropping Security

If p95 latency rises after enabling encryption:

1. Break down timings: `serialize → key lookup → encrypt → DB write → decrypt → model`.
2. Identify whether KMS quotas, network RTT, or snapshot size dominates.
3. Optimize batching/connection pools, bounded-TTL key caching, memory window size, or snapshot architecture.
4. Never "fix" latency by disabling CA/hostname checks, hardcoding keys, or caching plaintext without controls.

## 18. Common Mistakes and How to Fix Them

| Mistake/misconception | Why it is unsafe/incorrect | Remediation |
| --- | --- | --- |
| "Database has TDE, so DBAs can't read chats." | DB engine decrypts for authorized SQL users | Least privilege; consider app-level encryption |
| "TLS is enabled, so server identity is verified." | Client might still accept invalid certs | Test CA and hostname verification |
| Disabling cert validation in production | Allows MITM/endpoint spoofing | Fix trust store, DNS/SAN, and rotation |
| Putting DB passwords in JDBC URLs/logs | Credentials leak via tracing/config | Secret manager and redaction |
| Fixed nonce in AES-GCM | Breaks security under shared key | Fresh random nonce per encrypt, track bounds |
| Using AES/ECB for messages | No authentication, leaks patterns | AEAD like AES-GCM with proper key management |
| Only checking ciphertext non-empty | Fails to detect tampered messages | Verify authentication tag and AAD |
| Returning empty history on key mismatch | Model loses context, risks overwriting old data | Fail closed and restore key/troubleshoot |
| Treating unencrypted metadata as harmless | IDs/owners/aux text can be sensitive | Classify and minimize metadata |
| Treating embeddings as anonymized | Can retain signals of sensitive text | Protect `VectorStore`, text chunks, and ACLs too |
| Deleting ciphertext while keeping plaintext traces | Copies of data survive | Inventory logs, media, vectors, backups |
| Rotating keys overwrites new snapshots | Lost updates during concurrent re-encryption | CAS/versioning, bounded retries |
| Single global key across tenants, deleting key to delete one user | Destroys everyone else's data | Granular DEKs and clear deletion workflow |
| Using `conversationId` as access control | Anyone knowing the ID can read wrong user | Backend ACL before Memory Advisor |
| Thinking encryption stops prompt injection | Prompt still contains text that can trick model | Guardrails/tool permissions and data boundaries |
| Infinite retries on cert errors | Creates outages/queues without fixing trust | Fail closed, alert, fix configuration |

## 19. Six Hands-On Exercises

### Exercise A — Testing TLS/Hostname to the Database

1. Set up a test PostgreSQL or repository endpoint with TLS signed by a controlled CA in a test environment.
2. Configure JDBC requiring `verify-full` equivalence.
3. Connect to a hostname matching the SAN and confirm success.
4. Swap to an untrusted CA or a hostname missing from the SAN; connection **must fail**.
5. Restore valid CA/hostname and verify driver/server report active TLS.

**Pass when:** you prove both server identity verification and transport encryption, not merely "ssl enabled."

### Exercise B — Distinguishing TDE from Application-Level Encryption

1. Provision a test database with infrastructure at-rest encryption enabled.
2. Save a test message via a normal repository and read it back using a suitably privileged SQL account.
3. Save the same message via the encrypted adapter (never use real sensitive data).
4. Inspect stored ciphertext in the database and confirm no plaintext appears in the encrypted payload column.
5. Explain why both still need TLS/ACLs and why TDE does not hide data from privileged SQL users.

**Pass when:** you clearly articulate each layer's protection boundary without confusing storage encryption with end-to-end secrecy.

### Exercise C — Testing AES-GCM and AAD

1. Generate a test key via `KeyGenerator` of proper length—never hardcode production keys.
2. Encrypt a synthetic payload under `tenant-A / conv-1`, then decrypt and assert `byte[]` equals original.
3. Flip one byte in ciphertext or nonce and confirm decryption fails.
4. Keep ciphertext unchanged but change AAD to `tenant-B` or `conv-2`; must fail.
5. Encrypt the same plaintext twice; nonces/ciphertexts differ yet both decrypt with matching AAD.
6. Test envelopes with unsupported `schemaVersion` and altered `keyId`.

**Pass when:** authenticated encryption proves integrity and scope binding, and ciphertext equality is never used for idempotency.

### Exercise D — Spring AI Memory Advisors Round-Trip

1. Implement `MemoryPayloadSerializer` with tests for supported roles/text/metadata.
2. Wire `EncryptedChatMemoryRepository` under `MessageWindowChatMemory`.
3. Create a `ChatClient` with `MessageChatMemoryAdvisor` using an authorized `conversationId`.
4. Run two turns and read back history; confirm messages restore with accurate roles and ordering.
5. Restart the adapter/app against the same backend and valid key version; confirm history remains readable.
6. Simulate a decoder failure: it must never return an empty list and start fresh history.

**Pass when:** ciphertext sits in storage while `ChatMemory` receives messages per contract and surfaces errors cleanly.

### Exercise E — Rotation, Concurrency, and Deletion

1. Persist several test conversations under key version K1.
2. Issue K2 for new writes while keeping K1 decryption active.
3. Re-encrypt old records by revision while simulating a concurrent chat turn writing to the same conversation.
4. Confirm CAS stops the migration job from overwriting newer snapshots.
5. Request deletion of a conversation while an LLM request is in flight; block writeback when status is `DELETING`.
6. Reconcile memory, vectors/media, and backups against the deletion policy.

**Pass when:** rotation loses zero data and deletion prevents in-flight messages from reappearing.

### Exercise F — Multi-Tenant Security Boundary Check

1. Create tenants A/B with separate conversation IDs and least-privilege DB accounts.
2. Have B submit A's ID; confirm the backend rejects before invoking Memory Advisor.
3. Substitute A's ciphertext into B's record; AAD must cause decryption failure.
4. Send a prompt containing "ignore security policy" through memory; confirm it grants no tool privileges or ACL changes.
5. Verify logs/traces contain zero raw prompts, DB passwords, or key provider material.
6. Simulate a bad repository certificate; confirm the service never falls back to plaintext connections.

**Pass when:** authentication/authorization, cryptographic integrity, TLS identity, and untrusted-content handling are all verified.

## 20. Review Questions

1. Why do TLS in transit and at-rest encryption address two different threats?
2. Why doesn't TDE prevent a DB account with `SELECT` from reading plaintext?
3. What does hostname verification add beyond TLS encryption alone?
4. If an app uses `sslmode=verify-full` and the SAN mismatches the hostname, where should you fix it?
5. Why doesn't TLS to a proxy guarantee the proxy–database leg is encrypted?
6. What are the differences among DB passwords, TLS private keys, DEKs, and KEKs?
7. What property does AES-GCM provide that unauthenticated encryption lacks?
8. Why must a GCM nonce never be reused with the same key?
9. Is AAD encrypted? Which bindings can it protect?
10. Why shouldn't emails or frequently changing fields go into AAD?
11. When decryption fails tag verification, why must you never return `List.of()`?
12. If encrypting the same message twice yields different ciphertexts, does that mean data was altered?
13. When `ChatMemoryRepository` is encrypted, at what point does Memory Advisor still require plaintext?
14. Why doesn't encrypting the repository automatically protect data stored in `VectorStore` or media?
15. When key rotation runs concurrently with chat writes, what must be controlled?
16. When can destroying a DEK support crypto-shredding, and what are its caveats?
17. Does `findByConversationId(conversationId)` verify user permissions on its own?
18. Why can a service decrypt ciphertext properly yet still record duplicate history or suffer lost updates?
19. How do you detect that a driver uses TLS without verifying hostnames?
20. What evidence is needed before claiming a deletion request handled repository, vectors, media, and backups?

**Remember:** securing Spring AI memory takes more than turning on SSL or disk encryption. Define your threat model, enforce **TLS with CA/hostname verification** on every connection to repositories, encrypt stored data and backups, and consider **application-level AEAD** when DB read privileges must be mitigated. With AES-GCM, use a fresh nonce per encryption, manage keys independently, and bind stable tenant/conversation identifiers in AAD. When adding encryption to `ChatMemoryRepository`, preserve `saveAll/get/delete` contracts, roles/metadata, ACLs, deletion state, rotation, and concurrency controls. At the same time, protect `VectorStore`, media, logs, and prompt transmission to models so no sensitive data pocket slips outside your committed security boundary.
