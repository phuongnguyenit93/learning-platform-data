# Manipulating `kid` for File Access, Query Injection, or Key Mis-Selection

In JWTs, the header parameter `kid` (Key ID) is commonly used to locate the corresponding key in a key set. Because this value resides inside a client-supplied token, the verifier must treat it as untrusted input until the token signature is verified. If an application concatenates `kid` into a file path, database query, or cache key without controls, an attacker can trigger path traversal, injection, unintended data reads, or cause the verifier to pick the wrong key. A small lookup bug can undermine the entire signature verification step.

This lesson belongs to the **JWT Attacks** chapter of the **Security - JSON Web Token (JWT)** module. The content applies to JWT verification systems generally, independent of programming language, platform, or framework.

## 1. Objectives and Principles

After this lesson, you will be able to:

1. Explain the role of `kid` and why this value must be treated as untrusted input.
2. Identify how `kid` manipulation can lead to file access or query injection.
3. Spot key mis-selection bugs caused by duplicate IDs, missing issuer scope, cache collisions, or fallbacks.
4. Design a key resolver that looks up keys solely within a trusted configured key set.
5. Bind key selection to issuer, token profile, algorithm, and JWK metadata.
6. Control unknown `kid` handling, key rotation, cache refreshes, and logging.
7. Build security tests covering path traversal, query injection, and key confusion.

**Core principle:** `kid` is merely a lookup hint supplied by the token. It is not a file path, query, URL, issuer identity, or proof that the selected key is trustworthy. The verifier may select keys only within a configured trust context and must verify the signature before trusting claims.

## 2. What Is `kid` Used For?

`kid` is a JOSE header parameter defined in RFC 7517. It is a string used to help the recipient choose the right key, especially when a key set holds multiple keys during rotation.

Example JWT header:

~~~json
{
  "alg": "RS256",
  "typ": "JWT",
  "kid": "signing-2026-04"
}
~~~

The verifier can use `kid` to find the matching public JWK in the trusted issuer's JWKS. `kid` has no universal mandatory format: it can be an opaque string managed by the issuer. Therefore, the verifier must never assume the value is always a safe filename, integer, UUID, or alphanumeric string.

RFC 7517 describes `kid` as a value distinguishing keys within a key set to aid key selection. The value is typically case-sensitive. Specific ID generation and management rules belong to system policy.

## 3. Why Is `kid` Untrusted Input?

In JWT compact serialization, the header is transmitted with the request. Before the signature is verified, an attacker can craft or modify the header and set an arbitrary `kid` value.

Example:

~~~text
eyJhbGciOiJSUzI1NiIsImtpZCI6Ii4uLy4uLy4uL2V0Yy9wYXNzd2QifQ...
~~~

This string merely illustrates a header whose `kid` contains path-traversal-like characters. It does not imply a valid JWT signature. However, if the key resolver opens a file using that value before verifying the signature, the file access has already occurred before the token is rejected.

Points to remember:

- The parser may read the header prior to signature verification, yet it must never treat header contents as trustworthy.
- `kid` may contain separators, dots, slashes, Unicode characters, or very long strings.
- Base64url-decoding the header does not make its data safe.
- A valid signature can be established only after selecting a key within the proper trust context and verifying the signature successfully.
- Never allow `kid` to directly drive filesystem access, database queries, network URLs, or authorization decisions.

## 4. Vulnerable Key Lookup Flows

An insecure resolver often takes the form:

~~~text
header = parseJwtHeader(token)
kid = header["kid"]
key = readFile("/keys/" + kid)
verifyJwt(token, key)
~~~

Or:

~~~text
kid = parseJwtHeader(token)["kid"]
query = "SELECT public_key FROM signing_keys WHERE kid = '" + kid + "'"
key = database.execute(query).first()
verifyJwt(token, key)
~~~

Both examples share the same design flaw: data from the JWT directly controls resource access. Signature verification happens after the lookup, so an attacker can impact the filesystem or database even when the token is ultimately invalid.

A safe flow must obtain the issuer/key set from trust configuration, then perform an exact lookup within the permitted key set. `kid` must never expand the trust boundary.

## 5. Path Traversal via `kid`

