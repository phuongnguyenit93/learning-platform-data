# Creating the Introspection Endpoint

**Chapter:** Hands-On Project  
**Lesson:** Creating the Introspection Endpoint  
**Module:** `SECURITY_TOKEN_SECURITY_OPAQUE_TOKEN`

In this project, you build an **Authorization Server (AS) with an introspection endpoint for opaque access tokens**, then connect a Resource Server (RS) to verify tokens and enforce permissions. The result is an end-to-end flow: the AS issues random tokens and stores token state, the RS authenticates with the AS, sends the token to the introspection endpoint, receives the `active` decision, and allows API access only when audience, scope, tenant, expiry, and relevant policies are all valid.

The introspection endpoint is part of the trust boundary. It is not a public token-lookup API. The caller must be an authenticated OAuth client/Resource Server granted permission to introspect. The AS returns only metadata that the caller is authorized to know. Invalid, expired, or revoked tokens are normally represented by HTTP 200 with `active:false`; caller authentication errors, request errors, and infrastructure errors must be classified separately.

This lesson uses Spring Boot/Spring Security as an implementation example. In production, prefer protocol endpoints provided by an Authorization Server framework such as Spring Authorization Server if your version and profile support them. When the framework manages endpoints, token stores, client authentication, and authorization services, configure its official extension points instead of rewriting the protocol yourself. The controller/service sections below illustrate a reference implementation to clarify the required components and contracts.

> **Completion goal:** provide a POST **/oauth2/introspect** endpoint over TLS that accepts only authenticated callers, looks up opaque access tokens from an authoritative data source, computes active status accurately, returns RFC 7662-compliant JSON, protects metadata, handles revocation/expiry consistently, and includes tests proving active/inactive token behavior along with caller/dependency errors.

Client IDs, issuers, hosts, tokens, tenants, database schemas, and timestamps in this lesson are illustrative data. Replace them with values from your actual environment; never use production secrets/tokens in examples or tests.

## 1. Project Deliverables and Scope

### Deliverables to Build

1. **AS token endpoint or token fixture issuer** generating random opaque access tokens.
2. **Token state store** storing token digests along with issuer, client, subject, scope, audience, expiry, and revocation state.
3. **Introspection endpoint** receiving tokens via form body, authenticating the RS caller, and returning status.
4. **RS client** calling the endpoint with registered client authentication.
5. **Protected API** verifying active status, audience, scope, and tenant/object policies.
6. **Test suite** covering the happy path, inactive tokens, client authentication, metadata disclosure, expiry, revocation, DB errors, and isolation.
7. **Operational signals** tracking latency, outcomes, rate limits, and audit events without logging raw tokens.

### Out of Scope

- Building full login/consent UI pages.
- Replacing an OpenID Connect Provider or identity provider.
- Issuing JWTs instead of opaque tokens.
- Rolling custom cryptography, TLS, or OAuth client authentication primitives.
- Using introspection to replace all authorization checks in domain services.

## 2. Overall Architecture

```mermaid
flowchart LR
    C["OAuth Client"] -->|"Authorization / token grant"| T["AS Token Endpoint"]
    C -->|"Bearer opaque token"| G["API Gateway / Resource Server"]
    G -->|"POST /oauth2/introspect"| I["AS Introspection Endpoint"]
    I -->|"Read token state"| S[("Token State Store")]
    T -->|"Persist token digest + metadata"| S
    R["Revocation Endpoint"] -->|"Mark revoked"| S
    I --> A["Audit / Security Events"]
    T --> A
    R --> A
    G --> P["API Authorization Policy"]
    P --> D[("Business Data")]
```

### Request Flow

1. The OAuth Client obtains an access token from the AS under an allowed grant.
2. The Client sends the access token in the Bearer Authorization header to the API.
3. The RS extracts the token and determines issuer/tenant/resource context from trusted configuration.
4. The RS calls the introspection endpoint using its **RS caller credential** and passes the access token in the form body.
5. The AS authenticates the RS caller and verifies that the caller is authorized to introspect.
6. The AS looks up token state and checks expiry, revocation, grant/client state, and relevant policies.
7. The AS returns `active` along with permitted metadata.
8. The RS validates audience, scope, tenant, sender constraint, and object/business policies.
9. The RS allows or denies the request.

### Two Distinct Credentials

- **Access token:** the OAuth Client's credential used to call the protected API.
- **RS introspection credential:** the workload/RS credential used to authenticate with the AS to query token state.

Never use an end user's access token as the client secret for introspection. Never use the RS secret as a Bearer token to call business APIs.

## 3. Endpoint Contract per RFC 7662

Example endpoint:

```text
POST https://id.example.com/oauth2/introspect
Content-Type: application/x-www-form-urlencoded
Authorization: Basic <resource-server-client-authentication>

token=<opaque-access-token>&token_type_hint=access_token
```

### Request Parameters

| Parameter | Required | Meaning |
|---|---|---|
| `token` | Yes | Token to introspect. |
| `token_type_hint` | No | Hint for the token type, e.g. `access_token`; advisory only. |
| Extension parameters | Profile-dependent | Add only with a defined contract and security review. |

Requests use `application/x-www-form-urlencoded`. Never place the token in the URL query string, as URLs commonly appear in access logs, browser history, proxy logs, and monitoring. The endpoint must accept HTTPS/TLS only in production.

### Response

An active token may return:

```json
{
  "active": true,
  "scope": "orders.read orders.cancel",
  "client_id": "support-portal",
  "sub": "user-482",
  "aud": ["api://orders"],
  "iss": "https://id.example.com",
  "iat": 1796470200,
  "exp": 1796472000,
  "token_type": "Bearer"
}
```

An inactive token:

```json
{
  "active": false
}
```

Per RFC 7662, `active` is a required Boolean. Other attributes are optional metadata and should be returned only when necessary, properly authorized, and without exposing sensitive information.

### HTTP Semantics to Preserve

