# Weak HMAC Keys and Offline Key Guessing

## 1. Why Are Weak HMAC Keys a Serious Risk?

JSON Web Signature (JWS) can use HMAC to create and verify JWT signatures. With algorithms such as HS256, HS384, and HS512, the issuer and verifier share a symmetric secret. That same secret allows both creating signatures and verifying signatures.

If the HMAC secret is chosen from a guessable password, a short string, or a default value, an attacker can test candidate keys **offline** after obtaining a single signed JWT. They do not need to send millions of requests to the API. For each candidate key, they compute HMAC over the signed portion of the token and compare the result against the signature in the token.

When a candidate key matches, the attacker has recovered the secret capable of producing valid signatures. If the verifier trusts that key, the attacker can mint JWTs with arbitrary claims, within whatever remaining validation rules still apply.

Key points to remember:

- HMAC is secure when the key has sufficient entropy and is well protected.
- Visible string length does not equate to entropy.
- HS512 cannot rescue a weak password key.
- A signed JWT does not encrypt its payload; anyone possessing the token can usually read the header and claims to test candidate keys.
- API rate limits do not slow down offline key guessing.

This article falls under the general **Security - JSON Web Token (JWT)** scope, focusing on weak HMAC key risks, accurate understanding of offline guessing, and defenses, independent of programming language or framework.

## 2. How Does HMAC Work in JWT?

### 2.1. JWS Signing Input

In JWS Compact Serialization, the signed data has the form:

~~~text
BASE64URL(protected-header) + "." + BASE64URL(payload)
~~~

This concatenated string is called the signing input. For HS256, the signature is computed with HMAC-SHA-256 over the signing input and secret key `K`:

~~~text
signature = HMAC-SHA-256(K, signing-input)
~~~

The compact JWT then contains three parts:

~~~text
BASE64URL(header).BASE64URL(payload).BASE64URL(signature)
~~~

Illustrative header example:

~~~json
{
  "alg": "HS256",
  "typ": "JWT"
}
~~~

The header indicates that the declared algorithm is HS256. The verifier must still enforce a system-configured algorithm allowlist; a token must never be allowed to decide which algorithms are accepted.

### 2.2. Same Secret Used for Signing and Verification

HMAC is a symmetric-key message authentication mechanism:

- The issuer holds `K` and uses `K` to generate the MAC.
- The verifier holds the same `K` and uses `K` to recompute the MAC.
- If the recomputed MAC matches the received signature, the message is verified under key `K`.

Important consequence: any component holding `K` can mint JWTs with valid signatures, not merely verify them. Therefore, sharing an HMAC secret across many verifier APIs expands the number of places where tokens could be forged if one service is compromised.

### 2.3. Signatures Do Not Hide the Payload

In a standard JWS, the header and payload are Base64url-encoded rather than encrypted. Anyone obtaining the token can read claims such as issuer, subject, audience, timestamps, and other data.

Because the payload is readable, the attacker already knows the signing input to test against. They do not need to guess hidden payload contents before testing keys; the token itself supplies the signed header and payload.

Never place passwords, API secrets, or unnecessary sensitive data into a JWT. If payload confidentiality is required, evaluate JWE or an appropriate data-protection mechanism; encrypting the payload does not replace using a strong signing key.

## 3. How Does Offline HMAC Key Guessing Work?

### 3.1. Conditions Needed to Test Candidate Keys

An offline key-guessing effort typically requires:

1. A valid HMAC-signed JWT/JWS generated with the target key.
2. The token's header and payload to reconstruct the signing input.
3. The observed signature for comparison.
4. A set of candidate keys, such as common passwords, default strings, product names, or patterned variants.

The attacker does not need permission to call the token endpoint or access the verification API. They can test each candidate locally on their own hardware.

### 3.2. Conceptual Verification Idea

Logical workflow:

~~~text
signing_input = encoded_header + "." + encoded_payload
observed_signature = signature_from_token

for each candidate_key:
    candidate_signature = HMAC(candidate_key, signing_input)
    if constant_time_compare(candidate_signature, observed_signature):
        candidate_key matches the token
