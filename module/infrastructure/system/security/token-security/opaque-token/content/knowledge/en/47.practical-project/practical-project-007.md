# Adding Token Revocation

## 1. Project Problem

You are tasked with adding access token revocation capability to an OAuth 2.0 system that currently issues **opaque/reference access tokens**. Clients have logged in and are calling APIs normally. When a user logs out, an administrator invalidates a session, or a token leak is detected, the system must make Resource Servers (RS) stop accepting the token within an agreed time limit.

The existing system has:

- Authorization Server (AS) issuing opaque access tokens.
- Resource Server orders-api protecting the orders API.
- Clients sending tokens via Authorization: Bearer ...
- RS using RFC 7662 introspection to verify tokens.
- RS possibly caching positive introspection results to reduce latency and AS load.

Currently, the system does not have a complete revocation flow. A revoked token may still be accepted due to positive caching, replica lag, or a gateway/sidecar holding stale state.

**Task:** Design and implement an end-to-end revocation flow, from a revoke request at the AS to every RS instance rejecting new requests using that token. The exercise focuses on opaque tokens; JWTs are mentioned only to compare limitations and architectural choices.

## 2. Deliverables

When complete, the project must have:

1. A token state model and database schema.
2. A revocation endpoint or adapter using the existing AS's revocation endpoint.
3. An introspection response reflecting the revoked state.
4. An RS authentication path that rejects inactive tokens.
5. A cache policy with hard TTL and invalidation.
6. An event/reconciliation mechanism to update multiple pods/regions.
7. Defined refresh-token/grant semantics.
8. Metrics, logs, and dashboards to measure revoke propagation.
9. Unit, integration, multi-instance, and failure tests.
10. A rollout, rollback, and incident-handling runbook.

**Do not mark the project complete just because the revoke endpoint returns HTTP 200.** Completion evidence is that a new authentication request with the revoked token is rejected within the SLO across every in-scope instance.

## 3. Lab Scope and Assumptions

To keep the hands-on exercise self-contained, use this hypothetical topology:

```text
Authorization Server:
  issuer: https://auth.lab.example
  revoke endpoint: POST /oauth2/revoke
  introspection endpoint: POST /oauth2/introspect
  token state: relational database

Resource Server:
  service: orders-api
  audience: https://orders.lab.example
  API: GET /api/orders/{id}
  API: POST /api/orders/{id}/cancel
  replicas: 3

Client:
  client_id: orders-web
  grant: authorization_code + PKCE

Revocation objective:
  normal operation: new authentication rejected within 5 seconds
  high-risk cancel operation: authorization checked again before commit
```

These are illustrative values, not OAuth standards. If the real system uses Spring Authorization Server or an external Identity Provider, prefer the endpoints and token stores supported by the provider; do not build a new Authorization Server just for the exercise.

## 4. Target Architecture

```mermaid
flowchart LR
    C[Client] -->|Bearer token| RS[orders-api]
    C -->|Revoke request| AS[Authorization Server]
    RS -->|RFC 7662 introspection| AS
    AS --> DB[(Token / Grant Store)]
    AS --> OB[Transactional Outbox]
    OB --> MQ[Revocation Event Bus]
    MQ --> R1[RS pod 1]
    MQ --> R2[RS pod 2]
    MQ --> R3[RS pod 3]
    R1 --> K1[Local cache]
    R2 --> K2[Local cache]
    R3 --> K3[Local cache]
```

The AS is the authoritative source of state. The RS queries the AS on cache misses; revoke events speed up invalidation. Events do not replace the introspection contract, nor may an event bus failure turn into indefinite token acceptance.

## 5. Distinguishing Four Operations

| Operation | Purpose | Required Evidence |
| --- | --- | --- |
| Client logout | Clear local session/credentials and request server revocation | Client stops sending the token; AS receives the revoke request |
| Token revocation | Revoke a single access token | That token is no longer active |
| Grant/session revocation | Revoke an authorization grant or session | Tokens within the grant/session scope are invalidated per policy |
| Client/account disable | Prevent a Client or user from continuing to receive/use tokens | New issuance and authorization are blocked per scope |

Do not collapse these operations into a single logged_out boolean. A user can have multiple devices, grants, and tokens; revoking one token does not necessarily have to log out every device.

## 6. Defining Acceptance Criteria Before Coding

