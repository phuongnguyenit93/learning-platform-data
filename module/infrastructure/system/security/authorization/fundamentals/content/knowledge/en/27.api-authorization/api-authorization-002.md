# API scope — Restricting API access privilege boundaries

## Learning objectives

After this lesson, learners will be able to:

1. Explain **API scope** as a way to represent the **privilege boundary granted to an access token or a client**, distinct from authentication, roles, and per-object permissions.
2. Distinguish **requested scope**, **actually granted scope**, **scope carried in an access token**, **user permissions**, and **effective authorization at the API resource server**.
3. Design scopes following **least privilege**, with clear names/actions and verified audience and tenant/resource boundaries; avoid overly broad wildcard scopes.
4. Enforce scopes at the **server-side PEP**, combining subject – action – resource – context, RBAC, ABAC, ownership/ReBAC, tenant, field-level, and SoD; recognize **BFLA, BOLA/IDOR, confused deputy, token replay, and scope confusion**.
5. Write TypeScript policies, handlers, and tenant-scoped SQL, build tests for missing scope or wrong audience/tenant/actor, and handle expiry, revocation, batches, async workers, audits, and TOCTOU.

## 1. What is API scope?

An application may expose many APIs: reading documents, editing content, approving documents, exporting reports, or managing members. Not **every access token** is allowed to invoke **every API**.

**API scope** expresses the set of operation categories/boundaries that a token is granted to request. In systems using OAuth 2.0, `scope` is typically one or more permission identifier strings, for example:

~~~text
documents.read
documents.write
documents.approve
reports.export
~~~

An access token carrying only `documents.read` must not be allowed to call `PATCH /documents/:id` which requires `documents.write`. To perform `document.approve`, a separate approval scope is required under the illustrative design.

**However, scope is only one part of authorization.** A token with `documents.read` **does not prove by itself** that the actor may read document `D-701` belonging to another tenant, another folder, or carrying a restricted classification.

### Example in a multi-tenant application

~~~text
Actor: Minh
Client: mobile-app
Tenant membership: editor in T-A
Access token audience: document-api
Access token scopes: documents.read, documents.write

Document D-A1:
  tenant = T-A
  owner = Minh
  status = draft

Document D-B9:
  tenant = T-B
  owner = Hoa
  status = draft
~~~

Under the sample policy:

- Minh **may be permitted** to read `D-A1` and update its content if all other conditions are met.
- Minh **cannot** edit `D-B9` even though the token has `documents.write`: the token does not grant membership/ownership in `T-B`.
- Minh **cannot** approve `D-A1` solely via `documents.write`: approval is a separate action that still requires checking permission, state, and SoD.

This aligns with the `SECURITY_AUTHORIZATION_FUNDAMENTALS` module: explicitly determine **who** (subject), **does what** (action), **on which resource** (resource), **under what conditions** (context), and then have the server decide and enforce.

## 2. Scope is not a role, permission, or object grant

| Concept | Question answered | Example | What it does not prove |
| --- | --- | --- | --- |
| **Authentication** | Who or which client is calling? | Valid access token for Minh | Minh can edit `D-A1` |
| **API scope** | Which category of API/action may the token request? | `documents.write` | Minh has access to every document |
| **Role / RBAC** | Which permission bundle does the actor hold at the assigned scope? | `editor` in `T-A` | The token was granted write scope |
| **Object-level** | Does the actor have rights on the exact object? | Minh is owner of `D-A1` | Allowed to perform every action on `D-A1` |
| **Tenant isolation** | Do subject/resource share a valid customer boundary? | Active membership in `T-A` | Allowed to read every row in `T-A` |
| **ABAC/context** | Are status/conditions satisfied? | Document is `draft` | Allowed to edit approved documents |
| **Field-level** | Which columns may be read/modified? | Read `title`, not `bankAccount` | Allowed to serialize full ORM entity |
| **Delegation/ACL** | Is there a specific relationship or delegation grant? | Lan reads `D-A1` via unexpired grant | Can re-delegate endlessly |

A valid condition is typically the intersection of multiple controls:

\[
\operatorname{Permit}
=\operatorname{ValidToken}
\land\operatorname{CorrectAudience}
\land\operatorname{HasRequiredScope}
\land\operatorname{RoleAllows}
\land\operatorname{ResourceAllows}
\land\operatorname{TenantAllows}
\land\operatorname{ContextAllows}
\]

**Mandatory conditions must never be replaced with OR.** Wrong example:

~~~text
if (tokenHas("documents.write") || userIsOwner || sameTenant) Permit;
~~~

Merely having a write scope causes the expression above to allow writing another user's or another tenant's document. Scope is a **necessary condition** in the example policy, but **not a sufficient condition**.

## 3. Requested scope differs from granted scope

In OAuth 2.0, a client may **request** scopes in an authorization request or token request. The authorization server decides the scopes actually granted based on client registration, user, consent, policy, and grant type.

~~~text
Client requests:
  scope = "documents.read documents.write reports.export"

Authorization server grants:
  scope = "documents.read"

Resource server receives access token:
  evaluated as a token with only documents.read.
~~~

**Never use the scopes requested by the client as the effective privileges.** The granted access token may be **narrower** than requested; the resource server must take scopes from the verified token or authorization server introspection.

### Three distinct moments

| Moment | Controlling party | What must be protected |
| --- | --- | --- |
| **Scope registration/definition** | API owner/PAP and authorization server | Scope semantics, which scopes may be granted to which clients |
| **Access token issuance** | Authorization server | User/client, consent, grant type, token audience, actually granted scopes |
| **Token usage** | Resource server / PEP + PDP | Signature/introspection, issuer/audience, scope, actor/resource/tenant/context |

The word "scope" in OAuth **does not force every API to use the same naming convention**. Both `documents.read` and `documents:read` can be system-defined scope names. Semantics and action mappings must be documented in the contract and permission catalog, never guessed merely from dots or colons.

### Consent does not automatically grant all business permissions

A user clicking "Allow application to read documents" may approve the client requesting the scope, yet that does not permit reading another user's or another tenant's documents. Consent is part of authorizing the client, **not a substitute** for authorization on the target resource.

## 4. How is scope carried in an access token?

### Tokens carrying scopes as a string

Many systems represent scopes in a space-delimited string claim:

~~~json
{
  "iss": "https://identity.example.test/",
  "sub": "user-minh",
  "aud": "document-api",
  "exp": 1893456000,
  "client_id": "mobile-app",
  "scope": "documents.read documents.write"
}
~~~

**This is an illustrative JSON payload, not a real access token or signed proof.** JWTs must be verified using a standard library for issuer, audience, signature, algorithm, expiry, and relevant constraints. Never parse JSON from a bearer string and trust its claims directly.

Some providers use `scp`, an array claim, or dedicated application permission claims. **Mapping varies by provider**: the authentication adapter must normalize into a valid set of scopes **after verifying the token** and distinguish claim sources/types. Never blindly merge any claim named like "permissions" into OAuth scopes.

### Tokens do not have to be JWTs

An access token can be an **opaque token** that cannot be parsed inside the resource server. In that case, the API can use **token introspection** or an equivalent trusted verification mechanism to verify active status, audience, scope, expiry, and required attributes.

**There is no rule saying "every access token must be decoded as a JWT."** Verification strategy depends on the authorization server/resource server architecture.

### Access token vs. ID token

In systems using OpenID Connect, an **ID token** primarily proves login information for the client and has its own audience/semantics. **Do not use an ID token in place of an access token to call an API** unless a specific protocol is explicitly designed for that case. The resource server must verify the right token type and its own API audience.

### Scopes cannot be "appended" by the client

Unsafe:

~~~http
PATCH /documents/D-A1 HTTP/1.1
Authorization: Bearer <read-only-access-token>
X-OAuth-Scopes: documents.write
Content-Type: application/json

{"title":"Modified"}
~~~

An `X-OAuth-Scopes` header sent by the client **does not add privileges to the token**. The server only uses the verified token/introspection along with related policies.

## 5. Check issuer, audience, and token type before evaluating scope

**A scope with the same name issued for another API does not necessarily hold meaning at the current API.**

~~~text
Token A:
  aud = document-api
  scope = documents.write

Token B:
  aud = analytics-api
  scope = documents.write
~~~

The Document API should accept **Token A** if all other conditions pass; **never accept Token B merely because it contains the string `documents.write`**. If the audience does not match, the token is not an authorization basis at this resource server.

### Minimum checks at the authentication layer

- Token issued by a **trusted issuer**; the issuer must be explicitly configured.
- Signature/JWK/algorithm securely verified when using JWTs.
- `aud` contains the exact intended resource server/API; do not misuse tokens meant for other services.
- Token is within `exp` and satisfies `nbf` if present.
- Token type and related bindings match the endpoint.
- Token has not been invalidated under the system's revocation/introspection/freshness mechanisms.
- Client/token binding is verified if the solution uses sender-constrained tokens.
- Only then **normalize and evaluate the actually granted scopes**.

**Scope checks must not precede token verification** as a "shortcut" processing unauthenticated JSON.

### Audience confusion and replay

If two APIs share a JWT key and both trust any audience, an attacker can take a token issued for a lower-privileged API and send it to a sensitive API. `aud` must be verified at **each resource server**, rather than assuming a "valid signature" is enough.

A leaked bearer token can be replayed by third parties while still valid. TLS, secure token storage, short TTLs, revocation, and sender-constrained models (when needed) help mitigate risks, yet do not replace resource-scope checks.

## 6. Designing scope names and business meaning

A sample scope catalog:

| Scope | Primary meaning | Corresponding API action | What must not be inferred |
| --- | --- | --- | --- |
| `documents.read` | Allows token to request reading documents | `document.read` | Does not open documents outside tenant/owner/ACL |
| `documents.write` | Allows token to request ordinary content edits | `document.updateContent` | Does not auto-grant approve/delete/transfer |
| `documents.approve` | Allows token to request approval | `document.approve` | Does not bypass SoD, state, or approval workflow |
| `documents.export` | Allows token to request exports | `document.export` | Does not export all fields/tenants |
| `attachments.download` | Allows requesting file downloads | `attachment.download` | Does not bypass parent object and classification |
| `memberships.read` | Allows reading member list within scope | `membership.read` | Cannot read all tenants |
| `memberships.manage` | Allows proposing membership operations | `membership.invite` | Cannot arbitrarily grant sensitive roles |
| `audit.events.read` | Allows token to request reading audits | `audit.events.read` | Does not bypass audit case or field masking |

