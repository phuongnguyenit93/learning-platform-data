# Audience restriction: Restricting tokens to the exact receiving service in microservices

## 1. What is audience restriction and what problem does it solve?

**Audience restriction** is the principle of restricting a credential/token to **its intended recipients** (*intended audience*). In a microservices system, every protected API must verify that an access token was issued **for that specific resource server/API**, not merely that it carries a valid signature from a trusted issuer.

In a JSON Web Token (JWT), the **`aud` (audience)** claim represents one or more recipient identifiers. Example token issued for a reporting service:

```json
{
  "iss": "https://identity.example.test/",
  "sub": "user-18",
  "aud": "urn:service:reports-api",
  "scope": "report:read",
  "exp": 1795855200
}
```

`reports-api` may accept this token **after** verifying signature, issuer, audience, expiry, token type, subject, and other conditions. However, `billing-api` **must reject** the token if its audience is only `urn:service:reports-api`, even when the token is unexpired and the issuer is a shared IdP.

> **Core point:** A cryptographically valid access token **does not mean** it is valid at every API. `aud` restricts **where the credential may be used**, while business policy decides **who may do what on which resource**.

This content belongs to the **Microservices** chapter of the **SECURITY_AUTHORIZATION_FUNDAMENTALS** module. The broader goal of the module is authorization by **subject – action – resource – context**, combining RBAC/ABAC, object/tenant permissions, server-side decisions, policy management, auditing, and access vulnerability testing.

### Learning objectives

After this lesson, learners can:

1. Distinguish audience, issuer, subject, scope, client, token type, and resource owner.
2. Explain how **token substitution/confused deputy** occurs if a service ignores `aud`.
3. Design **exact audience identifiers** for each API and verify them at the resource server.
4. Choose how to handle the call chain **Browser → BFF/Gateway → Service A → Service B**.
5. Distinguish **token relay**, **token exchange/downscoping**, **client credentials**, and **on-behalf-of**.
6. Avoid confusing **ID tokens**, access tokens, opaque tokens, and multi-audience JWTs.
7. Separate audience restriction from **role/scope/tenant/object/field authorization**.
8. Design TypeScript implementations, PEP/PDP checks, observability, and negative tests.

## 2. Concepts that must not be conflated

| Attribute | Question answered | Example | Does not prove on its own |
| --- | --- | --- | --- |
| `iss` (*issuer*) | Who issued the token? | `https://identity.example.test/` | Token was issued for the current API |
| `aud` (*audience*) | Who is the token intended for? | `urn:service:billing-api` | User has permission to view a specific invoice |
| `sub` (*subject*) | Which subject does the token refer to? | `user-18` or service principal | Subject is the actual caller without binding |
| `scope`/permissions | Which action scope does the token declare? | `invoice:read` | API received right audience; object ACL is valid |
| `client_id` / `azp` | Which client is associated per issuance profile? | `web-bff` | Client is the target resource server |
| `exp`, `nbf`, `iat` | When is the token valid? | Unix timestamp | Permission has not been revoked per policy |
| `jti` | Token identifier | `tok-91` | Token can only be used once |
| `cnf` | Key/holder binding info (if profile supports) | JWK thumbprint, cert binding | Business permission on object |
| Tenant claim | Which tenant/scope does the token refer to? | `T1` | Object does not belong to another tenant |
| Resource ID | Object being requested | `INV-42` | Caller has permission on that object |

**Audience is not a role.** A user may have role `editor@T1`, yet a token with `aud=reports-api` must not be used at `billing-api`. Conversely, a token with `aud=billing-api` is not enough to read `INV-90@T2` just because the audience matches.

### Access token differs from ID token

- An OpenID Connect **ID token** is primarily intended for the **OAuth/OIDC client** (relying party) to confirm the authentication event and user info per profile; `aud` is usually the **client ID**.
- An **Access token** is intended for the **resource server** granted access; `aud` indicates the resource API or resource identifier for which the authorization server issued the token.
- An ID token with a valid signature and user subject **must not be used in place of an access token** to call a backend simply because it shares the same issuer.
- With **opaque access tokens**, `aud` may not be directly readable; the resource server must use **introspection/validation at a trusted source**, checking intended audience and token state per the issuer contract.

Systems have their own token profiles; do not guess token types simply by whether it "has three dot-separated segments" or contains `sub`. Use trusted profiles/metadata and restrict which credential types the API accepts.

## 3. Scenario: Reports token reused at Billing

Suppose there are three services:

```text
Browser / BFF
    |
    | Access token T_REPORTS: aud=urn:service:reports-api
    v
Reports API
    |
    | Internal call to Billing API to fetch invoice summary
    v
Billing API
```

If Reports API **forwards unchanged** `Authorization: Bearer T_REPORTS` to Billing, a Billing API that only checks signature and `iss` might accept a token **not meant for it**. Billing then suffers **token substitution**: a token issued under a lower-trust scope is used as a credential for another resource server.

```mermaid
sequenceDiagram
    actor U as User / Browser
    participant R as Reports API
    participant B as Billing API
    participant I as Identity/STS
    U->>R: Bearer T_REPORTS (aud=reports-api)
    R->>R: Check iss, aud, expiry, scope, object
    R->>B: Bearer T_REPORTS (wrong audience)
    B-->>R: 401 invalid_token / wrong_audience
    R->>I: Controlled token exchange (if permitted)
    I-->>R: T_BILLING, aud=billing-api, narrow scope
    R->>B: Bearer T_BILLING (correct audience)
    B->>B: Check token + invoice/object/tenant permissions
    B-->>R: Scoped data or DENY
```

**A wrong-audience error does not automatically entitle a service to exchange tokens.** Exchange requires a policy allowing Reports to call Billing, validating issuer, actor/delegation, target audience, requested scope, and source permissions; if policy forbids it, stop there.

## 4. Audience restriction and the least privilege principle

Consider three questions:

```text
Whom do I trust to issue tokens?
  → issuer trust, key/metadata, token type

Was the token issued for me?
  → audience restriction

Is the action on this resource permitted?
  → RBAC/ABAC/object/tenant/SoD/context authorization
```

Audience restriction is the **barrier between services**, while business authorization is the **barrier between actions/resources inside a service**. They complement rather than exclude each other.

| Check | Reports Token at Reports | Reports Token at Billing |
| --- | --- | --- |
| Signature and trusted issuer | May be valid | May be valid |
| Token unexpired | May be valid | May be valid |
| `aud` matches service | **Valid** | **Invalid** |
| `scope` for business action | Still needs evaluation | Must not proceed after audience mismatch |
| Tenant/object authorization | Mandatory | Must not run action if audience is wrong |

**Do not design** a system-wide audience like `aud=all-services` just so every service can easily accept the same token. It expands the blast radius when a credential leaks or a service is compromised. If multi-audience tokens are needed, there must be an **explicit rationale, issuer policy, trust boundary, and specific controls** — never by default.

## 5. Audience identifiers: who decides and how to compare

An audience identifier can be a URI or a unique string identifier in the system:

```text
urn:service:catalog-api
urn:service:billing-api
https://api.example.test/reports
api://payments-resource
```

There is no rule requiring every audience to be a callable URL. What matters is that **the authorization server and each resource server agree on an exact identifier**, governed as security configuration.

### Verification rules

1. The API holds a **trusted configured list of audiences**, never read from the request.
2. Check `aud` using **exact profile semantics**: JWT allows a string or an array of strings.
3. Do not use `startsWith`, substrings, globs, or overly broad regexes to decide "close enough".
4. Do not arbitrarily normalize URIs by stripping paths, domain suffixes, or slashes; if a profile defines normalization, perform it **consistently and under review**.
5. Do not replace expected audience with `Host`, `Origin`, `X-Forwarded-Host`, or a client-declared URL.
6. Tokens missing `aud` must not be accepted by default at APIs requiring audience restriction.

Wrong example:

```ts
// WRONG: billing-api would easily accept tokens for billing-api-admin/backup.
if (token.aud.toString().includes("billing-api")) {
  allow();
}
```

Correct model example:

```ts
const BILLING_AUDIENCE = "urn:service:billing-api";

function audienceMatches(
  aud: unknown,
  expected: string,
): boolean {
  if (typeof aud === "string") return aud === expected;
  if (Array.isArray(aud)) {
    return aud.length > 0 &&
      aud.every(v => typeof v === "string") &&
      aud.includes(expected);
  }
  return false;
}
```

This is **only an audience comparison helper**, not a secure JWT verifier. Production must verify signature/issuer/algorithm/token type/time and other claims using a standard library.

### When `aud` is an array

A JWT can carry `aud: ["urn:service:billing-api","urn:service:reports-api"]`; in that case, both are in the intended recipients set at the claim level. However, **an API should only accept multi-audience per an approved issuance policy**. For sensitive endpoints, require a single audience solely for that API to limit token reuse.

Do not take an **ID token**'s `aud` (typically the client ID) as proof it was issued for Billing API.

## 6. `scope` and audience are two independent dimensions

A token may contain:

```json
{
  "iss": "https://identity.example.test/",
  "aud": "urn:service:billing-api",
  "scope": "invoice:read invoice:export"
}
```

