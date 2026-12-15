# Message authentication design

## 1. What problem does message authentication solve?

In an account recovery flow, the client may present a message containing the account to recover, purpose, expiration, and request identifier. If the server simply reads those values and performs the operation, an attacker can alter `subject_id`, change `purpose`, or extend the expiration.

**Message authentication** is a mechanism for verifying message integrity and origin within a defined trust model. With a Message Authentication Code (MAC), the creator and verifier use a secret key to detect modification of the message or creation of a message without the appropriate key.

For account recovery, two questions must be distinguished:

1. Was this message created by a party holding a valid key, and are the protected bytes intact?
2. Is that message permitted to perform this recovery action, at this time, for this account?

MAC helps answer the first question. The second question still requires checking purpose, intended recipient, expiration, token state, identity verification proof, and current policy. **A valid MAC does not automatically equal permission to reset a password, remove MFA, or register a new passkey.**

This lesson uses an illustrative internal protocol to clarify design decisions. The size limits, field names, and expirations in the examples are not mandatory rules for every product.

## 2. Distinguishing hash, MAC, signatures, and encryption

| Mechanism | What it can provide | What it does not automatically provide |
| --- | --- | --- |
| Unkeyed hash | Fingerprint of data according to a hash function | Origin authentication when an attacker can modify both data and hash |
| HMAC | Integrity and authentication checks between parties sharing a key | Payload confidentiality, anti-replay, or distinguishing individual parties who share the key |
| Digital signature | Private key holder creates signature; public key holder verifies | Valid recovery policy, confidentiality, or automatic single-use |
| Authenticated encryption, such as an appropriate AEAD mechanism | Confidentiality and integrity within the chosen cryptographic contract | Business eligibility or replay prevention merely from successful decryption |
| TLS | Channel protection between the corresponding TLS endpoints | Protection of copies of the message after the channel ends, or replacing single-use state |

Do not use `SHA-256(payload)` to prove the server created the payload: anyone modifying the payload can recompute the hash. Nor should you concatenate `SHA-256(secret || payload)` and treat it as HMAC. HMAC is a defined construction that must be used through an appropriate cryptographic library.

