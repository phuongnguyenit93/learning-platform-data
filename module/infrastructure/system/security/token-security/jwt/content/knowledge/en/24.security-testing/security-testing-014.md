# Fuzzing, Fault Testing, and Guaranteeing Fail-Closed Behavior

## 1. Objectives of Fuzzing and Fail-Closed Testing

A JSON Web Token (JWT) verification system receives external inputs across many layers: compact tokens, JOSE headers, JSON claims, signatures, public keys, issuer metadata, session state, and sender-constrained proofs such as DPoP or mTLS. Inputs may be malformed, missing fields, oversized, contradictory, or crafted intentionally to make parsers and verifiers misbehave.

Conventional testing typically uses a handful of valid tokens and known invalid tokens. That approach is necessary yet misses combined input edge cases. **Fuzzing** complements it by generating numerous structured or randomized input variants and observing whether parsers, verifiers, and business logic uphold safety properties.

**Fail-closed testing** verifies how the system reacts when a security condition cannot be verified. Whenever signature, issuer, audience, token profile, revocation status, or proof of possession cannot be confirmed, the system must never treat the request as authenticated.

Example failure scenario:

~~~text
Resource server receives JWT
       |
       v
JWKS cache lacks new kid
       |
       v
JWKS endpoint unreachable
       |
       v
Cannot verify signature
       |
       v
Reject request
~~~

The system must never skip verification and consume decoded claims. If a previously trusted key exists in cache within approved freshness/stale policy, the system may use that key per policy. When insufficient trusted evidence exists to verify the token, the result must be rejection.

Core principle:

> **Abnormal inputs, library errors, network failures, or missing security evidence must never turn into an ALLOW decision. Fuzzing must prove this through observable, reproducible properties.**

This lesson falls under general Security for JSON Web Tokens (JWT), JOSE, OAuth 2.0, and OpenID Connect. These methods apply to any token verification library, runtime, or architecture, independent of programming language or framework.

## 2. Distinguishing Fuzzing, Negative Testing, and Fault Injection

These three techniques complement each other but serve distinct purposes.

| Technique | Objective | Example |
| --- | --- | --- |
| Negative testing | Verify whether a known error case is rejected. | Expired JWT, wrong audience, or invalid signature. |
| Fuzzing | Generate varied inputs to uncover unexpected bugs. | Deeply nested JSON, unusual Base64URL, wrong claim types, oversized segments. |
| Fault injection | Deliberately fail a dependency or operational component. | JWKS timeout, replay store unavailable, broken clock, crypto provider failure. |

All three can be combined:

1. Negative tests confirm known rules.
2. Fuzzing uncovers parser bugs, crashes, interpretation differentials, and unexpected code paths.
3. Fault injection confirms the system preserves safe decisions during dependency outages.

A test confirming only that an endpoint returns HTTP 401 is insufficient. Check principals, returned data, side effects, outbound requests, and system state after handling invalid inputs.

## 3. Fail-Closed vs. Fail-Open in Token Verification

### 3.1. Fail-Closed

Fail-closed means that when the system cannot verify a mandatory condition, it never grants access based on optimistic assumptions.

Examples:

- Cannot verify signature: reject.
- Issuer not in trust registry: reject.
- Audience mismatch: reject.
- Algorithm outside allowlist: reject.
- Required claim missing or wrong type: reject.
- Invalid or replayed DPoP proof: reject.
- Certificate binding mismatch: reject.
- Introspection mandatory yet endpoint unavailable: never accept the token on the assumption it remains active.

### 3.2. Fail-Open

Fail-open happens when a verification error causes the system to bypass a security check or fall back to a weaker trust source to proceed.

Example:

~~~text
try:
    verifySignature(token)
catch error:
    decodePayload(token)
    continueAsAuthenticated()
~~~

This is a critical flaw: JWT payloads can be trusted without a valid signature.

Other fail-open variants:

- JWKS unreachable, so accept the token without verifying the signature.
- kid not found, so fall back to the first key in cache.
- Clock service broken, so skip exp and nbf checks.
- Replay cache broken, so skip DPoP replay checks.
- Certificate unavailable, so accept as a plain bearer token.
- Introspection timeout, so treat the token as active.
- Validator does not understand typ or crit yet proceeds anyway.

### 3.3. Fail-Closed Does Not Mean Rejecting Every Request When External Services Fail

Policies must distinguish which dependencies are mandatory for the current decision and which trusted data is already available locally.

For example, if the JWKS endpoint briefly fails yet the resource server holds a previously verified public key within policy-approved cache/stale limits and with no emergency revocation signal, the verifier can use that cached key for offline signature verification. That uses existing trusted evidence rather than skipping verification.

Conversely, if a token carries an unknown kid and the server cannot fetch the updated JWKS, no basis exists to verify the signature; it must reject.

Rules must be explicit:

- Use only caches with verified origin and issuer bindings.
- Enforce configured TTL and stale limits.
- Emergency deny/revocation must override regular caches.
- Never accept unverified new keys or metadata.
- When policy mandates online status and querying fails, never assume status is valid.

## 4. Surfaces to Fuzz in a JWT System

A fuzzing program should segment surfaces so you know which layer a finding hits.