In OAuth 2.0, `scope` expresses the granted scope agreed among authorization server, client, and resource server; scope names and interpretations depend on the API. **`scope` does not identify the receiving service.** Conversely, `aud` does not mean all actions in the API are allowed.

An example policy:

```text
canExportInvoice =
  validAccessToken
  AND trustedIssuer
  AND audContains("urn:service:billing-api")
  AND hasScope("invoice:export")
  AND membershipActive(subject, verifiedTenant)
  AND invoice.tenantId == verifiedTenant
  AND invoice.status == approved
  AND objectACLAllowsExport(subject, invoice)
  AND noMandatoryDeny
```

Many systems have their own RBAC/permissions instead of `scope`; what must be maintained is **right audience** and **right business decision**. If a JWT has `"scope":"admin"` but Billing does not define that scope or forbids the action, never grant access based on an unfamiliar string.

## 7. Actor, workload, and resource in service-to-service calls

An internal request does not just have "a user ID". Separate:

| Concept | Example | Meaning |
| --- | --- | --- |
| User/root actor | `user-18` | User requesting the action |
| Calling service | `reports-api` | Workload actually establishing the connection |
| Receiving service | `billing-api` | Audience to verify |
| Delegation/on-behalf-of | Reports' right to run a step for user | Has its own policy/scope/lifetime |
| Effective subject | User or service principal per use case | Verified input to PDP |
| Resource | `INV-42@T1` | Business object in Billing |

Do not swap `sub=user-18` for `sub=reports-api` and assume the token still proves the user's permissions. Nor can a service send `X-User-ID: user-18` to use as a credential if the header lacks trusted binding/provenance.

### Two common service call patterns

**User-delegated/on-behalf-of:** Reports needs Billing to read data for `user-18`; STS issues a token with Billing audience per policy, possibly carrying actor/delegation context or a trusted reference. Billing still checks `user-18`'s permissions on the real invoice.

**Machine-to-machine:** Scheduler service runs a separately granted system task, using client credentials/capabilities with the workload's `sub` or client principal and `aud=billing-api`. Do not pretend this is `user-18` if the user did not request it; automation/SoD policies must be separate.

## 8. Token forwarding: why is it dangerous?

**Token forwarding** is when Service A sends the exact access token it received to Service B. It can be validly designed **only when** the token was actually issued for the relevant audiences and the trust/delegation model permits it. With a single-audience `aud=A` token, forwarding it to B is wrong.

```mermaid
flowchart LR
    U["User / BFF"] -->|"Token aud=A"| A["Service A"]
    A -.->|"Forward token aud=A"| B["Service B"]
    B -->|"Check aud=B: DENY"| D["No business action"]
    A -->|"Trusted exchange / STS"| I["Issuer / STS"]
    I -->|"Token aud=B, narrow scope"| A
    A -->|"Token aud=B"| B
```

**Consequences of skipping audience restriction:**

- A token leaked from Service A can be tried against other services sharing the issuer.
- A compromised Service A can access B under the user's identity even though the user never intended to send the token to B.
- Scope/tenant policies of one API can be misinterpreted by another API.
- A gateway doing generic token checks can create a **confused deputy** when calling privileged internal services.
- Audits lose clarity on "which resource the token was actually issued for" and which delegation paths are valid.

Do not use a token **with many scopes** as an "all-access pass to every service"; scope boundaries and resource audiences must be designed together.

## 9. Trust boundaries across gateway, BFF, and service mesh

A common diagram:

```text
Browser
  │
  ▼
Web BFF / API Gateway
  │
  ├──> Catalog API
  │        └──> Pricing API
  │
  └──> Billing API
           └──> Payments API
```

The **API Gateway** can verify tokens at the edge, but if the backend also has internal call paths or the gateway is misconfigured, a resource server must not implicitly assume "came through gateway equals authorized". Systems may trust the gateway under an explicit contract (token exchange, mTLS, and signed forwarded identity), yet must still verify audience/identity/scope at the designed **trust boundary** and protect business logic at the domain boundary.

**Service mesh mTLS** proves which workload opened the connection (when mesh identity is properly configured); it does not prove the user token was issued for Billing, nor does it prove permission to read `INV-42`. mTLS and audience restriction are two distinct layers.

| Layer | Proves | Still needed |
| --- | --- | --- |
| Browser login / BFF session | User authenticated with the web app | Business authorization |
| Gateway JWT validation | Token valid for gateway-configured audience | Downstream policies and scope forwarding |
| Mesh mTLS | Calling workload/service identity | User delegation, token audience if any, object permissions |
| Billing JWT validator | Token issued for Billing | Role/tenant/invoice/field/SoD |
| Database/owner PEP | Action granted on real object | State/field/version at commit |

### BFF should not return broad access tokens to the browser

A BFF can keep tokens/refresh credentials on the server and use a protected session cookie with the browser. When the BFF calls Billing or Reports, it obtains **tokens with the right audience** and returns only permitted data to the browser. A BFF session cookie is not an access token for every microservice.

## 10. When token exchange and downscoping are needed

For multi-service flows, a **Security Token Service (STS)** can issue new credentials restricting audience and scope. OAuth 2.0 Token Exchange (RFC 8693) describes a standard mechanism for exchanging tokens when supported by the authorization server and profile; OAuth 2.0 Resource Indicators (RFC 8707) can help clients specify the desired resource API.

Conceptual example:

```http
POST /oauth2/token
Content-Type: application/x-www-form-urlencoded
Authorization: Basic <client-auth-placeholder>

grant_type=urn:ietf:params:oauth:grant-type:token-exchange&
subject_token=<T_REPORTS_PLACEHOLDER>&
subject_token_type=urn:ietf:params:oauth:token-type:access_token&
audience=urn:service:billing-api&
scope=invoice:read
```

**This is only a protocol example**: parameter support, client authentication, subject/actor token types, and specific policies depend on the authorization server. A client **is not automatically permitted** to request `audience=billing-api`; the STS must verify the client/requester, source token, delegation, new scope, and target resource policy.

### Permissions must not expand via exchange

```text
Source: T_REPORTS for Reports, read report permission.
Request: a Billing token with invoice:delete, payment:release.

Without explicit delegation/trust policy:
  => STS denies. Do not make broader scopes valid.
```

Sometimes the source token does not directly carry B's scope (e.g., Reports has a composite entitlement `report:read` while Billing needs `invoice:summary:read`). In that case, the STS must have a **reviewed mapping/delegation policy** to issue B's scope; never perform naive scope-string comparisons and arbitrarily add permissions.

### New token needs the target audience

```json
{
  "iss": "https://identity.example.test/",
  "sub": "user-18",
  "aud": "urn:service:billing-api",
  "scope": "invoice:summary:read",
  "exp": 1795855500,
  "act": {"sub": "urn:service:reports-api"}
}
```

`act` here is an **illustrative actor claim** in a supporting profile; having this claim does not by itself prove the entire chain or SoD. Billing must verify a trusted issuing authority, token profile, audience, scope, impersonation/delegation constraints, and tenant/object. Never let clients craft JSON containing `act` and treat it as evidence.

## 11. Client credentials and "service tokens" do not represent users

When a cron/worker needs to run an independent job, it can use OAuth client credentials or workload identity to obtain an access token **with the audience of the API it needs to call**. Example:

```text
scheduled-reconciliation (workload)
    ├── credential: authenticated workload identity
    ├── request token: aud=urn:service:billing-api
    └── scope: reconciliation:read (separately granted)
```

There is no reason this machine token should have `invoice:approve` just because the service runs in a trusted cluster. Business policy must enforce tenant, batch, object, purpose, approval, and audit restrictions as needed.

| Case | Valid authorization approach | Mistake |
| --- | --- | --- |
| User views invoice via Reports | User-delegated token for Billing with narrow scope | Forwarding token `aud=Reports` |
| Periodic reconciliation worker | Service principal + automation policy | Faking `sub=user-admin` |
| Support impersonates user | Separately verified impersonation credential | Trusting self-sent `X-Impersonate-User` |
| Gateway calls Pricing for Catalog | Pricing workload audience and appropriate logic | Using a cluster-wide token |

## 12. Audience restriction does not replace tenant, object, and field authorization

Suppose Billing verified `aud=urn:service:billing-api`, but the request is:

```http
GET /tenants/T2/invoices/INV-90
Authorization: Bearer <valid-token-for-billing>
```

The actor only has `finance_viewer@T1`. A matching audience still **must not** return tenant T2's invoice. The API must verify **active tenant membership**, the real invoice, object ACL, state, field permissions, and context; a token with scope `invoice:read` does not grant access to every invoice either.

| Control | Example |
| --- | --- |
| Audience | Token is solely for Billing API |
| Function | `invoice:read`, does not imply `invoice:export` |
| Tenant | `Role@T1` cannot be used on `object@T2` |
| Object | Only invoices shared via owner/team/ACL |
| Field | Do not expose `bankAccount`, `internalNotes` by default |
| SoD | Creator cannot self-approve per policy |
| Context | MFA, purpose, session validity, and policy revision |