| ID | Acceptance Criterion | Evidence |
| --- | --- | --- |
| AC01 | AS persists token state and revoke status | Repository/database test |
| AC02 | Valid revoke request updates state idempotently | Endpoint integration test |
| AC03 | Revoke request does not disclose whether the token exists | Response contract test |
| AC04 | Introspection returns active=false for revoked tokens | AS contract test |
| AC05 | RS rejects inactive tokens | Bearer filter integration test |
| AC06 | Positive cache never exceeds hard TTL or token expiry | Fake-clock test |
| AC07 | Revoke event invalidates all RS instances within 5 seconds | Multi-pod probe |
| AC08 | Duplicate/out-of-order events do not resurrect tokens | Event consumer test |
| AC09 | AS timeout does not create a new principal | Failure injection test |
| AC10 | Independent tokens are unaffected | Isolation regression test |
| AC11 | Refresh token/grant family has defined behavior | Token endpoint test |
| AC12 | No raw tokens in logs/metrics/events | Security scan |
| AC13 | High-risk transactions have a commit-time authorization guard | Integration test |
| AC14 | Rollback and incident runbooks are documented | Operational review |

## 7. Designing Token State

Minimum token state needed:

- Token reference/hash.
- Internal token identifier.
- Issuer and token type.
- Client that requested the token.
- Subject if present.
- Grant/session identifier.
- Audience/resource.
- Scope.
- Issued and expiration timestamps.
- Revocation timestamp (if any).
- Version for handling event ordering.

Do not store raw access tokens in plaintext in the database unless strictly necessary. Tokens are bearer credentials; anyone who obtains one can use it. Generate high-entropy tokens, return plaintext to the Client only upon issuance, and store a keyed digest for lookup.

## 8. Reference Database Schema

Example token state table for the lab:

```sql
CREATE TABLE oauth_access_token (
    token_id          UUID PRIMARY KEY,
    token_hash        CHAR(64) NOT NULL UNIQUE,
    issuer            VARCHAR(300) NOT NULL,
    client_id         VARCHAR(200) NOT NULL,
    subject_id        VARCHAR(300),
    grant_id          UUID,
    audience          TEXT NOT NULL,
    scope             TEXT NOT NULL,
    issued_at         TIMESTAMPTZ NOT NULL,
    expires_at        TIMESTAMPTZ NOT NULL,
    revoked_at        TIMESTAMPTZ,
    state_version     BIGINT NOT NULL DEFAULT 1,
    created_at        TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX idx_access_token_grant
    ON oauth_access_token(grant_id);

CREATE INDEX idx_access_token_expiry
    ON oauth_access_token(expires_at);
```

This is an illustrative schema for PostgreSQL. grant_id needs an index if revoking by grant; you may need an additional grant/session table and foreign key. Using revoked_at IS NULL as the active state is only part of the condition: the token must also be unexpired and the grant/client/account must still be permitted.

**Do not create an index on raw tokens.** Look up by token_hash or keyed digest; restrict table read permissions and encrypt backups per policy.

## 9. Generating Tokens and Storing Digests

Opaque tokens should be generated with a CSPRNG with sufficient entropy. Lab example:

```java
import java.security.SecureRandom;
import java.util.Base64;

final class OpaqueTokenGenerator {
  private final SecureRandom random = new SecureRandom();

  String generate() {
    byte[] bytes = new byte[32]; // 256 bits
    random.nextBytes(bytes);
    return Base64.getUrlEncoder()
        .withoutPadding()
        .encodeToString(bytes);
  }
}
```

When storing, use HMAC-SHA-256 with a separately managed secret pepper:

```java
import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;
import java.nio.charset.StandardCharsets;
import java.util.HexFormat;

final class TokenDigester {
  private final byte[] pepper;

  TokenDigester(byte[] pepper) {
    this.pepper = pepper.clone();
  }

  String digest(String rawToken) {
    try {
      Mac mac = Mac.getInstance("HmacSHA256");
      mac.init(new SecretKeySpec(pepper, "HmacSHA256"));
      byte[] result = mac.doFinal(
          rawToken.getBytes(StandardCharsets.US_ASCII));
      return HexFormat.of().formatHex(result);
    } catch (Exception ex) {
      throw new IllegalStateException("Cannot digest token", ex);
    }
  }
}
```

This is lab code. In production, use an appropriate binary column, manage the pepper via a secret manager/KMS, support planned rotation, and do not put digests into metric labels. An HMAC digest is still a linkable token reference; apply access control and retention policies.

## 10. Token Active Is a Computation, Not a Single Column

Conceptual condition:

```text
active(token, now) =
    token exists
    AND token.revoked_at IS NULL
    AND token.expires_at > now
    AND grant is active
    AND client is allowed
    AND account/policy checks pass when required
```

Not every system stores all state in the same table. Grant/account/client checks may live in separate services or state stores; in that case, define the consistency and availability of each dependency.