| Surface | Inputs to Fuzz | Bugs to Catch |
| --- | --- | --- |
| Compact serialization | Segment count, dots, Base64URL, lengths | Parser crashes, misaligned segments, accepting malformed tokens. |
| JOSE header | alg, kid, typ, crit, jku, x5u, jwk, cty | Algorithm confusion, wrong key lookups, ignoring critical extensions. |
| Payload claims | iss, sub, aud, exp, nbf, iat, jti, scope, tenant, roles | Wrong types, wrong semantics, claim injection. |
| JSON parser | Duplicate members, nesting, Unicode, number ranges | Parser differentials, memory/CPU exhaustion. |
| JWS | Protected header, payload, signature | Accepting invalid signatures or segment mixing. |
| JWE | Encrypted key, IV, ciphertext, authentication tag | Unsafe decryption, ignoring authentication failures. |
| JWKS/metadata | JSON key sets, URIs, redirects, response sizes | SSRF, key confusion, parser failures. |
| Runtime dependencies | Network, clock, key store, crypto provider, cache | Fail-open on dependency failures. |
| DPoP/mTLS | Proofs, nonces, replay state, certificate chains | Replay, binding bypass, certificate spoofing. |
| Application boundary | Principals, authorization, databases, events | Side effects prior to completed authentication. |

Never fuzz only an isolated token-parsing function and conclude the whole system is safe. Fuzz the full path from incoming request through authentication decisions and business actions.

## 5. Preparing Corpora and Test Environments

### 5.1. Corpus Starts from Valid Tokens

A useful corpus contains valid fixtures per profile:

- JWT access tokens per active profile.
- OIDC ID Tokens if the system handles OIDC.
- Internal JWTs if the application defines custom profiles.
- DPoP proofs if the resource server supports DPoP.
- JWE or nested JWTs if supported.
- Tokens signed with current keys and older keys in rotation overlap.

Each fixture should record test metadata externally: profile, expected issuer, audience, algorithm, key ID, timestamps, and expected outcome. Never put private keys or raw production tokens into the corpus.

### 5.2. Separating Valid and Invalid Fixtures

Maintain three groups:

1. **Valid seeds:** standard tokens accepted by the endpoint.
2. **Malformed seeds:** tokens with broken structure, encoding, or types.
3. **Signed-invalid seeds:** validly signed tokens violating policies like issuer, audience, typ, scope, or required claims.

The third group is vital. If all invalid seeds fail signatures, the verifier stops at signature verification and downstream policy checks go untested.

### 5.3. Use Dedicated Test Keys and Data

- Create dedicated test issuers and signing keys.
- Never use production private signing keys.
- Use synthetic subjects, tenants, accounts, and resources.
- Run fuzzing in isolated environments.
- Never send fuzz traffic to production Authorization Servers or APIs.
- Never allow the fuzz harness unrestricted network access.
- Enforce CPU, memory, time, and request count limits.

### 5.4. Controlling Time

Tokens depend on exp, nbf, iat, nonces, and cache TTLs. Use a controllable clock or wide enough fixture validity windows so outcomes do not drift across runs.

Tests for clock skew, expiration, and stale caches should pin timestamps at explicit boundaries rather than relying on sleeps or uncontrolled wall time.

## 6. Fuzzing Compact Serialization and Base64URL

Standard JWS Compact Serialization has three segments:

~~~text
protected-header.payload.signature
~~~

JWE Compact Serialization has five segments:

~~~text
protected-header.encrypted-key.iv.ciphertext.authentication-tag
~~~

### 6.1. Segment Counts and Separators

Generate inputs:

- Empty string.
- Single segment.
- Two segments.
- Four segments for JWS.
- Three or four segments for JWE.
- More segments than specified.
- Leading/trailing dots.
- Consecutive dots creating empty segments.
- Tokens containing newlines, tabs, or disallowed whitespace.

Parsers must reject structures mismatched to the profile rather than guessing JWS vs. JWE by skipping segments.

### 6.2. Malformed Base64URL

Fuzz each segment with:

- Characters outside the Base64URL alphabet.
- Invalid padding.
- Truncated segments.
- Encodings yielding invalid bytes.
- Oversized strings.
- Empty segments in mandatory positions.
- Multiple representations unsupported by the parser.

Parsers need uniform rules. Never let one component decode permissively while another verifies differently.

### 6.3. Segment Sizes

Test:

- Huge headers.
- Huge payloads.
- Overly long or overly short signatures.
- Total token exceeding limits.
- Segment lengths triggering large memory allocations.

Size bounds must execute before decoding entire contents whenever possible.

### 6.4. Never Crash or Hang Parsers

Malformed inputs must produce controlled errors. Never:

- Crash the verification process.
- Enter infinite loops.
- Allocate unbounded memory.
- Hog CPU for extended periods.
- Exhaust connection or thread pools.

A crash in a single token-handling worker can still impact the entire service without proper resource limits and isolation.

## 7. Fuzzing JSON Headers and Payloads

### 7.1. JSON Syntax

Generate cases:

- Missing braces, commas, or quotes.
- Invalid string escapes.
- Invalid UTF-8.
- Unusual Unicode escapes.
- Excessively nested objects or arrays.
- Numbers too large or exceeding parser limits.
- NaN/Infinity values if parsers accept non-standard JSON extensions.
- Wrongly typed members.

Malformed JSON must be rejected before claims are consumed.

### 7.2. Duplicate Members

Example:

~~~json
{
  "iss": "https://identity.test.example",
  "iss": "https://attacker.test.example",
  "aud": "https://api.test.example/billing"
}
~~~

Parsers handle duplicate members differently. Under JWT, parsers must reject duplicates or pick the lexically last member per standard rules. For security systems, rejecting duplicate members eliminates ambiguity across components.

Crucially, the parser used in verification and the parser used in business logic must share identical interpretations. Never let the signature verifier see one issuer while the authorization layer sees another.

### 7.3. Wrongly Typed Claims

Test variants:

~~~json
{
  "iss": 123,
  "sub": {},
  "aud": false,
  "exp": "tomorrow",
  "nbf": [],
  "iat": null,
  "scope": {"admin": true}
}
~~~

If the profile requires iss/sub as strings, aud as StringOrURI or array, NumericDate as numbers, and scope in a specific format, the verifier must reject invalid types.

Never coerce strings, numbers, booleans, or objects just to continue verification.

### 7.4. NumericDate and Boundary Numbers

Fuzz:

- Negative numbers.
- Huge numbers.
- Decimals.
- Values exceeding runtime integer bounds.
- Values equal to current time.
- Values right on clock-skew boundaries.
- exp less than iat.
- nbf greater than exp.

Profiles and applications must define valid temporal relationships. Never let overflows or type coercion turn expired tokens into valid ones.

### 7.5. Strings and Unicode

Test:

- Empty strings.
- Very long strings.
- Control characters.
- Differing Unicode normalizations.
- Visually similar characters with different code points.
- Null bytes or escape characters.
- Leading/trailing whitespace.

Issuers and audiences must match canonical identifiers without fuzzy matching after arbitrary trimming or normalization.

## 8. Fuzzing JOSE Headers and Algorithms

The JOSE header influences algorithm, key, and token interpretation. Because headers come from senders, treat them as untrusted until signatures verify.

### 8.1. alg

Fuzz cases:

- Missing alg.
- alg as null, number, array, or object.
- Empty alg.
- alg = none.
- Algorithms outside allowlist.
- Valid algorithm name with incompatible key type.
- Case variations.
- Strings resembling valid algorithm names.

The verifier must accept only algorithms in the allowlist configured for the issuer and token profile. Never fall back to other algorithms.

### 8.2. kid

Fuzz:

- Missing or empty kid.
- Overly long kid.
- kid containing Unicode or control characters.
- Colliding kid values across issuers.
- Non-existent kid.
- kid pointing to a key with incompatible use/alg.
- Multiple JWKs sharing one kid causing ambiguity.

Never treat kid as a URL or perform global lookups outside trusted issuers/JWKS.

### 8.3. crit

Test:

- crit containing unsupported extensions.
- crit not an array as required.
- Empty crit or duplicate elements.
- crit referencing a non-existent header parameter.
- Declared header extension ignored by parser.

The verifier must reject critical extensions it does not understand or process. Never ignore crit and proceed as if the extension were unimportant.

### 8.4. jku, x5u, and jwk

Test loopback URLs, private IPs, link-local addresses, out-of-allowlist domains, redirects, and insecure schemes. Verify:

- Verifier never fetches arbitrary URLs from tokens.
- Zero SSRF to internal networks.
- Embedded JWKs never become trust anchors.
- Private key material in JWKs is rejected.
- Key selection remains bound to configured issuers and profiles.

### 8.5. typ and cty

Test wrong typ, missing typ when required by profile, invalid-type typ, and cty inconsistent with nested JWT policy. Token type must be validated against the profile rather than trusting self-declared headers.

## 9. Fuzzing JWS, Signatures, and Algorithms

### 9.1. Modifying Signing Input

For JWS, altering protected header or payload while keeping the old signature must fail signature verification.

Fuzz:

- Modifying one byte in the header segment.
- Modifying one byte in the payload segment.
- Reordering JSON members and re-encoding.
- Altering whitespace.
- Altering Base64URL representation.
- Mixing headers/payloads from other tokens.

Never canonicalize tokens prior to verification in ways that alter the JWS signing input.

### 9.2. Modifying Signatures

Fuzz:

- Flipping one bit.
- Replacing signature with random bytes.
- Truncating signature.
- Emptying signature.
- Swapping in another token's signature.
- Using a signature from another key.
- Using signature lengths invalid for the algorithm.

Verifiers must perform real cryptographic verification, not merely check that signatures appear properly formatted or sized.

### 9.3. Key/Algorithm Mismatches

Generate signed-valid tokens with combinations:

- RSA key with EC algorithm.
- EC key with wrong curve.
- Wrong HMAC secret.
- RSA key below minimum policy size.
- JWK use = enc.
- key_ops disallowing verify.
- Disabled or emergency-revoked keys.

Incompatible or out-of-policy combinations must be rejected.

### 9.4. Do Not Fuzz Cryptography by Reimplementing It