**BOLA/IDOR** still occurs if a service receives a right-audience token but queries only by `invoiceId`, ignoring tenant/owner. **BFLA** still occurs if a right-audience token is used and the API only checks login before calling `payment:release`.

## 13. Designing an audience catalog for a microservices system

A catalog helps service owners and the IdP agree on audiences per **resource server**, independent of arbitrary endpoint names:

| Resource server | Suggested Audience ID | Action group (illustrative) |
| --- | --- | --- |
| Catalog API | `urn:service:catalog-api` | `product:read`, `product:update` |
| Reports API | `urn:service:reports-api` | `report:read`, `report:export` |
| Billing API | `urn:service:billing-api` | `invoice:read`, `invoice:approve` |
| Payments API | `urn:service:payments-api` | `payment:read`, `payment:release` |
| Identity Administration API | `urn:service:identity-admin-api` | `role:grant`, `policy:manage` |

**Never use a token with audience Reports to call Billing just because they share a tenant or namespace.** Token security between services does not automatically improve just by splitting every endpoint into its own audience; choose a meaningful granularity based on **trust boundaries, issuer policy, scopes, and blast radius**.

### API gateway and microservices in the same logical resource boundary?

In some architectures, the gateway is the sole OAuth resource server, while backends receive **short-lived identity assertions** or workload tokens from the gateway. In that setup, audits and PEPs must prove:

1. The gateway verifies the token's audience **for the gateway** per the issuer contract.
2. The gateway issues internal credentials **only for the target service**, with controlled issuer/trust/keys and TTL.
3. Backends do not accept internet-client-supplied actor/tenant headers; network paths and workload identities are locked down.
4. Backends enforce **business authorization** over actions/objects/tenants/fields, rather than merely trusting the gateway authenticated the user.
5. If a backend directly accepts external access tokens, it still checks tokens **matching its own audience** per profile.

Do not insist "every backend must check `aud=backend-name`" if the system has **one logical resource server** with a differently designed trust boundary. However, clearly document which credentials are accepted at each boundary and why.

## 14. Multi-audience tokens and trade-offs

JWT `aud` can be a string or an array. Using multiple audiences is not syntactically invalid, but it allows one token to be presented in multiple places:

```json
{
  "iss": "https://identity.example.test/",
  "sub": "user-18",
  "aud": [
    "urn:service:reports-api",
    "urn:service:billing-api"
  ],
  "scope": "report:read invoice:summary:read"
}
```

| Design | Advantages | Risks |
| --- | --- | --- |
| **Single-audience** token per API | Isolates where tokens work; clear permissions | Requires exchange/credential management across multiple APIs |
| Intentional multi-audience token | Reduces credential requests in some flows | Token leaked at A can be used at B within issuance scope |
| Composite audience for shared trust boundary | Fits gateway as a logical resource server | Needs independent downstream credentials/policies |
| Overbroad audience like `any`/wildcard | Easy initial configuration | Expands blast radius, hard to audit and restrict |

If choosing multi-audience, enforce **issuer consent/policy**, separated scopes, appropriately short lifetimes, downstream checks, sender-constrained tokens if required by threat model, and test A's token at B. Never allow B to accept `aud` containing only A or treat a generic `api:access` scope as sufficient for all actions.

### "Single audience only" policy on sensitive APIs

A Billing API may require:

```text
aud must be exactly "urn:service:billing-api"
or an array containing strictly that single value;
arrays containing additional audiences are rejected.
```

This is a **hardening policy** depending on architecture and issuer contract, not a requirement of every JWT. If the issuer legitimately issues array tokens, the resource server must coordinate policy changes rather than arbitrarily breaking the entire system without impact assessment.

## 15. JWT validation pipeline at the resource server

An API must not merely `decode` a JWT and check `aud`. Reference pipeline:

```mermaid
flowchart TD
    A["Bearer token from client"] --> B{"Token format/profile accepted?"}
    B -->|No| X["Do not execute action"]
    B -->|Yes| C["Verify cryptographic signature + trusted key/algorithm"]
    C --> D["Check issuer, exp, nbf and token profile"]
    D --> E{"Audience matches resource server?"}
    E -->|No| X
    E -->|Yes| F["Validate subject/client/delegation context"]
    F --> G["Check scope/function permission"]
    G --> H["Load tenant/object/ACL/state from trusted source"]
    H --> I{"Final PDP PERMIT?"}
    I -->|No| X
    I -->|Yes| J["PEP executes, enforcing field/TOCTOU guards"]
```

Checks can run in middleware/STS/PDP and implementation order depends on the framework, **but no data may be disclosed or side effects created before a valid final decision**.

### Concrete JWT checklist

- **Signature/algorithm:** Only accept algorithms approved by the issuer profile; never accept `alg:none` or algorithms outside the allowlist.
- **Key trust:** Resolve public keys from the configured JWKS endpoint for the trusted issuer; never let the token specify an arbitrary key URL for the verifier to fetch.
- **Issuer:** Verify `iss` matches a trusted issuer; do not accept every issuer that happens to have valid keys.
- **Audience:** Check exact `aud` per resource server and multi-audience policy.
- **Token type:** Prevent ID tokens or tokens from other profiles/issuers from being used as access tokens; verify `typ`/metadata when required by contract.
- **Time:** Verify `exp`, `nbf`, and lifetime/clock skew per profile; require `exp` when needed by the API.
- **Subject/client:** Verify `sub`, caller, `client_id`, delegation/actor claims per use case; never treat those fields as self-authenticating outside the issuer contract.
- **Sender constraint:** If the token uses DPoP or mTLS certificate binding, verify the holder and proof for the current request.
- **Status/revocation:** Self-contained JWTs are not automatically revoked when roles or sessions change; enforce freshness/introspection/epoch policies.
- **Business policy:** Verify scope, tenant, object, ACL, state, field, SoD, MFA, and context at the proper points.

## 16. TypeScript: validating JWTs with a library instead of manual parsing

TypeScript example using the `jose` library illustrating an **access token JWT profile** with `typ=at+jwt`, RS256 signature, issuer, and a single Billing audience. This is an **illustrative pattern to adapt to your actual issuer**, not a production security guarantee.

```ts
import { createRemoteJWKSet, jwtVerify } from "jose";
import type { JWTPayload } from "jose";

const ISSUER = "https://identity.example.test/";
const EXPECTED_AUDIENCE = "urn:service:billing-api";

// Fixed URL in trusted config; NEVER taken from JWT header/payload.
const jwks = createRemoteJWKSet(
  new URL("https://identity.example.test/.well-known/jwks.json")
);

type VerifiedBillingToken = {
  subjectId: string;
  issuer: string;
  audience: string;
  scopes: ReadonlySet<string>;
  tokenExpiresAt: number;
};

function requireSingleAudience(
  aud: JWTPayload["aud"],
): void {
  if (typeof aud === "string") {
    if (aud !== EXPECTED_AUDIENCE) throw new Error("wrong-audience");
    return;
  }
  if (Array.isArray(aud) && aud.length === 1 &&
      aud[0] === EXPECTED_AUDIENCE) {
    return;
  }
  throw new Error("wrong-or-multiple-audiences");
}

async function verifyBillingAccessToken(
  rawToken: string,
): Promise<VerifiedBillingToken> {
  const { payload, protectedHeader } = await jwtVerify(rawToken, jwks, {
    issuer: ISSUER,
    audience: EXPECTED_AUDIENCE,
    algorithms: ["RS256"],
    clockTolerance: 10, // seconds; only if policy permits this skew.
  });

  // Illustrative profile requires typ; must align with issuing STS.
  if (protectedHeader.typ !== "at+jwt") {
    throw new Error("unexpected-token-type");
  }
  requireSingleAudience(payload.aud);

  if (typeof payload.sub !== "string" || payload.sub.length === 0 ||
      typeof payload.exp !== "number" || !Number.isFinite(payload.exp)) {
    throw new Error("missing-required-access-token-claims");
  }
  if (typeof payload.scope !== "string") {
    throw new Error("invalid-scope-claim");
  }
  const scopes = new Set(payload.scope.split(" ").filter(Boolean));
  return {
    subjectId: payload.sub,
    issuer: ISSUER,
    audience: EXPECTED_AUDIENCE,
    scopes,
    tokenExpiresAt: payload.exp,
  };
}
```

**Limitations of the example:**

1. Verify code/functionality against your intended `jose` version and real IdP metadata; this does not claim all OAuth access tokens use RS256 or `typ=at+jwt`.
2. JWKS URL/issuer are **pinned configuration**; deploy HTTPS and key rotation, and verify issuer/JWKS selection in multi-issuer environments.
3. The code does not verify `client_id`, `act`, DPoP/mTLS, delegation, or tenant claims; add them from authoritative sources if required by policy.
4. `scope` must be mapped to an **action determined by the handler**, never taken from the request body.
5. A valid JWT may still need to be rejected when the session/grant/membership has been revoked.
6. If the profile permits multi-recipient `aud`, do not use `requireSingleAudience`—build a controlled multi-audience policy instead. **Never disable audience checking entirely** just to support arrays.

### Why is `decodeJwt` insufficient?