~~~

This describes the underlying principle for understanding and defense, not an exploitation guide for a specific system. Each candidate requires only one local HMAC computation and comparison. No server-side rate limit or account lockout slows down this loop.

### 3.3. Why Is Only One Token Needed?

A single token provides the signing input and corresponding MAC. The attacker can check whether a candidate key reproduces that signature. Additional tokens can help confirm a candidate, yet calling the issuer is unnecessary for the core check.

If a weak key signs many tokens, obtaining just one token may be enough to test candidate lists. Once the key is recovered, the attacker can mint new tokens rather than merely modifying old ones.

### 3.4. Why Is This an Offline Attack?

In an online attack, the attacker sends each attempt to a service and relies on service responses. The service can enforce rate limits, anomaly detection, or account lockouts.

In an offline attack:

- HMAC computation happens locally.
- The API never receives individual guesses.
- There are no error responses to monitor.
- Work can be parallelized across multiple cores or machines.
- Speed depends primarily on hardware, algorithm, and per-guess cost.

Accordingly, the primary defense is making the key practically unguessable rather than relying on endpoint rate limits.

## 4. Passwords Are Not Suitable HMAC Keys

### 4.1. Length and Entropy Are Different Concepts

A string with many characters can still have low entropy if generated by predictable patterns or drawn from a dictionary. For example:

| Value style | Characteristics | Risk |
| --- | --- | --- |
| Product or company name | Contextually guessable | Likely present in candidate lists |
| Common password | Chosen by many people | Available in dictionaries |
| Patterned passphrase | Long yet easily inferred | Small effective search space |
| Random string generated by a CSPRNG | No predictable structure | Entropy close to the generated random bit count |

Do not judge a key solely by character count. Evaluate how the key was generated and its actual bits of entropy.

### 4.2. Why Is Using a Password as a Secret Dangerous?

Human passwords are usually chosen to be memorable. People gravitate toward words, names, dates, keyboard patterns, or familiar substitutions. Those choices produce skewed distributions; an attacker can test high-probability candidates first.

An HMAC key must be a machine secret generated randomly with ample entropy. A memorable string—even with prefixes/suffixes or letter-to-digit substitutions—is not equivalent to a random key.

### 4.3. Increasing the Algorithm Output Size Cannot Fix a Weak Key

HS256, HS384, and HS512 use different HMAC output sizes, yet security still depends on the key. Using HS512 with a weak password does not turn that password into a 512-bit secret.

A longer MAC output cannot compensate for a key drawn from a small choice space. If an attacker guesses the key, they can compute a valid MAC under whichever algorithm was used.

## 5. HMAC Key Length Requirements Under JWA

RFC 7518 specifies minimum key sizes for HMAC algorithms in JSON Web Algorithms:

| Algorithm | Hash function | Minimum key size per JWA |
| --- | --- | --- |
| HS256 | SHA-256 | 256 bits |
| HS384 | SHA-384 | 384 bits |
| HS512 | SHA-512 | 512 bits |

These sizes are the minimum key requirements for the respective algorithms. Keys should be generated from a cryptographic random source with at least the corresponding amount of entropy, rather than taking a password and padding characters to reach the length.

For instance, 32 independent random bytes provide 256 bits of entropy before encoding into a string representation. If encoded as Base64url, the resulting string exceeds 32 characters without adding entropy; the entropy still comes from the original 32 bytes.

### 5.1. String Length Does Not Prove Strength

Avoid:

- Using a memorable sentence as an HS256 key simply because it exceeds 32 characters.
- Appending zeros or fixed characters to a password to reach 256 bits.
- Using a plain hash of a password as the key without addressing the original entropy.
- Reusing a single short secret across HS256, HS384, and HS512.
- Treating the algorithm name as proof that the key was generated properly.

### 5.2. Can a KDF Solve a Weak Password?

Password KDFs such as PBKDF2, scrypt, or Argon2 are designed to slow down password verification. They can increase per-guess cost when a system must process user-supplied secrets, but they do not create new entropy out of a weak password.