| Scenario | Typical Response | Meaning |
|---|---|---|
| Valid request, active token | HTTP 200 + `active:true` | AS confirms the token is active at lookup time. |
| Valid request, unknown/expired/revoked token | HTTP 200 + `active:false` | Token decision is inactive. |
| Missing/invalid request parameter | HTTP 400 | Invalid request. |
| Unauthenticated RS caller | HTTP 401 | Client authentication failed. |
| Authenticated RS caller not permitted to call endpoint | HTTP 403 | Caller lacks permission. |
| Rate limit | HTTP 429 if enforced by deployment | Caller exceeded quota. |
| AS/database/network error | HTTP 5xx or timeout | No reliable token decision available. |

**Do not return HTTP 401 for every inactive token.** HTTP 401 on this endpoint typically relates to caller authentication. An inactive token is represented in the response body by `active:false`, not by an RS caller login failure.

## 4. Authenticating and Authorizing the Resource Server Caller

The introspection endpoint must be protected. The AS needs to know who is asking and whether that workload is allowed to introspect.

### Client Authentication Methods

- **HTTP Basic with client ID/secret:** common for confidential clients. When using OAuth Basic, client ID and secret are encoded using form URL encoding rules before Base64 per RFC 6749.
- **Mutual TLS:** the AS verifies the client certificate and maps certificate identity to a client registration.
- **private_key_jwt:** the client signs an assertion per a profile supported by the AS.
- **Other methods:** only when supported by the AS/profile and security-reviewed.

Use TLS for all connections. Do not implement password comparison, JWT signature validation, or certificate trust logic yourself when the framework/PKI already provides standard mechanisms.

### Endpoint Permission vs. Token Inspection Permission

Two decisions must be separated:

1. **Endpoint permission:** is the caller allowed to use the introspection endpoint?
2. **Token/resource permission:** is the caller allowed to view the state and metadata of this specific token?

An RS typically introspects tokens issued to a different OAuth Client. Therefore, do not require `token.client_id == caller.client_id` by default. Instead, policies may verify audience/resource, tenant, RS registration, and introspection permissions granted to the caller.

If a caller is not permitted to introspect tokens belonging to an out-of-scope resource/tenant, the AS must deny disclosure per contract (e.g., HTTP 403 with a generic body). Do not return sensitive metadata; do not conflate permission to inspect a token with the token's active state. The Resource Server must still validate audience itself in any response it is permitted to receive.

A caller authorization failure is a query-permission error, not evidence that the token is expired or revoked. Return a generic 403 without token metadata or detailed reasons. Because unknown tokens may return `active:false`, restrict introspection permissions by workload, use high-entropy tokens, and enforce rate limits to curb state probing. If an AS profile chooses to represent out-of-scope tokens as `active:false` to hide existence, document that explicitly as the profile semantics and test consistently.

### Policy Example

```text
RS caller: orders-resource-server
Allowed resources: api://orders
Allowed tenants: tenant-001, tenant-002
Permission: token.introspect

Token target:
  audience: api://orders
  tenant: tenant-001

Decision:
  caller may introspect this token
```

If the caller lacks permission for the target resource, the endpoint denies the caller per policy instead of disclosing claims. Do not take issuer/resource URLs from a client-supplied request.

## 5. Designing Secure Opaque Tokens

An opaque token should be a random, unpredictable string generated by a cryptographically secure random generator. The token does not need to embed subject, scope, expiry, or tenant inside the string.

Illustrative format example:

```text
ot1_<base64url-encoded-random-bytes>
```

The prefix only identifies format/version and carries no permissions. Never use short UUIDs, timestamps, sequence IDs, emails, or user IDs as bearer tokens.

### Token Entropy

- Use the platform's CSPRNG.
- Choose sufficiently high entropy; 256 random bits is a strong, straightforward choice for access tokens.
- Encode with Base64URL or an equivalent safe format.
- Never reuse tokens.
- Limit token request length to prevent request body abuse.
- Never place tokens in URLs, exception messages, logs, or metrics.

### Token Lookup

The AS needs to look up tokens without storing raw bearer credentials. A common design stores a digest:

```text
digest = HMAC-SHA-256(token_lookup_key_version, raw_token)
lookup by (digest_key_version, digest)
```

A plain SHA-256 digest can be used for high-entropy random tokens; HMAC adds protection against digest correlation if the database is read without authorization, though it requires key version/rotation management. Pick one approach, document the key lifecycle, and benchmark lookups. Never invent a weak custom hashing scheme.

When rotating the HMAC key, the AS must continue looking up tokens issued with the old key. Either carry a non-secret digest-key version in the token prefix (e.g., format version), or compute candidate digests across active key versions. Retire an old key only after all tokens created with it have expired/been revoked and passed the required retention window. Do not rotate keys while forgetting lookup migration.

## 6. Token Data Model

An access token record may contain:

| Field | Illustrative Type | Meaning |
|---|---|---|
| `token_id` | UUID/internal ID | Internal ID never sent as a bearer token. |
| `token_digest` | BYTEA/BINARY | Digest/HMAC of the raw token. |
| `digest_key_version` | VARCHAR | HMAC key version if used. |
| `token_type` | ENUM | `ACCESS` or another AS-managed type. |
| `issuer` | VARCHAR | Issuer that issued the token. |
| `client_id` | VARCHAR | OAuth Client issued the token. |
| `subject_id` | VARCHAR nullable | Subject if the token represents a user. |
| `tenant_id` | VARCHAR nullable | Tenant context if applicable. |
| `audiences` | JSON/relational | Granted resource identifiers. |
| `scopes` | JSON/relational/text | Set of granted scopes. |
| `issued_at` | TIMESTAMP | Issuance timestamp. |
| `not_before` | TIMESTAMP nullable | Validity start timestamp if any. |
| `expires_at` | TIMESTAMP | Expiration timestamp. |
| `revoked_at` | TIMESTAMP nullable | Revocation timestamp. |
| `grant_id` | VARCHAR/UUID | Associated grant/session. |
| `sender_binding` | JSON nullable | Confirmation data such as certificate/key thumbprint. |
| `status_version` | BIGINT | Version/epoch for state synchronization if used. |

### Database Constraints

- Unique index on digest key version + digest.
- Indexes on grant/client/tenant if needed for revocation and administration.
- Never index or expose raw tokens.
- Use UTC timestamps with consistent precision.
- Persist revocation state durably; do not hold it solely in process memory.
- Maintain clear transaction semantics for issuance/revocation.
- Run retention/cleanup jobs for expired records per data policy.