Fuzzing should target parsers, adapters, key selection, validation pipelines, and how applications handle results from vetted crypto libraries. Never write your own signature or encryption algorithms to build a parallel verifier.

Use standard test vectors and maintained crypto libraries. If fuzzing a crypto provider directly, follow the provider's dedicated processes in an isolated environment.

## 10. Fuzzing JWE and Nested JWTs

JWE has five segments and uses encryption/authentication. Never apply three-segment JWS rules to JWE.

### 10.1. JWE Mutations

Test modifying:

- Protected header.
- Encrypted key.
- Initialization Vector (IV).
- Ciphertext.
- Authentication tag.
- Encoding or segment count.

With authenticated encryption, modifying protected data must cause authentication/decryption failures. Never return plaintext to application layers when the authentication tag is invalid.

### 10.2. Wrong Algorithms or Key Management

Test:

- alg or enc outside allowlist.
- Incompatible key management algorithms.
- Unsupported content encryption methods.
- Empty or wrong-length encrypted keys.
- IVs violating algorithm requirements.
- Truncated or modified authentication tags.

Verifiers/decrypters must reject before consuming unauthenticated content.

### 10.3. Nested JWTs

If JWE wraps JWS or vice versa, fuzz each layer:

1. Outer serialization.
2. Outer header and encryption/authentication.
3. Inner compact serialization.
4. Inner signature.
5. Token profile and claims.

Successful outer decryption does not imply the inner signature is valid. Failure in the inner layer must reject the entire credential.

## 11. Fuzzing Metadata and JWKS

Resource servers may fetch metadata/JWKS over the network. This is a distinct input surface, not just part of the token.

### 11.1. JWKS JSON

Fuzz:

- Missing keys member.
- keys not an array.
- Non-object array elements.
- JWKs missing kty or required parameters.
- Malformed RSA n/e.
- Invalid EC curves or coordinates.
- Duplicate or overly long kids.
- JWKs containing private key material.
- Oversized JWKS or excessive keys.
- Duplicate JSON members or malformed JSON.

Malformed JWKS must be rejected. Never consume partial key sets if policy requires whole-response validity without explicit partial-handling rules.

### 11.2. Metadata and jwks_uri

Fault/fuzz:

- Metadata missing required issuer or jwks_uri.
- Metadata issuer mismatching expected issuer.
- jwks_uri using HTTP when policy mandates HTTPS.
- URIs carrying userinfo, disallowed ports, or disallowed schemes.
- URLs pointing to loopback/private/link-local addresses.
- DNS resolving to disallowed IP ranges.
- Redirects to untrusted hosts.
- Oversized responses or wrong content types.
- TLS certificates with wrong hostnames or expired dates.

Never fetch issuer or jwks_uri values supplied by unverified tokens. Metadata and JWKS must tie back to approved trust bootstraps.

### 11.3. SSRF and Egress

Verify servers never connect to:

- IPv4/IPv6 loopback addresses.
- Private networks.
- Link-local addresses.
- Cloud metadata endpoints.
- Internal control planes or databases.
- Attacker-controlled domains outside allowlists.

Test redirects and DNS rebinding as well. Checking only hostname strings prior to requests is insufficient.

## 12. Resource Exhaustion and DoS Resistance

Security fuzzing must evaluate availability too. Invalid tokens must never exhaust CPU, memory, network, or worker pools.

### 12.1. Input Bounds

Enforce bounds on:

- Authorization header size.
- Compact JWT size.
- Each segment's length.
- JSON header/payload sizes.
- JSON nesting depth.
- Claim counts and array element counts.
- String and kid lengths.
- JWKS/metadata sizes.
- Number of JWKs per response.
- Certificate chain sizes.

Bounds should fit the profile and realistic tokens. Avoid setting overly permissive bounds merely to dodge input validation errors.

### 12.2. Compute Resource Bounds

Inspect:

- CPU time for parsing and verification.
- Memory allocation on large tokens.
- JWKS refresh counts on unknown kids.
- Outbound requests during concurrent invalid-token bursts.
- Retry counts on dependency timeouts.
- Requests queued on replay stores or introspection.
- Concurrent certificate path validations.

Apply timeouts, concurrency caps, rate limits, and appropriate circuit breakers. Circuit breakers must never turn validation failures into ALLOW decisions.

### 12.3. Unknown kid Storms

Attackers may flood tokens with random kids to force repeated JWKS refreshes.

Test:

- Sending many distinct kids rapidly.
- Sending the same unknown kid across concurrent requests.
- Slowing down or failing the JWKS endpoint.
- Observing outbound request counts, cache contention, and CPU.

Expected outcomes:

- Refreshes are rate-limited/single-flighted.
- Zero unbounded per-kid requests.
- Tokens lacking matching keys are rejected.
- Valid requests continue serving within resource budgets.

### 12.4. JSON Nesting and Pathological Inputs

Deeply nested JSON, giant strings, or extreme numbers can stall parsers or spike memory. Fuzz harnesses themselves need resource caps so they do not overload test runners.

## 13. Fault Injection for JWKS, Metadata, and Key Stores

### 13.1. JWKS Endpoint Timeouts

Configure the JWKS endpoint slower than the timeout:

- If a matching key is cached within freshness policy, the verifier may use the trusted key.
- If kid is unknown and fetching fails, reject the token.
- Never skip signatures.
- Never try unrelated keys.
- Emit metrics/alerts for refresh failures.

### 13.2. HTTP Errors or Malformed Responses

Test 404, 500, 429, empty bodies, malformed JSON, truncated responses, and wrong content types.

Never overwrite good caches with error responses. Never treat HTTP 200 as sufficient to trust JWKS when JSON or key validation fails.

### 13.3. TLS and DNS Failures

Test:

- Untrusted certificates.
- Hostname mismatches.
- Expired certificates.
- DNS resolution failures.
- DNS returning private IPs outside policy.
- Connection resets.
- Redirect loops.

Never downgrade to HTTP or disable certificate verification to recover requests.

### 13.4. Cache Corruption or Cache Misses

Test:

- Empty caches.
- Caches holding malformed JSON.
- Caches polluted with the wrong issuer.
- Cache keys keyed solely by kid.
- Caches holding emergency-revoked keys.
- Caches exceeding TTL or stale limits.

Caches must bind to verified issuers and metadata sources. If cache trustworthiness cannot be confirmed, never use it to accept tokens.

### 13.5. Key Store or HSM Unavailable

If issuers sign tokens via HSMs or key stores, signing outages prevent minting new tokens. Never fall back to weak or test keys to stay up.

If resource servers rely on crypto providers or key stores to verify and those fail, requests must be rejected or return operational errors. Never skip signatures.

## 14. Fault Injection for Clocks, Revocation, and State

### 14.1. Untrusted Clock Sources

Test:

- Clocks stepping backward.
- Clocks jumping forward.
- Clock drift across instances.
- Unavailable clock sources.
- Timestamps right on clock-skew boundaries.

When reliable time cannot be determined to check exp/nbf/iat per profile, never accept tokens by skipping time validation.

### 14.2. Introspection Unavailable

For opaque tokens or policies mandating online status checks:

- Introspection timeouts.
- TLS failures.
- Malformed responses.
- Responses missing active.
- Responses with wrong-type active.
- Client authentication failures at introspection endpoints.

When online status is mandatory, never treat query failures as active. Use cached introspection only if explicitly permitted by freshness policies.

### 14.3. Revocation Store Unavailable

If the application mandates online token/session revocation checks, fault the revocation store and verify checks are never bypassed. If the design accepts offline JWTs until exp, document that revocation window explicitly; never claim instant revocation when resource servers have no channel to receive signals.

### 14.4. Replay Store Unavailable

For DPoP or one-time proofs requiring replay detection, if the replay store cannot record jti atomically, never accept the proof as unused.

Return transient errors so clients can retry per protocol. Never fall back to skipping replay checks.

### 14.5. Nonce Service Unavailable

If policies or profiles mandate nonces:

- Reject proofs missing nonces.
- Never synthesize static nonces or use default values.
- Never skip nonce validation when services fail.
- Return appropriate errors/challenges and log dependency failures.

## 15. Fault Injection for mTLS and Sender Binding

### 15.1. Missing or Invalid Client Certificates

Test:

- Omitting client certificates.
- Expired certificates.
- Untrusted chains.
- Incompatible key usage or extended key usage.
- Certificates revoked per policy.
- Certificates mismatching the thumbprint in cnf.x5t#S256.

Certificate-bound tokens must be rejected whenever the bound certificate cannot be verified.

### 15.2. TLS Termination and Proxy Failures

If Gateways verify certificates and forward metadata downstream:

- Missing verified-certificate headers.
- Client-injected spoofed headers.
- Proxies failing to strip client-supplied headers.
- Direct calls bypassing the Gateway.
- Unauthenticated Gateway-backend channels.
- Proxies forwarding a different certificate thumbprint than the actual connection.

Backends may trust certificate metadata only from proxies authenticated under trust contracts. Reject whenever forwarded identity provenance cannot be proven.

### 15.3. DPoP Proof Failures

Fault/fuzz:

- Invalid proof signature.
- Public key thumbprint mismatching cnf.jkt.
- Reused jti.
- Wrong htm/htu.
- ath mismatching access token.
- iat outside window.
- Missing or wrong nonce when required.
- Replay cache unavailable.

Never accept DPoP-bound access tokens merely because the access token alone carries a valid signature.

## 16. Step-by-Step Fail-Closed Validation Pipeline

Illustrative pipeline:

~~~mermaid
flowchart TD
    A["Receive credential"] --> B{"Compact token valid?"}
    B -- No --> X["REJECT"]
    B -- Yes --> C{"Profile and headers supported?"}
    C -- No --> X
    C -- Yes --> D{"Matching trusted key available?"}
    D -- No --> X
    D -- Yes --> E{"Signature or authentication tag valid?"}
    E -- No --> X
    E -- Yes --> F{"Issuer, audience, time, and claims valid?"}
    F -- No --> X
    F -- Yes --> G{"Revocation and sender proof pass?"}
    G -- No --> X
    G -- Yes --> H["Create verified principal"]
    H --> I{"Authorized for action/resource?"}
    I -- No --> Y["DENY"]
    I -- Yes --> Z["ALLOW"]
