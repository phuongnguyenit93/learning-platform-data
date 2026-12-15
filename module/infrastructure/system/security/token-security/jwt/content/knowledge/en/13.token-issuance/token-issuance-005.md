# Generating jti from an Appropriate Random Source When Token Identification Is Needed

> **Module:** `SECURITY_TOKEN_SECURITY_JWT` — **Security - JSON Web Token (JWT)**. **Chapter:** Token Issuance. This content applies to JWT systems in general, independent of programming language, platform, or framework.

## 1. What Is jti and When Is It Needed?

`jti` (JWT ID) is a registered claim used to provide a **unique identifier for a JWT**. Under RFC 7519, the `jti` value is a case-sensitive string; the issuer must ensure the generated value does not accidentally collide with another JWT within the scope required by the system. Recipients can use this identifier for replay protection, token revocation, event tracking, or associating the token with server-side management records.

Example:

~~~json
{
  "iss": "https://auth.example.net",
  "sub": "user-84",
  "aud": "https://api.example.net/orders",
  "iat": 1900000000,
  "exp": 1900000900,
  "jti": "n9Wq7XrQv0d5aYh3c2Lk8A"
}
~~~

`jti` is the token identifier in this example. It is not a user identity, not an access permission, and not standalone authentication evidence.

**Not every JWT must have a `jti`.** Add this claim only when the token profile or business logic requires identifying individual tokens. If the system needs per-token revocation, reuse detection, single-use token handling, or issuance tracing, `jti` is often useful. For a simple self-contained token with no need for individual identification and no server-side state associated with it, adding `jti` may yield little benefit.

Before deciding, answer three questions:

1. Does the system need to identify **each specific token**, or only the subject/session/grant?
2. For what purpose will the identifier be used: audit, denylist, replay detection, one-time use, or correlation?
3. Is any component storing and checking the state of `jti`? If not, this claim is merely an identifier label signed with the token.

## 2. Distinguishing jti from Commonly Confused Values

| Value | Role | Difference from `jti` |
| --- | --- | --- |
| `sub` | Identifies the subject represented by the token | Multiple tokens for the same subject can share the same `sub` |
| `sid` or session ID | Identifies the login session per profile/design | One session can issue many JWTs with different `jti` values |
| `jti` | Identifies one specific token | Changes every time a new JWT is issued |
| Nonce | One-time or challenge value to bind/prevent replay in a protocol | Semantics and lifecycle depend on the protocol; not equivalent to `jti` by default |
| CSRF state | Links initiation request and callback in a flow | Used for a specific transaction/flow, not a general JWT ID |
| Idempotency key | Identifies a business operation to safely handle retries | Not automatically a token ID or anti-replay proof |
| `kid` | Hint for selecting the signing key in the JOSE header | Identifies a key, not a token |

Every newly issued JWT should have a new `jti` if the system uses this claim. Never reuse a `jti` simply because the new token shares the same subject, audience, or scope. A refreshed, reissued, or exchanged token is a new issuance and requires its own identifier.

## 3. Uniqueness and Unpredictability Are Two Different Properties

When designing `jti`, distinguish:

- **Uniqueness:** two distinct tokens do not receive the same identifier within the managed scope.
- **Unpredictability:** outsiders cannot easily predict the value of an unissued identifier.

These two properties serve different purposes. A monotonically increasing counter can produce unique values if centrally managed, but its values are predictable and can reveal the volume of issued tokens. A strong random value both keeps collision probability extremely low and resists prediction.

`jti` is not a secret by definition: the claim is typically visible inside the Base64URL-encoded JWT payload, and anyone holding the token can read it. Still, **unpredictable identifiers** are valuable when token IDs are used in state-management flows, record references, or preventing identifier guessing. Never treat the unpredictability of `jti` as a protection mechanism for a bearer token.

The practical recommendation for most systems is to use a random value with sufficient entropy from a **cryptographically secure pseudorandom number generator (CSPRNG)**. If a use case only requires uniqueness and uses a guaranteed ID allocator, scale exposure, predictability, and uniqueness scope must still be evaluated before selecting it.

