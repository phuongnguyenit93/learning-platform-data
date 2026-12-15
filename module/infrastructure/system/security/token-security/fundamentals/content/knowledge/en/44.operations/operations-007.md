# Ensuring Key Endpoint (JWKS) Availability

## 1. Role of the Key Endpoint in a Token System

In OAuth 2.0/OIDC, an Authorization Server can issue JWT access tokens signed with a private key. Resource Servers need the corresponding public key to verify the signature before trusting claims such as `iss`, `aud`, `exp`, and `scope`. Public keys are commonly published via a **JSON Web Key Set (JWKS)** at an HTTPS endpoint referenced by the Authorization Server or OpenID Provider metadata through the `jwks_uri` attribute.

**Key Endpoint Availability** is the ability of key-consuming systems to reach and retrieve a trusted, correctly versioned set of public keys within operational latency targets. If the endpoint is unavailable, Resource Servers may fail to fetch new keys, fail to verify new tokens after rotation, or fail to start up when caches are cold. If the endpoint returns malformed or stale data, valid tokens may be rejected or revoked keys may continue to be trusted.

The Key Endpoint serves public keys—it is neither a token-issuing endpoint nor an introspection endpoint. Distinguish them carefully:

| Endpoint | Purpose | Impact When Unavailable |
| --- | --- | --- |
| Authorization Server metadata / OIDC discovery | Publishes issuer, endpoints, and `jwks_uri` | New consumers or consumers refreshing metadata may be unable to locate the key endpoint. |
| JWKS (`jwks_uri`) | Provides public keys for signature verification | Tokens carrying uncached `kid` values may fail verification; rotation can be disrupted. |
| Token endpoint | Authenticates clients/grants and issues tokens | Clients cannot obtain new tokens. |
| Introspection endpoint | Returns state and attributes of opaque or online-checked tokens | Resource Servers cannot verify token state via introspection. |

This lesson focuses on operating the public-key publishing endpoint in the security token lifecycle: HA design, caching, HTTP semantics, rollout during key rotation, failure handling, monitoring, and testing. The same principles apply to equivalent custom key endpoints, provided trust sources and formats are explicitly defined.

## 2. Basic Contract of a JWKS Endpoint

A JWKS is a JSON object with a `keys` property containing an array of JWKs. Each JWK describes a key; for signature verification, the endpoint typically publishes only public parameters.

Condensed response example:

```http
HTTP/1.1 200 OK
Content-Type: application/jwk-set+json
Cache-Control: public, max-age=300, must-revalidate
ETag: "jwks-version-42"

{
  "keys": [
    {
      "kty": "RSA",
      "use": "sig",
      "alg": "RS256",
      "kid": "issuer-signing-2026-03",
      "n": "<public-modulus-base64url>",
      "e": "AQAB"
    }
  ]
}
```

This is an illustrative example. Actual headers and cache directives must follow deployment policy; `application/jwk-set+json` is the registered media type for JWK Sets. Never include private key material such as RSA `d`, `p`, `q`, or equivalent secret components in a public JWKS.

Consumers must fetch JWKS from a configured `jwks_uri` or metadata bound to a trusted issuer. Never trust arbitrary `jku`/`x5u` URLs inside a JWT header to download keys. Even after retrieving a key, the verifier must check the signature, algorithm allowlist, issuer, audience, validity window, and token profile.

### Properties to Align On

- **Issuer identity:** a JWKS URI must bind to a defined issuer. Do not share one key set across distinct issuers unless policy explicitly allows it.
- **Key identifier:** each signing key carries a `kid` so consumers select the matching key. `kid` is not secret and does not prove origin by itself.
- **Key usage/algorithm:** `use`, `key_ops`, `alg`, and `kty` must match actual usage. Consumers must never bypass algorithm allowlists.
- **TLS and HTTP:** the endpoint uses HTTPS with a valid certificate, and responses provide proper content type, cache headers, and status codes.
- **Versioning:** key set changes must be detectable, e.g., via `ETag` or `Last-Modified`, so consumers can revalidate.
- **Backward compatibility:** during planned rotation, the key set normally publishes both old and new keys throughout the overlap period.

