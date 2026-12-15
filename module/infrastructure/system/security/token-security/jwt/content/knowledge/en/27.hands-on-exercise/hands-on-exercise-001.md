# Inspecting a Sample JWT and Distinguishing Readable Content from Verified Content

## Exercise Objectives

After completing this exercise, you will be able to:

- Identify the compact serialization structure of a JSON Web Token (JWT) in JWS format.
- Base64URL-decode the header and payload, and explain why this operation does not prove the token is valid.
- Verify the signature over the exact signed byte sequence and understand the role of the verification key.
- Distinguish three outcomes: readable content, valid signature, and a token permitted for use in a specific context.
- Recognize common mistakes such as trusting claims before verification, trusting the self-declared algorithm in the token, or treating a valid signature as sufficient to grant authorization.

This lesson belongs to the **Security - JSON Web Token (JWT)** module, **Comprehensive Hands-on Exercises** chapter. The operations and principles apply at the protocol level, independent of Java, Spring, or any specific framework.

## 1. Preparation: What Kind of JWT Are We Inspecting?

A JWT is a format for representing claims. A JWT can be protected with JWS (for signing or integrity verification) or JWE (for encryption). This exercise uses a **JWS compact** JWT, which has three parts separated by periods:

```text
BASE64URL(protected-header).
BASE64URL(payload).
BASE64URL(signature)
```

In a JWS compact token:

1. The first part is the protected header, describing metadata such as the algorithm and content type.
2. The middle part is the payload, containing the claims.
3. The final part is the signature or authentication value computed using the chosen algorithm.

The header and payload are Base64URL-encoded for convenient transport. Base64URL is only a data representation format, not secret encryption. Anyone holding the token can usually decode the first two parts without needing a key.

A JWS signature is computed over the signing input with the exact form:

```text
ASCII(BASE64URL(protected-header) + "." + BASE64URL(payload))
```

Therefore, changing even a single byte in the header or payload usually causes the signature to no longer match. The signature part is not directly human-readable JSON content; checking it requires performing a verification operation appropriate for the algorithm and key.

> **Scope:** A JWE compact JWT typically has five parts, in which the content is encrypted and cannot be read like a JWS payload without decrypting using the appropriate key. Do not apply the conclusion "a JWT payload is always readable" to all JWTs; the conclusion here applies specifically to the JWS used in this exercise.

## 2. Exercise Data

Use the following sample token. This is a public test example in JWS format, not an active credential:

```text
eyJ0eXAiOiJKV1QiLCJhbGciOiJIUzI1NiJ9.eyJpc3MiOiJqb2UiLCJleHAiOjEzMDA4MTkzODAsImh0dHA6Ly9leGFtcGxlLmNvbS9pc19yb290Ijp0cnVlfQ.dBjftJeZ4CVP-mB92K27uhbUJU1p1r_wW1gFWFOEjXk
```

The key used to verify the HMAC signature in this fixture is 32 bytes, where each byte has the hex value `0b`:

```text
0b 0b 0b 0b 0b 0b 0b 0b
0b 0b 0b 0b 0b 0b 0b 0b
0b 0b 0b 0b 0b 0b 0b 0b
0b 0b 0b 0b 0b 0b 0b 0b
```

The header declares `HS256`, which is HMAC with SHA-256. In this exercise, the preconfigured expected algorithm is `HS256`; do not take the `alg` value from the token as the sole decision for the verifier.

**Key usage warning:** The key above is solely for a public example. Because both the key and token have been published, never use them in production, do not use sample keys to sign real tokens, and do not infer production key selection rules from this fixture.

## 3. Step 1 — Split the Three Parts and Decode Header/Payload

Split the token at the period (`.`). For a valid JWS compact token, there must be exactly three parts. After splitting:

| Part | Decoded Value | Initial Meaning |
|---|---|---|
| Header | `{"typ":"JWT","alg":"HS256"}` | The token self-declares its type and algorithm |
| Payload | `{"iss":"joe","exp":1300819380,"http://example.com/is_root":true}` | Claims inserted by the token creator |
| Signature | Binary byte sequence | Value to be verified using the appropriate algorithm and key |

The first two strings use Base64URL. The basic decoding process is:

1. Convert `-` to `+` and `_` to `/` to map to the corresponding Base64 alphabet.
2. Append `=` padding characters if needed so the length is divisible by 4.
3. Base64-decode and interpret the resulting bytes as UTF-8 for JSON.