**Unknown, expired, and revoked tokens are all inactive.** Do not return sensitive metadata that lets a Client distinguish a revoked token from a token that never existed.

## 11. Building the Revocation Service

The service needs to receive the raw token from an endpoint that has authenticated the Client, compute the digest, locate the token record, and update the revoke state within a transaction.

Pseudocode:

```text
revoke(rawToken, authenticatedClient):
    digest = tokenDigester.digest(rawToken)

    begin transaction
      record = tokenRepository.findByHashForUpdate(digest)

      if record exists and record.client_id == authenticatedClient.id:
          if record.revoked_at is null:
              record.revoked_at = now()
              record.state_version += 1
              tokenRepository.save(record)
              outbox.append(TokenRevoked(record.token_id,
                                         record.state_version))
    commit transaction

    return success response
```

This is pseudocode. Checking which Client a token belongs to must follow the AS contract and grant model. If the token does not exist or does not belong to the Client, the public response must still reveal no difference. Do not allow one Client to revoke another Client's token simply by knowing the token string.

## 12. RFC 7009 Revocation Endpoint

The OAuth Token Revocation endpoint receives tokens via a form-urlencoded request:

```http
POST /oauth2/revoke HTTP/1.1
Host: auth.lab.example
Content-Type: application/x-www-form-urlencoded
Authorization: Basic <client-credentials>

token=<url-encoded-token>&token_type_hint=access_token
```

Implementation requirements:

- Authenticate the Client according to Client type and AS policy.
- Revoke only tokens within the scope the Client is permitted to manage.
- Support token_type_hint as a hint, not as proof.
- Handle non-existent/already-revoked tokens idempotently.
- Do not return detailed reasons that expose token state.
- Commit state before reporting success per contract.
- Include rate limiting and audit events containing no raw tokens.

In production, if using Spring Authorization Server, prefer the framework's built-in token revocation endpoint and OAuth2AuthorizationService/token persistence. Do not hand-roll a protocol endpoint if the framework already provides one that satisfies your policy.

## 13. HTTP Response Semantics

RFC 7009 uses a success response to avoid letting the Client know whether the token exists. For example:

```http
HTTP/1.1 200 OK
Cache-Control: no-store
Pragma: no-cache
```

This response **does not prove** that the RS received the invalidation, that caches were cleared, or that every in-flight request was canceled. It reflects processing by the revocation endpoint.

If Client authentication is invalid or the endpoint request is malformed, the AS handles it per the protocol/error contract. Do not write raw tokens into response bodies or logs to aid debugging.

## 14. Revoke One Token or the Entire Grant?

Choose the right scope:

| Scope | Example | Impact |
| --- | --- | --- |
| Access token | Only token T1 is leaked | Other tokens under the same grant may remain active |
| Refresh token | Refresh credential is leaked | May entail revoking access tokens under the same grant |
| Grant/session | Logging out one device | All tokens bound to that grant/session are invalidated per policy |
| Client | Client credential compromise | May affect multiple grants |
| User/account | Account disabled | Grants/tokens belonging to the user are blocked per policy |

Per RFC 7009, when revoking a refresh token, the AS SHOULD invalidate access tokens based on the same authorization grant if the AS supports doing so; when revoking an access token, the AS MAY revoke the corresponding refresh token. Behavior must be documented in the contract and tested, especially with token rotation and multi-device sessions.

**Do not revoke all user sessions when you only want to revoke one device** if the grant/session model permits a smaller scope.

## 15. Revocation Must Be Idempotent and Race-Safe

Two revoke requests for the same token may arrive concurrently. Only one request needs to transition the state; the other still returns a contract-compatible response.

Illustrative SQL:

```sql
UPDATE oauth_access_token
SET revoked_at = COALESCE(revoked_at, now()),
    state_version = CASE
      WHEN revoked_at IS NULL THEN state_version + 1
      ELSE state_version
    END
WHERE token_hash = :token_hash
  AND client_id = :authenticated_client_id;
```

This is illustrative; verify RETURNING semantics, row counts, and transaction isolation per database. If grant state is stored separately, updating the grant and emitting events must be consistent.

Do not publish events before the database commits. If you publish first and the transaction rolls back, the RS could reject a still-active token. If you commit first and the process crashes before publishing, the RS could retain a stale cache. A transactional outbox closes this gap.

## 16. Transactional Outbox for Revoke Events

Within the same transaction:

1. Update revoked_at/version.
2. Insert the event into the outbox table.
3. Commit.

A worker reads the outbox and publishes events to the broker; after successful publication, it marks the event as sent. If the worker crashes, the event is retried.

Illustrative schema:

```sql
CREATE TABLE oauth_event_outbox (
    event_id       UUID PRIMARY KEY,
    event_type     VARCHAR(100) NOT NULL,
    aggregate_id   UUID NOT NULL,
    aggregate_ver  BIGINT NOT NULL,
    payload        JSONB NOT NULL,
    created_at     TIMESTAMPTZ NOT NULL DEFAULT now(),
    published_at   TIMESTAMPTZ
);

CREATE INDEX idx_outbox_unpublished
    ON oauth_event_outbox(created_at)
    WHERE published_at IS NULL;
```

Workers need safe event claiming across multiple instances, retry with backoff, dead-letter alerts, and retention cleanup. Consumers must be idempotent because delivery can be at-least-once.

## 17. Event Contract Without Raw Access Tokens

Example event:

```json
{
  "event_id": "b63e5b4e-5d8d-4f3b-a6b0-42bbf12c62c0",
  "type": "access_token_revoked",
  "issuer": "https://auth.lab.example",
  "token_ref": "opaque-internal-reference",
  "grant_ref": "grant-82",
  "state_version": 2,
  "occurred_at": "2026-12-05T05:00:00Z"
}
```

token_ref is an internal random identifier or protected reference, not a raw token. This is an internal event contract, not a mandatory message format of RFC 7009/7662. The event bus needs authentication, TLS, per-topic authorization, and appropriate retention.

If the RS needs to map token_ref to a local cache entry, the introspection response can provide an internal extension field. Do not treat that extension as a mandatory standard field of RFC 7662.

## 18. Introspection Must Reflect Revoke State

RFC 7662 request:

```http
POST /oauth2/introspect HTTP/1.1
Host: auth.lab.example
Content-Type: application/x-www-form-urlencoded
Authorization: Basic <resource-server-credentials>

token=<url-encoded-token>
```

When the token is active, the response may include:

```json
{
  "active": true,
  "iss": "https://auth.lab.example",
  "sub": "user-17",
  "client_id": "orders-web",
  "aud": ["https://orders.lab.example"],
  "scope": "orders.read orders.write",
  "iat": 1796446800,
  "exp": 1796447700,
  "token_ref": "opaque-internal-reference"
}
```

After revocation or expiry:

```json
{
  "active": false
}
```

token_ref is an internal extension in the example. Other metadata is returned only when the AS has it and is permitted to disclose it per policy. The introspection caller must be authenticated; do not allow end Clients to call the endpoint to inspect other users' tokens.

## 19. Reading Token State Consistently

A common bug: the primary has committed the revocation, but introspection reads from an out-of-sync replica. The AS can then return active=true even though the primary database already recorded it as revoked.

Options:

- Read from the primary for revocation-sensitive introspection.
- Use read-your-writes/strong consistency or version-aware reads.
- Replicate revoke state over a channel with measured and bounded lag.
- Put revoke markers into a state store with appropriate consistency.

If reading from a replica, measure replication lag and include it in the revocation SLO. **Do not add cache TTL and replica lag as two independent assumptions if they overlap; measure end-to-end to avoid miscalculation.**

## 20. Spring Security 6: Configuring the Opaque Resource Server

In the lab, orders-api uses Spring Security 6 and the introspection endpoint:

```yaml
spring:
  security:
    oauth2:
      resourceserver:
        opaquetoken:
          introspection-uri: https://auth.lab.example/oauth2/introspect
          client-id: orders-rs
          client-secret: secret-manager-injected-at-runtime
```

The secret is injected from a secret manager, not committed to the YAML repository. Production requires TLS verification, connect/read timeouts, connection pooling, credential rotation, and metrics.

