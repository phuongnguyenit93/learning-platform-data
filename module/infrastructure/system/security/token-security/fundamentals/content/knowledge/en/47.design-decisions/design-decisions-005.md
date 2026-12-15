# Choosing single issuer vs. multiple issuers

## 1. What is this decision actually choosing?

In OAuth 2.0 and OpenID Connect (OIDC), an **issuer** is the Authorization Server or OpenID Provider that issues tokens. An issuer is identified by an identifier, typically a URL, and publishes metadata/key material according to the trust configuration. For JWTs, the `iss` claim in the token indicates who issued it; the Resource Server must verify that this claim matches a trusted issuer.

A platform can use:

- **A single shared issuer:** one Authorization Server issues tokens for multiple applications, APIs, customers, or tenants.
- **Multiple issuers:** multiple independent Authorization Servers/realms/identity domains issue tokens, each with its own metadata, signing keys, client registrations, and policies.
- **A hybrid model:** one issuer for internal users, another for partners or workloads; or a shared issuer for most tenants and dedicated issuers for tenant groups with special isolation requirements.

This is a decision about **trust boundaries, identity governance, and operations**, not merely choosing the number of URLs. It affects how Resource Servers verify tokens, manage JWKS, map subjects, issue scopes, route tenants, handle revocation, audit, and respond to incidents.

In the **SECURITY_TOKEN_SECURITY_FUNDAMENTALS** module, this decision must be placed in the context of JWT/opaque tokens, access/refresh tokens, OAuth 2.0/OIDC, claims, scopes, audiences, token exchange, and preventing token theft or replay.

## 2. Distinguishing issuer, client, and audience

Three concepts are frequently confused:

| Component | Answers the question | Example |
|---|---|---|
| **Issuer (iss)** | Who issued the token? | `https://auth.example.com/` |
| **Client ID** | Which application requested the token or performed the OAuth flow? | `orders-web` |
| **Audience (aud)** | Which Resource Server is permitted to accept the token? | `orders-api` |

One issuer can issue tokens for many clients and many audiences. Multiple issuers can all issue tokens with the audience `orders-api`, but the API must still know which issuers are allowed and what subject/claim semantics each issuer uses.

For example, two issuers:

- Corporate identity: `https://login.corp.example/`
- Partner identity: `https://identity.partner.example/`

Both can issue access tokens intended for `partner-api`, but their tokens cannot be accepted merely because `aud` matches. The API must verify the issuer, key set, token profile, audience, and permission mapping for each issuer.

**Audience does not replace issuer. Issuer does not replace audience either.** Checking one field while ignoring the other can lead to token substitution across trust domains or resource servers.

## 3. Single shared issuer model

In the single-issuer model, one Authorization Server serves multiple applications and APIs:

```mermaid
flowchart TB
    U["Users / Workloads"] --> AS["Shared Authorization Server"]
    AS --> T1["Access token: orders-api"]
    AS --> T2["Access token: billing-api"]
    T1 --> O["Orders API"]
    T2 --> B["Billing API"]
    AS --> J["Shared issuer metadata / JWKS"]
    O --> J
    B --> J
```

The issuer can support multiple OAuth clients, grant types, scopes, audiences, and tenant policies. Resource Servers configure one issuer URI and fetch metadata/JWKS under that trust relationship.

### Advantages

- **Centralized governance:** one place to manage client registration, MFA/SSO, consent, token policies, signing keys, and auditing.
- **Simpler integration:** multiple APIs can share issuer metadata and verification procedures.
- **Less configuration:** fewer issuer URIs, discovery documents, JWKS endpoints, certificates, and cache namespaces.
- **Unified login experience:** suitable when users belong to the same organization or identity domain.
- **Centralized operations and monitoring:** easier to track token issuance, key rotation, login failures, and policy rollouts.
- **Lower integration cost:** clients and APIs rarely have to handle diverse claim formats or issuer-specific behavior.

### Disadvantages and risks

- **Large blast radius:** misconfiguration, signing key compromise, or an issuer outage can affect multiple applications and tenants.
- **Harder policy separation:** groups with differing MFA, assurance level, token lifetime, or consent requirements can complicate configuration.
- **Shared dependency:** an issuer outage or migration impacts multiple resource servers.
- **Harder ownership separation:** multiple business units share the client registry, subject namespace, and release cadence.
- **Tenant confusion risk:** if claim mapping or authorization is not strict, a valid token might be used against the wrong tenant.

A single issuer fits when applications share the same governance domain and trust policy, and can align on identity lifecycle, token profiles, key management, and availability requirements.

## 4. Multi-issuer model

