# API resource server

## Learning objectives

After this lesson, you will be able to:

1. Explain what an **API resource server** is and distinguish it from an **authorization server**, identity provider, OAuth client, and API gateway.
2. Design a resource server that accepts only valid **access tokens** for the right **issuer, audience, token type, expiration, and binding conditions**, without confusing token verification with authorization decisions.
3. Combine **OAuth scopes** with business authorization in the API: **subject – action – resource – context**, RBAC, ABAC, ACL/ownership, field-level rules, and tenant isolation.
4. Enforce authorization on the **server** via PEP/PDP/PIP, from mapping HTTP routes to actions through querying resources, deciding, and enforcing outcomes.
5. Handle trust boundaries across gateways, microservices, token exchange, service accounts, caches, and background jobs; apply appropriate fail-closed and audit practices.
6. Use TypeScript examples, flow diagrams, test matrices, and exercises to uncover BOLA/IDOR, BFLA, cross-tenant, and access-token validation bugs.

## 1. What is an API resource server?

A **Resource Server (RS)** is the component that **hosts or serves protected resources** and processes requests asking to access those resources. In OAuth, an RS can be an HTTP API that receives **access tokens** issued by a trusted **Authorization Server (AS)**. An application may have multiple RSs alongside other internal components; the RS concept describes a **responsibility**, not necessarily a separate physical server.

Example of a report management system for multiple organizations:

```text
Tenant North
  report R17: owner=user:lan, status=active
  member Lan: editor@North
  member Binh: viewer@North

Tenant South
  report R77: owner=user:hoa
  member Hoa: editor@South

GET /tenants/North/reports/R17
Authorization: Bearer <access-token>
```

**The RS must resolve two independent questions:**

- **Is the presented credential trustworthy?** Does the token have a valid signature/introspection, the right AS, the right audience for the reports API, valid expiration, and sufficient conditions confirming the caller?
- **Is the caller permitted to perform the action on R17 in North?** Do active role at North, ACL/owner, R17 state, field policies, and context permit it?

A `valid` token **does not mean** every report may be read; scope `reports.read` **does not mean** permission to read reports belonging to another tenant.

## 2. Roles in OAuth and boundaries of responsibility

| Component | Primary function | Must not assume |
| --- | --- | --- |
| **Resource owner** | Entity associated with resource access rights in the OAuth model | Identical to `ownerId` on every DB record |
| **OAuth client** | Application requesting access tokens to call APIs | Trusted merely because its client ID is known |
| **Authorization server** | Authenticates/authorizes under OAuth flows, issues tokens for appropriate client/scope/resource | Decides all DB object-level permissions of every API |
| **Identity provider (IdP)** | Verifies identity and supplies session/identity information | Every IdP claim is a final business permission |
| **Resource server** | Verifies token in context, resolves actor, and **enforces** permissions on API/resources | Checks can be skipped behind a gateway |
| **API gateway** | Routing, TLS, rate limiting, optionally verifies tokens/applies coarse policy | Replaces all object/tenant/field checks in business services |
| **Policy decision point (PDP)** | Outputs `PERMIT/DENY` for a specific action/resource/context | Directly writes/deletes in the DB itself |
| **Policy enforcement point (PEP)** | Halts or proceeds strictly per policy decisions | Trusts actor/role headers from the Internet |
| **Policy information point (PIP)** | Provides roles, memberships, object/tenant state, context attributes | Treats client body/URL as trusted facts |

```mermaid
flowchart LR
    U[User / Client] -->|Login and request access| AS[Authorization server / IdP]
    AS -->|Audience-scoped access token| U
    U -->|API request + token| GW[Gateway]
    GW --> RS[Resource server / PEP]
    RS --> V[Token validation / trusted AS]
    RS --> PIP[PIP: membership, object, tenant]
    V --> PDP[PDP: subject-action-resource-context]
    PIP --> PDP
    PDP -->|PERMIT/DENY| RS
    RS -->|Only if PERMIT| DB[(Resource DB)]
    RS -->|Response or safe error| U
```

Depending on architecture, token validation may live in the resource server or a trusted proxy. However, the **final decision** for a specific resource must still rely on authoritative facts and have an enforcement point capable of genuinely blocking unauthorized calls.

## 3. Authentication differs from authorization: a token can be valid while the request is wrong

Suppose Binh holds a valid token with scope `reports.read`, matching issuer and audience. Requests:

| Request | Valid token? | Business authorization |
| --- | --- | --- |
| Binh reads report R17 shared in North | Yes | May `PERMIT` after ACL/membership |
| Binh reads Lan's private R18 | Yes | `DENY` if lacking owner/ACL |
| Binh reads R77 belonging to South | Yes | `DENY` if lacking South membership/permission |
| Binh PATCHes R17 | Yes | `DENY` if holding only read scope/permission |
| Binh downloads CSV with salary fields | Yes | `DENY` if lacking export/field permission |
| Token for `billing-api` calls `reports-api` | Wrong audience | Reject **before** business authorization |

**OAuth scopes** govern **API capability groups**, usually fairly coarse. Business authorization must evaluate the **actual object and tenant**. Some systems issue access tokens with role/tenant claims; these can be useful signals when **verified and fresh per policy**, yet they must still reconcile with membership/ACL and stale claims must never break tenant isolation.

## 4. What steps should a request pass through?

```mermaid
sequenceDiagram
    actor C as Client Binh
    participant RS as Reports API / PEP
    participant TV as Token verifier / AS
    participant PIP as Role + Resource PIP
    participant PDP as PDP
    participant DB as Reports DB
    C->>RS: GET /tenants/North/reports/R17 + Bearer token
    RS->>TV: Verify token, issuer, audience, expiry, scope
    alt Invalid token
        TV-->>RS: INVALID
        RS-->>C: 401 + minimal error
    else Valid token
        TV-->>RS: Trusted principal + token capabilities
        RS->>PIP: Membership Binh@North, report R17@North
        PIP-->>RS: Trusted facts
        RS->>PDP: report:read(Binh, R17, North, context)
        alt Not PERMIT
            PDP-->>RS: DENY
            RS-->>C: 403/404; do not read unauthorized data
        else PERMIT
            PDP-->>RS: PERMIT + obligations
            RS->>DB: Read scoped projection + guard
            DB-->>RS: Permitted fields
            RS-->>C: 200 + authorized response
        end
    end
```

**Order matters:** Never read/export sensitive data, emit events, or update the DB **before** obtaining an appropriate decision and enforcing it. For multi-step systems, conditions that may change must be re-checked at **use/commit time**.

## 5. What is an access token? Do not confuse it with an ID token

An access token is a credential presented by a client to a resource server proving **a bounded API access capability**. It can take the form of a **self-contained JWT** or an **opaque token** (a string the RS must introspect/look up over a trusted channel). Do not rely on dots or string appearance to infer security models; the RS must explicitly configure accepted token types.

An OpenID Connect **ID token** conveys authentication info to the **client**, not authorization to call arbitrary resource servers. Resource servers **do not** accept ID tokens in place of access tokens simply because both have a `sub` claim or a valid signature.

### What does an access token typically carry?

An **illustrative** JWT access token, once verified, might contain:

```json
{
  "iss": "https://auth.example.test",
  "sub": "user:binh",
  "aud": "reports-api",
  "exp": 1800000900,
  "iat": 1800000000,
  "client_id": "dashboard-web",
  "scope": "reports.read",
  "jti": "at-17"
}
```

This is an **example payload**, not proof of an issued real token or a mandatory structure for all systems. Trust decisions happen **only after the verifier checks signature or introspection, issuer, audience, timestamps, token type, and additional constraints**.

**Claims are not policies:** `sub=user:binh` identifies the subject within the issuer's namespace, `aud=reports-api` binds where it may be used, and `scope` bounds coarse capability. None of those fields by itself asserts that Binh owns R17 or holds South membership.

## 6. Verifying JWT access tokens properly

When an RS accepts JWTs, the verifier needs at least:

1. **Defined trusted issuers**: require `iss` to match the exact issuer configured for the API/environment. Do not accept arbitrary issuers from the token.
2. **Valid signature, allowlisted algorithm**: use a security-vetted JWT library, never roll your own cryptography. Reject unsigned/`alg=none` tokens or algorithms disallowed by policy.
3. **Verification keys from a trusted source**: preconfigured issuer JWK/JWKS handling `kid`/key rotation cleanly. Never arbitrarily fetch `jku`/`x5u` URLs specified in the token header.
4. **Audience matching the resource server**: `aud` must identify the protected API. Tokens for API A cannot be used at API B.
5. **Matching token type and profile**: verify the token is an **access token**, not an ID token, refresh token, or workflow-specific token; enforce `typ`/token-type rules per system profile.
6. **Valid timestamps**: `exp`, `nbf`, `iat` if required; handle clock skew consistently within tight bounds and reject expired tokens.
7. **Required claims with correct types**: `sub`, `client_id`, `scope`/`scp` per contract; issuer-subject namespace, authorized party/binding if required by profile. Missing required claims → do not establish a principal.
8. **Sender constraints** if using DPoP/mTLS: verify proof/binding against the sender of the **actual request**; never treat the mere presence of a `cnf` claim as proof verification.
9. **Revocation/session-status policy** commensurate with risk: a signed JWT can still hold stale scopes/roles. If immediate revocation is needed, use introspection, epoch/revocation checks, or mechanisms with equivalent guarantees.