Filter chain:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.annotation.web.configurers.AbstractHttpConfigurer;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
class OrdersResourceServerSecurity {
  @Bean
  SecurityFilterChain ordersApi(HttpSecurity http) throws Exception {
    return http
        .securityMatcher("/api/orders/**")
        .csrf(AbstractHttpConfigurer::disable)
        .sessionManagement(session -> session
            .sessionCreationPolicy(SessionCreationPolicy.STATELESS))
        .authorizeHttpRequests(auth -> auth
            .requestMatchers(HttpMethod.GET, "/api/orders/**")
                .hasAuthority("SCOPE_orders.read")
            .requestMatchers(HttpMethod.POST, "/api/orders/**")
                .hasAuthority("SCOPE_orders.write")
            .anyRequest().denyAll())
        .oauth2ResourceServer(oauth2 -> oauth2.opaqueToken(
            org.springframework.security.config.Customizer.withDefaults()))
        .build();
  }
}
```

This is a Servlet stateless Bearer API configuration not relying on browser cookies/sessions; if the API uses cookies, do not disable CSRF following this pattern. The chain matches only /api/orders/**; the application must have a fallback chain protecting other URLs.

When introspection returns active=false, Spring Resource Server must reject Bearer authentication. Never construct an Authentication from the token string when the AS fails or returns inactive.

## 21. Spring Authorization Server: Prefer the Supported Revocation Endpoint

If the lab uses Spring Authorization Server, check the version and configure the built-in revocation endpoint along with OAuth2AuthorizationService. Token persistence must support looking up authorizations/tokens and updating revoked state according to framework semantics.

Do not copy a custom controller into production just to have the /oauth2/revoke path. If you are forced to build an adapter:

- Ensure Client authentication per the OAuth Client policy.
- Parse form requests with the proper content type.
- Handle access tokens/refresh tokens and token type hints.
- Restrict tokens by Client/grant.
- Do not disclose token existence.
- Update state and outbox in the same transaction.
- Write protocol conformance tests.

The repository code in the following sections describes the **application service contract** for the lab; it does not replace a complete protocol implementation of Spring Authorization Server.

## 22. Application Service: Revoking Tokens by Client Ownership

Suggested interfaces:

```java
import java.time.Instant;
import java.util.Optional;
import java.util.UUID;

record AuthenticatedOAuthClient(String clientId) {}

record TokenRecord(
    UUID tokenId,
    String clientId,
    UUID grantId,
    Instant expiresAt,
    Instant revokedAt,
    long stateVersion) {}

interface AccessTokenRepository {
  Optional<TokenRecord> findByDigestForUpdate(String digest);
  void markRevoked(UUID tokenId, Instant revokedAt, long nextVersion);
}

interface RevocationOutbox {
  void appendTokenRevoked(UUID tokenId, UUID grantId, long stateVersion,
                          Instant occurredAt);
}
```

Service:

```java
final class AccessTokenRevocationService {
  private final TokenDigester digester;
  private final AccessTokenRepository tokens;
  private final RevocationOutbox outbox;
  private final TransactionRunner transactions;
  private final Clock clock;

  void revoke(String rawToken, AuthenticatedOAuthClient client) {
    String digest = digester.digest(rawToken);
    transactions.required(() -> {
      tokens.findByDigestForUpdate(digest).ifPresent(record -> {
        if (!record.clientId().equals(client.clientId())) {
          return;
        }
        if (record.revokedAt() == null) {
          Instant now = clock.instant();
          long nextVersion = record.stateVersion() + 1;
          tokens.markRevoked(record.tokenId(), now, nextVersion);
          outbox.appendTokenRevoked(
              record.tokenId(), record.grantId(), nextVersion, now);
        }
      });
    });
  }
}
```

TransactionRunner and the repositories are lab abstractions. The implementation must ensure markRevoked and appendTokenRevoked share the same database transaction. The controller returns a response per the RFC 7009 contract, never returning a boolean indicating whether the record exists.

## 23. Introspection Service: active false for Revoked Tokens

Service pseudocode:

```text
introspect(rawToken, authenticatedResourceServer):
    digest = tokenDigester.digest(rawToken)
    record = tokenRepository.findByDigest(digest)

    if record missing:
        return { active: false }

    if record.revoked_at is not null:
        return { active: false }

    if record.expires_at <= now:
        return { active: false }

    if grant/client/account policy is inactive:
        return { active: false }

    if resource server is not allowed to inspect this token:
        return inactive or reject caller according to AS policy

    return minimal active metadata for this resource
```

Return only the necessary claims. If the token is not intended for that resource/caller, do not disclose further information about subject, scope, or grant. Distinguish caller authentication failures from inactive tokens in internal logs/metrics; public responses still follow the protocol.

## 24. Positive Cache at the Resource Server

Caching can reduce introspection latency, but a positive entry is a point-in-time snapshot. Set:

```text
positive_ttl =
  min(configured_max_ttl,
      token_expiry - now,
      approved_revocation_staleness_budget)
