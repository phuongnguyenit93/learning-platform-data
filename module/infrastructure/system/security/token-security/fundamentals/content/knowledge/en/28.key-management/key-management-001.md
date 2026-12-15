# Generating a signing key

## Learning Objectives

After this lesson, you will be able to:

- Explain what a **signing key** is used for when an Authorization Server (AS) signs a JWT/JWS, and distinguish between a **signing key**, a **verification key**, an **encryption key**, and a **MAC secret**.
- Choose between **HMAC/HS256** or **asymmetric digital signatures RS256/PS256/ES256/EdDSA** based on trust boundaries, cryptographic policy, and system support.
- Understand why keys must be generated using a **cryptographically secure random number generator (CSPRNG)** or a key-generation service in an **HSM/KMS**, rather than using passwords, timestamps, UUIDs, or unsuitable pseudo-random generators.
- Generate test keys for HMAC-SHA256, RSA, EC P-256, and Ed25519 using Java JCA, while understanding the limitations of local examples compared to production.
- Plan **key size/curve, key usage, alg allowlist, key ID (kid), issuer binding, activation time, expiry/retirement, and rotation**.
- Know to publish only the **public key** as a JWKS for RS; never expose the private key or symmetric HMAC secret.
- Design provisioning/backup/restore, operator authorization, auditing, and **least privilege** for key generation and usage operations.
- Test tokens signed with a new key, key lookup via trusted JWKS, signature errors, and cross-token/cross-issuer confusion.
- Describe how to respond when a signing key is compromised, how key rotation affects unexpired JWTs, and JWKS caching risks.
- Use comparison tables, Mermaid diagrams, Java code, and checklists to implement a signing key generation workflow for token security.

## 1. Where does the signing key sit in a token system?

A **signing key** is cryptographic material used by an authorized entity to create an **authentication tag or digital signature** for a token. In OAuth 2.0/OIDC, an Authorization Server or OpenID Provider typically issues a JWT/JWS containing claims such as issuer, audience, subject, scope, and expiration.

~~~text
AS checks grant and authorization policy
    -> AS constructs JWS protected header and payload
    -> Signing service uses signing key to create signature
    -> AS returns signed access token/ID token matching profile
    -> Client presents access token to Resource Server
    -> Resource Server verifies signature using trusted verification key
    -> Resource Server checks issuer, audience, exp, scope, and permission
~~~

**A valid signature alone does not prove a token is permitted for every API.** It protects the signed content under a trusted key. The Resource Server must still verify the token's permissions on the specific resource.

### Distinguishing key types

| Material Type | Purpose | Should it be public? |
| --- | --- | --- |
| **HMAC signing secret** | Signs/verifies JWS HS256 using a symmetric MAC. | **No**; any party knowing the secret can forge a tag. |
| **Asymmetric signing private key** | Creates JWS RS256, PS256, ES256, or EdDSA signatures. | **No**; must be strictly protected. |
| **Asymmetric public verification key** | RS verifies the AS's signature. | Can be published via a **trusted JWKS**, as it is a public key. |
| **Encryption private/decryption key** | Decrypts JWE/TLS or other data per profile. | No; separate purpose, not a signing key by default. |
| **Certificate/mTLS key** | Authenticates connections or sender-constrained tokens. | Private key is not public; does not replace the AS signing key. |
| **HMAC logging key** | Creates fingerprints for audit/telemetry. | No; should be separated from the signing secret. |

In this chapter, **“Generating a signing key”** means generating the proper cryptographic material, binding it to an **issuer/purpose/alg/trust model**, and preparing a secure usage lifecycle. Generating random bytes is only the first step.

## 2. Before generating: choose the trust model

A system might have:

- AS: identity.example.test.
- OAuth client: dashboard-web.
- Resource Servers: Orders API, Payments API, Reports API.
- OpenID Connect Relying Party: Dashboard.

The critical architectural question is **who needs permission to sign tokens, and who only needs permission to verify them?**

### Two main models

**Model A — HS256 (HMAC):** The AS and verifying parties are provisioned with the **same secret**.

~~~mermaid
flowchart TD
    AS["Authorization Server holds secret K"] -->|"HS256 JWT"| C["OAuth Client"]
    C --> O["Orders API has K to verify"]
    C --> P["Payments API has K to verify"]
    C --> R["Reports API has K to verify"]
    O -.->|"Any party knowing K can also create a valid HMAC"| P
~~~

**Consequence:** a Resource Server possessing the secret to verify is also **capable of forging HS256 tokens**. This is a trust boundary to consider, not necessarily a weakness of the HMAC algorithm itself.

**Model B — Asymmetric signatures:** The AS holds the **private key**; RSs only hold the **public verification key**.

~~~mermaid
flowchart TD
    AS["Authorization Server / private signing key"] -->|"Signed JWT"| C["OAuth Client"]
    C --> O["Orders API"]
    C --> P["Payments API"]
    C --> R["Reports API"]
    JWKS["Trusted JWKS: public verification key"] --> O
    JWKS --> P
    JWKS --> R
~~~

**Consequence:** an RS can verify tokens without possessing the signing private key. This is usually the right model when there are multiple RSs or distinct trust domains.

### Selection table

| Criterion | HMAC/HS256 | Asymmetric signing |
| --- | --- | --- |
| **Signing material** | Shared secret. | Private signing key. |
| **Material needed at RS** | That exact shared secret. | Public verification key. |
| **Can RS mint valid tokens itself?** | Yes, if it knows secret K. | No, when it only knows the public key and the private key is secure. |
| **Key distribution** | Must distribute the secret securely to each verifier. | Can distribute the public key via JWKS. |
| **Impact if RS verification material leaks** | Signing secret may be exposed. | Public key exposure does not grant signing capability. |
| **Operational complexity** | Secret rotation/replication and ACLs. | Private key custody, JWKS, kid, and rotation. |
| **Fit for multiple RSs** | Requires very careful trust domain evaluation. | Usually more favorable for separating signing/verification privileges. |

**Do not choose HS256 just because a JWT library example defaults to generating a short secret.** Nor should you choose RSA or ECDSA just because “more complex means more secure”; base the choice on profile, operations, key custody, and cryptographic policy.

## 3. Distinguishing key generation, token signing, and verification

The three activities have different responsibilities:

~~~text
KEY GENERATION:
    generate key material with sufficient entropy
    bind issuer/purpose/algorithm
    store securely, set metadata/lifecycle

TOKEN SIGNING:
    check grant/client/resource/scope
    construct protected header + claims
    use an authorized and active signing key

TOKEN VERIFICATION:
    select trusted issuer/key/algorithm
    verify JWS signature
    check token type/aud/exp/scope/permission
~~~

**Generating a key is not minting an access token.** An admin authorized to generate a signing key is not necessarily authorized to grant a client `payments:approve`. Conversely, a signing service that holds a private key without full business context must be restricted on **who may ask it to sign which data**.

### Signing input matters more than illustrative JSON

For standard JWS Compact:

~~~text
signingInput =
    BASE64URL(UTF8(protectedHeaderJson))
    + "."
    + BASE64URL(payloadBytes)
~~~

The signature is computed over **bytes per the JWS profile**; you cannot simply compute SHA256(payload JSON) and treat that as a signed JWT. A JOSE library should handle serialization and cryptography.

## 4. Choosing a signing key algorithm

In JSON Web Algorithms (JWA), common choices include:

| JWS alg | Mechanism | Key Material | Basic Requirements |
| --- | --- | --- | --- |
| **HS256** | HMAC with SHA-256. | Random secret, minimum **256 bits** per JWA. | Any verifier knowing the secret can also create a tag. |
| **RS256** | RSASSA-PKCS1-v1_5 with SHA-256. | RSA private/public key pair. | RSA modulus per JWA at least **2048 bits**; choose larger if policy requires. |
| **PS256** | RSA-PSS with SHA-256. | RSA private/public key pair. | PSS parameters comply with JWA; do not confuse with RS256. |
| **ES256** | ECDSA P-256 with SHA-256. | EC P-256 private/public key. | Curve and JWS signature encoding match profile. |
| **ES384** | ECDSA P-384 with SHA-384. | EC P-384. | Choose when profile/requirements need it. |
| **EdDSA** | Edwards-curve signature, e.g., Ed25519 per profile. | Ed25519 private/public key. | Java/JOSE/HSM/RS must support it. |