## 4. Choosing an Appropriate Random Source

### 4.1. CSPRNG and Operating System Random Sources

A CSPRNG (Cryptographically Secure Pseudorandom Number Generator) is a pseudorandom generator designed for security purposes. It uses state initialized and maintained with an appropriate entropy source; an observer cannot easily predict subsequent outputs solely from previous outputs.

Prefer using:

- Cryptographic random byte APIs provided by the operating system or platform;
- Vetted cryptographic libraries using the environment's standard CSPRNG;
- DRBG mechanisms implemented per appropriate standards, with proper initialization, reseeding, and state management.

Applications should call high-level APIs provided by the platform. Never write custom random number generators for security purposes.

### 4.2. Unsuitable Sources

Do not use the following sources to generate `jti` in security contexts:

- standard random functions with no cryptographic security guarantees;
- current time, timestamps, or millisecond counts;
- simple counters, record sequence numbers, or incrementing IDs when unpredictability is needed;
- PID, hostname, IP address, MAC address, or environment details;
- hashes of username, email, subject, or combinations of public data;
- values taken from requests, headers, or client submissions;
- DIY random strings built by concatenating characters or picking from small lists.

Such values can collide, be predicted, leak information, or be externally manipulated. Combining a timestamp with a weak random number does not automatically produce a secure ID either.

### 4.3. Never Fall Back to a Weak Source When CSPRNG Fails

If the cryptographic random API is unavailable or errors out, never switch to timestamps, counters, or standard random generators to continue issuing tokens. The proper behavior is:

1. Halt creation of tokens requiring `jti`.
2. Log the operational error without exposing sensitive data.
3. Return a safe error and retry per the designed mechanism.
4. Investigate entropy availability, the random source, or the cryptographic library.

**A safely failed token issuance is better than a token with a predictable or duplicate identifier.**

## 5. Choosing Length and Entropy

Entropy measures how unpredictable a value is. For a uniformly random ID of `b` bits, there are `2^b` distinct possibilities.

A common choice is **16 random bytes (128 bits)** per `jti`. It can be encoded as unpadded Base64URL, typically 22 characters long, or represented in hex (32 characters). Encoding only changes representation; entropy remains 128 bits if the original 16 bytes were generated uniformly at random.

Example:

~~~text
16 random bytes
       |
       v
CSPRNG (128 bits of random output)
       |
       v
Base64URL without padding
       |
       v
n9Wq7XrQv0d5aYh3c2Lk8A
~~~

Another option is UUID version 4 generated via standard APIs: UUIDv4 has 122 random bits because several bits are reserved for version and variant. Use a UUIDv4 generator backed by the platform's cryptographic random source; never assemble bytes ad hoc.

Length should be selected based on expected token volume, system lifecycle, uniqueness scope, and risk level. 128 random bits is generally a solid practical baseline; systems with special scale or requirements may choose higher levels based on engineering evaluation. Do not shorten IDs just to save a few bytes if doing so significantly increases collision or prediction risks.

### 5.1. Collision Probability

With `n` values generated independently and uniformly from a `2^b` space, the probability of at least one duplicate pair is approximated by the birthday bound:

\[
P(\text{collision}) \approx \frac{n(n-1)}{2^{b+1}}
\]

When the probability is small, this approximation helps evaluate scale. For example, with `b = 128` and `n = 10^{12}` tokens generated in the same uniqueness scope, collision probability is approximately `1.47 \times 10^{-15}`. This number is tiny, yet not zero.

Things to keep in mind:

- The calculation assumes independent and uniformly distributed CSPRNG output.
- If the random generator is flawed, entropy is low, or state is duplicated, the birthday bound formula no longer reflects actual risk.
- The volume `n` must cover the entire scope where the system requires uniqueness, not just tokens on one machine if the issuer runs across multiple nodes.
- For systems requiring strict uniqueness, add a unique constraint in the state store to detect collisions; do not rely solely on probability.