```ts
// WRONG: decoding payload only without verifying origin/signature.
const payload = JSON.parse(
  Buffer.from(rawToken.split(".")[1], "base64url").toString("utf8")
);
if (payload.aud === EXPECTED_AUDIENCE) allow();
```

An attacker can forge a payload with any desired `aud` if the signature is not verified. Never write a custom regex/base64 JWT verifier; use a mature library configured with the right issuer/keys/profile.

## 17. TypeScript: PEP at the handler after verifying audience

Suppose `verifyBillingAccessToken` is called in auth middleware, and the action is determined by the actual route:

```ts
type BusinessAction = "invoice:read" | "invoice:export";

type VerifiedTenantContext = {
  actorId: string;
  tenantId: string;
  active: boolean;
  permittedActions: ReadonlySet<BusinessAction>;
};

type Invoice = {
  id: string;
  tenantId: string;
  status: "draft" | "approved" | "deleted";
  classification: "internal" | "restricted";
};

function decideBillingAction(
  token: VerifiedBillingToken,
  tenant: VerifiedTenantContext,
  action: BusinessAction,
  invoice: Invoice | null,
): "PERMIT" | "DENY" {
  if (tenant.actorId !== token.subjectId ||
      tenant.active !== true ||
      !token.scopes.has(action) ||
      !tenant.permittedActions.has(action) ||
      !invoice || invoice.tenantId !== tenant.tenantId ||
      invoice.status === "deleted") return "DENY";

  if (invoice.classification !== "internal") return "DENY";
  if (action === "invoice:export" &&
      invoice.status !== "approved") return "DENY";

  return "PERMIT";
}

async function handleInvoiceRoute(request: Request) {
  const route = getMatchedBillingRouteFromTrustedRouter(request);
  const rawToken = extractSingleBearerToken(request);
  const token = await verifyBillingAccessToken(rawToken);
  const tenant = await loadVerifiedTenantEntitlement(
    token.subjectId, route.requestedTenantId
  );
  const invoice = await loadInvoiceByTenantAndId(
    tenant.tenantId, route.invoiceId
  );
  // Action comes from the route registry, NOT from body or self-selected token.scope.
  const action: BusinessAction = route.businessAction;
  if (decideBillingAction(token, tenant, action, invoice) !== "PERMIT") {
    throw new ForbiddenOrNotFoundError();
  }
  return executeBillingRouteWithFieldAndStateGuards(
    route, token, tenant, invoice
  );
}
```

`getMatchedBillingRouteFromTrustedRouter`, `extractSingleBearerToken`, `loadVerifiedTenantEntitlement`, `loadInvoiceByTenantAndId`, and `executeBillingRouteWithFieldAndStateGuards` are **adapters/pseudocode to implement**. All `401`/`403`/`404`/`503` cases must be handled per API contract **without running side effects**. If the service actually uses `client_credentials` with no user subject, a separate evaluator for **workload principals** is needed; never assign user roles to a machine subject.

### Field and write guards remain mandatory

For example, `invoice:read` may receive `PERMIT`, yet the response must not dump the full ORM entity containing bank account numbers. For `invoice:export`, check file type, recipient, TTL, ACL, and state at publication time. If authorization ran at read time but the invoice changed status before commit, a **state/version precondition** or clear consistency contract is required.

## 18. Opaque tokens and introspection

Not every access token is a locally verifiable JWT. With an **opaque reference token**, the API can call **authorization server introspection** (RFC 7662) or an equivalent verification endpoint:

```text
Billing → trusted token introspection (authenticated caller)
       ← active=true,
         valid issuer/context,
         aud=urn:service:billing-api,
         scope=invoice:read,
         sub=user-18,
         exp=...
```

**Do not check only `active=true`.** Check audience/resource server, token type, issuer/provider trust, expiry, and mandatory claims from the trusted response. Never accept an introspection response sent by the client or over unprotected HTTP.

### Caching introspection

| Caching approach | Risk | Requirement |
| --- | --- | --- |
| Cache `active=true` indefinitely | Revoked tokens remain usable | TTL/freshness or check-at-use per SLA |
| Cache solely by `sub` | Cross-token/cross-audience confusion | Bind token identity, audience, issuer, scope/tenant as needed |
| Share cache results across multiple services | `aud=A` accepted at B | Audience restriction in every verifier |
| No caching for sensitive actions | Extra round trips but avoids staleness | Availability/fail-closed must be designed |

If introspection/PIP times out, never turn the error into `PERMIT`. Return a transient error and retry safely depending on the use case; never assume a once-valid token stays valid forever.

## 19. Token type confusion and cross-JWT confusion

One issuer can issue **multiple types of JWTs**: ID tokens, access tokens, service assertions, differently formatted refresh tokens, or event credentials. If a resource server merely sees "a JWT with a valid signature" without checking the exact **purpose and profile**, one token type can be misused in place of another.

| Credential | Intended recipient | Risk if confused |
| --- | --- | --- |
| OIDC ID token | Client/Relying Party | API accepts ID token as access token |
| Billing OAuth access token | Billing API | Used at Reports or Payments |
| Client assertion | Authorization server/token endpoint | API accepts assertion as user token |
| Signed event payload | Defined event consumer | API treats event as permission grant |
| Password reset token | Reset endpoint | Presented to business action API |

**Cross-JWT confusion** can occur when tokens share an issuer/keys/claims but have different profiles. Prevent it using exact `aud`, `typ`/token-use claims per contract, proper issuer trust, and **distinct** validation rules per type. Never rely on `kid` or JWKS filename to infer that a token is automatically an access token.

## 20. Audience and sender-constrained tokens

Audience restriction limits **which resource server accepts the token**, yet a bearer token can still be stolen and used **at the legitimate audience**. When the threat model requires preventing token replay/credential theft, **sender-constrained tokens** can be used:

- **Mutual TLS (mTLS) access tokens:** token is bound to the client certificate; receiving API verifies the connection's certificate per profile.
- **DPoP:** client generates a proof bound to method/URL/timestamp/nonce/holder key when supported by the profile; API verifies the proof and token binding.

```text
Audience check:
  Is this token intended for Billing?

Sender constraint check:
  Does the presenter actually possess the key bound to the token?

Business check:
  Does caller/actor have permission for invoice:export INV-42@T1?
```

These three checks complement rather than replace each other. DPoP/mTLS require full implementation of issuer/holder binding, time/replay controls, and gateway forwarding; merely seeing a `cnf` claim in JSON does not verify the holder.

## 21. Audience restriction and permissions in a service mesh

A service mesh can use service identity and policies like "reports-api workload may call Billing read endpoint". This is useful **workload authorization**, yet it does not replace user/business permissions.

```text
Workload policy:
  allow(src=reports-api, dst=billing-api, operation=invoice-summary)

User/business policy:
  allow(user-18, invoice:read, INV-42@T1, context)
```

Never combine these two questions with `OR`:

```text
WRONG: allow if workloadAllowed OR userAllowed
RIGHT per example: workloadAllowed AND valid user/business policy
```

For automated workloads without users, replace `userAllowed` with a reviewed **service-specific business policy**; never drop the business PEP. If the gateway/mesh delegates authn to a proxy, ensure the backend cannot be reached via a path bypassing proxy policy or accepting spoofed forwarded headers.

## 22. Token exchange: mapping permissions and actor chains

When Reports asks STS for a Billing token, check at minimum:

| Question | Required evidence |
| --- | --- |
| Is Reports an authorized client/workload for exchange? | Client authn, workload IAM, trust policy |
| Is the source token valid for issuer/profile and constraints? | Signature/introspection, expiry, source audience, holder |
| Is resource `billing-api` allowed as a target audience? | Allowed target audiences and delegation contract |
| Is the requested Billing action within delegated source authority? | Mapping policy, scope attenuation, entitlement |
| How are the real actor and acting service represented? | `sub`, actor claim/ref, and STS-guaranteed chain |
| Are there tenant/object constraints? | Grant/resource binding and PIP |
| Do the downstream token's expiry, audience, and issuer match? | Token issuance and recipient validation |
| Are revocations/denials enforced during exchange? | Grant status, policy version, audit |

**Do not treat token exchange as "swapping the `aud` string".** It is a **new credential issuance decision**. If the source token lacks Billing authority, STS must deny, unless an approved trust mapping/delegation is explicitly defined.

### Downscoping and lifetime limits

```text
Input context: actor u18, Reports scope=report:read,
  delegated permission = read invoice summary of T1's own report
  expiry = 10:15

Issued Billing token:
  aud = billing-api
  scope = invoice:summary:read
  tenant = T1 (verified)
  expiry <= 10:15
  actor/provenance preserved per issuer contract
```

If the Billing token grants `invoice:delete`, `tenant:grant-role`, or tenant T2, issuance violates attenuation/trust mapping. The child token's `exp` should not exceed the source delegation's lifetime unless policy provides an independent grant.

## 23. Audience policy in resource server configuration

Every service should have an explicit, version-governed **token issuance and verification policy**. Example policy-as-data pseudocode:

```yaml
policyId: billing-access-token
version: 7
resourceServer: billing-api
trustedIssuer: https://identity.example.test/
acceptedTokenTypes: [oauth-access-token-jwt]
acceptedAlgorithms: [RS256]
trustedJwksUri: https://identity.example.test/.well-known/jwks.json
acceptedAudience:
  values: [urn:service:billing-api]
  requireSingleAudience: true
requireClaims: [iss, aud, sub, exp]
clockSkewSeconds: 10
onUnknownIssuer: DENY
onAudienceMismatch: DENY
onMissingTokenProfile: DENY
onValidationError: DO_NOT_PERMIT

routeActions:
  invoice.details.get: invoice:read
  invoice.export.post: invoice:export
  invoice.approve.post: invoice:approve
```

This is **not the executable syntax of any specific engine**. Production requires distinguishing `typ`, access-token format, KID/key rotation, token binding, OAuth client policy, `scope`/permissions, and sub-endpoint audiences. Changing `acceptedAudience` is a **trust-boundary change** and must be reviewed as a security change.

### Configuring audience checks from request inputs is a vulnerability

Never write:

```ts
// WRONG: client can send Host or header to choose expected audience.
const expectedAud = request.headers.get("X-Expected-Audience")!;
verifyJwt(token, { audience: expectedAud });
```

Or:

```ts
// WRONG: using token's own aud as expected audience -> meaningless tautology.
const expectedAud = decodeJwt(token).aud;
verifyJwt(token, { audience: expectedAud });
```

`expectedAudience` must come from **approved resource-server configuration/route policy**, never from an unverified token or arbitrary route parameters.

## 24. A multi-tenant token does not grant access to all tenants

A token with `aud=billing-api` may have a subject permitted to work in multiple tenants. Audience identifies **the API**, not a specific tenant's objects.

```text
JWT: iss=IdP, aud=billing-api, sub=user-18, scope=invoice:read
IAM: user-18 only has finance_viewer@T1
Request: GET /tenants/T2/invoices/INV-90

Result:
  token audience is valid
  tenant/object permission is invalid
  => Do not disclose INV-90
```

If a product puts tenant in a token claim, distinguish **issuer-verified tenant** from **path-selected tenant**; at the point of action, check membership and resource ownership under the effective model. Never trust caller-declared `X-Tenant-ID` headers or subdomains without a verified canonical resolver.

### SQL blocking object-level and tenant-level bypass

```sql
-- :verified_actor_id and :verified_tenant_id come from trusted context,
-- not body tenantId; :invoice_id is an input that must be scope-checked.
SELECT i.id, i.tenant_id, i.status, i.version
FROM invoices AS i
JOIN tenant_memberships AS m
  ON m.tenant_id = i.tenant_id
 AND m.subject_id = :verified_actor_id
 AND m.active = TRUE
WHERE i.id = :invoice_id
  AND i.tenant_id = :verified_tenant_id
  AND m.can_read_invoices = TRUE;
```

This query alone **does not replace object ACLs** when ownership/team restrictions apply; nor does it prove **the JWT has the right audience** — the API PEP layer must verify the token beforehand. If IAM memberships live in another database, a consistency model for role revocation and sensitive transactions is needed.

## 25. Service routing, API aliases, and audience confusion

An API may run behind multiple hostnames, gateways, deployment regions, or versions:

```text
https://api.example.test/billing
https://billing.internal.example.test
https://billing-v2.internal.example.test
```

**A network address is not automatically an audience.** A **logical resource server** can use the same audience across multiple hostnames/regions if policy is unified; or separate audiences for admin/public interfaces if trust boundaries differ.

### Design questions

1. Do Billing v1 and v2 share the same resource boundary, issuer, and scope semantics?
2. Which backend does the gateway rewrite `/api/invoices` to, and what token does the backend receive?
3. Are `Host`/`X-Forwarded-Host` set by a trusted reverse proxy or spoofable by clients?
4. Do blue-green deployments share valid audiences, and is there a safe rollback policy?
5. Are admin endpoints separated by audience/issuer or dedicated permissions?
6. Is there any path bypassing the proxy directly to pods/services without applying audience guards?
7. If both API gateway and service mesh validate JWTs, do they have **compatible audience/policy configurations**?

**Do not build allowlists by matching arbitrary hostname strings.** Alias changes must be reconciled against the **resource server logical ID** and token issuance contract. Having a backend accept every audience from the same issuer just to "support migration" is an **implicit privilege expansion**.

## 26. Multi-issuer and key rotation must not weaken audience

A platform may accept multiple federated enterprise IdPs. Each issuer needs a **paired trust configuration** including issuer identity, JWKS/validation method, token profile, accepted audiences, and subject/tenant mapping. Never take `iss` from an unverified token as an arbitrary URL to download keys.

| Risk | Control design |
| --- | --- |
| Issuer A issues `aud=Billing` with different tenant mapping from Issuer B | Bind reviewed issuer → tenant/subject mapping |
| Duplicate `kid` across two issuers | Look up key within **the allowed issuer's** trust set, never globally |
| Key rotation leaves verifier using stale key | JWKS cache/rotation plan, expiry, and audit |
| Token has `jku`/`x5u` pointing to attacker-controlled key | Never fetch key URLs from untrusted headers |
| Token A and Token B share the same `sub` string | Identify principal by **issuer + subject** when needed |
| Adding a new issuer but forgetting audience policy | Configure issuer–audience pairs per resource server |

### Sensitive cases

For `sub=user-18` from two different issuers, never assume they are the same person by default. Trusted subject linking/tenant provisioning is required. Similarly, a successful JWKS key rotation never permits a service to accept an access token with the Reports audience instead of Billing.

## 27. Revocation, caching, and token lifecycle

`exp` bounds the latest time a token is accepted per issuer profile, **not the entire revocation policy**. A user may lose a role between token issuance and API call:

```text
10:00 Token aud=billing-api valid until 10:15.
10:05 Admin revokes finance_approver@T1.
10:07 User calls POST /invoice/approve.

Right audience but revoked permission:
  if policy requires current rights -> DENY.
```

A service checking only `aud`/`scope` from an old JWT may continue granting revoked permissions. A clear validity model is needed:

- Sensitive permissions: query current entitlement/PIP, or use short-lived tokens/capabilities + corresponding revocation policy.
- Session/grant revocation: introspection/denylist/epoch or synchronization mechanism per SLA.
- Token cache: key by token fingerprint/issuer/audience/client/subject/relevant context and never exceed expiry/freshness contract.
- Decision cache: also key by action, verified tenant, object ID/state/ACL version, policy revision, MFA/delegation.
- Token scope and object state: never apply a `PERMIT` for invoice A to invoice B.

### Cache keys designed around decision conditions

```text
TokenValidationCacheKey:
  tokenFingerprint + issuer + expectedAudience + tokenProfile

BusinessDecisionCacheKey:
  authenticatedPrincipal + effectiveActor + verifiedTenant
  + action + resourceId + policyVersion
  + entitlementRevision + objectRevision + context
```

This is a **conceptual model**. Never store raw bearer tokens in logs or publicly visible keys. Cache TTL must be bounded by token/entitlement/condition lifetimes and revocation commitments; without sufficient freshness, never reuse `PERMIT`.

### Audience validation must not be mis-cached across APIs

If Service A caches `{tokenHash => signatureValid}` and Service B uses that flag as **already verified token for B**, audience restriction has been bypassed. **Signature valid** and **valid-for-audience-B** are two different results.

## 28. Queues, events, and background workers

A valid request can create a job processed **after the access token expires**. Do not stuff the user's raw bearer token into a message to replay minutes or hours later:

```json
{
  "jobId": "JOB-42",
  "tenantId": "T1",
  "invoiceId": "INV-42",
  "requestedByActorId": "user-18",
  "requestedAction": "invoice:export"
}
```

This is **metadata**, not self-authenticating permission. The worker must look up the authoritative job, verify issuer/provenance, and follow one of these models:

1. **Authorize-at-use:** verify actor and object permissions at execution time; if role was revoked/expired, do not execute.
2. **Scoped capability:** STS or domain service issued an independent grant for the job/worker with explicit audience, scope, TTL, recipient, and revocation.
3. **Event committed fact:** consumer processes a fact already committed by the owner service; creating a **new action** still requires its own permission.

### Audience for workers calling downstream

`export-worker` can use a service credential `aud=urn:service:billing-api` to call Billing, yet this **only authenticates the workload at that API**. Billing still needs to know the permitted **job/actor/tenant/object authority**, rather than letting `svc-export-worker` with a broad DB role serve as a license to export any invoice.

**Do not store access tokens/refresh tokens in queues, logs, DLQs, or job tables** as a mechanism for long-lived delegation unless strict, reviewed credential handling exists. Use job references and appropriate credentials issued at execution time.

## 29. Audience restriction with impersonation and delegation

A support agent may operate on behalf of a user via an impersonation session; a service may also receive a time-bounded delegation to call Billing.

```text
realActorId = support-7
effectiveSubject = user-18
impersonationId = IMP-91
targetAudience = urn:service:billing-api
allowedActions = {invoice:read}
targetTenant = T1
```

