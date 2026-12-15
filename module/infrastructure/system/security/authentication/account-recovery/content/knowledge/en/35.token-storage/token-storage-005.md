# Token storage encryption

## 1. What does token storage encryption protect?

A recovery token is usually a privileged secret: whoever holds a valid token may be allowed to reset a password or perform an approved recovery step. If the raw token appears in a database, queue, temporary file, or backup, a party able to read that data can exercise the privilege before the token expires.

**Token storage encryption** is encrypting token data wherever a recoverable copy must be stored, with keys and decryption permissions managed separately. The goal is to limit secret exposure if a storage layer is read without authorization.

The specific threat scenarios to defend against must be clarified:

| Scenario | Design question |
| --- | --- |
| Lost disk or snapshot | Is the physical storage layer encrypted? |
| Leaked logical database dump | Does the dump contain raw tokens or application-level ciphertext? |
| Leaked email delivery queue data | Does the payload contain a usable recovery link? |
| A service granted overly broad read permissions | Can it also decrypt tokens? |
| Compromised application process | How far can an attacker exercise that process's decryption rights? |

OWASP emphasizes choosing encryption layers based on the threat model and recommends using authenticated encryption modes where appropriate. See [OWASP Cryptographic Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Cryptographic_Storage_Cheat_Sheet.html).

Storage encryption does not automatically make a token single-use, does not bind a token to the right account, and does not decide authority to change MFA. Those conditions still belong to server-side recovery logic.

## 2. First, is recovering the raw token even necessary?

If the system only needs to verify a token presented by a user, it can usually store a **one-way verifier** instead of a decryptable copy of the token.

For example:

```text
random secret token
    -> sent to the user

token verifier
    -> stored with account, purpose, expiry, and state
```

For high-entropy random tokens, a design can use an appropriate cryptographic hash or HMAC for verification. Short OTP codes require separate analysis because the guessing space is small; attempt limits and abuse protections remain critical.

Distinguishing the techniques:

| Technique | Recovers the original secret? | Role |
| --- | --- | --- |
| Base64 or hex | Yes, via encoding decode | Converts data to string format; provides no confidentiality |
| Hash | No decryption operation | Produces a one-way verifier for suitable designs |
| HMAC | No decryption operation | Produces a keyed verifier |
| Authenticated encryption | Yes, given the right key | Keeps a recoverable copy and detects tampering |

A practical reason to store a decryptable token is handling asynchronous message delivery: the token has already been created, yet a worker needs to retrieve the secret to build the link when sending or retrying over a short window.

In that case, two separate stores can be designed:

- **Verification store:** holds verifiers and usage state, without needing the raw token.
- **Message delivery store:** holds encrypted token payloads, existing only for the duration needed for delivery.

The examples below use this model. This is an illustrative architectural choice, not a requirement that every system have two stores.

Never encrypt user passwords so they can be retrieved later. A new password in the recovery flow must pass through the application's password hashing mechanism.

## 3. Distinguishing disk, database, and application encryption

A system may use multiple protection layers, but each layer has different limits.

| Layer | Typical protection value | Limits to understand |
| --- | --- | --- |
| Disk encryption | Restricts reading data from offline storage devices | Processes authorized by the OS can still read the data |
| TDE or physical database encryption | Protects data files and product-supported components | Authorized queries can return plaintext; logical dumps require separate consideration |
| Application-level field encryption | The database may receive only ciphertext for sensitive fields | Applications with decryption rights still see plaintext |
| Backup encryption | Protects backups per backup mechanism | Backup keys and other exports must also be managed |

For example, suppose raw tokens are stored in a `token_value` column of a TDE-enabled database. When a data-export tool runs a query and writes results to CSV, the exported data can contain readable tokens. TDE does not automatically encrypt the contents of every file created by external tools.

Conversely, if the application encrypts the token field before sending it to the database, a dump containing only that field's ciphertext will require key access to decrypt.

This guarantee depends on privilege separation. If the same account can download the entire dump and call the decryption API without restriction, the isolation benefit drops significantly.

## 4. Use authenticated encryption and manage nonces properly

When a decryptable token must be stored, use an **AEAD — Authenticated Encryption with Associated Data** mechanism supported by standard libraries, such as AES-GCM.

Model:

```text
ciphertext, authenticationTag = AEAD_Encrypt(
    key,
    nonce,
    plaintextToken,
    associatedData
)
```

When reading back:

```text
plaintextToken = AEAD_DecryptAndVerify(
    key,
    nonce,
    ciphertext,
    authenticationTag,
    associatedData
)
```