## 7. SQL Schema Example

The following schema illustrates PostgreSQL. Adjust types, indexes, and partitioning to match actual volume and DB.

```sql
CREATE TABLE oauth_access_token (
    token_id UUID PRIMARY KEY,
    digest_key_version SMALLINT NOT NULL,
    token_digest BYTEA NOT NULL,
    issuer VARCHAR(512) NOT NULL,
    client_id VARCHAR(200) NOT NULL,
    subject_id VARCHAR(300),
    tenant_id VARCHAR(200),
    audiences JSONB NOT NULL,
    scopes TEXT NOT NULL,
    issued_at TIMESTAMPTZ NOT NULL,
    not_before TIMESTAMPTZ,
    expires_at TIMESTAMPTZ NOT NULL,
    revoked_at TIMESTAMPTZ,
    grant_id UUID,
    sender_binding JSONB,
    status_version BIGINT NOT NULL DEFAULT 1,
    CONSTRAINT uq_access_token_digest
      UNIQUE (digest_key_version, token_digest)
);

CREATE INDEX ix_access_token_expiry
    ON oauth_access_token (expires_at);

CREATE INDEX ix_access_token_grant
    ON oauth_access_token (grant_id);

CREATE INDEX ix_access_token_client_tenant
    ON oauth_access_token (client_id, tenant_id);
```

Never place `token_digest` in metric labels or application logs. Database backups, access controls, encryption at rest, and retention must follow data classification.

## 8. Rules for Determining an Active Token

A token is not active merely because a database record exists. The AS must evaluate state against policy.

A reference expression:

\[
Active =
KnownToken
\land CorrectTokenType
\land IssuerValid
\land NotRevoked
\land NotExpired
\land NotBeforeSatisfied
\land GrantAndClientValid
\]

Not every deployment uses all of these conditions. Define explicitly whether `active` includes disabled user/tenant/client states, revoked grants, or sender-binding status. Do not silently alter semantics between versions.

### Common Inactive Conditions

- Token does not exist in this issuer/token store.
- Token has expired.
- Token has been revoked.
- Token has not reached `not_before`.
- Token is not of a type this endpoint is permitted to introspect.
- Grant/session has been revoked per policy.
- Client is disabled if AS policy dictates that the client's tokens are no longer active.
- Tenant/subject is disabled if the deployment requires that status to affect the active decision.

### Clock Handling

- Synchronize AS/DB using a managed time service.
- Compare expiry using UTC Instant/DB timestamps, never locale-parsed strings.
- Apply an appropriate safety margin for clock skew.
- Never extend expiry via caching.
- Never treat a missing expiry as infinite lifetime if the AS contract requires finite lifetimes.

## 9. Service Processing Flow

An introspection request should proceed in order:

1. Framework authenticates the RS caller.
2. Verify the caller has permission to use the endpoint.
3. Validate the `token` parameter and enforce size limits.
4. Parse `token_type_hint` as a hint, not proof of token type.
5. Compute the digest of the raw token.
6. Look up the token in the right issuer/token store.
7. Verify the caller has permission to introspect the token/resource context per registration.
8. Compute active status from the source of truth.
9. If the token is inactive, return a minimal `active:false` response.
10. If the token is active and the caller is allowed to inspect it, filter metadata per disclosure policy.
11. Record a redacted audit event.
12. Return JSON with appropriate cache directives.

### Pseudocode

```text
function introspect(request, authenticatedCaller):
    requireCallerAuthentication(authenticatedCaller)
    requireEndpointPermission(authenticatedCaller)

    token = requireNonBlank(request.token)
    enforceMaximumTokenLength(token)

    hint = parseOptionalTokenTypeHint(request.token_type_hint)
    digest = tokenDigester.digest(token)

    record = tokenRepository.findByDigest(digest)
    if record is absent:
        auditInactiveLookup(authenticatedCaller, reason="not_found")
        return { active: false }

    if not callerMayInspect(authenticatedCaller, record.resource, record.tenant):
        throw genericForbiddenWithoutMetadata()

    now = clock.instant()
    if not tokenStatePolicy.isActive(record, now):
        auditInactiveLookup(authenticatedCaller, reason="inactive")
        return { active: false }

    metadata = disclosurePolicy.filter(record, authenticatedCaller)
    auditActiveLookup(authenticatedCaller, metadataSummary)
    return { active: true, ...metadata }
```

Audit reasons should be controlled. Do not return detailed reasons like "token expired at..." or subject information to the caller unless required.

## 10. Active Response and Metadata Disclosure

`active:true` does not mean the AS should return every column in the token record. Return only the metadata the RS needs to enforce authorization.

| Field | Can Be Used For | Notes |
|---|---|---|
| `active` | Token state decision | Required; Boolean. |
| `scope` | RS authorization | Space-delimited scope string per contract. |
| `client_id` | Identifying the OAuth Client issued the token | Not the RS caller ID. |
| `sub` | Subject identifier | Return only if the caller needs it and is permitted. |
| `aud` | Resource server validation | Use exact audience semantics. |
| `iss` | Issuer validation/context | Never let the Client pick an arbitrary issuer. |
| `exp` | Expiry validation | Unix timestamp per contract. |
| `iat` | Issue time | May be useful for policy/audit. |
| `nbf` | Not-before | Validate if returned. |
| `token_type` | Token usage context | E.g., Bearer. |
| `jti` | Token identifier if any | Not a replacement for raw token; limit disclosure. |
| `cnf` | Sender constraint | Only when profile and RS require it. |

### Do Not Return by Default

- Email, phone, address, or full user profile.
- Passwords, refresh tokens, client secrets, or private keys.
- Unnecessary database primary keys.
- Internal risk scores or out-of-policy fraud signals.
- Admin notes, session secrets, or device fingerprints unneeded by the RS.
- Claims belonging to other tenants/resources.

### Inactive Responses Should Be Minimal

An inactive response normally needs only:

```json
{
  "active": false
}
```

Do not return subject, client ID, expiry, or reason when a token is inactive. This limits information leakage and simplifies RS logic.