Do not invent custom schemes to turn user passwords into JWT HMAC keys. Generate HMAC keys with a CSPRNG per algorithm requirements. If a special requirement forces key derivation, it requires an independently reviewed cryptographic design, a suitable KDF, and output satisfying JWA key requirements; a KDF does not replace a strong secret source.

## 6. Examples of Weak Keys and Properly Generated Keys

### 6.1. Examples of Values Not to Use

The following values illustrate risky choices and must never be used as secrets:

~~~text
secret
password
company-name-2026
jwt-signing-key
welcome-to-our-service
<human-chosen-password-string>
~~~

They may appear in dictionaries, sample configuration docs, or organizational guesses.

### 6.2. Conceptual Key Generation Workflow

For HS256, a conceptual workflow is:

1. Use a trusted platform's cryptographic random number generator (CSPRNG).
2. Generate at least 32 independent random bytes.
3. Store the key bytes in a secret manager or suitable secret vault.
4. Provide the key only to the issuer and verifiers that genuinely require HMAC verification.
5. Never write keys into source code, repositories, build images, or logs.
6. Rotate keys through a versioned process with clear transition windows.

For HS384 and HS512, minimum key sizes are 48 bytes and 64 bytes respectively under JWA requirements.

If using a key-generation tool, ensure it invokes a CSPRNG and outputs the exact number of random bytes, rather than producing a random-looking string from timestamps or a non-cryptographic generator.

## 7. Consequences When an Attacker Recovers the Key

Once an attacker recovers the HMAC key, they can mint new JWTs with signatures accepted by verifiers still trusting that key. Depending on the system, consequences can include:

- Choosing arbitrary subject or client claims.
- Setting the audience to any API sharing the same secret.
- Asserting custom scopes, roles, or permissions.
- Setting issuance and expiration times acceptable to the verifier.
- Forging tokens across multiple services if those services share the key.
- Maintaining access with newly forged tokens even after old tokens are individually revoked.

Actual impact depends on resource-server verification policies. If an API properly validates issuer, audience, timestamps, token type, and additional authorization rules, some forged tokens may be blocked. Still, once an attacker holds the signing key, the signature is no longer reliable evidence distinguishing legitimate issuer-minted tokens.

### 7.1. Time Claims Cannot Rescue a Guessed Key

Validating `exp`, `nbf`, and `iat` remains necessary, yet it does not address the attacker's ability to sign with the recovered key. The attacker can set time claims within whatever window the verifier permits.

Short lifetimes shrink the usability window of validly issued stolen tokens, but they do not restore trust in a compromised key. Once a key is guessed or leaked, rotate it and stop accepting signatures under the affected key.

### 7.2. Sharing HMAC Secrets Increases Blast Radius

With HMAC, every verifier must know the secret to verify signatures. Consequently, every verifier also possesses signing capability. If multiple APIs, environments, or organizations share a single secret:

- One compromised API can expose the key used by other APIs.
- Test environments can become a leak path for production keys.
- Revoking a single key impacts multiple services.
- Attributing which component created a forged token becomes difficult.

Limit sharing by using distinct keys per issuer, environment, service group, or purpose where architecture permits.

## 8. Defenses at Key Generation and Management Layers

### 8.1. Generate Keys with a CSPRNG

- Generate keys using the OS cryptographic RNG or a trusted HSM/secret manager.
- Meet the minimum key size required by the JWA algorithm.
- Never use passwords, dictionary words, organization names, timestamps, or default strings.
- Never reuse keys across production, staging, development, and test.
- Never reuse one key across unrelated cryptographic purposes.

### 8.2. Secret Storage and Distribution

- Store secrets in a secret manager or key management system with access control.
- Restrict read access under least privilege.
- Encrypt secrets at rest and protect key distribution channels.
- Never hardcode secrets in source code, sample configs, container images, or pipeline logs.
- Never paste secrets into tickets, chats, guides, or uncontrolled logged environment variables.
- Audit key reads, creation, rotation, and revocation.