These scope names are **illustrative conventions for this lesson**; they are not standard scopes supported by every authorization server. They must be registered, documented, and mapped consistently.

### What flaws do overly broad scopes cause?

For example, a single `admin` scope for all APIs:

~~~text
admin
  -> read every document?
  -> change IAM?
  -> delete audits?
  -> generate exports?
  -> approve every expense?
~~~

One broad string with vague semantics makes authorization hard to review. If a client only needs `documents.read`, do not issue a wildcard `*` or `admin`. Even when a broad scope is legitimately issued, domain policy must still restrict tenant, object, action, and context.

### Name scopes by capability, not just by URL

An API may use:

~~~text
GET  /documents/:id             -> documents.read
GET  /documents/:id/attachments -> attachments.download (or separate metadata read)
PATCH /documents/:id/content    -> documents.write
POST /documents/:id/approve     -> documents.approve
POST /documents/:id/export      -> documents.export
~~~

**Do not infer full permissions solely from GET/POST methods.** A GET may export sensitive data; a POST may be a read-only search; a PATCH may execute approval. Scopes must bind to the **canonical business action** executed by the server.

## 7. Token scope and RBAC are two intersecting layers

Suppose:

~~~text
Actor Minh:
  editor in tenant T-A
  permissions: document.read, document.updateContent

Client web-app:
  access token granted scopes: documents.read

Request:
  PATCH /documents/D-A1/content
~~~

Even though Minh has the editor role, the token only carries `documents.read`, resulting in **Deny** on update. Conversely:

~~~text
Actor Hoa:
  viewer in T-A
  permissions: document.read

Client desktop:
  access token scopes: documents.read documents.write

Request:
  PATCH /documents/D-A1/content
~~~

Even though the token has the write scope, Hoa lacks update permission from her role, resulting in **Deny**.

### Permit basis matrix

| Token scope | Actor role permission | Object/context relationship | Update outcome |
| --- | --- | --- | --- |
| `documents.write` | `document.updateContent` | Valid owner/tenant/draft | May Permit |
| Missing write | Has update | Valid owner/tenant/draft | Deny due to scope |
| Has write | Missing update | Valid owner/tenant/draft | Deny due to role |
| Has write | Has update | Not owner | Deny due to object |
| Has write | Has update | Resource in another tenant | Deny due to tenant |
| Has write | Has update | Status approved | Deny due to context |
| Has write | Has update | PDP/PIP failure | Do not execute |

### Why "having a scope" is not user consent for every action

OAuth scope limits **what the client may request** under an issued grant. The authorization system must still decide whether the actor has sufficient rights on the specific resource. Do not treat scope as a shortcut to skip membership, SoD, or classification checks.

## 8. Scopes differ for users versus service accounts

An application may obtain access tokens in multiple ways. Two common situations:

### Delegated/user-context access token

~~~text
actor = Minh
client = reporting-web
token scopes = documents.read
resource = D-A1
~~~

The API must evaluate **token scope, Minh's permissions, tenant, resource**, and context. With OAuth authorization code, the client receives a token issued in the user's context under consent and authorization server policies.

### Application/client-credentials access token

~~~text
actor/service principal = nightly-indexer
client = indexing-worker
token scopes/permissions = documents.index
resource = document D-A1
~~~

In client credentials, there may be **no end-user**. Privileges must attach to the **client/service principal and service authorization policy**. Do not inject `userId=admin` to convert an app-only token into user privileges.

Some providers distinguish **delegated scopes** from **application permissions/app roles** using different claims or grant types. The resource server must identify token/claim kinds per the issuer contract. **Never take a scope claim from an app-only token and infer it carries some user role.**

### Comparison table

| Criterion | User-delegated token | App-only/service token |
| --- | --- | --- |
| Key identity | User + client + effective subject | Service/client principal |
| Scope/permission | Granted to client in user context | Granted to workload/service by policy |
| Object authorization | Usually by user role/owner/relation | By service resource scope and task |
| Tenant | User's tenant membership/context | Specific tenant/service grant, no wildcard |
| SoD/impersonation | Actual actor and effective subject | Must not impersonate a user without delegation |
| Audit | User, client, token/grant provenance | Service principal, source job/actor if acting-on-behalf |

**Scopes with the same name under different grant types can carry different meanings.** Ensure the authorization service distinguishes principal types and action semantics to prevent confused deputy issues.

## 9. Tenant, object, and field: three distinct scope layers

The word "scope" can refer to multiple concepts:

1. **OAuth API scope:** `documents.read` — category of API/action the token may invoke.
2. **Tenant scope:** `T-A` — organization/customer within which the principal is allowed to operate.
3. **Resource/field scope:** `D-A1`, `title` — exact object and data allowed to be read.

They do not substitute for one another.

~~~text
Access token: documents.read
Membership:  Minh is active viewer in T-A
Resource:    D-B9, belongs to T-B

Token scope is valid for read, but wrong tenant -> Deny.
~~~

~~~text
Access token: documents.read
Membership:  Minh is active viewer in T-A
Resource:    D-A1, belongs to T-A, classification restricted
Field:       bankAccount

Token scope is valid, tenant is valid, but field is not granted -> Deny field.
~~~

### Scope in a JWT does not establish resource tenancy

A `tenantId=T-A` claim may denote the context in which the token was issued. The server must verify **resource.tenantId** from the database/PIP and the corresponding membership/object. For multi-tenant users, switching tenants on the client must go through a verified tenant-context mechanism, never editing a header to call another API.

### A global scope does not automatically grant global tenant access

If a scope `documents.read.all` exists, documentation must specify whether "all" means all objects **within the granted tenant**, a set of granted projects, or the platform. The word "all" carries no mandatory universal semantics; policies must still enforce exact boundaries.

## 10. Threat model: how can scope be misused?

| Mistake | Scenario | Consequence |
| --- | --- | --- |
| Trusting `scope` from request body/header | Client sends fake `documents.write` | Privilege escalation |
| Skipping audience verification | Token for analytics-api calls document-api | Token confusion/lateral movement |
| Using ID token instead of access token | API just decodes token and reads `sub` | Wrong token type/binding |
| Checking role only, skipping scope | Viewer app token calls write endpoint via editor user | Exceeds privileges granted to client |
| Checking scope only, skipping role/object | `documents.read` reads any document ID | BOLA/IDOR |
| Overly broad wildcard scope | Compromised integration calls any action | Large blast radius |
| Scoping by method instead of command | `POST /approve` treated as ordinary write | BFLA/workflow bypass |
| String-prefix scope matching | `documents.read.anything` treated as `documents.read` | False Permit |
| Merging scopes across tokens | Read scope from token A + write from token B | Unauthorized privilege aggregation |
| Merging scopes across tenants | Client allowed write in T-A uses it in T-B | Cross-tenant access |
| Failing to distinguish user/app tokens | Service token turns into user privileges | Confused deputy |
| Ignoring revocation/expiry | Old token remains usable | Stale authorization |
| Returning raw ORM entity | Read scope exposes secret fields | Excessive data exposure |
| Skipping scope checks in workers | Export runs as app DB superuser | Async bypass |

### Scope strings must match exactly

Unsafe:

~~~ts
if (rawScopes.includes("documents.write")) {
  // rawScopes could be the string "documents.writeAll"
}
~~~

Better, **after verifying the token**, normalize according to the issuer-supported format and use a scope set with token boundaries:

~~~ts
const granted = new Set(["documents.read", "documents.write"]);
const permitted = granted.has("documents.write"); // exact match
~~~

A token with `documents.write.all` **does not implicitly include** `documents.write`. If a system wants hierarchy/wildcards, rules must be explicitly defined and tested rather than using arbitrary prefix/substring matching.

## 11. Mapping endpoints to actions and required scopes

API design should maintain a **consistent catalog**:

| Endpoint/operation | Canonical action | Required scope | Additional domain policy |
| --- | --- | --- | --- |
| `GET /documents/:id` | `document.read` | `documents.read` | Tenant/owner/ACL/field |
| `PATCH /documents/:id/content` | `document.updateContent` | `documents.write` | Editor/owner/draft/allowlist |
| `POST /documents/:id/approve` | `document.approve` | `documents.approve` | Approver/status/SoD/step-up |
| `POST /documents/:id/export` | `document.export` | `documents.export` | Dataset/field/rate/retention |
| `GET /documents/:id/files/:fileId` | `attachment.download` | `attachments.download` | Parent/tenant/classification |
| `GET /tenants/:id/members` | `membership.read` | `memberships.read` | Member list scope/field |
| `POST /tenants/:id/invites` | `membership.invite` | `memberships.manage` | Grantable role, SoD, tenant |
| `GET /audit/events` | `audit.events.read` | `audit.events.read` | Audit case, tenant, field |

### When one endpoint supports multiple actions

If `POST /documents/:id/actions` receives `{"action":"approve"}`, the server must:

1. Parse and validate the action enum on the server.
2. Map it to the **canonical action** `document.approve` (never trust a scope written in the body).
3. Check `documents.approve` and domain policy.
4. Never fall back to `documents.write` when an action is unrecognized.

**Prefer explicit endpoints/commands** for sensitive actions. The more behaviors packed into one route, the greater the risk of scope mapping mistakes.

### Multi-scope policy: AND or OR?

One operation may require two scopes:

~~~text
report.downloadSensitive:
  required ALL = { reports.export, sensitive.read }
~~~

Another operation may accept either of two mechanisms:

~~~text
document.read:
  required ANY = { documents.read, documents.read.restricted }
  + separate field/context policy
~~~

**Never assume "any single scope is enough."** The catalog must specify `ALL` / `ANY`, semantics, fallbacks, and tests; accept only scopes issued by the issuer for the right audience.

## 12. Token issuance and API scope check flow diagram

