# Signing Secrets

In the **Secrets and Keys** chapter of the SECURITY_KEY_MANAGEMENT_FUNDAMENTALS module, this lesson explains signing secrets and how to protect secrets used to generate message authentication codes or request signatures. In many systems, a signing secret is a symmetric key used with HMAC; any party holding the secret can both generate and verify the authentication code. Consequently, a signing secret must be managed as a cryptographic key with clear access boundaries. It must be distinguished from asymmetric digital signature private keys, public certificates, and standard login secrets.

## 1. What Is a Signing Secret?

A **signing secret** is a confidential value used to generate cryptographic proof for data or requests. In the most common model, the secret serves as the symmetric input key for HMAC (Hash-based Message Authentication Code). The sender uses the secret to generate a MAC; the receiver holds the same secret to recompute and verify the MAC.

Signing secrets commonly appear in:

- Webhooks: the provider signs the event payload so the receiving system can verify the sender and integrity.
- API request signing: the client signs the method, path, timestamp, nonce, and request body so the server can authenticate the request.
- JWTs using `HS256`, `HS384`, or `HS512`: the same secret is used to sign and verify tokens.
- Service-to-service communication: two services share a secret to generate and verify HMACs.
- File or message authentication: generating a MAC to detect content tampering.

A signing secret must have high entropy, be generated using a cryptographic randomness source, and be distributed only to components that need to sign or verify. Never use user passwords, predictable API tokens, or short configuration strings as HMAC keys.

## 2. Signing Secrets, HMAC Keys, and Private Signing Keys

The word "signature" is sometimes used loosely in product documentation to refer to HMAC. Cryptographically, HMAC is a message authentication code using a shared secret key, whereas asymmetric digital signatures use a private key to sign and a public key to verify.

| Characteristic | HMAC Signing Secret | Asymmetric Signing Key Pair |
|---|---|---|
| Key generating proof | Shared secret | Private key |
| Verification key | Same shared secret | Corresponding public key |
| Who can create a signature/MAC? | Any party holding the secret | The party holding the private key |
| Who can verify? | Parties holding the secret | Any party with the public key |
| Can be distributed to verifiers without granting signing rights? | No | Yes |
| Suitable for | Webhooks, service-to-service, API requests between parties already sharing a secret | Issuing tokens to many verifiers, code signing, document signing, and public verification |

HMAC provides message authentication and integrity among parties sharing the secret. It does not provide non-repudiation: because every party holding the secret can generate a valid MAC, a MAC alone cannot prove which specific party created the message.

With asymmetric digital signatures, the signer retains the private key; verifiers only need the public key. A certificate can bind the public key to an identity via a CA. Certificates are public data, not signing secrets.

## 3. Is a Signing Secret a Secret or a Key?

A signing secret is both a **secret** by asset classification and a **cryptographic key** by cryptographic function. The two terms emphasize two aspects:

- "Secret" emphasizes that the value must be kept confidential, access-controlled, and tightly distributed.
- "Key" emphasizes that it participates in a cryptographic algorithm and has an algorithm, length, purpose, version, and lifecycle.

Therefore, signing secrets must be managed via a key management workflow: generation, identification, distribution, usage, monitoring, rotation, revocation, and destruction. Simply storing a secret string in a configuration file is not complete lifecycle management.

Do not use the same secret for both HMAC signing and data encryption. The two purposes have different requirements and risks. If multiple keys must be derived from a single master secret, use a properly designed KDF with domain separation to produce distinct keys for each purpose.

## 4. How HMAC Works

HMAC combines a cryptographic hash function with a secret key to produce a MAC. With HMAC-SHA-256, inputs consist of the secret key and the message; the result is a 256-bit tag.

~~~text
tag = HMAC-SHA-256(signing_secret, message)
~~~

The receiver uses the same secret and the exact message to compute the expected tag, then compares it with the received tag. If the message was altered or the secret is incorrect, the tags will normally not match.

HMAC does not encrypt the message. The content remains readable unless another encryption layer is used. HMAC also does not inherently prevent replay: a valid request can be re-sent verbatim if the protocol does not bind timestamps, nonces, sequence numbers, or processed state.

~~~mermaid
flowchart LR
    A[Sender] --> B[Message]
    K[Shared signing secret] --> C[HMAC]
    B --> C
    C --> D[Message + MAC]
    D --> E[Receiver]
    K2[Same signing secret] --> F[Recompute HMAC]
    E --> F
    F --> G{MAC matches?}
    G -->|Yes| H[Accept integrity]
    G -->|No| I[Reject]