## 3. SLIs and SLOs for the Key Endpoint

Do not evaluate availability solely by whether a health check gets HTTP 200. An endpoint can return 200 while serving invalid JSON, omitting an actively signing key, returning stale data, or exhibiting excessive latency.

Useful service indicators:

| SLI | How Measured | Meaning |
| --- | --- | --- |
| Request availability | Fraction of valid JWKS requests returning a successful, parseable response | Ability to serve the key set to consumers. |
| Latency | p50/p95/p99 duration of GET/conditional GET | Speed of fetching or revalidating the key set. |
| Freshness / propagation | Time from publishing a new key until regions/consumers observe it | Readiness to support timely key rotations. |
| Content validity | Fraction of responses with valid JSON/JWKS and accurate key metadata | Data correctness, not just HTTP uptime. |
| Consumer verification success | Fraction of valid tokens successfully verified by verifiers | Real API impact, including caching and key selection. |
| Unknown `kid` rate | Rate at which verifiers encounter an unrecognized key ID | Can indicate incomplete rotation convergence, misconfiguration, or forged tokens. |

Example operational targets (tune to your system):

- JWKS endpoint request availability at 99.9% monthly.
- p95 latency under 300 ms across primary serving regions.
- New keys propagated to managed verifiers within at most 5 minutes before the signer switches to them.
- Post-publish, all critical consumers verify test tokens signed by the new key prior to cutover.

These figures are illustrative SLO examples, not mandatory requirements from OAuth/OIDC or RFCs. For third-party consumers, propagation cannot be guaranteed without agreements or telemetry from their side; define measurement boundaries and confirmation mechanisms separately.

## 4. High-Availability Architecture

JWKS is public data and typically experiences far higher read volume than write frequency. It can be served across multiple instances, regions, or CDNs, provided data remains consistent and delivery paths preserve TLS/issuer integrity.

```mermaid
flowchart TD
    KMS[KMS / HSM and key registry] --> P[JWKS publisher]
    P --> O[Origin JWKS service]
    O --> R1[Region A replicas]
    O --> R2[Region B replicas]
    R1 --> CDN[CDN / edge cache if appropriate]
    R2 --> CDN
    CDN --> C1[Resource Server group A]
    CDN --> C2[API Gateway / Resource Server group B]
    O --> M[Monitoring and audit]
    R1 --> M
    R2 --> M
```

Design principles:

1. **Eliminate single-instance SPOFs:** run multiple stateless replicas or serve the key set from an HA data source.
2. **Decouple signer from public key delivery:** Resource Servers only need public keys; KMS/HSM signing outages must not automatically take down already-published JWKS public keys.
3. **Controlled data distribution:** use a versioned, validated, and audited registry or publishing pipeline; avoid each instance independently generating divergent JWKS output.
4. **Keep issuer/JWKS URIs stable:** changing hostnames, DNS, certificates, or paths impacts many consumers; require a migration plan if changes are unavoidable.
5. **Use CDNs/proxies appropriately:** reduces load and improves multi-region reach, but requires purge/invalidation or appropriate TTLs during rotations or emergency revocations.
6. **Provision capacity and rate limits:** defend against bursts, scraping, or `kid`-triggered refresh storms without dropping legitimate verifier traffic.
7. **Maintain trusted fallback data:** consumers may use cached keys within freshness policy limits during transient endpoint errors; never use unverified keys or unmanaged alternate sources.

Do not rely solely on a CDN without a way to confirm caches hold the new version. Likewise, never cache responses indefinitely just to boost availability; stale key sets break rotations and revocations.

## 5. HTTP Caching, ETag, and Freshness

Because JWKS changes infrequently, HTTP caching lowers origin load and reduces consumer runtime coupling to the origin. However, cache policies must balance availability, new-key rollout speed, and old-key revocation speed.

Example response with a 300-second cache TTL:

```http
Cache-Control: public, max-age=300, must-revalidate
ETag: "jwks-version-42"
```

After TTL expiration, a consumer can issue a conditional request:

```http
GET /.well-known/jwks.json HTTP/1.1
Host: auth.example.test
If-None-Match: "jwks-version-42"
```