## 11. Reference Spring Boot Controller

The example below assumes a **client-authentication filter/provider** has authenticated the RS caller and placed `IntrospectionClientPrincipal` into the SecurityContext. The controller does not authenticate Basic secrets itself; production must use an OAuth Authorization Server framework or a security-reviewed authentication provider.

### Principal and Response DTO

```java
import java.util.Set;

public record IntrospectionClientPrincipal(
        String clientId,
        Set<String> permittedAudiences,
        Set<String> permittedTenants,
        Set<String> permissions) {

    public boolean mayCallIntrospection() {
        return permissions.contains("token.introspect");
    }
}
```

```java
import com.fasterxml.jackson.annotation.JsonInclude;
import com.fasterxml.jackson.annotation.JsonProperty;
import java.util.List;

@JsonInclude(JsonInclude.Include.NON_NULL)
public record IntrospectionResponse(
        boolean active,
        String scope,
        @JsonProperty("client_id") String clientId,
        @JsonProperty("token_type") String tokenType,
        @JsonProperty("sub") String subject,
        @JsonProperty("aud") List<String> audience,
        @JsonProperty("iss") String issuer,
        @JsonProperty("iat") Long issuedAt,
        @JsonProperty("nbf") Long notBefore,
        @JsonProperty("exp") Long expiresAt) {

    public static IntrospectionResponse inactive() {
        return new IntrospectionResponse(
            false, null, null, null, null, null, null, null, null, null);
    }
}
```

### Controller

```java
import org.springframework.http.CacheControl;
import org.springframework.http.HttpHeaders;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.security.core.annotation.AuthenticationPrincipal;
import org.springframework.web.bind.annotation.*;

@RestController
public class TokenIntrospectionController {

    private final TokenIntrospectionService service;

    public TokenIntrospectionController(TokenIntrospectionService service) {
        this.service = service;
    }

    @PostMapping(
        path = "/oauth2/introspect",
        consumes = MediaType.APPLICATION_FORM_URLENCODED_VALUE,
        produces = MediaType.APPLICATION_JSON_VALUE)
    public ResponseEntity<IntrospectionResponse> introspect(
            @RequestParam("token") String token,
            @RequestParam(value = "token_type_hint", required = false)
                String tokenTypeHint,
            @AuthenticationPrincipal IntrospectionClientPrincipal caller) {

        if (caller == null || !caller.mayCallIntrospection()) {
            throw new IntrospectionCallerForbiddenException();
        }

        IntrospectionResponse response =
            service.introspect(token, tokenTypeHint, caller);

        return ResponseEntity.ok()
            .cacheControl(CacheControl.noStore())
            .header(HttpHeaders.PRAGMA, "no-cache")
            .body(response);
    }
}
```

Key points to note:

- The endpoint accepts form-urlencoded input, never tokens in the URL.
- The controller runs only after the client authentication filter.
- Callers lacking endpoint permission are handled as caller authorization failures.
- Unknown/expired/revoked tokens return an inactive response per contract.
- `Cache-Control: no-store` and `Pragma: no-cache` prevent unintended caching of introspection responses.
- Never log the `token` parameter or dump the request body.

These are reference snippets, not a complete copy-paste application. You still need exception mapping, validation, a client authentication provider, repositories, migrations, TLS, and integration tests.

## 12. Reference Service and Repository

### Domain Model

```java
import java.time.Instant;
import java.util.List;
import java.util.Set;
import java.util.UUID;

public record AccessTokenRecord(
        UUID tokenId,
        String issuer,
        String tokenType,
        String clientId,
        String subjectId,
        String tenantId,
        List<String> audiences,
        Set<String> scopes,
        Instant issuedAt,
        Instant notBefore,
        Instant expiresAt,
        Instant revokedAt,
        UUID grantId,
        boolean clientEnabled,
        boolean grantActive) {
}
```

### Repository Contract

```java
import java.util.Optional;

public record TokenDigest(short keyVersion, byte[] value) {}

public interface TokenDigester {
    TokenDigest digest(String rawToken);
}

public interface AccessTokenRepository {
    Optional<AccessTokenRecord> findByDigest(short keyVersion, byte[] digest);
}
```

Implementations may use JPA/JDBC/R2DBC. Queries must use prepared statements/parameter binding, index the digest, and fetch only needed columns. Never concatenate raw tokens into SQL.

### Token State Policy

```java
import java.time.Clock;
import java.time.Instant;

public final class TokenStatePolicy {

    private final Clock clock;

    public TokenStatePolicy(Clock clock) {
        this.clock = clock;
    }

    public boolean isActive(AccessTokenRecord token) {
        Instant now = clock.instant();

        if (!"ACCESS".equals(token.tokenType())) {
            return false;
        }
        if (!token.clientEnabled() || !token.grantActive()) {
            return false;
        }
        if (token.revokedAt() != null) {
            return false;
        }
        if (token.expiresAt() == null || !token.expiresAt().isAfter(now)) {
            return false;
        }
        if (token.notBefore() != null && token.notBefore().isAfter(now)) {
            return false;
        }
        return true;
    }
}
```

This is an example policy. If the AS includes disabled subject/tenant states, sender binding, or risk states, add them to the policy and tests. If a deployment does not use a field, do not pretend that field exists.

### Service