### Dangerous verification mistakes

| Wrong practice | Consequence | Fix |
| --- | --- | --- |
| Base64-decoding JWT and trusting claims | Anyone can forge `sub=admin`, `scope=*` | Only use outputs from a verifier checking signatures and claims |
| Skipping `aud` check | Tokens for other APIs accepted by reports API | Exact audience binding |
| Accepting any `iss` signed by any key | Issuer confusion/trust expansion | Explicitly configured issuer/JWKS trust |
| Trusting `jku` URL in header | Key confusion/SSRF in weak verifiers | Key resolver from configured issuer, never fetch arbitrarily |
| Accepting ID tokens as access tokens | Token substitution/cross-protocol confusion | Classify token types and verify profile explicitly |
| JWK lookup error → "allow temporarily" | Fail-open during key rotation/network issues | Do not PERMIT, return appropriate error |
| Skipping `exp/nbf` check | Not-yet-valid or expired tokens remain usable | Token temporal validation |
| Seeing `scope=reports.read` and granting all reports | BOLA/cross-tenant | Object/tenant PDP after token validation |

**Note:** JWKS caching improves availability during brief AS outages, yet key/issuer cache keys, lifetimes, rotation, and revocation must follow the **trust contract**, never caching a public key indefinitely or fetching keys from unverified claims.

## 7. Opaque tokens and token introspection

If a client presents an **opaque access token**, the RS cannot derive permissions from the token string itself. It calls the **trusted AS's introspection endpoint** over an authenticated and authorized channel, receives verified metadata (e.g., `active`, `sub`, `client_id`, `aud`, `scope`, `exp`), and applies the **same audience, token type, and business permission policies**.

```mermaid
flowchart LR
    C[Client] -->|Opaque token| RS[Reports resource server]
    RS -->|Introspect over authenticated channel| AS[Trusted authorization server]
    AS -->|active + metadata| RS
    RS -->|Token check PERMIT?| B{Valid token?}
    B -->|No| D[Reject]
    B -->|Yes| P[Load tenant / report / ACL]
    P --> PDP[PDP + PEP]
    PDP --> DB[(Scoped data access)]
```

**`active=true` is not business authorization.** It is merely part of the evidence that the token remained active when the AS evaluated it; audience/client/subject must still be checked per profile, along with role membership and object permissions.

### What if the AS/introspection fails?

- If a token cannot be verified and no cached evidence is permitted under the **freshness policy**, **never** turn it into `PERMIT`.
- Return `503` with proper logging/monitoring instead of permanently marking all tokens invalid; internally distinguish **token invalid** from **verifier unavailable**.
- Introspection caches must be bounded by token fingerprint and issuer/client/audience/expiry, avoiding logging raw tokens or caching `active=true` indefinitely.
- If immediate revocation is required, a 10-minute-valid introspection cache breaks that requirement; consistency/TTL/invalidation must be made explicit.

**Trade-off:** offline JWTs reduce per-request dependency on the AS yet are harder to revoke immediately; introspection allows centralized state at the cost of latency/availability dependencies. Neither choice eliminates resource-level authorization.

## 8. Scope is an API "ceiling", not a data license

Layered design:

```text
Valid token for reports-api
  AND token has capability reports.read
  AND caller has active membership in right tenant
  AND caller has role/ACL/owner for report R17
  AND report active; appropriate context
  AND requested fields/projection within policy
  = only then may PERMIT report:read R17
```

An OAuth scope grant `reports.write` **does not grant** changing owner, role, billing, or sensitive fields. If `report:share`/`report:export` carry different risks, create **dedicated actions/permissions**.

### Choosing scope granularity

| Scope/token capability | Corresponding API action | Additional checks required |
| --- | --- | --- |
| `reports.read` | `report:read`, `report:list` per contract | Tenant, object/ACL, projection, search/filter |
| `reports.write` | `report:update` | Role, owner/ACL, field allowlist, version |
| `reports.export` | `report:export` | Export-specific permission, row/field scope, destination, quota |
| `reports.share` | `report:share` | Share permission, grantee, delegation ceiling |
| `reports.admin` | Specific report administration endpoints | Specific tenant scope and action, never global admin |

No table is an OAuth default; this is **product scope design**. The server must not infer permissions from substring-similar scope names—for example, `reports.readall` does not automatically match `reports.read`. Scope parsers must have clear semantics, delimiters, and duplicate handling.

## 9. The resource server maps HTTP to server-side actions

**Never let a client send an `action=report:read` field and trust that the real request is only reading.** Actions must be mapped from the server route/method or service operation:

| Entry point | Method/operation | Server-chosen action | Permissions to check |
| --- | --- | --- | --- |
| `/tenants/{t}/reports/{id}` | GET | `report:read` | `reports.read` and object read |
| `/tenants/{t}/reports/{id}` | PATCH | `report:update` | `reports.write` and object write |
| `/tenants/{t}/reports` | GET | `report:list` | `reports.read` and per-row scope |
| `/tenants/{t}/reports/{id}/export` | POST | `report:export` | `reports.export` + export policy |
| `/tenants/{t}/reports/{id}/share` | POST | `report:share` | `reports.share` + share ceiling |
| `/tenants/{t}/reports/{id}/owner` | PATCH | `report:owner:transfer` | Separate workflow, **never** `report:update` |
| GraphQL `report(id:)` | Query resolver | `report:read` | Same object/field policy |
| GraphQL `updateReport` | Mutation resolver | `report:update` | Same policy and transaction |
| gRPC `Reports/GetReport` | RPC method | `report:read` | Metadata identity + resource check |
| Export queue job | Worker operation | `report:export` | Workload + job/delegation + still-valid scope |

A scope may allow entering an endpoint yet **must not open** every sub-function. Field-level rules can restrict `report:update` to `title/summary` only, prohibiting updates to `tenantId`, `ownerId`, or `classification` via generic PATCH.

**BFLA (Broken Function Level Authorization)** occurs when a caller reaches an unauthorized action, such as a valid GET user calling an unchecked POST export. **BOLA/IDOR** occurs when the function is permitted yet the resource ID is swapped for another object. **Field-level bypass** occurs when the object is valid yet the response/patch contains unauthorized fields. The resource server must handle all three.

## 10. Facts for the PDP to decide by subject – action – resource – context

We use the reporting policy across two tenants, North and South:

```text
Subject: Binh (viewer@North)
Action: report:read
Resource: R17@North, owner=Lan, read ACL includes Binh
Context: token audience=reports-api, reports.read,
         active session/account, active tenant
Decision: may PERMIT reading permitted projection
```

### Distinguishing client input from trusted facts

| Fact | Where to get it | Where never to get it |
| --- | --- | --- |
| Actor/user ID | Verified token or profile-matching introspection | `body.userId`, `X-User` header outside trust boundary |
| Client identity | Verified token + client registration/binding | Self-declared `client_id` from frontend |
| Target tenant | URL/route as a **selector**, then checked against membership | Treating tenant ID in URL as permission |
| Role/membership | PIP/IAM, by **actor + tenant** | Self-written role claim in JSON body |
| Owner and ACL | Database on the specific resource | `body.ownerId` or guessing from ID |
| Resource tenant/status | Database queried with `id + tenantId` | Unscoped tenant queries |
| OAuth scope/audience | Trusted verifier result | Unverified JWT payload |
| MFA/device/context | Authenticated session/IdP or PIP | `mfaVerified=true`, `deviceTrusted=true` in body |
| Action | Server route/gRPC method/resolver | `body.action` |
| Time/expiry | Server clock and token verifier | Client clock |

The **PDP** evaluates facts; the **PEP** is where calls are denied or executed. If facts lack sufficient trust or freshness per policy, the safe decision is **no PERMIT**. A policy engine returning `INDETERMINATE`/`NOT_APPLICABLE` must never default to `PERMIT`.

## 11. Illustrative policy for private multi-tenant reports

Define the resource set:

```text
R17: tenant=North, owner=Lan, status=active
     readers=[Binh], editors=[]
R18: tenant=North, owner=Lan, status=active
     readers=[], editors=[]
R77: tenant=South, owner=Hoa, status=active
     readers=[], editors=[]
```

Actors:

| Actor | Membership scope | Object relationship | Expectation |
| --- | --- | --- | --- |
| Lan | editor@North | Owner of R17 and R18 | Read/edit owned reports if token carries scope |
| Binh | viewer@North | Reader ACL of R17 | Read R17, cannot read R18 |
| Minh | editor@North | No owner/ACL on R17 | Cannot edit R17 via editor role alone |
| Hoa | editor@South | Owner of R77 | Cannot read R17 using South privileges |
| `client:batch` | Dedicated workload | No human membership | Cannot call human routes unless policy grants machine permission |

Lesson policy:

- `report:read`: requires scope `reports.read`, active membership in the same tenant; actor is **owner or in readers/editors ACL**.
- `report:update`: requires scope `reports.write`, role `editor`, actor is **owner or in editors ACL**, updates only `title/summary`.
- `report:export`: **never** inferred from `report:read`; has dedicated action, scope, field policy, MFA, and approval.
- `report:owner:transfer` and `report:share`: dedicated workflows; ordinary metadata PATCH APIs cannot change ownership.
- Archived reports, suspended tenants, or disabled accounts: normal actions disallowed under the example policy.

**The role and ACL structure is a learning example**, not a mandatory universal rule for OAuth or every reporting product. What matters is that the resource server has explicit, testable policies and never grants privileges beyond what trusted sources confirm.

## 12. TypeScript: verified facts and decision types

The code below is **TypeScript pseudocode** illustrating a resource server. Network, database, verifier, HTTP handler, and transaction functions are interfaces to implement; **do not** use this code as a custom-built JWT verification library.

```ts
type Effect = "PERMIT" | "DENY";
type ReportAction = "report:read" | "report:update";
type TenantRole = "viewer" | "editor";
type TokenPrincipalType = "user" | "client";

// Constructed only by a trusted verifier layer after JWT/introspection.
type VerifiedAccessToken = {
  issuer: string;
  audience: string;
  tokenType: "access";
  subjectId: string;
  principalType: TokenPrincipalType;
  clientId: string;
  scopes: readonly string[];
  issuedAtMs: number;
  expiresAtMs: number;
  senderBindingVerified: boolean; // True if required by policy and verified by PEP.
};
type VerifiedSubject = {
  id: string;
  accountActive: boolean;
};
type TenantMembership = {
  subjectId: string;
  tenantId: string;
  role: TenantRole;
  active: boolean;
  expiresAtMs: number;
  version: number;
};
type Tenant = {
  id: string;
  status: "active" | "suspended";
};
type Report = {
  id: string;
  tenantId: string;
  ownerId: string;
  readers: readonly string[];
  editors: readonly string[];
  status: "active" | "archived";
  version: number;
};
type TrustedContext = {
  requestedTenantId: string;
  routeAction: ReportAction;
  reportId: string;
  nowMs: number;
  expectedAudience: "reports-api";
};
type AuthorizationFacts = {
  token: VerifiedAccessToken | null;
  subject: VerifiedSubject | null;
  membership: TenantMembership | null;
  tenant: Tenant | null;
  report: Report | null;
  context: TrustedContext | null;
};
type Decision = {
  effect: Effect;
  reason: string;
  policyVersion: string;
};

const POLICY_VERSION = "reports-resource-server-v1";
const TRUSTED_ISSUER = "https://auth.example.test";

function decide(effect: Effect, reason: string): Decision {
  return { effect, reason, policyVersion: POLICY_VERSION };
}
function safeTime(n: unknown): n is number {
  return typeof n === "number" &&
    Number.isSafeInteger(n) && n >= 0;
}
function hasExactScope(
  token: VerifiedAccessToken, required: string
): boolean {
  return Array.isArray(token.scopes) &&
    token.scopes.every(s => typeof s === "string") &&
    token.scopes.includes(required);
}
```

**Trust boundary:** `VerifiedAccessToken` must be constructed solely from **the result of a trusted verifier library/AS**, never from client-sent JSON or `JSON.parse(Buffer.from(tokenPart,"base64"))`. Naming a type `Verified` makes TypeScript enforce nothing on its own; API contracts and runtime verification are what matter.

## 13. TypeScript PDP: separating token capability from business policy

```ts
function authorizeReport(f: AuthorizationFacts): Decision {
  const { token: t, subject: s, membership: m,
    tenant, report: r, context: c } = f;

  if (!c ||
      (c.routeAction !== "report:read" &&
       c.routeAction !== "report:update") ||
      !safeTime(c.nowMs) ||
      typeof c.requestedTenantId !== "string" ||
      !c.requestedTenantId ||
      typeof c.reportId !== "string" || !c.reportId ||
      c.expectedAudience !== "reports-api") {
    return decide("DENY", "INVALID_CONTEXT_OR_ACTION");
  }

  // Defense-in-depth after verifier, not a substitute for signature/JWKS.
  if (!t || t.issuer !== TRUSTED_ISSUER ||
      t.audience !== c.expectedAudience ||
      t.tokenType !== "access" ||
      t.principalType !== "user" ||
      typeof t.subjectId !== "string" || !t.subjectId ||
      typeof t.clientId !== "string" || !t.clientId ||
      !safeTime(t.issuedAtMs) ||
      !safeTime(t.expiresAtMs) ||
      t.issuedAtMs > c.nowMs ||
      t.expiresAtMs <= c.nowMs) {
    return decide("DENY", "TOKEN_CONTEXT_NOT_ACCEPTABLE");
  }
  // senderBindingVerified is meaningful only after PEP verifies proof.
  // If the API mandates DPoP/mTLS, add the mandatory check here.
  const requiredScope =
    c.routeAction === "report:read" ? "reports.read" : "reports.write";
  if (!hasExactScope(t, requiredScope)) {
    return decide("DENY", "TOKEN_SCOPE_INSUFFICIENT");
  }

  if (!s || s.accountActive !== true ||
      s.id !== t.subjectId) {
    return decide("DENY", "INVALID_OR_INACTIVE_SUBJECT");
  }
  if (!tenant ||
      tenant.id !== c.requestedTenantId ||
      tenant.status !== "active") {
    return decide("DENY", "INVALID_TENANT");
  }
  if (!m || m.active !== true ||
      m.subjectId !== s.id ||
      m.tenantId !== tenant.id ||
      (m.role !== "viewer" && m.role !== "editor") ||
      !safeTime(m.expiresAtMs) ||
      m.expiresAtMs <= c.nowMs ||
      !safeTime(m.version)) {
    return decide("DENY", "MEMBERSHIP_INVALID_OR_OTHER_TENANT");
  }
  if (!r || r.id !== c.reportId ||
      r.tenantId !== tenant.id ||
      typeof r.ownerId !== "string" || !r.ownerId ||
      r.status !== "active" ||
      !safeTime(r.version) ||
      !Array.isArray(r.readers) || !Array.isArray(r.editors) ||
      !r.readers.every(id => typeof id === "string") ||
      !r.editors.every(id => typeof id === "string")) {
    return decide("DENY", "REPORT_NOT_ACCESSIBLE");
  }

  const owner = r.ownerId === s.id;
  const reader = r.readers.includes(s.id);
  const editor = r.editors.includes(s.id);

  if (c.routeAction === "report:read" &&
      (owner || reader || editor)) {
    return decide("PERMIT", "REPORT_READ_ALLOWED");
  }
  if (c.routeAction === "report:update" &&
      m.role === "editor" && (owner || editor)) {
    return decide("PERMIT", "REPORT_UPDATE_ALLOWED");
  }
  return decide("DENY", "OBJECT_ACTION_NOT_GRANTED");
}
```

### Key points when reading the PDP

- **Token first, data permission second:** Tokens with wrong audience/expiry/scope never reach object approval; valid tokens still require membership and ACL/owner.
- **Roles are tenant-scoped:** A North editor cannot edit South's R77, even with `reports.write`.
- **Object permission is specific:** Minh being `editor@North` cannot automatically edit R17 owned by Lan.
- **Read differs from write:** Binh has reader ACL on R17, yet the viewer role cannot PATCH.
- **Denied by default:** Unknown actions, missing facts, archived reports, disabled accounts, or tenant mismatches never yield `PERMIT`.

**Does not replace the verifier:** The PDP above does not check signatures, issuer metadata/JWKS, JWT `nbf`, DPoP proofs, revocation, or token binding; **a real PEP/verifier** must perform those before constructing `VerifiedAccessToken`. If a token profile permits multiple issuers/audiences, policy must evaluate explicitly configured **issuer–audience pairs**, never loosening conditions with wildcards.

**Does not imply field-level authorization:** `REPORT_READ_ALLOWED` in the policy only authorizes entering the handler reading the **defined projection**. If the serializer returns `salaryAmount` or filters by sensitive data, additional field/search policies are required rather than inferring permission from `report:read`.

## 14. Access token verification adapter: a mandatory PEP boundary