If content has not changed, the server can return `304 Not Modified`; the consumer continues using the cached representation and refreshes freshness per HTTP semantics. If the key set changed, the server returns `200 OK` with updated content and a new ETag.

Operational notes:

- Choose `max-age` based on rotation/revocation SLOs and origin capacity; overly long TTLs delay new keys, while overly short TTLs raise load and network sensitivity.
- ETags must change whenever the JWKS representation changes. Never reuse an old ETag for a new key set.
- Inspect caching across CDN, reverse proxy, service mesh, and verifier libraries; each layer may enforce separate TTLs.
- For emergency key revocation, normal TTLs may be too long. Provide purge/invalidation, proactive refresh, or verifier updates per the incident plan.
- Never configure unbounded `stale-if-error` or infinite stale serving. Cap maximum stale data age and define failure behavior beyond that limit.
- Do not assume every JWT library honors all HTTP caching headers identically; verify via integration tests with your actual library versions.

## 6. Resource Server Behavior When the Key Endpoint Fails

Resource Servers should cache verified public keys to continue handling known tokens during transient JWKS outages. When encountering a new `kid`, however, the verifier must fetch the updated key set in a bounded manner.

| Situation | Recommended Behavior |
| --- | --- |
| JWKS endpoint healthy, key already cached | Verify with cached public key within freshness policy limits. |
| Endpoint transiently failing, token uses cached key within bounds | Continue verifying with cached key per approved availability/risk policy. |
| Token has unknown new `kid`, endpoint healthy | Perform bounded JWKS refresh, locate key, retry verification; reject if absent. |
| Token has unknown new `kid`, endpoint times out/5xx | Cannot verify signature; return appropriate error and retry with bounded backoff. Never trust unverified tokens. |
| JWKS returns malformed JSON or invalid key metadata | Do not overwrite cache with bad data; keep last-known-good within policy bounds and alert. |
| JWKS returns valid key set unexpectedly missing active key | Flag anomaly, do not pick another key arbitrarily; inspect rollout/publisher. |
| Repeated random `kid` values triggering refreshes | Coalesce refreshes, rate-limit per issuer, and apply cooldown; reject unverified tokens. |
| Cache exceeds maximum allowed age | Stop trusting stale keys indefinitely; transition to error per policy, especially during revocation incidents. |

This balances **fail closed** with fault tolerance. Fail closed means never accepting a token whose signature cannot be verified. Using a trusted cached public key within a bounded window still verifies the signature; accepting an unverified JWT because the JWKS endpoint is down is failing open and unsafe.

## 7. Unknown `kid` and Preventing Refresh Storms

When a verifier receives a JWT with an uncached `kid`, it may refresh JWKS once to fetch a newly rotated key. However, attackers can craft bogus JWTs with random `kid` values to force Resource Servers to hammer the JWKS endpoint continuously.

Protections:

- Coalesce concurrent refresh requests per issuer: multiple simultaneous unknown-`kid` requests trigger only a single fetch.
- Rate-limit refresh frequency and enforce a cooldown when a prior fetch recently failed or did not contain the key.
- Configure timeouts, bounded backoff retries, and attempt caps; never retry repeatedly per API request.
- Cache negative "unknown key" outcomes for a short, controlled period to dampen repeated fetches while still allowing newly published keys to appear after TTL/refresh.
- Cap maximum key count and JWKS response payload size; reject oversized or structurally anomalous JSON.
- Never use raw client-supplied `kid` values as unbounded metric labels; normalize to `known`/`unknown` or error categories.
- Never skip signature verification or fall back to the first key in JWKS when `kid` is missing.

Illustrative pseudocode:

```java
VerificationKey resolveKey(String issuer, String kid) {
    validateTrustedIssuer(issuer);

    VerificationKey cached = keyCache.find(issuer, kid);
    if (cached != null && cached.isWithinFreshnessPolicy()) {
        return cached;
    }

    // Refresh with coalescing, timeout, rate limiting, and per-issuer cooldown.
    JwksResult result = jwksRefresher.refreshOncePerIssuer(issuer);
    if (!result.isValid()) {
        throw new KeyResolutionUnavailableException();
    }

    VerificationKey refreshed = result.findKey(kid);
    if (refreshed == null) {
        throw new UnknownSigningKeyException();
    }
    return refreshed;
}
```