~~~mermaid
sequenceDiagram
    participant U as User
    participant C as Client App
    participant AS as Authorization Server
    participant RS as Document API / PEP
    participant PIP as Membership/Resource PIP
    participant PDP as Policy Decision Point
    U->>C: Wants to read document D-A1
    C->>AS: Authorization request: documents.read
    AS->>AS: Authenticate/consent/client policy
    AS-->>C: Access token with actually granted scopes
    C->>RS: GET /documents/D-A1 + access token
    RS->>RS: Verify token type, issuer, audience, expiry
    RS->>RS: Check required scope documents.read
    RS->>PIP: Resolve actor, tenant, document, role/ACL
    PIP-->>RS: Trusted attributes
    RS->>PDP: Actor + action + resource + context
    PDP-->>RS: Permit/Deny/Indeterminate
    alt Final Permit and obligations satisfied
        RS-->>C: Authorized document DTO
    else No Permit
        RS-->>C: Do not disclose data
    end
~~~

This diagram is a **conceptual model**: authorization servers support various protocols/grants; not every resource request runs consent or calls the AS directly. For opaque tokens, introspection may add a step querying the AS; for JWTs, verification may use cached public keys.

### Decision point must reside on the server

Do not let the client send:

~~~json
{
  "tokenScopes": ["documents.write"],
  "canUpdate": true
}
~~~

to substitute for granted scopes. The UI may display capabilities after receiving data from the server, yet when actually calling the API, the resource server **verifies the access token itself and evaluates the current request**.

## 13. PEP, PDP, PIP, PAP in scope authorization

| Component | Role |
| --- | --- |
| **PAP** | Defines scope catalog, action mapping, token issuance/client registration policies |
| **Authorization Server** | Authenticates/authorizes and issues access tokens with permitted scopes |
| **API PEP** | Verifies token, required scope, Permit conditions, and executes/blocks |
| **PDP** | Evaluates RBAC/ABAC/ReBAC/ownership/SoD/tenant/context for action/resource |
| **PIP** | Supplies membership, role, resource owner, tenant, grants, workflow status |
| **Business service** | Executes command after Permit, guards transactions/TOCTOU |
| **Audit service** | Records actor, client, action, scope, resource, decision, and execution outcome |

### Why scope checks at the gateway are not enough

A gateway may see `PATCH /documents/D-A1` and check `documents.write`. It likely **does not know**:

- Which tenant the document belongs to.
- Whether the actor is still owner or holds the editor role.
- Whether the status is already approved.
- Whether step-up/SoD conditions pass.

Therefore, scope checking can serve as a **coarse-grained layer** at the gateway, while the domain service enforces **fine-grained authorization**. If workers/gRPC call the service directly, domain policy must not be skipped under the assumption it "passed the gateway".

## 14. When token scope is a list — safe normalization

An access token may represent scopes as a string. The function below processes only **verified values from the token or introspection**, never self-declared strings from the client.

~~~ts
type ApiScope =
  | "documents.read"
  | "documents.write"
  | "documents.approve"
  | "documents.export"
  | "attachments.download";

const ALLOWED_SCOPES: ReadonlySet<string> = new Set<ApiScope>([
  "documents.read",
  "documents.write",
  "documents.approve",
  "documents.export",
  "attachments.download"
]);

function parseVerifiedScopeClaim(
  rawClaim: unknown
): ReadonlySet<ApiScope> | null {
  // Sample app uses a string per the issuer contract.
  // Invalid format => null, never fall back to read/write.
  if (typeof rawClaim !== "string") return null;
  if (rawClaim.length > 2048) return null;
  if (rawClaim.trim() === "") return new Set<ApiScope>();

  const parts = rawClaim.trim().split(/\s+/u);
  if (parts.length > 64) return null;

  const normalized = new Set<ApiScope>();
  for (const part of parts) {
    // Scopes outside the API catalog are ignored; NEVER
    // map an unknown scope to a sensitive scope.
    if (ALLOWED_SCOPES.has(part)) {
      normalized.add(part as ApiScope);
    }
  }
  return normalized;
}
~~~

This scheme uses an **allowlist** and exact matching. In production, depending on the issuer, `scope` or `scp` may use other formats; there must be a dedicated adapter **per trusted issuer**, rather than coercing arbitrary types to strings and treating them as grants.

Ignoring an **unknown scope** means not granting Permit for that unknown scope, yet it may indicate misconfiguration and warrants telemetry/alerts. **Never turn an unknown scope into a wildcard.**

### Privileges from multiple tokens must not be merged automatically

If a request sends token A with `documents.read` and token B with `documents.write`, the API must evaluate the protocol-selected token/credential, never unioning the scope sets of two tokens to fabricate greater authority. Token exchange/aggregation should exist only under an **explicit delegation protocol and policy**.

## 15. TypeScript: evaluating scope **and** object/tenant permissions

Suppose the domain has four actions:

- `document.read` requires `documents.read`.
- `document.updateContent` requires `documents.write`.
- `document.approve` requires `documents.approve`.
- `document.export` requires `documents.export`.

The token is **verified** as a user-delegated token for `document-api`. Application/service tokens follow a different policy in the next section; never treat a service principal as a human user.

### Types and mappings

~~~ts
type DocumentAction =
  | "document.read"
  | "document.updateContent"
  | "document.approve"
  | "document.export";

type Role = "viewer" | "editor" | "approver" | "exporter";

// Only Auth middleware that verified the token may construct this type.
type VerifiedUserPrincipal = {
  kind: "user";
  subjectId: string;
  clientId: string;
  issuer: string;
  audience: string;
  expiresAtMs: number;
  notBeforeMs: number;
  grantedScopes: ReadonlySet<ApiScope>;
};

type Membership = {
  userId: string;
  tenantId: string;
  status: "active" | "suspended";
  roles: readonly Role[];
};

type Document = {
  id: string;
  tenantId: string;
  ownerId: string;
  createdBy: string;
  status: "draft" | "pending" | "approved";
  classification: "normal" | "restricted";
  version: number;
};

type VerifiedContext = {
  tenantId: string;
  nowMs: number;
  stepUpVerified: boolean;
  auditObligationReady: boolean;
  exportCaseValid: boolean;
};

type Decision =
  | { effect: "Permit"; ruleId: string }
  | { effect: "Deny"; reasonCode: string };

const REQUIRED_SCOPE: Readonly<Record<DocumentAction, ApiScope>> = {
  "document.read": "documents.read",
  "document.updateContent": "documents.write",
  "document.approve": "documents.approve",
  "document.export": "documents.export"
};

const ROLE_PERMISSIONS:
  Readonly<Record<Role, readonly DocumentAction[]>> = {
    viewer: ["document.read"],
    editor: ["document.read", "document.updateContent"],
    approver: ["document.read", "document.approve"],
    exporter: ["document.read", "document.export"]
  };
~~~

### Deny-by-default policy function

~~~ts
function decideDocumentAction(input: {
  principal: VerifiedUserPrincipal;
  action: string;
  document: Document;
  membership: Membership | null;
  context: VerifiedContext;
}): Decision {
  const { principal, action, document, membership, context } = input;
  const deny = (reasonCode: string): Decision => ({
    effect: "Deny",
    reasonCode
  });

  // Defense in depth: middleware MUST verify signature,
  // type, issuer, audience, and validity window before creating principal.
  if (principal.kind !== "user" ||
      principal.issuer !== "https://identity.example.test/" ||
      principal.audience !== "document-api" ||
      !Number.isSafeInteger(context.nowMs) ||
      !Number.isSafeInteger(principal.expiresAtMs) ||
      !Number.isSafeInteger(principal.notBeforeMs) ||
      context.nowMs < principal.notBeforeMs ||
      context.nowMs >= principal.expiresAtMs) {
    return deny("INVALID_TOKEN_CONTEXT");
  }

  if (!Object.prototype.hasOwnProperty.call(REQUIRED_SCOPE, action)) {
    return deny("ACTION_NOT_SUPPORTED");
  }
  const canonicalAction = action as DocumentAction;
  const requiredScope = REQUIRED_SCOPE[canonicalAction];
  if (!principal.grantedScopes.has(requiredScope)) {
    return deny("INSUFFICIENT_TOKEN_SCOPE");
  }

  if (context.tenantId !== document.tenantId ||
      !membership ||
      membership.userId !== principal.subjectId ||
      membership.tenantId !== document.tenantId ||
      membership.status !== "active") {
    return deny("TENANT_OR_MEMBERSHIP_MISMATCH");
  }
  const roleAllows = membership.roles.some(role =>
    ROLE_PERMISSIONS[role]?.includes(canonicalAction) === true
  );
  if (!roleAllows) return deny("MISSING_ROLE_PERMISSION");

  if (canonicalAction === "document.read") {
    if (document.classification === "restricted" &&
        (document.ownerId !== principal.subjectId ||
         !context.stepUpVerified)) {
      return deny("RESTRICTED_DOCUMENT_READ_DENIED");
    }
    return { effect: "Permit", ruleId: "document-read.v1" };
  }

  if (canonicalAction === "document.updateContent") {
    if (document.ownerId !== principal.subjectId) {
      return deny("NOT_DOCUMENT_OWNER");
    }
    if (document.status !== "draft") return deny("NOT_DRAFT");
    return { effect: "Permit", ruleId: "update-owned-draft.v1" };
  }

  if (canonicalAction === "document.approve") {
    if (document.status !== "pending") return deny("NOT_PENDING");
    if (document.createdBy === principal.subjectId) {
      return deny("SELF_APPROVAL");
    }
    if (!context.stepUpVerified) return deny("STEP_UP_REQUIRED");
    if (!context.auditObligationReady) {
      return deny("MANDATORY_AUDIT_NOT_READY");
    }
    return { effect: "Permit", ruleId: "approve-independent.v1" };
  }

  if (canonicalAction === "document.export") {
    if (!context.exportCaseValid) return deny("EXPORT_CASE_REQUIRED");
    if (!context.auditObligationReady) {
      return deny("MANDATORY_AUDIT_NOT_READY");
    }
    if (document.classification !== "normal") {
      return deny("RESTRICTED_EXPORT_NOT_ALLOWED");
    }
    return { effect: "Permit", ruleId: "export-scoped.v1" };
  }

  return deny("NO_EXPLICIT_ALLOW");
}
~~~