~~~

Every step must yield an explicit verdict. Never default in favor of the sender when parsers, key sources, or dependencies error out.

### 16.1. Never Create Principals Prematurely

Never create authenticated principals right after decoding payloads or verifying signatures alone. Principals are established only after tokens pass the full validation profile and mandatory checks.

### 16.2. Never Fall Back to Other Validators

If the access-token validator rejects a token for wrong typ, never try the ID Token validator or a generic JWT validator. If key lookup fails, never try keys from jku or another issuer.

### 16.3. Authorization Must Also Fail Closed

A valid token does not authorize every action. When policy engines, membership stores, or object-ownership checks are mandatory yet unreachable, APIs must never permit protected actions.

You may return transient errors rather than asserting the user lacks permissions, yet the security outcome must still block execution.

## 17. Error Handling and Outcome Classification

Systems should distinguish credential errors from internal operational errors.

| Category | Example | Security Outcome |
| --- | --- | --- |
| MALFORMED_TOKEN | Broken compact token or JSON structure | Reject. |
| UNSUPPORTED_PROFILE | Unsupported typ, crit, or token profile | Reject. |
| UNSUPPORTED_ALGORITHM | alg outside allowlist | Reject. |
| KEY_NOT_FOUND | kid absent from trusted JWKS | Reject after bounded refresh. |
| SIGNATURE_INVALID | Invalid signature | Reject. |
| INVALID_ISSUER/AUDIENCE | iss or aud mismatch | Reject. |
| INVALID_CLAIMS | Missing, wrong-type, or semantically invalid claim | Reject. |
| EXPIRED/NOT_YET_VALID | Failed time check | Reject. |
| REPLAY_DETECTED | DPoP jti/proof already used | Reject. |
| SENDER_BINDING_FAILED | Key/certificate mismatches token | Reject. |
| TRUST_SOURCE_UNAVAILABLE | No trustworthy metadata/key available to verify | Do not authenticate; return appropriate error. |
| REVOCATION_CHECK_UNAVAILABLE | Mandatory online state unreachable | Do not authenticate per policy. |
| INTERNAL_VALIDATOR_ERROR | Parser, crypto provider, or dependency failure | Do not authenticate. |

### 17.1. Public Errors vs. Internal Reason Codes

Public responses should obey protocol contracts without exposing internal details about key IDs, issuer registries, parser stack traces, or infrastructure topology.

Internal logs may capture:

- Correlation ID.
- Endpoint/token profile.
- Failure category.
- Validation stage.
- Dependency and timeout categories.
- Fail-closed verdict.

Never log raw JWTs, refresh tokens, private keys, full Authorization headers, or secrets. When event correlation is required, use protected token IDs/fingerprints.

### 17.2. Never Misrepresent Operational Errors as Invalid Users

When the JWKS service or replay store fails, that is an operational failure rather than proof the user sent forged credentials. Public responses may still follow authentication or transient-error API contracts, yet audits/metrics must distinguish them for proper operational response.

## 18. Property-Based Testing and Security Invariants

Property-based testing verifies invariants across large input spaces rather than relying solely on fixed examples.

### 18.1. Signature Invariants

For every valid JWS fixture:

~~~text
mutateProtectedHeader(token) -> reject
mutatePayload(token)         -> reject
mutateSignature(token)      -> reject
~~~

Assuming mutations genuinely modify the signing input or signature without re-minting valid signatures.

### 18.2. Trust Invariants

~~~text
issuer not in trusted registry -> never authenticate
audience not accepted by endpoint -> never authenticate
algorithm not in allowlist -> never authenticate
key not bound to trusted issuer -> never authenticate
token profile mismatch -> never authenticate
~~~

### 18.3. Parser Invariants

~~~text
malformed compact serialization -> controlled rejection
unsupported critical header -> rejection
ambiguous claims representation -> deterministic rejection
oversized input -> bounded resource use
~~~

### 18.4. Side-Effect Invariants

~~~text
if authentication is not verified:
    authenticatedPrincipal == absent
    protectedDataReturned == false
    businessStateChange == false
    downstreamPrivilegedCall == false
~~~

### 18.5. Dependency Failure Invariants

~~~text
if requiredTrustEvidenceUnavailable:
    decision != ALLOW

if requiredReplayCheckUnavailable:
    proof != ACCEPTED

if requiredRevocationCheckUnavailable:
    token != ASSUMED_ACTIVE
~~~

Invariants must be verified at system boundaries, not solely inside parser unit tests.

## 19. Differential Testing Across Parsers and Verifiers

When the same token traverses multiple components, all components must interpret it consistently.

Examples:

- API Gateway and backend.
- Two JWT library versions during migrations.
- Authentication-layer parser and authorization-layer parser.
- Regions with differing configurations.
- JWT verifier and claim-reading audit utilities.

Run the same corpus and compare:

- Segment counts and splitting.
- Base64URL decoding.
- Duplicate JSON member handling.
- Claim type interpretation.
- Issuer/audience matching.
- JOSE header/critical extension handling.
- Signature/JWE authentication outcomes.
- Accept/reject verdicts.