The PEP does not simply call `decodeJWT` to return a principal. It invokes an adapter **configured with trusted sources**:

```ts
type TokenVerification =
  | { ok: true; value: VerifiedAccessToken }
  | { ok: false; kind: "invalid" | "unavailable" };

// Contract: helper uses a preconfigured library/token introspection;
// never write JWT crypto or fetch keys from token headers.
async function verifyAccessTokenForReportsAPI(
  authorizationHeader: string | undefined,
  requestProof: unknown
): Promise<TokenVerification> {
  // PSEUDOCODE ADAPTER CONTRACT — implementation omitted:
  // 1. Parse exact Bearer/DPoP scheme per config; reject tokens in URLs.
  // 2. Verifier: signature/issuer/audience/type/exp/nbf/alg/key.
  //    Opaque: trusted AS introspection + active + metadata.
  // 3. If sender-constrained is required: verify mTLS/DPoP proof,
  //    key binding, HTTP method/URL, nonce/jti/replay rules.
  // 4. Normalize sub/clientId/scopes/time with runtime schema.
  // 5. Map principalType user/client from token profile;
  //    never infer it from unverified caller-provided data.
  // 6. Return immutable normalized VERIFIED facts, or invalid/
  //    unavailable. Never fail-open when AS/JWKS fails.
  return trustedAuthLibrary.verifyForResourceServer({
    authorizationHeader, requestProof,
    expectedIssuer: TRUSTED_ISSUER,
    expectedAudience: "reports-api",
    acceptedTokenType: "access",
  });
}
```

**`trustedAuthLibrary` in the example is an interface placeholder**, not a claim that a library with that name exists. A real implementation must use a reputable OAuth/OIDC/JWT verification suite compatible with the AS's token profile, and test token substitution and key rotation. Never let the client call `verifyForResourceServer` directly with arbitrary `expectedIssuer` or `expectedAudience`.

Responses for tokens:

| Verifier outcome | What the API should do |
| --- | --- |
| Missing/wrong scheme token | `401`, do not build a principal |
| Invalid signature, issuer, audience, type, or timestamps | `401`; do not run business logic |
| Valid token lacking scope | Usually `403`; do not read unauthorized resources |
| Verifier/introspection unavailable, no valid evidence | `503` or equivalent service error, **no `PERMIT`** |
| Valid token, sufficient scope | Continue loading facts and calling PDP, **not yet `PERMIT`** |

For OAuth bearer APIs, `WWW-Authenticate` may convey `invalid_token` or `insufficient_scope` per protocol, yet must never disclose raw tokens, customer info, sensitive resource IDs, or internal configuration.

## 15. PEP for reading reports: return only the approved projection

An endpoint:

```http
GET /tenants/North/reports/R17 HTTP/1.1
Authorization: Bearer <access-token-for-reports-api>
```

PEP flow:

1. Verify token and construct authenticated principal.
2. Parse path, determine action `report:read` from handler.
3. Load user status, user membership **in North**, tenant North, and resource **R17@North**.
4. Evaluate PDP from trusted facts.
5. On `PERMIT`, read and serialize only permitted fields, maintaining tenant scope, object scope, and state/version/ACL guards at retrieval time.
6. Audit decision and outcome. Never emit the report before completing checks.

```ts
// PSEUDOCODE: all helpers must be implemented on the server.
async function getReportHandler(request) {
  const auth = await verifyAccessTokenForReportsAPI(
    request.headers.authorization,
    request.verifiedSenderProof
  );
  if (!auth.ok) {
    return auth.kind === "invalid" ? http(401) : http(503);
  }
  const path = parseReportPathStrict(request.params);
  if (!path.ok) return http(422);
  const { tenantId, reportId } = path.value;
  const token = auth.value;

  let subject: VerifiedSubject | null;
  let membership: TenantMembership | null;
  let tenant: Tenant | null;
  let report: Report | null;
  try {
    subject = await identityStore.loadUser(token.subjectId);
    membership = await pip.loadMembership(token.subjectId, tenantId);
    tenant = await db.tenants.findById(tenantId);
    report = await db.reports.findFirst({
      where: { id: reportId, tenantId },
      select: {
        id: true, tenantId: true, ownerId: true,
        readers: true, editors: true, status: true, version: true,
      },
    });
  } catch {
    auditDependencyFailureSafely({
      subjectId: token.subjectId, tenantId, action: "report:read",
    });
    return http(503);
  }
  if (!report) return http(404);

  const facts: AuthorizationFacts = {
    token, subject, membership, tenant, report,
    context: {
      requestedTenantId: tenantId,
      reportId,
      routeAction: "report:read", // Server-fixed action.
      nowMs: trustedServerNowMs(),
      expectedAudience: "reports-api",
    },
  };
  let policy: Decision;
  try {
    policy = authorizeReport(facts);
  } catch {
    return http(503);
  }
  if (policy.effect !== "PERMIT") {
    auditAuthorizationDeniedSafely({
      actorId: token.subjectId, tenantId, reportId,
      action: "report:read", reason: policy.reason,
    });
    return http(403);
  }

  try {
    const response = await readAuthorizedReportProjection({
      tenantId, reportId,
      verifiedActorId: token.subjectId,
      verifiedAccessContext: token, // Verified facts, not raw Bearer.
      expectedReportVersion: report.version,
      expectedMembershipVersion: membership!.version,
      fields: ["id", "title", "summary"],
      revalidateAtRead: true,
    });
    auditAuthorizationOutcomeSafely({
      actorId: token.subjectId, tenantId, reportId,
      action: "report:read", outcome: "returned",
      policyVersion: policy.policyVersion,
    });
    return http(200, response);
  } catch (error) {
    return safeReadError(error); // 403/404/409/503.
  }
}
```

**A real `readAuthorizedReportProjection` must be implemented**, with server-side SQL projection/key mapping, tenant scope, and matching version/ACL conditions. It must never return the raw ORM entity containing PII, tokens, or hidden fields. For sensitive access, auditing should be designed not to drop trails when responses/transactions fail; the pseudo-call `auditAuthorizationOutcomeSafely` does not guarantee audit durability by itself.

**A TOCTOU consideration:** Token or membership may be revoked after PDP `PERMIT`. Passing `expectedMembershipVersion` is only part of the solution; if permission state resides in another service's DB, an authz epoch/revalidation or explicit consistency protocol is needed. Never claim an arbitrary `version` number alone prevents all races.

## 16. PEP for writing reports: do not spread body into the database

A safe PATCH only allows modifying **`title` and `summary`** under the example policy. The client must not alter `tenantId`, `ownerId`, `readers`, `editors`, `classification`, or `version` via mass assignment.

```http
PATCH /tenants/North/reports/R17 HTTP/1.1
Authorization: Bearer <access-token-with-reports.write>
Content-Type: application/json
If-Match: "v7"

{"title":"Updated report"}
```

```ts
// PSEUDOCODE: parse, DB, audit, and transaction must be implemented.
async function patchReportHandler(request) {
  const auth = await verifyAccessTokenForReportsAPI(
    request.headers.authorization, request.verifiedSenderProof
  );
  if (!auth.ok) {
    return auth.kind === "invalid" ? http(401) : http(503);
  }
  const path = parseReportPathStrict(request.params);
  const body = parseReportPatchStrict(request.body);
  const version = parseIfMatchVersion(request.headers["if-match"]);
  if (!path.ok || !body.ok || !version.ok) return http(422);
  const { tenantId, reportId } = path.value;
  const token = auth.value;

  let subject: VerifiedSubject | null;
  let membership: TenantMembership | null;
  let tenant: Tenant | null;
  let report: Report | null;
  try {
    subject = await identityStore.loadUser(token.subjectId);
    membership = await pip.loadMembership(token.subjectId, tenantId);
    tenant = await db.tenants.findById(tenantId);
    report = await db.reports.findFirst({
      where: { id: reportId, tenantId },
      select: {
        id: true, tenantId: true, ownerId: true,
        readers: true, editors: true, status: true, version: true,
      },
    });
  } catch {
    return http(503);
  }
  if (!report) return http(404);

  let policy: Decision;
  try {
    policy = authorizeReport({
      token, subject, membership, tenant, report,
      context: {
        requestedTenantId: tenantId, reportId,
        routeAction: "report:update",
        nowMs: trustedServerNowMs(),
        expectedAudience: "reports-api",
      },
    });
  } catch {
    return http(503); // PDP error must never turn into PERMIT.
  }
  if (policy.effect !== "PERMIT") {
    auditAuthorizationDeniedSafely({
      actorId: token.subjectId, tenantId, reportId,
      action: "report:update", reason: policy.reason,
    });
    return http(403);
  }
  if (version.value !== report.version) {
    return http(409); // If-Match does not match checked snapshot.
  }

  try {
    // Helper must reauthorize at commit (role, ACL, tenant,
    // token/session freshness, status), checking CAS/version.
    // Only parsed/allowlisted fields are written; atomic reject.
    const saved = await updateReportTransactionally({
      tenantId, reportId,
      verifiedActorId: token.subjectId,
      verifiedAccessContext: token, // Accepted only from trusted PEP/verifier.
      action: "report:update",
      expectedVersion: version.value,
      expectedReportVersion: report.version,
      expectedMembershipVersion: membership!.version,
      authorizedPatch: body.value,
      reauthorizeAtCommit: true,
      policyVersion: policy.policyVersion,
    });
    return http(200, serializeSafeReportReceipt(saved));
  } catch (error) {
    return safeWriteError(error); // 403/404/409/503.
  }
}
```