RFC 2104 describes HMAC and the use of a shared secret key to compute and verify authentication codes. Historical documentation contains older algorithm examples; the examples in this lesson select HMAC-SHA-256 rather than taking every algorithm mentioned in the RFC as an implementation choice. [RFC 2104](https://www.rfc-editor.org/rfc/rfc2104.html)

A Base64url-encoded payload can still be read after decoding its representation. Attaching an HMAC to JSON does not make an email address, phone number, or identifier inside the JSON secret. If there is no need for the client to carry that data, a random reference token can be used with context stored server-side.

## 3. Define the trust model before choosing a MAC

Suppose the Recovery Service issues a message for the Recovery Completion API. The user and browser can store, forward, or modify the message, but must not hold the HMAC key. The Completion API checks the message and then cross-checks recovery state before executing the action.

```mermaid
flowchart LR
    I[Recovery Service] -->|Create payload and MAC| U[Untrusted client]
    U -->|Present message| V[Recovery Completion API]
    K[Controlled key store] --> I
    K --> V
    V -->|Check flow, token, and policy| D[Authoritative state]
```

With a shared-key MAC, any party able to verify using the raw key is also able to compute a MAC. If ten services are issued the same key, a valid MAC only proves it came from a member holding the key in that group; the MAC alone cannot prove which specific service created it.

If multiple parties only need to verify without being allowed to issue, asymmetric signatures or a verification service with an appropriate permission contract may provide a better boundary. Choosing between HMAC and signatures depends on issuer and verifier privileges, key operation costs, and blast radius if a component is compromised.

If all context already resides in a server-side record and the client only presents a strong random secret, the system does not necessarily need to wrap an extra self-contained payload with a MAC. Correctness then relies on the verifier, record relationships, and state checks. Do not add a protocol just for another formatting layer without defining what it protects.

## 4. Which data must be authenticated?

A dangerous mistake is computing the MAC only over `subject_id` and `expires_at`, while the API also uses `purpose`, `tenant_id`, and `flow_id` from the same request to make decisions. Unprotected fields can be altered while the MAC remains valid.

In the illustrative design, the entire envelope determining security semantics is included in the MAC input. A payload might look like this:

```json
{
  "type": "RECOVERY_PASSWORD_RESET",
  "issuer": "account-recovery-service",
  "audience": "recovery-completion-api",
  "tenant_id": "tenant_demo",
  "subject_id": "account_demo",
  "flow_id": "flow_demo",
  "nonce": "<per-issuance-random-value>",
  "purpose": "PASSWORD_RESET",
  "issued_at": "2026-11-23T06:00:00Z",
  "expires_at": "2026-11-23T06:10:00Z",
  "security_epoch": 8,
  "policy_version": "recovery-policy-4"
}
```

This is illustrative dummy data. The placeholder string for `nonce` is not a value with sufficient entropy for real use.

| Field group | Verification purpose |
| --- | --- |
| `type`, `purpose` | Prevent a message for one operation type from being used for another |
| `issuer`, `audience` | Identify the authorized issuer and intended recipient |
| `tenant_id`, `subject_id`, `flow_id` | Bind to the exact data domain, account, and recovery request |
| `nonce` | Link a single issuance to anti-replay state |
| `issued_at`, `expires_at` | Check issuance time, expiration, and maximum permitted lifetime |
| `security_epoch` | Detect messages belonging to an outdated security state |
| `policy_version` | Tie the issuance decision to policy; prevent the client from selecting a weaker policy |

Including a field in the MAC only protects that field against alteration after issuance. The server must still determine that it was valid at issuance and remains acceptable at use. An issuer with a business logic bug can still produce a valid MAC for an invalid payload.

For JWTs, RFC 8725 emphasizes restricting allowed algorithms, verifying issuer and audience, separating token types, and enforcing distinct validation rulesets. Those principles are especially important when the same system handles access tokens, recovery tokens, and channel verification tokens. [RFC 8725](https://www.rfc-editor.org/rfc/rfc8725.html)

The illustrative envelope protocol in this lesson is not JWT or JWS. If a product chooses JWT/JWS, use the libraries and contract of that standard rather than replacing the standard format with string concatenation while still calling it JWT.

## 5. Designing unambiguous MAC inputs

A MAC authenticates a byte sequence, not a vague notion that "this JSON looks equivalent". Two serializations of the same object can differ in property order, whitespace, or character representation.

One option is to serialize the payload once into UTF-8 and protect the exact transmitted representation. The recipient authenticates the exact received envelope bytes and then parses the payload against a strict schema. Do not parse JSON and re-serialize it with another serializer before computing the MAC.

### Illustrative envelope

The example uses four ASCII components separated by dots:

```text
token = r1.<key_id>.<base64url(payload_utf8)>.<base64url(tag)>

unsigned_envelope = r1.<key_id>.<base64url(payload_utf8)>

mac_input = ASCII("account-recovery/message-auth/v1\n")
            || ASCII(unsigned_envelope)

tag = HMAC-SHA-256(key[key_id], mac_input)
```

In this representation, `\n` in the prefix corresponds to a single LF newline byte. The `<...>` markers only denote data positions and do not appear literally in real tokens.

The example's format contract specifies:

- `r1` is a fixed version for this contract, not a value that can arbitrarily enable legacy verification modes.
- `key_id` consists only of ASCII letters, digits, underscores, or hyphens, with bounded length; no dots, paths, or URLs.
- The payload uses unpadded Base64url with no whitespace and rejects alternative representations outside the contract.
- The tag is the full 32 bytes of HMAC-SHA-256. After decoding, it must be exactly 32 bytes; for example, the client is not allowed to request tag truncation.
- The envelope must have exactly four parts and a total size limit before decoding.
- A decoded payload limit, such as 2 KiB in the illustrative design, is checked before JSON parsing.

Because the character set of each component excludes the delimiter, the parts are clearly delimited. The fixed prefix establishes domain separation for this contract. In the example, `r1`, `key_id`, and the payload are all protected by the MAC.

Domain separation is not a reason to use one key for everything. The key authenticating recovery envelopes should have its own dedicated purpose, separate from webhook authentication keys, OTP verifier keys, or delivery-job encryption keys. If a key derivation mechanism exists, use a properly specified KDF design rather than hashing and slicing bytes ad hoc.

### Strict parsing after MAC verification succeeds

The payload is passed to authorization logic only after cryptographic verification succeeds. Before that, the server performs only minimal structural handling and uses the untrusted `key_id` to select from the configured key set.

When parsing JSON, reject duplicate keys, wrong data types, timestamps not matching the specified format, and out-of-range values. Under this versioned schema, the example rejects undeclared fields. Do not let one parser take the first value while another component takes the last value of the same `purpose` property.

Do not trim, change case, or normalize the payload after authentication and then interpret it differently from the agreed schema. With Base64url, canonical encoding can be verified by re-encoding the decoded bytes and comparing against the received string.

## 6. Server-side key and algorithm selection

In the example, the algorithm is `HmacSHA256`, selected by trusted configuration. The client has no `alg` field to request `none`, switch to another algorithm, or use a different key type.

If using a standard that includes an algorithm field, the recipient must still configure the set of permitted algorithms and key types. Do not merely read `alg` from the message and pass it straight into a cryptographic API without validation.

`key_id` is also untrusted data until the MAC is verified. It is used solely as a lookup key within a bounded keyring:

```text
recovery-mac-k3 -> key, HmacSHA256, usage domain, status, verification window
recovery-mac-k4 -> key, HmacSHA256, usage domain, status, verification window
```

Do not turn `key_id` into a file path, concatenated query, or URL to fetch a sender-selected key. Do not scan all keys indefinitely when an ID is missing. If keys are loaded dynamically from infrastructure, the configuration source, cache, rate limits, and load permissions must all be controlled server-side.

An HMAC-SHA-256 key in the example is randomly generated with 32 bytes of key material. That is a specific choice of the model, not a 32-character passphrase invented by an operator. The key is provisioned via appropriate secret or key management infrastructure, never hardcoded in source code or embedded in tokens.

Key identifier, key state, and permission to use a key are distinct concepts. Knowing `key_id` does not mean knowing the key; however, having permission to ask a service to compute a MAC for arbitrary payloads can still equate to message issuance authority. Signing or MAC-generating APIs must restrict caller identities and allowed message types.

## 7. Java example: computing and comparing HMAC

The snippet below illustrates only the layer that computes and compares tags. `unsignedEnvelope` is the ASCII byte array of the envelope already structurally validated under the contract above; the parser, keyring, and business checks belong to other layers.

```java
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import javax.crypto.Mac;
import javax.crypto.SecretKey;

public final class RecoveryMessageMac {
    private static final int TAG_BYTES = 32;
    private static final byte[] DOMAIN =
            "account-recovery/message-auth/v1\n"
                    .getBytes(StandardCharsets.US_ASCII);

    private RecoveryMessageMac() {
    }

    public static byte[] compute(
            SecretKey key,
            byte[] unsignedEnvelope) throws GeneralSecurityException {
        Mac mac = Mac.getInstance("HmacSHA256");
        mac.init(key);
        mac.update(DOMAIN);
        return mac.doFinal(unsignedEnvelope);
    }

    public static boolean verify(
            SecretKey key,
            byte[] unsignedEnvelope,
            byte[] suppliedTag) throws GeneralSecurityException {
        if (suppliedTag == null || suppliedTag.length != TAG_BYTES) {
            return false;
        }

        byte[] expectedTag = compute(key, unsignedEnvelope);
        return MessageDigest.isEqual(expectedTag, suppliedTag);
    }
}
```

The class uses Java's `Mac` with a fixed algorithm and creates a new instance per computation, avoiding shared mutable MAC state across requests. The key is passed in externally so the class does not store a secret string in source code. [Java `Mac`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/javax/crypto/Mac.html)

The tag is decoded to bytes before comparison rather than comparing Base64 string characters in a loop that stops at the first mismatch. `MessageDigest.isEqual` is the comparison API used in the example; JDK documentation states that comparison time does not depend on the contents of the two arrays under the documented conditions. This does not turn the entire endpoint into a constant-time operation. [Java `MessageDigest.isEqual`](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/security/MessageDigest.html#isEqual(byte[],byte[]))

Rejecting tags of the wrong length relies on public format metadata. Do not let a caller supply a one-byte tag and succeed by matching the prefix of the real tag.

Provider or key-access failures must not cause the system to skip MAC verification and continue recovery. Callers must handle infrastructure failures under a policy that denies access when the message cannot be verified, while providing appropriate observability and recovery paths.

## 8. Verification sequence for a recovery message

An illustrative processing sequence consists of these steps:

1. Enforce request size limits, attempt limits, and rate limits before resource-intensive operations.
2. Validate component count, envelope version, character set, length, and Base64url format per contract.
3. Use `key_id` to look up the right keyring for this message type; verify the key is still permitted for verification.
4. Compute HMAC over the exact received unsigned envelope and compare the full tag.
5. Strictly parse the UTF-8 payload once, checking schema and data types.
6. Verify `type`, `issuer`, `audience`, and `purpose` match the endpoint and server configuration.
7. Check expiration against a trusted server clock; enforce bounded clock skew and maximum lifetime from issuance to expiration.
8. Load authoritative state for the matching tenant, account, flow, and nonce; verify epoch, bindings, proofs, and current policy.
9. Consume the grant once via a conditional update or equivalent synchronization mechanism, coordinated with the recovery action.
10. Emit minimal event logs and return the appropriate result; never log full tokens or keys.

A valid MAC never permits skipping steps 6 through 9. For instance, `audience` could be perfectly protected yet name the wrong recipient; `expires_at` could be intact yet in the past; `nonce` could be valid yet already used.

Likewise, do not trust every MAC-protected `policy_version` to remain usable indefinitely. The server must determine whether an older policy is still accepted or whether the flow must restart when security requirements change.

On endpoints handling multiple token types, do not fall through sequentially—"if access token verification fails, treat it as a recovery token"—using relaxed branches. Each type has explicit conditions; type recognition does not replace authenticating that type.

## 9. Replay protection and concurrency handling

A MAC does not change when an attacker replays the exact same message. If only the MAC and expiration are checked, the same message can be used multiple times while unexpired.

The example binds a per-issuance random `nonce` to a stateful record:

```text
ACTIVE -> CONSUMED
ACTIVE -> REVOKED
ACTIVE -> invalid after expires_at
```

The message must point to the exact issued record. Do not auto-create an `ACTIVE` record merely because a nonce with a valid MAC is seen for the first time; that behavior alters the issuance authority model and requires a different contract if intended.

An illustrative password reset completion transaction checks current security state, consumes the nonce, saves the credential change, and writes required events together when they reside in the same database. Two concurrent requests must not both proceed simply because both passed MAC verification earlier.

```text
Request A: valid MAC -> claims ACTIVE -> CONSUMED -> completed
Request B: valid MAC -> no longer ACTIVE -> grant not re-issued
```

If a user retries after a lost response, the system may provide a mechanism to query or safely return the already completed result using a dedicated idempotency key. That does not mean allowing a used token to perform a new action.

The identifier used for replay protection should be the nonce or authoritative issuance identifier. Do not rely solely on the tag string as an ID: the same payload can have a different tag if reissued under a different key, while the previous business grant must still be treated as consumed.

A valid MAC also does not solve races with revocation. If a token is verified before an account's epoch increments while the write occurs afterward, check the version or coordinate transactionally at the action boundary. Do not let a cached verification result become permanent write permission.

## 10. Key lifecycle and incident management

A keyring can distinguish:

| Key state | Create new messages | Verify old messages |
| --- | --- | --- |
| Active issuing key | Yes, within the right usage domain | Yes, per policy |
| Verify-only key in transition | No | Yes, within the defined transition window |
| Revoked key due to incident | No | No; do not keep trusting just because tokens remain unexpired |
| Retired key at end of lifecycle | No | No |

The acceptance window for an old key must consider message lifetime, allowed clock skew, and workflows that genuinely need to finish. It is not a reason to keep all old keys forever. If delivery jobs are delayed too long, messages must still expire per policy rather than being extended just because a queue holds a copy.

When a key is suspected of compromise, an attacker can forge valid MACs for data of their choosing within the affected domain. Stop issuing with that key, update the accepted key set, revoke affected grants according to incident scope, and require re-verification where needed. Rotating the issuing key while letting validators continue accepting the compromised key fails to stop forgery.

Across multiple nodes, key state distribution and revocation boundaries have their own propagation lag. Do not declare a message rejected system-wide merely because a single instance has loaded a new keyring.

Keys must not appear in payloads, URLs, error messages, or debug logs. Storing a key in a separate column of the same database table readable by every role also creates no meaningful protection boundary.

## 11. Common design mistakes

| Mistake | Why it is dangerous | How the example addresses it |
| --- | --- | --- |
| Hashing only the payload | Anyone modifying the payload can recompute the hash | Use a keyed authentication mechanism or appropriate signature |
| MAC omits purpose or tenant | The message's context can be altered | Protect all authorization-relevant data and check expected values |
| Taking the algorithm directly from the client | Can open unauthorized branches or wrong key types | Fix the algorithm and configure the accepted set |
| Letting `key_id` point to arbitrary URLs or files | Introduces untrusted data into key selection | Look up within a controlled keyring |
| Re-serializing JSON before comparison | The two sides may authenticate different representations | Protect transmitted bytes and parse under a strict contract |
| Comparing only a prefix of the tag | Drastically shrinks the forgery space | Require the full tag of exact length |
| Checking only MAC and `expires_at` | Unexpired messages can be replayed | Check and consume single-use state |
| Treating HMAC as encryption | Exposed data remains readable in the payload | Minimize data, use references, or use proper confidentiality mechanisms when needed |
| Sharing one key across all services and purposes | Expands forgery authority and incident blast radius | Separate domains, keys, and usage permissions as needed |
| Proceeding when key lookup fails | Turns infrastructure failures into auth bypasses | Do not grant access when verification fails |

Every mitigation must be tied to actual enforcement. For instance, putting `purpose` into the payload without checking it against the endpoint does not stop a password reset token from being used to request an MFA reset.

## 12. Progression of a single recovery flow

Suppose the Recovery Service has completed the required verification steps for a password reset on account A.

1. The server generates nonce N and stores an issuance record linked to flow F and the current security state.
2. The payload contains only necessary data, with purpose `PASSWORD_RESET`, audience matching the Completion API, and expiration per policy.
3. The server selects the active issuing key, builds the envelope, and computes the HMAC over the specified bytes. The client receives the message but not the key.
4. The client submits the message. If the account, purpose, or expiration was altered, the tag no longer matches; if unchanged, the message must still pass business checks.
5. The Completion API verifies the MAC, parses strictly, validates the intended recipient and purpose, and then loads state for A, F, and N.
6. If N is still active and policy allows, the transaction consumes the grant and applies the change. If N was used, revoked, or belongs to a stale epoch, a valid MAC still does not make the request accepted.
7. Upon completion, logs record only required references and outcomes. Creating a new login session, revoking old sessions, or registering an authenticator follows the flow's dedicated policy.

Effective message authentication design requires a unified contract across **protected data, byte representation, authorized keys, and authorization conditions**. HMAC is one cryptographic tool within that contract; the security of account recovery still depends on every action-execution point enforcing state and policy properly after the MAC has been verified.