```java
public class TokenIntrospectionService {

    private final AccessTokenRepository repository;
    private final TokenDigester digester;
    private final TokenStatePolicy statePolicy;
    private final IntrospectionDisclosurePolicy disclosurePolicy;
    private final IntrospectionAudit audit;
    private final CallerAuthorizationPolicy callerPolicy;

    public TokenIntrospectionService(
            AccessTokenRepository repository,
            TokenDigester digester,
            TokenStatePolicy statePolicy,
            IntrospectionDisclosurePolicy disclosurePolicy,
            IntrospectionAudit audit,
            CallerAuthorizationPolicy callerPolicy) {
        this.repository = repository;
        this.digester = digester;
        this.statePolicy = statePolicy;
        this.disclosurePolicy = disclosurePolicy;
        this.audit = audit;
        this.callerPolicy = callerPolicy;
    }

    public IntrospectionResponse introspect(
            String rawToken,
            String tokenTypeHint,
            IntrospectionClientPrincipal caller) {

        if (rawToken == null || rawToken.isBlank()
                || rawToken.length() > 8192) {
            throw new InvalidIntrospectionRequestException();
        }

        TokenDigest digest = digester.digest(rawToken);
        var optional = repository.findByDigest(
            digest.keyVersion(), digest.value());

        if (optional.isEmpty()) {
            audit.inactiveLookup(caller.clientId(), "not_found");
            return IntrospectionResponse.inactive();
        }

        AccessTokenRecord token = optional.get();

        if (!callerPolicy.mayInspect(caller, token)) {
            throw new IntrospectionCallerForbiddenException();
        }

        if (!statePolicy.isActive(token)) {
            audit.inactiveLookup(caller.clientId(), "inactive");
            return IntrospectionResponse.inactive();
        }

        IntrospectionResponse response =
            disclosurePolicy.toResponse(token, caller);

        audit.activeLookup(caller.clientId(), token.tokenId());
        return response;
    }
}
```

These are reference components; supporting interfaces such as `TokenDigester`, `IntrospectionDisclosurePolicy`, `IntrospectionAudit`, and `CallerAuthorizationPolicy` must be defined per project. The caller policy must verify audience/resource and tenant against registration. If the policy requires the caller to have permission on all audiences, use an all-match check; if introspecting a single target resource, determine that resource from trusted route/caller context, not from a client-supplied header.

This example service does not use `tokenTypeHint` to decide status. The repository is configured for this AS's issuer; never accept an issuer URL from the request. If the hint is used to select a lookup path, still verify the actual token type in the record. The disclosure policy converts the scope set into a space-delimited string and serializes only claims the caller is authorized to see.

In production, separate `TokenStatePolicy`, `CallerAuthorizationPolicy`, `MetadataDisclosurePolicy`, `TokenDigester`, and audit adapters into independently testable components. Never leave a giant service method mixing protocol, database, security, and logging.

## 13. Client Authentication in Spring Security

Client authentication must happen before the controller is invoked. With Spring Authorization Server, use the client registration, registered authentication methods, and endpoint configurers/providers supported by the framework. The framework manages credential parsing, client lookup, secret encoders, certificate mapping, and authentication results.

If building a custom AS:

- Dedicate a separate filter chain for `/oauth2/introspect`.
- Accept only the authentication method registered for the client.
- Use a managed secret encoder/credential verifier.
- Do not accept client ID/secret in the query string.
- Do not allow anonymous callers.
- Do not take `client_id` from the request body as the authenticated identity.
- Map the authenticated principal to client registrations/permissions.
- Check client enabled status, credential expiry, and allowed authentication methods.
- Rate-limit by client identity after authentication; apply pre-auth network-level limits to prevent abuse.

### HTTP Basic Notes

RFC 6749 Section 2.3.1 requires encoding the client identifier and client password using `application/x-www-form-urlencoded` before concatenating `client_id:client_secret` and Base64-encoding. Certain special characters can break naive manual Basic header construction. Use an OAuth client library/framework rather than concatenating strings manually.

### Do Not Substitute User Bearer Authentication

The RS caller must be identified as a workload/client permitted to introspect. If the endpoint accepts user Bearer tokens, an end user could attempt to call the endpoint and query the status of other tokens. Keep client authentication separate from the access token being inspected.

## 14. Security Filter Chain and CSRF

The endpoint is a machine-to-machine API, not a browser form. You can configure a dedicated stateless security chain and apply CSRF exemption/disablement only to that specific endpoint if cookie/session authentication is not used on that chain. Do not disable CSRF across the entire application by copying simplified snippets.

Requirements:

- Endpoint requires an authenticated client.
- Stateless session creation policy.
- HTTPS mandatory at ingress/application.
- POST and form-urlencoded only.
- Enforce request body and parameter size limits.
- Do not enable wildcard CORS; browser CORS is normally unnecessary for this endpoint.
- Never redirect to a login page.
- Never allow static error pages or proxies to return HTML instead of JSON.
- Apply security headers and network policies per platform baseline.

## 15. Handling Error Requests and Exception Mapping

Separate protocol errors from token decisions:

| Error | Example | Handling |
|---|---|---|
| `invalid_request` | Missing `token`, malformed body, oversized parameter | HTTP 400 per contract. |
| `invalid_client` | Wrong Basic secret, invalid mTLS identity | HTTP 401; do not look up token. |
| Caller forbidden | Caller lacks permission to call endpoint | HTTP 403 or defined OAuth error mapping. |
| Token inactive | Unknown, expired, revoked | HTTP 200 with `active:false`. |
| Rate limit | Client exceeded quota | HTTP 429 per deployment contract. |
| Token store unavailable | DB timeout/connection failure | HTTP 5xx; never return a fake `active:false`. |
| Internal error | Serialization bug, unexpected exception | HTTP 500; never leak stack traces. |

### Do Not Turn DB Errors into Inactive

If the DB times out and the service catches all exceptions to return `active:false`, the RS treats all tokens as invalid, masking an outage and causing false denials. If it catches exceptions and returns `active:true`, that is fail-open. Return a dependency error and let the RS fail closed per contract.

## 16. Revocation and Consistency

The revocation endpoint or administrative action must update token state in the authoritative data source.

```sql
UPDATE oauth_access_token
SET revoked_at = CURRENT_TIMESTAMP,
    status_version = status_version + 1
WHERE token_id = :token_id
  AND revoked_at IS NULL;
```

### Transactional Rules

- Revocation must commit before the AS reports completion per contract.
- Introspection reads must observe revocations within the freshness SLA.
- If using read replicas, consistency/replication lag must satisfy revocation policy.
- Never allow an old snapshot restore to make a revoked token active again.
- Grant/session revocation must identify all associated access tokens.
- Event invalidation can reduce propagation delay, but it does not replace TTL/freshness bounds.
- Audit both the commit timestamp and event delivery timestamp to measure revoke-to-deny.

### Race Condition

An introspection read may see active just before a revocation commits, with the response reaching the RS afterward. If the RS caches responses, a TTL bound, invalidation generation, or consistency mechanism is required to bound stale decisions. Never claim instantaneous revocation if the system has a propagation window.