### 8.3. Separate Keys by Environment and Scope

Each environment should have independent keys. Never share HMAC keys across:

- Development and production.
- Staging and production.
- Tenants outside a shared trust domain.
- Independent issuers.
- APIs with distinct security boundaries unless clearly justified.

Key isolation limits incident blast radius and enables selective revocation.

## 9. Defenses at the JWT Verification Layer

Strong keys are foundational, yet verifiers must still validate tokens in context:

1. Configure an algorithm allowlist; if an endpoint supports only HS256, accept only HS256.
2. Never choose the verification algorithm by blindly trusting the `alg` header in the token.
3. Verify the signature with the exact key bound to the issuer and algorithm.
4. Validate `iss` and `aud` against configured values.
5. Validate `exp`, `nbf`, `iat`, and maximum token age.
6. Validate `typ` or token type per profile if used by the system.
7. Validate scopes, permissions, and required claims.
8. Never share a loose validator across ID tokens, access tokens, and assertions.

These checks curb out-of-context token misuse. They do not substitute for strong keys: an attacker holding the HMAC secret can produce valid signatures and attempt to satisfy all claims expected by the verifier.

## 10. When Should Asymmetric Signatures Be Considered?

With HMAC, every verifying party must hold the same signing-capable secret. When multiple resource servers or multiple organizations need to verify tokens without being allowed to mint them, asymmetric signatures may be a better fit:

| Criterion | HMAC (`HS*`) | Asymmetric signatures (`RS*`, `ES*`, `PS*` per profile) |
|---|---|---|
| Signing key | Shared secret | Issuer private key |
| Verification key | Same secret as signing key | Corresponding public key |
| Can the verifier self-sign tokens? | Yes, since it holds the secret | No, if it holds only the public key |
| Key distribution | Must protect the secret at every verifier | Public key can be distributed via JWKS |
| Impact if a verifier is compromised | May leak signing capability | Leaking a public key does not allow signing |
| Operations | Manage shared secrets | Protect private key and distribute/rotate public keys |

Asymmetric signatures are not automatically safe if private keys are weak, leaked, or verifiers are misconfigured. However, they eliminate the need to distribute a signing-capable secret to every resource server.

## 11. Responding When a Weak or Guessed HMAC Key Is Suspected

If a secret is found to be a password, default string, of unknown entropy, or potentially leaked, treat trust in signatures from that key as compromised.

Response steps:

1. **Scope the impact:** identify which issuers, algorithms, environments, APIs, and tokens use the secret.
2. **Generate a new key:** produce a random key with a CSPRNG meeting the JWA minimum size.
3. **Switch the issuer to the new key:** start signing new tokens with the new secret.
4. **Stop trusting the old key:** if key recovery is suspected, do not keep trusting the old key until old tokens expire if doing so lets attackers continue forging tokens.
5. **Invalidate related credentials:** revoke sessions, refresh tokens, or token state according to system capabilities.
6. **Force re-authentication/re-issuance:** require clients to obtain fresh credentials when necessary.
7. **Review logs and events:** look for anomalous tokens, privilege changes, unusual access sources, and signs of secret access.
8. **Audit key storage locations:** secret managers, CI/CD, repositories, backups, images, and logs.
9. **Verify all verifiers:** confirm every API has stopped accepting the old key.

Overlap of old and new HMAC keys during routine rotation is appropriate only while the old key remains trustworthy. When the old key is suspected of having been guessed, any overlap window is also a window in which attackers can keep signing forged tokens.

### 11.1. Role of `kid` in Rotation

The `kid` header can help the verifier select a key version. `kid` is not a secret and does not prove key strength. The verifier must map `kid` to a configured trusted key; never use `kid` to fetch or trust an arbitrary key.

With HMAC, distributing the new secret to verifiers must be protected. Never publish HMAC secrets in a public JWKS; a JWKS may contain symmetric keys in certain protected internal contexts, but secrets must never be exposed to parties lacking signing authority.

## 12. Common Misconceptions