If integrity verification fails, the data must not be used to construct links or perform recovery. Do not return partial plaintext and do not silently fall back to a weaker decryption method.

### Role of each component

- **Key:** secret that determines decryption capability.
- **Nonce or IV:** per-encryption value; does not need to be secret, but must satisfy the algorithm's requirements.
- **Ciphertext:** the encrypted data.
- **Authentication tag:** data used to verify integrity.
- **AAD:** unencrypted data included in integrity verification.

With AES-GCM, a nonce must never repeat under the same key. An illustrative configuration is a 12-byte nonce and a 128-bit tag. If generating random nonces, you must still consider collision probability, total uses per key, multiple instances, and rotation mechanisms; randomness does not provide an absolute uniqueness guarantee on its own.

Do not use a single fixed nonce for every token. Do not take an account ID and reuse it as a nonce indefinitely when each account can receive multiple tokens.

The nonce is stored alongside the ciphertext. Hiding the nonce does not fix nonce-reuse bugs.

## 5. Bind ciphertext to context using AAD

A ciphertext must not be arbitrarily moved from one record to another and still remain usable for a different subject.

AAD can include stable attributes such as:

```text
AAD = canonicalEncode(
    schemaVersion,
    tokenRecordId,
    tenantId,
    accountId,
    purpose
)
```

When decrypting, the server reconstructs the exact AAD from the expected context and authoritative references. If a ciphertext was moved from A's token to B's record so that the expected AAD does not match, tag verification must fail.

Points to note:

1. AAD encoding must have unambiguous field boundaries, stable data types, and versioning rules.
2. AAD is authenticated but not hidden; do not place secrets in it expecting encryption.
3. Changing an AAD field may require re-encrypting the data with a new nonce.
4. A frequently changing state variable, such as send attempt count, should not accidentally make every ciphertext unreadable.
5. AAD does not replace checking tenant, account, and the decryption requester's permissions.

If an attacker replaces the entire ciphertext along with all metadata and the application blindly accepts it, AAD alone is insufficient to guarantee the right target. The application must bind records to a reliably established context rather than reading the target account from a self-declared payload.

### An illustrative storage envelope

```json
{
  "schemaVersion": 1,
  "algorithm": "AES-256-GCM",
  "keyVersion": "delivery-key-v3",
  "tokenRecordId": "rt_demo_42",
  "nonce": "BASE64URL_OF_NONCE",
  "ciphertextAndTag": "BASE64URL_OF_CIPHERTEXT_AND_TAG"
}
```

The values above are placeholders only. In the example, the tag is packaged with the ciphertext per library convention; do not drop the tag when splitting or converting formats.

`keyVersion` is an identifier, not a secret key. The reader must verify that it belongs to the set of key versions and algorithms allowed by the application. Do not let stored data specify an arbitrary algorithm or a key outside the service's scope.

## 6. Java example: encrypting a token payload with AES-GCM

The example below uses standard JCE APIs to illustrate encrypting and decrypting a small payload. `SecretKey` is supplied from an appropriate key-management integration; the example does not hardcode keys in source code.

```java
import java.security.GeneralSecurityException;
import java.security.SecureRandom;
import javax.crypto.Cipher;
import javax.crypto.SecretKey;
import javax.crypto.spec.GCMParameterSpec;

public final class RecoveryPayloadCipher {
    private static final SecureRandom RANDOM = new SecureRandom();
    private static final int NONCE_BYTES = 12;
    private static final int TAG_BITS = 128;

    public record EncryptedPayload(
            byte[] nonce,
            byte[] ciphertextAndTag) {}

    public static EncryptedPayload encrypt(
            SecretKey dataKey,
            byte[] plaintext,
            byte[] aad) throws GeneralSecurityException {

        byte[] nonce = new byte[NONCE_BYTES];
        RANDOM.nextBytes(nonce);

        Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");
        cipher.init(
                Cipher.ENCRYPT_MODE,
                dataKey,
                new GCMParameterSpec(TAG_BITS, nonce));
        cipher.updateAAD(aad);

        return new EncryptedPayload(nonce, cipher.doFinal(plaintext));
    }

    public static byte[] decrypt(
            SecretKey dataKey,
            EncryptedPayload payload,
            byte[] expectedAad) throws GeneralSecurityException {

        if (payload.nonce().length != NONCE_BYTES
                || payload.ciphertextAndTag().length < TAG_BITS / 8) {
            throw new GeneralSecurityException("Invalid payload format");
        }

        Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");
        cipher.init(
                Cipher.DECRYPT_MODE,
                dataKey,
                new GCMParameterSpec(TAG_BITS, payload.nonce()));
        cipher.updateAAD(expectedAad);

        return cipher.doFinal(payload.ciphertextAndTag());
    }
}
```