In the multi-issuer model, separate trust domains have their own Authorization Servers:

```mermaid
flowchart TB
    U1["Employees"] --> A1["Corporate issuer"]
    U2["Customers"] --> A2["Customer issuer"]
    U3["Partners"] --> A3["Partner issuer"]
    A1 --> R["Resource Server"]
    A2 --> R
    A3 --> R
    R --> V["Issuer allowlist + per-issuer validators"]
```

A Resource Server can accept multiple issuers, but each issuer must be configured and verified independently.

### Advantages

- **Separated trust boundaries:** employees, customers, partners, and workloads can use distinct identity domains.
- **Independent policies:** each issuer has its own MFA, authentication assurance, token lifetimes, client policies, and consent.
- **Reduced blast radius:** compromise or misconfiguration at one issuer can be contained to that application/identity domain, provided keys and resource policies are properly isolated.
- **Clear ownership:** each organization or business unit can manage client registration, key rotation, and incident response.
- **Supports identity federation:** each partner or customer identity provider can retain its original system.
- **Independent migration:** one issuer can be replaced without forcing all clients to switch simultaneously.

### Disadvantages and costs

- **More trust configurations:** issuer URIs, discovery metadata, JWKS caches, audience policies, and token validators multiply.
- **Complex identity mapping:** `sub` is not guaranteed unique across issuers; the same subject string can refer to two different people.
- **Harder to unify authorization:** scopes, roles, groups, and claim semantics can differ.
- **Operational overhead:** tracking certificates, key rotations, outages, rate limits, SLOs, and incidents per issuer.
- **Larger attack surface:** misconfigured issuer discovery or dynamic issuer resolution can cause SSRF or trust issuers outside the allowlist.
- **Fragmented client experience:** users may have to sign in multiple times or switch across multiple sessions/IdPs.
- **Increased testing:** must test every issuer plus cases where tokens are issued by unauthorized issuers.

Multi-issuer fits when groups genuinely have differing trust policies or ownership, not merely to split the system into multiple URLs.

## 5. Decision matrix: when to choose single vs. multiple issuers?

| Criterion | Favors single issuer | Favors multiple issuers |
|---|---|---|
| Trust domain | Same organization/policy | Employees, customers, partners, or workloads with distinct trust domains |
| Identity lifecycle | Centrally managed | Each organization manages its own users/credentials |
| MFA/assurance | Same requirement level | Differing assurance levels or login methods |
| Signing keys | Can share key domain and policy | Requires separate key ownership/rotation/compromise isolation |
| Token claims | Can standardize semantics | Claims/profiles vary by issuer |
| Client registration | Managed by one team | Ownership separated by organization |
| Availability/SLO | Shared dependency acceptable | Independent failure domains required |
| Compliance/data residency | Single compliance domain | Regional/regulatory isolation required |
| Scale/operations | Want to minimize configuration and ops | Have capacity to govern multiple trust domains |
| Migration | Can roll out changes synchronously | Need to migrate groups independently |

Do not choose multiple issuers solely because the number of tenants is expected to grow. Tenant isolation can be achieved via tenant claims, tenant authorization, per-tenant keys, or data isolation within a shared issuer. Similarly, do not force all identity providers into one issuer if their trust policies and ownership differ significantly.

## 6. Is a single issuer enough for multi-tenant?

**Usually yes.** Multi-tenant does not mean there must be one issuer per tenant.

A shared issuer can issue tokens containing verified tenant context:

```json
{
  "iss": "https://auth.example.com/",
  "sub": "user-1842",
  "aud": ["orders-api"],
  "tid": "acme",
  "scope": "orders:read",
  "exp": 1795400300
}
```

`tid` is an application-convention claim, not a mandatory JWT registered claim. The issuer should only populate the tenant after verifying the user/client has membership or permission to operate in that tenant.

The Resource Server needs to:

1. Verify the signature and issuer.
2. Check that audience matches the current API.
3. Check that the signed tenant claim matches the verified tenant context of the request.
4. Check scope/role and resource permissions.
5. Apply tenant filters in the repository/database or appropriate row-level security.

Per-tenant signing keys can be used within a shared issuer to increase key isolation, though this complicates the key registry/JWKS and rotation. A separate issuer per tenant should only be chosen when a tenant has sufficiently independent trust domain, ownership, compliance, or lifecycle needs to warrant that boundary.

### 6.1. When should issuers be separated by tenant?

Consider a dedicated issuer if a tenant:

- Operates its own identity provider or manages its own signing keys.
- Has distinct regulatory/data residency or assurance requirements.
- Requires complete independence for client registration, MFA, token policy, and incident response.
- Has a dedicated federation contract with its own system.
- Needs to terminate trust or migrate identities without affecting other tenants.

Do not split issuers just to handle data access control. Tenant authorization and data isolation remain the responsibility of the API/database even when each tenant has its own issuer.

## 7. How does a Resource Server accept multiple issuers?

A Resource Server must maintain an **issuer allowlist** and a dedicated validator per issuer. One design approach:

```yaml
# Illustrative pseudoconfig, not a default Spring schema.
security:
  trusted-issuers:
    - issuer: https://login.corp.example/
      jwks-uri: https://login.corp.example/.well-known/jwks.json
      audiences: [orders-api]
      token-profile: employee-access-token
    - issuer: https://identity.partner.example/
      jwks-uri: https://identity.partner.example/oauth2/jwks
      audiences: [orders-api]
      token-profile: partner-access-token
```

This is a conceptual configuration. Production requires schema validation, TLS, secret/config management, startup checks, and clear per-issuer policies.

For each issuer, define:

- Exact Issuer URI.
- Permitted JWKS URI or trust metadata.
- Algorithm/key type allowlist.
- Permitted audiences.
- Token type/profile and required claims.
- Scope/role mapping.
- Subject namespace and mapping to internal principals.
- Tenant/organization mapping.
- Clock skew, token lifetime, and revocation behavior.
- Timeout, cache, retry, and observability policies.

Do not use one overly broad validator just because multiple issuers share a single audience. If issuer A issues tokens under an employee profile and issuer B issues tokens under a partner profile, the API must apply the matching validator and authorization mapping for each profile.

## 8. Safely selecting the issuer on incoming requests

The Resource Server must determine which issuer a token belongs to without creating attacker-controlled dynamic trust.

There are several approaches:

### 8.1. Select by endpoint/route or trust context

For example, `/employee-api/**` accepts only the corporate issuer, while `/partner-api/**` accepts only the partner issuer. This is easy to reason about when the API surface and trust domains are clearly separated.

### 8.2. Select from the issuer claim, strictly within a static allowlist

For an endpoint accepting multiple issuers, a library can read `iss` from the unverified token as an **untrusted selector**, then choose the corresponding validator from a pre-configured list of issuers. Afterward, it must verify the signature using that issuer's key set and verify that `iss` matches exactly.

Rules:

1. Never use an unverified `iss` to fetch metadata/JWKS from an arbitrary URL.
2. Only map the `iss` value to an issuer already present in the allowlist.
3. Use configured JWKS URIs or pinned/trusted metadata per policy.
4. Verify the signature and re-check `iss`, `aud`, `exp`, `nbf`, and token profile.
5. If no issuer matches, reject the token.

### 8.3. Avoid dynamic issuer discovery

Never build a `JwtDecoder` by taking an arbitrary `iss` from a request and automatically calling its discovery URL. An attacker can set the issuer to an internal URL, a malicious metadata endpoint, or a domain they control, turning the Resource Server into an SSRF client or tricking the API into trusting attacker-supplied keys.

If the system onboards new issuers, that must be a separate administrative workflow: verify ownership/domain, review metadata, pin trust configuration, check keys and policies, and only then add the issuer to the allowlist.

## 9. Identity mapping: `sub` is not necessarily globally unique

Within one issuer, `sub` is typically the subject identifier inside that issuer's namespace. When there are multiple issuers, the same `sub` value can belong to two different identities.

Example:

| Issuer | `sub` | Meaning |
|---|---|---|
| Corporate | `12345` | Employee A |
| Partner | `12345` | Partner User B |

If the application uses `sub=12345` alone as a primary key, two identities can be conflated. An internal principal should be identified at minimum by the pair:

```text
(identity_issuer, subject)
```

Or mapped to an internal immutable principal ID after verifying issuer/subject. Clearly specify:

- Account linking requires appropriate verification and consent.
- Whether a single user with multiple identity providers can be linked.
- Email should not be treated as an immutable identifier key.
- When an issuer changes subject formats, mapping migrations must be controlled.
- Disabling one issuer must not accidentally lock or grant access to identities from another issuer.
- Audits must retain issuer context to trace the identity's origin.

Never automatically merge two accounts solely because email or `sub` matches.

## 10. Scopes, roles, and authorization with multiple issuers

Multiple issuers can use the same scope string with different meanings. For example, `admin` at an internal issuer may mean system administrator, whereas `admin` at a partner issuer means only partner-organization administrator.

Standardize into an **internal permission model**:

```text
(issuer, token_profile, external_scope/role)
                |
                v
       trusted mapping policy
                |
                v
       internal permission
                |
                v
     resource + tenant authorization
```

Mapping example:

| Issuer/profile | External claim | Internal permission |
|---|---|---|
| Corporate employee | `orders:read` | `ORDER_READ` |
| Partner access token | `partner.orders.view` | `ORDER_READ_PARTNER` |
| Corporate admin | `system:users:manage` | `USER_ADMIN` |
| Partner admin | `organization:members:manage` | `PARTNER_MEMBER_ADMIN` |

Do not map every `admin` or `read` to the same internal permission. Mappings must be bound to the issuer/profile and reviewed whenever an issuer changes claims.

Final authorization still requires checking tenant, object ownership, relationships, business state, and actor/delegation. A valid token does not mean every action is permitted.

## 11. Token exchange when crossing trust boundaries

If an API receives a token from issuer A but needs to call a service that only trusts issuer B, do not blindly forward token A. You can use OAuth 2.0 Token Exchange (RFC 8693) or a supported federation flow to obtain a token intended for the target resource.

Example:

1. Gateway receives a token from corporate issuer A.
2. Gateway verifies token A against the allowlist.
3. Gateway identifies the route to `orders-api`.
4. The STS is configured to trust issuer A and allows the Gateway to exchange the subject token.
5. The STS issues token B with audience `orders-api`, limited scope, and clear subject/actor semantics.
6. Orders API only trusts issuer B and verifies token B.

Token exchange does not automatically bridge two issuers. The STS must have a trust policy verifying the subject token, actor/client, target audience, scope, and delegation. Never decode token A yourself and re-sign claims under issuer B; only the Authorization Server/STS is permitted to issue new tokens.

If the target service can directly trust issuer A with appropriate policies, exchange may not be necessary. The decision depends on trust boundaries, token profiles, and blast radius reduction requirements.

## 12. Availability, key rotation, and revocation per issuer

Multiple issuers introduce multiple dependencies and operational states:

- Discovery/JWKS endpoints can suffer independent outages.
- Each issuer has different rotation and overlap schedules.
- Token lifetimes, revocation, and introspection caches can differ.
- Certificate/TLS trust and client authentication can expire at different times.
- One issuer can return 429/5xx while other issuers continue operating normally.

The Resource Server must cache JWKS by issuer namespace and never mix keys across issuers. When encountering an unknown `kid`, refresh only the JWKS of the selected issuer with bounded limits. Do not allow one failing issuer to corrupt the entire cache or cause tokens from another issuer to be accepted.

For opaque tokens, each issuer may have its own introspection endpoint and client credentials. Timeouts or introspection errors for issuer A must be classified as a dependency failure; never retry token A against issuer B's endpoint as a fallback.

For JWTs, offline verification reduces runtime dependencies, but revocation can be slow. Choose token lifetimes, denylists/status services, caches, and emergency key revocation based on risk. Multiple issuers do not automatically create revocation isolation if all share the same signing key or unsegregated token state.

## 13. Migrating from one issuer to multiple issuers

Migration should proceed in phases and support rollback.

### Phase 1: build inventory

- List clients, APIs, grant types, audiences, scopes, and token profiles.
- Identify identity sources and ownership of each group.
- Document claim mappings, subject namespaces, and tenant models.
- Identify which APIs currently trust the existing issuer and how they fetch JWKS/introspection.

### Phase 2: establish the new trust policy

- Select the new issuer and verify its issuer URI/domain.
- Configure client registration, key management, JWKS/discovery, and token lifetimes.
- Define audience, scope, subject mapping, and tenant mapping.
- Author policies so APIs accept only the required issuers.

### Phase 3: bounded parallel support

- Add the new issuer to the allowlist for the right APIs/clients.
- Test old and new tokens through the real filter chain.
- Ensure `sub` is never conflated across issuers.
- Do not open all APIs to all issuers just to make migration easier.
- Monitor 401/403 rates, audience mismatches, issuer mismatches, and latency.

### Phase 4: migrate clients and narrow trust

- Migrate each client group to the new issuer.
- Monitor token issuance and usage; confirm no flows still depend on the old issuer.
- Wait for old tokens to expire or revoke them per policy.
- Remove the old issuer from APIs that no longer need it.
- Delete old clients/secrets/keys according to lifecycle and retention procedures.

### Phase 5: post-migration verification

- Negative test: old issuer is rejected at migrated APIs.
- Positive test: new issuer works properly.
- Rollback test: can revert to previous state within allowed time without expanding trust beyond plan.
- Check logs/audits and dashboards for token leaks.
- Update runbooks, ownership, and incident contacts.

