# Key generation

## 1. Key generation establishes a root of trust

Key generation is the process of creating key material that satisfies algorithmic requirements, intended usage, and protection boundaries. It is not merely picking a string of sufficient length and naming it a key.

If an AES key is 256 bits long but derived from a timestamp or a predictable seed, representation length does not make it correspondingly unpredictable. If a private key is generated properly yet appears in provisioning logs, the key generation process has also failed its security objective. If a key generated in development is reused in production, environment boundaries are broken from the start.

In the security requirements module, a key generation requirement must answer: what the key serves, who may request generation, which profiles are allowed, which randomness source is used, where key material appears, and what conditions permit transitioning to active use.

NIST SP 800-133 Rev. 2 provides recommendations for cryptographic key generation. Selecting the mechanism must sit within the system's cryptographic and key management design rather than an arbitrary string-generation helper. [NIST: Recommendation for Cryptographic Key Generation](https://csrc.nist.gov/pubs/sp/800/133/r2/final).

This lesson uses a learning platform scenario with report data requiring encryption and certificates requiring signing. The profiles, metadata, and limits in the examples are illustrative choices, not evidence that an actual system has created or activated keys.

## 2. Distinguish key material from identifiers and parameters

| Component | Example role | What must not be confused |
| --- | --- | --- |
| Symmetric secret key | Encrypt data or generate MAC per profile | Do not use one key for every purpose merely because the byte count matches |
| Private key | Sign or perform asymmetric scheme operations | Not an arbitrary string replaceable by a password hash |
| Public key | Verify or participate in the corresponding scheme | Needs trusted binding to owner/purpose, not secrecy like a private key |
| Key ID/reference | Locate a key in a registry/provider | Not key material and does not grant permission to use the key |
| Alias | Point to a key version per policy | Changing an alias does not mean keys were regenerated or data rotated |
| Nonce/IV | Parameter for an encryption/protocol operation | Has scheme-specific conditions; does not replace a key |
| Salt | Parameter for a derivation/password hashing mechanism | Does not add secret entropy to a predictable password |

A UUID may suit a request ID or key ID, yet that does not make it a way to generate an AES-256 key. Hashing an identifier to obtain 32 bytes likewise does not turn it into key material with an appropriate entropy source.

For asymmetric cryptography, public and private keys share a mathematical relationship defined by the algorithm. Use the key-pair generator of an approved scheme; do not construct two byte arrays manually and treat them as a key pair.

## 3. Key length does not equal entropy

Entropy relates to the unpredictability of the value generation source. For key generation, what matters is that an adversary cannot narrow the key down to a small candidate set due to a predictable seed, procedure, or system state.

Suppose a procedure selects from a small set of seeds and hashes the seed into a 256-bit string. Anyone knowing the procedure can test the initial seed set; the output bit count does not add corresponding independent secret entropy. This is why keys must not be generated via methods such as:

```text
SHA-256(current time)
SHA-256(tenantId + service name)
password.getBytes() truncated or padded to 32 bytes
Random with a fixed or predictable seed
```

The lines above are anti-patterns to avoid, not fallback options when the system lacks entropy.

Effective strength also depends on algorithm, parameters, provider, secrecy maintenance, and usage limits. Do not compare security strength across all key types solely by byte length: an elliptic curve key pair and an RSA key do not share the same size scale.

Requirements must lock down profiles per key type, rather than a generic rule like "all keys at least N characters." Base64 characters, raw byte count, and security strength level are distinct concepts.

## 4. CSPRNG and entropy sources must belong to a controlled platform

A CSPRNG is a cryptographically secure pseudorandom number generator suited for cryptographic goals. An implementation may use a deterministic algorithm internally, initialized and managed with an appropriate entropy source so outputs are unpredictable under the threat model.

A conceptual flow:

```text
OS/provider entropy source and mechanism
→ initialize/reseed generator per design
→ key generation primitive by algorithm and parameters
→ key material within chosen boundary
```

