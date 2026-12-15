# Verification Cost of HMAC, RSA, ECDSA, and EdDSA Under Real-World Load

## 1. Why Measure JWT Verification Cost?

In a system using JSON Web Tokens (JWT), the issuer typically signs a token upon issuance, whereas a resource server may verify the token on nearly every protected request. If an access token is used for thousands of requests, the verification cost may be repeated many times while the signing cost occurs only once when the token is issued.

Therefore, choosing a signature algorithm should not rely solely on token generation speed or a generic benchmark table. You need to examine:

- Signing cost at the Authorization Server (AS).
- Verification cost at the Resource Server (RS).
- The number of requests requiring verification per second.
- The number of issuers, resource servers, and key rotations.
- Signature size and total token size.
- Cost of token parsing, key selection, JWKS caching, and claims validation.
- Support from libraries, operating systems, CPUs, HSMs, or cryptographic providers.
- Security strength, key distribution capability, and blast radius if a key is compromised.

An algorithm with fast verification but a large signature can increase bandwidth and gateway overhead. An algorithm with a small signature whose library on the target deployment platform is not optimized can perform worse in practice than expected.

**The cost to optimize is the cost of the entire request processing path in a real environment, not just the execution time of a verify function.**

This article belongs to the general **Security - JSON Web Token (JWT)** scope, focusing on comparing HMAC, RSA, ECDSA, and EdDSA under real-world load, independent of programming language or framework.

## 2. What Costs Exist in the JWT Processing Path?

### 2.1. Separating Cryptographic Cost from Surrounding Costs

When a resource server receives a JWT, the processing path typically includes:

1. Receiving the HTTP request and extracting the Bearer token.
2. Checking size, syntax, and parsing compact serialization.
3. Reading the protected header to obtain the algorithm and key identifier.
4. Selecting the verification key from the configured key cache/JWKS.
5. Computing and verifying the signature or MAC.
6. Validating issuer, audience, time, token type, and required claims.
7. Constructing the principal/security context.
8. Evaluating authorization policies and executing business logic.

Only step 5 is cryptographic verification. The other steps also incur CPU, memory, network, and latency costs. If every request fetches JWKS, parses PEM, or reinitializes the crypto provider, the benchmark will measure operational design flaws rather than the algorithm alone.

~~~mermaid
flowchart TD
    A["HTTP request"] --> B["Extract and parse JWT"]
    B --> C["Select issuer / kid / key"]
    C --> D["Verify HMAC or signature"]
    D --> E["Validate issuer, audience, time, profile"]
    E --> F["Create verified principal"]
    F --> G["Authorization policy"]
    G --> H["Business operation"]
    C -. "Cache miss / rotation" .-> K["JWKS or Key Provider"]
    K --> C
~~~

### 2.2. Issuance Cost and Verification Cost Differ

| Location | Work | Typical Frequency |
| --- | --- | --- |
| Authorization Server | Validate grant, build claims, sign token | On token issuance or refresh |
| Resource Server | Parse, select key, verify signature/MAC and claims | On each request carrying an access token, unless appropriately cached |
| JWKS/key provider | Distribute verification keys | On startup, cache expiration, or encountering a new key ID |
| Policy/data provider | Check permissions and business state | Per request or per cache/policy |

In systems that issue few tokens but verify very frequently, verification performance is typically more critical than signing performance. In systems that continuously issue assertions or serve many clients, signing cost can also become a bottleneck.

### 2.3. Not Every Request Needs Re-verification in the Same Way

A common secure default is verifying the signature on every request. Verification results or principals can be cached in certain architectures, but the cache must be bounded by:

- Token lifetime.
- Token or key revocation capability.
- Changes in account/permission state.
- Audience, issuer, and token profile.
- Replay risk or sender constraint.

Do not skip verification solely to increase throughput. If caching verified tokens, you must accurately evaluate the window during which a revoked token or rotated key could still be accepted.