If an application uses `kid` as part of a file path, an attacker can try strings containing:

- `../` or `..\\` to traverse to parent directories.
- OS-specific absolute paths.
- Mixed separators or multi-layered encoding.
- Null bytes or control characters if the library/stack handles them inconsistently.
- Special device names or pseudo-files on certain operating systems.
- Unicode strings that normalize differently across components.

### 5.1. Potential Impact

Depending on the implementation and process privileges, path traversal can lead to:

1. Reading files outside the public key directory.
2. Reading configuration or secrets accessible to the process.
3. Selecting an unintended file as verification material.
4. Triggering parser errors, exceptions, or response discrepancies that leak information.
5. Generating I/O load or opening many files to cause denial of service.

Reading a file does not automatically mean an attacker can forge a JWT. Forgery depends on the file contents used as the key, the algorithm, how the resolver handles bytes, and signing/verification semantics. Still, letting `kid` control file reads is itself a vulnerability that must be eliminated.

### 5.2. Scenario Example

Suppose the key resolver expects to read:

~~~text
/srv/app/keys/<kid>.pem
~~~

If the resolver concatenates strings directly, a `kid` containing path components can cause the final path to point outside `/srv/app/keys`. Appending `.pem` at the end or stripping a single `../` sequence is insufficient because of various encodings, separators, and normalization behaviors.

### 5.3. Defenses

- Never use `kid` as a filename or path fragment.
- Use a registry mapping opaque IDs to preconfigured key references/paths.
- If a file store is mandatory, allow only filenames determined by trusted configuration; never derive paths from the token.
- Restrict the root directory, verify canonical paths, and ensure the resolved path remains inside the allowed region.
- Handle symlinks and race conditions; checking a path before opening is insufficient if the file can be swapped between steps.
- Grant the process read permissions only to the required directory and public keys.
- Never return file contents or filesystem exceptions to the caller.

Canonicalization is a secondary check, not a substitute for an allowlist or fixed mapping design.

## 6. Injection in Database Queries

Some systems store their key registry in a database. If the resolver builds SQL by string concatenation or interpolation with `kid`, header data can alter the query structure.

Dangerous pattern example:

~~~sql
SELECT public_key
FROM signing_keys
WHERE kid = '<value extracted from JWT>';
~~~

When the value is interpolated directly, quotes or operators in `kid` can cause the query to be parsed differently from its intended structure. Consequences depend on database permissions and table schema:

- Returning a record not belonging to the requested `kid`.
- Bypassing issuer/tenant filters.
- Reading out-of-scope metadata or key references.
- Causing query errors, locks, or abnormal load.
- In dangerous configurations, exposing data outside the key registry table.

### 6.1. Use Parameterized Queries

Pass `kid` as a bound parameter, never concatenating it into SQL syntax:

~~~sql
SELECT public_key_reference
FROM signing_keys
WHERE issuer_id = :issuer_id
  AND key_id = :kid
  AND status = 'ACTIVE';
~~~

Here `:issuer_id` and `:kid` are bind parameters supported by the driver/database API. Never manually substitute placeholders with hand-escaped strings.

### 6.2. Scope the Query

Even with parameterization, searching solely by `kid` is insufficient. The query must be scoped to the issuer/trust profile and tenant context established from trusted configuration.

Example:

~~~text
lookupKey(
  trustedIssuerProfileId,
  trustedTenantBoundary,
  exactKid
)
~~~

Never take `issuer_id` or tenant scope from an unverified header value to grant arbitrary lookup access. If reading `iss` from a JWT for routing, use it strictly as an exact lookup hint into a configured issuer allowlist; never create new queries or trust contexts from an arbitrary issuer.

## 7. Injection in Other Key Stores and Query Engines

The risk is not limited to SQL:

| Backend | Misuse | Mitigation |
| --- | --- | --- |
| LDAP | Concatenating `kid` into a filter string | Use compliant API/filter escaping, parameterize if supported, and restrict the base DN. |
| NoSQL | Turning `kid` into an object/operator or query fragment | Pass only a scalar string into a fixed field; never accept query objects from the token. |
| Redis/cache | Building un-namespaced keys or using colliding separators | Use structured keys namespaced by issuer/profile with unambiguous encoding. |
| Search engine | Interpolating `kid` into query DSL | Use query builders with fixed fields; never accept DSL from the token. |
| Configuration service | Using `kid` to select an arbitrary config path | Map through a registry allowlist; never let tokens choose arbitrary namespaces. |