## 17. Cache Directives and Response Privacy

RFC 7662 recommends that introspection responses include cache directives to prevent unintended caching. A commonly used response:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache
```

Do not rely on default caching in proxies, CDNs, gateways, or browsers. Never allow shared caches to store introspection responses.

If a deployment uses a dedicated custom RS-side cache, that is a separate optimization policy and must be designed around the AS contract, token expiry, revocation freshness, issuer/tenant isolation, and security approval. A custom cache must not override `no-store` if the AS contract forbids storage.

## 18. Audit, Logging, and Privacy

Audits need to answer who introspected, when, from which RS, what outcome occurred, and for which resource/tenant—without storing raw tokens.

### Appropriate Log Fields

- Request/correlation ID.
- Authenticated RS client alias.
- Issuer/resource alias.
- Bounded-cardinality tenant alias.
- Outcome: active, inactive, invalid_client, forbidden, rate_limited, unavailable.
- Latency and dependency status.
- Controlled internal reason code.
- UTC timestamp.
- Policy/config version.

### Do Not Log

- Raw access/refresh tokens.
- Authorization headers/Basic headers.
- Client secrets/private keys.
- Full request/response bodies.
- Subject email/phone or unnecessary PII.
- Token digests/fingerprints as metric labels.
- Stack traces that might contain request parameters.

If token correlation is needed during an incident, use an internal event ID or a keyed fingerprint with dedicated access control and retention. Fingerprints are still correlatable data, not anonymous data.

## 19. Rate Limiting and Token Enumeration Prevention

The introspection endpoint can be abused to guess tokens, spike database load, or probe metadata. Mitigations:

- High-entropy, unpredictable tokens.
- Authenticate the caller before looking up any token.
- Rate-limit by RS client, tenant/resource, and global capacity.
- Limit token parameter/body size.
- Bounded concurrency and request timeouts.
- Never return detailed reasons for inactive tokens.
- Do not distinguish response bodies between unknown and revoked tokens if doing so exposes state.
- Monitor active/inactive ratios, unusual token miss rates, and caller behavior.
- Enforce quotas/bulkheads so one RS cannot overwhelm the entire AS.

Do not use raw tokens or high-cardinality subject IDs as metric labels.

If a caller is authenticated but lacks permission for the found token's resource/tenant, return a generic caller authorization error and disclose no metadata. Do not return detailed reasons like which tenant the token belongs to; likewise, do not let callers probe arbitrary issuers or endpoints.

## 20. Multi-Tenant and Multiple Resource Servers

One AS may serve multiple tenants and multiple RS instances. Caller authentication must be bound to resource/tenant permissions.

### Isolation Checklist

- Issuer is resolved from trusted configuration.
- Clients cannot pass arbitrary introspection URLs.
- RS callers may introspect only granted resources/audiences.
- Tenant context is verified server-side.
- Cache keys, if any, are namespaced by issuer/tenant/RS/resource.
- Token A must never be retried against issuer B merely because lookup failed.
- Metadata responses contain no claims from other tenants.
- Audits distinguish the RS caller from the OAuth Client owning the token.

### Why Avoid One Shared RS Credential?

A single credential shared across all RS instances increases blast radius. When possible, register separate identities per RS/service or per trust boundary. Least-privilege permissions per caller help the AS constrain metadata disclosure and investigate incidents.

## 21. Unit Testing the Active Decision

Use a fixed `Clock` to test expiry deterministically. Example:

```java
@Test
void expiredTokenIsInactive() {
    Clock clock = Clock.fixed(
        Instant.parse("2026-12-05T03:00:00Z"),
        ZoneOffset.UTC);

    TokenStatePolicy policy = new TokenStatePolicy(clock);

    AccessTokenRecord token = tokenFixture()
        .withExpiresAt(Instant.parse("2026-12-05T02:59:59Z"));

    assertFalse(policy.isActive(token));
}
```

The fixture builder here is pseudocode; build a fixture helper/constructor matching your actual domain model.

### Unit Test Matrix

| ID | Token State | Expectation |
|---|---|---|
| U01 | Token exists, active, not expired | Active. |
| U02 | Digest does not exist | Inactive. |
| U03 | `revoked_at` is set | Inactive. |
| U04 | `expires_at` equal to or before now | Inactive. |
| U05 | `not_before` in the future | Inactive. |
| U06 | Client disabled per policy | Inactive. |
| U07 | Grant/session revoked | Inactive. |
| U08 | Token audience outside caller permissions | Caller authorization failure; no disclosure. |
| U09 | Tenant outside caller permissions | Caller authorization failure; no disclosure. |
| U10 | Token type is not an access token | Inactive/unsupported per contract. |
| U11 | Raw token null/blank/too long | Request error. |
| U12 | Database throws timeout | Dependency error, never fake active/inactive. |

## 22. Testing the Endpoint with MockMvc/Integration Tests

Use synthetic tokens and RS test clients. Never use production tokens. Test through the full filter chain to verify caller authentication, authorization, content types, and response headers.

### Endpoint Test Matrix

| ID | Request | Expected |
|---|---|---|
| I01 | Authenticated RS, valid active token | 200, `active:true`. |
| I02 | Authenticated RS, unknown token | 200, `active:false`. |
| I03 | Authenticated RS, expired token | 200, `active:false`. |
| I04 | Authenticated RS, revoked token | 200, `active:false`. |
| I05 | No caller credential | 401. |
| I06 | Invalid RS secret/certificate | 401. |
| I07 | Authenticated caller without endpoint permission | 403. |
| I08 | Caller asks token for unauthorized audience | 403, no metadata. |
| I09 | Missing `token` parameter | 400. |
| I10 | Malformed/oversized body | 400/413 per edge policy. |
| I11 | Wrong content type | 415. |
| I12 | Database unavailable | 5xx; never `active:false`. |
| I13 | Response headers | `Cache-Control: no-store`, `Pragma: no-cache`. |
| I14 | Inactive response | No subject/scope/client metadata. |
| I15 | Active response | Only allowed claims disclosed. |
| I16 | Token supplied in URL | Rejected/not supported; no token in access logs. |
| I17 | Rate limit exceeded | 429 per contract. |
| I18 | Tenant A caller asks tenant B token | 403, no cross-tenant metadata. |

### Assertion Example

```java
mockMvc.perform(post("/oauth2/introspect")
        .with(authenticatedIntrospectionClient("orders-rs"))
        .contentType(MediaType.APPLICATION_FORM_URLENCODED)
        .param("token", syntheticActiveToken)
        .param("token_type_hint", "access_token"))
    .andExpect(status().isOk())
    .andExpect(jsonPath("$.active").value(true))
    .andExpect(header().string(
        HttpHeaders.CACHE_CONTROL, containsString("no-store")));