**Explanation of control layers:**

1. `issuer`, `audience`, and `exp` are **token guardrails** after auth middleware has verified cryptography. This function must never be called with a principal constructed from the body.
2. `REQUIRED_SCOPE` maps action → scope from the server catalog, rather than relying on an arbitrary `scopeName` sent by the client.
3. `membership.roles` are effective permissions **for the document's tenant**, loaded from a trusted source.
4. `ownerId`, `createdBy`, `status`, and `classification` come from the authoritative document.
5. `stepUpVerified`, `exportCaseValid`, and `auditObligationReady` come from trusted services, not client toggles.
6. **Permit applies only to this exact action/document/context**, not an arbitrary write right.

### Distinguishing "sufficient scope" from "sufficient decision"

~~~text
Minh's token: documents.write
Minh's membership: editor in T-A
Document D-A1: tenant T-A, owner Hoa, draft

Token scope: PASS
Role:        PASS
Tenant:      PASS
Object:      FAIL — Minh is not the owner

=> Deny.
~~~

This example policy illustrates simple ownership. In systems with project editors/ACLs or ReBAC, object conditions can be extended, yet **all tenant, token scope, role/action, and context constraints must remain intact**.

## 16. User-delegated tokens and application tokens must not share a policy blindly

In Section 15, `VerifiedUserPrincipal.kind` is always `"user"`: app-only tokens must be **classified and blocked by authentication middleware** from user-only routes.

### A separate policy for service read

~~~ts
type VerifiedServicePrincipal = {
  kind: "service";
  serviceId: string;
  clientId: string;
  issuer: string;
  audience: string;
  expiresAtMs: number;
  grantedServicePermissions: ReadonlySet<string>;
};

type ServiceResourceGrant = {
  serviceId: string;
  tenantId: string;
  resourceIds: ReadonlySet<string>;
  status: "active" | "revoked";
};

function decideServiceDocumentRead(input: {
  principal: VerifiedServicePrincipal;
  document: Document;
  serviceGrant: ServiceResourceGrant | null;
  nowMs: number;
}): Decision {
  const { principal, document, serviceGrant, nowMs } = input;
  const deny = (reasonCode: string): Decision => ({
    effect: "Deny", reasonCode
  });

  if (principal.kind !== "service" ||
      principal.issuer !== "https://identity.example.test/" ||
      principal.audience !== "document-api" ||
      !Number.isSafeInteger(principal.expiresAtMs) ||
      !Number.isSafeInteger(nowMs) ||
      nowMs >= principal.expiresAtMs) {
    return deny("INVALID_SERVICE_TOKEN");
  }
  if (!principal.grantedServicePermissions.has("documents.read")) {
    return deny("SERVICE_PERMISSION_MISSING");
  }
  if (!serviceGrant ||
      serviceGrant.status !== "active" ||
      serviceGrant.serviceId !== principal.serviceId ||
      serviceGrant.tenantId !== document.tenantId ||
      !serviceGrant.resourceIds.has(document.id)) {
    return deny("SERVICE_RESOURCE_SCOPE_MISMATCH");
  }
  if (document.classification !== "normal") {
    return deny("RESTRICTED_SERVICE_READ_DENIED");
  }
  return { effect: "Permit", ruleId: "service-scoped-read.v1" };
}
~~~

**Code is illustrative only:** `grantedServicePermissions` must be normalized per the authorization server's claim contract for application tokens; it is not necessarily an OAuth `scope` in the exact same form as user tokens. Service grants must carry provenance, tenant, resource, status/expiry/purpose per policy, and **must not be loaded from the request body**.

### If a service acts on behalf of a user

Case where a worker calls the API to export a document for Lan:

~~~text
Service principal: reporting-worker
Effective user:    Lan
User request:      export D-A1
Service credential: allows worker to run export workflows
~~~

The resource server must enforce both the **service's technical authority** and **Lan's business authority** under a trusted delegation/on-behalf-of protocol. Never set `subjectId=admin` or treat broad service scope as enough to export any document. Audits must record **actual actor / service principal / effective subject / client / tenant / action**.

## 17. Server-side PEP: verify access token and scope before calling domain policy

Example handler `PATCH /documents/:id/content`:

~~~ts
async function patchDocumentContent(
  request: Request,
  documentId: string
) {
  // requireVerifiedUserAccessToken must verify token signature/
  // introspection, issuer, audience, type, expiry, and revocation.
  const principal: VerifiedUserPrincipal =
    await requireVerifiedUserAccessToken(request, "document-api");
  const tenantId = await resolveVerifiedTenantContext({
    principal, request
  });

  let doc: Document | null;
  let membership: Membership | null;
  try {
    doc = await db.findDocumentInTenant(documentId, tenantId);
    if (!doc) return notFound();
    membership = await pip.loadUserMembership({
      userId: principal.subjectId,
      tenantId
    });
  } catch {
    // Without trusted data, do not execute the action.
    return serviceUnavailable();
  }

  const decision = decideDocumentAction({
    principal,
    action: "document.updateContent", // Canonical action on the server.
    document: doc,
    membership,
    context: {
      tenantId,
      nowMs: Date.now(),
      stepUpVerified: false,
      auditObligationReady: true,
      exportCaseValid: false
    }
  });
  if (decision.effect !== "Permit") {
    await auditDeniedAttemptBestEffort({
      actorId: principal.subjectId,
      clientId: principal.clientId,
      documentId,
      tenantId,
      reasonCode: decision.reasonCode
    });
    return forbiddenOrNotFound();
  }

  // Only allow editing content fields defined for this command.
  const body = await request.json();
  const patch = validateDocumentContentPatch(body);

  return await db.transaction(async tx => {
    const updated = await tx.updateOwnedDraftConditionally({
      documentId: doc.id,
      tenantId,
      actorId: principal.subjectId,
      expectedVersion: doc.version,
      title: patch.title
    });
    if (!updated) return conflictOrNotFound();

    await tx.appendMandatoryAuditOutbox({
      actorId: principal.subjectId,
      clientId: principal.clientId,
      action: "document.updateContent",
      requiredScope: "documents.write",
      documentId: doc.id,
      tenantId,
      decision: "Permit",
      executionOutcome: "Succeeded"
    });
    return ok(toAuthorizedDocumentView(updated));
  });
}
~~~

This is **TypeScript pseudocode**; `auth`, `db`, `pip`, `audit`, and `response` APIs are illustrative abstractions, not installed SDKs.

### What matters most?

- Middleware must not merely `decode` the JWT; it must **verify** the token per the issuer/resource contract.
- `requireVerifiedUserAccessToken` must not accept application tokens as user tokens.
- `tenantId` is a membership-verified context, and `db.findDocumentInTenant` must genuinely filter by tenant.
- `membership` comes from IAM/PIP with appropriate version/freshness.
- `validateDocumentContentPatch` uses a **server-side allowlist**, never spreading raw JSON into an ORM.
- `updateOwnedDraftConditionally` must check owner, tenant, status, version, and still-valid permissions per chosen consistency.
- If audit is a mandatory obligation, durable audit/outbox must be ensured by design; `auditObligationReady=true` **does not prove by itself** that audit was written.
- When a transaction rolls back, never record execution outcome `Succeeded`.

### Handlers must not take an arbitrary `requiredScope` from the client

Unsafe:

~~~ts
const requiredScope = req.body.requiredScope ?? "documents.read";
if (principal.grantedScopes.has(requiredScope)) {
  await db.updateDocument(req.params.id, req.body);
}
~~~

An attacker can set `requiredScope="documents.read"` and run an update. **Canonical action and required scope must come from the route/domain command on the server**.

## 18. SQL: scope at the API, object permissions at the data layer

Token scope is verified at the API PEP; the database can add defense layers for **tenant, owner, role, status, and version**. The two layers do not replace each other.

### Illustrative PostgreSQL schema

~~~sql
CREATE TABLE tenant_memberships (
    user_id TEXT NOT NULL,
    tenant_id TEXT NOT NULL,
    status TEXT NOT NULL
      CHECK (status IN ('active', 'suspended')),
    PRIMARY KEY (user_id, tenant_id)
);

CREATE TABLE roles (
    role_id TEXT PRIMARY KEY,
    description TEXT NOT NULL
);

CREATE TABLE role_permissions (
    role_id TEXT NOT NULL REFERENCES roles(role_id),
    permission_id TEXT NOT NULL,
    PRIMARY KEY (role_id, permission_id)
);

CREATE TABLE tenant_role_assignments (
    user_id TEXT NOT NULL,
    tenant_id TEXT NOT NULL,
    role_id TEXT NOT NULL REFERENCES roles(role_id),
    status TEXT NOT NULL
      CHECK (status IN ('active', 'revoked')),
    PRIMARY KEY (user_id, tenant_id, role_id),
    FOREIGN KEY (user_id, tenant_id)
      REFERENCES tenant_memberships(user_id, tenant_id)
);

CREATE TABLE documents (
    id TEXT NOT NULL,
    tenant_id TEXT NOT NULL,
    owner_id TEXT NOT NULL,
    created_by TEXT NOT NULL,
    title TEXT NOT NULL,
    status TEXT NOT NULL
      CHECK (status IN ('draft', 'pending', 'approved')),
    classification TEXT NOT NULL
      CHECK (classification IN ('normal', 'restricted')),
    version BIGINT NOT NULL DEFAULT 1,
    PRIMARY KEY (tenant_id, id)
);
~~~

`(tenant_id,id)` is a composite key so IDs can be unique **only within a single tenant**. A query using only `WHERE id=?` may read the wrong row or update rows across other tenants.

### Conditional content UPDATE

~~~sql
UPDATE documents AS d
SET title = :validated_title,
    version = version + 1
WHERE d.tenant_id = :verified_tenant_id
  AND d.id = :document_id
  AND d.owner_id = :authenticated_user_id
  AND d.status = 'draft'
  AND d.version = :expected_version
  AND EXISTS (
    SELECT 1
    FROM tenant_memberships AS m
    JOIN tenant_role_assignments AS a
      ON a.user_id = m.user_id
     AND a.tenant_id = m.tenant_id
    JOIN role_permissions AS rp
      ON rp.role_id = a.role_id
    WHERE m.user_id = :authenticated_user_id
      AND m.tenant_id = d.tenant_id
      AND m.status = 'active'
      AND a.status = 'active'
      AND rp.permission_id = 'document.updateContent'
  )