## 3. How Do HMAC, RSA, ECDSA, and EdDSA Differ?

### 3.1. HMAC (HS256, HS384, HS512)

HMAC is a symmetric MAC mechanism. The issuer and every verifier hold the same secret:

~~~text
signature = HMAC(hash_function, secret_key, signing_input)
~~~

Characteristics:

- Computation is typically very fast, especially with HMAC-SHA-256 on optimized CPUs and libraries.
- MAC size is fixed by the hash function: HS256 is 32 bytes, HS384 is 48 bytes, HS512 is 64 bytes.
- Both verification and signing require the same secret.
- Any verifier holding the secret can also forge tokens if compromised.
- The secret must have sufficient entropy and minimum length per JWA.

HMAC typically has low cryptographic cost, but secret distribution cost and blast radius can be high in systems with many resource servers or multiple organizations.

### 3.2. RSA (RS256, PS256, and Variants)

RSA uses a private/public key pair. The issuer signs with the private key; the resource server verifies with the public key.

Characteristics:

- RS256 uses RSASSA-PKCS1-v1_5 with SHA-256.
- PS256 uses RSASSA-PSS with SHA-256 per JOSE-specified parameters.
- Signature length equals the RSA modulus size.
- RSA-2048 produces a 256-byte signature; RSA-3072 produces a 384-byte signature; RSA-4096 produces a 512-byte signature.
- RSA verification with the common public exponent 65537 can often be very efficient; signing with the private key is typically more expensive than verifying.
- RSA has broad compatibility, but its signatures are significantly larger than HMAC, ECDSA P-256, and Ed25519.

RS256 and PS256 are not the same algorithm simply because both use RSA and SHA-256. The verifier must allowlist the exact agreed-upon algorithm. PS256 support may vary across libraries and legacy systems.

### 3.3. ECDSA (ES256, ES384, ES512)

ECDSA uses elliptic curves. In JOSE:

- ES256 uses P-256 and SHA-256.
- ES384 uses P-384 and SHA-384.
- ES512 uses P-521 and SHA-512.

Characteristics:

- Signature size is smaller than RSA at commonly compared equivalent security levels.
- ES256 has a JOSE signature length of exactly 64 bytes: 32 bytes of R concatenated with 32 bytes of S.
- ES384 has a 96-byte signature; ES512 has a 132-byte signature.
- Some low-level cryptographic APIs represent ECDSA signatures in ASN.1 DER; JWS requires the fixed R || S representation. The JOSE library must convert the format correctly.
- Sign/verify speed depends on the curve, library, hardware, and provider.
- Signature generation requires a secure ECDSA nonce; reusing or improperly generating a nonce can leak the private key.

ECDSA is attractive when compact signatures are needed, but you must verify implementation quality, curve support, and signature format handling in the library.

### 3.4. EdDSA (Ed25519 and Ed448)

JOSE defines the EdDSA algorithm via RFC 8037. Common choices are Ed25519 and Ed448.

Characteristics:

- Ed25519 uses a 32-byte public key and a 64-byte signature.
- Ed448 uses a 57-byte public key and a 114-byte signature.
- EdDSA has fixed-size signatures and does not require DER-formatted R/S representation.
- Ed25519 has a deterministic signing procedure, avoiding the random nonce generation requirement of traditional ECDSA.
- EdDSA typically offers strong software performance and compact signatures, though actual performance still depends on the library/provider and platform.
- EdDSA support on legacy ecosystems or certain HSMs/providers may not be as uniform as RSA.

In JOSE, the algorithm name is `EdDSA`; the curve type is determined by the key. Do not assume every library supports every EdDSA variant.

## 4. Comparing Verification and Signing Costs

### 4.1. General Trends

The table below describes common trends, not a fixed performance ranking:

| Algorithm | Typical Verify Cost | Typical Sign Cost | Signature Size |
| --- | --- | --- | --- |
| HS256 | Very low | Very low | 32 bytes |
| HS384 | Low | Low | 48 bytes |
| HS512 | Low; processes more bytes than HS256 | Low; processes more bytes than HS256 | 64 bytes |
| RS256 | Often quite efficient with common public exponent | Significantly higher than verify in many implementations | Equal to modulus: 256 bytes for RSA-2048 |
| PS256 | Same RSA cost family; depends on PSS implementation | Typically more expensive than verify | Equal to modulus: 256 bytes for RSA-2048 |
| ES256 | Depends on P-256 optimization; typically moderate | Depends on library and nonce generation | 64 bytes |
| ES384 | Typically more expensive than ES256 due to larger curve | Typically more expensive than ES256 | 96 bytes |
| ES512 | Curve P-521 can consume noticeably more CPU | Can consume more CPU than ES256/ES384 | 132 bytes |
| EdDSA / Ed25519 | Typically efficient in modern software | Typically efficient in modern software | 64 bytes |
| EdDSA / Ed448 | Typically heavier than Ed25519 | Typically heavier than Ed25519 | 114 bytes |

You cannot conclude "HMAC is always fastest" or "Ed25519 is always faster than RSA" for every environment. A hardware-accelerated RSA verifier can outperform an unoptimized ECDSA/EdDSA implementation. An HSM can completely alter the relationship between sign and verify.

### 4.2. Why Can RSA Verify Be Fast?

RSA public-key operations typically use a small public exponent, commonly 65537. This makes verification less CPU-intensive than signing, which uses the private exponent. However:

- Larger moduli result in longer signatures.
- Private-key operations have higher cost and require key protection.
- RSA-3072/4096 increases token size and computational cost compared to RSA-2048.
- Performance depends on the provider, CPU acceleration, HSM, and library.

If the RS verifies far more often than the AS signs, RSA can be a sensible operational choice despite higher signing cost.

### 4.3. Why Do ECDSA and EdDSA Typically Have Small Signatures?

ECDSA and EdDSA are based on elliptic-curve cryptography. They achieve comparable practical security with shorter keys than RSA, so signatures and public keys are typically smaller. This can reduce:

- Bytes transmitted over the network.
- Authorization header size.
- Log/trace volume if token metadata is recorded under control.
- Processing overhead at gateways/proxies with header limits.

Smaller size does not automatically guarantee faster verification. You need to measure both CPU time and total request latency.

### 4.4. HMAC-SHA-256 vs. HS384/HS512

HMAC has an efficient construction; replacing SHA-256 with SHA-384/SHA-512 does not necessarily scale cost proportionally to digest size. On some CPUs, SHA-512 can achieve higher throughput; on other platforms, SHA-256 has better acceleration. HMAC-SHA-256 also produces a shorter MAC.

Choose HS256/384/512 based on profile, security requirements, and interoperability. Do not increase digest size merely assuming more bits always yield overall benefits.

### 4.5. Comparing at the Same Security Policy Level

Benchmarks are only meaningful when all candidates satisfy the system's cryptographic policy. Do not compare an undersized RSA key or a deprecated curve against a modern configuration and conclude that algorithm is faster.

Key JOSE constraints to remember:

- HS256, HS384, and HS512 require minimum HMAC key sizes of 256, 384, and 512 bits respectively per RFC 7518.
- RSA in JWA requires a minimum modulus of 2048 bits.
- ES256, ES384, and ES512 are bound to P-256, P-384, and P-521 respectively.
- EdDSA in JOSE uses OKP keys corresponding to Ed25519 or Ed448.

Digest length, key size, signature size, and cryptographic security level are distinct quantities. Define the policy-approved algorithms/parameter sets first, then benchmark valid options. Never shrink key sizes or pick weaker curves solely to increase verifications per second.

## 5. Signature Size Affects Tokens and Networks

### 5.1. Size After Base64url