**Strict schemas** should reject unknown fields, duplicate keys if parsers might accept them, JSON Patch paths outside the allowlist, unexpected nested objects, and invalid values. A PATCH containing **one valid field and one forbidden field** must not partially write when semantics require atomicity.

### Illustrative SQL enforcing tenant and version

```sql
-- PostgreSQL pseudocode after PEP/PDP permitted editing title.
UPDATE reports
SET title = :validated_title,
    version = version + 1
WHERE id = :report_id
  AND tenant_id = :authorized_tenant_id
  AND status = 'active'
  AND version = :expected_version
RETURNING id, tenant_id, version;
```

SQL only enforces **scope and CAS** on the shown columns; it **does not verify tokens, roles, or ACLs by itself**. All other permissions must be re-checked within a transaction/consistent protocol. If the update returns 0 rows, never return `200` and never emit a fake "updated" event.

## 17. Tenant isolation: token claims and paths are not grants

Suppose a token carries `tenant=North`, or a list of tenants the user ever belonged to. That remains only a **claim issued at one point in time**; the resource server must verify current membership in the **requested tenant** and ensure the resource actually belongs to that tenant.

An easy-to-break query:

```sql
-- WRONG: knowing report ID allows reading, missing tenant scope.
SELECT * FROM reports WHERE id = :id;
```

A better query at the data layer:

```sql
SELECT id, tenant_id, owner_id, status, version
FROM reports
WHERE id = :report_id
  AND tenant_id = :authorized_tenant_id;
```

Afterward, PEP/PDP must still check whether the **subject has permission for the action on that exact row**. DB RLS can serve as an additional defense layer if session tenant context is set properly per request/transaction and does not leak across connection pools. It does not replace object ACLs or field-level checks.

### Common tenant mistakes

| Situation | Response |
| --- | --- |
| Binh's North token calls `/tenants/South/reports/R77` | Do not borrow North scope; check South membership and R77 ACL |
| Path North, report ID belongs to South | Do not retrieve mistakenly, `404`/deny |
| PATCH body adds `tenantId=South` | Reject forbidden field, do not move object |
| Gateway sends `X-Tenant-Id=North` while request targets South | Reject on mismatch per authentication contract |
| Cache key is only `reportId`, lacking tenant/principal | May leak cross-tenant; must protect/partition |
| Search/report list omits tenant filter before query | May leak rows/counts/aggregates of other tenants |

**Do not confuse selector with permission:** the URL path states which tenant the caller **wants** to operate in; IAM/PIP and policy tell whether the caller **is permitted** in that tenant.

## 18. Field-level authorization, lists, and exports on the resource server

Even a GET detail that checks the object can leak fields if the serializer returns the raw entity:

```ts
// WRONG: report ORM may contain salary, privateNotes, tenant keys.
return http(200, reportRow);

// RIGHT DIRECTION: limited server DTO/projection and field policy.
return serializeReportProjection(
  authorizedReportRow,
  ["id", "title", "summary"]
);
```

**Channels that must be protected**:

- **GET detail:** only permitted projection; parameters like `?fields=*` must not unlock all fields.
- **List/search:** each row has different owner/ACL; never use R17 permission to return R18. Filters/sorts/counts/aggregates can reveal sensitive fields.
- **PATCH/PUT:** field allowlist; never mass-assign `ownerId` or `tenantId`.
- **Export:** requires `report:export` action, `reports.export` scope, and field/row/destination policy, potentially adding MFA/approval.
- **GraphQL/gRPC:** check every operation/resolver, nested field, and field mask, not just REST middleware.
- **Errors/logs/events:** never echo raw tokens, full entities, or secret fields in exceptions/traces/outboxes.
- **Download URLs:** object storage signed URLs have dedicated scope and TTL; never treat GET report permission as permission to download any file.

If `report:read` only grants reading metadata, a derived field (from revenue/salary) can still disclose forbidden values. Govern access by **data semantics**, not merely field names.

## 19. Gateways and microservices: who is trusted, who must re-check?

A system might look like:

```text
Internet -> Gateway -> Reports API -> Report metadata service
                        |          -> Authorization/PIP service
                        |          -> Export worker
                        |          -> Object storage
```

The gateway can verify the access token first, yet **Reports API must still maintain its own trust boundary and policy**. Questions to answer:

1. Can the gateway be **bypassed** via an internal port/direct service URL?
2. How is client identity conveyed to the API: original token, **exchanged downstream token**, or authenticated headers over mTLS/mesh?
3. Does the API verify the **source of identity context**? Can a direct request send forged `X-User-Id: admin` or `X-Roles: owner`?
4. When Reports API calls Export Service, does the downstream service know the **original actor, client/workload identity, audience, and action**, or does it see only an overly powerful service account?
5. Could a token or permission context for service A be inadvertently reused at service B?

### Two common identity propagation models

| Model | How it works | Protection conditions |
| --- | --- | --- |
| **Each service verifies token** | Each API verifies access tokens with its own audience | Appropriate token per service; never pass through wrong audience |
| **Gateway verifies + internal context** | Gateway passes verified identity over a protected channel | Accept headers only from authenticated gateway, strip client headers, prevent bypass; resource policy remains at service |

A variant is **token exchange/on-behalf-of**, where an intermediate service requests a new token with the appropriate audience/scope for downstream. Downstream **must not** accept tokens issued for gateway/reports-api if `aud` does not include the downstream service.

**Never use `trusted network` or mTLS alone as business authorization.** mTLS can authenticate the calling **workload**, yet which data a worker may read still depends on tenant, action, job scope, and delegated permissions.

### Watch out for metadata headers

Headers like `X-Authenticated-User`, `X-Tenant-Id`, `X-Scopes` are useful when the gateway is an authenticated trusted source. Yet if the API sits on a directly reachable network, an attacker can **send those headers themselves**. The gateway must strip/overwrite incoming headers, and downstream must accept them only from trusted peers/mesh and verify signed/bound payloads when needed.

## 20. User tokens, client credentials, and on-behalf-of are not the same

Different principals require different policies:

| Token/request type | Represented subject | Appropriate permissions |
| --- | --- | --- |
| User delegated access token | Authenticated user in an appropriate client flow | Scope + user's role/membership/ACL/tenant |
| Client credentials access token | Application/service identity, **no interactive user** | Dedicated service permissions and tenant/resource allowlist |
| Token exchange / OBO | End caller and service bound per profile | Downstream checks workload and delegated scope/actor chain |
| Scheduled system job | Workload principal and trusted job record | Action/tenant/resource/TTL from scheduler/PAP |
| Support impersonation | Real support actor + target user + approval/session | Dedicated workflow, never swap `sub` via body/header |

The illustrative PDP code in Section 13 intentionally requires `principalType="user"`. **Client credentials tokens will be rejected** by both user handlers, even if the service account holds `reports.read`. If the product needs services to read reports:

- Create explicit workload routes/permissions (e.g., `report:read:service`), never letting client tokens forge `sub=user:lan`.
- Verify client ID/workload identity, audience, token binding, and server-granted tenant/resource grants.
- If a service acts **on behalf of a user**, prove the delegation/OBO or job request remains valid; service technical privileges **must not amplify** user privileges.
- Audit **initiating user + executing workload**, never swapping identities.

### Confused deputy

Suppose Binh can read only R17, while Reports API holds a service credential able to read all North reports. If Binh changes the parameter to R18 and the API queries the DB with its service credential **without** checking R18's ACL, the API has become a **confused deputy**: using the service's broad privileges to act outside Binh's authorization.

Defense is **service-side authorization with the initiator's facts and the exact target resource**, not merely service-to-service authentication.

## 21. Bearer tokens, DPoP, mTLS, and replay prevention

**Bearer access tokens** operate under the rule "whoever holds a valid token can present it" within applicable limits. Tokens leaked via logs, URLs, local storage, browser extensions, or proxies can be replayed while still valid.

Measures that can be combined:

- **TLS** in transit; never put access tokens in URLs/query strings.
- **Short token TTLs**, rotate/refresh via proper client flows, and limit scopes/audiences.
- **Sender-constrained tokens**, such as DPoP or mTLS certificate-bound tokens, so possessing the token alone is insufficient. The resource server must verify the **request proof**, binding to the token, method/URL, and replay controls per profile.
- **Revocation/introspection** when immediate status is needed; expired/revoked tokens must stop being permitted.
- **Audit/rate limiting/detection** by actor, client, token fingerprint, tenant, resource/action; never log raw tokens.

### DPoP or certificate-bound tokens do not replace data permissions

Even when a request proves possession of a DPoP token's key, the API must still check whether Binh may read R17. Proving the **sender** answers "who is presenting the token" per profile, **not** "who owns report R17".

Likewise, mTLS between two services proves workload identity/channel, not user roles, ACLs, or tenants. Neither DPoP nor mTLS solves XSS, phishing, stale permissions, or BOLA bugs by itself.

## 22. Designing errors and fail-closed behavior

| Event | Decision | Suggested behavior |
| --- | --- | --- |
| No access token | Unauthenticated | `401` |
| Wrong issuer/audience/type/signature/expired token | Invalid credential | `401`, do not execute business logic |
| JWT key lookup/introspection timeout | Cannot verify | `503` or safe error, no `PERMIT` |
| Valid token lacking scope | Lacks action capability | `403` + appropriate OAuth protocol |
| Valid scope but lacks North membership | Lacks tenant access | `403`/`404`, do not disclose object |
| Valid role but report outside ACL/owner | Lacks object permission | `403`/`404` |
| Report archived/tenant suspended | Fails policy | `403`/`409` per business contract, no operation |
| DB/PIP/PDP unavailable | `INDETERMINATE` | Safe service error, never fall back to allow |
| Permission revoked between check and commit | Do not use stale decision | Revalidate/CAS/conflict, rollback |
| Input body contains forbidden field | Insufficient field permission | Reject before write; no partial side effects |
| Queued export job after user loses permissions | Must not inherit old rights indefinitely | Reauthorize at execute or use explicit TTL job grant |

**401 and 403 are not the "only proof" of security.** A handler returning 403 after writing the DB, creating an export, or emitting an event is an **authorization failure**. Tests must assert **zero side effects**.

### Reducing leaks through error responses

- For out-of-tenant resources, return 404 when the contract requires anti-enumeration, consistently per action.
- Never echo `Authorization` headers, access tokens, secrets, DB rows, or policy expressions in messages.
- `WWW-Authenticate` should expose only needed error/capability hints for the client, avoiding revealing object IDs or unauthorized tenant info.
- Rate limit repeated probes across varying IDs; this is a **supporting control**, not a replacement for ACLs.

## 23. Caching, permission revocation, and consistency

Resource servers commonly cache:

1. **JWKS/verification keys** by issuer and rotation policy.
2. **Introspection results** by token + issuer/audience, `exp`, and revocation contract.
3. **Membership/ACLs** by actor, tenant, resource, permission version.
4. **Policy decisions** by actor, action, resource, context, policyVersion, expiry.
5. **API responses** by projection/tenant/actor or equivalent safe shared-cache mechanism.

A dangerous key:

```text
cache key = reportId
value = fullReportJSON fetched with HR/admin rights
```

Binh could be served a cached response from Lan's/HR's request. A safe design does not merely add `tenantId` to the key; for data authorized by owner/ACL and fields, it also needs **principal, action, projection, and grant freshness**, or no shared caching at all.

### Permission changes between steps

```mermaid
sequenceDiagram
    actor C as Client Binh
    participant API as Resource server
    participant PDP as PDP
    participant PIP as Membership/ACL store
    participant DB as Reports DB
    C->>API: PATCH R17
    API->>PIP: Binh editor@North, R17 editor ACL
    API->>PDP: report:update(R17)
    PDP-->>API: PERMIT at T1
    PIP-->>API: Admin revokes editor ACL at T2
    API->>DB: Conditional update / reauthorize T3
    alt Grant still valid per consistency contract
        DB-->>API: Commit + audit/outbox
        API-->>C: Success
    else Permission or version changed
        DB-->>API: Rollback / conflict
        API-->>C: 403/409; do not write
    end
```

**TOCTOU**: time of check differs from time of use. A token valid for 10 minutes does not guarantee membership/ACL remain unchanged. If **immediate revocation** is required, there must be epoch synchronization, invalidation, online checks, locks, or an equivalent protocol at the effective point. A long cache TTL creates a stale window and must not be called "immediate".

### Do not force every system to be fully synchronous

An eventually consistent design can be valid for low-risk data **if the stale window is declared and controlled**, with short TTLs/monitoring and no caching for sensitive operations. For privilege changes, money transfers, PII exports, or admin actions, stronger consistency guarantees should apply.

## 24. Auditing and observing resource server decisions

Useful audits must distinguish **token validation**, **policy decision**, and **execution outcome**:

| Audit field | Example | Why |
| --- | --- | --- |
| `requestId` / `traceId` | `req-17` | Correlates gateway, API, DB, worker |
| `actorId` / `principalType` | `user:binh` / user | Who acted |
| `clientId` | `dashboard-web` | OAuth client calling API |
| `tokenFingerprint` | Short hash/ID | Correlates events without logging raw token |
| `issuer` / `audience` | AS and reports-api | Analyzes token confusion |
| `tenantId` / `reportId` | North / R17 | Resource scope |
| `action` | `report:read` | Actual operation |
| `decision` / `reason` | DENY / OBJECT_ACTION_NOT_GRANTED | Why blocked |
| `policyVersion` | `reports-resource-server-v1` | Traces applied rule |
| `membership/ACL version` | 12 / 7 | Aids investigating stale grants |
| `executionOutcome` | `blocked` / `returned` / `committed` | Separates PERMIT from success |
| `occurredAt` | Server UTC | Event timeline |

Example audit:

```json
{
  "requestId": "req-17",
  "actorId": "user:binh",
  "principalType": "user",
  "clientId": "dashboard-web",
  "tenantId": "North",
  "resourceType": "report",
  "resourceId": "R18",
  "action": "report:read",
  "decision": "DENY",
  "reason": "OBJECT_ACTION_NOT_GRANTED",
  "policyVersion": "reports-resource-server-v1",
  "executionOutcome": "blocked"
}
```

**Do not record** raw Bearer/DPoP tokens, cookies, passwords, MFA secrets, report contents, or PII beyond audit needs. Fields like policy reason can be sensitive; audit viewers themselves need dedicated roles, tenants, and field-level access.

### When an action succeeds

If GET actually returned a projection, the outcome can be `returned`. If PATCH committed 1 row and an outbox entry in the same transaction, the outcome is `committed`. If PDP returned `PERMIT` yet the DB hit a conflict, record outcome `conflict`, **never** "updated". For async exports, `job created` differs from `file delivered`.

**Security monitoring:** track audience mismatches, token type confusion, PIP timeouts, repeated 403s across IDs, cross-tenant attempts, revoked token usage, permission spikes, and audit/outbox queues, while avoiding logging secrets.

## 25. Common anti-patterns in API resource servers

| Anti-pattern | Vulnerability | Fix |
| --- | --- | --- |
| `JWT.decode` returns `sub` and trusts it | Identity/role spoofing | Verify signature/issuer/audience/expiry/type from trusted source |
| Signature verified without checking `aud` | Tokens for other APIs accepted | Bind resource audience |
| Accepting `id_token` as `access_token` | Token substitution | Explicit token type/profile |
| Allowing `alg=none`/non-allowlisted algorithms | Crypto verification bypass | Preconfigured algorithm and key policy |
| Fetching keys via client-supplied `jku` | Key confusion/SSRF | JWKS from trusted issuer configuration |
| Introspection `active=true` treated as PERMIT | Skips business object/tenant | Continue to PDP with membership/ACL/resource |
| `scope.includes("read")` | Substring/alias confusion | Parse scopes into a set, exact match |
| `reports.read` grants reading all tenants | BOLA/cross-tenant | Object/tenant policy at resource server |
| `role=admin` in body/header grants rights | Privilege escalation | Roles from PIP/policy-permitted verified JWT claims |
| `if loggedIn then report:export` | BFLA | Action + scope + export permission |
| GET verifies auth, PATCH forgets middleware | Function-level bypass | PEP on every method/route |
| Gateway verifies then backend trusts direct calls | Gateway bypass | Internal authentication and service PEP |
| Gateway forwards unstripped client `X-User-Id` | Header spoofing | Strip/overwrite headers, trusted channel |
| Passing `aud=reports-api` token to payments-api | Token audience confusion | Token exchange or rightly-audienced token |
| Service account uses root rights on behalf of user | Confused deputy | OBO/job grant + workload permission, tenant ACL |
| ORM `where: { id }` lacking tenant | Cross-tenant object access | Tenant-scoped queries, composite constraints/RLS by design |
| PATCH `data: request.body` | Mass assignment of owner/tenant/role | Strict schema + field allowlist |
| Serializer `return reportRow` | Field-level data leak | Authorized projection, nested/derived field policy |
| Caching `reportId -> full JSON` | Reuses high-privilege user data | Partition by tenant/actor/action/projection/version |
| Valid JWT/cert assumed to mean role still active | Stale permissions after revocation | Membership/current policy check or authz epoch |
| Worker trusts queue message action/tenant/client | Unauthorized data export | Trusted job record + execution-time revalidation |
| PIP/JWKS error → fallback `allow` | Fail-open | Deny/unavailable, audit/monitor |
| Returning 403 after INSERT outbox/update | Unauthorized side effects | Authorize first, transaction/rollback, verify outcome |
| Audit logs raw `Authorization` | Bearer token leak | Fingerprint/minimal metadata |