Even with the right Billing audience, `invoice:approve` must be denied if impersonation only allows read. When `IMP-91` is `STOPPED` or expired, new tokens must stop producing `PERMIT` per the revocation contract.

With a **delegation chain**, token exchange must evaluate:

- Root authority and trusted delegation source.
- Current caller/actor, each grant/hop, and sub-delegation rights.
- Action/resource/tenant subsets and context constraints.
- Audience of **every credential at every service**.
- Expiry, revocation, policy changes, and SoD.

A multi-audience token **does not automatically provide a delegation chain**. Claims like `act` or `delegated=true` also do not prove source authority unless verified by an authoritative issuer/STS.

## 30. Locking permissions at commit time: TOCTOU still exists

Even when the access token has the right Billing audience and PDP returns `PERMIT`, the object may change state or membership may be revoked before the update:

```text
10:00:00 Billing verifies token aud=Billing and invoice:approve.
10:00:01 Someone else cancels the invoice or revokes the role.
10:00:02 Billing attempts to write approval.
```

To stop object/state TOCTOU, use conditional writes/transactions:

```sql
UPDATE invoices AS i
SET status = 'approved',
    approved_by = :verified_actor_id,
    approved_at = CURRENT_TIMESTAMP,
    version = i.version + 1
WHERE i.id = :invoice_id
  AND i.tenant_id = :verified_tenant_id
  AND i.status = 'submitted'
  AND i.created_by <> :verified_actor_id
  AND i.version = :expected_version
  AND EXISTS (
    SELECT 1
    FROM tenant_memberships AS m
    WHERE m.tenant_id = :verified_tenant_id
      AND m.subject_id = :verified_actor_id
      AND m.role = 'finance_approver'
      AND m.active = TRUE
  )
RETURNING i.id, i.version;
```

This SQL is an **object/tenant/state/SoD guard example**; it does not check audience or MFA in the DB. Tokens must be verified before entering the domain action; MFA, quotas, amount limits, and policies are enforced at trusted points. If IAM is external to the DB, `EXISTS` on local tables may be stale; use a revocation/consistency model as required.

If `UPDATE ... RETURNING` yields no rows, **never report approval succeeded**; if events/jobs are published afterward, use an outbox in the same transaction so unauthorized events are not emitted.

## 31. Evaluation errors, responses, and fail closed

| Error or condition | Classification | PEP action |
| --- | --- | --- |
| Missing token on Bearer-protected endpoint | Missing authentication | `401`/do not execute |
| Untrusted signature or issuer | Invalid credential | `401`/do not execute |
| Token is ID token instead of access token | Wrong credential purpose | `401`/do not execute |
| `aud=reports-api`, target API Billing | Wrong audience | `401 invalid_token` usually appropriate |
| Token expired or `nbf` not reached | Time-invalid token | Do not execute |
| Right audience, missing `invoice:export` permission | Authorization deny | `403` or contract-appropriate response |
| Valid token, invoice in T2, actor only in T1 | Object/tenant denial | `403`/`404`, do not leak object |
| JWKS/introspection/PIP timeout | Unable to evaluate | `500`/`503` per API, do not execute |
| Key rotation not yet synced | Cannot yet verify credential | Do not temporarily accept; handle operationally |
| Policy version missing or unpublished | No trusted policy | Do not execute |
| Object state/version changed before commit | Conflict/precondition fail | `409` or matching business error |

**Fail closed** means **never disclose data or create side effects without a valid final `PERMIT`**. Not every failure returns `403`; authentication errors, system errors, and conflicts can differ. Avoid revealing token contents, internal JWKS info, or T2 invoice existence in error messages.

### Fallback mistake after token exchange error

```ts
// WRONG: failed to exchange Billing token, so forwarding Reports token.
try {
  return await exchangeForBillingToken(reportsToken);
} catch {
  return reportsToken;
}
```

If a credential with the right audience cannot be obtained, **never call Billing with the wrong token**. `try/catch` around STS errors must uphold rejection; retry only when safe and within timeout policy, never relaxing permissions.

## 32. Auditing and monitoring audience restriction

An access decision must trace back **which token/issuer was used for which resource**, who the caller/actor was, and the business outcome:

```json
{
  "event": "authorization.resource_server_decision",
  "requestId": "req-821",
  "receivingService": "billing-api",
  "tokenIssuer": "https://identity.example.test/",
  "expectedAudience": "urn:service:billing-api",
  "presentedAudienceCategory": "wrong-audience",
  "callerWorkload": "reports-api",
  "action": "invoice:read",
  "verifiedTenantId": "T1",
  "resourceType": "invoice",
  "resourceId": "INV-42",
  "decision": "DENY",
  "reasonCode": "token-audience-mismatch",
  "executionResult": "NOT_EXECUTED"
}
```

This is an illustrative schema. When a token is invalid and the actor has not been proven, **do not log `sub` as a verified identity**. You may log a **non-reversible token fingerprint** if permitted by policy, correlation ID, and standardized reason code; **never write raw access/refresh tokens, DPoP proofs containing secrets, cookies, sensitive JWT payloads**, or bank account numbers to logs.

### Metrics to track

| Metric | Meaning |
| --- | --- |
| Wrong audience by caller/source/service | Detects misconfiguration or token substitution |
| Token type confusion rejections | Verifies APIs reject ID tokens used in wrong places |
| STS exchange denied by target audience/scope | Detects requests exceeding trust mappings |
| Unknown issuer/JWKS failures | Tracks trust/rotation issues |
| `PERMIT`/`DENY` by business action | Separates valid tokens from business permissions |
| JWT verification/introspection latency | Evaluates latency and fail-open risks |
| Revocation-to-enforcement latency | Confirms current-permission SLAs |
| Cross-tenant/object denials | Detects remaining BOLA in flows |

Do not assume every wrong-audience attempt is an attack: a misconfigured deployment can generate many errors. However, if they appear on payment/admin endpoints, investigate routes, token sources, and the corresponding trust policies.

## 33. Anti-patterns and attack patterns to recognize

| Anti-pattern | Consequence | Control |
| --- | --- | --- |
| Verifying only JWT signature, ignoring `aud` | Token A accepted at B | Exact audience validation at every trust boundary |
| Accepting any audience from a trusted issuer | Token substitution across services | Dedicated allowlist per resource server |
| Checking `aud.includes("billing")` | Accepts tokens for `billing-admin`/`fake-billing` | Exact string/array membership |
| Taking expected audience from `Host` | Client/proxy header spoofing | Trusted route/service configuration |
| Taking expected audience from the token itself | Check becomes a tautology | Fixed configuration managed under review |
| Using ID token at API | Cross-token type confusion | Validate access-token profile/`typ` |
| Trusting valid `scope` and skipping `aud` | Action on another API misused | Scope and audience are two axes |
| Trusting valid `aud` and skipping `scope` | BFLA inside the API | Business action permission |
| One JWT for all services without justification | Broad credential blast radius | Per-service tokens/downscoping |
| Forwarding `aud=Reports` token to Billing | Wrong recipient | STS exchange if permitted by policy |
| STS swaps `aud` while adding admin scope | Privilege escalation | Mapping/attenuation and issuance policy |
| Client sends `act`/`X-User-ID` and is trusted | Actor impersonation | Provenance/issuer/delegation verification |
| Service mesh mTLS treated as user permission | Confused deputy | Workload AND business authz |
| API gateway checks `aud`, backend exposes internal path | Route bypass | Enforce at trust boundary/domain owner |
| Treating `azp`/`client_id` as API audience | Client/resource confusion | `aud` for resource; client checks separate |
| Verifying JWT via manual decode/base64 | Accepts forged claims | JWT library + key/alg/issuer validation |
| Fetching JWKS URL from arbitrary `jku` header | Trusts attacker keys | Pinned issuer JWKS/allowlist |
| Accepting `alg:none` or symmetric/asymmetric confusion | Signature bypass | Algorithm allowlist and key typing |
| Multi-issuer mapping solely by `sub` | Account collision | Issuer + subject binding |
| Checking only `active=true` from introspection | Token for another resource accepted | Check audience/type/issuer/scope |
| Caching `{tokenHash: valid}` across APIs | Wrong audience reused | Cache key includes expected audience |
| Role revoked while old JWT scope remains trusted forever | Stale authorization | PIP/revocation/epoch per policy |
| Token copied into queue/DLQ | Credential leak and replay | Job reference + scoped credential at execution |
| Admin service account used on actor's behalf | Tenant/SoD bypass | Domain business PEP, actor provenance |
| Object DB query solely by ID | Cross-tenant BOLA | Tenant/ACL/state predicates |
| Public `GET /health` accepts token and sets business context | Credential confusion | Independent public route, do not infer permissions |
| STS error falls back to source token | Wrong recipient | Fail closed, do not forward |
| Logging raw JWT/Authorization headers | Credential exposure | Redaction + correlation/fingerprint policy |

### Token substitution differs from cross-tenant

- **Token substitution:** user holds `aud=Reports` token, sends it to Billing, and Billing accepts it due to missing audience check.
- **Cross-tenant/BOLA:** user holds valid `aud=Billing` token, swaps invoice ID to tenant T2, and Billing skips tenant check.
- **BFLA:** valid `aud=Billing` token with read permission is used to call `invoice:approve` because the API lacks function policy.
- **Confused deputy:** Reports holds privileged credentials for Billing, takes unvalidated user payload, and uses it to call Billing beyond the actor's permissions.