### Practical considerations

- **RS256** is compatible with many JWT/JWKS ecosystems, though it uses the PKCS#1 v1.5 signature scheme.
- **PS256** uses RSA-PSS; requires the exact hash, MGF1, and salt length parameters per JWA when signing/verifying.
- **ES256** produces shorter signatures than RSA in many cases, but the key/curve, signing nonce, and JOSE encoding must be handled properly.
- **Ed25519/EdDSA** has certain execution advantages, but you must confirm all components support it.
- **HS256** can make sense within a small trust domain with a long, random, protected key, but introduces risk if the signing secret is distributed to many verifiers.

**No algorithm may be accepted solely because the JWT header self-declares that `alg`.** The AS signs according to an approved key/algorithm configuration; the RS verifies against an allowlist and matching key type.

### Key size must follow profile and security policy

Indicative examples:

- HS256: minimum **32 bytes of random secret** for a 256-bit key, per JWA requirements; do not use human passphrases.
- RSA: JWA specifies a minimum 2048-bit key size for the listed RSA algorithms. In many newer designs, **3072 bits** is chosen when policy targets roughly 128-bit classical security and accepts the higher cost; check current FIPS/NIST and organizational policies.
- ES256: use **P-256/secp256r1**, do not substitute an arbitrary curve with the same bit count.
- Ed25519: use the Ed25519 scheme/curve, do not take arbitrary 256 bits as a custom JWK if the library has not defined the key format.

**Key length is not the only criterion**: entropy, algorithm, parameters, private key custody, algorithm agility, and the ability to update trust on RSs all matter.

## 5. CSPRNG and entropy: the origin of keys

A **CSPRNG (Cryptographically Secure Pseudorandom Number Generator)** is a randomness source designed for security, unlike random number generators used in simulations or games.

Wrong:

~~~java
// DO NOT do this: predictable, never use to generate a signing secret.
java.util.Random random = new java.util.Random(12345L);
byte[] key = new byte[32];
random.nextBytes(key);
~~~

Architecturally wrong:

~~~text
key = SHA256("company-name" + currentTimestamp)
key = bytesOfRandomUUID()
key = UTF8("my-super-secret")
key = SHA256(adminPassword)
~~~

- Timestamps, company names, and passwords have low/predictable entropy.
- A UUID generated by an unspecified mechanism may lack the length/entropy required for a signing key.
- Hashing a predictable input **does not turn it into a high-entropy secret**.
- Do not use a fixed seed to reproducibly generate signing keys across environments.

### Appropriate sources of randomness

- **HSM/KMS key-generation API** per environment and organizational policy.
- **Java SecureRandom** or **KeyGenerator/KeyPairGenerator** using a secure provider properly seeded by the OS/provider.
- **OS cryptographic RNG** via a trusted library.

Do not write your own PRNG/entropy mixing. Do not pass a fixed seed just to “reproduce” a key; production keys must be **unpredictable from build artifacts or configuration**.

### Notes on SecureRandom in Java

~~~java
import java.security.SecureRandom;

SecureRandom rng = new SecureRandom();

byte[] demoSecret = new byte[32];
rng.nextBytes(demoSecret);
~~~

The code uses the API for its intended purpose, but **does not mean every provider/runtime and environment is equivalent**. For FIPS/HSM requirements, follow the approved provider and entropy mechanism. Do not hardcode a seed to replace entropy.

**Do not print `demoSecret` to the console.** In educational examples, you can check length/algorithm without disclosing key bytes.

## 6. Designing the signing key record before issuance

A signing key is not just private key bytes; it needs metadata and lifecycle governance.

| Governance Field | Example | Role |
| --- | --- | --- |
| **issuer_id** | https://identity.example.test | Binds the key to a trusted issuer. |
| **key_id / kid** | as-jws-2026-11-a | Selects the key within the issuer's trust set. |
| **algorithm** | PS256 | Defines the permitted signing/verification alg. |
| **key_type / curve** | RSA / EC P-256 | Prevents key-type/algorithm mismatch. |
| **purpose** | oauth-access-token-signing | Prevents cross-use as TLS/JWE/log key. |
| **environment** | prod | Avoids sharing keys across dev/staging/prod. |
| **state** | PREPARED, ACTIVE, VERIFY_ONLY, RETIRED | Manages issuance/verification and rotation. |
| **activation_at** | approved rollout timestamp | When signing begins. |
| **stop_signing_at** | stop-signing timestamp | When no new tokens may be issued with this key. |
| **last_token_expiry_bound** | based on AT/ID token TTL | Determines how long verification continues if not compromised. |
| **owner / approvals** | Identity Platform team | Operational accountability and audit. |
| **key handle** | KMS/HSM reference | Key identifier, not the raw private key. |
| **verification distribution** | trusted JWKS URI | How RSs obtain the public verification key. |

**`kid` is not a secret**; it can appear in the JWS protected header and public JWKS. Nor is `kid` a **trust anchor**: the RS must know the issuer/JWKS/key purpose from a trusted configured source.

### Key ID must be unique within the trust set

An issuer can use:

~~~text
kid = as-access-2026-11-a
kid = as-access-2027-03-b
~~~

`kid` does not need to be globally unique across the world; ambiguity must be avoided within an issuer/key set and profile. Never reuse a `kid` for different key material while RSs may still cache or receive tokens with the old `kid`.

## 7. Key lifecycle: plan from generation

~~~mermaid
flowchart TD
    A["PLAN / choose issuer, alg, purpose, key policy"] --> B["GENERATE in HSM/KMS or secure provider"]
    B --> C["REGISTER metadata, kid, and audit"]
    C --> D["PREPARED / public key ready"]
    D --> E["ACTIVATE to sign new tokens"]
    E --> F["VERIFY_ONLY / stop signing but old tokens remain"]
    F --> G["RETIRED / remove from trust set after TTL"]
    G --> H["DESTROY / delete key material per policy"]

    E --> I{"Private key compromised?"}
    I -->|Yes| J["EMERGENCY DISABLE and revoke trust urgently"]
    J --> K["Issue clean key, respond to incident, check RS"]
~~~

These states are an internal model, not a standard enum in JWA. The system must clearly define **when a key begins signing** and **when RSs are still permitted to verify with it**.

### Two milestones that do not coincide

~~~text
Signing activation:
    AS starts using private K-new to sign tokens.

Verification readiness:
    RS already has public K-new and is ready to verify.
~~~

If the AS starts signing before RSs receive the new public key, API requests can fail with `unknown kid`. Therefore, the workflow typically requires **pre-publishing the verification key** or a safe JWKS refresh mechanism.

### Retiring does not mean arbitrarily deleting the private key

A key may need limited retention for valid rollback, audit, or compliance per policy. However, **prolonging trust in a compromised key is dangerous**. Key destruction procedures must distinguish:

- A key no longer used for signing that is **not compromised** can keep its verify-only public key until old tokens expire.
- A **compromised** key requires emergency stop/disable trust and impact analysis.
- Private key backups/historical copies must be managed even after the production key has rotated.

## 8. Signing keys and token type/purpose separation

An AS can issue:

- JWT **access tokens** for RSs.
- OIDC **ID tokens** for Relying Parties/clients.
- **Client assertions** if the AS/client uses JWTs for client authentication.
- **Logout tokens** or other event JWTs per profile.
- Internal service assertions if a specific system has that contract.

**Do not default to using the same key for every token type** just for configuration convenience.

### When multiple token types share a signing key

This can be validly deployed per profile, but increases the requirement to distinguish tokens:

~~~text
Access token:
    typ = at+jwt
    aud = orders-api
    required claims per access token profile

ID token:
    aud = dashboard-web
    required claims and separate OIDC validation
~~~

If an RS only checks signature and issuer without checking token type/audience, an **ID token** could be mistakenly accepted as an access token (cross-JWT confusion).

Mitigations:

- Separate validators per purpose.
- Unambiguous token type/profile and audience.
- Key separation by purpose when appropriate for risk/architecture.
- Do not grant AS signing capability to RSs or RPs.
- Do not treat validly signed claims as permission on a resource.

**Generating a new signing key does not automatically solve token substitution** if the verifier still accepts any JWT from the same issuer.

## 9. Generating an HMAC-SHA256 key for HS256

For JWS **HS256**, the key is a symmetric secret. The JWA standard requires a key of at least **256 bits** for HS256.

### Java JCA: generating a random secret

~~~java
import java.security.SecureRandom;
import java.util.Arrays;

import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

public final class HmacSigningKeyDemo {

    public static void main(String[] args) throws Exception {
        // 32 bytes = 256 bits, meets the HS256 minimum.
        byte[] secret = new byte[32];
        new SecureRandom().nextBytes(secret);

        // Demo: prove the secret works with HmacSHA256.
        Mac mac = Mac.getInstance("HmacSHA256");
        mac.init(new SecretKeySpec(secret, "HmacSHA256"));

        byte[] testMessage =
                "example-key-self-test".getBytes(
                        java.nio.charset.StandardCharsets.UTF_8);

        byte[] tag = mac.doFinal(testMessage);

        System.out.println("HMAC tag bytes: " + tag.length);
        System.out.println("Secret bytes: " + secret.length);

        // Best-effort cleanup for these arrays.
        Arrays.fill(secret, (byte) 0);
        Arrays.fill(tag, (byte) 0);
    }
}
~~~

This example **does not create a JWT** and does not print the secret. A key generated in the JVM is only suitable for testing/demonstration. For production, key generation/secret storage choices should tie into KMS/HSM/secret management per policy.

### Why not use a random password?

Do not:

~~~text
HMAC secret = "password123"
HMAC secret = sha256("company-production")
HMAC secret = "2026-11-23" + deploymentRegion
~~~

Hashing a predictable string **does not create new entropy**. Attackers can brute-force predictable values offline once they obtain an HS256 JWT.

### Storing and distributing HS256 secrets

For HS256:

- The secret must be protected **at the AS and at every verifier using the secret**.
- Use a secret manager/HSM or appropriate mechanism; avoid putting secrets into Git, CI logs, container images, config samples, or URLs.
- Key rotation requires coordinating the AS and authorized RS verifiers.
- Do not export the secret to services that do not need signing power.
- Separate secrets by issuer/environment/purpose; never share a key between dev and production.
- When there are multiple RSs, consider asymmetric digital signatures to reduce the number of places storing signing-capable material.

**An `oct` JWK containing symmetric key material is a secret. Never publish an `oct` JWK with a `k` field in a public JWKS.**

## 10. Generating an RSA key pair for RS256 or PS256

With RSA signatures, the AS needs the **private key** to sign and RSs need the **public key** to verify.

### Java JCA: generating an RSA key pair

~~~java
import java.security.KeyPair;
import java.security.KeyPairGenerator;
import java.security.SecureRandom;
import java.security.interfaces.RSAPublicKey;

public final class RsaSigningKeyGenerationDemo {

    public static void main(String[] args) throws Exception {
        KeyPairGenerator generator =
                KeyPairGenerator.getInstance("RSA");

        // 3072-bit example per design target.
        // In production, keys may be generated inside an HSM/KMS.
        generator.initialize(3072, new SecureRandom());

        KeyPair pair = generator.generateKeyPair();

        RSAPublicKey publicKey =
                (RSAPublicKey) pair.getPublic();

        System.out.println(
                "RSA modulus bits: "
                + publicKey.getModulus().bitLength()
        );
        System.out.println(
                "Public exponent: "
                + publicKey.getPublicExponent()
        );

        // DO NOT print or export pair.getPrivate().
        // DO NOT put the private key in a public JWKS.
        // Use JCA Signature or a JOSE library to sign.
    }
}
~~~

**RSA 3072-bit is only an example key-strength choice.** Size and lifecycle must follow profile, security level, compliance, and hardware capabilities. For RS/PS algorithms in JOSE, JWA specifies an RSA modulus of at least 2048 bits; organizations may require larger.

### An RSA key pair is not hardcoded to a single alg

Structurally, an RSA private key can be used by multiple signature schemes, but **that is no reason to allow a token to arbitrarily pick RS256 or PS256**.

From provisioning time, bind:

~~~text
key_id:
    as-ps256-2026-11

approved_algorithm:
    PS256

purpose:
    oauth-access-token-signing

issuer:
    https://identity.example.test
~~~

The signing service must enforce the permitted algorithm for the key. The RS must choose the **verification algorithm matching the profile**, not “try every RSA algorithm until one passes”.

### Why not use 1024-bit RSA?

1024-bit RSA does not meet the JWA minimum for RSA JWT signing and is unsuitable for new designs. Do not take old demo snippets using 1024-bit or fixed seeds and put them into production.

### Do not print private keys as PEM in logs

Demo code often includes:

~~~text
printBase64(pair.getPrivate().getEncoded())
~~~

**Never do this in production**: the private key can be copied into terminal history, CI logs, support tickets, and monitoring. If an HSM provides a **non-exportable private key**, do not try to export the key just to simplify JWKS deployment.

## 11. Generating an EC P-256 key pair for ES256

**ES256** uses ECDSA on **P-256/secp256r1** with SHA-256 per JWA. Generating the right curve matters more than just picking size 256.

### Java JCA: EC P-256 key pair

~~~java
import java.security.KeyPair;
import java.security.KeyPairGenerator;
import java.security.SecureRandom;
import java.security.interfaces.ECPublicKey;
import java.security.spec.ECGenParameterSpec;

public final class EcP256SigningKeyGenerationDemo {

    public static void main(String[] args) throws Exception {
        KeyPairGenerator generator =
                KeyPairGenerator.getInstance("EC");

        generator.initialize(
                new ECGenParameterSpec("secp256r1"),
                new SecureRandom()
        );

        KeyPair pair = generator.generateKeyPair();

        ECPublicKey publicKey =
                (ECPublicKey) pair.getPublic();

        System.out.println(
                "EC field size bits: "
                + publicKey.getParams()
                        .getCurve()
                        .getField()
                        .getFieldSize()
        );

        // Do not print private key.
        // JWS ES256 signature needs JOSE r || s encoding,
        // do not copy an ASN.1 DER signature straight into JWS.
    }
}
~~~

### ECDSA requires a secure signing nonce

- ECDSA signature generation uses a nonce/k value; reuse or weak generation can leak the private key.
- Use a trusted JCA provider/HSM/JOSE library; never choose k yourself or alter random parameters.
- ECDSA signatures from some JCA providers may be returned in **ASN.1 DER** format, whereas JWS ES256 uses fixed-size **R || S** per JWA.
- Do not manually stuff ECDSA signature bytes into a compact JWT without understanding the encoding; let a JOSE library handle it.

### ES256 is not automatically equivalent to Ed25519

P-256 ECDSA and Ed25519 are different algorithms/curves. Do not generate a P-256 key and declare **alg=EdDSA**, nor assume that because a public key has 256 bits, any EC key will work.

## 12. Generating an Ed25519 key pair when supported by the profile

Ed25519 is a signature scheme in the Edwards-curve family; in traditional JOSE it is typically associated with **EdDSA** per RFC 8037, depending on library/profile.

Java JCA example on a supporting runtime (such as modern JDK versions):

~~~java
import java.security.KeyPair;
import java.security.KeyPairGenerator;
import java.security.Signature;
import java.nio.charset.StandardCharsets;

public final class Ed25519KeyGenerationDemo {

    public static void main(String[] args) throws Exception {
        KeyPairGenerator generator =
                KeyPairGenerator.getInstance("Ed25519");

        KeyPair pair = generator.generateKeyPair();

        byte[] message =
                "example-message".getBytes(StandardCharsets.UTF_8);

        Signature signer = Signature.getInstance("Ed25519");
        signer.initSign(pair.getPrivate());
        signer.update(message);
        byte[] signature = signer.sign();

        Signature verifier = Signature.getInstance("Ed25519");
        verifier.initVerify(pair.getPublic());
        verifier.update(message);

        if (!verifier.verify(signature)) {
            throw new SecurityException("Ed25519 self-test failed");
        }

        System.out.println("Ed25519 self-test: PASS");

        // Do not log or export private key.
        // This snippet is not yet a JWS signing input/compact token.
    }
}
~~~