This is pseudocode; real implementations must also validate `kty`, `use`, `key_ops`, `alg`, key size, and issuer policy. Never return a public key solely because `kid` matches if key metadata is incompatible with allowed algorithms.

## 8. Coordinating Availability with Key Rotation

A Key Endpoint can be 100% healthy while rotation still breaks if consumers have not received the new key before the Authorization Server begins signing with it. Planned rotation must follow this sequence:

1. Generate the new key pair in KMS/HSM and verify metadata.
2. Publish the new public key in JWKS while keeping the old public key.
3. Wait for TTL/cache propagation or proactively refresh critical consumers.
4. Verify a test token signed by the new key at representative Resource Servers.
5. Switch the signer to the new key.
6. Retain the old key until the final token signed by it expires plus clock skew and cache/consumer margins.
7. Remove the old key and confirm all verifiers have updated.

```mermaid
sequenceDiagram
    participant K as KMS/HSM
    participant AS as Authorization Server
    participant JWKS as JWKS Endpoint/CDN
    participant RS as Resource Server
    K->>AS: Create/authorize signing key K2
    AS->>JWKS: Publish K1 + K2
    JWKS-->>RS: K2 appears after refresh/cache expiry
    RS-->>AS: Confirm verifiers hold K2 (via telemetry/canary)
    AS->>AS: Switch signer to K2
    AS-->>RS: New tokens carry kid=K2
    RS->>JWKS: Use cached K2 or refresh as needed
    Note over AS,RS: Retain K1 to verify unexpired old tokens
    AS->>JWKS: Remove K1 after overlap period
```

Do not apply a single default TTL across every system. Overlap duration must cover the maximum token TTL signed by the old key, clock skew, rollout delay, CDN/caches, and third-party consumers. Emergency revocation may require removing the old key and forcing immediate refreshes, accepting rejection of old tokens.

## 9. Health Checks and Endpoint Diagnostics

Health checks should inspect both serving availability and payload validity—not merely process liveness.

| Check | Question to Answer |
| --- | --- |
| Liveness | Is the JWKS service running and handling requests? |
| Readiness | Does the instance have a valid, synchronized key set ready to serve? |
| HTTPS/TLS | Is the certificate unexpired, chain complete, hostname valid, and TLS configuration compliant? |
| HTTP response | Are status, content type, cache headers, ETag, and response size valid? |
| JSON/JWK validation | Is `keys` a valid array; does each JWK have appropriate `kty`, `kid`, usage/algorithm? |
| Key inventory | Does every actively signing key have its public counterpart published? |
| Multi-region | Do regions/CDNs serve the same key set version within expected latency? |
| Consumer check | Can Resource Servers verify canary tokens with both new and old keys as planned? |

Internal health endpoints may report aggregate status and key set version/ETag; avoid exposing private metadata or sensitive key operations. If an endpoint is internet-reachable, limit detailed health output to avoid leaking topology.

When diagnosing failures, check in order: DNS and TLS; network/CDN/proxy; origin health; status code and response body; ETag/cache headers; key publish timestamp; token `kid`; verifier cache; and signature validation telemetry. Compare the same issuer across regions to separate origin faults from propagation delays.

## 10. Metrics, Logs, and Alerts

Metric names below are illustrative; align with your observability stack:

| Metric | Type | Purpose |
| --- | --- | --- |
| `jwks_http_requests_total` | Counter | Total JWKS requests by status class and region. |
| `jwks_http_request_duration_seconds` | Histogram | JWKS serving latency. |
| `jwks_response_validation_failures_total` | Counter | Invalid JSON/JWK responses or broken key inventory. |
| `jwks_cache_age_seconds` | Gauge | Age of currently served/cached key set. |
| `jwks_keyset_version` | Gauge/info metric | Published version or generation, if supported by metrics backend. |
| `jwks_refresh_total` | Counter | Consumer or edge refreshes, labeled by outcome/trigger. |
| `jwt_unknown_kid_total` | Counter | Tokens with missing `kid`, labeled by known/unknown and issuer class. |
| `jwt_signature_validation_failures_total` | Counter | Signature validation failures at Resource Servers. |