| Misconception | Reality |
| --- | --- |
| Longer secrets are always stronger | Strength depends on entropy and generation method, not character count alone |
| HS512 is always safer than HS256 | A weak key remains weak even with a larger hash output |
| Signed JWTs encrypt the payload | Standard JWS only signs; the payload is readable |
| API rate limits stop HMAC brute-forcing | Key guessing can run offline without calling the API |
| Hashing a password once makes a strong key | Hashing adds no entropy to a weak password |
| Appending fixed padding makes a secret 256-bit strong | Padding adds zero real entropy |
| `jti` or `exp` stops an attacker from signing forged tokens | An attacker holding the key can set fresh `jti` and `exp` values |
| Only the issuer needs the HMAC secret | Every HMAC verifier also needs the secret and can sign |
| Changing `kid` is enough to revoke an old key | Verifiers must stop trusting the old key; `kid` is only an identifier |
| A compromised key can be kept until old tokens expire | Attackers can continue minting fresh tokens during that window |

## 13. HMAC Key Assessment Checklist

### Key Generation

- [ ] Keys are generated via a CSPRNG or appropriate HSM.
- [ ] HS256 uses at least 256 bits; HS384 at least 384 bits; HS512 at least 512 bits.
- [ ] Keys possess entropy matching the required size, not just character count.
- [ ] No human passwords, default strings, or guessable data are used.
- [ ] Secrets are never shared across unrelated environments or trust domains.

### Storage and Distribution

- [ ] Secrets reside in a controlled secret management system.
- [ ] Secret read permissions follow least privilege.
- [ ] Secrets are never hardcoded or committed to repositories.
- [ ] Secrets do not appear in logs, tickets, chats, or build images.
- [ ] Access to and changes of keys are audited.
- [ ] Backup/recovery and rotation procedures are in place.

### Verification and Response

- [ ] Verifiers enforce an algorithm allowlist.
- [ ] Issuer, audience, timestamps, and token type are validated.
- [ ] HMAC secrets are distributed only to components that truly require them.
- [ ] A key-revocation plan exists, including verifying all verifiers drop the old key.
- [ ] Procedures cover revoking tokens/sessions/refresh credentials on key compromise.
- [ ] Switching to asymmetric signatures is evaluated when many verifiers exist.

## 14. Conclusion

Weak HMAC keys enable offline guessing: once an attacker obtains a signed JWT, they can locally compute HMAC for candidate keys and compare against the signature without ever calling the API. If they guess the secret, they can mint new JWTs with signatures valid for any verifier still trusting that key.

The core defense is generating keys via a CSPRNG with entropy and minimum size meeting JWA requirements, never using passwords as secrets, protecting and isolating keys, restricting algorithms, and maintaining rotation/revocation procedures. When multiple resource servers need verification without issuance rights, asymmetric signatures reduce secret-sharing blast radius.

**An HMAC signature is trustworthy only when the key is genuinely secret and sufficiently strong.** Token lifetimes, rate limits, or upgrading HS256 to HS512 cannot compensate for a guessable key.

## Standards for Further Reading

- [RFC 7515 — JSON Web Signature (JWS)](https://www.rfc-editor.org/rfc/rfc7515): signing input and JWS structure.
- [RFC 7518 — JSON Web Algorithms (JWA), Section 3.2](https://www.rfc-editor.org/rfc/rfc7518#section-3.2): key size requirements for HMAC SHA-2.
- [RFC 7519 — JSON Web Token (JWT)](https://www.rfc-editor.org/rfc/rfc7519): JWT structure and registered claims.
- [RFC 8725 — JSON Web Token Best Current Practices, Section 3.5](https://www.rfc-editor.org/rfc/rfc8725#section-3.5): requirements for sufficiently strong keys.
- [RFC 2104 — HMAC: Keyed-Hashing for Message Authentication](https://www.rfc-editor.org/rfc/rfc2104): HMAC fundamentals.
- [NIST SP 800-57 Part 1](https://csrc.nist.gov/pubs/sp/800/57/pt1/r5/final): cryptographic key management guidelines.