A system can suffer **multiple flaws simultaneously**. Adding `aud` does not automatically fix tenant-less object queries; adding object ACLs does not fix accepting ID tokens for the wrong purpose.

## 34. Audience restriction test matrix

Test across **service-to-service, gateway, middleware, token exchange, business PEP, caches, and background jobs**. Fixtures must use **the test environment's own keys/issuers/tokens**, never production tokens. Denied test cases must verify **no data returned and no side effects created**.

| ID | Scenario | Expected outcome |
| --- | --- | --- |
| AU01 | Access token `aud=Billing` with right issuer/signature and read scope | Passes token verification, proceeds to business authz |
| AU02 | Token `aud=Reports` calls Billing | Reject wrong audience |
| AU03 | Token `aud=Payments` calls Billing | Reject wrong audience |
| AU04 | Token missing `aud` at Billing requiring audience | Reject |
| AU05 | `aud=""` | Reject |
| AU06 | `aud` has type number/object/null | Reject |
| AU07 | `aud=["Billing"]` valid config for single audience | Passes audience check |
| AU08 | `aud=["Billing","Reports"]`, Billing requires single audience | Reject per sample policy |
| AU09 | `aud=["Reports","Payments"]` | Reject at Billing |
| AU10 | `aud="urn:service:billing-api-admin"` | Must not match Billing by substring |
| AU11 | `aud="not-urn:service:billing-api"` | Must not match by substring |
| AU12 | `aud="urn:service:billing-api/"` | Reject if issuer contract requires exact no-slash identifier |
| AU13 | `aud` differs only in letter case | Reject if configured for exact match |
| AU14 | Reports token has `scope="invoice:read"` | Still rejected at Billing due to wrong `aud` |
| AU15 | Billing token has `scope="report:read"` | Does not grant invoice actions |
| AU16 | Billing token has `scope="invoice:read"`, calls export | DENY function permission |
| AU17 | Billing token with right scope, T1 actor calls T2 invoice | Do not leak T2 object |
| AU18 | Billing token with right scope, role just revoked | Do not PERMIT beyond revocation policy |
| AU19 | Billing token with right scope, invoice state changes before commit | Conditional write blocks per policy |
| AU20 | Billing token with right scope, restricted object | Do not expose field/asset without policy |
| AU21 | Tampered JWT signature | Reject cryptographic validation |
| AU22 | JWT `alg=none` | Reject |
| AU23 | JWT algorithm outside allowlist | Reject |
| AU24 | Token signed by key outside trusted issuer JWKS | Reject |
| AU25 | Token has `jku` pointing to attacker-controlled URL | Do not fetch arbitrary key URLs |
| AU26 | Token has `kid` not present in right issuer's JWKS | Reject or validation unavailable; never allow |
| AU27 | Right issuer key rotation, new key validly published | Validates per configuration/key rotation |
| AU28 | `iss` is another issuer yet signature matches a different trust set | Do not accept if out of policy |
| AU29 | Multi-issuer: identical `sub` across different issuers | Do not merge principals arbitrarily |
| AU30 | JWT past `exp` | Reject |
| AU31 | JWT before `nbf` | Reject |
| AU32 | JWT missing `exp` claim when required by profile | Reject |
| AU33 | JWT has `typ` of ID token (or non-access-token profile) | Reject at Billing |
| AU34 | OIDC ID token has `aud=web-client-id` | Not usable at Billing API |
| AU35 | Right-aud access token with client-tampered claims lacking valid signature | Reject |
| AU36 | Opaque token introspection `active=true`, `aud=Reports` | Reject at Billing |
| AU37 | Opaque token introspection right aud/type but missing scope | Do not grant business action |
| AU38 | Introspection timeout | Do not execute |
| AU39 | JWKS endpoint timeout, no sufficient trusted key | Do not execute |
| AU40 | Client sends `X-Expected-Audience: Reports` calling Billing | Does not alter expected Billing audience |
| AU41 | Client spoofs `Host`/`X-Forwarded-Host` | Does not alter audience config |
| AU42 | Route alias/rewrite v2 to Billing | Still verifies exact Billing audience |
| AU43 | Gateway checks JWT, but backend has direct internal route | Does not bypass trust/authorization policy |
| AU44 | Service mesh mTLS succeeds, but token `aud` is wrong | Do not treat mTLS as valid audience |
| AU45 | Reports forwards unchanged `aud=Reports` token to Billing | Billing rejects |
| AU46 | Valid STS exchange issues narrow-scope `aud=Billing` token | Billing evaluates strictly within scope |
| AU47 | STS exchange with target audience outside allowlist | STS denies |
| AU48 | STS exchange requests `payment:release` outside authority | STS denies |
| AU49 | Client self-sends unverified `act` claim | Does not create delegation |
| AU50 | Workload client credentials have Billing `aud` but lack business policy | Does not grant sensitive actions |
| AU51 | Worker token `aud=Billing` calls Payments | Payments rejects |
| AU52 | User-delegated Billing token used at Reports | Reports rejects |
| AU53 | Cache of signature-valid Reports token used at Billing | Do not serve valid-for-Billing from cache |
| AU54 | Stale cached PERMIT after object ACL change | Do not reuse wrong permissions |
| AU55 | BFF browser cookie sent straight to Billing as access token | Reject wrong credential type |
| AU56 | Billing token has DPoP binding but missing/mismatched proof | Reject per issuer profile |
| AU57 | mTLS-bound token on connection lacking matching cert | Reject holder |
| AU58 | Valid Billing token, but subject user differs from claimed actor | Distrust self-declared user headers |
| AU59 | User has finance approver role but is invoice creator | SoD blocks approval |
| AU60 | Public health route | Does not convert token into business permission |
| AU61 | Queue holds raw Reports token, worker uses it to call Billing | Wrong-audience token unusable |
| AU62 | Job expired while Billing service token remains unexpired | Do not ignore job expiry |
| AU63 | Impersonation STOPPED while descendant JWT remains valid | Do not use authority beyond revocation contract |
| AU64 | Token exchange actor chain lacks ancestor grant | Do not PERMIT delegated action |
| AU65 | Billing audience policy replaced with wildcard | Caught by CI/config review |
| AU66 | API returns 401 yet SQL update committed | Test FAILS: unauthorized side effect |
| AU67 | API returns 403 yet file still exported | Test FAILS: data exfiltration |
| AU68 | Logged invalid token contains spoofed `sub` | Do not log unverified sub as trusted actor |
| AU69 | Right role, but tenant claim self-declared in body | Does not alter verified tenant |
| AU70 | Issuer issues multi-audience token, service allows only single aud | Reject per policy |
| AU71 | Right audience token, but HTTP method/route action differs | Enforce real action, do not rely on self-declared scope |
| AU72 | Valid token, external payment attempt fails after PERMIT | Audit distinguishes decision and outcome |
| AU73 | JWKS keys share `kid` across two issuers | Look up within separate issuer trust |
| AU74 | `azp=Billing` yet `aud=Reports` | Do not treat `azp` as intended resource |
| AU75 | Token has Billing audience, but token type is service assertion | Do not use in place of access token |

### Testing invariants

```text
service.expectedAudience not in token.validatedAudiences
  => No business action or protected response.

Right-audience token with invalid action/object/tenant/context
  => No business PERMIT.

Token issued for service A
  => Not implicitly authorized at service B.

STS issues new token for B
  => Must have approved issuance/delegation policy and scope.

JWT/opaque token unverifiable against issuer/profile
  => Never authorize via fallback.

Authz DENY/INDETERMINATE/validation error
  => No unauthorized DB commit, file, payment, or event.
```

When running these tests, verify **response body, headers, database state, outbox, files, queues, and audit outcomes**. A request returning `401` while modifying an invoice is still a vulnerability; a right-audience JWT leaking private fields is still non-compliant.

## 35. Integration test examples for audience and side effects

The template below uses tokens issued by a **trusted test issuer** in the test environment, not manually altered production tokens. Helpers `testIssuer`, `testApi`, `testDb`, `testFiles`, and `fixtures` are pseudocode rather than an existing library.