The general principle is that header data may serve only as a constrained lookup value, never as syntax or a path capable of controlling system behavior.

## 8. Key Mis-Selection Due to Missing Issuer Scope

`kid` usually needs to be unique only within a single key set or management scope. Two independent issuers may both use a string like `key-01`.

Example:

| Issuer | `kid` | Public key |
| --- | --- | --- |
| Issuer A | `key-01` | Public key A |
| Issuer B | `key-01` | Public key B |

If the system maintains a global map:

~~~text
keysByKid["key-01"] = ...
~~~

then Issuer A's key can overwrite Issuer B's key or vice versa. A token from one issuer could reach a verifier that picks the other issuer's key. Usually this results in false rejections, but with fallbacks or weak algorithm configs it can create far more severe verification flaws.

Caches and registries should key entries by trust context, for example:

~~~text
environment + issuer_profile + key_set + kid
~~~

Never cache or look up keys globally by `kid` alone.

## 9. Key Mis-Selection Due to Duplicate or Ambiguous `kid`

A JWKS may contain multiple JWKs. If multiple keys match `kid` and other filter attributes, the resolver must not arbitrarily pick the first one.

Common mistakes:

- Calling a find-first helper and accepting the result without detecting duplicates.
- Relying on element order in the JWKS.
- Reusing one key ID for two distinct pieces of key material during overlap.
- Omitting issuer/profile when keying the cache.
- Case-folding or Unicode normalization causing two distinct IDs to collide.
- Truncating `kid` before lookup, causing multiple values to collide.

Safe policy:

1. Compare `kid` strictly per profile rules; preserve case sensitivity by default.
2. Filter additionally by `kty`, curve, `alg`, `use`, and `key_ops` when those members are present/required.
3. Accept only if exactly one compatible key exists in the issuer's key set.
4. If zero keys or multiple ambiguous candidates match, reject and log an internal reason code.
5. Never rely on JWKS ordering to choose a key.

## 10. Key Mis-Selection Due to Algorithm Confusion

`kid` does not determine the algorithm. The `alg` header is also token-supplied data and must be checked against the allowlist from the token profile configuration.

A dangerous resolver might:

- Select a key by `kid` without binding key type.
- Use RSA public key bytes as an HMAC secret if the header requests HS256.
- Allow the same key reference to be used for signing/verification across unrelated purposes.
- Accept a non-policy algorithm because the key resolver returned a key that "looked compatible."

Controls:

- Allowlist algorithms per issuer and token profile.
- Bind `alg` to key type/curve and key registry configuration.
- Never use RSA/EC public keys as HMAC secrets.
- Use keys only with matching verification purpose (`use=sig`, `key_ops` containing `verify` when metadata is declared).
- Never allow `kid` to redirect the resolver to another key store or alter the algorithm family.

Key selection and algorithm selection must be governed independently yet consistently by policy.

## 11. Dangerous Fallbacks When `kid` Is Not Found

Some systems attempt to "improve compatibility" by:

- Using a default key when `kid` is not found.
- Selecting the first key in the JWKS.
- Trying every key across all issuers until a signature validates.
- Ignoring `kid` upon lookup error.
- Using a stale or most recently cached key without checking issuer/profile.

These behaviors defeat the purpose of key selection. A token signed by another key may still be accepted outside its intended scope.

When `kid` is not found:

1. If key rotation may have just occurred, refresh the correct issuer's JWKS from its configured endpoint.
2. Bound refreshes with cooldown/single-flight and rate limits.
3. Re-query the exact `kid` in the refreshed key set.
4. If there is still not exactly one compatible key, reject the token.

Never fall back to bearer bypass, default keys, other issuers, or other algorithms.

## 12. Unknown `kid` and Denial-of-Service Attacks

An attacker can send large numbers of JWTs with random `kid` values. If each distinct value triggers a JWKS fetch or database query, the verifier can be overloaded.

Mitigations:

- Bound header and `kid` length per token profile.
- Enforce JWT size limits and request rate limits prior to lookup.
- Use single-flight coalescing so concurrent requests with unknown `kid` share a single refresh.
- Enforce a cooldown on JWKS refreshes; do not fetch per arbitrary value.
- Use a short-TTL negative cache with bounded cardinality.
- Rate limit by client, route, source, and safely identified issuer profile.
- Cap timeouts, response sizes, and retry counts when fetching JWKS.
- Never create per-arbitrary-`kid` metric labels or alerts.

Do not set a length cap so small that it breaks legitimate issuers without first checking the profile. The goal is a realistic, documented, and tested limit.

## 13. Cache Keys and Cache Poisoning

Caching can turn transient lookup bugs into persistent errors if cache identifiers are under-scoped.

### 13.1. Caching Solely by `kid`

Unsafe example:

~~~text
cache["key-01"] = publicKey
~~~

One issuer can overwrite the entry of another issuer sharing the same `kid`. Cache keys should include the trust context:

~~~text
cache[
  environment,
  issuer_profile_id,
  jwks_uri_id,
  kid
] = validatedPublicKeyReference
~~~

All components above must come from trusted configuration, never from arbitrary URLs in the JWT.

### 13.2. Cache Confusion Across Key Versions

If an issuer reuses a `kid` for new key material, stale caches may keep verifiers on the old key or cause instances to diverge. Never reuse a `kid` for different key material while tokens or cache entries may still exist.

Each new key should get a new `kid`. During rotation, a JWKS can hold both old and new keys under distinct IDs.

### 13.3. Negative Caching

Negative caching prevents unknown `kid` values from repeatedly triggering refreshes. However:

- TTL must be short and bounded.
- Prevent attackers from creating unbounded cache entries.
- After a successful JWKS refresh or validated key set change, provide a way to invalidate/refresh affected negative entries.
- Ensure negative caching does not block legitimate new keys for too long.

## 14. Relationship to `jku`, `x5u`, and Remote Key Sources

`kid` is merely a key identifier; by itself it is not a URL. However, flawed implementations may interpret `kid` as a URL or combine it with other header parameters to access remote resources.

JOSE headers such as `jku` or `x5u` can point to JWK/certificate sources. If a verifier automatically fetches a token-supplied URL, it can trigger SSRF or trust the wrong key source.

Rules:

- Never turn `kid` into a URL or host/path fetch.
- Never automatically fetch arbitrary token-supplied `jku`/`x5u`.
- Use JWKS URIs obtained from verified issuer metadata/trust configuration and allowlists.
- Enforce redirect, DNS, private/link-local IP, TLS, and response-size controls under anti-SSRF policy.
- Never allow JWT headers to alter the issuer trust registry.

This is a related attack surface in key resolution; do not confuse it with the semantics of `kid` itself.

## 15. Designing a Secure Key Resolver

A secure resolver should execute steps in order:

1. Bound token size and safely parse compact serialization.
2. Read the header as untrusted data; reject malformed structures or duplicate header parameters if the parser does not handle them consistently.
3. Determine the issuer profile from trusted endpoint/configuration. If reading unverified `iss` for routing, map it only by exact match into an allowlist; never perform arbitrary discovery/fetches from it.
4. Obtain the algorithm allowlist and key set reference from the selected profile.
5. Check that `alg` is allowed prior to key selection.
6. Read `kid` as a bounded scalar string; never use it as a path, query fragment, or URL.
7. Look up by exact match within the issuer/profile key set; accept only a single compatible candidate.
8. On unknown `kid`, perform a rate-limited refresh from the trusted JWKS URI and re-lookup once per policy.
9. Verify `kty`, curve, `alg`, `use`, `key_ops`, and appropriate key strength.
10. Verify the JWT signature.
11. Once the signature is valid, validate `iss`, `aud`, `exp`, `nbf`, token type/profile, and business claims.
12. Return data or perform side effects only after all policy checks pass.