The signature in a compact JWT is Base64url-encoded. Base64url increases size by roughly one-third over the raw bytes, aside from omitted padding details.

| Signature | Raw Bytes | Approximate Base64url Characters |
| --- | ---: | ---: |
| HS256 | 32 | 43 |
| HS384 | 48 | 64 |
| HS512 | 64 | 86 |
| ES256 | 64 | 86 |
| Ed25519 | 64 | 86 |
| ES384 | 96 | 128 |
| Ed448 | 114 | 152 |
| ES512 | 132 | 176 |
| RS256 with RSA-2048 | 256 | 342 |
| RS256 with RSA-3072 | 384 | 512 |
| RS256 with RSA-4096 | 512 | 683 |

This is only the signature portion, excluding the protected header, payload, and two dot separators. Actual size also depends on claims and header.

### 5.2. Repeated Cost Per Request

If every request sends the token in the Authorization header, the token size is transmitted repeatedly:

~~~text
extra_bytes_per_second =
    extra_token_bytes * authenticated_requests_per_second
~~~

For example, if an RSA-2048 signature makes the token roughly 250 bytes larger than a 64-byte signature, at 10,000 requests/second, the extra data can be approximately 2.5 MB/second before HTTP/TLS overhead. This is an illustrative calculation; actual token difference depends on header, payload, and the compared algorithms.

Large token sizes can also:

- Increase bandwidth and gateway transfer costs.
- Increase packet counts or affect compression/record framing.
- Hit header limits on reverse proxies, CDNs, or API gateways.
- Increase temporary memory usage during request parsing.
- Lengthen request logs if the system is misconfigured and logs tokens.

Do not evaluate algorithms solely on CPU if the system is constrained by network or header size.

## 6. Key Distribution and Multi-Resource-Server Architectures

### 6.1. HMAC: Fast Verification, Shared Signing Authority

With HS256/384/512, every verifier needs the same secret as the issuer. If there are 30 resource servers, the secret must be distributed and protected in many places.

Consequences:

- Any compromised verifier exposes the ability to sign tokens.
- Rotation requires updating the secret everywhere.
- Hard to limit blast radius per API.
- Giving the secret to a third party means granting token issuance capability.

Therefore, HMAC can fit small systems, closed trust domains, or certain internal service cases, but requires careful consideration when there are many independent verifiers.

### 6.2. RSA, ECDSA, and EdDSA: Centralized Private Key

With asymmetric signatures:

- The AS holds the private key for signing.
- The RS holds the public key for verification.
- Public keys can be distributed via JWKS.
- A compromised RS does not automatically gain the ability to sign new tokens if it only holds public keys.
- Issuance authority and verification authority can be separated.

In return, you must operate JWKS, caching, key IDs, rotation, metadata, and handling when a new key has not yet propagated.

### 6.3. JWKS Cost Is Not Signature Verification Cost

If every request fetches JWKS, network latency will dwarf cryptographic cost. In practice, you should:

- Cache JWKS per issuer.
- Select the public key by `kid` after identifying a trusted issuer.
- Refresh only when the cache expires or an unknown key ID is encountered, with a cooldown.
- Bound timeouts, response sizes, and refresh frequency.
- Never fetch a JWKS URI from an untrusted token header.
- Never skip verification when the JWKS endpoint temporarily fails and no trusted cached key exists.

Benchmarks must state whether they measure JWKS cache hits or misses. Mixing both into one number will skew conclusions about algorithm performance.

## 7. Comparison by Operational Criteria