```

For example, a 5-second SLO does not permit a 60-second positive cache TTL. Account for replica lag, event delivery, invalidation processing, and late-loader races as well. Measure revoke staleness end-to-end instead of looking only at TTL.

Do not use expire-after-access to extend positive state every time a token is used. Check the hard deadline and token expiry on every cache hit.

## 25. Cache Key and Token Reference

Do not cache by sub or client_id: the same subject can have multiple tokens with different audiences, scopes, expiries, and states.

In the lab:

- Cache lookup key: HMAC-SHA-256 of the raw token using an RS-specific secret.
- Cache value: minimal principal, token expiry, hard deadline, token_ref, state version.
- Invalidation event: token_ref + version; the consumer uses a reverse index to find the local cache key.
- Do not write raw tokens or HMAC secrets to logs/metrics.

If a custom token_ref is used in the introspection response, it is an internal AS–RS extension that requires versioning. Do not treat it as a mandatory standard field of RFC 7662.

## 26. Invalidation and Late-Loader Race

Race to handle:

```mermaid
sequenceDiagram
    participant L as Cache loader
    participant A as AS
    participant E as Event consumer
    L->>A: Introspect T1
    Note over A: active=true read before revoke
    A-->>L: Delayed active=true
    E->>L: Revoke T1, write tombstone
    E->>L: Invalidate positive entry
    L->>L: Old response completes
    L->>L: Attempt cache write
    Note over L: Reject write if generation is stale
```

Simply calling cache.invalidate(key) is insufficient if an in-flight loader can write the entry back after invalidation. Use generation/fencing or a tombstone with higher precedence than positive entries.

The consumer must:

- Process events idempotently.
- Compare state versions; older events must not overwrite newer versions.
- Write the tombstone before removing the positive entry.
- Prevent loaders with a stale generation from writing to the cache.
- Replay/reconcile after a broker outage.
- Emit consumer lag and dead-letter count metrics.

## 27. Multi-Pod and Multi-Region Propagation

Each pod has its own local cache. Invalidation must reach all pods that may receive requests:

```text
AS commit revoke
  -> transactional outbox
  -> broker publish
  -> consumer pod-1 -> tombstone/cache invalidate
  -> consumer pod-2 -> tombstone/cache invalidate
  -> consumer pod-3 -> tombstone/cache invalidate
  -> regional consumer / gateway / sidecar
```

In the lab, create an internal endpoint or test harness to verify each instance. Do not simply send one request through a load balancer, as it might always hit an already-updated pod.

If the event bus is unavailable, positive cache entries may only be used within the approved hard TTL; after the TTL, re-introspect or fail closed. Periodic reconciliation with the AS can be added, but reconciliation must not replace bounded freshness.

## 28. Refresh Tokens and Grant Families

When access token T1 is revoked, determine whether refresh token R1 is still permitted to issue new tokens.

If the goal is to log out a session/device:

1. Identify the corresponding grant/session.
2. Revoke the refresh token or token family per policy.
3. Invalidate associated access tokens.
4. Emit events for RSs needing invalidation.
5. Prevent replay of rotated refresh tokens.
6. Test that the refresh endpoint does not issue new tokens from a revoked grant.

Do not delete all of a user's grants when logging out only one device. Conversely, when a refresh token is compromised, revoking only the current access token may not be enough.

## 29. Client Logout Flow

The Client must stop new requests from using the old token, call the revoke endpoint per policy, and handle network errors:

```text
logout():
    stop issuing new API requests
    capture token/grant to revoke
    clear local access-token usage
    call AS revocation endpoint
    record server-side result without logging token
    clear local refresh/session state
    show completed or pending state according to product policy
```

If the revoke request fails due to the network, deleting the local token does not prove the token is inactive at the AS. For sensitive UX, show a pending state and retry safely; do not retry infinitely or log credentials.

## 30. High-Risk Operations: Rechecking at Commit Time

Revocation blocks new authentication after the propagation window. Requests already authenticated before revocation may still be in progress. For refund/cancel/admin operations, add a grant/account authorization version check at commit time.

```mermaid
sequenceDiagram
    participant C as Client
    participant R as orders-api
    participant A as Authorization state
    participant DB as Orders database
    C->>R: POST cancel with T1
    R->>A: Validate token/grant
    A-->>R: Active, authorized
    R->>DB: Begin transaction
    Note over A: T1 is revoked
    R->>A: Recheck grant version before commit
    A-->>R: Revoked / version changed
    R->>DB: Rollback transaction
    R-->>C: Reject operation