```

The `authenticatedIntrospectionClient` helper is a project-provided test utility, not a built-in Spring Security API.

## 23. Contract Testing with the Resource Server

The AS and RS must share a versioned contract covering:

- Endpoint URL and issuer identity.
- Caller authentication method and credential rotation process.
- Request method/content type/required parameters.
- Response schema and data types.
- `active:false` semantics.
- Scope string parsing and audience representation.
- Error mapping for 400/401/403/429/5xx.
- Cache directives.
- Timeout/rate limit behavior.
- Metadata disclosure policy.
- Revocation freshness expectations.

Contract tests should run in both AS and RS CI pipelines using synthetic token fixtures and test caller identities. Never let the RS rely on fields not guaranteed by the AS.

## 24. Local Verification Using a Synthetic Token

Illustrative request example; `RS_BASIC_AUTH_HEADER` and `SYNTHETIC_OPAQUE_TOKEN` must be generated by the test environment/secret manager. Never place real secrets in command lines or shell history.

```bash
curl --fail-with-body \
  --request POST \
  --url "https://localhost:8443/oauth2/introspect" \
  --header "Authorization: Basic $RS_BASIC_AUTH_HEADER" \
  --header "Content-Type: application/x-www-form-urlencoded" \
  --data-urlencode "token=$SYNTHETIC_OPAQUE_TOKEN" \
  --data-urlencode "token_type_hint=access_token"