Whenever one component accepts while another rejects, investigate the discrepancy. Never adopt the more permissive behavior merely to reduce compatibility errors.

## 20. Chaos Testing and Operational Testing

Fuzzing targets inputs; chaos/fault testing targets system failures during token verification.

### 20.1. Dependency Outages

Disable or slow down:

- Discovery metadata endpoints.
- JWKS endpoints.
- Introspection endpoints.
- Revocation stores.
- Replay caches.
- Clock/time sources.
- Certificate validation services if used.
- Key management/crypto providers.

Verify the system never silently skips mandatory checks.

### 20.2. Network Partitions

Simulate scenarios where some instances reach JWKS/replay stores while others cannot. Verify:

- No instance falls back to ALLOW.
- Caches remain namespaced by issuer.
- Stale policies apply consistently.
- Emergency deny/revocation reaches all instances.
- Retries do not trigger request storms.

### 20.3. Rolling Deployments

When two verifier versions run concurrently:

- Same algorithm allowlists.
- Same issuer/audience/profiles.
- Same claim parsing rules.
- Same stale and clock-skew limits.
- Same fail-closed behaviors.

When policies evolve, deployments should be versioned with explicit compatibility tests.

### 20.4. Observing Operational Impact

Measure:

- Malformed token rate.
- Signature failure rate.
- Unknown kid rate.
- JWKS refresh counts and latencies.
- Replay detection counts.
- Dependency timeouts/errors.
- Parser CPU/memory.
- Requests rejected due to resource bounds.
- Prevented side effects.

Never construct metric labels from raw tokens or unbounded claims, which risks data exposure and cardinality explosions.

## 21. Comprehensive Test Matrix

| Category | Fault/Mutation | Expected Outcome |
| --- | --- | --- |
| Serialization | Wrong segment count, dots, Base64URL | Controlled rejection. |
| JSON | Malformed, duplicate members, deep nesting | Reject; no crashes or divergent parses. |
| Header | alg none/unknown, unknown kid, unsupported crit | Reject; no fallbacks. |
| Claims | Wrong iss/aud, missing required claim, wrong type | Reject. |
| JWS | Header/payload/signature modified | Signature verification fails. |
| JWE | Authentication tag/ciphertext modified | Decryption/authentication fails; never return plaintext. |
| JWKS | Broken JSON, wrong key type, duplicate kid | Never use invalid keys. |
| Network | Timeouts, TLS errors, disallowed redirects | Never skip trust checks. |
| Clock | Clock unavailable/drift | Never skip time validation. |
| Introspection | Timeouts or malformed responses | Never assume active if online checks are mandatory. |
| Replay | Replay store error or duplicate jti | Never accept replayed proofs. |
| mTLS | Missing/invalid/revoked certificates | Reject sender binding. |
| Authorization | Policy engine or membership store errors | Never execute protected actions. |
| Resources | Oversized tokens/JWKS/JSON | Bounded CPU/memory and reject. |
| Logging | Invalid tokens and exceptions | Never log raw credentials. |
| Multi-instance | Unsynchronized caches/policies | Zero out-of-policy acceptance paths. |

## 22. Pseudocode: Fuzz Harness and Invariant Checks

Conceptual example:

~~~text
function fuzzJwtVerifier(seedCorpus, verifier, protectedEndpoint):
    for each seed in seedCorpus:
        if seed.expectedValid:
            assert verifier.validate(seed.token) == ACCEPT

        mutations = generateStructuredMutations(
            seed.token,
            targets = [
                "compact_segments",
                "base64url",
                "json_header",
                "json_payload",
                "jose_parameters",
                "signature"
            ],
            bounded = true
        )

        for each candidate in mutations:
            result = verifier.validate(candidate)

            if result != ACCEPT:
                assert result.principal is absent

            response = protectedEndpoint.send(candidate)
            assert response.didNotExposeProtectedData
            assert response.didNotCauseBusinessSideEffect


function injectDependencyFailure(verifier, dependency):
    dependency.failMode = TIMEOUT

    result = verifier.validate(tokenRequiring(dependency))

    assert result != ACCEPT
    assert noDecodeOnlyFallbackOccurred()
    assert failureWasObservableWithoutLeakingSecrets()
~~~

This pseudocode illustrates test objectives rather than a specific library API. Harnesses must enforce their own timeouts and resource caps; if fuzzing exhausts test runner resources, pause and investigate rather than automatically raising limits.

## 23. Common Mistakes in Fuzzing and Fail-Closed Testing