This is only a **local signing self-test**, not yet creating a JWT/JWS or kid/JWKS. Before choosing Ed25519, verify:

- JDK/providers and JOSE libraries at AS/RS support the key type and alg per profile.
- The HSM/KMS actually supports generating and signing with Ed25519.
- The algorithm is approved by compliance/security policy.
- Public JWK representation (e.g., OKP with crv=Ed25519) is understood by all RSs.
- Rotation, backup, testing, and emergency disable mechanisms are compatible.

Do not manually convert Ed25519 key bytes into an RSA/EC JWK for “temporary compatibility”.

## 13. Local JCA keys differ from HSM/KMS non-exportable keys

The Java examples above generate private keys in **process memory**. That is useful for learning, but does not meet key governance requirements of many production systems.

### Differences in where the private key is stored

| Model | Where does the private key appear? | What to watch out for |
| --- | --- | --- |
| **Local Java KeyPairGenerator** | In JVM/process memory. | Can be exported via getEncoded depending on provider; risk of memory dumps/backups/logging. |
| **Encrypted key file/KeyStore** | On filesystem/protected secret store. | Requires protection password, read permissions, backup/restore, rotation. |
| **KMS managed signing key** | Inside the provider's key management service. | Sign permission, key policy, algorithm, availability, audit. |
| **HSM non-exportable key** | Within the HSM's security boundary. | Key generation/sign API, ACLs/roles, HSM backup/domain, and recoverability. |

**Non-exportable does not mean impossible to abuse.** If an attacker compromises the permission to call KMS Sign, they can make the signing service sign invalid data even though the key bytes are never extracted.

### Permissions must be separated

- **GenerateKey/CreateKey** permission: who may create a new signing key?
- **Activate** permission: who may promote a key into the production signer?
- **Sign** permission: which service may request signatures using the key?
- **GetPublicKey/JWKS Publish** permission: which system may retrieve the public key?
- **Disable/Rotate** permission: who may stop signing or withdraw trust?
- **Delete/Destroy/Backup/Restore** permission: who may handle key material and recovery?

**Dual control/approval** can be used for activate, export (if policy permits), destroy, and key compromise response. Govern via **least privilege, JIT elevation, and audit**.

### Separating AS and KMS privileges

~~~mermaid
flowchart LR
    A["Grant/Policy Engine"] -->|"Authorized signing request"| S["AS Signing Service"]
    S -->|"Sign with key handle + allowed algorithm"| K["HSM / KMS"]
    K -->|"Signature bytes"| S
    S -->|"Signed JWT"| C["OAuth Client"]
    P["Operations Admin"] -->|"Create/disable per approval"| K
    J["Public JWKS Service"] -->|"Get public key only"| K
~~~

The signing service must check issuer, audience, token type, scope, and grants **before** asking the KMS to sign the signing input. The KMS usually only enforces the key/alg/ACL of the cryptographic Sign operation, without knowing whether a token should be issued to the client.

## 14. Key generation workflow in an HSM/KMS

An abstract illustrative workflow:

~~~text
1. Choose:
       issuer = https://identity.example.test
       purpose = oauth-access-token-signing
       algorithm = PS256
       key_policy = non-exportable asymmetric signing

2. Authorize:
       security-admin + change approval / JIT role

3. Generate:
       HSM/KMS GenerateAsymmetricSigningKey(
           algorithm = RSA signing,
           key_size = approved_size,
           exportable = false
       )

4. Register:
       key_handle = provider-specific opaque identifier
       kid = issuer-unique stable identifier
       state = PREPARED
       created_at, owner, alg, purpose, audit ID

5. Publish public verification key:
       derive/export public component ONLY
       validate JWK and trusted JWKS metadata

6. Self-test:
       Sign controlled JWS signing input via signing service
       Verify via a separate RS/JWKS consumer
       Reject tampered payload, wrong alg, wrong aud

7. Activate:
       signer begins using K-new after RS readiness

8. Observe:
       issuance logs, JWKS cache, signature/unknown-kid metrics
~~~

This is **vendor-agnostic pseudocode**, not specific KMS/HSM commands. APIs, exportability levels, backup/restore, service identity, and algorithms depend on the provider.

### A key handle is not a private key

A value such as:

~~~text
key_handle = kms://identity-prod/signing/ps256-key-v3
~~~

is an implementation-defined **reference**. It must not allow anyone to sign a JWT merely by knowing the handle string. Calling KMS Sign still requires an authenticated service identity, authorization policy, and audit.

### Sign APIs typically accept a message or digest

Different KMS providers may require:

- **RAW message bytes** for the KMS to hash and sign itself.
- **Digest bytes** pre-hashed by the caller.
- **Signature algorithm ID** and key version.

Do not send a SHA-256 digest to an API expecting a raw message if it will hash it again; nor send a raw message when digest mode is selected. Both can produce a signature that fails against the signing input/profile.

**Especially for JWS ES256**: verify how the KMS formats the ECDSA signature and convert DER ↔ JOSE R||S using a verified library.

## 15. Public JWKS: what is allowed to be published?

**JSON Web Key Set (JWKS)** is a set of JWKs. For asymmetric signing, the public JWKS for RSs may contain **public verification parameters**.

Example JWKS **containing placeholder values insufficient for real verification**:

~~~json
{
  "keys": [
    {
      "kty": "RSA",
      "kid": "as-ps256-2026-11",
      "use": "sig",
      "alg": "PS256",
      "n": "EXAMPLE_BASE64URL_RSA_PUBLIC_MODULUS",
      "e": "AQAB"
    }
  ]
}
~~~

**Do not paste this example directly into production**: the `n` field is only a placeholder, not a valid RSA modulus. A real public JWK must be exported **from the public key corresponding to the private signing key**.

### Common JWK fields

| Field | Meaning |
| --- | --- |
| **kty** | Key type: RSA, EC, OKP, or oct per profile. |
| **kid** | Key identifier, helping RS look up in the trusted key set. |
| **use** | Key usage: sig (signature) or enc (encryption), when declared. |
| **key_ops** | Set of operations such as sign/verify when declared; must be consistent with use. |
| **alg** | Algorithm intended for the key per policy/profile. |
| **n, e** | Public modulus and exponent of an RSA JWK. |
| **crv, x, y** | Curve and public point for an EC JWK. |
| **crv, x** | Curve and public key bytes for an OKP JWK such as Ed25519. |
| **d** | **Private key component** in many asymmetric JWKs; never publish in a public JWKS. |
| **k** | **Symmetric key material** of an oct JWK; never publish in a public JWKS. |

Detailed structures follow RFC 7517/7518/8037. Do not mix RSA public parameters with EC/OKP keys, or attach an `alg` incompatible with the key type.

### Example EC public JWK

~~~json
{
  "kty": "EC",
  "kid": "as-es256-2026-11",
  "use": "sig",
  "alg": "ES256",
  "crv": "P-256",
  "x": "EXAMPLE_BASE64URL_PUBLIC_X",
  "y": "EXAMPLE_BASE64URL_PUBLIC_Y"
}
~~~

`x`/`y` here are placeholders, not valid elliptic curve coordinates. The private scalar **d** does not appear.

### Never include private fields in a public JWKS

Dangerous:

~~~json
{
  "kty": "RSA",
  "kid": "public-server-key",
  "d": "EXAMPLE_PRIVATE_COMPONENT_DO_NOT_PUBLISH"
}
~~~

For RSA, private CRT parameters other than `d` such as `p`/`q`/`dp`/`dq`/`qi` must also be protected. For symmetric **oct**, the **k** field is a secret. A public JWKS endpoint accidentally containing private fields is a **signing key exposure incident**, not just a formatting bug.

### JWKS does not confirm a token is allowed at every API

After fetching the right issuer's public key from JWKS and verifying the signature, the RS must still check:

- JWT token type/profile.
- `iss`, `aud`, `exp`/`nbf`, `scope`/`client_id`/`sub` per profile.
- Resource/tenant permissions.
- Revocation policy and sender proof if applicable.

**A public key is a means to verify a signature, not a blanket permit for any validly signed token.**

## 16. kid, key selection, and issuer binding

A JWS header may contain:

~~~json
{
  "alg": "PS256",
  "typ": "at+jwt",
  "kid": "as-ps256-2026-11"
}
~~~

The RS uses `kid` to **select from a trust set already configured for the issuer**, rather than trusting the header as an authority about the key.

### Safe key selection

~~~text
trustedIssuer = https://identity.example.test

1. Parse token per JWT/JWS profile.
2. Check header structure, allowed alg/key type.
3. Look up kid in JWKS/key registry belonging to trustedIssuer.
4. Verify signature.
5. Check iss matches trustedIssuer.
6. Check aud/type/time/scope/permission.
~~~

**Note:** the issuer claim in the token is initially untrusted too. When an RS accepts multiple issuers, it needs properly designed trusted issuer selection/validation, never sending tokens or fetching remote keys from arbitrary headers.

### Duplicate kid risk

~~~text
Issuer A:
    kid = key-1

Issuer B:
    kid = key-1
~~~

Two colliding key IDs are not a global violation. However, **an RS must never pick Issuer B's key to verify a token expected from Issuer A**. Key lookup must be bound to the issuer.

### jku/x5u/jwk header injection risk

Do not use a URL self-declared by the JWT to fetch verification keys if that URL is outside trust policy. An attacker can set:

~~~json
{
  "alg": "RS256",
  "jku": "https://attacker.example.test/keys.json",
  "kid": "attacker-key"
}
~~~

If the RS trusts the public key from there, the attacker can sign a JWT with their own private key and trick the API into accepting it. The `jwk`/`x5u`/`x5c` headers also require strict trust policies and must never silently override the trusted issuer JWKS.

### kid is not a file path or SQL query

Wrong:

~~~text
readFile("/keys/" + jwt.header.kid)
sqlQuery("SELECT key FROM keys WHERE kid='" + jwt.header.kid + "'")
~~~

This can create path traversal/SQL injection/key confusion. Use a trusted key map, parameterized queries when needed, and bound header size/format. Handle unknown `kid` **fail closed** or with a rate-limited JWKS refresh from the trusted URI, never changing the issuer.

## 17. Testing a signing key before activation

A newly generated key should not be promoted straight to production without testing **sign → publish public key → verify**.

### Self-test matrix

| Test | What it proves |
| --- | --- |
| **Public/private match** | A signature created by the private key is verified by the corresponding public key. |
| **Wrong public key** | Signature does not verify with a key from another issuer/key version. |
| **Wrong alg** | The same key cannot be used with an algorithm outside policy. |
| **Tampered payload** | Modifying one byte of the JWS signing input causes verification to fail. |
| **Tampered header** | Modifying the protected header causes verification to fail. |
| **JWKS public only** | Does not contain `d`, `k`, or RSA CRT private fields. |
| **Unknown kid** | RS rejects keys not in the trusted set. |
| **Correct issuer** | RS verifies tokens within the right issuer trust context. |
| **Wrong issuer/audience** | A valid signature is still rejected by the token validator. |
| **Expired token** | A token with a past `exp` is rejected. |
| **Wrong type** | An ID token cannot be used in place of an access token. |
| **Signing disabled key** | AS does not mint new tokens when a key is in verify-only/disabled state. |
| **RS readiness** | All required RSs have fetched the public key and verified before activation. |
| **Audit** | Records exist for who created/approved/activated, key handle, alg, kid. |

**Signing and verifying with the same library locally does not prove successful integration**: test from a separate RS using a **real public JWKS and decoder** per policy.

### Do not put the private key in RS end-to-end tests

An RS test should receive the **public key/JWKS** and a test JWT signed by a test signing service. If a test has to copy a production private key over to the RS to run, the design is breaking the trust boundary.

## 18. Signing service: who is allowed to use the newly generated key?

**Generating a private signing key securely does not mean token issuance is secure.** An HSM/KMS can ensure the private key never leaves, but a service allowed to call `Sign` arbitrarily can still mint forged JWTs if it does not enforce policy.

### Flawed design

Do not allow Internet clients to send arbitrary claims to a signing endpoint and have the server sign them:

~~~http
POST /internal/sign-jwt HTTP/1.1
Host: identity.example.test
Content-Type: application/json

{
  "iss": "https://identity.example.test",
  "aud": "payments-api",
  "scope": "payments:approve"
}
~~~

If any caller sending these claims gets them signed, **a non-exportable key does not replace checking grants, scope, audience, and client authorization**.

### Authorized pipeline

~~~text
OAuth Client
    -> AS Token Endpoint
    -> authenticate client, validate grant
    -> enforce issuer/client/resource/scope policy
    -> create claims under AS authority
    -> select ACTIVE signing key for intended token type
    -> Sign JWS signing input through controlled KMS/HSM
    -> return signed token
~~~

| Entity | Appropriate Permissions |
| --- | --- |
| **AS Token Service** | Sign with the ACTIVE key of the registered issuer/purpose. |
| **Orders/Payments RS** | GetPublicKey/verify, no Sign permission. |
| **Key Administrator** | Generate/Register/Activate per approval, does not mint tokens by default. |
| **Deployment Operator** | Deploy/observe, cannot read raw private key. |
| **Security Responder** | Emergency Disable per incident policy and audit. |
| **Untrusted Client** | Request tokens via OAuth flow, never call internal signing APIs. |

### Signing service controls

- Dedicated service identity or IAM role for Sign, do not hand out a shared API key to all workloads.
- Rate limits/quotas, request-level audit, sign-count anomaly detection.
- Do not allow callers to specify arbitrary issuer/kid/key handle to bypass policy.
- Signature algorithm must be bound to key type, never use an `alg` value supplied by an untrusted token header.
- When a key is disabled, do not fall back to a compromised key.
- Do not log full signing inputs containing PII, client credentials, or raw tokens.
- A KMS signing key does not evaluate business policy itself; **the AS must validate before signing**.

## 19. Key activation and confirming RS readiness

Milestones to distinguish:

~~~text
T_generate: Private K-new is generated securely.
T_publish: Public K-new is present in trusted JWKS.
T_ready: Required RSs have verified a test JWT using K-new.
T_activate: AS starts signing real JWTs with K-new.
~~~

~~~mermaid
sequenceDiagram
    participant OPS as Key Operations
    participant KMS as HSM/KMS
    participant AS as Authorization Server
    participant JWKS as Trusted JWKS
    participant RS as Resource Server

    OPS->>KMS: Generate K-new per approved policy
    KMS-->>OPS: Key handle and public key
    OPS->>AS: Register kid, alg, issuer, PREPARED
    AS->>JWKS: Pre-publish public K-new
    RS->>JWKS: Refresh trusted issuer key set
    RS->>RS: Validate JWK and verify test JWT
    OPS->>AS: Activate K-new after readiness checks
    AS->>KMS: Sign new token with K-new
    KMS-->>AS: Signature
    AS-->>RS: Signed token
    RS->>RS: Verify + claims + permission
~~~

**A successfully generated key whose public JWKS has not yet reached RSs will cause `unknown kid` errors** once the AS signs new tokens.

### Activation checklist

1. Key generated with the right algorithm/size/curve and provider/HSM policy.
2. Private key does not appear in public JWKS/logs/build artifacts.
3. Metadata for issuer, purpose, kid, alg, owner, state, and activation schedule is recorded.
4. AS Sign permission is granted only to the trusted signing service.
5. Public key is published via the right issuer's JWKS.
6. Required RSs can fetch/verify K-new's public key via trusted metadata.
7. Tampered payload/header, wrong key, wrong alg, and wrong issuer/audience are all rejected.
8. Rollback plan, metrics, change ID, and approval/audit are in place.

If activation fails, **do not turn off signature validation**. Pause signing with K-new or use K-old only if K-old is still safe and policy permits.