For example, the decoded header indicates `alg` is `HS256`. This information is only data provided by the token creator. The header itself does not prove that the token was signed with HS256, that the signature matches, or that the sender has authority to issue tokens.

The payload is also merely readable data. The `iss` claim having the value `joe` does not itself prove the issuer is `joe`; the custom claim `http://example.com/is_root` having the value `true` does not itself grant administrative privileges. Before verification and policy enforcement, all claims in a token must be treated as untrusted input.

### Key Observations

- Reading `{"alg":"HS256"}` does not mean the signature has been checked.
- Reading `{"iss":"joe"}` does not mean the issuer is trusted.
- Reading `{"exp":...}` does not mean the token is still valid.
- Reading a role or permission claim does not mean the application must grant that permission.

## 4. Step 2 — Understand Exactly What Data Is Verified

For a JWS using HMAC SHA-256, the verifier recomputes the MAC from the signing input and the known secret key, then compares the result with the signature in the token. Conceptually:

```text
signing_input = encoded_header + "." + encoded_payload
expected_mac  = HMAC-SHA-256(secret_key, ASCII(signing_input))
valid         = constant_time_equal(expected_mac, decoded_signature)
```

Points to note:

1. The input consists of the two original Base64URL parts joined by an ASCII period. Do not decode the JSON and re-serialize it before computing the MAC.
2. JSON property order, whitespace, escaping, and every byte of the encoded strings can affect the signature.
3. The signature in the token must be Base64URL-decoded into bytes before comparison.
4. Comparing authentication values should use a constant-time comparison provided by a cryptographic library to limit timing side-channel leaks.
5. Allowed algorithms and key types must come from the application's trusted configuration. Do not let the token choose an algorithm outside policy.

With HS256, both the signer and the verifier possess the same secret key. Therefore, any party holding the key can generate a valid MAC. When verification via a public key is needed without granting signing capability to the verifier, systems typically use an appropriate asymmetric signature algorithm, such as a supported and securely configured algorithm from the RSA, ECDSA, or EdDSA family.

A valid signature only indicates that the protected data matches the verification key under the chosen algorithm. What "who signed it" means still depends on how that key is distributed, bound to an issuer identity, and trustworthily managed.

## 5. Step 3 — Run an Illustrative Verification Check

The following Python snippet uses the standard library to illustrate reading the fixture and verifying HMAC. Python is only an exercise tool; the same workflow can be implemented in any language with an appropriate JWT/cryptography library.

```python
import base64
import hashlib
import hmac
import json
from datetime import datetime, timezone

TOKEN = (
    "eyJ0eXAiOiJKV1QiLCJhbGciOiJIUzI1NiJ9."
    "eyJpc3MiOiJqb2UiLCJleHAiOjEzMDA4MTkzODAs"
    "Imh0dHA6Ly9leGFtcGxlLmNvbS9pc19yb290Ijp0cnVlfQ."
    "dBjftJeZ4CVP-mB92K27uhbUJU1p1r_wW1gFWFOEjXk"
)

EXPECTED_ALGORITHM = "HS256"  # Trusted policy for this exercise
SECRET_KEY = bytes([0x0B]) * 32  # Public test key only


def b64url_decode(segment: str) -> bytes:
    alphabet = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789-_"
    if not segment or any(char not in alphabet for char in segment):
        raise ValueError("Invalid Base64URL segment")
    padded = segment + "=" * (-len(segment) % 4)
    return base64.b64decode(padded, altchars=b"-_", validate=True)


parts = TOKEN.split(".")
if len(parts) != 3:
    raise ValueError("JWS compact must have exactly three parts")

header_b64, payload_b64, signature_b64 = parts
header = json.loads(b64url_decode(header_b64))
claims = json.loads(b64url_decode(payload_b64))

print("Header:", header)
print("Payload:", claims)

# Select algorithm according to configured allowlist, not arbitrary value from token.
if header.get("alg") != EXPECTED_ALGORITHM:
    raise ValueError("Algorithm is not in allowed policy")

signing_input = (header_b64 + "." + payload_b64).encode("ascii")
expected_mac = hmac.new(SECRET_KEY, signing_input, hashlib.sha256).digest()
received_mac = b64url_decode(signature_b64)
signature_valid = hmac.compare_digest(expected_mac, received_mac)
print("Signature valid:", signature_valid)

if not signature_valid:
    raise ValueError("Invalid signature")

now = int(datetime.now(timezone.utc).timestamp())
expired = "exp" not in claims or now >= claims["exp"]
print("Expired or missing exp:", expired)
```