~~~mermaid
flowchart TD
    A["Receive JWT"] --> B["Parse header with limits"]
    B --> C["Select issuer profile from trust config"]
    C --> D["Get alg allowlist and trusted key set"]
    D --> E["Exact lookup of kid in issuer key set"]
    E --> F{"Exactly one compatible key?"}
    F -- "Not found" --> G["Rate-limited JWKS refresh"]
    G --> E
    F -- "Ambiguous or invalid metadata" --> X["Reject"]
    F -- "Exactly one key" --> H["Verify signature"]
    H --> I{"Signature valid?"}
    I -- "No" --> X
    I -- "Yes" --> J["Validate issuer, audience, time, and profile"]
    J --> K{"Claims valid?"}
    K -- "No" --> X
    K -- "Yes" --> L["Accept per authorization policy"]
~~~

This diagram illustrates general logic. Depending on architecture, the issuer profile may be chosen from route/client configuration before parsing the token. The mandatory requirement is that key set and algorithm come from trust policy, while `kid` performs only an exact lookup within that boundary.

## 16. Secure Lookup Pseudocode

Conceptual example:

~~~text
function resolveVerificationKey(untrustedToken, trustedEndpointProfile):
    header = parseProtectedHeaderWithLimits(untrustedToken)

    if not allowedAlgorithm(
        trustedEndpointProfile.allowedAlgorithms,
        header.alg
    ):
        reject("JWT_ALGORITHM_NOT_ALLOWED")

    kid = requireBoundedString(header.kid)
    keySet = loadTrustedKeySet(trustedEndpointProfile.jwksReference)

    candidates = keySet.keys.filter(key =>
        exactStringMatch(key.kid, kid) &&
        compatibleKeyType(key, header.alg) &&
        compatiblePurpose(key, "verify") &&
        compatibleAlgorithmMetadata(key, header.alg)
    )

    if candidates.length == 0:
        keySet = refreshTrustedKeySetWithCooldown(
            trustedEndpointProfile.jwksReference
        )
        candidates = findExactCompatibleCandidates(keySet, kid, header.alg)

    if candidates.length != 1:
        reject("JWT_KEY_NOT_FOUND_OR_AMBIGUOUS")

    return candidates[0].publicKey
~~~

This pseudocode does not cover every JOSE detail. In implementation, validate data types, key strength, curve, duplicate JSON members, key usage, and parser errors per token profile. `trustedEndpointProfile` must originate from managed configuration, never derived from `kid`.

## 17. Design Flaws in File Stores and Databases

| Key storage type | Common flaw | Secure design |
| --- | --- | --- |
| File store | Concatenating `kid` into path | Map ID to fixed path in a trusted registry. |
| File store | Using path normalization while still allowing symlinks to escape the directory | Enforce canonical path, symlink checks, file permissions, and safe open semantics. |
| SQL | Concatenating `kid` into queries | Prepared statements / bind parameters. |
| SQL | Querying solely by `kid` | Scope by issuer/profile/tenant from configuration. |
| SQL | Allowing duplicate key IDs across issuers | Composite unique key scoped by trust context. |
| Redis | Using `kid` alone as cache key | Namespace by environment, issuer profile, key set, and `kid`. |
| Secret manager/KMS | Using `kid` as an arbitrary resource name | Look up via a registry allowlist pointing to resource references. |
| JWKS | Picking the first element matching `kid` | Count candidates; reject unless exactly one compatible key matches. |

If a database stores only metadata, private keys should still be protected inside KMS/HSM or an appropriate secret-management system. Verifiers generally require only public keys to verify asymmetric signatures.

## 18. Logging, Errors, and Safe Responses

Never reflect or log full `kid` values if they may contain control characters, oversized data, or sensitive strings.

Reference internal reason codes:

- `JWT_KID_MISSING`
- `JWT_KID_INVALID_FORMAT`
- `JWT_KID_TOO_LARGE`
- `JWT_KID_NOT_FOUND`
- `JWT_KID_AMBIGUOUS`
- `JWT_KEY_LOOKUP_SCOPE_MISMATCH`
- `JWT_KEY_STORE_QUERY_FAILED`
- `JWT_KEY_STORE_ACCESS_DENIED`
- `JWT_KEY_METADATA_MISMATCH`
- `JWT_ALGORITHM_KEY_TYPE_MISMATCH`
- `JWKS_REFRESH_RATE_LIMITED`