~~~

A matching MAC only proves the message was created by a party holding the secret and has not been altered under the HMAC model. The application must still validate business permissions, key owner identity, expiration, replay protection, and request constraints.

## 5. Generating Signing Secrets Securely

Signing secrets should be generated using a CSPRNG, with sufficient length for the algorithm and policy. For HMAC-SHA-256, a 32-byte (256-bit) random key is a common practical choice. Never use passwords, UUIDs not designed as keys, timestamps, or human-invented strings.

Example generating a 32-byte secret in Java:

~~~java
import java.security.SecureRandom;
import java.util.Base64;

public final class SigningSecretGenerator {
    public static byte[] generate() {
        byte[] secret = new byte[32];
        new SecureRandom().nextBytes(secret);
        return secret;
    }

    public static String encode(byte[] secret) {
        return Base64.getEncoder().encodeToString(secret);
    }
}
~~~

Base64 is only an encoding for transport or storage; it does not encrypt or protect the secret. When storing in a secret manager, use the service's protection mechanisms. When delivering the secret to a partner, use an authenticated provisioning channel and never send it over tickets, logs, or regular chat.

Never reuse a single signing secret across multiple customers or multiple environments. Dedicated secrets per integration, tenant, or consumer narrow the blast radius if one party is compromised and support independent revocation.

## 6. Storing and Distributing Signing Secrets

Signing secrets must reside in an access-controlled secret store. Choices depend on the platform and security requirements:

| Storage Location | Characteristics | Required Controls |
|---|---|---|
| Secret manager/vault | Provisions secrets to workloads by identity and policy | Least-privilege IAM, auditing, versioning, rotation, and environment isolation |
| KMS/HSM | Can keep key material non-exportable and execute HMAC/MAC inside the service | Separate MAC/verify permissions, key policies, auditing, and provider integration capability |
| Encrypted configuration | Application decrypts configuration at startup | Protect wrapping keys, file read permissions, logs, and deployment pipelines |
| Environment variable | Simple way to supply configuration to a process | Restrict process environment viewing, crash dumps, diagnostics, and logs |

Never commit secrets to Git, source code, Dockerfiles, image layers, sample config files, or CI logs. Never write secrets to exception messages, tracing spans, telemetry, or debug output.

Secret distribution must define:

- Who the owner is and which parties are allowed to sign/verify.
- Secret ID or key ID and version.
- Permitted HMAC algorithm.
- Environment, tenant, and request scope.
- Activation and expiration times.
- Provisioning channel, receipt confirmation, and revocation workflow.

If the provider supports HMAC via a key handle inside an HSM/KMS, prefer performing operations inside the device to avoid exporting the raw secret. However, verify that the provider supports the required algorithm, operation, and workload authentication method.

## 7. Signing Webhooks with HMAC

Webhooks typically send a payload to a receiver's endpoint. The provider may include a header containing an HMAC tag so the receiver can verify the content. A secure webhook protocol must clearly specify:

- Which secret or key ID is used.
- Which exact bytes are signed: raw request body, timestamp plus body, or a canonical representation.
- HMAC algorithm and tag encoding.
- Header names and parsing rules.
- Handling of timestamps, nonces, and replay protection.
- How secret rotation works during a two-party transition window.

If the provider signs the raw body, the receiver must verify the exact body bytes received before parsing or re-serializing JSON. Parsing and re-serializing can alter whitespace, property ordering, or encoding, resulting in a different HMAC even when the logical data looks identical.

Java example verifying HMAC-SHA-256 on a received payload:

~~~java
import java.security.MessageDigest;
import java.util.Base64;
import javax.crypto.Mac;
import javax.crypto.SecretKey;

public final class WebhookVerifier {
    public static boolean verify(
            byte[] rawBody,
            String suppliedTagBase64,
            SecretKey signingSecret) throws Exception {

        byte[] suppliedTag =
                Base64.getDecoder().decode(suppliedTagBase64);
        if (suppliedTag.length != 32) {
            return false;
        }

        Mac mac = Mac.getInstance("HmacSHA256");
        mac.init(signingSecret);
        byte[] expectedTag = mac.doFinal(rawBody);
        return MessageDigest.isEqual(expectedTag, suppliedTag);
    }
}
~~~