Labels should use small bounded categories such as `region`, `status_class`, `issuer_class`, `outcome`, `trigger`, and `verifier_class`. Never use raw tokens, arbitrary raw `kid` values, subjects, tenant IDs, IPs, request IDs, or caller-supplied URLs as labels. Logs may include correlation IDs and normalized key aliases; never log private keys or raw JWTs.

Alerts should focus on:

- JWKS endpoint 5xx/timeout rates exceeding thresholds.
- Elevated p95 latency or readiness failures in a region.
- Key set versions failing to converge across regions within allowed limits.
- Rising `jwks_response_validation_failures_total`.
- Elevated unknown `kid` or signature validation failures post-rotation.
- Cache age exceeding max-stale policy.
- KMS/HSM failing to supply new keys or signer using a key absent from the approved inventory.

When an alert fires, dashboards should highlight issuer class, region, keyset version, rotation timestamp, and affected verifier groups. Avoid placing unbounded `kid` values or tokens in alert payloads.

## 11. Testing Availability and Failure Handling

Integration tests must verify JWKS origin, cache/CDN, and Resource Server behavior under both healthy and failure conditions.

| Scenario | Expected Result |
| --- | --- |
| Normal GET JWKS | HTTP 200, valid TLS, parseable JSON/JWK containing active public keys. |
| Conditional GET with unchanged ETag | HTTP 304 or proper revalidation behavior; consumer continues using valid cache. |
| Key set updated | ETag/version changes; consumers receive new key within propagation SLO. |
| Origin returns 500/timeout, verifier holds valid cached key | Tokens signed by cached key verify within freshness policy. |
| Origin failing, token carries uncached new `kid` | Rejected since unverifiable; bounded retry/backoff and telemetry emitted. |
| JWKS returns malformed JSON or lacks `keys` | Last-known-good cache not overwritten with bad response; error flagged. |
| JWK contains private parameter on public endpoint | Validation/security test fails; secret data never published. |
| Repeated unknown `kid` | Refreshes coalesced/rate-limited; no request storm. |
| Planned rotation K1 → K2 | K2 distributed before cutover; K1 keeps verifying old tokens during overlap. |
| Emergency removal of K1 | Consumers invalidated/refreshed per incident plan; K1 tokens rejected once revocation converges. |
| One region loses origin connectivity | Other regions continue serving; cache/HA behaves as designed and alert fires. |
| Expired TLS certificate / hostname mismatch | Consumer rejects connection; TLS verification never disabled as workaround. |

### Response Contract Testing

Pseudocode-style test example:

```java
@Test
void jwksEndpointPublishesOnlyValidPublicSigningKeys() {
    JwksResponse response = jwksClient.get(trustedJwksUri);

    assertEquals(200, response.status());
    assertNotNull(response.etag());
    assertTrue(response.cacheMaxAgeSeconds() > 0);
    assertFalse(response.keys().isEmpty());

    for (Jwk key : response.keys()) {
        assertNotNull(key.kid());
        assertEquals("sig", key.use());
        assertTrue(allowedAlgorithms.contains(key.alg()));
        assertTrue(key.isPublicOnly());
    }
}
```

This is pseudocode; the `isPublicOnly()` helper must validate per JWK type. A public RSA JWK has `n` and `e` without private `d`; an EC public key has `x`, `y`, and curve without private scalar `d`. Some fields may be omitted depending on key type/profile, so schema-aware assertions are better than forcing identical fields on all JWKs.

### Consumer Testing During Transient Endpoint Outages