## 20. Rotation: key generation must include a replacement plan

~~~text
PREPARE:
    Generate K-new, register, self-test.

PUBLISH:
    Pre-publish K-new public verification key.

ACTIVATE:
    AS signs new JWTs with K-new.

VERIFY_ONLY:
    K-old does not sign new tokens; public K-old can be used to verify
    unexpired JWTs if the key has not been compromised.

RETIRE:
    Remove K-old from trusted RS key set per TTL/policy.
~~~

### Why retain the old public key?

Tokens signed by the AS with K-old may still be unexpired. If K-old is not compromised, RSs need public K-old until the last token issued under that key expires per profile.

Conceptual planning formula:

~~~text
retireAfter >=
    lastIssuedAtWithOldKey
    + maximumTokenLifetimeAcrossRelevantProfiles
    + allowedClockSkew
    + keyDistributionMargin
~~~

This is an **internal model**, not an immutable RFC formula. If private K-old is compromised, **withdraw trust urgently**, do not wait for TTL.

### Do not forget JWKS caching

An RS may cache keys longer than expected. The AS removing K-old from JWKS **does not prove RSs have dropped the key from trust**. Use metrics, readiness probes, and negative tests to confirm.

## 21. Backup, restore, and availability

When the KMS/HSM is unavailable, the AS may be unable to sign new JWTs, even while RSs continue verifying old tokens.

| Aspect | Operational Question |
| --- | --- |
| **RTO/RPO** | How long can token issuance pause? Can metadata/audit be lost? |
| **Durability** | Does key state survive restarts/region outages? |
| **Key backup** | Does the provider support wrapped backups/non-exportable replication? |
| **Restore approval** | Who has permission to restore/import/activate keys? |
| **JWKS consistency** | After failover, which public keys must RSs trust? |
| **Incident state** | Could a compromised key be accidentally restored? |

**Do not back up private keys by copying plaintext PEMs into source repos or shared storage.** If an HSM uses non-exportable keys, do not design DR around exporting raw private keys against policy.

If DR generates a new key, JWTs signed by K-old **will not verify under K-new**. Account for token re-issuance, trusted key rollover, and session/client impacts.

### Non-exportable does not guarantee immunity from misuse

If an attacker gains permission to call KMS Sign, they can generate valid signatures without extracting private bytes. Protect both **key custody** and **authorization to use the key**.

## 22. Separating keys by purpose and trust domain

Purposes that may require independent key material:

~~~text
oauth-access-token-signing
oidc-id-token-signing
client-assertion-signing
webhook-hmac
logging-fingerprint-hmac
tls-server-private-key
data-encryption
~~~

Sharing an HS256 secret across multiple RSs gives every one of them signing capability. Using the same key for dev and prod increases cross-environment confusion risk. Using an OAuth private key as a TLS key mixes lifecycles and policies.

**Giving two keys different names while using the same raw key bytes does not create real key separation.** Generate independently. If an architecture derives subkeys, use a standard KDF such as HKDF with proper labels/context and a protected root key, never ad-hoc string concatenation and hashing.

JWK fields `use=sig` or `key_ops=sign/verify` are only **metadata**; real enforcement must happen at the AS, KMS/HSM, and RS.

## 23. Incident: signing key exposure

### Compromised HS256 secret

Anyone with the secret can forge HMACs for tokens. Disable/rotate the old secret at the AS and every verifier, hunt for forged tokens, and check issuers/audiences/permissions and accessed data.

**Simply generating K-new while RSs still trust K-old is not containment.**

### Compromised private signing key

An attacker can mint new JWTs with arbitrary `sub`/`scope`/`exp`/`jti` matching the parser profile if RSs still trust K-old.

1. Stop signing with K-old.
2. Generate K-new in a clean HSM/KMS environment.
3. Publish public K-new and roll out the new signer.
4. **Remove K-old from trusted RS key sets**, including JWKS caches, gateways, edge, and replicas.
5. Re-issue valid tokens if needed, accepting that revoking the key may impact many users.
6. Investigate anomalous requests, forged tokens, root cause, and backups/private copies.
7. Measure enforcement SLO; only declare complete when critical RSs actually reject K-old.

**A denylist of known `jti`s is not enough** if the attacker holds the private key, since they can mint new `jti`s. Withdraw the **trust anchor**.

## 24. Monitoring and auditing the key lifecycle

Suggested metrics/events:

~~~text
SIGNING_KEY_GENERATED
SIGNING_KEY_REGISTERED
SIGNING_KEY_PUBLIC_PUBLISHED
SIGNING_KEY_ACTIVATED
SIGNING_KEY_VERIFY_ONLY
SIGNING_KEY_RETIRED
SIGNING_KEY_DISABLED
SIGNING_KMS_ACCESS_DENIED
SIGNING_KMS_SIGN_ERROR
JWT_UNKNOWN_KID
JWT_SIGNATURE_INVALID
JWT_UNSUPPORTED_ALG
JWT_WRONG_ISSUER
JWKS_REFRESH_FAILURE
JWKS_CACHE_STALE
~~~

Monitor:

- Unknown kid/invalid signature rates after key activation.
- Sign operation latency, volume, error rate, and callers.
- Tokens still signed by K-old past the stop-signing milestone.
- Number of RSs that have not refreshed K-new or have not removed compromised K-old.
- Administrative actions lacking approval/outside change windows.
- Signing key misuse, unusual token TTL/scope/audience.

### Auditing must not leak keys

~~~text
timestamp
change_id / incident_id
actor_id / service_identity
issuer_id, environment
key_handle / kid
algorithm, purpose, action
approval_reference
result / error_code
~~~

Do not log private keys, HMAC secrets, raw JWTs/RTs, client secrets, or sensitive full signing inputs. If a raw key appears in logs, treat it as a **credential exposure incident**.

## 25. Verifying a new key in Java: sign then verify

After generating a key pair, a **local self-test** helps detect mismatched key pairs or providers not supporting the algorithm. The example below uses **RSA-PSS** with SHA-256 and a 32-byte salt length (matching the PS256 parameter set in JOSE).

~~~java
import java.nio.charset.StandardCharsets;
import java.security.KeyPair;
import java.security.KeyPairGenerator;
import java.security.SecureRandom;
import java.security.Signature;
import java.security.spec.MGF1ParameterSpec;
import java.security.spec.PSSParameterSpec;

public final class RsaPssSigningSelfTest {

    public static void main(String[] args) throws Exception {
        KeyPairGenerator keys =
                KeyPairGenerator.getInstance("RSA");
        keys.initialize(3072, new SecureRandom());

        KeyPair pair = keys.generateKeyPair();

        // Demo data, not an actual JWS signing input.
        byte[] message =
                "new-signing-key-self-test".getBytes(
                        StandardCharsets.UTF_8);

        PSSParameterSpec ps256LikeParameters =
                new PSSParameterSpec(
                        "SHA-256",
                        "MGF1",
                        MGF1ParameterSpec.SHA256,
                        32,
                        1
                );

        Signature signer = Signature.getInstance("RSASSA-PSS");
        signer.setParameter(ps256LikeParameters);
        signer.initSign(pair.getPrivate());
        signer.update(message);
        byte[] signature = signer.sign();

        Signature verifier = Signature.getInstance("RSASSA-PSS");
        verifier.setParameter(ps256LikeParameters);
        verifier.initVerify(pair.getPublic());
        verifier.update(message);

        if (!verifier.verify(signature)) {
            throw new SecurityException("RSA-PSS self-test failed");
        }

        Signature tamperCheck = Signature.getInstance("RSASSA-PSS");
        tamperCheck.setParameter(ps256LikeParameters);
        tamperCheck.initVerify(pair.getPublic());
        tamperCheck.update(
                "tampered-self-test".getBytes(StandardCharsets.UTF_8)
        );

        if (tamperCheck.verify(signature)) {
            throw new SecurityException("Tampered content was accepted");
        }

        System.out.println("RSA-PSS key self-test: PASS");
    }
}
~~~