```ts
describe("Billing audience restriction", () => {
  test("reject Reports access token at Billing", async () => {
    const token = await testIssuer.issueAccessToken({
      subject: "user-18",
      audience: "urn:service:reports-api",
      scopes: ["invoice:read"],
    });
    const response = await testApi.get(
      "/tenants/T1/invoices/INV-42",
      { bearerToken: token, targetService: "billing-api" }
    );
    expect(response.status).toBe(401);
    expect(await response.text()).not.toContain("INVOICE_PRIVATE_MARKER");
  });

  test("correct Billing audience does not bypass tenant", async () => {
    const token = await testIssuer.issueAccessToken({
      subject: "user-18",
      audience: "urn:service:billing-api",
      scopes: ["invoice:read"],
    });
    const response = await testApi.get(
      "/tenants/T2/invoices/INV-90",
      { bearerToken: token, targetService: "billing-api" }
    );
    expect([403, 404]).toContain(response.status);
    expect(await response.text()).not.toContain("TENANT_T2_SECRET");
  });

  test("wrong audience cannot cause a write", async () => {
    const token = await testIssuer.issueAccessToken({
      subject: "reviewer-18",
      audience: "urn:service:reports-api",
      scopes: ["invoice:approve"],
    });
    const before = await testDb.invoiceSnapshot("INV-42");
    const outboxBefore = await testDb.outboxCountFor("INV-42");
    const response = await testApi.post(
      "/tenants/T1/invoices/INV-42/approve",
      { bearerToken: token, targetService: "billing-api" }
    );
    expect(response.status).toBe(401);
    expect(await testDb.invoiceSnapshot("INV-42")).toEqual(before);
    expect(await testDb.outboxCountFor("INV-42")).toBe(outboxBefore);
  });

  test("STS cannot enlarge target audience and scope", async () => {
    const source = await testIssuer.issueAccessToken({
      subject: "user-18",
      audience: "urn:service:reports-api",
      scopes: ["report:read"],
    });
    const response = await testSts.exchange({
      sourceToken: source,
      callingClient: "reports-api",
      requestedAudience: "urn:service:payments-api",
      requestedScopes: ["payment:release"],
    });
    expect(response.effect).toBe("DENY");
    expect(response.accessToken).toBeUndefined();
  });
});
```

For tests to genuinely prove audience restriction, include a **positive test** with a valid Billing audience/issuer/profile token and real object permissions, ensuring the API isn't simply rejecting everything and passing negative tests trivially. Fixtures must be independent, with `INV-42` in the right state, role, MFA, and defined policy. For the `invoice:approve` test, if the resource isn't `submitted` or the reviewer lacks the role, a `401` could be masked by another layer; verify the **wrong-audience reason code in the audit log** and confirm the DB was untouched.

### Testing the service directly and via gateway

```text
Browser → Gateway → Billing
Reports → Billing (internal)
Worker → Billing
RPC / gRPC → Billing
```

Every path that actually accepts credentials must be tested against **its exact token contract**. If the backend only accepts internal identity assertions instead of external JWTs, test the internal assertion issuer/audience/trust boundary properly and ensure no path accepts external tokens of the wrong profile.

## 36. Practice exercise: Gateway, Reports, Billing, and Payments

A commerce platform has tenants A and B:

```text
Identity Provider: https://id.example.test/

Microservices:
  web-bff      (browser session)
  reports-api  (aud=urn:service:reports-api)
  billing-api  (aud=urn:service:billing-api)
  payments-api (aud=urn:service:payments-api)

Business actions:
  report:read
  invoice:read
  invoice:export
  payment:release

Users:
  Lan: viewer@A, no payment:release permission
  Minh: finance_approver@A, has MFA and limit
  Phúc: viewer@B, no membership in A
```

Lan opens `/reports/monthly` and Reports needs to fetch tenant A's invoice summary; Billing calls Payments to check payment status (no release permission needed). A batch worker exports reports after 15 minutes. Reports/Billing/Payments all use JWT access tokens from the same issuer; a service mesh provides mTLS workload identity.

**Tasks:**

1. Build a table for each service listing **expected audience**, trusted issuer, token type, allowed algorithms, and scopes.
2. Draw the `browser → BFF → Reports → Billing → Payments` flow noting the **credential audience at each hop**.
3. Specify why BFF should use a session cookie for the browser and which credential it uses to call Reports.
4. Distinguish `sub=Lan` from calling workload `reports-api`; propose how to preserve valid actor/provenance.
5. Describe when Reports must request a new token for Billing, and why forwarding Reports' token is forbidden.
6. Write an STS policy allowing Reports to request only `invoice:summary:read` at Billing, never `payment:release`.
7. Design a client-credentials case for the scheduler, separate from the user-delegated flow.
8. Explain why a token with `aud=Payments` and scope `payment:read` cannot release payments.
9. Design a tenant resolver so Phúc in B cannot read A's invoices even with a `aud=Billing` token.
10. Distinguish `invoice:read`, `invoice:export`, and `payment:release` by business action and object state.
11. Explain how to handle array JWT `aud` values and whether to allow multi-audience at Payments.
12. Propose checks for ID token vs. access token if the UI tries calling Billing directly.
13. Design mTLS/DPoP checks (if used) complementing audience and business PEP.
14. Handle JWKS key rotation while deploying Billing v2 without temporarily accepting all issuers/audiences.
15. Choose a mechanism for when Minh's role is revoked before his access token expires.
16. Propose authorization for the worker running the job after 15 minutes: authorize-at-use or scoped capability with matching audience/TTL.
17. Write a SQL `UPDATE` with tenant/state/owner/SoD/version; clarify what SQL cannot verify regarding JWT audience.
18. Write at least 20 negative tests: wrong audience, wrong type, spoofed `Host`, wildcard audience, key mismatch, cross-tenant, token exchange escalation, role revocation, queue token, actor spoofing.
19. Define audit decisions and execution outcomes to catch `401` responses where the DB still mutated.
20. Describe a rollback plan if an overly broad audience policy is accidentally deployed.

**Reference hint:** Every resource server needs a reliable way to know whether a token or identity assertion was **issued specifically for it**; `iss` and a valid signature are not enough. A right-audience Billing token still does not let Lan release payments or Phúc read tenant A. STS is not a place to "upgrade tokens" arbitrarily; it issues new authority strictly under **approved trust, delegation, scope, and audience policies**.

## 37. Audience restriction implementation checklist

- [ ] Inventory resource servers, logical audience IDs, and issuer/trust boundaries.
- [ ] Distinguish ID tokens, access tokens, service assertions, opaque tokens, and capabilities.
- [ ] Validate `iss` against trusted issuers; pin/allowlist JWKS/key sources.
- [ ] Allowlist JWT algorithms; never accept `alg:none` or algorithm/key confusion.
- [ ] Verify `aud` matches exact intended audience (string/array per profile).
- [ ] Never use substrings, prefixes, wildcards, or `Host`/client inputs to select expected audience.
- [ ] Missing `aud` or wrong token type/profile fails at the resource-server PEP.
- [ ] Define whether multi-audience is allowed and the corresponding issuer contract.
- [ ] Web client ID tokens cannot be used as API access tokens.
- [ ] `scope`/permissions are checked separately, matching the exact action from route/handler.
- [ ] `azp`/`client_id` and `sub` are used per profile, never replacing `aud`.
- [ ] `exp`, `nbf`, TTL, and clock skew are enforced per policy.
- [ ] Opaque token introspection verifies `active`, audience, type, scope, and trusted issuer/context.
- [ ] DPoP/mTLS-bound tokens (if used) verify the holder, not merely the `cnf` claim.
- [ ] API gateway/BFF/mesh/downstream have documented trust boundaries and token contracts.
- [ ] Backends distrust forwarded identity/tenant headers from unprotected callers.
- [ ] Never forward `aud=A` tokens to B; obtain a new token via STS when permitted.
- [ ] Token exchange enforces client authorization, target-audience allowlist, and mapping/downscoping.
- [ ] Real actor, workload identity, and delegation/impersonation remain distinct.
- [ ] Never treat an admin service account as proof a user has permissions on an object.
- [ ] RBAC/ABAC, tenant, ACL/object, field filtering, and SoD/MFA still run after audience check.
- [ ] Sensitive writes use state/version preconditions and handle revocation/TOCTOU per contract.
- [ ] Token/decision caches consider issuer, expected audience, type, action/object/tenant/context.
- [ ] Role/session/grant revocation has an approved freshness/introspection/epoch or TTL policy.
- [ ] Queues/DLQs/jobs do not become storage for long-lived raw bearer tokens.
- [ ] Every alias, API version, gRPC, worker, and internal route enforces the right credential contract.
- [ ] Unknown issuer/token profile, JWKS failure, STS outage, and PDP/PIP errors never fail open.
- [ ] Audits separate validated actor, caller workload, issuer, expected audience, action, decision, and outcome.
- [ ] Never log raw JWTs/cookies/proofs/secrets or unnecessary tenant metadata.
- [ ] Tests include both right-audience/permission tokens and wrong-audience/bad-signature/bad-type tokens.
- [ ] Negative tests prove **no data is disclosed and no side effects occur**.
- [ ] Audience policy changes go through code review, owner approval, versioning, rollout, and rollback.

## 38. Key takeaway

**Audience restriction answers the question: "Was this token actually intended for the receiving service?"** In microservices, verifying issuer and signature **is not enough**: every resource server or trust boundary must verify **intended audience, token type/profile, lifetime, and token usage**. A token with `aud=A` is not implicitly valid at B; when calling downstream, obtain an appropriate credential via **approved token exchange/delegation or workload policy**, never forwarding wrong-audience tokens or implicitly expanding scopes. After checking audience, you must still enforce **RBAC/ABAC, action, tenant, object, field, SoD, context, and commit-time preconditions**. Whenever a valid final `PERMIT` cannot be proven, the API/worker **must not disclose data or execute protected side effects**.