RETURNING d.tenant_id, d.id, d.version;
~~~

**The access-token scope condition `documents.write` is not in SQL** because it was already checked by the PEP from the trusted token. SQL **cannot know the real token claims on its own** if the app only passes a principal ID; therefore DB-side guards **do not replace** API scope checks.

### Remaining limitations

- The SQL does not account for project relationships, object shares, step-up, or external policies.
- Role-permission mappings can change concurrently; isolation/locking/versioning must be designed explicitly.
- If UPDATE returns **0 rows**, never report a successful update.
- Never update `tenantId`, `ownerId`, or `status` via the content endpoint; those actions require separate policies.
- Query parameters must be bound through the driver, never string-concatenating SQL from requests.
- Audit/outbox must stay consistent with the transaction and execution outcome.

## 19. Scope and TOCTOU: a token valid at check time may not suffice at commit

**Time-of-check/time-of-use** occurs when permissions or resources change after evaluation time.

~~~text
T1: Minh's token has documents.write, unexpired.
T2: Minh's editor role is active in T-A -> PDP Permits updating D-A1.
T3: Admin revokes editor role or transfers document ownership.
T4: Handler executes UPDATE by id alone because it received Permit at T2.

=> May commit unauthorized changes if the write point is unguarded.
~~~

### Factors that can change

| Factor | Appropriate control |
| --- | --- |
| Token expired/revoked | Middleware verify/introspection, TTL/freshness; long actions need a cutoff point |
| Role/membership revoked | Conditional transaction, role version, lock, or defined revocation mechanism |
| Document changed owner/tenant | Tenant/owner/expected version in WHERE |
| Status draft → approved | Check status and optimistic version |
| Delegation grant expired | Revalidate grant/issuer per policy |
| Policy changed | Policy version, invalidate decision cache or re-evaluate |
| Approval/SoD changed | Revalidate approval, actor, and transaction |

**No single WHERE clause eliminates every race** between a database and external IAM. You must define the consistency model and revocation latency targets. For sensitive actions, never use an old TTL-less Permit to execute a job hours later.

### Token scope is not a "free pass skipping re-evaluation"

A token scope is typically a snapshot of what the authorization server issued at one moment. The resource server must still enforce **current permissions** under domain policy. With client credentials, service grants can also be revoked or narrowed.

### What if an access token expires while a request is in flight?

The system must define the point at which authentication is considered valid for the request, require revalidation for prolonged actions, and specify policies for long-running jobs. One should not claim that every request valid at T1 must abort at the exact millisecond of expiry T2 unless the architecture is designed that way; yet **jobs must never run indefinitely on an old token without proper authorization mechanisms**.

## 20. Scope alone does not protect sensitive fields

A `documents.read` token may allow reading:

~~~json
{
  "id": "D-A1",
  "title": "Plan",
  "status": "draft"
}
~~~

Yet the full resource may contain:

~~~json
{
  "id": "D-A1",
  "title": "Plan",
  "status": "draft",
  "riskNote": "Internal investigation details",
  "bankAccount": "Bank account details",
  "internalOwnerToken": "must not be returned"
}
~~~

If the backend serializes the raw ORM entity, data leaks **even if the UI hides fields**. A broad read scope does not automatically grant every column.

~~~ts
function toAuthorizedDocumentView(document: {
  id: string; title: string; status: string;
  riskNote?: string; bankAccount?: string;
}) {
  return {
    id: document.id,
    title: document.title,
    status: document.status
  };
}
~~~

If an application has field-level policies, projections must be built according to **actor permissions, classification, purpose, tenant, and obligations**, not solely from scope.

### Exports require dedicated scope and permissions

`documents.read` is not synonymous with `documents.export`. An API exporting thousands of records or CSV files needs:

- A dedicated export scope (`documents.export` in this example).
- Domain permission `document.export` or `report.export`.
- Scoped resource/tenant sets and field allowlists.
- Row limits, time limits, purpose/case, and TTL/download constraints.
- Audits for job creation, execution, and download.
- Never using a worker's DB superuser privileges to bypass granted boundaries.

## 21. Scopes across REST, GraphQL, gRPC, and WebSockets

A backend may expose multiple entry points for the same domain action. **Never let the transport dictate the strength of authorization.**

| Channel | Scenario | Scope and policy to apply |
| --- | --- | --- |
| REST | `PATCH /documents/:id/content` | `documents.write` + owner/tenant/draft |
| GraphQL mutation | `updateDocumentContent(id,title)` | Same action/scope as REST |
| GraphQL nested field | `document.riskNote` | Separate field-level permission beyond read |
| gRPC | `DocumentService.UpdateContent` | Verify service/user token, action/scope |
| WebSocket | Message `approveDocument` | Check **each command**, not only handshake |
| SSE/subscription | Stream document changes | Read scope, resource/tenant, revalidation |
| Bulk API | Update multiple document IDs | Valid scope and object authorization **per ID** |
| Internal API | Service A calls service B | Audience/scope intended for B and domain policy |
| File endpoint | Signed URL download | Download scope + parent/attachment/tenant |

### GraphQL must not check scope only at the root

~~~graphql
mutation {
  updateDocumentContent(
    id: "D-A1",
    title: "New content"
  ) {
    id
    title
  }
}
~~~

The mutation above must map to `document.updateContent` and scope `documents.write`. A GraphQL resolver lacking a PEP check can become a bypass even when the corresponding REST route is protected.

~~~ts
// Pseudocode: use the same domain command with a shared PEP.
async function graphqlUpdateDocument(
  _: unknown,
  args: { id: string; title: string },
  ctx: GraphQLServerContext
) {
  return ctx.documentCommands.updateContent({
    verifiedPrincipal: ctx.principal,
    documentId: args.id,
    title: args.title
  });
}
~~~

`ctx.principal` must be constructed by the server after token verification; the domain command must enforce **required scope and object policy** even when called from GraphQL, not only in REST middleware.

### WebSockets and subscriptions

A valid handshake can occur at T1 while scope/role is revoked at T2. A long-lived connection must not rely on `authorizedAtHandshake=true` to execute any command forever.

~~~text
WS handshake -> verify token/audience.
WS message "joinDoc D-A1" -> check document.read scope + object policy.
WS message "updateDoc D-A1" -> check documents.write scope + role/owner.
WS message "approveDoc D-A1" -> check documents.approve + SoD/step-up.
~~~

Policies are needed for **reauthorization, token refresh, token expiry, and subscription cancellation** based on sensitivity. Never infer `documents.write` from `documents.read` over the same connection.

## 22. Bulk, list, search, and pagination

### Scope checked at request, object permission per element

If the client sends:

~~~json
{
  "documentIds": ["D-A1", "D-A2", "D-B9"],
  "operation": "archive"
}
~~~

Even if the token carries an appropriate write scope, you **cannot** apply Permit from `D-A1` to `D-A2` and `D-B9`. The system must have:

- A **canonical action** for archive (e.g., `document.archive` and a dedicated scope if needed).
- Tenant/object policy for **each ID**.
- Duplicate prevention, batch size limits, rate/quotas, and transaction semantics.
- Safe responses when an unauthorized ID appears.

### Two options for atomicity

| Model | Execution | Risks to address |
| --- | --- | --- |
| **All-or-nothing** | Commit only when every item receives Permit and conditions hold | Must validate/lock the entire applicable set |
| **Partial success** | Process only valid items, report individual results in a controlled way | Do not leak out-of-tenant resources via status/details |

**Regardless of the model chosen, a valid scope is still not Permit for the entire list.**

### Search and aggregates

`GET /documents?query=...` having `documents.read` does not mean the caller can see all results:

~~~text
Wrong:
  SELECT * FROM documents;
  send to browser;
  filter in JS by tenant/owner.

Right:
  verify token + scope + tenant;
  query authorized object set;
  filter before count, facet, sort, paginate;
  return DTO per field policy.
~~~

Response counts, autocomplete, thumbnails, snippets, and faceted search can also reveal the existence or metadata of unauthorized documents. Read scope must combine row-level and field-level filtering **before** those computations.

## 23. Background jobs and token scopes in async processing

An export is requested at T1, yet a worker executes it at T2:

~~~text
T1: Lan has token scopes = documents.export, creates export job for D-A1.
T2: Token expires or exporter role is revoked.
T3: Worker uses a database-wide service credential to run the job.
~~~

If the worker blindly trusts `{"canExport":true}` in a client-supplied payload or an unexpired cached Permit, data can be exported without authorization.

### Illustrative job metadata

~~~json
{
  "jobId": "job-601",
  "requestedBy": "user-lan",
  "initiatingClientId": "reporting-web",
  "verifiedTenantId": "T-A",
  "canonicalAction": "document.export",
  "requiredScopeAtIssue": "documents.export",
  "resourceIds": ["D-A1"],
  "policyVersion": "authz-v5",
  "createdAt": "2026-11-28T10:00:00Z",
  "expiresAt": "2026-11-28T10:15:00Z"
}
~~~

**These fields must be created/written by a trusted API with queue integrity protected**, never client-supplied fields labeled "verified". Workers need to:

1. Authenticate the job source and corresponding principal/tenant.
2. Verify the action and locked scope/delegation under a valid policy, **or** re-evaluate when the worker runs.
3. Restrict resource set, fields, project/tenant, expiry, and classification.
4. Never use a DB service principal to bypass the requester's business permissions.
5. Check permissions when the user downloads the generated file if policy requires.
6. Audit issue, run, download, failure, and revocation.

**Expired end-user tokens should not be kept in plaintext in queues/logs for arbitrary worker reuse.** You can use a delegated credential/token exchange with narrow scope and short TTL or another trusted workflow authorization model.

### Token exchange and downscoping

When service A calls service B on behalf of a user, a new token may be needed:

~~~text
User token -> Service A:
  aud = report-api
  scope = reports.create