This example assumes the provider signs the raw body and encodes the tag in Base64. In production, handle malformed Base64, duplicate headers, body size limits, key IDs, timestamps, and provider errors. Do not accept an algorithm or encoding chosen by the request if it is not on an allowlist.

The full HMAC-SHA-256 tag length is 32 bytes. If a protocol permits tag truncation, adhere strictly to the agreed length and policy; never truncate tags arbitrarily to save space. Use `MessageDigest.isEqual` to compare two length-checked values, avoiding ordinary string comparisons that may short-circuit at the first differing byte.

## 8. Canonicalization When Signing API Requests

API request signing often needs to sign more components than the body to prevent attackers from altering the method, path, or parameters. Both parties must agree on a canonical request format.

An illustrative structure:

~~~text
HTTP_METHOD
CANONICAL_PATH
CANONICAL_QUERY
CONTENT_HASH
TIMESTAMP
NONCE
KEY_ID
~~~

Then:

~~~text
signature = HMAC-SHA-256(signing_secret, canonical_request)
~~~

Canonicalization rules must be defined precisely:

- Method normalized by a fixed rule, e.g., uppercase.
- Path has consistent percent-encoding and slash-handling rules.
- Query parameters have sorting, encoding, and duplicate-key handling rules.
- Content hash computed over the exact body bytes.
- Timestamp has a consistent format, timezone, and precision.
- Nonce has sufficient entropy or uniqueness and is checked by the server.
- Headers selected for signing must have trimming/whitespace and duplicate-handling rules.

Never sign an arbitrary concatenated string without unambiguous delimiters or encoding. Two distinct messages must never produce the same canonical representation due to field-boundary ambiguity. Length-prefixing, canonical formats, or specification-escaped separators can be used.

The server must reconstruct the canonical request from the actually received request and validated metadata, then verify the MAC. Never trust a canonical string sent by the client without reconstructing it on the server.

## 9. Signing Secrets in JWTs

JWTs can use HMAC algorithms such as `HS256`, `HS384`, or `HS512`. With `HS256`, the same secret is used to sign and verify the JWT. Because every verifier needs the secret, every verifier also has the capability to mint valid tokens.

This creates an important architectural distinction:

- `HS256` suits scenarios where trusted components share the same security domain and sharing signing privileges is acceptable.
- `RS256` or `ES256` uses a private key to sign and a public key to verify; the public key can be distributed to many verifiers without granting token-issuance privileges.
- If using asymmetric algorithms, the private key must be protected in a KMS/HSM or appropriate keystore; the public key can be distributed via JWKS or certificates per the protocol.

When verifying a JWT:

1. Select the algorithm from a server-configured allowlist; never trust the `alg` field declared by the token itself.
2. Select the right key based on trusted issuer, audience, and key ID.
3. Verify the signature/MAC before trusting claims.
4. Validate issuer, audience, expiration, not-before, and required claims.
5. Enforce authorization separately after authentication.

Never share a single `HS256` secret across multiple applications or tenants if those domains are not permitted to issue tokens for one another. If multiple services only need verification, consider asymmetric signatures to avoid broad distribution of signing secrets.

## 10. Replay Protection and Timestamp Verification

A valid HMAC can be replayed. An attacker does not need to know the secret if they capture a valid request and resend it in a context accepted by the server.

Common countermeasures:

- **Timestamp:** sign the timestamp with the request and accept only within a short time window.
- **Nonce:** require a unique nonce per request and track used nonces for an appropriate window.
- **Sequence number:** use monotonically increasing numbers when the protocol is stateful.
- **Idempotency key:** prevent a business operation from being executed multiple times.
- **Expiration:** bound the validity period of a token or message.
- **Request binding:** sign method, path, body hash, audience, or recipient to prevent forwarding requests to another endpoint.

Timestamps alone do not always prevent replay within the allowed window. If a request has financial impact or must not be repeated, server-side nonce/idempotency state is required. Clocks across systems must also be synchronized with clear skew policies.

## 11. Key IDs, Versions, and Multiple Signing Secrets

A system may need multiple secrets simultaneously to support multiple partners, tenants, or rotation periods. Each secret needs a non-secret identifier, such as a key ID.

Metadata attached to a signing key may include:

- Key ID and version.
- Algorithm, e.g., `HmacSHA256`.
- Owner, consumer, or tenant.
- Purpose and permitted request scope for signing.
- Creation time, validity period, and planned retirement time.
- Storage location in secret manager/KMS/HSM.
- Status: active, verify-only, disabled, compromised, or destroyed.