External responses should use generic messages such as invalid token or authentication temporarily unavailable, depending on the actual error. Never reveal file paths, SQL queries, table names, key resource names, internal issuers, or file access results.

Logs should include request ID, normalized issuer profile ID, reason code, internal key-set reference, and dependency status. If raw `kid` must be logged for investigation, bound its length, escape control characters, restrict log access, and avoid using it as a high-cardinality metric label. Never log JWTs or secrets.

## 19. Security Testing for `kid`

Tests must confirm the resolver never accesses out-of-scope resources and never picks the wrong key.

| Test case | Expected outcome |
| --- | --- |
| Normal `kid` with exactly one compatible key | Selects the right key in the issuer key set. |
| `kid` containing `../`, `..\\`, or an absolute path | Does not access the filesystem via that value; token rejected if no matching key exists. |
| `kid` containing quotes/operators/query syntax | Passed as a bound parameter or rejected by format policy; does not alter query structure. |
| `kid` containing Unicode or unusual separators | Compared under consistent policy; no collision-inducing normalization. |
| Very long `kid` or containing control characters | Bounded/rejected; no log injection or memory exhaustion. |
| Same `kid` appearing under two issuers | Lookup stays within the right issuer's key set; no global cache. |
| Multiple JWKs matching the same `kid` and metadata | Reject ambiguous key; do not pick the first element. |
| Non-existent `kid` | Rate-limited refresh of trusted JWKS, then reject. |
| Thousands of unknown `kid` values | No fetch storm, query storm, or unbounded cache cardinality. |
| Key rotation adds a new key with a new `kid` | Verifier refreshes and selects the new key for the right issuer. |
| Key material changes while `kid` is reused | Lifecycle policy violation detected; cache binding not silently swapped. |
| `alg` outside allowlist | Rejected before trying keys or falling back. |
| Incompatible `kty`, curve, `use`, or `key_ops` | Candidate rejected. |
| JWKS containing another issuer's key | Keys outside the issuer trust boundary are not selected. |
| Default key present on lookup failure | Test proves no fallback occurs. |

### 19.1. Side-Effect Verification

Beyond HTTP responses, inspect system evidence:

- Files outside the key directory are never opened or read.
- Database queries retain their exact structure and return only records in issuer scope.
- No outbound network requests target URLs controlled by `kid`.
- Cache entries for Issuer A cannot be used for Issuer B.
- Unknown `kid` floods do not push fetches/DB queries past configured limits.
- Logs contain no JWTs, secrets, raw exceptions, or unescaped control characters.

Test in an isolated environment with mock fixtures; never use production secrets or files to test path traversal.

## 20. Incident Response When `kid` Manipulation Is Detected

If signs of exploitation appear:

1. Identify affected resolvers, endpoints, issuer profiles, and key stores.
2. Inspect filesystem logs, database audits, KMS access logs, and outbound network logs to determine which resources were accessed.
3. Determine whether attackers read private keys, secrets, configuration, or other data.
4. If key material or credentials were exposed, revoke/rotate within the affected scope and issue new key IDs.
5. Check whether tokens may have been verified using the wrong key or a fallback.
6. Purge corrupt cache entries and resynchronize trusted JWKS/key registries.
7. Block injection/path-based lookups in the resolver; deploy parameterized queries and fixed key mappings.
8. Add regression tests for the offending payloads and code paths.
9. Review logs, backups, and tickets for exposed read data or secrets.

If malicious `kid` strings are detected but the resolver performed no out-of-scope access and properly rejected the tokens, it may represent probing. Continue monitoring request frequency, sources, and related errors to confirm no exploitation succeeded.

## 21. Anti-Patterns to Avoid