## 6. Uniqueness Scope in Distributed Systems

A system may have multiple instances, deployment regions, or issuers simultaneously issuing tokens. `jti` design must clearly define the uniqueness domain:

- **Per issuer:** `jti` is unique across the set of tokens issued by one issuer.
- **System-wide:** all issuers share a namespace and must ensure no collisions across issuers.
- **Per token type or transaction:** applies only when the business logic clearly defines which components compose the identifying key.

In many systems, the appropriate state storage key is the pair `(iss, jti)`. Then two different issuers can share the same `jti` string without conflict because the issuer is part of the namespace. If the data store uses `jti` as a global key, uniqueness must be guaranteed across all issuers and nodes.

Implementation approaches:

1. **Sufficient-entropy random IDs:** each node uses an independent, properly initialized CSPRNG; no counter synchronization across nodes is needed.
2. **Centralized ID allocator:** issues unique IDs from a controlled service; must evaluate availability, sequence exposure, and partitioning.
3. **Combined namespace:** issuer or region identifier combined with a random component; requires consistent normalization and comparison rules.

Never clone initialized PRNG state across processes or virtual machines in a way that causes them to emit the same sequence of values. When environments are snapshotted/restored, cloned, or forked, use platform randomness facilities to avoid reusing generator state.

## 7. Generating and Attaching jti to JWTs

`jti` must be generated on the issuer side during the issuance process. A client may request a flow or resource, but must never dictate the identifier of a JWT that the issuer will sign.

Basic workflow:

1. Determine whether the token type/profile requires or benefits from `jti`.
2. Obtain random bytes from a CSPRNG.
3. Encode into a stable string, unpadded if required by the chosen format.
4. Check length bounds and character set per the data contract.
5. Build the payload, attaching `jti` along with server-controlled claims.
6. If a replay-protection/revocation state store exists, register the identifier atomically per business rules.
7. Sign the JWT with the configured key and algorithm.
8. Record necessary audit events without logging the full token.

Technology-agnostic pseudocode:

~~~text
function createJti():
    randomBytes = secureRandomBytes(16)
    require randomBytes.length == 16

    identifier = base64UrlEncodeWithoutPadding(randomBytes)
    require identifier.length == 22
    require identifier contains only allowedBase64UrlCharacters

    return identifier

function issueJwt(context):
    require context.isAuthenticatedOrGrantVerified
    policy = tokenPolicy.resolve(context.tokenType, context.audience)

    claims = buildClaimsFromTrustedSources(context)
    claims.iss = policy.configuredIssuer
    claims.sub = context.verifiedSubject
    claims.aud = policy.allowedAudience

    if policy.requiresJti:
        claims.jti = createJti()

    policy.validateClaims(claims)
    return configuredJwtSigner.sign(claims)
~~~

The pseudocode illustrates 16 bytes of CSPRNG output followed by unpadded Base64URL encoding. Checking length is only a format validation, not proof of entropy quality; quality comes from the random source and API implementation.

## 8. jti Does Not Automatically Prevent Replay

This is the easiest point to misunderstand: **having `jti` does not mean a token cannot be replayed**.

A valid bearer JWT can be sent multiple times during its validity lifetime. `jti` merely provides an identifier so the system can detect repeated uses or mark a token as revoked. If the resource server only verifies the signature, `iss`, `aud`, and `exp` without storing or checking `jti` state, the exact same token can still be used repeatedly.

Ways to use `jti`:

### 8.1. Denylist for Token Revocation

When a specific JWT must be revoked before `exp`:

- Store the `(iss, jti)` pair in a denylist.
- The resource server checks the token identifier after verifying the token.
- Denylist records only need to persist until the token expires (optionally adding a processing margin per policy).
- Once the token expires, the record can be automatically purged.

This approach allows revoking individual tokens but adds a stateful lookup step. If caches or replicas are out of sync, a revoked token might still be accepted at a node. Consistency levels must be designed according to risk.

### 8.2. Replay Protection for Single-Use Tokens

For tokens confirming an action or assertions meant for single use, the resource server can mark `jti` as used:

~~~text
function consumeOnce(verifiedClaims):
    key = (verifiedClaims.iss, verifiedClaims.jti)

    inserted = replayStore.insertIfAbsentAtomically(
        key,
        expiresAt = verifiedClaims.exp
    )

    if not inserted:
        reject("token_already_used")

    continueProtectedOperation()
~~~

The `insertIfAbsentAtomically` operation must be atomic across all nodes. If two concurrent requests use the same token, only one request may transition the state from unused to used.

For business transactions, coordinate marking as used and executing the transaction within a consistent model. If marking succeeds while transaction processing fails, client retries could be rejected even though the transaction never completed. A separate idempotency key or business state machine may be needed; `jti` should not be used to solve every retry problem.

### 8.3. Replay Detection for Assertions or Proofs

Some protocols use JWTs as assertions or proofs for a specific request. In such cases, `jti` can serve as a lookup key to reject previously seen proofs within the validity window. Verifiers must strictly follow the protocol's exact profile, audience scope, lifetime, and replay rules.

### 8.4. Combining with Sender-Constrained Tokens

With bearer tokens, whoever holds the token can present it. Sender-constrained tokens (e.g., bound to a client key or proof of possession) additionally require proof that the sender controls the corresponding key. `jti` can still be used in the proof's replay detection mechanism, but does not replace verifying proof of possession.

## 9. Storing and Looking Up jti Safely

If `jti` is used for a denylist, replay detection, or one-time use, design the state store carefully:

| Attribute | Requirement |
| --- | --- |
| Key | Typically `(iss, jti)`; add token type/audience if policy requires separate namespaces |
| Atomicity | Insert-if-absent or state transition must be atomic to prevent two nodes from both accepting |
| Record retention | No shorter than the window in which the token/proof can remain valid |
| Consistency | Matches anti-replay/revocation requirements; eventual consistency can create a re-acceptance window |
| Partitioning | Can partition by issuer or hash of the identifier for scaling |
| Access permissions | Only required components may read/write state; protect data in transit and at rest |
| Monitoring | Track write errors, timeouts, duplicates, storage growth, and sync lag |

When storing `jti`, consider storing a hash of the identifier rather than the raw value to reduce direct ID exposure in data backups. This does not turn `jti` into a secret and does not replace data-store access controls. If hashing is used as a key, normalize strings consistently and use a suitable hash function; never truncate hashes arbitrarily to the point of increasing collisions.

Do not log full JWTs just for lookup convenience. Audits typically only need issuer, jti, subject in an allowed form, audience, timestamp, outcome, and correlation ID. Consider privacy, retention duration, and log access permissions.

## 10. Handling Collisions, Errors, and Retries

Collision probability with sufficiently long random IDs is very low, yet the system should still have deterministic behavior:

1. If the data store enforces a unique constraint and detects an existing `(iss, jti)` key, do not overwrite the existing record.
2. Generate a new `jti` using the same CSPRNG and retry up to a small bounded limit.
3. Emit metrics/alerts on collisions; repeated collisions may indicate a random source bug, encoding bug, or duplicated PRNG state.
4. If failures persist, halt token issuance and report a safe operational error.
5. Never return a token whose `jti` collides with an existing token.

Do not retry indefinitely, as that can mask serious bugs or exhaust resources. Retries must also be designed so a token is never issued before mandatory state registration completes.

If the system does not persist `jti` and relies solely on collision probability, querying a data store on every issuance may be unnecessary. However, if business requirements demand absolute uniqueness, a collision-detection mechanism or guaranteed allocator is required.

## 11. Example: Revoking and Preventing Token Reuse

A Payments API receives an access token authorizing a sensitive operation. The token contains:

~~~json
{
  "iss": "https://auth.example.net",
  "sub": "service-billing",
  "aud": "https://api.example.net/payments",
  "iat": 1900000000,
  "exp": 1900000300,
  "jti": "n9Wq7XrQv0d5aYh3c2Lk8A",
  "scope": "payments:charge"
}
~~~