A key ID allows the receiver to select the right secret without trying every key sequentially. A key ID must not be treated as trust proof if the client can specify an arbitrary ID; the server must map the ID to a registered owner, endpoint, tenant, and policy.

Limit the number of keys tried during verification. Do not allow arbitrary requests to force the server to scan an unbounded list of keys, as that can cause excessive load and expand the risk of verifying against the wrong domain.

## 12. Signing Secret Rotation

Rotation replaces an old secret with a new one to limit usage lifetime and meet operational requirements. The workflow must coordinate between the MAC generator and all verifiers.

A rotation workflow with overlap:

1. Generate a new secret via CSPRNG or create a new key object in KMS/HSM.
2. Assign a new key ID/version and configure the algorithm, scope, and activation time.
3. Distribute the new secret over an authenticated channel to authorized parties.
4. Update verifiers to accept the new key; temporarily continue accepting the old key during the overlap period.
5. Switch the signer to use the new key.
6. Monitor requests by key ID to confirm no traffic remains on the old key.
7. Stop verifying with the old key and revoke access rights.
8. Destroy the old secret and its copies per policy.

During the overlap period, the old key should be kept in verify-only state if supported by the protocol and system. Do not allow signers to continue creating new messages with the old key after the cutover time.

An old request cannot be "re-signed" simply by changing its key ID; the old tag was generated from the old secret. If old messages still require verification, the old key must be retained for a controlled retention period or verification proof must be stored by design.

## 13. Handling Compromised Signing Secrets

If a signing secret is exposed, an attacker can forge valid HMACs or valid JWTs within the scope of that secret. Treat this as an authentication incident and re-establish trust.

Response steps:

1. Identify the secret ID/version, owner, applications, tenants, and parties that received the secret.
2. Block or revoke usage rights for the affected secret; for KMS/HSM, disable key operations per procedure.
3. Generate a new secret and distribute it via a secure channel.
4. Switch verifiers and signers to the new key; stop accepting the old key after the defined emergency deadline.
5. Inspect logs to identify anomalous requests, tokens, or webhooks signed with the compromised key.
6. Revoke related tokens or credentials where possible; address affected sessions and business actions.
7. Verify no copies of the secret remain in source, build artifacts, images, backups, or accessible logs.
8. Retain audit and incident evidence without copying the secret into reports.

If a secret is shared across multiple partners, the impact scope is broader and rotation may require multi-party coordination. This is why separate secrets per integration or tenant should be used whenever feasible.

## 14. Authorization and Auditing

Permission to use a signing secret can be equivalent to the power to impersonate a party in the protocol. Therefore, permissions to retrieve the secret and invoke signing operations must be strictly controlled.

- Grant permissions only to authorized workload identities or operators.
- Separate secret administration rights from secret usage rights where the platform supports it.
- Prefer HMAC APIs inside KMS/HSM so applications do not need to read raw key bytes.
- Restrict operations, key IDs, tenants, contexts, and environments.
- Require multi-party approval for high-impact or shared keys.
- Audit principal, key ID, operation, timestamp, and outcome.
- Never log secrets, raw key bytes, passwords, or sensitive payloads in audit logs.
- Monitor unusual signing frequencies, spikes in invalid MACs, and out-of-schedule secret access.

If a service has permission to invoke HMAC on a secret inside a KMS, a compromised process can still abuse the signing API. Non-exportability protects key material from extraction, but does not prevent unauthorized API usage. Service-layer authorization and operation limits remain necessary.

## 15. Signing Secrets vs. Encryption Keys

Signing secrets are used to generate MACs, whereas encryption keys are used to encrypt/decrypt. Even though both are cryptographic keys, the same key should not be reused for both purposes.

| Criterion | HMAC Signing Secret | Encryption Key |
|---|---|---|
| Objective | Authenticate a secret-holding source and detect tampering | Protect data confidentiality |
| Operation | HMAC/MAC | Cipher encryption/decryption |
| What receiver needs | Same secret to verify MAC | Decryption key or corresponding unwrap mechanism |
| Output | Authentication tag | Ciphertext, often with IV/nonce and tag if AEAD |
| Risk if exposed | Can forge messages/tokens within key scope | Can decrypt data or encrypt forged data depending on privileges |