```

Not every API needs a second round-trip. Apply this only to high-risk operations with an appropriate consistency/latency budget. Explicitly state whether the revoke SLO applies only to new requests or also to already-started transactions.

## 31. Error Semantics

| Situation | Authentication Result | HTTP Behavior |
| --- | --- | --- |
| Token revoked | Inactive | 401 invalid_token |
| Token expired | Inactive | 401 invalid_token |
| Token unknown | Inactive | 401 invalid_token |
| Token active, missing scope | Authenticated but lacks permission | 403 insufficient_scope |
| Wrong audience | Not intended for RS | 401 invalid_token |
| AS timeout, cache miss | Cannot verify | Fail closed; map dependency error per API contract |
| Wrong AS caller credential | Infrastructure/RS configuration error | Internal alert; do not masquerade as inactive |
| Event consumer lag exceeds SLO | Revocation degraded | Alert/incident; do not report revoke enforcement complete |

Do not return stack traces, token state details, subject, or grant metadata to the Client. Distinguish invalid credentials from dependency failures in internal logs/metrics.

## 32. Observability and SLOs

Suggested metrics (names defined by the application):

```text
oauth_as_revocation_requests_total{client_profile, result}
oauth_as_revocation_commits_total{issuer_profile}
oauth_rs_introspection_requests_total{resource_server, outcome}
oauth_rs_introspection_latency_seconds{resource_server}
oauth_rs_revocation_events_total{resource_server, outcome}
oauth_rs_revocation_consumer_lag_seconds{resource_server, region}
oauth_rs_revocation_staleness_seconds{resource_server, region}
oauth_rs_new_accepts_after_revoke_total{resource_server, region}
oauth_rs_positive_cache_age_seconds{resource_server}
```

Do not attach raw tokens, subjects, emails, refresh tokens, or secrets to labels. Use bounded profile labels.

Definition:

```text
revocation_staleness =
  last successful NEW authentication at any in-scope RS
  - authoritative revoke commit time
```

Example SLO: p99 revoke staleness no more than 5 seconds under normal operation. Failure modes (AS outage, broker outage, region partition) require separate SLOs or risk acceptance.

## 33. What Should the Dashboard Include?

| Panel | Question |
| --- | --- |
| Revoke request/commit | How many revocations has the AS received and committed? |
| Introspection latency/error | Is the RS querying the AS successfully? |
| Positive cache age/hit ratio | How old is the oldest active snapshot? |
| Event publish/consumer lag | Which pods/regions have not received the revoke yet? |
| Tombstone/invalidation count | Which token references have been invalidated (aggregate) |
| Accepted-after-revoke probe | Are any RSs still accepting after revoke? |
| 401 vs 403 vs dependency error | Is the token invalid, lacking permission, or is the AS down? |
| Refresh failures | Can Clients obtain new tokens from valid grants? |
| Telemetry freshness | Does zero events mean the pipeline lost data? |

Do not conclude zero stale acceptance solely from a zero metric counter if the scrape pipeline is down or the series does not exist. Maintain a synthetic probe and a separate missing-telemetry alert.

## 34. Test Pyramid for the Project

| Layer | Content | Example |
| --- | --- | --- |
| Unit | Digest, active predicate, state transition, TTL | Token revoked => inactive |
| Repository | Transaction, row lock, outbox atomicity | DB rollback emits no event |
| AS integration | RFC 7009/7662 semantics | Revoke then introspect returns false |
| RS integration | Spring Bearer filter | Request with revoked token returns 401 |
| Event integration | Duplicate/order/replay | Tombstone version increments idempotently |
| Multi-instance | 3 pods/2 regions | All pods reject within 5 seconds |
| Failure/chaos | AS timeout, broker down, replica lag | Fail closed after hard TTL |
| Security | No raw token, client ownership, audience | Client A cannot revoke Client B's token |

Do not use @WithMockUser to replace Bearer filter tests when the goal is testing introspection/revocation. Tests must send the Authorization header through the real filter chain.

## 35. Unit Tests for State Transitions

Minimum cases:

```text
unknown token:
  revoke -> public success
  introspect -> active=false

active token:
  revoke -> revoked_at set, version increments
  introspect -> active=false

already revoked token:
  revoke again -> idempotent success
  version does not increment again

expired token:
  introspect -> active=false

token belongs to another client:
  revoke request -> no state disclosure
  token state remains unchanged
```

Test transactions: if the outbox insert fails, the revoke state must roll back or have an equivalent durable mechanism. Never leave state committed while events are lost without reconciliation.

## 36. Integration Tests with MockMvc

Test skeleton:

```java
@SpringBootTest
@AutoConfigureMockMvc
class OpaqueTokenRevocationFlowTest {
  @Autowired MockMvc mockMvc;
  @Autowired TestTokenFixture tokens;