Do not keep both issuers accepted indefinitely if the migration goal is to retire the old trust. Each phase needs an end date and an owner.

## 14. Test matrix for single/multi-issuer decisions

| Test case | Setup | Expected result |
|---|---|---|
| Token from permitted issuer | Valid signature, issuer, audience, and profile | Passes authentication |
| Token from non-allowlisted issuer | Signature may be valid, but issuer is untrusted | 401 |
| Issuer A token sent to endpoint accepting only B | Route trust policy only allows B | 401 |
| Forged `iss` pointing to attacker URL | Not in allowlist | Rejected, no URL fetched |
| Issuer A and B share same `sub` | Two different identities | Principals not conflated |
| Same audience, different issuer | Only configured issuer is accepted | Issuer validation remains mandatory |
| Wrong audience token | Valid issuer, but `aud` omits API | 401 |
| Right issuer token missing scope | Verified token | 403 |
| Tenant claim mismatch | Tenant in token differs from request context | 403/404 per policy |
| Issuer A JWKS timeout | Issuer B stays operational | Does not affect B's trust/cache |
| Unknown `kid` in issuer A | Bounded refresh for A | Does not try B's key set |
| Opaque token A sent to introspection B | Token does not belong to B | Inactive or rejected per contract |
| Token exchange A → B | STS policy permits subject/actor/target | New token has right audience/scope |
| Old issuer post-migration | API has removed old trust | Rejected |
| New issuer during rollout | API configured with new trust | Works properly |
| Telemetry | Requests from multiple issuers | Metrics carry valid issuer class, no sensitive tokens/subjects |

Tests must pass through a real Resource Server/Gateway with JWTs signed by test keys or opaque tokens via a test introspection endpoint. Mock principals can test authorization mapping, but do not prove issuer discovery, signature verification, or JWKS isolation.

## 15. Decision and operations checklist

1. **Identify trust domains:** do user/workload groups share the same owner, lifecycle, assurance, and policies?
2. **Choose boundaries:** one shared issuer, multiple issuers, or hybrid model; document rationale.
3. **Standardize token profiles:** `iss`, `aud`, token type, scope, claim semantics, and lifetime.
4. **Design identity mapping:** subjects must be tied to issuer; account linking has a clear workflow.
5. **Restrict issuer trust:** static allowlist, trusted metadata/JWKS URIs, no dynamic discovery from requests.
6. **Isolate keys/caches:** JWKS and introspection clients per issuer; never mix trust contexts.
7. **Authorization mapping:** external scopes/roles mapped per issuer/profile, then check tenant and resource.
8. **Choose token exchange when needed:** only an STS may bridge trust domains and issue new tokens.
9. **Define SLOs/incidents:** availability, rotation, revocation, outages, and owners per issuer.
10. **Test negative cases:** unknown issuer, wrong audience, subject collision, tenant mismatch, JWKS outage, and token substitution.
11. **Bounded migration:** roll out per client/API, with a deadline to remove old trust and a rollback plan.
12. **Audit and observability:** track issuer class, outcome, and reason; never log tokens, refresh tokens, or sensitive raw claims.

**Core principle:** Choose a single issuer when applications share one trust domain and identity policy; choose multiple issuers when governance, assurance, compliance, or ownership boundaries are genuinely independent. Whichever model you choose, the Resource Server must still verify the exact issuer, audience, token profile, and resource permissions. The number of issuers does not replace authorization and tenant isolation.

### Standard reference documents

- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): roles of Authorization Server, client, resource owner, and resource server.
- [RFC 8414 — OAuth 2.0 Authorization Server Metadata](https://www.rfc-editor.org/rfc/rfc8414): discovery metadata and issuer configuration.
- [OpenID Connect Discovery 1.0](https://openid.net/specs/openid-connect-discovery-1_0.html): issuer and provider metadata in OIDC.
- [RFC 7519 — JSON Web Token (JWT)](https://www.rfc-editor.org/rfc/rfc7519): `iss`, `sub`, `aud`, and JWT claims.
- [RFC 7517 — JSON Web Key (JWK)](https://www.rfc-editor.org/rfc/rfc7517): JWK/JWKS and key publication.
- [RFC 8725 — JSON Web Token Best Current Practices](https://www.rfc-editor.org/rfc/rfc8725): issuer/audience validation and preventing JWT confusion.
- [RFC 8693 — OAuth 2.0 Token Exchange](https://www.rfc-editor.org/rfc/rfc8693): exchanging tokens across resource/trust boundaries.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): checking opaque token status.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): modern OAuth 2.0 security recommendations.