HMAC does not provide confidentiality. If requests contain sensitive information, TLS and potentially application-layer encryption are required. Never use HMAC as a way to encrypt content.

If one master key must produce multiple child keys, use a standard KDF such as HKDF with distinct context/purpose values for signing and encryption. Never simply slice bytes or reuse the same bytes across multiple algorithms.

## 16. Common Mistakes

- **Using a password as a signing secret:** low entropy, easy to guess, and vulnerable to offline cracking.
- **Using short or manually chosen secrets:** insufficient resistance against brute force.
- **Placing secrets in source code or images:** secrets get replicated across repositories and pipelines.
- **Sharing one secret across all tenants:** compromising one tenant affects other tenants.
- **Confusing HMAC with digital signatures:** verifiers holding the secret can also create MACs.
- **Believing HMAC encrypts the payload:** messages remain readable without encryption.
- **Not canonicalizing requests:** sender and receiver sign different representations, or attackers alter unsigned fields.
- **Comparing tags with ordinary string operators:** can introduce a timing side channel.
- **Not checking tag length/encoding:** accepts malformed data or unexpected formats.
- **No replay protection:** valid requests are re-sent to repeat actions.
- **Trusting client-declared key IDs:** can select the wrong key domain or trigger trying many keys.
- **Rotating without overlap or cutover planning:** valid requests are rejected or old keys remain active too long.
- **Deleting old keys before migration completes:** messages/tokens still within their validity window cannot be verified.
- **Assuming an HSM prevents all forgery:** a compromised application can still call signing operations if authorized.

## 17. End-to-End Webhook Flow Example

A provider sends payment event webhooks to a merchant. Both parties have provisioned a dedicated HMAC secret for the integration.

1. The provider constructs the raw JSON body and timestamp.
2. The provider builds the message per specification, e.g., timestamp + delimiter + raw body.
3. The provider computes HMAC-SHA-256 using the integration's secret.
4. The provider sends the body, timestamp, key ID, and tag in headers.
5. The merchant checks which integration the key ID belongs to and retrieves the right secret version.
6. The merchant validates that the timestamp falls within the allowed window.
7. The merchant recomputes the HMAC over the exact bytes and compares the tag in a timing-safe manner.
8. The merchant checks whether the nonce/event ID was already processed and enforces idempotency.
9. Only after MAC and replay checks pass does the merchant parse/authorize event processing.
10. During rotation, both sides distribute the new key, maintain a bounded overlap, cut over, and retire the old key.

If an attacker modifies the amount in the body, the MAC mismatches. If an attacker replays the exact valid request, the MAC still matches; timestamp, event ID, and idempotency state prevent duplicate processing. If the secret is exposed, the attacker can forge webhooks for that integration, requiring immediate revocation and rotation.

## 18. Operational Checklist for Signing Secrets

- [ ] The signing secret is identified as an HMAC/shared secret or an asymmetric private signing key.
- [ ] Purpose, owner, consumers, tenant, and request scope are documented.
- [ ] The secret is generated using a CSPRNG with adequate entropy, not a password.
- [ ] Each integration/tenant/environment has a separate key when blast-radius isolation is needed.
- [ ] The secret is stored in an approved secret manager/KMS/HSM or mechanism.
- [ ] No secrets appear in source, images, CI logs, tickets, chat, or telemetry.
- [ ] HMAC algorithms are fixed by an allowlist and tags are checked for exact length.
- [ ] Canonicalization specifies the exact bytes being signed.
- [ ] Tags are compared using an appropriate timing-safe API.
- [ ] Requests include timestamps, nonces, or idempotency for replay protection.
- [ ] Key IDs are mapped to server-side owners and trust policies.
- [ ] Rotation defines clear versions, overlap, cutover, verify-only, and retirement.
- [ ] Compromise response and secret revocation procedures exist.
- [ ] Audits log key ID/operation/principal without logging secrets or sensitive payloads.
- [ ] Signing secrets are separated from encryption keys and other purposes.

A signing secret is a secret with the authority to create authentication proof for messages or requests. With HMAC, every party holding the secret can both generate and verify MACs, so distributing the secret means distributing signing authority. Secure management requires generating strong random keys, separating by purpose and trust domain, protecting via secret manager/KMS/HSM, verifying messages in canonical form, preventing replay, and rotating on a planned schedule. When many parties need to verify without being granted signing rights, consider asymmetric digital signatures with a privately held signing key and a distributed public key.