  @Test
  void revokedTokenCannotAccessOrders() throws Exception {
    String token = tokens.issueActiveOrdersReadToken();

    mockMvc.perform(get("/api/orders/42")
            .header("Authorization", "Bearer " + token))
        .andExpect(status().isOk());

    tokens.revokeThroughAsEndpoint(token);
    tokens.awaitRevocationPropagation(token);

    mockMvc.perform(get("/api/orders/42")
            .header("Authorization", "Bearer " + token))
        .andExpect(status().isUnauthorized());
  }
}
```

TestTokenFixture is a lab fixture. Tests must call the real revoke endpoint of the AS test profile and pass through the real Resource Server filter. Do not mock Authentication directly, as that bypasses the token validation path.

Add tests where a token missing a scope returns 403; an independent token U still returns 200; and a revoked token never reaches the controller/business service.

## 37. Multi-Pod Testing

Scenario:

1. Issue active T1.
2. Send requests through each pod to warm local positive caches.
3. Revoke T1 at the AS and record the authoritative commit timestamp.
4. Publish the event to the broker.
5. Probe every pod, gateway, and region with T1.
6. Record the last successful authentication.
7. Calculate staleness and compare against the 5-second SLO.
8. Repeat while a consumer is restarted or the event bus is delayed.
9. Verify token U remains active.

A load balancer may route repeatedly to the same pod. Use a protected pod-targeted test endpoint or service discovery in the test environment to prove every instance.

## 38. Chaos Testing and Failure Injection

Test failures:

- AS introspection timeout/429/5xx.
- Read replica lag after revoke.
- Broker outage immediately after DB commit.
- Consumer restart and duplicate events.
- Out-of-order events.
- In-flight introspection response arriving after tombstone.
- One pod missing an event.
- Rolling deployment during revocation.
- Redis/Caffeine cache eviction.
- Region network partition.

Expectations:

- Do not grant a principal when unable to verify and no positive snapshot remains within budget.
- Positive cache never exceeds hard TTL/exp.
- Event replay/reconciliation brings every instance to the new state.
- Late loaders do not overwrite tombstones/versions.
- SLO breaches generate alerts and incidents; never hide them via metric aggregation.

## 39. Rollout, Rollback, and Runbook

### Rollout

1. Deploy schema/outbox and introspection semantics first.
2. Enable revoke for a test Client/cohort.
3. Enable the RS event consumer in shadow/observe mode.
4. Run multi-pod probes and confirm event propagation.
5. Enable invalidation enforcement for a small cohort.
6. Expand gradually once SLOs/metrics pass.
7. Notify Clients regarding logout/revoke behavior.

### Rollback

- Do not roll back by accepting all tokens.
- If the event bus fails, retain bounded cache TTL; fail closed after hard TTL.
- You may pause the revoke rollout for a cohort, but do not discard committed revoke states.
- Keep database state/outbox for replay; do not delete tombstones prematurely.
- Any exception must have an owner, scope, and expiry.

### Incident: Revoked Token Still Accepted

1. Identify the token reference and revoke commit time.
2. Probe all pods/regions/gateways.
3. Check replica lag, event lag, cache age, and late-loader races.
4. Record the last acceptance and determine the SLO breach.
5. Contain via tombstone/deny marker or revoke the grant per incident policy.
6. Check the refresh-token family if an attacker could obtain new tokens.
7. Re-run probes and preserve evidence.
8. Add regression tests and update the runbook.

## 40. Definition of Done and Key Takeaways

### Definition of Done

- [ ] Token state stores digest, expiry, grant/client/audience/scope, and revoke metadata.
- [ ] Revocation endpoint authenticates the Client and does not disclose token existence.
- [ ] Revoke operation is idempotent and state commits consistently.
- [ ] Transactional outbox guarantees events are not lost after commit.
- [ ] Introspection returns active=false for revoked/expired/unknown tokens.
- [ ] RS uses trusted introspection and rejects inactive tokens.
- [ ] Positive cache has a hard TTL, exp guard, and token-separated keys.
- [ ] Invalidation events have idempotency, version/fencing, and tombstones.
- [ ] All in-scope pods/regions/gateways reject tokens within the SLO.
- [ ] Refresh-token/grant/session semantics are tested.
- [ ] High-risk transactions have commit-time guards when required.
- [ ] AS/broker/replica failures are tested; fail-closed behavior is clear.
- [ ] Metrics/dashboards contain no raw tokens or PII.
- [ ] Rollout/rollback/incident runbooks have owners.

### Key Takeaways

**Adding revocation for opaque access tokens is an end-to-end flow, not just an endpoint.** The AS must authenticate the Client, update token/grant state idempotently, and commit state before reporting success. RFC 7662 introspection must reflect active=false for revoked tokens; the RS creates principals only from trusted verification results. Positive caches must have a hard TTL not exceeding token expiry and the revocation budget; event invalidation requires a transactional outbox, delivery/replay, versioning, tombstones, and protection against late-loader races. Testing must pass through the real Bearer filter and probe every pod/region. Revoking an access token requires considering the refresh-token family; high-risk operations may need authorization rechecked at transaction commit. **Consider the project complete only when you have measured the time from authoritative revoke commit to the last time an RS accepted a new authentication and proven it lies within the approved SLO.**