NIST SP 800-90A describes DRBGs; SP 800-90C describes RBG constructions combining relevant components. Do not equate calling an arbitrary PRNG function with a managed cryptographic bit-generation system. [NIST SP 800-90A Rev. 1](https://csrc.nist.gov/pubs/sp/800/90/a/r1/final), [NIST SP 800-90C](https://csrc.nist.gov/pubs/sp/800/90/c/final).

### 4.1. In Java, use purpose-built APIs

`SecureRandom` is the Java API for cryptographic randomness; specific providers have corresponding initialization mechanisms and entropy sources. Application-provided seeds must be unpredictable as required by the API. Do not use time, PID, tenant ID, or request ID as a secret seed source. [Oracle Java 17: SecureRandom](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/security/SecureRandom.html).

`Random`, `ThreadLocalRandom`, `SplittableRandom`, or RNGs designed for simulation/load optimization do not become CSPRNGs merely because their output appears well-distributed.

Do not add a `setSeed` call with a timestamp assuming it increases security. Seed supplementation and initialization semantics depend on the API/provider; what must hold true is that the application never replaces proper entropy gathering with a predictable value.

### 4.2. Do not trade a secure profile for a performance metric

Certain entropy sources or provider operations may block under specific conditions. Test startup, concurrent load, and failure behavior in realistic environments instead of switching to a weak RNG to cut latency.

`getInstanceStrong()` is not standalone proof that all key generation requirements are met, nor does it automatically satisfy every latency target. Projects must select supported providers/profiles, understand their behavior, and plan for when required sources are unavailable.

### 4.3. Account for cloning, snapshots, forks, and recovery

If an environment duplicates generator state, conditions can arise where two instances start from correlated states. Specific likelihood depends on runtime, OS, provider, and reseeding mechanisms; do not assume all platforms handle this identically.

Environment inventories must include containers, VM snapshots, restores, process forks, or images containing pre-initialized state if the architecture uses them. Never bake key material or secret RNG state into a golden image shared across nodes.

Checking that multiple generated keys do not collide is only a sample-level signal. Primary evidence remains the entropy source, construction/provider, operational practices, and actual state-cloning conditions.

## 5. Key generation profiles must bind to purpose

In the learning platform scenario, the following illustrative profiles may be selected:

| Profile | Purpose | Parameters and boundaries to lock down |
| --- | --- | --- |
| Report data key | Protect report content | E.g., AES-256; DEK may exist in-process per envelope encryption policy |
| Report wrapping key | Protect DEKs | KEK generated/managed in KMS/HSM within approved boundary |
| Certificate signing key | Sign course certificates | E.g., Ed25519 in a compliant environment/provider; private key has non-exportable policy if required |
| Integration MAC key | Authenticate messages of an integration | E.g., HMAC-SHA-256 with 256-bit secret key, dedicated integration scope |

This is not a mandatory selection table for all projects. Where an environment has specific protocol profiles, providers, or certification conditions, the approved choices must be used. Having a standard algorithm name does not itself prove every module/provider in use satisfies those requirements.

### 5.1. Separate purpose and environment from creation time

Do not generate one master secret and copy the same bytes across encryption, signing, MAC, dev, and production. Different purposes carry different permissions, mechanisms, and lifecycles.

A key with a clear owner, environment, and purpose limits impact if exposed. If using a derivation strategy from a root key instead of generating each key independently, there must be a KDF, domain separation, and dedicated policy; never reuse root material directly across operations.

### 5.2. Do not let requests pick arbitrary crypto profiles

A provisioning API should accept a granted intent such as "create a signing key for this issuer," which the server maps to an allowed profile. Do not accept an open object containing arbitrary algorithm, curve, key length, provider, export flag, and key URL passed straight down to infrastructure.

Parameters that administrators genuinely need to choose must have allowlists and corresponding permissions. Do not allow a workload authorized only for DEKs to create production signing keys or request private key export.

## 6. Java example: generating keys with algorithm primitives

The following Java 17 example illustrates software key generation. It does not persist keys, output bytes to console/files, or replace a KMS/HSM service when requirements place key material within that boundary.

```java
import java.security.GeneralSecurityException;
import java.security.KeyPair;
import java.security.KeyPairGenerator;
import java.security.SecureRandom;
import java.security.spec.NamedParameterSpec;
import javax.crypto.KeyGenerator;
import javax.crypto.SecretKey;

public final class KeyGenerationExamples {
    private static final SecureRandom RANDOM = new SecureRandom();

    public static SecretKey newReportDataKey() throws GeneralSecurityException {
        KeyGenerator generator = KeyGenerator.getInstance("AES");
        generator.init(256, RANDOM);
        return generator.generateKey();
    }

    public static SecretKey newIntegrationMacKey()
            throws GeneralSecurityException {
        KeyGenerator generator = KeyGenerator.getInstance("HmacSHA256");
        generator.init(256, RANDOM);
        return generator.generateKey();
    }

    public static KeyPair newCertificateSigningPair()
            throws GeneralSecurityException {
        KeyPairGenerator generator = KeyPairGenerator.getInstance("Ed25519");
        generator.initialize(NamedParameterSpec.ED25519, RANDOM);
        return generator.generateKeyPair();
    }

    private KeyGenerationExamples() {}
}
```

`KeyGenerator` creates secret keys for the algorithm; explicitly initializing key size and random source avoids unintended reliance on provider defaults. `KeyPairGenerator` generates public/private key pairs with corresponding parameters. [Oracle: KeyGenerator](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/javax/crypto/KeyGenerator.html), [Oracle: KeyPairGenerator](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/security/KeyPairGenerator.html), [Oracle: NamedParameterSpec](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/security/spec/NamedParameterSpec.html).

The names and parameters in the example represent fixed application profiles. If the runtime/provider does not support the profile, the integration layer must report a provisioning error per contract; never swap algorithms or reduce key size silently to return success.

A public method returning a `SecretKey` or `KeyPair` does not guarantee non-exportability. In software providers, key material may reside in the heap. Use this model only when that boundary meets the use case's goals.

The example does not authorize calls from arbitrary requests. A real service must verify actor/workload, tenant/purpose, and the provisioning workflow before invoking the generation path, and protect the result before activation.

Do not call `getEncoded()`, serialize objects, or use `toString()` as a logging step "to verify the key generated." If a key export format is genuinely required, it is a separate operation with its own export policy and protection channel.

## 7. Choose the right generation boundary: JVM, KMS, or HSM

The following two requirements are different:

```text
A. The key is generated using an appropriate CSPRNG inside the application process,
   then wrapped and stored according to policy.

B. The private key is generated inside a hardware/service boundary,
   is never exported in plaintext, and the application receives only a key handle/public key.
```

If the goal is B, generating the key in the JVM and then importing it into an HSM does not make the initial generation "key material that never left the HSM." Key origin and export/import history must be described accurately.

### 7.1. Not all KMS APIs keep keys outside the process

Some data key generation APIs intentionally return a plaintext DEK for the application to encrypt data, alongside a wrapped copy of the DEK. For instance, AWS KMS documentation describes `GenerateDataKey` under that model. This is a difference in API boundaries, not an assertion that every API named KMS returns a non-exportable handle. [AWS KMS: Generate data keys](https://docs.aws.amazon.com/kms/latest/developerguide/data-keys.html).

When using plaintext DEKs, limit lifetime, copies, logs, caches, and crash dumps per policy. Wrapped DEKs may be stored alongside ciphertext under an envelope encryption design; KEKs and unwrap permissions must remain separate from mere storage read permissions.

### 7.2. Do not confuse key creation permission with usage or export permission

An identity permitted to provision keys may not need to decrypt/sign business data. A workload permitted to use an existing key may not need permission to create, import, modify policy, or delete keys.

Permission matrices must separate these operations according to the specific system. Being able to call a key creation API does not prove the resulting key has the correct policy, tenant, or readiness for use.

## 8. Generation, derivation, agreement, and import are distinct sources

| Key material source | Meaning | Specific requirements |
| --- | --- | --- |
| Fresh generation | Create material via an approved mechanism | Entropy, algorithm, boundary, and ownership |
| Derivation | Create keys from an input secret via a KDF | Root quality, salt/context, domain separation, and scope |
| Key agreement | Two parties establish a secret via a protocol | Peer authentication, parameters, KDF, and protocol transcript/context |
| Import | Bring pre-existing material into a provider | Origin, transport channel, verification, and export/import policy |
| Restore | Recover material/key state from backup | Integrity, recovery authorization, and impact on usage state |

HKDF is an extract-and-expand KDF for appropriate designs; it does not create additional independent entropy merely from longer output and does not replace password hashing when inputs are guessable passwords. KDF context enables purpose separation when specified and used properly. [RFC 5869: HKDF](https://www.rfc-editor.org/rfc/rfc5869.html).

Do not invent a custom derivation algorithm merely so each tenant gets a different string. If choosing derived keys, the design must lock down root scope, unambiguous labels/contexts, crypto profile, rotation, and consequences of root exposure.

Key agreement in TLS or other protocols should be handled by the protocol implementation. Generating a key pair manually in the application does not establish a secure authenticated channel between two parties.

## 9. Creation success does not imply activation permission

A workflow for long-lived managed keys may separate states:

```text
Authorized request
→ generate material in the right boundary
→ attach metadata and policy
→ check capability/consistency
→ record provisioning evidence
→ activate for the locked-down purpose
```

If the provider has created the key but policy attachment or registry registration fails, the key must not appear by default as an active application key. Clear pending/failed states and reconciliation tasks belonging to an authorized control plane are required.

### 9.1. Metadata must accurately describe provenance

For the scenario's managed signing key, the registry may record:

| Metadata | Meaning to preserve |
| --- | --- |
| `keyId` and version | Stable identifier within a controlled namespace |
| `purpose` | Restricted to issuing certificates for the designated issuer |
| `environment`/owner | Environment and responsible unit |
| `profileRevision` | Which algorithm/parameter/provider policy was approved |
| `origin` | Generated inside boundary, imported, derived, or restored |
| `providerReference` | Handle created/reconciled from trusted provider |
| `exportPolicy` | Exportable or non-exportable requirement and verified capability |
| `state` | Pending, active, or corresponding control state |
| `generationOperation` | Links creation request, actor/workload, and evidence |

Metadata stating `NON_EXPORTABLE` does not enforce that property on its own. If requirements demand that the provider prevent export, real capabilities/policies must be verified; a database label does not stop a process already holding raw key bytes from copying them.

The registry must maintain integrity of the key–owner–purpose binding. Never allow a request to swap tenant A's provider reference for tenant B's key simply because that handle exists.

### 9.2. Validation is not re-implementing cryptographic math

Verify the actual profile, algorithm/parameters, and key usability via provider APIs. For key pairs, appropriate consistency checks or self-tests may confirm the pair performs operations correctly; use supported mechanisms rather than writing arithmetic checks for an algorithm from scratch.

A successful sign-then-verify test proves the key pair matches for that test; it does not prove strong entropy or that the private key has never been exposed. Evidence must combine generation origin, boundary, permission policy, and capability test results.

For non-exportable keys, do not require exporting plaintext just to measure byte length in tests. Use provider/attestation/capability details accepted under the profile alongside appropriate operational checks.

### 9.3. Activation and public-key distribution must align

A new signing key may require distributing its public key and metadata to verifiers before or at the scheduled activation gate. Do not issue certificates with a key that supported consumers have no trusted way to recognize yet.

For data keys/KEKs, ensure references and usage permissions match the data path before switching the write alias. Generating a new key does not mean old data has rotated or all readers understand the new version.

These gates apply per key type. Do not impose manual approval ceremonies and long-term registry entries on every ephemeral TLS session key as if it were a long-lived root signing key; protocol libraries and operational policies manage appropriate lifecycles for ephemeral material.

## 10. Retries, concurrency, and provisioning idempotency

### 10.1. Timeouts can happen after the provider creates the key

A control-plane client sends a key creation request, the provider finishes, and the response is lost. A blind retry can create another key, leave orphans, or point an alias to an unintended result.

An operation ID and idempotency/reconciliation mechanism designed around the provider API are required. If the provider does not support the necessary semantics, the control plane must maintain an appropriate journal/registry and reconciliation rules. Do not assume all create APIs are inherently idempotent.

Idempotency here means one logical request resolves to one resource per contract. It does not mean using the operation ID as a seed to regenerate identical raw key bytes. Turning a public request ID into a key generation source defeats entropy.

### 10.2. Do not activate based on random response order

When two provisioning/rotation requests run concurrently, do not let whichever response arrives later automatically become the active key merely because it arrived last. State transition authorization, versioning/compare-and-set, or corresponding registry coordination is required.

If generation fails, do not set the active alias to null or to an unapproved fallback key. The previous active key may only continue to be used if it still satisfies policy and limits; that must be a recorded state, not reported as "rotation succeeded."

### 10.3. Handle orphans with proper authority

A key created without complete registry binding must be detected and handled by procedure. It may need to remain pending for investigation or be cleaned up per retention/control-plane rules, but never let an application worker unilaterally delete production keys just because a prior response was missed.

Before destroying a suspected orphan key, verify its origin, references, and real dependencies. Its absence from one local table does not prove no data or consumer is using it.

## 11. Failure behavior and bootstrap

A system that generates keys must authenticate the workload/control plane before operating. This is bootstrap trust and must not be solved by hardcoding a master secret in an artifact and using it to protect every new secret.

Workload identity, provisioning permissions, and provider policies must be managed outside business inputs. When using HSM/KMS, connections, trust, and API permissions must all meet locked-down boundaries; never disable channel verification just to "get the key working first."

| Failure condition | Behavior to maintain |
| --- | --- |
| RNG/provider conditions unmet | Wait or fail per timeout/readiness policy; do not switch to weak randomness |
| Unsupported algorithm/parameters | Reject provisioning; do not silently downgrade length or swap scheme |
| Lacking creation permission in requested scope | Reject; do not try other privileged identities outside policy |
| Timeout after create | Reconcile operation before retrying/activating |
| Policy/metadata attachment fails | Do not publish unready key as active |
| Capability/consistency check fails | Do not use key as a valid result |
| Gate-required audit fails to record | Hold state per locked-down provisioning policy; do not report false success |

Availability must be engineered via timeouts, quotas, coordination, and recovery—never via a shared hardcoded default key when creation fails.

For frequently generated data keys, appropriate capacity and rate limits are needed. For critical root/signing keys, stricter approval workflows and separation of duties may be necessary. Do not apply identical manual ceremonies to every DEK, nor drop root ceremonies merely because DEK-generating workloads must be fast.

## 12. Audit and evidence without exposing key material

A successful provisioning event may record the following fields:

```json
{
  "event": "MANAGED_KEY_CREATED",
  "operationRef": "controlled-operation-reference",
  "keyRef": "provider-key-reference",
  "profileRevision": "certificate-signing-profile-1",
  "purpose": "learning-certificate-signing",
  "environment": "production",
  "state": "PENDING_ACTIVATION",
  "actorRef": "authorized-control-plane-identity"
}
```

This is an example audit schema, not an actual event generated in the lesson. It contains no raw key, seed, private parameters, or plaintext DEK.

Never log key objects, encoded keys, or full provider responses. An API returning both a plaintext data key and a wrapped key can leak material if middleware automatically captures bodies for debugging.

If a public key fingerprint is needed for reconciliation, use the representation/profile agreed upon for that public material. Do not hash a secret key and distribute it widely as a convenient identifier; key IDs/provider references usually suffice operationally without generating extra secret-derived data.

Audits also require read/write access control, integrity, retention, and reconciliation with the registry/provider. A `created` event does not prove a key is active; state transitions should be clearly separated to avoid misreporting provisioning progress.

## 13. Acceptable security requirements set

| ID | Sample requirement | Acceptance evidence |
| --- | --- | --- |
| SR-KG-01 | Each key type has an approved purpose, owner, environment, profile, and generation boundary | Key use-case matrix and profile revision |
| SR-KG-02 | New material uses an approved CSPRNG/key generator; never seeded from time, IDs, or predictable config | Review of RNG source, generator, and runtime configuration |
| SR-KG-03 | Algorithm, parameters, and provider are server-selected from an allowed set; no silent downgrade | Unknown input/profile and unsupported provider test cases |
| SR-KG-04 | Keys separated by purpose/environment or derived via standard KDF with specified scope | Inspection of registry, derivation context, and key usage paths |
| SR-KG-05 | Where non-exportable is required, material is generated within a compliant boundary and export capability is controlled | Provider/origin/policy evidence and unauthorized export test cases |
| SR-KG-06 | Plaintext keys appear only where/when policy permits, never in logs/artifacts/images | Inspection of provisioning, observability, and images/backups |
| SR-KG-07 | Create, use, import, export, activate, and destroy permissions are separated by role | IAM matrix and out-of-scope actor/workload test cases |
| SR-KG-08 | Keys become active only after metadata, policy, and required checks complete | Step-by-step failure cases and registry/provider readback |
| SR-KG-09 | Key creation retries/timeouts have clear idempotency or reconciliation; never seed from request ID | Lost response, retry, and orphan handling test cases |
| SR-KG-10 | Concurrency and restore do not violate platform key generation invariants | Multi-instance and architecture-specific snapshot/restore cases |
| SR-KG-11 | Key origin and key–owner–purpose binding are recorded accurately; never misclassify imported/restored as fresh generation | Reconciliation of metadata against actual provisioning paths |
| SR-KG-12 | RNG/provider/profile errors never fall back to weak keys or report false success | Controlled fault injection and active reference inspection |
| SR-KG-13 | Audits sufficiently link operation/key/profile/state without containing key material/seeds | Event inspection and middleware capture checks |
| SR-KG-14 | Signing/public-key distribution or data-key storage completes per gate before use | Cases where consumers/readers receive new versions as planned |

For ephemeral keys managed by protocol implementations, inventory/audit requirements apply at the right level: profile, module, and protocol policy. Do not require logging individual session keys into long-term registries or exporting material to prove they were generated.

A requirement stating merely "use SecureRandom" is insufficient to lock down SR-KG-01, 05, or 08. The same API can be invoked in the wrong boundary, keys exported post-generation, or activated before policy attachment.

## 14. Verification evidence design

This section describes how to verify a product implementation; it does not claim the tests below have been executed in this lesson.

### 14.1. Test case matrix

| Case | Condition/action | Expectation |
| --- | --- | --- |
| G1 | In-scope actor generates key per approved profile | Receives reference/result in correct boundary and state |
| G2 | Actor with wrong tenant/environment/purpose | Rejected before gaining creation or corresponding activation rights |
| G3 | Request for out-of-set algorithm, curve, length, or export flag | Rejected; not passed arbitrarily to provider |
| G4 | Runtime does not support profile | Clear error; no scheme swap or length reduction |
| G5 | Generate key pair and verify appropriate capability | Correct type/parameters; consistency passes without claiming entropy proof |
| G6 | Unauthorized request to export private key | Provider/boundary enforces rejection per contract |
| G7 | Provider finishes creation but response is lost | Retry/reconcile does not mis-activate keys or merge two operations into one |
| G8 | Policy or metadata attachment fails after create | Key is not published active prematurely |
| G9 | Two concurrent provisioning/rotation operations | Active reference follows coordination rules, not random response order |
| G10 | Multiple processes/nodes and supported restore modes | No shared material or dangerous state from fixed images/seeds |
| G11 | RNG/provider unavailable or permission denied | No default key or weak RNG substituted |
| G12 | Middleware/trace captures data-key API response | No plaintext key or seed exposed in observability channels |

Expectation G10 must rely on actual OS/provider mechanisms rather than assuming all runtimes clone identical state or safely reseed automatically. If an environment does not support a given snapshot/fork pattern, deployment policy must prevent or explicitly document that scope.

### 14.2. Proving the right boundary without pulling keys out

For non-exportable keys, verify key origin, capabilities, and permissions using profile-accepted API/attestation/provider info. A rejected export test is valuable, yet it still requires verifying the key was generated inside the right boundary rather than imported after existing in plaintext elsewhere.

For wrapped software-generated DEKs, verify raw data travels only through permitted paths and is never saved alongside wrapped DEKs by mistake. Never add an operation that writes keys to a file just to make test reports "easier to inspect."

### 14.3. Randomness tests do not replace generation source review

A PRNG with a fixed seed can still produce random-looking output that passes simple statistical checks. Therefore, never mark PASS solely based on histograms, bit ratios, or zero collisions across a few thousand samples.

Evidence must combine the implementation/provider used, entropy source, parameters, runtime configuration, and lifecycle conditions. Primitive test vectors or self-tests verify correctness, not that key material remained secret throughout the entire workflow.

### 14.4. Must check state after failures

After a timeout or activation failure, read back the registry and provider with authorized test permissions. Determine which keys exist, their current states, which alias is active, and which operations remain pending. An HTTP error does not prove the provider created nothing.

Similarly, a success response from create does not prove the key has the right owner and usage permissions. The final gate must reconcile committed attributes before allowing workloads to use it.

## 15. Assumptions to discard

**"32 bytes is a good AES-256 key."** An appropriate entropy source and generator are required; padding or hashing a guessable value does not add corresponding secrecy.

**"Each tenant has a UUID, so each tenant has a secret."** A key ID does not replace key material and is not a KDF. Keep identification separate from key generation.

**"Calling KMS means keys never enter the heap."** Look closely at the operation. A data-key API may return plaintext material by design.

**"Once imported into an HSM, origin can be recorded as generated inside."** Key creation and export history cannot be rewritten by where the key is currently stored.

**"Retrying with the same seed solves idempotency."** Idempotency coordinates resources/operations; public IDs must never become predictable key sources.

**"If a key isn't in the application table, just delete it at the provider."** It could be an unreconciled operation or used by another consumer. Orphan handling requires proper authority and dependency checks.

**"A passing sign/verify check proves a strong key."** It verifies a functional property of the key pair, not entropy or secrecy maintenance.

**"If the provider fails, use a hardcoded backup key to avoid downtime."** Availability must never be achieved by abandoning provisioning security objectives.

## 16. Practice exercise

A platform currently generates report keys by hashing `tenantId + currentTimeMillis`, creates signing keys in the JVM before importing them into an HSM, and blindly retries create calls on lost responses. Operations logs full provider responses for reconciliation.

Design a replacement workflow:

1. Lock down profiles and boundaries for report DEKs, KEKs, and signing keys; specify exactly when plaintext is permitted in-process.
2. Replace the generation source with appropriate primitives/providers and document container/snapshot/restore assumptions.
3. Separate create, use, export, and activate permissions; define accurate provenance metadata for each key type.
4. Design retry/idempotency and reconciliation without regenerating keys from request IDs.
5. Write the activation gate along with failure behavior when policy attachment, capability checks, or auditing fails.
6. Propose three acceptance cases proving the correct boundary, no material exposure, and no mis-activated keys after timeouts.

Results must show keys are generated properly, in the right place, and for the right purpose before use. Secure key generation is a controlled workflow from entropy source to activation authorization—not merely a call returning a fresh byte array.