Downscoped token -> Service B:
  aud = document-api
  scope = documents.read
  resource scope = permitted document set
~~~

**Never forward a user token intended for report-api straight to document-api and skip audience checks.** Token exchange/delegation must be supported by the authorization server and policy; service B must not accept unauthenticated `X-Effective-User` headers lacking integrity protection.

### Service scope is not data ownership

A worker with service-level `documents.read` may need to index documents belonging to an approved set of tenants, not every tenant. Clear **service resource grants, workload identity, task scope, and retention/audit** are required. A broad technical scope is never a reason to drop row-level isolation.

## 24. Minimizing privileges and scope lifecycle

Scopes are not designed once; they are **issued, used, modified, revoked, and audited**.

### Least privilege at token issuance

- A mobile viewer only needs `documents.read`, not requesting `documents.write` "for later".
- A reporting integration receives only `documents.export` within its granted job scope, never wildcard admin.
- An indexer service receives only necessary internal index/read permissions, not `memberships.manage`.
- Clients using sensitive privileges may require consent, step-up, or approval per policy.
- Tokens have appropriate TTLs; refresh tokens and requests for expanded scopes must be checked separately.

### Incremental authorization

An application may initially request only `documents.read`. When the user actually selects "Export report", the client initiates a flow requesting `documents.export` if supported. **Never treat clicking Export as automatic scope approval**, since only the authorization server decides granted scopes after policy evaluation.

### Refresh and revocation

- Refresh tokens may permit obtaining new tokens within the **existing grant boundary** per policy; they are not an automatic right to elevate scopes.
- Token/grant revocation needs appropriate introspection/denylist/TTL/session invalidation mechanisms.
- Offline JWT verification may accept tokens until expiry if no revocation channel exists; risk must be weighed.
- When the scope catalog changes, older token versions must be managed with bounded compatibility.
- Issuance/usage logs should record **needed scope names and client ID**, never plaintext access tokens or refresh tokens.

### Deprecated scopes must not fall back to broader access

When replacing `documents.all` with `documents.read` and `documents.write`, do not assume old tokens lacking new scopes receive combined permissions. A transition window with reviewed, time-bounded mappings may exist; legacy clients must be tested and alerts raised on tokens still using deprecated scopes.

## 25. Governing the scope catalog and avoiding scope explosion

If every new endpoint/field creates a new scope, the system can end up with thousands of scopes that are hard to grant and control. Conversely, an overly broad `*` scope cannot contain the blast radius.

### Reasonable layering

For example:

~~~text
API scope:
  documents.read
  documents.write
  documents.approve
  documents.export

Domain policy:
  user role/tenant
  owner/project relationship
  resource status/classification
  field-level visibility
  SoD/approval/step-up
~~~

**Scopes suit coarse-grained API capabilities**, while the policy engine handles fine-grained object/context logic. Creating `documents.read.D-A1` per document is usually unnecessary and produces oversized, hard-to-revoke tokens. If a token must be restricted to one resource, consider **resource-bound grants, token exchange/attenuation, audience/resource indicators, or policy bindings** with clear contracts.

### Every scope should carry governance metadata

| Metadata | Question |
| --- | --- |
| Name | Canonical name, namespaced to avoid collisions |
| Description | Which actions may the client request? |
| Resource server | At which APIs/audiences is the scope valid? |
| Required actions | Which endpoints/commands require this scope? |
| Sensitive/risk tier | Does it require consent/step-up/approval? |
| Eligible clients | Which clients/services are permitted to request it? |
| Grant types | User-delegated, app-only, or which types are supported? |
| Scope inheritance | Are there aliases/hierarchies/ANY/ALL? |
| Token version/deprecation | Effective from when; deprecated when? |
| Audit owner | Who is responsible for reviewing this permission? |

### Review questions before creating a new scope

1. If this scope leaks via a token, what is the blast radius?
2. Does the scope touch sensitive data, money, IAM, audits, or role-granting privileges?
3. Can the action be separated from ordinary read/write?
4. Do existing scopes overlap in meaning or run too broad?
5. May the scope be granted to client credentials or only user-delegated tokens?
6. Can endpoint/command mappings be tested automatically?
7. Upon revocation, which source updates the token/grant and when will the resource server know?
8. Is there a test suite ensuring clients lacking the scope cannot bypass via another transport?

## 26. Responses when a token lacks or has the wrong scope

Common HTTP/OAuth Bearer conventions:

| Scenario | Common HTTP | Handling |
| --- | --- | --- |
| Missing token on required endpoint | `401 Unauthorized` | Do not proceed with operation |
| Invalid/expired access token | `401 Unauthorized` | Challenge/refresh per contract |
| Valid token lacking required scope | Typically `403 Forbidden` | `insufficient_scope` if using standard Bearer conventions |
| Valid scope but user lacks role | `403` or `404` per privacy policy | Never let scope replace role |
| Valid scope/role but out-of-tenant resource | `403` or `404` | Do not disclose resource existence |
| PDP/PIP/introspection unavailable | Potentially `503`/appropriate error | **Fail closed**, never turn into Permit |
| Permit yet record/status changed before commit | `409` or safe outcome | Never report updated |

### Example Bearer challenge for missing scope

~~~http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer realm="document-api",
  error="insufficient_scope",
  scope="documents.write"
Content-Type: application/json

{"error":"insufficient_scope"}
~~~

This is an illustrative formatting example; the `WWW-Authenticate` line must be emitted per real HTTP header syntax (typically on a single line) and the Bearer contract supported by the system.

**Never feel compelled to reveal all permission details in responses.** For out-of-tenant resources, returning the exact owner, tenant, and missing permission can leak data. Less detailed error codes can be returned alongside rich internal telemetry.

### Distinguish "invalid token" from "insufficient scope"

- A token with invalid signature/audience/expiry is not a trusted credential: **never proceed to evaluate scopes from it**.
- A valid token missing the scope for the current action: request is unauthorized.
- A valid token with sufficient scope whose resource/role/tenant fails: still Deny due to domain policy.

**Never automatically try a less-protected endpoint** or fall back to `documents.read` to execute an update when write scope is missing.

## 27. Auditing an API scope decision

An authorization check event may contain:

~~~json
{
  "event": "authorization.api_scope_decision",
  "requestId": "req-801",
  "actorId": "user-minh",
  "clientId": "mobile-app",
  "principalKind": "user",
  "audience": "document-api",
  "tenantId": "T-A",
  "action": "document.updateContent",
  "requiredScope": "documents.write",
  "grantedScopes": ["documents.read"],
  "resourceId": "D-A1",
  "policyId": "update-owned-draft.v1",
  "effect": "Deny",
  "reasonCode": "INSUFFICIENT_TOKEN_SCOPE",
  "executionOutcome": "NotExecuted",
  "timestamp": "2026-11-28T10:00:00Z"
}
~~~

**Do not record access tokens, refresh tokens, client secrets, private keys, or sensitive payloads.** Scopes themselves can reveal integration types and client permissions; logs require proper access controls, retention, and masking.

### Separate effect from execution outcome

~~~text
Token scope: documents.write
Domain authorization: Permit
DB update: 0 rows due to version conflict

Audit:
  decision = Permit
  executionOutcome = Conflict/NotExecuted
~~~

Never record "Succeeded" merely because the PDP returned Permit. For async export endpoints, audit **job queued, job executed, file downloaded** separately.

### Useful monitoring signals

- `insufficient_scope` rate by client/action/audience.
- Tokens rejected for wrong audience/issuer/type.
- Clients requesting broader scopes than needed or deprecated scopes.
- Volume of requests with valid token scope denied by domain policy.
- Introspection/PIP/PDP errors and fail-closed behaviors.
- Worker/GraphQL routes bypassing scope checks or canonical action PEPs.
- Revoked tokens/service grants still succeeding past the target revocation window.
- **Side effects when scope is missing or final Permit is absent must equal 0.**

## 28. API scope decision matrix

**Sample data:**

- Tenant `T-A`: Minh is editor, Lan is viewer, Ha is approver, An is exporter.
- Tenant `T-B`: Hoa is editor; Minh has no membership.
- `D-A1`: tenant `T-A`, owner Minh, creator Minh, `draft`, `normal`.
- `D-A2`: tenant `T-A`, owner Lan, creator Lan, `pending`, `normal`.
- `D-A3`: tenant `T-A`, owner Minh, `restricted`.
- `D-B1`: tenant `T-B`, owner Hoa, `draft`, `normal`.
- Minh's mobile token: scope `documents.read`, audience `document-api`.
- Minh's web token: scopes `documents.read documents.write`, audience `document-api`.
- Ha's token: scopes `documents.read documents.approve`, audience `document-api`.
- An's token: scope `documents.export`, audience `document-api`.

| Request / circumstance | Expected result | Explanation |
| --- | --- | --- |
| Minh reads `D-A1` with mobile token | **Permit** | Read scope + role + tenant/resource |
| Minh edits `D-A1` with mobile token | **Deny** | Missing `documents.write` |
| Minh edits `D-A1` with web token | **Permit** if current authority valid | Scope/role/owner/draft satisfied |
| Minh edits `D-A2` with web token | **Deny** | Not owner; pending |
| Minh edits `D-B1` with web token | **Deny** | Different tenant despite write scope |
| Lan has viewer role while token requests/carries write | **Deny update** | Scope does not replace RBAC |
| Ha approves `D-A2` when step-up and audit pass | **Permit** | Approve scope, role, status, different creator |
| Ha approves self-created document | **Deny** | Separation of duties |
| Minh uses write scope to approve `D-A2` | **Deny** | Missing approve scope/role |
| Minh uses read scope to export | **Deny** | Export is a separate action |
| An has export scope but invalid export case | **Deny** | ABAC/obligation |
| An exports restricted document disallowed by policy | **Deny** | Field/classification |
| Minh reads `D-A3` without step-up | **Deny** | Restricted read policy |
| Token with audience `analytics-api` calls Document API | **Deny before scope** | Wrong audience |
| Expired token or before `nbf` | **Unauthenticated** | Token lifecycle |
| Body adds `{"scope":"documents.write"}` | **No privilege increase** | Client cannot grant token scopes |
| Token has `documents.write.all` but lacks `documents.write` | **Deny update** | No prefix inference |
| `document.approve` called via GraphQL mutation lacking scope | **Deny** | Same policy across all transports |
| Worker uses service credential without resource grant | **Deny** | App scope does not open all documents |
| Role revoked between check and commit | **No unauthorized commit** | Transaction/consistency |
| PDP/PIP or introspection error | **Do not execute** | Fail closed |
| Bulk export contains an out-of-tenant ID | **Do not export unauthorized data** | Item-level + tenant |