```java
@Test
void verifierUsesTrustedCachedKeyDuringShortJwksOutage() {
    jwksStub.publish(keySetWith("key-1"));
    verifier.warmUp();

    jwksStub.returnServiceUnavailable();
    String token = signTestToken("key-1");

    assertTrue(verifier.verify(token).isValid());
}

@Test
void verifierRejectsUnknownKeyWhenJwksCannotBeFetched() {
    jwksStub.returnServiceUnavailable();
    String token = signTestToken("unknown-key");

    assertThrows(KeyResolutionUnavailableException.class,
        () -> verifier.verify(token));
}
```

Both tests should execute against the application's real verifier and cache policy. The first passes only when the key came from a trusted issuer, the token signature is valid, the cache has not exceeded max-stale, and policy permits cached keys during outages. The second proves the system never skips verification when a public key is unavailable.

## 12. Key Endpoint Incident Runbook

When Resource Servers report JWT verification failures, proceed in order:

1. Identify issuer, region, `jwks_uri` endpoint, failure onset time, and affected API scope.
2. Check DNS, TLS certificate, network connectivity, CDN/proxy, and origin HTTP status.
3. Fetch the JWKS response from a trusted source; verify JSON, ETag, key count, `kid`, and public-only parameters.
4. Compare the token's `kid` against published key sets and verifier caches; never paste raw JWTs into public tools.
5. Check the latest rotation: was the new key published before the signer switched; was the old key removed early; did ETag/TTL update?
6. If the endpoint outage is transient, restore origin/region or fallback routes; use cached keys only within approved max-stale policies.
7. If the key set is wrong or a key is compromised, trigger incident rotation/revocation; force cache refresh/invalidation within scope.
8. Re-verify with canary tokens, monitor unknown `kid`, signature failures, and consumer convergence before closing the incident.

Never resolve an outage by disabling signature verification, accepting `alg=none`, skipping issuer/audience checks, or loading keys from untrusted URLs. Those actions turn an availability outage into an authentication vulnerability.

## 13. Operational Checklist

- [ ] `jwks_uri` comes from trusted issuer metadata/configuration and uses HTTPS.
- [ ] JWKS contains only public keys; key metadata matches the algorithm allowlist.
- [ ] Origin has HA and multi-region delivery; signer/KMS is decoupled from serving already-published public keys.
- [ ] HTTP cache TTL, ETag, CDN, and max-stale policies are defined and tested.
- [ ] New keys are published and distributed before signer use; old keys are retained per overlap policy.
- [ ] Unknown `kid` triggers bounded, coalesced, rate-limited refreshes.
- [ ] During endpoint outages, verifiers use only previously trusted keys within allowed windows; unverified tokens are always rejected.
- [ ] SLIs/SLOs exist for availability, latency, content validity, and key propagation.
- [ ] Metrics/logs exclude tokens, private keys, subjects, and high-cardinality labels.
- [ ] Tests cover outages, invalid JWKS, TLS failures, regional failures, planned rotation, and emergency revocation.
- [ ] Runbooks define owners, escalation, rollback, and incident closure criteria.

**Key takeaway:** A Key Endpoint must deliver accurate, fresh, and trustworthy public keys to verifiers within committed operational bounds. HA and caching provide resilience, but caches require freshness limits; rotation requires publishing new keys ahead of cutover; and whenever signatures cannot be verified, Resource Servers must reject tokens.

## References

- IETF, **RFC 7517 — JSON Web Key (JWK)**: JWK and JWKS structure. <https://www.rfc-editor.org/rfc/rfc7517>
- IETF, **RFC 7515 — JSON Web Signature (JWS)**: JOSE header, signatures, and `kid` parameter. <https://www.rfc-editor.org/rfc/rfc7515>
- IETF, **RFC 8414 — OAuth 2.0 Authorization Server Metadata**: metadata and `jwks_uri` endpoint. <https://www.rfc-editor.org/rfc/rfc8414>
- IETF, **RFC 8725 — JSON Web Token Best Current Practices**: secure JWT verification practices. <https://www.rfc-editor.org/rfc/rfc8725>
- IETF, **RFC 9110 — HTTP Semantics**: status codes, validators, and conditional requests. <https://www.rfc-editor.org/rfc/rfc9110>
- IETF, **RFC 9111 — HTTP Caching**: cache semantics and freshness. <https://www.rfc-editor.org/rfc/rfc9111>