| Anti-pattern | Risk | Mitigation |
| --- | --- | --- |
| Using `kid` as a filename/path | Path traversal and reading files outside the key directory. | Fixed ID-to-reference registry. |
| Concatenating `kid` into SQL/LDAP/NoSQL queries | Injection and out-of-scope record access. | Parameterized queries and safe query builder APIs. |
| Global lookup solely by `kid` | Picking the wrong key across issuers/tenants. | Composite lookup scoped by trust context. |
| Picking the first key matching `kid` | Ambiguous key selection and reliance on JWKS order. | Accept only if exactly one compatible candidate exists. |
| Falling back to a default key when not found | Defeats key IDs and risks verifying with the wrong key. | Reject after a single rate-limited refresh of trusted JWKS. |
| Inconsistent normalization/truncation of `kid` | Collisions between distinct IDs. | Profile-consistent exact matching; bound length prior to lookup. |
| Caching solely by `kid` | Cache poisoning or cross-issuer collisions. | Namespace caches by environment/issuer/key set. |
| Reusing `kid` for new key material | Caches and old tokens may point to the wrong key. | Assign a new ID to every new piece of key material. |
| Trusting `alg` declared by the token | Algorithm/key confusion. | Allowlist from issuer/token profile and verify key type. |
| Fetching JWKS from a token-supplied URL | SSRF and trust-source substitution. | Use JWKS URIs from trusted configuration. |
| Logging unbounded raw `kid` | Log injection, log flooding, and high cardinality. | Sanitize, truncate, normalize, and control logging. |

## 22. Key Resolver Design Checklist

**Input and lookup**

- [ ] JWT headers are treated as untrusted before signature verification.
- [ ] `kid` is solely a size-bounded scalar string.
- [ ] `kid` is never used as an arbitrary path, URL, query fragment, or resource name.
- [ ] File stores use fixed mappings; databases use parameterized queries.
- [ ] Lookups always stay within the issuer/profile/tenant trust boundary.
- [ ] `kid` comparisons are exact, without collision-inducing truncation or normalization.

**Key selection**

- [ ] Algorithms belong to an allowlist from a trusted profile.
- [ ] `kty`, curve, `alg`, `use`, `key_ops`, and key strength are validated.
- [ ] Exactly one compatible candidate is accepted.
- [ ] Duplicate/ambiguous keys are rejected.
- [ ] Unknown `kid` triggers only a rate-limited refresh of trusted JWKS.
- [ ] No default-key, first-key, or cross-issuer fallbacks exist.

**Caching and rotation**

- [ ] Cache keys include environment, issuer profile, key set, and `kid`.
- [ ] New key material receives a new `kid`.
- [ ] Negative caching has bounded TTL and cardinality.
- [ ] JWKS refreshes enforce cooldown, single-flight, and timeouts.

**Observability and testing**

- [ ] Logs use reason codes without letting raw input cause log injection.
- [ ] JWTs and secrets are never logged.
- [ ] Tests cover path traversal, query injection, collisions, and ambiguous keys.
- [ ] Tests cover unknown-`kid` floods, cache isolation, and key rotation.
- [ ] Audits cover key store access and trust configuration changes.

## 23. Reference Standards

- [RFC 7517 — JSON Web Key (JWK)](https://www.rfc-editor.org/rfc/rfc7517): `kid` and using it to select keys in a JWK Set.
- [RFC 7515 — JSON Web Signature (JWS)](https://www.rfc-editor.org/rfc/rfc7515): JOSE header parameters and signature verification.
- [RFC 7519 — JSON Web Token (JWT)](https://www.rfc-editor.org/rfc/rfc7519): JWT structure and registered claims.
- [RFC 8725 — JSON Web Token Best Current Practices](https://www.rfc-editor.org/rfc/rfc8725): algorithm checking, issuer/audience validation, and secure JWT verification practices.
- [RFC 7638 — JSON Web Key (JWK) Thumbprint](https://www.rfc-editor.org/rfc/rfc7638): identifying public keys via thumbprints when required by a profile.
- [OWASP Path Traversal](https://owasp.org/www-community/attacks/Path_Traversal): risks of accessing files outside the intended directory.
- [OWASP SQL Injection Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/SQL_Injection_Prevention_Cheat_Sheet.html): parameterized queries and preventing SQL injection.
- [OWASP Input Validation Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Input_Validation_Cheat_Sheet.html): bounding and validating input data.

**Remember:** `kid` helps locate a key within an already trusted key set; it must never dictate file paths, queries, URLs, or issuers. Perform exact lookups within the configured trust context, bind to algorithm and JWK metadata, reject missing or ambiguous keys, and bound refreshes/caches to prevent injection, key confusion, and denial of service.