| Criterion | HMAC | RSA | ECDSA | EdDSA |
| --- | --- | --- | --- | --- |
| Key type | Symmetric secret | Private/public | Private/public | Private/public |
| Signing capability at verifier | Yes | No if holding public key only | No if holding public key only | No if holding public key only |
| Verification cost | Typically very low | Often efficient with common public exponent | Depends on curve/provider | Typically efficient in modern software |
| Signature size | 32/48/64 bytes | Equal to modulus | 64/96/132 bytes | 64 bytes Ed25519; 114 bytes Ed448 |
| Key distribution | Must distribute secret | Distribute public key | Distribute public key | Distribute public key |
| Ecosystem support | Very broad | Very broad | Broad, but verify curve/format | Good on modern platforms, check legacy systems |
| Specific concerns | Secret compromise and shared signing authority | Large token/signature, private operation more costly | Secure nonce, DER vs. JOSE raw format | Provider/HSM and curve support |
| Typical fit | Small trust domain, controlled secret distribution | Broad interoperability, high compatibility needs | Desire small signatures with good P-curve support | Modern platforms with strong Ed25519/Ed448 support |

## 8. Factors That Distort Benchmarks

### 8.1. Comparing Different Libraries

If HMAC is measured with an optimized library while ECDSA is measured through a multi-layered wrapper, the result does not reflect the algorithm alone. You should:

- Use the same JOSE library if it supports all algorithms under comparison.
- If forced to use different libraries, document exact versions and configurations.
- Check whether the library uses a native crypto provider or a pure software implementation.
- Do not compare the sign API of one library with the verify API of another without controlling for differences.

### 8.2. Measure Both Parsing and Crypto

Benchmarks that only measure verify on a pre-built signing input ignore Base64url parsing, JSON parsing, and key selection. End-to-end benchmarks should include steps matching a real request. At the same time, run separate crypto-only benchmarks for root-cause analysis.

### 8.3. Do Not Parse or Load Keys Inside the Loop If Production Does Not

Parsing PEM, decoding JWK, instantiating RSA key objects, or initializing providers on every request adds artificial overhead. In production, keys are typically parsed once and reused; JWKS is cached.

Conversely, do not completely omit key rotation/JWKS refresh costs if production has many issuers and frequent rotations. Measure cold-start and cache misses separately.

### 8.4. Tokens and Payloads Must Represent Real Data

A 100-byte payload and an 8 KB payload have different parsing, Base64url, and transport costs. Benchmarks need to use:

- Realistic header sizes.
- Equivalent numbers of claims.
- Median and high-percentile payload sizes.
- Production-like numbers of issuers/kids.
- Tokens with full realistic claims and profile validation.

### 8.5. Ignoring Authorization and Network Can Hide the Real Bottleneck

An API may spend far more time in the database, policy service, TLS handshake, JSON serialization, or downstream calls. If verification accounts for only 2% of request latency, improving verification by 50% reduces total latency by only about 1% per Amdahl's law.

Measure both individual stages and full requests before optimizing.

## 9. Proper Benchmarking Methodology

### 9.1. Building a Test Matrix

A baseline matrix:

| Dimension | Values to Test |
| --- | --- |
| Algorithm | HS256, RS256, PS256, ES256, ES384, EdDSA/Ed25519 if supported |
| Token size | Small, medium, large per production |
| Key state | Warm key cache, cold start, JWKS refresh |
| Load | Low, expected load, peak, and burst |
| Concurrency | Single worker, multi-worker, CPU limits |
| Runtime | Production version, provider, and production configuration |
| Key source | Pre-parsed key object, JWKS cache, HSM/KMS if used |
| Outcome | Valid token, invalid signature, wrong issuer/audience, expired |

Do not use invalid-signature tokens for the entire benchmark and extrapolate the cost of verifying valid tokens. Error paths may short-circuit early or behave differently.

### 9.2. Warm-up and Measurement Duration

For runtimes with JIT or providers requiring initialization:

1. Start the process with production configuration.
2. Load keys and populate the JWKS cache.
3. Run warm-up long enough for the runtime to stabilize.
4. Run the workload for a fixed duration.
5. Repeat multiple rounds and record variance.
6. Measure cold-start separately; do not mix with warm steady-state.

Do not use a sample of a few dozen calls to draw conclusions about high-load throughput.

### 9.3. Metrics to Collect