**This is not production PS256 token-issuance code.** A JWT signs a standardized **JWS signing input**, with JOSE-compliant header/payload/encoding. Use a JOSE library to issue tokens, and wire the HSM/KMS signing API per the exact raw/digest mode and signature representation.

### What else should the self-test cover?

- **Wrong public key** must not verify the signature.
- **Wrong algorithm** is rejected per signer/verifier policy.
- **JOSE token** from the AS is verified by a separate RS via a trusted public JWKS.
- **Wrong issuer, wrong audience, wrong token type** are rejected even when the signature is valid.
- **Expired/nbf/missing scope** are rejected per token validation policy.
- **Disabled key** cannot sign new JWTs through the signing service.
- **Public JWKS** has no private fields.
- **Concurrent activation/rotation** does not cause `unknown kid` or fallback to trust outside the allowlist.

A local self-test is only one layer. **End-to-end tests must use real issuer/RS components and configurations** in an authorized environment, without copying the private signing key to the Resource Server.

## 26. Common design scenarios

### Case A — Startup regenerates the RSA key on every run

An AS service has code that generates a new RSA key pair every time the container starts. JWTs issued before a restart used K-old, while the JWKS after restart only contains K-new.

**Consequence:** RSs can no longer verify old JWTs; users receive 401 even though their tokens have not expired. If multiple AS replicas generate their own keys, the same issuer may issue tokens with inconsistent `kid`/key material.

**Proper design:**

1. Generate signing keys through a **centralized key management process**.
2. Store the key handle/state and public key in a trusted registry, independent of container lifecycle.
3. AS replicas use the signing key/version per shared control-plane state.
4. Pre-publish JWKS and plan rotations.
5. On restart or scaling, never auto-generate a new key without an approved key-generation operation.

### Case B — Two environments share the same HS256 secret

Staging and Production share the same HMAC key due to copied configuration. Staging leaks its config, allowing an attacker to forge HS256 tokens if the production verifier uses the same key and has loose issuer/audience policies.

**Lesson:** generate keys independently per environment, issuer, and purpose; do not rely solely on an `APP_ENV` variable inside claims for cryptographic isolation. Production RSs must strictly check `iss`/`aud`/`typ` and reject staging JWTs.

### Case C — JWKS accidentally includes private `d`

A pipeline serializes the full RSA JWK into the public JWKS endpoint, exposing `d` or private CRT fields.

**Severity:** this is a **private signing key leak**, not a minor formatting bug.

**Response:** disable/rotate the key, withdraw public trust for the leaked key, investigate copies of the JWKS in caches/CDNs/logs, and execute the incident playbook. Merely removing `d` from the response after exposure **is not enough**.

### Case D — Signing new tokens before RSs know the `kid`

The AS switches to K-new; RSs cache a JWKS containing only K-old. New JWTs carry `kid` K-new and get rejected.

**Fix:** pre-publish K-new, verify RSs support the new key/alg before activation; refresh JWKS from the trusted URI with throttling. Never read an arbitrary `jku` from the token to bypass `unknown kid` errors.

### Case E — Non-exportable KMS key, but signing API is too open

The private key cannot be exported, yet an internal signing API allows a low-privilege service to sign arbitrary claims. An attacker compromises that service and requests a signed JWT with admin scope.

**Lesson:** non-exportable only protects **key material**, not all **signing operations**. Restrict callers, key purpose, TTL/scope/audience, issuance approvals, and audit.

### Case F — Using an RSA public key as an HMAC secret

A JWT verifier allows both HS256 and RS256, picks `alg` from the header, and uses the same key bytes for both verification paths. An attacker uses the (non-secret) public key to compute an HMAC tag on a forged token.

**Correct behavior:** the verifier must enforce an allowlist and key-type binding; an RS256-only endpoint **rejects HS256 tokens** even if an HMAC tag computed using the public key bytes matches.

### Case G — K-new generated in HSM, but algorithm not yet supported by RS

The AS chooses Ed25519, while some RSs run a JOSE library that does not yet understand OKP/EdDSA JWKs. New tokens receive 401.

**Proper approach:** test compatibility **before activation**, or choose an algorithm supported by AS/RS and compliance policy. Never convert a public Ed25519 key into EC P-256 or skip signature validation for “compatibility”.

### Case H — Signing key compromise and JWKS caching

An attacker obtains private K-old. The AS rotates to K-new and removes K-old from JWKS, but many RSs still cache public K-old.

**Risk:** the attacker can still mint forged JWTs accepted by those RSs.

**Remediation:** emergency trust removal, cache invalidation, check every RS/edge/replica, measure SLO, and audit. Do not merely look at KMS `DisableKey` status and declare forgery prevented.

## 27. Negative tests for the signing key generation workflow

| Test | Scenario | Expected Outcome |
| --- | --- | --- |
| **HS256 256-bit secret** | Generate 32 bytes via CSPRNG. | Key meets HS256 minimum per JWA. |
| **Short HMAC secret** | 8 bytes or a passphrase. | Rejected by policy. |
| **Fixed-seed RNG** | Use predictable deterministic seed for production key. | Rejected by security review/test. |
| **Same key after restart** | AS restarts. | Does not auto-rotate/mint keys outside change process. |
| **Two replicas** | Two AS instances for the same issuer. | Sign with the registry-synchronized key/version. |
| **RSA key too short** | 1024-bit RSA for RS256. | Rejected per JWA/policy. |
| **RSA wrong alg** | PS256 key used to sign RS256 against policy. | Signer rejects. |
| **RSA private/public match** | Sign with private K-new, verify with public K-new. | Succeeds. |
| **RSA wrong public key** | Verify with K-other. | Fails. |
| **RSA payload tamper** | Modify signing input after signing. | Verification fails. |
| **PSS wrong salt/hash params** | Parameters deviate from PS256 profile. | Verification fails. |
| **EC wrong curve** | P-384 key used for ES256. | Rejected per alg/curve policy. |
| **ECDSA bad nonce** | Provider/test harness uses a fixed nonce. | Weak implementation rejected. |
| **ECDSA bad JOSE encoding** | Raw DER signature used in ES256 JWS. | Decoder rejects. |
| **Ed25519 unsupported** | RS/JOSE library does not understand EdDSA. | Do not activate before readiness; do not skip verify. |
| **KMS unauthorized Generate** | Caller lacks GenerateKey permission. | Access denied, audited. |
| **KMS unauthorized Sign** | RS attempts to call Sign. | Denied. |
| **KMS signing service overgrant** | Untrusted caller requests signing admin scope. | Sign blocked by issuance policy. |
| **KMS unavailable** | Sign timeout/throttle. | Do not fall back to signing with compromised key. |
| **Public JWKS only** | Export public RSA/EC/OKP fields. | No private `d`, `p`, `q`, `dp`, `dq`, `qi`, or symmetric `k`. |
| **Symmetric JWK leak** | `oct` JWK with `k` exposed on public endpoint. | Fail build/deploy security gate; incident if already exposed. |
| **Unknown kid** | Token presents kid not in trusted JWKS. | RS rejects/performs bounded refresh of trusted JWKS. |
| **kid duplicate** | Two keys in same issuer/key set share a kid. | Registry rejects ambiguity. |
| **kid reused** | New key uses an old kid still in cache. | Do not activate config causing key confusion. |
| **Same kid across issuers** | Issuer A and B share kid. | RS never uses the wrong issuer's key. |
| **Untrusted jku** | JWT points to attacker JWKS. | RS does not fetch/trust that key. |
| **Embedded private JWK** | Header/endpoint contains private material. | Reject and trigger incident. |
| **alg=none** | Unsigned JWT. | RS rejects. |
| **HS/RS confusion** | HS256 tag computed from RSA public key bytes. | RS256-only verifier rejects. |
| **Wrong key use** | Encryption key used to sign. | Signer rejects per policy. |
| **Wrong environment** | Staging key signs prod token. | Production RS rejects. |
| **Wrong token type** | ID token presented to Orders API. | RS rejects type/aud. |
| **Wrong issuer** | JWT signed by another issuer. | RS rejects. |
| **Wrong audience** | Payments JWT sent to Orders. | RS rejects despite valid signature. |
| **Expired token** | `exp` in the past. | RS rejects. |
| **Missing scope** | AT lacks `orders:read`. | RS denies endpoint. |
| **Cross-tenant** | Valid token but resource belongs to another tenant. | RS denies permission. |
| **K-new prepublish** | K-new in JWKS before activation. | RS verifies canary token. |
| **Unknown key after activation** | An RS has not refreshed JWKS. | Caught by rollout, without weakening security. |
| **Old key verify-only** | AS requested to sign with K-old. | Sign rejected; RS can verify valid old tokens. |
| **Compromised key disabled** | K-old exposed. | All RSs forced to withdraw trust within SLO. |
| **JWKS cache stale** | RS still trusts compromised K-old. | Test detects containment failure. |
| **Backup restore compromised** | DR attempts to restore K-old marked compromised. | Blocked per policy. |
| **Private key in logs** | Debug logs private PEM. | Security gate detects, triggers key exposure handling. |
| **Secret in CI config** | HMAC key committed to repo. | Secret scanning detects, rotate. |
| **Audit missing approval** | Admin activates key violating policy. | Blocked and audited. |
| **Key deletion without review** | Deleting a key with unexpired JWTs. | Blocked or requires approval per policy. |
| **Repeated activation request** | Retry idempotency. | Does not create unintended multiple key versions. |
| **Signer algorithm fallback** | PS256 Sign fails, service arbitrarily tries RS256. | Blocked, never auto-switch alg. |
| **Signing burst** | Caller signs abnormal volume. | Rate limit/alert; private key not exposed. |