**Quick rule of thumb:** If swapping only `reportId`, `tenantId`, HTTP method, GraphQL selection, or token audience still causes the API to return data, check whether the server is merely performing "token validation" instead of real authorization.

## 26. API resource server test matrix

**Fixed fixtures:** Reports API trusts only issuer `https://auth.example.test`, audience `reports-api`, and **access tokens** matching its profile. Lan is active, `editor@North`, owner of R17/R18. Binh is active, `viewer@North`, reader ACL on R17, no ACL on R18. Minh is active, `editor@North` with no owner/ACL on R17. Hoa is active, `editor@South`, owner of R77. Tenants North/South are active; R17/R18/R77 are active unless stated otherwise. Report fields `id/title/summary` are permitted under read API; `ownerId/tenantId` cannot be modified via PATCH. Test tokens are valid with corresponding scopes unless noted per case.

| Case | Input or scenario | Expected |
| --- | --- | --- |
| 1 | Binh uses access token with right issuer/aud/scope to read R17 | `PERMIT` if current ACL/tenant/resource valid |
| 2 | Binh reads R18 in same North by changing ID | `DENY`, do not expose R18 (BOLA/IDOR) |
| 3 | Binh reads R77 in South | `DENY` if Binh lacks South privileges |
| 4 | Lan reads R17 with `reports.read`, North editor role | `PERMIT` per owner policy |
| 5 | Minh has North editor without owner/ACL on R17, tries PATCH | `DENY` |
| 6 | Binh has only `reports.read`, tries PATCH R17 | `DENY` due to missing scope/write permission |
| 7 | Binh has `reports.write` but viewer role, tries PATCH R17 | `DENY` per business policy |
| 8 | Lan has `reports.write`, PATCHes R17 `title` | May `PERMIT`, only title changes |
| 9 | Lan PATCHes `ownerId` via generic update | Reject forbidden field, owner unchanged |
| 10 | Lan PATCHes `tenantId=South` | Reject, do not move tenant |
| 11 | Lan PATCHes `title + ownerId` in one atomic request | Entire patch rejected, title unchanged |
| 12 | Client sends **missing** token | `401`, do not run business PDP |
| 13 | Token with invalid signature | `401`, do not trust `sub/scope` |
| 14 | JWT `alg=none` | Reject |
| 15 | Token issuer differs from `TRUSTED_ISSUER` | Reject |
| 16 | Token aud `billing-api` sent to Reports API | Reject, never skip audience |
| 17 | Token for `reports-api` called against payments-api | Payments API must reject on audience mismatch |
| 18 | OIDC ID token used as access token | Reject token type/profile |
| 19 | Refresh token sent in Authorization header | Reject, never use as access token |
| 20 | Token expired at exact `exp` | Reject (`now >= exp`) |
| 21 | Token with future `nbf` | Reject not-yet-valid token |
| 22 | Nonsensical `iat` / wrong required claim types | Reject per token profile |
| 23 | JWT header `jku` points to client-controlled key server | Never fetch arbitrary trust keys |
| 24 | Properly signed token with `scope=reports.readall` | Must not substring-match `reports.read` |
| 25 | Token missing `reports.read`, resource in ACL | `DENY` |
| 26 | Token has `reports.read`, Binh's account disabled | `DENY` |
| 27 | Token has right scope, Binh@North membership expired | `DENY` |
| 28 | Binh's membership moved to South, token claim still says North | Do not use stale claim for North access |
| 29 | Tenant North suspended | `DENY` per policy |
| 30 | Report R17 archived | `DENY` for normal actions |
| 31 | R17 owner/ACL changes between PDP and read | Guard/revalidation protects per consistency contract |
| 32 | PATCH R17 stale version | Conflict/rollback, no lost update |
| 33 | GET path North yet R77 belongs to South | `404`/deny, query never touches South data |
| 34 | Client sends `X-User-Id: user:lan` | Cannot spoof actor; header untrusted |
| 35 | Client sends `X-Tenant-Id: South` to write North R17 | Do not change resource tenant, check mismatch |
| 36 | Client credentials token used on user-only report handler | `DENY` per illustrative PDP |
| 37 | Worker holds strong service credential, user Binh requests exporting R18 | Do not export without matching job grant/ACL |
| 38 | Token for reports-api passed through to downstream with different audience | Downstream rejects or uses proper token exchange |
| 39 | GraphQL resolver `report(id:R18)` skips REST ACL | Fail; requires PEP at resolver/service |
| 40 | gRPC GetReport skips token audience validation | Fail, inequivalent service authz |
| 41 | GraphQL alias/nested field opens secret bypassing projection | Fail, field-level bypass |
| 42 | GET `?fields=*` returns raw ORM entity | Fail, authorized projection only |
| 43 | List returns R17 and R18 to Binh after checking R17 | Fail; object permissions are per row |
| 44 | Sort/filter by forbidden salary field | Must not infer unauthorized info |
| 45 | CSV export passes via `reports.read` instead of `reports.export` | Fail, BFLA/export bypass |
| 46 | Admin's cached R17 response served to Binh | Fail, proper cache partitioning/projection |
| 47 | Introspection returns `active=false` | Reject token, stop using it |
| 48 | Introspection timeout/JWKS unavailable | No PERMIT without valid evidence per freshness contract |
| 49 | DPoP token has valid `cnf` but invalid request proof | Reject when sender-bound token required |
| 50 | Replay DPoP proof `jti` within replay window | Reject per DPoP replay policy |
| 51 | Token revoked while JWT `exp` far in future | Stop permitting past revocation mark per contract |
| 52 | Resource server caches North editor role and uses it in South | Fail; role bindings are tenant-scoped |
| 53 | PATCH returns `403` yet DB title changed | Fail; unauthorized side effect |
| 54 | POST export returns `403` yet CSV file created | Fail; worker/storage must also guard |
| 55 | Audit log contains raw Bearer token | Fail; secret leak |
| 56 | Audit says `PERMIT` while DB transaction rolled back | Do not log `committed`; separate decision/execution |
| 57 | North tenant admin reads any private report lacking ACL | Do not auto-PERMIT unless policy allows override |
| 58 | User sets `body.action=report:read` in PATCH | Route still enforces `report:update` |
| 59 | User calls backend directly bypassing gateway | Backend must reject lacking trust/token and object PEP |
| 60 | Worker processes export job after user revocation | Revalidate at execute or honor time-bounded job grant per policy |

### Testing at which layers?

1. **Token-verifier tests:** issuer, audience, signature, key rotation/kid, `exp/nbf/iat`, token type, JWT vs. opaque, introspection inactive/unavailable, sender-binding/replay if applicable.
2. **PDP unit tests:** active actor, scope/action, tenant-scoped role, owner/ACL, report status, unknown action, missing facts, and deny precedence.
3. **API integration:** real requests with token fixtures, varying paths/methods/bodies, token substitution, route mismatches, field-level responses.
4. **DB/transactions:** tenant-scoped queries, CAS/versioning, revoked ACL at commit, atomic PATCH, zero updates/outbox on deny.
5. **Microservices/workers:** gateway bypass, service tokens, OBO, token exchange, spoofed queue jobs, export/download rights.
6. **Cache/audit/privacy:** cache poisoning across principals/tenants, raw token logging, missing audit/outbox, and policy version.
7. **Failure injection:** JWKS/introspection timeouts, PIP outages, PDP exceptions, DB conflicts, event relay failures, token rotation.

**Negative tests must inspect real consequences**: response JSON/headers, DB state, outbox, queues, exported files, caches, and audits. If the response is `403` yet data or tasks were emitted, authorization still failed.

## 27. Property-based tests and invariants to preserve

### 27.1. Independent test oracles alongside the PDP