**Scenario A — Token revocation:** workload credentials are discovered to be compromised. The system writes `(iss, jti)` to the denylist. The Payments API verifies signature and claims, then checks the denylist; the token is rejected even though `exp` has not arrived.

**Scenario B — Single-use token:** a proof JWT is issued for a specific transaction. On the first call, `jti` is accepted and atomically marked as used. On the second call submitting the same proof, the replay store reports already present and the request is rejected.

**Scenario C — Standard bearer token:** if the API neither checks a denylist, records replays, nor requires sender-constrained proof, the token can be used multiple times until expiration. Merely adding `jti` to the payload does not change this behavior.

## 12. Testing and Operations

Key tests:

- **Random source:** verify the code path uses a CSPRNG API; random source failures must cause issuance to fail safely.
- **Format:** `jti` has the expected string type, length, encoding, and contains no characters disallowed by contract.
- **No reuse:** every new issuance produces a new identifier; refresh/reissue does not copy old `jti` values.
- **Distributed behavior:** multiple nodes issuing concurrently produce no observable collisions; no cloned PRNG state is shared.
- **Simulated collision:** force the data store to return duplicate to verify regeneration, retry bounds, and fail-safe behavior.
- **Denylist:** revoked tokens are rejected across all nodes within the required sync window.
- **One-time use:** out of two concurrent requests with the same `jti`, only one wins the consume operation.
- **Replay:** re-submit a protocol token/proof and verify the system blocks it only when replay state enforcement is active.
- **Logging:** logs contain no raw JWTs, credentials, or unnecessary sensitive data; `jti` is logged only per audit policy.

Collect metrics on IDs generated, CSPRNG errors, duplicates, retry counts, blocked replays, state-store access latency, and denylist record counts. Do not log random outputs at debug level in sensitive systems without a clear operational reason.

## 13. Mistakes to Avoid

- Using timestamps or counters as `jti` when unpredictable IDs are required.
- Using standard random functions or writing custom number generation algorithms.
- Deriving `jti` from subject, email, username, IP, or client data.
- Reusing `jti` across access tokens, refresh tokens, or newly issued tokens.
- Assuming `jti` is a secret or an authentication mechanism.
- Assuming merely adding `jti` makes a bearer token immune to replay.
- Using `jti` as a transaction idempotency key without distinguishing token lifecycle from business request lifecycle.
- Failing to define uniqueness scope across multiple issuers or multiple nodes.
- Overwriting existing records when a collision is detected.
- Using an eventually consistent replay store for operations requiring strict anti-replay protection.
- Falling back to weak random sources when CSPRNG fails.
- Storing raw JWTs in logs or databases solely to look up `jti`.

## 14. References

- [RFC 7519 — JSON Web Token (JWT)](https://www.rfc-editor.org/rfc/rfc7519): definition of registered claim `jti` and uniqueness requirement within issuer scope.
- [RFC 8725 — JSON Web Token Best Current Practices](https://www.rfc-editor.org/rfc/rfc8725): security best practices when using and validating JWTs.
- [RFC 4086 — Randomness Requirements for Security](https://www.rfc-editor.org/rfc/rfc4086): randomness requirements in security applications.
- [NIST SP 800-90A Rev. 1 — Recommendation for Random Number Generation Using Deterministic Random Bit Generators](https://csrc.nist.gov/pubs/sp/800/90/a/r1/final): DRBG recommendations.
- [RFC 7523 — JSON Web Token (JWT) Profile for OAuth 2.0 Client Authentication and Authorization Grants](https://www.rfc-editor.org/rfc/rfc7523): using `jti` in assertions and replay control.
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449): proof identifiers and replay detection requirements in DPoP.

**Remember:** `jti` uniquely identifies a specific JWT. When needed, generate it using a CSPRNG with sufficient entropy, define a unique namespace, and manage state atomically if used for revocation or replay protection. `jti` alone does not prevent a bearer token from being replayed; effective protection arises only when both issuer and recipient enforce mechanisms built on that identifier.