Per Java documentation, AEAD modes authenticate both ciphertext and AAD; the tag is verified upon decryption. AAD must be supplied before processing the data. See [Java SE 21 — Cipher](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/javax/crypto/Cipher.html).

Usage conditions for the snippet:

- The application selects the right managed AES key, such as a 256-bit key matching the envelope example.
- The decrypting caller independently determines `expectedAad` from a trusted context.
- Metadata such as schema version and key version are managed outside the small data type in the example.
- The caller bounds payload size before processing.
- Total encryption count and nonce generation under each key must be controlled.
- On a tag authentication failure, do not send the token, do not use the data, and do not log plaintext in error logs.

The record in the example merely wraps two byte arrays to demonstrate the API flow. When passing across components, manage mutability, array copying, and the lifecycle of sensitive data.

Do not share a `Cipher` instance across multiple concurrent requests. The example creates a new instance per operation and receives plaintext only after `doFinal` succeeds.

This snippet does not provide an API granting decryption authority to users. Access rights, record selection, token state, and message delivery must still be checked at the service layer.

## 7. Key management and envelope encryption

Field encryption only helps when an attacker reading the data does not automatically hold the same key usage rights. Define separately:

- Who can read ciphertext?
- Which services are allowed to decrypt?
- Which services only need to verify tokens?
- Who has permission to change key policies?
- Which key usages are logged and alerted on?

An envelope encryption model includes:

```text
raw token
    -- encrypted with DEK --> token ciphertext

DEK
    -- protected with KEK in KMS/HSM --> wrapped DEK
```

DEK is the data encryption key; KEK protects the DEK. The wrapped DEK can be stored alongside the ciphertext when the KEK is protected separately and unwrapping is controlled.

Depending on architecture, a DEK can be scoped to one payload, a small group, or a time window. This choice affects key-system call volume, blast radius on key compromise, and group data deletion capability.

Never store raw DEKs or KEKs next to ciphertext in the same export. Never place real keys into repositories, sample SQL statements, configuration logs, or diagnostic configuration endpoints.

The message delivery component may need permission to decrypt pending delivery payloads. The token verification component when the user completes recovery may only need the verification store. Separating these permissions limits how many processes can recover the secret.

A KMS controlling keys does not eliminate all risks from a compromised application. If a process has permission to call decrypt, an attacker controlling that process can abuse that permission within its granted scope. Principals, keys, environments, purposes, and data access must all be constrained.

## 8. Issuance, delivery, and deletion flow for decryptable copies

An illustrative flow for password reset:

```text
1. Server generates secret token using a cryptographic random source.
2. Writes verifier and authorization metadata to the verification store.
3. Encrypts the delivery payload with the chosen key and AAD.
4. Stores the encrypted payload alongside delivery intent in a consistency boundary.
5. Authorized worker reads pending delivery payload.
6. Worker verifies the request is still permitted to send.
7. Decrypts and authenticates the payload.
8. Sends the link over the chosen channel using a protected connection.
9. Deletes the decryptable token copy once no longer needed for delivery.
```

Writing the token and the delivery intent must avoid situations where an email goes out containing a token without a corresponding verification record, or a token is issued while the delivery job is lost. When both parts reside in the same database, a transactional outbox is one option to write them consistently.

The outbox payload must be encrypted before storage if the goal is to keep raw tokens out of that store. Encrypting the message only after reading a raw payload from the outbox fails to protect the copy already written earlier.

### Retries and dead-letter queues

Retries may require retaining the encrypted payload for a short period. Retry stores and dead-letter queues also fall within the storage scope requiring protection.

Do not let workers catch exceptions and log the entire recovery URL. Do not automatically decrypt payloads to display in support debugging tools.

On retry, the worker rechecks expiration and current state. Successful decryption does not prove the token still has permission to be used.

Between the time the worker checks state and the message is delivered, the token may still be revoked or consumed. Therefore, the token redemption endpoint must check authoritative state; receiving an email does not guarantee the link is still usable.

### Resending messages

Once the decryptable copy has been deleted, the verifier cannot help retrieve the original token. The system needs an explicit resend policy, such as issuing a new token with appropriate anti-abuse controls and revocation.

Do not keep raw tokens long-term solely so an arbitrary resend button can work. Retention duration should derive from concrete delivery requirements.