### Note on reading the matrix

A **Permit** cell in the table reflects the outcome **for the sample data and policy**. Any missing mandatory condition—such as project grant, approval, case, device trust, or audit—can still turn the final outcome into Deny. When policy requires all conditions, **never turn "valid scope" into a default Permit**.

## 29. TypeScript unit tests with `node:test`

Assume the types/functions `ApiScope`, `VerifiedUserPrincipal`, `Membership`, `Document`, `VerifiedContext`, `decideDocumentAction`, `parseVerifiedScopeClaim`, and `decideServiceDocumentRead` above are exported from an appropriate module. Tests use a **mocked verified principal**, which does not replace real token-authentication tests.

~~~ts
import test from "node:test";
import assert from "node:assert/strict";

const now = 100_000;

const scopeSet = (...scopes: ApiScope[]): ReadonlySet<ApiScope> =>
  new Set<ApiScope>(scopes);

const principal: VerifiedUserPrincipal = {
  kind: "user",
  subjectId: "minh",
  clientId: "web-app",
  issuer: "https://identity.example.test/",
  audience: "document-api",
  expiresAtMs: now + 60_000,
  notBeforeMs: now - 1_000,
  grantedScopes: scopeSet("documents.read", "documents.write")
};

const editor: Membership = {
  userId: "minh",
  tenantId: "T-A",
  status: "active",
  roles: ["editor"]
};

const document: Document = {
  id: "D-A1",
  tenantId: "T-A",
  ownerId: "minh",
  createdBy: "minh",
  status: "draft",
  classification: "normal",
  version: 1
};

const context: VerifiedContext = {
  tenantId: "T-A",
  nowMs: now,
  stepUpVerified: false,
  auditObligationReady: true,
  exportCaseValid: false
};

function effect(overrides: {
  principal?: VerifiedUserPrincipal;
  action?: string;
  document?: Document;
  membership?: Membership | null;
  context?: VerifiedContext;
} = {}): Decision["effect"] {
  return decideDocumentAction({
    principal: overrides.principal ?? principal,
    action: overrides.action ?? "document.updateContent",
    document: overrides.document ?? document,
    membership: overrides.membership === undefined
      ? editor : overrides.membership,
    context: overrides.context ?? context
  }).effect;
}

test("token write, editor, owner, draft in valid tenant allows update", () => {
  assert.equal(effect(), "Permit");
});

test("read-only scope cannot be used to update", () => {
  const readOnly = {
    ...principal,
    grantedScopes: scopeSet("documents.read")
  };
  assert.equal(effect({ principal: readOnly }), "Deny");
  assert.equal(effect({
    principal: readOnly,
    action: "document.read"
  }), "Permit");
});

test("approve scope does not substitute for write scope", () => {
  assert.equal(effect({
    principal: {
      ...principal,
      grantedScopes: scopeSet("documents.approve")
    }
  }), "Deny");
});

test("write scope with viewer role cannot edit", () => {
  assert.equal(effect({
    membership: { ...editor, roles: ["viewer"] }
  }), "Deny");
});

test("same role and scope with different owner/status still Denies", () => {
  assert.equal(effect({
    document: { ...document, ownerId: "lan" }
  }), "Deny");
  assert.equal(effect({
    document: { ...document, status: "approved" }
  }), "Deny");
});

test("different tenant or suspended membership Denies", () => {
  assert.equal(effect({
    document: { ...document, tenantId: "T-B" }
  }), "Deny");
  assert.equal(effect({
    membership: { ...editor, status: "suspended" }
  }), "Deny");
  assert.equal(effect({
    context: { ...context, tenantId: "T-B" }
  }), "Deny");
});

test("token with wrong audience or issuer cannot use scope", () => {
  assert.equal(effect({
    principal: { ...principal, audience: "analytics-api" }
  }), "Deny");
  assert.equal(effect({
    principal: { ...principal, issuer: "https://unknown.test/" }
  }), "Deny");
});

test("expired or not-yet-valid token is Denied", () => {
  assert.equal(effect({
    principal: { ...principal, expiresAtMs: now }
  }), "Deny");
  assert.equal(effect({
    principal: { ...principal, notBeforeMs: now + 1 }
  }), "Deny");
});

test("unknown action or prototype property never maps to a scope", () => {
  assert.equal(effect({ action: "document.delete" }), "Deny");
  assert.equal(effect({ action: "toString" }), "Deny");
});

test("approver with dedicated scope cannot self-approve", () => {
  const approverPrincipal = {
    ...principal,
    subjectId: "ha",
    grantedScopes: scopeSet("documents.approve")
  };
  const approverMembership: Membership = {
    userId: "ha",
    tenantId: "T-A",
    status: "active",
    roles: ["approver"]
  };
  const pending = { ...document, status: "pending" as const };

  assert.equal(effect({
    principal: approverPrincipal,
    membership: approverMembership,
    action: "document.approve",
    document: pending,
    context: { ...context, stepUpVerified: true }
  }), "Permit");

  assert.equal(effect({
    principal: approverPrincipal,
    membership: approverMembership,
    action: "document.approve",
    document: { ...pending, createdBy: "ha" },
    context: { ...context, stepUpVerified: true }
  }), "Deny");
});

test("approve without step-up or audit obligation => Deny", () => {
  const approverPrincipal = {
    ...principal,
    grantedScopes: scopeSet("documents.approve")
  };
  const approverMembership: Membership = {
    ...editor, roles: ["approver"]
  };
  const pending = {
    ...document, status: "pending" as const, createdBy: "lan"
  };
  assert.equal(effect({
    principal: approverPrincipal,
    membership: approverMembership,
    action: "document.approve",
    document: pending
  }), "Deny");
  assert.equal(effect({
    principal: approverPrincipal,
    membership: approverMembership,
    action: "document.approve",
    document: pending,
    context: {
      ...context,
      stepUpVerified: true,
      auditObligationReady: false
    }
  }), "Deny");
});

test("export requires matching scope, role, case, and classification", () => {
  const exporterPrincipal = {
    ...principal,
    grantedScopes: scopeSet("documents.export")
  };
  const exporterMembership: Membership = {
    ...editor, roles: ["exporter"]
  };
  assert.equal(effect({
    principal: exporterPrincipal,
    membership: exporterMembership,
    action: "document.export",
    context: { ...context, exportCaseValid: true }
  }), "Permit");
  assert.equal(effect({
    principal: exporterPrincipal,
    membership: exporterMembership,
    action: "document.export"
  }), "Deny");
  assert.equal(effect({
    principal: exporterPrincipal,
    membership: exporterMembership,
    action: "document.export",
    document: { ...document, classification: "restricted" },
    context: { ...context, exportCaseValid: true }
  }), "Deny");
});

test("scope claim must exact-match and reject wrong body types", () => {
  const normalized = parseVerifiedScopeClaim(
    "documents.read documents.write.all documents.export"
  );
  assert.ok(normalized);
  assert.equal(normalized.has("documents.read"), true);
  assert.equal(normalized.has("documents.export"), true);
  assert.equal(normalized.has("documents.write"), false);

  assert.equal(parseVerifiedScopeClaim(["documents.write"]), null);
  assert.equal(parseVerifiedScopeClaim({ scope: "documents.write" }), null);
});

test("app-only service must hold matching tenant/resource grant", () => {
  const service: VerifiedServicePrincipal = {
    kind: "service",
    serviceId: "indexer",
    clientId: "indexer-client",
    issuer: "https://identity.example.test/",
    audience: "document-api",
    expiresAtMs: now + 60_000,
    grantedServicePermissions: new Set(["documents.read"])
  };
  const resourceGrant: ServiceResourceGrant = {
    serviceId: "indexer",
    tenantId: "T-A",
    resourceIds: new Set(["D-A1"]),
    status: "active"
  };
  assert.equal(decideServiceDocumentRead({
    principal: service, document,
    serviceGrant: resourceGrant, nowMs: now
  }).effect, "Permit");
  assert.equal(decideServiceDocumentRead({
    principal: service,
    document: { ...document, tenantId: "T-B" },
    serviceGrant: resourceGrant, nowMs: now
  }).effect, "Deny");
  assert.equal(decideServiceDocumentRead({
    principal: service, document,
    serviceGrant: { ...resourceGrant, status: "revoked" },
    nowMs: now
  }).effect, "Deny");
});
~~~

**Note on test limitations:** policy tests do not prove JWT signatures, JWKS, issuer discovery, introspection, token type, CORS/CSRF, or HTTP middleware are implemented correctly. `principal` is mocked as **already authenticated** to test domain logic. The real authentication/PEP layer requires separate integration tests with valid tokens, invalid-signature tokens, wrong-audience tokens, and authorization server errors.

## 30. Integration tests and fault injection

### Test against the real API, not only the UI

Simulating an authorized test environment, send requests directly to the resource server:

~~~http
PATCH /api/documents/D-A1/content HTTP/1.1
Authorization: Bearer <test-read-only-token>
Content-Type: application/json

{"title":"Attempted edit"}
~~~

Expectation: a token holding only `documents.read` cannot update. Tests must verify that **database row and version remain unchanged**, no events/exports/files are emitted, and audits record the denial properly.

### Key negative tests