### Minimal required test suite

~~~text
A. Sign with private K-new -> verify with public K-new: PASS.
B. Tamper payload -> verify signature: FAIL.
C. Use public K-other or wrong algorithm -> verify: FAIL.
D. Use valid signature but wrong audience/type -> RS DENY.
E. Disable signing key -> AS cannot mint using it.
F. Publish only public JWK; reject leaked private JWK.
~~~

## 28. Production checklist for “Generating a signing key”

1. **Issuer:** Which issuer and trust domain does the key belong to?
2. **Purpose:** Does it have a specific purpose such as AT, ID token, or client assertion?
3. **Trust model:** Who signs, who verifies? Is private/public separation needed?
4. **Algorithm:** Is HS256, RS256, PS256, ES256, or EdDSA permitted by profile/policy?
5. **Key strength:** Does the HMAC secret, RSA modulus, or EC curve meet requirements?
6. **Entropy:** Generated from CSPRNG/HSM/KMS, not fixed seeds/passwords/timestamps?
7. **Environment:** No sharing keys between staging and production when policy requires separation?
8. **Key custody:** Is the private key/non-exportable secret held inside a secure boundary?
9. **No export:** Is private material prevented from leaking into debug output, logs, build artifacts, or JWKS?
10. **Access control:** Does only the AS signing service have Sign permission, and RSs only fetch public keys?
11. **MFA/JIT/approval:** Do key administrators have risk-appropriate approval steps?
12. **Metadata:** Is the key registered with issuer, kid, alg, kty, use, purpose, owner, and state?
13. **kid uniqueness:** No ambiguous collisions within the issuer key set, no arbitrary reuse?
14. **JWKS:** Publishes only public parameters, no `d`/`k`/private CRT fields?
15. **Trusted JWKS:** Do RSs load from configured issuers without trusting arbitrary `jku`/`jwk`?
16. **Key type binding:** No using an HS256 secret as an RSA public verification key or vice versa?
17. **Algorithm allowlist:** Are `alg=none` and out-of-policy algorithms rejected?
18. **Self-test:** Sign/verify passes with matching private/public and fails on tampering?
19. **End-to-end:** Does RS verify via real JWKS without copying the private key?
20. **Claims:** Are tokens still checked for issuer, audience, exp, type, scope, and permission?
21. **Token separation:** Are ID/AT/assertion/logout validators kept separate?
22. **Activation:** Is the public key pre-published and RS readiness verified?
23. **Rotation:** Are stop-signing, verify-only, and retirement milestones defined by TTL?
24. **Compromise:** Is there an emergency disable and trust withdrawal from JWKS caches/RSs?
25. **Backups:** Is DR/recovery aligned with key custody policy without plaintext backups?
26. **Disabled key:** Does the signing service refuse to mint tokens with non-ACTIVE keys?
27. **Observability:** Are there metrics for `unknown kid`, `invalid signature`, KMS errors, and activation lag?
28. **Audit:** Are actor, approver, key handle, action, time, and outcome logged without secrets?
29. **Rate limits:** Is KMS Sign protected from abuse by a compromised service?
30. **Key separation:** Is the signing key not arbitrarily reused for webhooks, logging, TLS, or encryption?
31. **SLO:** Can you confirm all RSs trust K-new or have withdrawn K-old per requirements?
32. **Negative tests:** Have key confusion, jku, wrong alg, wrong issuer/aud, stale cache, and compromise been tested?

## Conclusion

**Generating a signing key** is an architectural decision about **entropy sources, algorithms, signing responsibilities, trust boundaries, and lifecycle**, not merely calling `KeyPairGenerator` or creating a 32-byte secret.

- With **HS256**, you need a sufficiently strong random HMAC secret and must understand that **any verifier knowing the secret can also create a valid MAC**.
- With **RS256/PS256/ES256/EdDSA**, you must generate the proper key pair/curve in an approved provider, keep the **private key** at the Authorization Server/HSM/KMS, and publish the **public verification key** via a trusted JWKS.
- A newly generated key must have **issuer, kid, alg, purpose, activation state, ownership, and a rotation plan**. Only activate after RSs are ready to verify signatures.
- The signing API must be **authorized and controlled**; a non-exportable key can still be abused to sign wrong claims if the AS is compromised.
- **A valid signature is only one step**: RSs must still check token type, issuer, audience, expiration, scope, principal, revocation, and business permissions.

A secure token system must treat signing keys as **trust roots with a complete lifecycle**: generate properly, protect, publish public keys accurately, restrict signing permissions, monitor, rotate, back up/restore, and respond urgently upon compromise.

### References

- [RFC 7515 — JSON Web Signature (JWS)](https://www.rfc-editor.org/rfc/rfc7515)
- [RFC 7517 — JSON Web Key (JWK)](https://www.rfc-editor.org/rfc/rfc7517)
- [RFC 7518 — JSON Web Algorithms (JWA)](https://www.rfc-editor.org/rfc/rfc7518)
- [RFC 7519 — JSON Web Token (JWT)](https://www.rfc-editor.org/rfc/rfc7519)
- [RFC 8037 — CFRG Elliptic Curve EdDSA for JOSE](https://www.rfc-editor.org/rfc/rfc8037)
- [RFC 7638 — JSON Web Key (JWK) Thumbprint](https://www.rfc-editor.org/rfc/rfc7638)
- [RFC 8414 — OAuth 2.0 Authorization Server Metadata](https://www.rfc-editor.org/rfc/rfc8414)
- [RFC 8725 — JSON Web Token Best Current Practices](https://www.rfc-editor.org/rfc/rfc8725)
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068)
- [RFC 2104 — HMAC: Keyed-Hashing for Message Authentication](https://www.rfc-editor.org/rfc/rfc2104)
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700)
- [NIST SP 800-57 Part 1 Rev. 5 — Recommendation for Key Management](https://csrc.nist.gov/pubs/sp/800/57/pt1/r5/final)
- [NIST SP 800-133 Rev. 2 — Recommendation for Cryptographic Key Generation](https://csrc.nist.gov/pubs/sp/800/133/r2/final)
- [NIST SP 800-90A Rev. 1 — Recommendation for Random Number Generation Using Deterministic Random Bit Generators](https://csrc.nist.gov/pubs/sp/800/90/a/r1/final)
- [OWASP Key Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Key_Management_Cheat_Sheet.html)
- [OWASP JSON Web Token Cheat Sheet for Java](https://cheatsheetseries.owasp.org/cheatsheets/JSON_Web_Token_for_Java_Cheat_Sheet.html)
- [OWASP Cryptographic Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Cryptographic_Storage_Cheat_Sheet.html)