An email or SMS provider will be able to see the content the service passes to them. Database encryption does not hide the token from the party tasked with delivering the message; delivery channel access and retention must also be considered.

## 9. Key rotation, incidents, and backup restores

### Routine rotation

A common mechanism:

```text
new key version:
    used to encrypt new payloads

old key version:
    retains decryption permission only while old data is still needed
```

If token payloads are very short-lived, you can wait for old payloads to be sent, expire, or be deleted, and then retire the old decryption permission. If re-encryption is needed, generate a new nonce and replace the envelope using an operation that avoids overwriting concurrent updates.

Rotating a KEK by rewrapping the DEK may avoid re-encrypting token ciphertexts. Rotating a DEK is a different operation and requires separate evaluation.

Key rotation must never extend token lifetimes or resurrect ended requests.

### When a key is compromised

Identify affected payloads, tenants, time windows, and copies. Stop using the affected key for new data and handle potentially exposed recovery authority per incident policy.

Merely re-encrypting with a new key does not revoke a token an attacker has already decrypted. To block that token's use, authoritative authorization state or the corresponding revocation version must be updated.

OWASP distinguishes compromised key management from routine rotation, and notes the limits of key deletion when recoverable copies still exist. See [OWASP Key Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Key_Management_Cheat_Sheet.html#key-compromise-and-recovery).

### When restoring backups

A backup may contain a token that was `ACTIVE` at backup time, yet was consumed or revoked afterward.

Restoring a backup must not reactivate old authority. Before reopening traffic, a reconciliation or invalidation procedure for restored tokens is needed, matching the architecture, current time, and authoritative state source.

This is a state-freshness issue, not solved merely by the ciphertext having a valid tag.

Key availability must also be planned: an encrypted backup without access to the required key may become unusable. Conversely, retaining every old key indefinitely expands the scope of data vulnerable to exposure.

## 10. Retention, copies, and in-memory data

Every storage location must have a clear purpose and retention duration:

| Storage location | Data to review |
| --- | --- |
| Primary database | Verifiers, authorization metadata, and encrypted payloads if still needed |
| Cache | Could tokens or plaintext be cached inadvertently? |
| Queues and outboxes | Pending delivery payloads, retries, and dead letters |
| Logs and traces | Query strings, request bodies, exceptions, and span attributes |
| Export files | Logical dumps, CSVs, and incident troubleshooting files |
| Backups | Ciphertext, protecting keys, retention duration, and restore procedures |
| Process memory | Decrypted tokens, DEKs, and temporary copies |

A data store's TTL can serve cleanup, but the endpoint must still check token validity. An unpurged ciphertext past expiry must never keep the token valid.

Deleting a database row does not guarantee all physical copies, transaction logs, or backups are immediately erased. If using cryptographic erasure via key destruction, ensure no usable key copies, unwrap-capable wrapped keys, or plaintext copies remain elsewhere.

Sharing one key across many payloads also affects the granularity of key destruction: destroying it can render other still-needed data unreadable. Key scope must be designed around retention requirements.

In Java, minimizing conversion of tokens and keys into immutable strings can help limit hard-to-control copies. Overwriting a byte array is only best-effort in a managed-memory runtime; never treat it as a guarantee that all copies are erased from heap, swap, or crash dumps.

Encryption at rest must also go with transport protection. Do not decrypt a token and then send it over an unprotected internal connection merely because two services share a network.

## 11. Scenarios requiring explicit outcomes

| Scenario | Expected behavior |
| --- | --- |
| Only need to verify token at completion | Prefer a design that never retrieves raw tokens |
| Asynchronous delivery needed | Keep decryptable payload within necessary scope and duration |
| Ciphertext or tag tampered | Reject data; do not send or use plaintext |
| AAD differs in account or tenant | Do not accept ciphertext as belonging to the new subject |
| Metadata requests disallowed algorithm | Reject out-of-contract format |
| Key management system unreachable | Handle error cleanly; never store or send plaintext as a fallback |
| Token decrypts cleanly yet was revoked | Do not accept token authority |
| Retry after token expires | Do not send as still-valid authority |
| Key compromised and tokens may have been read | Handle both keys and authority state, not just re-encryption |
| Backup restores old ACTIVE state | Do not revive ended recovery authority |
| Data is only Base64-encoded | Never treat it as secure encryption |

A token storage design must answer: **why a decryptable copy is needed, who may decrypt it, what context the ciphertext is bound to, how keys are managed, and how long every copy exists**. For tokens that only need verification, eliminating the need to store recoverable secrets typically shrinks the surface requiring protection significantly.