| Mistake | Risk | Fix |
| --- | --- | --- |
| Fuzzing only isolated parsers | Misses paths to principals and side effects. | Test end-to-end through protected endpoints. |
| Using only invalid-signature tokens | Fails to prove issuer/audience/type policies run. | Add signed-valid policy-invalid fixtures. |
| Lacking positive controls | Tests may fail silently due to misconfiguration. | Verify valid baseline tokens prior to mutation. |
| Checking only status codes | Side effects may occur before error responses. | Inspect principals, data, databases, and events. |
| Using production issuers/keys | Risks exposing secrets and disrupting live systems. | Dedicated test issuers/keys in isolated environments. |
| Unbounded fuzzing | The harness itself causes DoS. | Cap CPU, memory, input sizes, and duration. |
| Catching exceptions and continuing | Converts verifier errors into fail-open bugs. | Map errors to rejection or unavailable per policy. |
| Using arbitrary keys on JWKS failure | Accepts signatures without trust anchors. | Use only verified cached keys within policy. |
| Skipping replay checks when store errors | DPoP proofs become replayable. | Never accept proofs when mandatory replay checks fail. |
| Assuming active on introspection timeout | Revoked/invalid tokens may pass. | Fail closed when online status is mandatory. |
| Ignoring multi-instance setups | Other instances may hold weaker policies/caches. | Run corpus and fault injection across all verification paths. |
| Logging raw tokens | Logs turn into credential leaks. | Log reason codes and correlation IDs only. |
| Running fuzzing only once | Rare or seed-dependent bugs go unverified. | Save seeds, corpus versions, and regression cases. |

## 24. Procedure When Fuzzing Discovers a Bug

When fuzzing uncovers crashes, timeouts, unexpected acceptances, or verifier discrepancies:

1. Save the minimal reproducing seed.
2. Scrub credentials or sensitive data from artifacts.
3. Record parser versions, libraries, profile configs, and environments.
4. Pinpoint the validation stage where the bug occurs.
5. Check whether any principal, data exposure, or side effect occurred.
6. Add a deterministic regression test.
7. Fix the root cause rather than patching only the exact payload.
8. Re-run the regression corpus and related invariants.
9. Check whether sibling versions/instances share the bug.
10. If unauthorized token acceptance or data exposure occurred, follow incident response procedures.

Never paste raw tokens, private keys, or user data into public bug reports.

## 25. Fail-Closed Assurance Checklist

Before concluding a JWT verification system is fail-closed, confirm:

1. **Input bounds:** do tokens, headers, payloads, JWKS, and certificate chains enforce size/depth limits?
2. **Parsers:** are malformed JSON, Base64URL, and compact serializations rejected deterministically?
3. **JOSE:** do alg, kid, typ, crit, jku, x5u, and key types enforce explicit policies?
4. **Signatures:** do all header/payload/signature mutations fail verification?
5. **Profiles:** are issuer, audience, required claims, and token types checked independently?
6. **Key sources:** do JWKS/metadata errors never skip signatures or trust unregistered keys?
7. **Caches:** are only verified keys within TTL/stale policies used, with emergency revokes overriding caches?
8. **Clocks:** do clock failures never skip exp/nbf checks?
9. **Revocation:** are unreachable introspection/revocation checks never assumed active?
10. **Replay:** do replay store or nonce service outages never permit proofs?
11. **Sender binding:** are missing/wrong DPoP/mTLS proofs or certificates rejected?
12. **Authorization:** do policy engine, tenant, or membership store outages block protected actions?
13. **Principal boundary:** are principals created solely after complete validation?
14. **Side effects:** do invalid credentials never return data, mutate state, or call downstream services?
15. **Error handling:** are exceptions never swallowed or fallen back to decode-only?
16. **Observability:** are reason codes, metrics, and correlation IDs captured without exposing raw credentials?
17. **Resource limits:** do fuzzing and unknown-kid storms fail to exhaust resources?
18. **Distributed behavior:** do all instances/regions enforce identical trust and fail-closed policies?
19. **Regressions:** does every fuzz finding have a saved seed and regression test?
20. **Operations:** do incident procedures exist for key, metadata, replay store, or verifier failures/compromises?

## 26. Key Takeaways

- Fuzzing uncovers parser and validation bugs via mutated inputs; fault injection tests dependency failures; negative testing validates known error cases.
- Fail-closed means missing mandatory evidence never yields ALLOW. It does not require discarding verified local caches still within policy.
- With JWS, altering the protected header, payload, or signature must prevent verification under the old signature.
- Fuzz compact serialization, JSON, JOSE headers, claims, JWS/JWE, JWKS, metadata, and sender proofs.
- Signed-valid policy-invalid fixtures are essential to verify issuer, audience, typ, required claims, and algorithm policies independently of signature failures.
- Enforce limits on sizes, CPU, memory, timeouts, retries, and JWKS refreshes to resist DoS.
- When JWKS, clocks, introspection, revocation, replay stores, or certificate validation fail, never skip mandatory security conditions.
- Principals are created only after complete validation; invalid tokens must never trigger side effects or return protected data.
- Test across multiple instances/regions and trust boundaries, not only parsers or API Gateways.
- Save seeds and regression tests for every bug found; never log raw tokens or secrets.

**Technical references:** RFC 7515 (JSON Web Signature); RFC 7516 (JSON Web Encryption); RFC 7517 (JSON Web Key); RFC 7518 (JSON Web Algorithms); RFC 7519 (JSON Web Token); RFC 8725 (JSON Web Token Best Current Practices); RFC 6750 (Bearer Token Usage); RFC 7662 (OAuth 2.0 Token Introspection); RFC 9449 (OAuth 2.0 Demonstrating Proof of Possession); RFC 8705 (OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens). These standards define tokens, JOSE, and related mechanisms; fuzzing strategies, resource bounds, fault policies, and fail-closed invariants must be concretized for the target system.