1. **Missing token:** endpoint requiring authentication returns an error, performing no unauthorized query/update.
2. **Forged signature/untrusted issuer:** rejected before parsing scope into authority.
3. **Wrong audience:** `aud=analytics-api` token cannot be used at Document API.
4. **Wrong token type:** ID token or app-only token must not be treated as a user-delegated token.
5. **Expired token / future `nbf`:** rejected per validation rules and configured clock skew.
6. **Missing scope:** read token calling update/approve/export.
7. **Look-alike scope name:** `documents.write.all` is not treated as `documents.write`.
8. **Forged header/body:** client claiming `scope=documents.write` or `isAdmin=true`.
9. **Role lacking permission:** viewer's write token is Denied on update.
10. **Other object/tenant:** editor's write token cannot edit another user's or tenant's document.
11. **Status/SoD:** approving while draft/approved or when approver is creator.
12. **Field bypass:** write scope cannot modify `ownerId`, `tenantId`, or `status` via content PATCH.
13. **GraphQL/gRPC bypass:** same domain command cannot lack scope checks on other transports.
14. **Bulk:** an unauthorized item must not be processed via another item's scope.
15. **Search/export:** read scope must not return unauthorized aggregates/fields; export requires its own scope.
16. **Service principal:** app-only token cannot call user-only routes; service grant for wrong resource is Denied.
17. **Token exchange:** token issued for report-api cannot be reused at document-api without valid exchange.
18. **Cache:** Permit/response from another user/scope/tenant is not reused.
19. **Policy/role revoked:** token has scope yet expired domain privileges produce no update.
20. **PDP/PIP/introspection timeout:** never falls back to Permit.
21. **Audit obligation failure:** sensitive actions do not commit when mandatory obligations fail.
22. **Queue/job:** forged metadata or stale tokens cannot let workers export out of scope.

### Assertions after a Denied request

~~~text
Response:
  No false success.
  No leakage of unauthorized tenant/owner/fields.

Database:
  0 unauthorized rows updated/deleted.
  Version/status/owner unchanged.

Queue/Storage:
  No unauthorized webhooks, emails, files/exports.

Cache:
  No storing or replaying response/Permit for wrong actor/scope.

Audit:
  Contains effect, reason, actor/client, action, tenant, outcome.
  Contains no tokens or secrets.
~~~

**HTTP 403 alone does not prove safety** if the handler already wrote to the database before discovering the missing scope or emitted an event prior to rollback.

### Testing race conditions with a barrier

~~~text
1. Minh has documents.write, editor T-A, owner D-A1, version 7.
2. Request R1 evaluates scope + domain policy -> Permit.
3. Pause R1 at a barrier right before UPDATE.
4. Request R2 revokes editor role or transfers ownership, commits.
5. Resume R1.
6. Verify R1 does not commit unauthorized changes per consistency model.
7. Reconcile audit: authorization-at-check vs. execution outcome.
~~~

If a system accepts a short stale window by architecture, it must define a revocation SLA and evaluate risk; **never drop freshness checks unintentionally**.

## 31. Scenario exercise: integrating an API with a reporting tool

A company has:

~~~text
Tenant T-A:
  Minh: editor
  Lan: viewer
  Ha: approver
  An: exporter

Tenant T-B:
  Hoa: editor

Documents:
  D-A1 — T-A, owner Minh, draft, normal
  D-A2 — T-A, owner Lan, pending, normal
  D-B1 — T-B, owner Hoa, draft, normal

Clients:
  mobile-app -> requests documents.read
  web-editor -> requests documents.read documents.write
  reporting-app -> requests documents.read documents.export
  nightly-worker -> application token to run internal jobs
~~~

APIs:

~~~text
GET  /documents/:id
PATCH /documents/:id/content
POST /documents/:id/approve
POST /documents/:id/export
GET /exports/:jobId/download
~~~

### Questions

1. Can Minh use the mobile token carrying `documents.read` to edit `D-A1`?
2. Minh's web-editor token has `documents.write`, yet Minh tries to edit `D-B1` — is the scope enough? Why must it still be Denied?
3. Lan has the viewer role in `T-A`, yet the client was granted `documents.write`. Does Lan have permission to update `D-A1`?
4. Ha has the approver role, yet the token only carries `documents.write`. Can she approve through the content endpoint?
5. When `reports.export` takes a long time, should the user's access token be placed into the queue for the worker to reuse indefinitely?
6. If the authorization server only grants `documents.read` even though reporting-app requested `documents.export` as well, which scope must the API trust?
7. When Document API receives a token with `aud=analytics-api` and `scope=documents.read`, how must it handle it?
8. If a JWT carries claim `scp` instead of `scope`, what should the API do to normalize safely?
9. An app-only service holds `documents.read` without a resource grant for `D-A1`; may it read it?
10. A user holds scope `documents.export` yet the export case is expired; what result must be returned?
11. If content PATCH receives `{"status":"approved"}`, why are a field allowlist and separate action needed?
12. Write at least 12 negative tests covering REST, GraphQL, multi-tenant, token type, audience, cache, jobs, and TOCTOU.

### Suggested solutions

1. **No**, because the token lacks `documents.write`.
2. The token has sufficient write scope, yet **lacks permission at the target tenant and object**; scope is only one gate.
3. **No**, because scope does not grant role permissions or ownership.
4. **No**, approval requires a separate action/scope, status/SoD, and step-up if policy requires.
5. **No**, it requires a narrow-scoped, TTL-bound job context/trust credential with revalidation or an explicit privilege-locking model.
6. Must trust **the scopes actually granted in the access token/introspection**, not the originally requested set.
7. **Reject the wrong-audience token**, never using scope to bypass.
8. Use an adapter for the verified issuer with configured schema/claim mappings; unknown claims must not produce Allow.
9. **No**, application tokens also require matching tenant/resource grants and action policies.
10. **Deny or do not execute** because the export context is not met, even with the right scope.
11. Content PATCH lacks approve permission; mass assignment must not bypass workflow.
12. Include missing scope, wrong role, wrong owner, wrong tenant, wrong audience, wrong issuer, expired token, app-only misuse, GraphQL mutation bypass, export without case, stale cache, PIP timeout, forged worker scope, and role revoked before commit.

### Hands-on task

Create a permission catalog:

~~~yaml
actions:
  document.read:
    requiredScope: documents.read
  document.updateContent:
    requiredScope: documents.write
  document.approve:
    requiredScope: documents.approve
  document.export:
    requiredScope: documents.export
~~~

Then design two layers:

1. **API/PEP:** authenticate valid token, check issuer/audience/expiry/token type, determine canonical action and required scope.
2. **Domain PDP + repository:** load membership, owner/tenant/status, decide Permit, enforce allowlist and conditional update.

Write a test sending a request directly **bypassing the UI** with a read-only scope token and a wrong-audience service token. **Acceptance criteria:** zero unauthorized data or side effects in database, queue, object storage, or response.

## 32. Secure API scope implementation checklist

- [ ] Scopes clearly define actions/APIs/resource servers, avoiding a single vague name for all privileges.
- [ ] Distinguish scopes **requested** by the client from scopes **actually granted** by the authorization server.
- [ ] API properly verifies access tokens: issuer, signature/introspection, audience, type, expiry, and relevant bindings.
- [ ] Do not use ID tokens in place of access tokens or unverified claims as authority.
- [ ] Scopes are normalized per the **issuer contract**, exact-matching against the allowed catalog.
- [ ] Unknown, malformed, or missing scopes never auto-map to wildcards/other permissions.
- [ ] Canonical action and required scope are determined on the server from route/domain command.
- [ ] Sensitive actions such as approve, role grant, and export have explicit scopes and domain policies.
- [ ] Never equate valid scope with Permit: still require RBAC, tenant, owner/ACL/ReBAC, ABAC, and SoD.
- [ ] Token scope does not determine tenant/resource/fields; real targets come from database/PIP.
- [ ] User-delegated tokens are distinguished from app-only/service principals and application permissions.
- [ ] Service accounts have dedicated task/resource/tenant scopes; never impersonate user admins.
- [ ] When a service acts on behalf of a user, use trusted delegation/token exchange and log both service and actor.
- [ ] Never send tokens with audience A to API B while skipping audience verification.
- [ ] Tokens have TTL, revocation, and policy freshness aligned with action risk.
- [ ] Broad/wildcard scopes are restricted; clients receive only minimum necessary privileges.
- [ ] Never infer hierarchies/wildcards via unruled substring/prefix checks.
- [ ] When an operation requires multiple scopes, the contract explicitly states `ALL` or `ANY`.
- [ ] API gateway checks coarse scopes; domain service enforces object/context across every entry point.
- [ ] REST, GraphQL, gRPC, WebSocket, workers, bulk, files, and exports apply unified policies.
- [ ] Field-level masking/DTO allowlists run on the server, never relying on the UI to hide raw data.
- [ ] Database queries include tenant/object guards, conditional updates, and appropriate versioning/transactions.
- [ ] Never Permit on PDP/PIP/introspection errors, missing scope, wrong audience, or wrong principal type.
- [ ] Obligations such as audit, step-up, and approval are actually enforced, not merely flagged.
- [ ] Responses 401/403/404/409/503 follow contract without leaking unauthorized resources.
- [ ] Audits log actor, client, audience, action, minimized required/granted scopes, decision, and execution outcome.
- [ ] Never log access tokens, refresh tokens, client secrets, or sensitive payloads.
- [ ] Negative tests cover missing scope, invalid tokens, stale roles, cross-tenant, BOLA/BFLA, mass assignment, and TOCTOU.
- [ ] Verify **database/file/queue/cache side effects**, not only HTTP status.
- [ ] Scope catalog has owners, periodic reviews, policy versions, and safe migration/deprecation.

## 33. Key takeaways

**API scope is a boundary of privileges granted to an access token or client, not "permission over all API data."** Clients may request many scopes, yet the resource server trusts only **the scopes actually granted by the authorization server in a verified token** with the right issuer, audience, token type, lifetime, and bindings. Scopes must be mapped to **canonical actions** by the server; roles, memberships, tenants, object ownership/ACLs, ABAC, field-level rules, and separation of duties must still be checked **independently and jointly** to reach Permit. User-delegated tokens differ from app-only/service tokens; workers and services must use explicit resource/task scopes rather than borrowing technical privileges as user permissions. When scopes are missing/wrong, policies fail, or source permissions change, **the PEP must deny by default / fail closed**, prevent TOCTOU, and write/release data only on a final Permit matching action–subject–resource–context. **A token with a valid scope is never a reason to skip object or tenant authorization checks.**