| Metric | Meaning |
| --- | --- |
| Verify latency p50 | Typical latency |
| Verify latency p95/p99 | Tail latency under load |
| Throughput (verify/s) | Completed verifications per second |
| CPU time/request | Average CPU cost per verification |
| CPU utilization | CPU usage under steady load |
| Allocation/GC or memory pressure | Memory and runtime overhead |
| Token bytes | Token and header size |
| JWKS cache hit ratio | Effectiveness of key cache |
| Error rate | Timeout, invalid token, and dependency error rates |
| Saturation | Point where throughput stops increasing while latency rises |

Distinguish wall-clock latency from CPU time. A request may wait on a key provider or scheduler without consuming proportional CPU.

### 9.4. Controlling Conditions

- Run on identical CPU types, core counts, memory, and operating system.
- Record library versions, crypto providers, and acceleration configurations.
- Keep payload/header and claim counts constant.
- Disable debug logging or explicitly account for logging cost.
- Avoid benchmarking algorithms concurrently on the same CPU if they contend for resources.
- Use steady load generation and also test bursts.
- Repeat multiple times and report variance ranges.
- Validate findings with an end-to-end workload.

## 10. Example Load and Verification Capacity Calculation

Suppose a system has:

- 8,000 protected requests per second under normal load.
- 20,000 requests/second at peak.
- Each request requires verifying one access token.
- Target CPU utilization for verification does not exceed 20% of total CPU capacity.

If a benchmark on the exact hardware shows one core handles V verifications/second under representative load, the theoretical minimum cores for verification at peak is:

~~~text
required_cores = peak_verify_rate / (V * target_utilization)
~~~

For an illustrative example, if the benchmark gives V = 5,000 verify/s/core:

~~~text
required_cores = 20,000 / (5,000 * 0.20)
               = 20 cores
~~~

This is only the capacity calculation for the verification step, excluding parsing, HTTP, authorization, database, GC, OS overhead, and headroom. In practice, you must provision for bursts, p99 latency, rolling deployments, and node failures.

### 10.1. Do Not Treat a Single Benchmark Number as a Production Guarantee

Actual throughput drops when:

- Payloads are larger.
- Many issuers/kids reduce cache efficiency.
- JWKS refreshes or HSM calls occur.
- CPU is contended by business requests.
- Invalid tokens trigger different code paths.
- TLS, network, and authorization dependencies add latency.

Benchmarks are solely data for sizing and relative comparison under controlled conditions. You must load-test in production-like staging and monitor after deployment.

## 11. Optimizing the Verification Path Without Reducing Security

### 11.1. Loading and Reusing Keys

- Parse public keys/JWKs once when loading JWKS.
- Cache key objects by issuer and kid.
- Use an appropriate thread-safe cache structure.
- Do not re-parse PEM/JWK on every request.
- Enforce memory bounds and eviction rules that do not evict keys currently needed for verification.
- Support explicit rotation and invalidation.

### 11.2. Avoiding Per-Request Network Calls

JWKS, introspection, and revocation lookups can all introduce network latency. Choose a model matching revocation requirements:

- Self-verified JWTs with public key caching provide low latency.
- Introspection when centralized state is required and the network dependency is acceptable.
- Denylist/event propagation for selective revocation cases.
- State caching with a TTL bounded by the threat model.

Do not trade away immediate revocation required by the business just to eliminate a network call.

### 11.3. Keeping Full Validation Intact

Do not skip issuer, audience, expiration, not-before, token type, or scope checks to gain speed. Optimize the implementation instead:

- Use a fixed algorithm allowlist.
- Select the issuer from trusted configuration/tenant mapping.
- Bound token size.
- Use an evaluated JOSE library.
- Avoid parsing the payload multiple times.
- Build the principal with only needed claims.
- Separate crypto verification metrics from authorization metrics.

### 11.4. Handling Invalid Tokens Efficiently