```

In production, never enable verbose/trace flags that might print the Authorization header or body. Run only from authorized networks with proper certificate validation. If using mTLS, configure client certificates via secret manager/PKI integration rather than passing plaintext private keys in commands.

### Expected Results

Active synthetic token:

```json
{
  "active": true,
  "scope": "orders.read",
  "aud": ["api://orders"],
  "exp": 1796472000
}
```

Revoked synthetic token:

```json
{
  "active": false
}
```

## 25. Deployment and Operations

### Configuration

Separate configuration from code:

- Issuer identifier.
- Introspection endpoint path.
- Client authentication method.
- Client registrations/permissions.
- Token store connection.
- Digest/HMAC key reference and key version.
- Request size/timeouts.
- Rate limits/concurrency.
- Metadata disclosure policy.
- Audit sink.
- TLS trust and certificate configuration.

Retrieve secrets only from a secret manager or workload identity platform. Never commit secrets into public YAML/Helm values, source code, or images.

### Health Checks

- Liveness proves only that the process is alive.
- Readiness verifies dependencies required to serve introspection traffic.
- Synthetic checks use dedicated test clients/tokens.
- Never use real user tokens for health checks.
- Health endpoints must not leak token store schemas, secrets, client registrations, or internal topology.

### Observability

| Metric | Purpose |
|---|---|
| Introspection requests/sec | Total load and load per RS alias. |
| Latency p50/p95/p99 | Endpoint performance. |
| Outcome counts | active/inactive/invalid_client/forbidden/rate_limited/unavailable. |
| Token store lookup latency | Database path. |
| DB pool wait/timeout | Connection saturation. |
| Revocation propagation lag | Freshness after revocation. |
| Rate limit rejects | Abuse/noisy callers. |
| Response size | Metadata disclosure/regression. |
| 4xx/5xx ratio | Protocol/caller/dependency failures. |

Use only bounded aliases for labels. Never use tokens, subjects, emails, unbounded raw tenant IDs, or digests as labels.

## 26. Failure Modes and Resilience

| Failure | AS Behavior | RS Behavior |
|---|---|---|
| Unknown token | 200 `active:false` | Reject token. |
| Token expired/revoked | 200 `active:false` | Reject token. |
| Invalid RS caller credential | 401 | Alert/fix RS credential; do not refresh user token. |
| RS caller forbidden | 403 | Fix registration/permission; fail closed. |
| AS database timeout | 5xx | Dependency failure; no principal. |
| AS overloaded | 429/503 per policy | Bounded backoff, deadline, circuit breaker; fail closed. |
| Malformed response | 5xx/protocol error | Fail closed; alert. |
| Network/TLS failure | No response | Fail closed; fix trust/network. |
| Revocation replication lag | Consistency incident | Enforce freshness contract; avoid stale reads. |

### Retry Policy

- Never retry `active:false`.
- Never retry 401/403 as if the user token were wrong; fix caller identity/permission.
- Retry 429/503 only when permitted by policy, with backoff/jitter, bounded attempts, and remaining deadline.
- Avoid stacking retries across multiple layers simultaneously.
- Never retry POST introspection infinitely while the AS is overloaded.
- Never open a circuit breaker and default to accepting tokens.

## 27. Common Implementation Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Public endpoint without authentication | Token metadata disclosure/oracle. | Require an authenticated RS client. |
| Using user Bearer token as caller identity | End users can invoke introspection. | Separate client authentication. |
| Checking only that a token record exists | Expired/revoked tokens remain active. | Full state policy. |
| Omitting caller audience/tenant permissions | Cross-resource/tenant disclosure. | Caller authorization scoped to resource context. |
| Storing raw tokens in DB/logs | Credential leak. | Digest/HMAC lookup, redaction. |
| Returning full subject profile | PII over-disclosure. | Metadata minimization. |
| Returning HTTP 401 for inactive tokens | RS confuses it with invalid_client. | 200 + `active:false`. |
| Returning active:false on DB timeout | Masks outages, causes false denials. | Distinct dependency error. |
| Returning active:true on DB timeout | Fail-open. | Never create a principal without evidence. |
| Omitting no-store directives | Proxies/shared caches store responses. | Cache-Control/Pragma directives. |
| Passing token via GET URL | Token leaks into logs/history. | POST form body. |
| Taking client ID from request body | Spoofable identity. | Read from authenticated principal. |
| No rate limiting | Token guessing/DoS. | Per-client/global quotas and bounded concurrency. |
| Reading revocations from stale replicas | Revoked tokens remain active. | Consistent reads/freshness SLA. |
| Conflating scope and audience | Tokens used against the wrong API. | Validate each condition separately. |

## 28. Definition of Done

The project is complete only when the following criteria are demonstrated:

### Protocol

- [ ] Endpoint uses POST and form-urlencoded.
- [ ] `token` is required; `token_type_hint` is an optional hint.
- [ ] JSON response contains Boolean `active`.
- [ ] Inactive tokens follow the body contract.
- [ ] HTTP statuses distinguish request, caller auth, and dependency errors.

### Security

- [ ] HTTPS/TLS is mandatory.
- [ ] Only authenticated RS/clients can introspect.
- [ ] Caller authorization is restricted by resource/tenant.
- [ ] No raw tokens are stored.
- [ ] No tokens, secrets, or full request bodies are logged.
- [ ] Metadata is filtered per caller permission.
- [ ] Responses include no-store/no-cache directives.
- [ ] Rate limiting and request-size limits are configured.

### State Correctness

- [ ] Expiry, not-before, revocation, and grant/client state are evaluated per policy.
- [ ] Token store reads provide appropriate consistency.
- [ ] Revoke-to-deny is measured and meets SLA.
- [ ] Unknown, expired, and revoked tokens are all tested.
- [ ] Restores/failovers do not make revoked tokens active again.

### RS Integration

- [ ] RS caller credential is distinct from access tokens.
- [ ] RS parses scopes exactly and checks audience.
- [ ] Tenant/object policies remain enforced.
- [ ] Timeouts/5xx do not create a principal.
- [ ] Synthetic active/inactive end-to-end tests pass.

### Operations

- [ ] Dashboards and alerts use bounded labels.
- [ ] Audit redaction and retention have been reviewed.
- [ ] Secret/certificate rotation procedures exist.
- [ ] Runbooks for 401/403/429/5xx/DB/replication have owners.
- [ ] Capacity/rate limits have been load-tested.

## 29. Extension Exercises

1. Add mTLS authentication for the RS caller and test certificate rotation.
2. Add token exchange/downscoping and verify resulting scope/audience.
3. Add grant-level revocation, ensuring all related access tokens become inactive.
4. Add a tenant disable event and verify introspection reflects the state within SLA.
5. Add sender-constrained token metadata and verify proof at the RS.
6. Add a durable revocation event stream with idempotent consumers.
7. Test database failover and prove revoked tokens do not reactivate.
8. Load-test with multiple RS clients, measuring p99, DB pool, rate limits, and retry amplification.
9. Add per-resource metadata disclosure policies.
10. Compare a framework-managed introspection endpoint against a custom implementation and document trade-offs.

## 30. Review Questions

**1. What is the introspection endpoint used for?**  
It lets an authenticated Resource Server ask the Authorization Server about the status and metadata of an access token, especially for opaque tokens where the RS cannot read claims directly from the token string.

**2. Why does the endpoint require client authentication?**  
Because introspection responses can reveal subject, scope, audience, and token status. Only authorized RS/clients should be allowed to query it.

**3. Why is the token sent in the POST body?**  
To keep the token out of URL query strings, access logs, browser history, and telemetry systems that commonly log URLs.

**4. Does `token_type_hint` determine the token type?**  
No. It is only a hint to help the AS optimize lookup. The AS must determine the actual token type from authoritative state/contract.

**5. How does `active:false` differ from HTTP 401?**  
`active:false` is the token decision for a valid introspection request. HTTP 401 usually indicates an RS caller authentication failure.

**6. Why not return all claims when active?**  
The RS only needs the metadata required to authorize. Returning excessive claims exposes PII and data from other resources/tenants.

**7. Why not store raw opaque tokens?**  
A raw token is a bearer credential. If the database or logs are exposed, an attacker can use the token directly. Digest/HMAC reduces the impact of data disclosure.

**8. Why should `token.client_id` not be required to match the RS caller `client_id`?**  
The OAuth Client obtaining the token and the RS calling introspection are normally two different clients. Authorization must be based on resource/tenant permissions rather than equating the two identities.

**9. When the database is unavailable, should `active:false` be returned?**  
No. The AS lacks evidence to conclude the token is inactive. It must return a dependency error; the RS fails closed.

**10. Why does the response need `Cache-Control: no-store`?**  
To prevent unintended caching of sensitive responses and ensure introspection state is checked per contract.

**11. Is having a token record in the DB enough for it to be active?**  
No. Expiry, revocation, not-before, grant/client state, and applicable policies must all be checked.

**12. What must the RS check besides scope?**  
Issuer, audience, expiry, tenant, object ownership, business rules, and sender proof if applicable.

**Key takeaway:** The introspection endpoint is a security API between the AS and RS. The AS must authenticate callers, restrict query permissions, look up token state consistently, return `active` with proper semantics, and disclose only necessary metadata. The RS must distinguish inactive tokens from caller authentication failures and dependency outages. When finished, prove with synthetic tests that active tokens are accepted, expired/revoked tokens are rejected, unauthorized callers are blocked, metadata is not leaked, and database errors never produce fake authorization decisions.

## 31. Official References

- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662)
- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749)
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750)
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009)
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705)
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700)
- [Spring Authorization Server — Protocol Endpoints](https://docs.spring.io/spring-authorization-server/reference/protocol-endpoints.html)
- [Spring Security — OAuth 2.0 Resource Server Opaque Tokens](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/opaque-token.html)
- [Spring Security — Servlet Authentication Architecture](https://docs.spring.io/spring-security/reference/servlet/authentication/architecture.html)
- [PostgreSQL — Indexes](https://www.postgresql.org/docs/current/indexes.html)
- [OWASP Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html)
- [OWASP API Security Top 10](https://owasp.org/API-Security/)