Expected output when running with the intact fixture:

```text
Header: {'typ': 'JWT', 'alg': 'HS256'}
Payload: {'iss': 'joe', 'exp': 1300819380, 'http://example.com/is_root': True}
Signature valid: True
Expired or missing exp: True
```

`exp` in the example is a timestamp from 2011, so the sample token is expired at the current time. This is intentional in the exercise: **a signature can be cryptographically valid while the token must still be rejected due to time claims**. Signature verification results do not replace claim validation.

The code above only illustrates an HMAC check for the fixture. It is not a production JWT verifier: it does not fully validate issuer, audience, token type, claim policy, size limits, parser rules, or other operational requirements. In real applications, use a maintained JWT library and configure the verifier with an explicit policy; do not build a full verifier from sample code.

## 6. Step 4 — Modify Data and Observe the Results

Keep the test key unchanged and perform each modification separately. For each case, record whether you can still read the payload and whether the signature remains valid.

| Test | Modification | Can Read Header/Payload? | Expected Verification Result |
|---|---|---|---|
| A | Use original token | Yes | Valid signature with fixture key |
| B | Change `iss` from `joe` to `mallory`, re-encode payload with Base64URL, keep old signature | Yes | Invalid signature |
| C | Keep header and payload, modify one character of the signature | Yes | Invalid signature |
| D | Change `alg` to `none` while keeping the other parts | Yes | Rejected by allowlist before verification |
| E | Keep original token | Yes | Valid signature, but `exp` claim is expired |

### Explanation of Results

- **Test B:** The new payload is still valid Base64URL-encoded JSON, so an observer can still read `iss: mallory`. However, the old signature was created for the old payload. The verifier computes the MAC over the new signing input and gets a different result.
- **Test C:** The signature is an input to the comparison operation. Even a small change typically causes the MAC not to match.
- **Test D:** The header is untrusted data. If a verifier allows a token to switch itself to `none` or another algorithm outside the allowlist, an attacker can exploit flaws in the verification policy.
- **Test E:** Signature verification does not evaluate whether the token is still within its validity window. After verifying the signature, the application must still check `exp` and required claim conditions.

When creating a replacement payload, preserve the compact structure and re-encode the payload part using unpadded Base64URL. You do not need to generate a new signature for Tests B and C; the goal is to observe the verifier rejecting modified data.

## 7. Step 5 — Distinguish Three Conclusion Layers

An authentication system needs to separate at least three evaluation layers:

```mermaid
flowchart TD
    A[Receive token from untrusted source] --> B[Parse structure and decode]
    B --> C[Header and payload readable]
    C --> D[Check algorithm against allowlist and verify signature]
    D --> E{Signature valid?}
    E -- No --> X[Reject token]
    E -- Yes --> F[Validate issuer, audience, time, and claim policy]
    F --> G{All conditions met?}
    G -- No --> X
    G -- Yes --> H[Accept token in proper context]
```

| Layer | Question | What Can Be Concluded |
|---|---|---|
| Parsing/decoding | Is the data properly formatted and readable? | Header/payload can be interpreted; no guarantee of origin or integrity yet |
| Cryptographic verification | Does the signature/MAC match the data and trusted key? | Protected data matches the key under the configured algorithm |
| Claim and context validation | Do issuer, audience, time, token type, and application policy pass? | The token can be accepted for the intended purpose under evaluation |

Even when all three layers pass, granting permission for a specific operation still requires the application's authorization policy. Authenticating a token and deciding what a user is allowed to do are two related but distinct decisions.

## 8. Claim Checks Required After a Valid Signature

After verifying the signature with a trusted key and allowed algorithm, the application must validate claims according to the token's security contract:

| Claim/Condition | How to Evaluate |
|---|---|
| `iss` | Must match the configured trusted issuer exactly; do not trust an issuer merely because the token declares it |
| `aud` | Must contain the identifier of the intended receiving resource/server when policy requires audience |
| `exp` | Current time must be before expiration, applying a small, explicitly defined clock skew if needed |
| `nbf` | Do not accept before the token's not-before time, except within policy-bounded clock skew |
| `iat` | Can be used to verify the token was issued within a reasonable timeframe; does not itself prove the token is still valid |
| `sub` | Interpret subject in the context of the issuer and token type; do not assume this value is a global identifier |
| Custom claims | Use only when issuer, audience, token type, and claim semantics have been defined, verified, and permitted |