Malformed tokens or invalid signatures can be sent in bulk to consume CPU. You should:

- Bound header/token sizes.
- Limit request rates and apply per-client/IP rate limiting at the appropriate layer.
- Avoid unbounded JWKS refreshes on unknown kids.
- Apply timeouts and circuit breakers for dependencies.
- Return generic errors without leaking key details.
- Monitor invalid signature rates and anomalies.

Rate limiting does not replace strong keys, but it can mitigate online DoS and API abuse.

## 12. Choosing an Algorithm by Workload Type

### 12.1. Small Systems, Single Trust Domain

HMAC can be attractive for fast verify/sign and simple implementation. However, every service holding the secret has signing authority. If there are multiple independent APIs or organizational boundaries, secret management cost may outweigh CPU savings.

### 12.2. Many Resource Servers, Infrequent AS Signing

RSA, ECDSA, or EdDSA is usually better suited for separation of authority: the AS holds the private key, and resource servers hold only the public key. If broad compatibility is prioritized, RSA may be easier to integrate. If small signatures are prioritized and the platform supports them well, ECDSA or EdDSA is worth benchmarking.

### 12.3. Very High-Throughput APIs

At high load, benchmark verify/s on the exact CPU/provider and token size. HMAC typically has low CPU cost, RSA verify can be very efficient, and Ed25519 can provide strong software performance. ECDSA depends on curve and implementation. Do not choose based on theory without measuring.

### 12.4. Tokens Traversing Gateways or Constrained Headers

Long RSA signatures can push tokens past header limits or increase bandwidth. ECDSA P-256 and Ed25519 have 64-byte signatures, whereas RSA-2048 is 256 bytes. If token size is a bottleneck, this is a significant difference.

### 12.5. Mandatory HSM or KMS

If the private key resides in an HSM/KMS, signing cost can be dominated by:

- Network round trips to the key service.
- Queueing and requests-per-second limits.
- Access control policies.
- HSM algorithm/curve support.
- Batch size and parallel signing capability.

Measure end-to-end latency of signing via the HSM, not just in-memory algorithm benchmarks. Device support for RS, ES, and EdDSA can vary considerably.

## 13. Practical Decision Matrix

| Priority Need | Candidates to Benchmark First | What to Verify |
| --- | --- | --- |
| Low verify CPU, small system, controlled secret distribution | HS256 | Entropy, secret sharing scope, rotation capability |
| Broad compatibility across diverse systems | RS256 | Token size, RSA key size, verify/sign cost |
| Short signatures, good P-256 support | ES256 | JOSE raw signature format, nonce, provider |
| Modern platform, full Ed25519 support | EdDSA/Ed25519 | JOSE compatibility, HSM/provider, interoperability |
| Policy requires RSA-PSS | PS256 | Uniform PSS support between issuer and verifier |
| Multi-verifier system where verifiers must not sign | Asymmetric signatures | Private key only at issuer, secure public key distribution |
| Token size/header is the bottleneck | ES256 or Ed25519 | Security level, support, throughput, and total latency |

The matrix only suggests starting points. The final decision must satisfy the token profile, algorithms supported by all parties, security level, compliance requirements, and measurement results in real workloads.

## 14. Common Mistakes When Optimizing

1. **Benchmarking only signing:** ignoring that the RS verifies tokens on every request.
2. **Measuring only the crypto function:** omitting parsing, key selection, claims validation, and network.
3. **Using an overly tiny token/payload:** results do not represent production.
4. **Loading keys inside every loop:** adds overhead absent from an optimized path.
5. **Skipping JWKS caching in benchmarks:** mixes network cost with verification cost.
6. **Ignoring cold start and rotation:** misses latency spikes during deploys or key changes.
7. **Comparing non-equivalent libraries:** attributing implementation differences to the algorithm.
8. **Looking only at average throughput:** ignoring p95/p99 and saturation.
9. **Choosing HMAC solely for speed:** neglecting secret sharing cost and signing authority across all verifiers.
10. **Choosing small signatures without checking providers:** libraries/HSMs may lack solid support for the algorithm.
11. **Removing validation to reduce CPU:** alters the security model.
12. **Caching authorization too long:** revoked tokens or permissions remain accepted.
13. **Not measuring header size:** large tokens may be rejected by gateways despite fast crypto.
14. **Treating lab benchmarks as capacity guarantees:** production also has downstream calls, noisy neighbors, and bursts.