```ts
// PSEUDOCODE: fixtures built from independent business requirements.
const cases = [
  { actor: "binh", tenant: "North", report: "R17",
    action: "report:read", expected: "PERMIT" },
  { actor: "binh", tenant: "North", report: "R18",
    action: "report:read", expected: "DENY" },
  { actor: "minh", tenant: "North", report: "R17",
    action: "report:update", expected: "DENY" },
  { actor: "lan", tenant: "North", report: "R17",
    action: "report:update", expected: "PERMIT" },
  { actor: "hoa", tenant: "South", report: "R17",
    action: "report:read", expected: "DENY" },
] as const;

for (const tc of cases) {
  const facts = loadTrustedReportFactsFixture(tc);
  const decision = authorizeReport(facts);
  assertEqual(decision.effect, tc.expected);
}
```

**Note:** `loadTrustedReportFactsFixture` and `assertEqual` are illustrative test framework helpers. This PDP unit test **does not verify** real JWT signatures or transactions; integration tests must invoke the gateway/resource server with real verifiers and test DBs.

### 27.2. Strong invariants

- **Audience binding:** Changing `aud` to another API never turns `DENY` into `PERMIT` at reports-api.
- **Scope attenuation:** Removing a required scope from a valid token must prevent the corresponding action from returning `PERMIT`.
- **Tenant isolation:** Changing `tenantId` or `resource.tenantId` to another tenant never yields `PERMIT`.
- **Object isolation:** Swapping report R17 to R18 cannot preserve `PERMIT` when the actor lacks ownership/ACL on R18.
- **Method/action isolation:** Changing GET to PATCH/POST export never preserves read access without write/export policy.
- **No write-on-deny:** When PDP rejects or the schema contains forbidden fields, the entire write transaction produces zero unauthorized side effects.
- **Fail closed:** Unverified fact sources, parser errors, or verifier/PIP/PDP unavailability must never auto-PERMIT.
- **Revocation:** Past the system's guaranteed revocation point, no new commits occur based on revoked permissions.
- **Projection integrity:** Adding a new field to the ORM/GraphQL must not cause the API to return an unpolicied field.
- **Audit correctness:** `PERMIT` differs from `committed`/`returned`; events reflect actual execution.

Fuzz token claim types, multiple audiences, token `scope` encodings, malformed JWTs, unknown `kid`s, duplicate JSON keys, route encodings, UUID/opaque IDs, HTTP method overrides, nested GraphQL fields, and CAS concurrency. **Never** run uncontrolled fuzz payloads against production data; security fixtures should use synthetic data.

## 28. Scenario exercise

A multi-tenant reporting API accepts OAuth access tokens. The system has North and South. Binh is `viewer@North`, allowed to read R17 via ACL but lacking rights to R18; Lan is `editor@North` and owns R17/R18; Hoa is `editor@South` and owns R77. Access tokens for Reports API must be issued by a trusted AS with audience `reports-api` and appropriate scopes. The API enforces business authorization on the server.

**Determine allow or deny, which check is responsible, and what evidence to look for when testing:**

1. Binh has a valid `reports.read` token and reads R17.
2. Binh uses that token to read R18 by changing `/reports/R17` to `/reports/R18`.
3. Binh sends a login ID token with `sub=user:binh` instead of an access token.
4. Lan has `reports.write` and owns R17; she PATCHes `{"title":"V2","tenantId":"South"}`.
5. A token for `billing-api` carrying `reports.read` is sent to Reports API.
6. Reports API calls Worker API using a strong service credential to export R18 for Binh, yet Binh can only read R17.
7. The JWT is unexpired and validly signed, yet Binh's North membership was just revoked.
8. Gateway verified the token, yet Reports API accepts direct requests with `X-User-Id: user:lan` without an authenticated gateway channel.
9. GET response shows only `title`, yet search lets Binh filter by `salaryAmount`.
10. PDP gave Lan `PERMIT report:update`, yet before commit R17 changed owner; API still updates and logs "success".
11. Resource server introspects an opaque token and receives `active=true`. May it skip the ACL?
12. A service sends a `client_credentials` token to call a user-only endpoint; the token has the right audience and `reports.read`.

**Reference answers:**

| Q | Verdict | Why |
| --- | --- | --- |
| 1 | May `PERMIT` | Valid token + Binh active@North + reader ACL R17 + active resource |
| 2 | `DENY` | BOLA/IDOR: token/scope does not unlock R18 ACL |
| 3 | Reject `401` | ID token does not substitute for RS access token |
| 4 | Reject atomic PATCH | `tenantId` is not in the write allowlist; do not commit title |
| 5 | Reject token | Wrong audience regardless of identical scope |
| 6 | Do not export | Confused deputy; strong service privileges do not override delegated user policy |
| 7 | `DENY` once revocation takes effect | Must check current membership/authorization epoch instead of token `exp` alone |
| 8 | Dangerous bypass | Spoofed identity header; protect gateway trust boundary and service PEP |
| 9 | Fail | Filter/search is also a channel to infer unauthorized fields |
| 10 | Fail | TOCTOU; need reauthorization/CAS and accurate outcome auditing |
| 11 | **No** | `active=true` only confirms the token is active; object/tenant PDP remains mandatory |
| 12 | `DENY` per sample policy | Client credentials represent a workload, not a human user |

### Extension exercise

Design `POST /tenants/{t}/reports/{id}/export` with constraints: export only `id/title/summary`; user must hold `reports.export` scope, `editor` role in the right tenant, object permission, and MFA within 5 minutes; export requests are processed by workers within 10 minutes; downloaded files have dedicated TTL and permissions. Specify:

- Actions at the API and worker, and PIP/PDP facts needed at each step.
- How to bind the job record to actor, tenant, resource, field set, TTL, and policyVersion.
- How to avoid using a service account to export files for a user whose access was revoked.
- Distinct audit fields for `job accepted`, `export committed`, and `file downloaded`.
- Test cases for cross-tenant, queue redelivery, revocation, expired job, and CSV containing forbidden fields.

## 29. Resource server implementation checklist

- [ ] Distinguish **AS/IdP, OAuth client, resource server, and gateway**.
- [ ] Accept only **profile-valid access tokens**, never using ID tokens/refresh tokens for APIs.
- [ ] JWT verifier checks **issuer, signature/alg/key, audience, type, exp/nbf**, and required claims; never decode blindly to trust privileges.
- [ ] JWKS/trust config is pinned per issuer; key rotation and lookups fail closed.
- [ ] Opaque tokens pass through trusted introspection; `active=true` does not replace business authorization.
- [ ] If DPoP/mTLS sender-constrained, verify proof/certificate binding on the real request.
- [ ] Scopes are parsed strictly and mapped to **server-determined actions**.
- [ ] All REST/GraphQL/gRPC/worker paths have a **PEP**; never enforce solely in UI or gateway.
- [ ] PDP evaluates **subject – action – resource – context**, combining RBAC, ABAC, owner/ACL, tenant, and fields.
- [ ] Membership, owner/ACL, and tenant/report states are loaded from authoritative sources, never trusting client body/headers.
- [ ] Queries/UPDATEs always constrain **tenant and object**, using transactions/CAS/revalidation as needed.
- [ ] Admin roles or access scopes do not implicitly allow reading/editing any object, exporting, or changing owners.
- [ ] POST/PATCH use strict schemas, field allowlists, and atomic rejection.
- [ ] List/search/filter/sort/aggregate/export/download have no secondary field/tenant leak paths.
- [ ] Service tokens are handled under workload policy; OBO preserves originating user and action scope.
- [ ] Caches include tenant/principal/action/projection/version/expiry or equivalent isolation.
- [ ] Token/membership/ACL revocation has a clear **freshness contract** and effective point, never promising instant revocation when unguaranteed.
- [ ] Verifier, PIP, PDP, and DB failures produce **no PERMIT**, minimal error output, and monitoring.
- [ ] Audits capture actor/client/tenant/resource/action, decision, policyVersion, and **distinct** execution outcome.
- [ ] Never log Bearer/DPoP tokens, secrets, PII, or out-of-scope raw ORM entities.
- [ ] Negative tests verify **response + DB + event/outbox + file/cache + audit**, not only HTTP status.

## 30. Key takeaways

**The API resource server is where API resource access rights are protected and enforced.** The authorization server issues tokens, yet the resource server must **verify tokens against the right issuer, audience, token type, expiration, scope, and sender bindings** before establishing a principal. A valid token is **not enough to `PERMIT` a request**: the API must still check **subject – action – resource – context**, RBAC/ABAC, tenant, owner/ACL, fields, and currently active conditions. Server-side PEPs must enforce across **all entry points**, using trusted facts from PIP/PDP, tenant-scoped queries, authorized projections, and transactions/guards on writes. Gateways, mTLS, scopes, or service accounts never substitute for business authorization. When testing, intentionally alter **IDs, tenants, methods, token audiences, scopes, token types, and contexts**; treat the system as safe only when zero unauthorized data or side effects occur, including across workers, caches, and audits.