Claims may be optional by standard or profile, but the application must clearly specify which claims are required for its token type. Do not automatically accept a token missing critical claims just because a library does not raise an error. At the same time, avoid using a single token for multiple purposes without clear differentiation rules; check `typ`, audience, issuer, and profile-specific distinguishing claims as appropriate.

## 9. Mistakes to Avoid When Inspecting JWTs

1. **Treating Base64URL as secret encryption:** Anyone holding a JWS can read the header and payload unless a separate encryption layer is used.
2. **Trusting the payload before verification:** An attacker can craft JSON with `role: admin`, a forged `iss`, or arbitrary expiration times.
3. **Trusting the `alg` declared by the token:** Algorithms must be restricted by application configuration and the corresponding key type.
4. **Checking only the signature:** A valid signature does not guarantee the token is unexpired, has the right issuer or audience, or fits the intended purpose.
5. **Re-serializing JSON before verifying:** Modifying bytes of the header/payload alters the signing input; verification must run over the exact segments received.
6. **Using test keys in production:** Public or weak keys defeat the purpose of verification.
7. **Confusing HMAC with asymmetric signatures:** With HMAC, a verifier holding the secret key also has the capability to forge MACs.
8. **Pasting real tokens into public decoder websites:** Tokens may contain personal data, access permissions, or session details; only analyze synthetic fixtures or use approved environments.
9. **Logging full tokens:** Logs should avoid storing bearer tokens and secret data; if investigation is needed, use correlation identifiers or redacted records.

## 10. Self-Assessment Exercises

Answer these before viewing the suggested answers:

1. Why can someone without the key still read `iss` in the sample JWS?
2. Does reading `alg: HS256` prove the token was signed with HS256?
3. If `iss` is changed to `mallory` and the payload is re-encoded, why is the payload still readable while the signature is no longer valid?
4. If the verifier successfully verifies the signature, why must the sample token still be rejected?
5. With HS256, why must every service holding the verification key also be protected like a party with token-signing authority?
6. If a token has a valid signature but `aud` does not contain the current resource, should the resource accept the token? Why?
7. If a JWE token has five parts, can the payload decoding procedure of a three-part JWS be applied directly?

### Suggested Answers

1. Because the header and payload of a JWS compact token are only Base64URL-encoded, not encrypted for confidentiality.
2. No. `alg` is data inside the protected header; the verifier must compare it against a trusted allowlist and perform actual verification.
3. Base64URL only re-encodes the data, so the new payload remains readable. The old signature is bound to the old signing input, so the MAC does not match the new signing input.
4. Because the fixture's `exp` claim is in the past. A valid signature does not make an expired token valid again.
5. Because HS256 uses a shared secret key for both signing and verification. Any party holding the key can generate valid MACs.
6. No, if policy requires audience to contain that resource. The token may have been issued for a different service and must not be used cross-purpose.
7. No. A JWE compact token has a different structure and decryption process; all five parts must be processed according to JWE rules with the appropriate key.

## 11. Exercise Completion Checklist

- [ ] Split the three parts of a JWS compact token correctly.
- [ ] Base64URL-decoded the header and payload.
- [ ] Explained why readable claims do not prove claims are trustworthy.
- [ ] Correctly identified the signing input as the first two segments joined by a period.
- [ ] Verified HMAC using the fixture key and constant-time comparison.
- [ ] Caused signature verification to fail when modifying the payload or signature.
- [ ] Explained why `alg` must be restricted using an allowlist.
- [ ] Distinguished a valid signature from an unexpired token with the right audience/issuer.
- [ ] Avoided using fixture keys or tokens in real environments.

## Conclusion

Inspecting a JWT demonstrates that readable data and protected data are two separate concerns. With JWS compact tokens, Base64URL makes the header and payload readable, but provides neither confidentiality nor authenticity. Only after the verifier checks the signature over the exact signing input using an allowed algorithm and trusted key does the application have a basis to trust data integrity. Even then, issuer, audience, expiration, token type, and claim policies must still be validated before accepting a token in a specific context.