## 15. Benchmark and Operations Checklist

### Preparation

- [ ] Determine the issuance-to-verification ratio.
- [ ] Determine average, peak, and burst requests/s.
- [ ] Choose policy-compliant algorithms/profiles supported by all parties.
- [ ] Prepare tokens with production-like payload/header.
- [ ] Use exact production CPU, runtime, library, and crypto provider.
- [ ] Parse/load keys following the production model.

### Measurement

- [ ] Measure sign and verify separately.
- [ ] Measure crypto-only and end-to-end requests.
- [ ] Measure p50, p95, p99, and throughput.
- [ ] Measure CPU time/request, CPU utilization, and memory.
- [ ] Measure token/header size and bytes transferred.
- [ ] Measure warm cache, cold start, JWKS refresh, and key rotation.
- [ ] Measure valid tokens and invalid tokens.
- [ ] Measure at expected load, peak, burst, and during dependency failures.

### Security and Operations

- [ ] Do not weaken validation to achieve better benchmark numbers.
- [ ] HMAC secrets have strong entropy and are distributed only where needed.
- [ ] For asymmetric keys, private keys are protected and public keys are safely cached.
- [ ] Key rotation and key compromise handling are in place.
- [ ] JWKS refresh has timeouts, cooldowns, and bounds.
- [ ] Cached verified results do not exceed exp or revocation policy.
- [ ] Monitor invalid signatures, dependency errors, and tail latency.
- [ ] Load-test staging before finalizing production capacity.

## 16. Conclusion

HMAC typically offers low verification cost and compact signatures, yet every verifier holding the secret can sign tokens. RSA has broad compatibility and verification can be efficient thanks to the public exponent, at the cost of larger signatures and more expensive private-key signing. ECDSA yields short signatures, but requires proper JOSE format handling and secure nonce generation. EdDSA/Ed25519 often delivers strong software performance alongside small signatures, though library, provider, and HSM support must be verified.

In systems with many resource servers, verification is repeated far more often than issuance. Therefore, measure verification under real-world workloads, accounting for token size, JWKS caching, key rotation, CPU, p99 latency, and network. There is no single fastest algorithm for every environment.

**First select algorithms that satisfy your profile and trust boundaries, then benchmark the realistic processing path to size and optimize.** Keep all security checks intact in every measurement and never trade verification correctness for throughput.

## Standards for Further Reading

- [RFC 7515 — JSON Web Signature (JWS)](https://www.rfc-editor.org/rfc/rfc7515): signing input and JWS compact serialization.
- [RFC 7517 — JSON Web Key (JWK)](https://www.rfc-editor.org/rfc/rfc7517): key representation and distribution.
- [RFC 7518 — JSON Web Algorithms (JWA)](https://www.rfc-editor.org/rfc/rfc7518): HS*, RS*, PS*, and ES* in JOSE.
- [RFC 8037 — CFRG Elliptic Curve Diffie-Hellman (ECDH) and Signatures in JOSE](https://www.rfc-editor.org/rfc/rfc8037): EdDSA and OKP key types in JOSE.
- [RFC 8725 — JSON Web Token Best Current Practices](https://www.rfc-editor.org/rfc/rfc8725): algorithms, keys, and secure JWT verification.
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068): JWT access token profile.
- [NIST SP 800-57 Part 1](https://csrc.nist.gov/pubs/sp/800/57/pt1/r5/final): key management and cryptographic security strengths.
