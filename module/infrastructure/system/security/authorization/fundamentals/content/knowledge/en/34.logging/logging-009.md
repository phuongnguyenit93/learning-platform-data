# Do not log secrets: preserving authorization auditability without leaking credentials

A SaaS application lets Lan sign in to tenant `T1` and call a document-viewing API. A request is denied for lacking `document:read`, and a developer turns on debugging with `logger.info({ req })`. Immediately, the log dashboard exposes the full `Authorization: Bearer ...` header, session cookie, and a URL carrying a member invitation token. Even though the API handled `403 Forbidden` properly, **anyone reading logs—or a compromised logging account—can replay those credentials to call the API as the user**.

This vulnerability is **secret exposure through logging**: authentication data, keys, tokens, or capabilities written to a system with a different lifecycle and access model than the origin service. Logs routinely flow to agents, brokers, search indexes, SIEMs, dashboards, backups, and support tools; every copy adds attack surface. Encrypting logs at rest helps, yet **never makes logging secrets safe**.

**Not logging secrets** does not mean abandoning audits. The `SECURITY_AUTHORIZATION_FUNDAMENTALS` module teaches authorization via **subject – action – resource – context**, RBAC/ABAC, object and tenant permissions, server-side enforcement, policy management, auditing, and access testing. This lesson shows how to record **PERMIT/DENY decisions, actions, scopes, policies, and execution outcomes** for investigations **without recording credentials or unnecessary sensitive data**.

> **Principle:** Log **evidence needed to explain decisions and side effects**; never log **evidence usable to sign in, sign requests, reset accounts, bypass MFA, or access data**. Prefer **schema allowlists and verified context** over dumping raw requests/responses and hoping filters catch every secret.

## 1. Learning objectives

Upon completing this lesson, learners will be able to:

1. Distinguish **secrets**, **credentials**, **bearer capabilities**, **PII**, **security metadata**, and **audit-safe references**.
2. Spot leak paths across headers, cookies, bodies, URLs/queries, exceptions, stack traces, SQL, HTTP clients, trace baggage, message queues, workers, and dashboards.
3. Design authorization logs carrying **verified principal references, actions, resource/tenant scopes, decisions, policy versions, reason codes, enforcement, and correlation IDs** without storing tokens.
4. Compare **allowlist structured logging**, path-based redaction, masking, and token fingerprints, understanding each approach's limits.
5. Implement TypeScript middleware/loggers with **fixed schemas**, generate server-side audit events, and automate tests proving secrets appear in zero sinks.
6. Design permissions, retention, and encryption for log pipelines, mitigating risks across search, exports, metrics, SIEMs, support access, and backups.
7. Respond properly when a **secret has been logged**: stop further writes, triage impact, revoke/rotate credentials, track copies, control deletion/retention, and preserve evidence.
8. Write checklists and test matrices anchored in authorization, deny-by-default, and fail-closed principles.

## 2. What is a secret and how does it differ from PII?

A value is a **secret** if exposing it can directly or indirectly grant access, sign requests, obtain privileges, or weaken security controls. It may be a long-lived credential or valid for only minutes. **PII** is data about an individual; secrets and PII can overlap, yet are not identical.

### 2.1. Classification for logging decisions

| Category | Examples | How to log? |
| --- | --- | --- |
| **Bearer credential** | Access token, refresh token, session cookie | **Never log raw value** |
| **Authentication secret** | Password, passphrase, API key, OAuth client secret | **Never log**, even when request is rejected |
| **MFA/recovery secret** | TOTP seed, OTP, backup/recovery code | **Never log** |
| **Private key/crypto material** | Private key, KMS secret, signing key, HMAC secret | **Never log**; avoid config dumps too |
| **Capability URL/token** | Password reset link, magic login link, pre-signed download URL, invite token | Never log raw URL/token; safe metadata only |
| **Transient protocol proof** | OAuth authorization code, PKCE verifier, CSRF token, security-critical nonce, webhook signature | Never log raw; verification status or safe reference only |
| **Sensitive business data** | Bank account numbers, trade secrets, document bodies, health data | Do not log unless strictly required and separately authorized |
| **PII** | Email, phone number, IP, address, user ID | Minimize/pseudonymize; restrict access/retention |
| **Authorization metadata** | Action, policy ID/version, PERMIT/DENY, safe reason | Generally auditable when structured and scoped |
| **Correlation metadata** | Server-generated request ID, trace ID, event ID | Usable if not a credential and secret-free |

**Note:** User IDs and tenant IDs can still be sensitive without being secrets. A random ID is not automatically "safe to make public"; it can correlate events or reveal tenant details. **Secret-free** is necessary, not a substitute for privacy and field-level authorization on logs themselves.

### 2.2. Access tokens and refresh tokens

```http
GET /tenants/T1/documents/D42 HTTP/1.1
Authorization: Bearer eyJ...<redacted>
X-Request-Id: req_742
```

A bearer token allows whoever holds it to **call APIs within its scope and lifetime**, depending on token-binding controls. If logs capture tokens, an analyst permitted to read logs—but forbidden from reading Lan's documents—can bypass permission separation using Lan's credential.

Refresh tokens generally carry **longer lifetimes and higher impact** because they mint new access tokens. Never log them even base64-encoded or "truncated"; printing an unapproved long prefix can leak data or aid correlation while encouraging unsafe habits.

### 2.3. Session cookies, Set-Cookie, and CSRF tokens

```http
Cookie: __Host-session=<redacted>; theme=dark
Set-Cookie: __Host-session=<redacted>; Secure; HttpOnly; Path=/
X-CSRF-Token: <redacted>
```

If a framework logs **all headers**, both request `Cookie` and response `Set-Cookie` leak sessions. `HttpOnly` stops browser JavaScript from reading cookies, **not** backend middleware from writing cookies to logs.

CSRF tokens may not always carry password-equivalent power, yet logging them can weaken protections in certain designs. Safe practice is **never logging raw tokens**, recording only `csrfVerification=PASS/FAIL` or a reason code.

### 2.4. Signed URLs and path-embedded tokens

An access log like:

```text
GET /download/export-42?expires=...&signature=<redacted>
```

remains dangerous if raw signatures are logged before redaction or another middleware logs `req.originalUrl`. Signed URLs act as **bearer capabilities**: anyone knowing the URL can use it until expiry or design-specific revocation. Likewise, password reset, email verification, magic login, and invitation tokens often live in **path segments**, not just query strings.

**Log route templates, never raw URLs:** `GET /downloads/:artifactId` or `POST /auth/reset-password/confirm`. To investigate an artifact, log an appropriately access-controlled internal reference rather than link tokens.

### 2.5. OAuth, SSO, and "short-lived" secrets

In OAuth/OIDC:

- `authorization code` can be exchanged for tokens under protocol rules; never log it.
- `client_secret`, `private_key_jwt`, or DPoP/mTLS profile keys must be protected.
- `PKCE code_verifier` is a secret to keep out of logs, queries, and traces; `code_challenge` is less sensitive yet should also be minimized.
- `state` and `nonce` defend against CSRF/replay; avoid logging raw values if that weakens security bindings.
- ID tokens carry personal claims and may be sensitive; never log raw JWTs merely to "see who the user is".

To debug callbacks, log `provider`, a server-generated `flowId`, and `result=STATE_MISMATCH` or `TOKEN_EXCHANGE_FAILED`; **never** copy raw redirect URLs.

### 2.6. Does hashing make a secret "safe to log"?

Not by default. Examples:

```text
sha256(secret)        // not the original credential,
                      // yet may still act as a sensitive correlator.
base64(secret)        // encoding only, NOT obfuscation.
secret.slice(-8)      // partial secrets can still pose risk.
```

An unkeyed hash of a password, OTP, weak API key, or low-entropy structured token can be brute-forced offline. Even an irreversible fingerprint stored long-term becomes a **cross-session/cross-tenant tracking identifier**. Use fingerprints only with a clear investigative need, strong algorithms and entropy, protected keys/correlation scopes, limited retention, and privacy review.

**Preferred approach:** log an **issuer-assigned credential identifier separate from the secret**, such as a server-issued `credentialRecordId`/`keyId`/`sessionRecordRef`, rather than hashing raw secrets across every service.

## 3. How can a secret in logs break authorization?

A system may enforce strict RBAC/ABAC at the API while accidentally opening an **out-of-policy access path** via logs.

### 3.1. Threat model example

```mermaid
flowchart TD
  U[Lan calls API with valid token] --> A[API authenticates and checks permissions]
  A -->|DENY or error| L[Middleware logs full request]
  L --> S[Agent / collector / broker]
  S --> D[Log store / SIEM / dashboard / backup]
  D --> P[Support account with log read access]
  P --> T[Token copied]
  T --> R[API accepts token as Lan while still valid]
```

Thus a **log reader** lacking `document:read` can steal the token of someone who has it. This turns audit/observability into a **confused deputy / credential exfiltration path**; resource authorization is bypassed via credential theft rather than direct API flaws.

### 3.2. "We only log on errors" is still dangerous

401/403, 422, 500, and timeout errors occur frequently, and attackers can **deliberately trigger errors** with crafted payloads. If error middleware logs `req`/`res` or raw bodies for debugging, attackers can force victim secrets, PII, or unexpected strings into logs—while valid credentials in headers are copied alongside.

Especially risky areas:

- Authentication, login, refresh, password reset, magic links, invite acceptance.
- Admin/impersonation, break-glass, API key rotation, MFA enrollment.
- Payments, billing, exports, and sensitive data access.
- Service-to-service downstream calls carrying bearer tokens or signed requests.
- Exception handling, tracing, and automatic HTTP instrumentation.

### 3.3. Permission to read logs does not mean permission to read secrets

Support, SREs, analysts, and vendors may hold log read access for operations; they are not authorized to **impersonate users** or read another tenant's data. Secrets in logs turn `logs:read` into access over **countless resources**, violating least privilege.

Similarly, logs may ship to third-party observability SaaS platforms, be shared with support partners, or be copied to dev environments. Never rely on "logs are internal-only" as a sole control.

### 3.4. Defense in depth and priority order

```text
1. Never emit/log secrets at the source (allowlisted fields).
2. Libraries/middleware configured to exclude sensitive sources.
3. Redaction at collectors as backup for producer bugs.
4. Log read permissions, tenant/field restrictions, and retention.
5. Encryption in transit/at rest; audit log readers/exporters.
6. Detection + response when a secret still slips through.
```

**Layer 1 matters most:** once a service writes a secret to stdout/collectors, a SIEM filter arrives **too late**; the secret may already sit in container logs, agent spools, message brokers, retry buffers, or backups.

## 4. Designing authorization audit events without secrets

An authorization decision can normally be investigated using **verified metadata**:

```text
actor      = usr_lan (verified subject ref, never bearer token)
action     = document:read
resource   = doc_ref_42 (policy-safe reference)
tenant     = tenant_ref_1 (verified scope)
context    = policy-relevant flags, no raw claims/headers
policy     = document-read v12
decision   = DENY
reason     = OBJECT_PERMISSION_MISSING
enforcement= BLOCKED_BEFORE_READ
requestId  = req_742 (server-generated correlation reference)
```

### 4.1. Safe event example

```json
{
  "schemaVersion": "authz-audit-v1",
  "eventId": "audit_10027",
  "occurredAt": "2026-11-28T12:00:00.000Z",
  "requestId": "req_742",
  "traceId": "trace_119",
  "service": "documents-api",
  "routeTemplate": "GET /tenants/:tenantId/documents/:documentId",
  "verifiedSubjectRef": "usr_lan",
  "verifiedClientRef": "web_portal",
  "verifiedTenantRef": "tenant_ref_1",
  "resourceType": "document",
  "resourceRef": "doc_ref_42",
  "action": "document:read",
  "policyId": "document-read",
  "policyVersion": "v12",
  "decision": "DENY",
  "reasonCode": "OBJECT_PERMISSION_MISSING",
  "enforcement": "BLOCKED_BEFORE_READ",
  "responseStatus": 404,
  "credentialPresented": true,
  "authenticationResult": "VERIFIED"
}
```

This event **contains no** `Authorization`, `Cookie`, `Set-Cookie`, access/refresh tokens, JWT claim payloads, CSRF tokens, request bodies, raw URLs, or signed links. `credentialPresented=true` states only that a credential existed, **never recording its value**. `verifiedSubjectRef` is populated only after authentication completes, never from an unverified JWT.

When no trustworthy subject exists, log `verifiedSubjectRef=null` and classify as **authentication rejected**. Never promote a forged JWT claim `sub=platform_admin` into a verified identity in logs.

### 4.2. Deny, indeterminate, and enforcement are distinct

| Status | Meaning | Auditing without secrets |
| --- | --- | --- |
| `AUTHENTICATION_REJECTED` | Invalid token/session | Authn reason, route template, request ref |
| `DENY` | PDP determined lack of permission | Normalized action/tenant/resource/policy/reason |
| `INDETERMINATE` | PDP/PIP failed; permissions unverifiable | Safe error class + PEP blocked |
| `PERMIT` | Policy allowed under evaluated conditions | Policy/version/decision ref; does not imply commit |
| `COMMIT_REJECTED` | Version/role/resource changed before commit | Consistency reason, state/effect outcome |
| `EFFECT_COMMITTED` | Side effect committed | Transaction/outbox ref; secret-free |

**Never collapse all HTTP `403`s into `DENY`**, nor collapse `PDP timeout` into `MISSING_ROLE`; when a PEP fails closed on PIP errors, audits must show **indeterminate decision source** and **blocked enforcement**. That preserves investigative accuracy without dumping raw exceptions.

### 4.3. Policy reason codes are safer than raw error messages

Instead of:

```text
"JWT signature check failed for token eyJ..."
"SQL error for SELECT ... WHERE email='lan@example.test'"
"User Binh owns document D42 in tenant T2"
```

use:

```text
AUTH_TOKEN_INVALID
POLICY_CONTEXT_UNAVAILABLE
OBJECT_PERMISSION_MISSING
TENANT_MEMBERSHIP_MISSING
FRESH_MFA_REQUIRED
DENY_BY_DEFAULT_NO_MATCHING_POLICY
```

Reason codes need a **stable dictionary** without encoding principals/tokens/PII in strings. Public responses return only safe contract codes like `NOT_FOUND`, while internal audits keep specific reasons under restricted read permissions.

### 4.4. Original actor, impersonation, and delegation

When support uses impersonation or a service acts on a user's behalf, never cram everyone into one `userId` field and never log the represented user's access token. Log instead:

```json
{
  "authenticatedExecutorRef": "svc_support_proxy",
  "verifiedOperatorRef": "usr_support",
  "representedSubjectRef": "usr_lan",
  "delegationGrantRef": "dlg_42",
  "action": "document:read",
  "decision": "DENY",
  "reasonCode": "DELEGATION_SCOPE_MISSING"
}
```

**Representation must be verified**, never read from an arbitrary client `X-On-Behalf-Of` header. Grant references must never be raw bearer capabilities; if a reference itself grants access, emit a separate opaque audit ID.

### 4.5. Avoiding identities that disclose cross-tenant existence

If Lan in T1 guesses a T2 document ID, audits may record the **requested resource reference**, but should never run a superuser query merely to copy the real owner into logs. Separate `requestedTenant` (unverified) from `verifiedTenant`; keep events in a security zone with row/field restrictions. Never trigger alerts to T2 admins based solely on attacker-supplied IDs.

### 4.6. What is not logged must still be verified

**Not logging secrets does not mean skipping credential checks.** Authentication still validates signatures/issuer/audience/expiry/revocation, CSRF middleware still checks proofs where required, PDPs still evaluate RBAC/ABAC/ACLs, and workers still check grants/tenants/actions. Only **check results and safe references** enter audits.

## 5. Mapping where secrets commonly fall into logs

To fix leaks at the root, inventory **log producers**, **pipelines**, and **sinks**, rather than merely grepping one logger library for `password=`.

### 5.1. HTTP middleware and access logs

Risky code patterns:

```ts
// WRONG: req holds headers/cookies/queries/bodies that may contain secrets.
logger.debug({ req }, "incoming request");

// WRONG: full URL may carry signed URLs, magic links, OAuth codes.
logger.info({ url: req.originalUrl, headers: req.headers });

// WRONG: authorization failures still carry credentials.
logger.error({ request: req, error }, "authorization failed");
```

Usually sufficient for access logs:

```json
{
  "method": "GET",
  "routeTemplate": "/tenants/:tenantId/documents/:documentId",
  "status": 403,
  "durationMs": 12,
  "requestId": "req_742",
  "service": "documents-api"
}
```

This uses the **router-resolved route template**, not `req.path` if paths carry magic tokens. For unmatched routes, avoid logging raw paths; use `UNMATCHED_ROUTE` and a safe route class/entrypoint, or enforce URL data policies.

### 5.2. Responses and exceptions

```ts
// WRONG: logs full response/body on error.
logger.error({
  error,
  responseBody: upstreamResponse.data,
  config: upstreamRequest.config,
});
```

An HTTP client exception can hold `config.headers.Authorization`, proxy credentials, full URLs, request bodies, response payloads, or sensitive TLS metadata. Many libraries serialize these fields automatically when logging an `Error` or nested object. **Do not redact only `error.message`**; control `cause`, `stack`, serialized properties, framework error middleware, and upstream debug levels.

Replace with:

```ts
logger.error({
  event: "downstream.request_failed",
  requestId: trustedRequestId,
  downstreamService: "billing-api",
  operation: "payout-status-read",
  failureClass: "UPSTREAM_TIMEOUT",
  retryable: true,
});
```

Never serialize raw exceptions into audit sinks. If stack traces are needed for debugging, consider a separate pipeline with verified sanitizers and strict permissions/retention; stacks can contain URLs, SQL literals, and internal paths.

### 5.3. SQL, ORMs, and database diagnostics

An ORM may log SQL statements alongside **bind parameters**:

```text
SELECT ... WHERE email = 'lan@example.test'
UPDATE credentials SET api_secret = 'actual-secret'
```

Parameterized queries prevent SQL injection, yet **do not guarantee the ORM logger omits bind values**. Configure production log levels and strip parameters carrying credentials/PII. Systems enabling `log_statement` or DB/proxy slow query logs can expose **secrets directly in database server logs** if queries embed literals, not just in app loggers.

**Better:** log `queryName="documents.findReadable"`, duration, row count (when permitted), safe failure codes, and statement identifiers instead of SQL with values. SQL exceptions can also expose table schemas, constraint names, and foreign keys, so never pass them verbatim to responses or security audits.

### 5.4. Authentication providers and OAuth/OIDC errors

Common leak points:

- Callback URLs holding `code`/`state` or identity provider debug query params.
- Token-exchange HTTP clients logging `client_secret` or `code_verifier` request bodies.
- JWT verifiers dumping raw compact JWTs inside exceptions.
- Session services debugging `Set-Cookie` or token refresh responses.
- MFA endpoints logging mistyped OTPs to "debug user issues".

Audit-safe alternative:

```text
flowRef: oauth_flow_812
provider: company-idp
stage: token-exchange
outcome: FAILED
reason: IDP_UNAVAILABLE
authenticatedSubjectRef: null
```

Log `authenticatedSubjectRef` only once identity is verified. Protocol `state`/`nonce` values need not be logged per transaction; the server can assign a separate flow reference.

### 5.5. Background jobs, queues, retries, and dead-letter queues

Queue messages may carry `webhookSecret`, `serviceToken`, `passwordResetLink`, or raw customer records. Loggers often dump the message on retry:

```ts
// WRONG: broker message may hold unknown sensitive fields.
logger.warn({ message }, "job retry");
```

Replace with:

```json
{
  "event": "job.retry",
  "jobRef": "job_812",
  "workerService": "export-worker",
  "queue": "export-jobs",
  "attempt": 2,
  "reasonCode": "TEMPORARY_STORE_UNAVAILABLE",
  "tenantRef": "tenant_ref_1"
}
```

**Queues and DLQs are themselves data stores needing protection.** Do not confuse "do not log payloads" with "feel free to stuff credentials into messages"; keep secrets in a secret manager and let workers fetch them via workload identity. If a protocol requires passing a secret through a queue, enforce encryption, scoping, TTLs, and access controls—never copying it into retry diagnostics.

### 5.6. GraphQL, WebSockets, and nested payloads

GraphQL error logs often capture **full queries and variables**; variables frequently carry passwords, OTPs, tokens, and personal data. WebSocket logs can print frame/message payloads; stream subscribers may send signed capabilities or sensitive documents.

Log instead:

- Validated GraphQL operation names or stable query IDs, resolver/action classes, outcomes, and request IDs.
- Safe WebSocket connection/session references, allowlisted message types, policy decisions, and verified tenant scopes.
- For nested field denials, action `document:read-confidential-notes` and reason code; **never log the blocked field's value**.

Never put `query`/`variables`/`rawFrame` into audit events merely because HTTP status is 200; a GraphQL response can contain field-level authorization errors inside an overall 200 response.

### 5.7. Frontend, mobile, and crash reporting

Client-side logs, browser consoles, mobile diagnostics, and crash reports **are not trustworthy places to store secrets**. Risky snippets:

```ts
// WRONG even over HTTPS.
console.debug("access token", accessToken);
console.log("login response", loginResponse);
captureException(error, { extra: { auth: authState } });
```

On mobile, logs persist on devices, crash reports, or logcat; on web, consoles, browser extensions, and support screenshots expose them. Turning off debug logging in release builds is insufficient if instrumentation still ships payloads to vendor telemetry.

Never record tokens in analytics events, crash breadcrumbs, session replays, or monitoring beacon URLs. Block at both client and collector; disable text/password/PII/credential capture in session replay SDKs.

### 5.8. Infrastructure, reverse proxies, and vendor services

Even if the application logs only metadata, reverse proxies/CDNs/ingresses/WAFs/load balancers may log:

```text
request_uri
query_string
headers
response headers
upstream URL
request body sample
error page details
```

Inspect logging configurations at **every layer**, including managed gateways, meshes, sidecars, APM agents, error monitors, edge analytics, and collectors. Leaks often originate in a proxy's access-log template rather than API code.

## 6. Defense strategy: allowlist first, redaction as backup

### 6.1. Why denylists/regexes fall short

Common sensitive field names include:

```text
password, pwd, passphrase, secret, api_key, apiKey,
client_secret, refreshToken, authorization, cookie,
set-cookie, sessionId, otp, recoveryCode, privateKey...
```

Denylists struggle with aliases, nested objects, arrays, JSON-in-JSON strings, error causes, URL paths/queries, base64, and unexpected fields from new SDKs. Attackers can also plant secrets in fields named `message` or `note` to evade patterns.

**Better model:** construct audit events from a **known field allowlist schema**; non-schema fields are excluded from the start. Path-based redaction and collector detection serve strictly as **secondary layers** catching bugs and third-party logs.

### 6.2. Right: build a fresh event instead of copying the request

```ts
// RIGHT design direction.
const auditEvent = {
  event: "authorization.decision",
  requestId: trustedRequestId,
  verifiedSubjectRef: verifiedActor?.auditRef ?? null,
  action: "document:read",
  verifiedTenantRef: verifiedTenant.auditRef,
  policyVersion: decision.policyVersion,
  decision: decision.effect,
  reasonCode: decision.safeReasonCode,
};
await securityAudit.write(auditEvent);

// WRONG: arbitrary keys in req, tokens, or headers enter logs.
logger.info({ ...req, ...req.body, ...req.headers });
```

`auditRef` must be a trusted system-generated identifier containing no raw API keys. `decision.safeReasonCode` should belong to a PDP/service-defined enum, never taken from library exception messages.

### 6.3. Path-based redaction remains helpful when frameworks auto-log

Example **secondary defense layer** if a logger supports path redaction:

```ts
// Illustrative config pseudocode for a logger with path redaction.
const logger = createStructuredLogger({
  redact: {
    paths: [
      "req.headers.authorization",
      "req.headers.cookie",
      "res.headers.set-cookie",
      "req.body.password",
      "req.body.refreshToken",
      "req.body.client_secret",
      "error.config.headers.Authorization",
    ],
    censor: "[REDACTED]",
  },
});
```

**This is neither exhaustive nor a guaranteed API for every logger.** Keys/headers vary in casing, nested paths/arrays, response shapes, and serializer mappings. Never assume this config makes `logger.info(req)` safe. Prefer never passing sensitive objects into loggers and write **regression tests against real serializer/framework versions**.

### 6.4. Masking, truncation, hashing, and suppression

| Technique | Appropriate when | Risk if misused |
| --- | --- | --- |
| **Suppress/omit field** | Credentials, keys, passwords, tokens, confidential bodies | Requires replacement metadata for investigations |
| **Mask/redact field** | Defense-in-depth for secondary loggers, unexpected errors | Other data paths may still emit raw values |
| **Truncate value** | Client-supplied user agents or non-sensitive error labels | Never makes a truncated raw token safe |
| **Hash** | High-entropy IDs for bounded purposes | Dictionary/correlation/PII leaks |
| **Keyed HMAC fingerprint** | Narrow-scope correlation of a token ID/opaque value | Key management/rotation/retention; fingerprint itself may be sensitive |
| **Opaque audit reference** | Issuer/server tracks credential record IDs separately from secrets | Must ensure references are never accepted as capabilities |

**Fingerprints** should be an exception backed by a threat model and review, not a default for every `Authorization` header. When credential IDs are designed to be non-authenticatable, logging `credentialRecordId` with action/outcome is simpler and lower-risk.

### 6.5. Separating audit/security logs from debug logs

Audits explain permission decisions and side effects; debug logs troubleshoot technical bugs; metrics observe trends. Each has distinct requirements:

| Stream | Content | Permissions / retention |
| --- | --- | --- |
| **Authorization audit** | Verified actor, action, policy, decision, reason, enforcement | Strictly protected; compliance-aligned retention |
| **Application diagnostic** | Service, module, safe error class, duration, trace ref | Ops team access; shorter TTL |
| **Metrics** | Counts/latency by service/action class | No raw subject/token/resource IDs as labels |
| **Security incident evidence** | Controlled/sealed investigative artifacts | Privileged access; hold/expiry per procedure |

**Never extend debug retention or broaden audit read access merely to debug faster.** When an incident demands deeper forensics, use a separately authorized workflow instead of turning on "log everything" system-wide.

## 7. TypeScript: building authorization audit events with a fixed schema

The TypeScript example below models a multi-tenant SaaS document API. We model **verified context** from authentication/PIP and **decisions** from the PDP, then construct an entirely new schema-compliant object. The core rule is **never passing raw `req` or `Error` to the audit writer**.

### 7.1. Controlled types and reason codes

```ts
type VerifiedPrincipal = Readonly<{
  subjectAuditRef: string;  // Verified ID, never access token
  clientAuditRef: string | null;
  active: boolean;
}>;

type VerifiedAuthzScope = Readonly<{
  principal: VerifiedPrincipal;
  action: "document:read" | "document:update" | "document:export";
  tenantAuditRef: string;   // from trusted PIP/tenant resolver only
  resourceType: "document";
  resourceAuditRef: string;
}>;

type SafeDenyReason =
  | "TENANT_MEMBERSHIP_MISSING"
  | "ACTION_PERMISSION_MISSING"
  | "OBJECT_PERMISSION_MISSING"
  | "DENY_BY_DEFAULT_NO_MATCHING_POLICY"
  | "FRESH_MFA_REQUIRED"
  | "SOD_VIOLATION";

type AuthzDecision =
  | {
      effect: "PERMIT";
      decisionRef: string;
      policyId: string;
      policyVersion: string;
    }
  | {
      effect: "DENY";
      decisionRef: string;
      policyId: string;
      policyVersion: string;
      reason: SafeDenyReason;
    }
  | {
      effect: "INDETERMINATE";
      decisionRef: string;
      policyId: string;
      policyVersion: string | null;
      reason: "PDP_UNAVAILABLE" | "PIP_UNAVAILABLE";
    };

type SafeAuditEvent = Readonly<{
  schemaVersion: "authz-audit-v1";
  eventId: string;
  occurredAt: string;
  requestRef: string;
  service: "documents-api";
  routeTemplate: string;
  principalRef: string | null;
  clientRef: string | null;
  action: string;
  tenantRef: string | null;
  resourceType: string | null;
  resourceRef: string | null;
  decision: "PERMIT" | "DENY" | "INDETERMINATE"
    | "AUTHENTICATION_REJECTED";
  reasonCode: string;
  policyId: string | null;
  policyVersion: string | null;
  decisionRef: string | null;
  enforcement: "BLOCKED" | "READ_SUCCEEDED"
    | "EFFECT_COMMITTED" | "NOT_YET_EXECUTED";
}>;
```

**TypeScript is not runtime validation.** JS callers, deserialization, and object spreads can still introduce unexpected values. Production code must validate IDs, lengths, enum membership, charsets, audit reference permissions, and schemas before ingestion. Never assume a string named `subjectAuditRef` is inherently trusted.

### 7.2. Using an allowlist builder instead of a generic serializer

```ts
function safeAuditRef(value: string): string {
  // Format validation; does NOT prove permission/provenance of the ID.
  if (!/^[a-zA-Z0-9:_-]{1,96}$/.test(value)) {
    throw new Error("INVALID_AUDIT_REFERENCE");
  }
  return value;
}

function buildAuthzAudit(input: {
  serverEventId: string;
  serverRequestRef: string;
  now: Date;
  verifiedScope: VerifiedAuthzScope;
  decision: AuthzDecision;
  routeTemplate: "GET /tenants/:tenantId/documents/:documentId"
    | "PATCH /tenants/:tenantId/documents/:documentId"
    | "POST /tenants/:tenantId/documents/export";
  enforcement: SafeAuditEvent["enforcement"];
}): SafeAuditEvent {
  const { verifiedScope: scope, decision } = input;
  // Build only schema fields; never spread input or req.
  const event: SafeAuditEvent = {
    schemaVersion: "authz-audit-v1",
    eventId: safeAuditRef(input.serverEventId),
    occurredAt: input.now.toISOString(),
    requestRef: safeAuditRef(input.serverRequestRef),
    service: "documents-api",
    routeTemplate: input.routeTemplate,
    principalRef: safeAuditRef(scope.principal.subjectAuditRef),
    clientRef: scope.principal.clientAuditRef === null
      ? null
      : safeAuditRef(scope.principal.clientAuditRef),
    action: scope.action,
    tenantRef: safeAuditRef(scope.tenantAuditRef),
    resourceType: scope.resourceType,
    resourceRef: safeAuditRef(scope.resourceAuditRef),
    decision: decision.effect,
    reasonCode: decision.effect === "PERMIT"
      ? "POLICY_PERMIT"
      : decision.reason,
    policyId: safeAuditRef(decision.policyId),
    policyVersion: decision.policyVersion === null
      ? null
      : safeAuditRef(decision.policyVersion),
    decisionRef: safeAuditRef(decision.decisionRef),
    enforcement: input.enforcement,
  };
  return Object.freeze(event);
}
```

Route/action names belong to **server-known enums**; adding actions requires updating schemas, tests, and policies. Do not build `EFFECT_COMMITTED` immediately when the PDP returns PERMIT because business commit is unproven. Denials should record `BLOCKED` **after the PEP actually blocks**; if side effects occurred before denial, raise an incident rather than claiming "blocked".

### 7.3. Authentication failure path has its own schema; never decode JWTs as actor

```ts
type AuthFailureReason =
  | "AUTH_TOKEN_MISSING"
  | "AUTH_TOKEN_INVALID"
  | "AUTH_TOKEN_EXPIRED"
  | "SESSION_REVOKED";

function buildAuthFailureAudit(input: {
  serverEventId: string;
  serverRequestRef: string;
  reason: AuthFailureReason;
  now: Date;
}): SafeAuditEvent {
  return {
    schemaVersion: "authz-audit-v1",
    eventId: safeAuditRef(input.serverEventId),
    occurredAt: input.now.toISOString(),
    requestRef: safeAuditRef(input.serverRequestRef),
    service: "documents-api",
    routeTemplate: "AUTHENTICATED_API_ENTRYPOINT",
    principalRef: null,
    clientRef: null,
    action: "identity:authenticate",
    tenantRef: null,
    resourceType: null,
    resourceRef: null,
    decision: "AUTHENTICATION_REJECTED",
    reasonCode: input.reason,
    policyId: null,
    policyVersion: null,
    decisionRef: null,
    enforcement: "BLOCKED",
  };
}
```

**No raw tokens, JWT claims, emails from failed payloads, or query/body values appear in the event.** If the auth layer verifies a client service independently when user tokens fail, `verifiedClientRef` may come from that source per schema—never attaching unverified data.

### 7.4. Audit writer accepts no arbitrary objects

```ts
interface AuthorizationAuditWriter {
  enqueueDurably(event: SafeAuditEvent): Promise<void>;
}

async function emitAuthorizationAudit(
  writer: AuthorizationAuditWriter,
  event: SafeAuditEvent,
): Promise<void> {
  // Serialization schema must be runtime-validated prior to ingestion.
  // E.g., writer API accepts only SafeAuditEvent, never Error/Request.
  await writer.enqueueDurably(event);
}

// Usage:
const audit = buildAuthzAudit({
  serverEventId: secureIds.newAuditId(),
  serverRequestRef: req.trustedRequestRef,
  now: new Date(),
  verifiedScope,
  decision,
  routeTemplate: "GET /tenants/:tenantId/documents/:documentId",
  enforcement: decision.effect === "PERMIT"
    ? "NOT_YET_EXECUTED"
    : "BLOCKED",
});
await emitAuthorizationAudit(auditWriter, audit);
```

`secureIds`/`req.trustedRequestRef`/`auditWriter` are illustrative components. If `verifiedScope` is unavailable because the user was blocked before membership resolution, **never** fabricate an object containing client-claimed tenant/client values. Emit a separate authn/scope-rejection event with `requestedTenantRef` marked **untrusted** if needed.

### 7.5. Rejecting unknown fields at the ingestion boundary

A sink receiving JSON over a broker could receive malicious objects even if the TypeScript producer is clean:

```json
{
  "eventId": "audit_10027",
  "requestRef": "req_742",
  "authorization": "Bearer secret-value",
  "cookie": "session-secret",
  "debugPayload": {"refreshToken": "secret-value"}
}
```

A secure audit ingestion service must **validate the exact schema**, reject/quarantine unknown sensitive fields before writing to search indexes, and **never log the raw rejected payload** to "debug schema violations". Instead log:

```json
{
  "event": "audit_event_rejected",
  "reasonCode": "SCHEMA_UNKNOWN_FIELD",
  "sourceService": "documents-api",
  "payloadSizeClass": "SMALL",
  "requestRef": "req_742"
}
```

Never place unknown keys/values into `reasonCode`; that leaks the secret a second time.

### 7.6. Runtime validation is the critical boundary

The schema code above illustrates a **strong builder**, yet cannot stop another JavaScript snippet from casting an object to `SafeAuditEvent`. Therefore:

1. Hide logger APIs behind a unified module/service.
2. Enforce exact keys, types, and limits at runtime in the audit sink.
3. Reject unknown fields rather than forwarding them into the SIEM.
4. Ban `logger.info(req)` via lint/code review and regression tests.
5. Keep security audits separate from arbitrary debug logging.

Never force all technical failures into denial audits: `PDP timeout` is `INDETERMINATE`, while an invalid `requestId` before authentication is a validation/security metadata failure. **Event provenance and meaning must stay truthful**, not merely schema-valid.

## 8. API/PEP: denying safely without leaking secrets

### 8.1. Flow at the server boundary

```mermaid
flowchart TD
    A[Client sends token and request] --> B[Authentication verifier]
    B -->|Invalid| I[Authn reject: never log token]
    B -->|Verified| C[PIP loads tenant & resource context]
    C --> D[PDP RBAC/ABAC/ACL]
    D -->|DENY| E[PEP blocks, builds safe denial event]
    D -->|INDETERMINATE| F[PEP fails closed, safe error class]
    D -->|PERMIT| G[Business handler]
    G --> H[DB/worker commit guards]
    H --> J[Audit real effect, no raw response]
    I --> K[Durable safe audit pipeline]
    E --> K
    F --> K
    J --> K
```

Authentication/PDP may need to **read secrets in memory** to verify them, yet loggers never need a copy. For requests using browser cookies, **CSRF verification** on state-changing operations is distinct from RBAC/ABAC; audits record only the check outcome, never raw CSRF tokens.

### 8.2. Illustrative TypeScript API handler

```ts
// Express-like pseudocode. Services/helpers are not ready-to-run APIs.
app.get(
  "/tenants/:tenantId/documents/:documentId",
  async (req, res) => {
    const requestRef = req.trustedRequestRef;
    // Authentication middleware reads credentials; NEVER logs headers.
    const result = await authentication.verifyFromRequest(req);
    if (result.kind !== "VERIFIED") {
      const event = buildAuthFailureAudit({
        serverEventId: secureIds.newAuditId(),
        serverRequestRef: requestRef,
        reason: result.safeReason,
        now: new Date(),
      });
      await auditWriter.enqueueDurably(event);
      return res.status(401).json({
        code: "UNAUTHENTICATED", requestRef,
      });
    }

    const requestedTenant = parseTenantId(req.params.tenantId);
    const requestedResource = parseDocumentId(req.params.documentId);

    // Membership PIP verifies tenant; never trusts URL as permission.
    const verifiedScope = await authorization.resolveReadableScope({
      actor: result.principal,
      requestedTenant,
      requestedResource,
      action: "document:read",
    });
    if (!verifiedScope) {
      await securityAudit.recordSafeScopeRejection({
        actorRef: result.principal.subjectAuditRef,
        requestRef,
        action: "document:read",
        routeTemplate: "GET /tenants/:tenantId/documents/:documentId",
        reasonCode: "TENANT_OR_RESOURCE_SCOPE_REJECTED",
      });
      return res.status(404).json({ code: "NOT_FOUND", requestRef });
    }

    const decision = await authorization.evaluate(verifiedScope);
    if (decision.effect !== "PERMIT") {
      const event = buildAuthzAudit({
        serverEventId: secureIds.newAuditId(),
        serverRequestRef: requestRef,
        now: new Date(),
        verifiedScope,
        decision,
        routeTemplate: "GET /tenants/:tenantId/documents/:documentId",
        enforcement: "BLOCKED",
      });
      await auditWriter.enqueueDurably(event);
      return res.status(
        decision.effect === "DENY" ? 404 : 503
      ).json({
        code: decision.effect === "DENY"
          ? "NOT_FOUND" : "UNAVAILABLE",
        requestRef,
      });
    }

    // Still requires tenant/object-scoped query and field serializer.
    const doc = await documents.findReadableWithinTenant(verifiedScope);
    if (!doc) {
      return res.status(404).json({ code: "NOT_FOUND", requestRef });
    }
    return res.status(200).json(
      serializeAuthorizedDocumentFields(doc, result.principal)
    );
  },
);
```

`authentication.verifyFromRequest`, `authorization.resolveReadableScope`, and `auditWriter.enqueueDurably` are pseudocode requiring implementation and testing. **Never call `console.error(req)` in a default catch block.** Production needs error boundaries for PIP/PDP/audit failures with deny/fail-closed behavior and safe error codes, preventing exceptions from entering permit branches or leaking stacks/tokens.

### 8.3. Succeeding at reading a document does not permit logging its contents

Even when the PDP returns PERMIT and the API sends a document to an authorized user, loggers **must not store the full response**. Lan's read permission on D42 applies within the API/resource scope, not giving log operators permission to read D42. If auditing success:

```json
{
  "action": "document:read",
  "resourceRef": "doc_ref_42",
  "tenantRef": "tenant_ref_1",
  "decision": "PERMIT",
  "enforcement": "READ_SUCCEEDED",
  "requestRef": "req_742"
}
```

**No document body, download URL, or returned bytes.**

### 8.4. On pre-subject errors, do not log the body "just to know who"

An API receives a malformed JWT or access token:

```text
authentication.verify(token) -> INVALID_SIGNATURE
audit:
  authenticationResult = REJECTED
  reasonCode = AUTH_TOKEN_INVALID
  verifiedSubjectRef = null
  requestRef = server-generated
```

Never parse an unverified token payload to populate `verifiedSubjectRef`. Attackers can submit forged tokens claiming `sub=platform_admin` to misattribute events or trigger alerts on another user's account.

### 8.5. Mandatory audits and audit sink failures

If policy requires durable auditing before a high-risk action, an audit sink outage must **block commit** per workflow. For denied requests, even if the audit writer fails, **the PEP still DENIES**; per policy, return a safe error and track the audit gap elsewhere. Never turn logging errors into grants:

```ts
// WRONG: logging exception leads to unauthorized side effect.
try {
  if (!allowed) await auditWriter.enqueueDurably(denialEvent);
} catch {
  allowed = true;
}
```

**Never claim every denial was persisted** while all durable sinks are down. Establish failure contracts, gap metrics, alerts, bounded retries, and reconciliation; never emit a `DURABLE` log event prior to durable acknowledgement.

## 9. Tracing, metrics, SQL, queues, and log collectors

### 9.1. Trace context is not a token transport

Distributed tracing follows requests across gateways, auth services, PDPs, DBs, and workers. Because spans are often exported to observability vendors and retained long-term, span attributes must also obey **no secrets in logs**.

Generally useful attributes:

```json
{
  "service.name": "documents-api",
  "http.request.method": "GET",
  "http.route": "/tenants/:tenantId/documents/:documentId",
  "http.response.status_code": 403,
  "authz.action": "document:read",
  "authz.decision": "DENY",
  "authz.reason_code": "OBJECT_PERMISSION_MISSING",
  "authz.policy_version": "v12"
}
```

These are **illustrative attribute names**; `authz.*` attributes are defined by internal app convention. Avoid:

```text
http.request.header.authorization
http.request.header.cookie
http.response.header.set-cookie
url.full (when holding sensitive tokens/queries)
http.request.body
exception.message (when libraries may embed secrets)
rpc.request.payload
db.query.parameter_values
```

Auto-instrumentation is not guaranteed safe out of the box. Inspect actual SDK/exporter versions and header/body capture settings, not just hand-written code.

### 9.2. OpenTelemetry: enforce boundaries before export

```text
API/SDK instrumentation
    -> Span attributes / logs / events (bounded at source)
    -> Local exporter / collector processor (extra filter/redact)
    -> Queue / vendor observability
    -> Search index / dashboard / alert / export
```

Collector filters help strip known fields before vendor export, yet **cannot replace preventing secret attributes at the producer**. If a secret entered span memory, debug exporters, or agent spools, downstream sanitization cannot erase earlier copies.

Never put bearer tokens into `baggage` or custom trace headers to "pass user identity" between services. Baggage propagates downstream, into logs, and to external vendors. Use protected authentication/delegation protocols verified by the receiver instead.

### 9.3. Metrics: cardinality and secrets

A metric must never carry:

```text
authorization_denied_total{
  token="Bearer ...",
  email="lan@example.test",
  resource_id="D42",
  session_id="session-secret"
}
```

It both leaks secrets/PII and creates **high cardinality** that drives up costs and degrades performance. Record instead:

```text
authorization_decisions_total{
  service="documents-api",
  action_class="read",
  effect="DENY",
  reason="OBJECT_PERMISSION_MISSING"
}
```

Reason codes and action classes should be **finite enums**. To inspect an individual request, query an RBAC/tenant-scoped audit store using server-generated request IDs; never use metric labels as a substitute audit index.

### 9.4. DB bind values, prepared statements, and driver logs

SQL systems have multiple logging points:

| Point | Risk | How to manage |
| --- | --- | --- |
| ORM query logger | Prints `email`, `api_key`, `password_hash` params | Disable value/raw-query logging on sensitive paths; use `queryName` |
| Driver exception | Error embeds SQL literals/connection URL | Map to safe error class and trace ref |
| DB server slow query log | May record statements with secret literals | Use prepared statements; review settings and query patterns |
| Query tracing/APM | Span logs `db.statement` with bind values or raw SQL | Restrict attributes per policy |
| Migration logs | SQL creates roles/credentials or secrets | Never echo secrets; use secret manager |
| Connection string diagnostics | URI embeds username/password | Log only credential-free cluster alias/ID |

Never log raw DSNs, as `postgres://user:password@host/db` embeds credentials. TLS connections or disk encryption do not make logging DSNs acceptable.

### 9.5. Consumer/producer logging should use integrity-backed IDs

When a message broker hits a deserialization error:

```text
BAD:
  "failed event: { entire raw payload, headers, authorization, ... }"

SAFE:
  event="messaging.decode_failed"
  source="invoice-events"
  messageRef="msg_812" (verified or server-generated)
  schemaVersion="invoice-v2"
  errorClass="SCHEMA_VALIDATION_FAILED"
  payloadSizeClass="MEDIUM"
```

If `messageRef` comes from an untrusted producer header, label it `untrustedMessageRef` or use broker/gateway-assigned IDs. Never let attackers forge `tenantId` in messages and log it as the job's verified tenant. Workers may record payload integrity/producer authz metadata without logging raw credentials.

### 9.6. Audit writers and business transactions

A permitted business commit can write a **safe-metadata outbox event** inside the same transaction to guarantee audit durability. For a DENIED request whose business transaction rolls back, never put **mandatory denial audits** inside that rolled-back transaction and assume they persisted.

```text
DENY before effect:
  PEP blocks
  -> safe denial event into independent durable audit channel

PERMIT and business commit:
  transaction writes data + safe audit outbox event atomically
  -> dispatcher sends event with idempotent eventId
```

An outbox event's JSON `payload` **can still hold secrets** if a developer sets `payload = req.body`. Outboxes provide durability, not automatic sanitization. Store only **audit-safe schemas**, and control outbox/broker read access, retention, and retry diagnostics.

### 9.7. Secret manager system logging

When IAM/KMS/secret managers return errors, never log `secretValue` or credential documents. Sufficient fields:

```json
{
  "event": "secretmanager.access_failed",
  "service": "payout-worker",
  "secretRef": "payout-provider-key-v4",
  "operation": "READ_SECRET",
  "reasonCode": "PERMISSION_DENIED",
  "policyVersion": "iam-policy-v7",
  "requestRef": "req_742"
}
```

In this example, `secretRef` is a **classified logical alias permitted in logs per policy**; in some organizations even secret names/paths are sensitive and need masking. Never log raw KMS ciphertexts, secret JSONs, private keys, or key material even on permission errors.

## 10. Access control, retention, and log infrastructure

### 10.1. A log store is also an authorization-protected resource

Apply the model:

```text
subject: security analyst / SRE / support / tenant auditor
action: logs:search | logs:read | logs:export | logs:delete
resource: audit event, index, export artifact
context: tenant, purpose, incident ticket, time, classification
```

A support agent holding `logs:read-summary` does not automatically hold `logs:read-security-detail` or access to T2 events. Nor may a platform admin arbitrarily pull raw logs containing all customer data outside audited break-glass workflows.

### 10.2. Reference permission matrix

| Role | Allowed | Forbidden / restricted |
| --- | --- | --- |
| Application runtime | Append safe events via writer | Search/delete/update event history |
| SRE on-call | View metrics, safe service diagnostics | Tokens/PII/raw payloads, bulk exports |
| Security analyst | Query denied events per incident/scope | Out-of-scope reads or ad-hoc sharing |
| Tenant auditor | View only T1-scoped audit summaries/events | Tenant T2, platform-level secrets |
| Audit pipeline service | Ingest/index/retain per contract | Unilaterally bypassing tenant policies |
| Compliance retention worker | Execute approved retention/redaction | Arbitrary deletions or disabling audit logging |
| Break-glass operator | Emergency access with ticket/MFA/time limit | Unaudited or purposeless usage |

**Not logging secrets** limits damage if a reader is compromised, yet logs still carry sensitive security metadata/PII. Enforce least privilege, MFA, purpose binding, time-bound access, tenant filters, and audit `logs:export` itself.

### 10.3. RLS, field-level policies, and search indexes

If audit events sit in PostgreSQL, RLS can filter by tenant/role, keeping in mind events may hold an **untrusted requested tenant**. An attacker requesting `/tenants/T2` must not push events into an index T2 views as genuine T2 activity. Separate verified tenants from requested tenants, and scope partitions/ACLs by authoritative sources.

When data syncs to Elasticsearch/OpenSearch, SIEMs, or warehouses, **source database RLS does not automatically propagate to replicas**. Index/search filters, export APIs, alert dashboards, and warehouses require independent enforcement.

### 10.4. Retention must be purpose-driven

Separate:

- Security audits needing sufficient duration for operational/legal obligations, with safe schemas and access controls.
- Debug application logs typically using shorter TTLs due to dense correlatable metadata.
- Aggregated trend metrics containing no tokens/PII.
- Incident evidence with dedicated legal holds/chain-of-custody during incidents.
- Backups, replicas, object storage, dead-letter queues, and vendor exports whose separate retention must be inventoried.

Never keep debug logs "forever" just in case they help future troubleshooting. Any retention extension or third-party log forwarding needs privacy, security, data residency, and purpose reviews.

### 10.5. Transport, encryption, and access auditing

Use TLS/mTLS or protected channels across producer–collector–broker–sink per architecture; apply encryption at rest with key management; restrict collector/index operator access. Remember **encryption never replaces suppression**: anyone authorized to read dashboards or exports still sees plaintext after decryption.

Track who searches, views, exports, or shares security audit records. Never log the raw secrets of log readers into the audit-access event itself; log an authenticated operator reference, action, scope, ticket, and outcome.

### 10.6. Data loss prevention and secret scanning

Deploy rules/detectors for recognizable patterns:

```text
Authorization: Bearer ...
Cookie: ...
-----BEGIN PRIVATE KEY-----
client_secret=...
api_key=...
URL tokens like reset/verify/invite/download
```

**Never rely solely on regexes**: secrets may lack prefixes, be encoded/split, or sit inside structured objects, and false positives can be high. Secret scanning acts as **supplementary detection and investigation**. When a scanner fires, **never echo the secret in alerts, tickets, or Slack**; report only type, source, event reference, and severity.

### 10.7. What if the log pipeline fails?

A broken logger must never result in:

```text
catch (err) { return PERMIT; }
logger.failed -> skip authentication/policy
logger.failed -> serialize entire req "for troubleshooting"
```

For high-risk actions where durable audit is mandatory, never commit without satisfying the audit contract. On denials, the PEP still blocks even when the sink fails; emit gap metrics/alerts and use approved fallbacks if defined. **Never claim every denial was saved** during a total sink outage, and never convert an audit failure into a grant.

## 11. When a secret was accidentally logged: treat it as a security incident

If access tokens, refresh tokens, session cookies, private keys, or password reset links appear in production logs, **never simply delete one dashboard line and declare it safe**. Copies may live in log agents, collectors, queues, indexes, object storage, alerts, tickets, exports, backups, or vendor caches.

### 11.1. Prioritized response workflow

1. **Verify and scope minimally:** secret type, producer source, time window, affected services/tenants, reader exposure, and receiving sinks. Avoid pasting raw secrets into chats/tickets.
2. **Stop new leaks:** disable serializers/raw header capture or roll back offending code/config. Keep logging only via schema allowlists. Never disable authn/authz gates.
3. **Revoke/rotate exposed credentials:** revoke refresh tokens, rotate API keys/secrets, invalidate sessions where supported, rotate signing keys per runbook; for unrevocable access tokens, evaluate TTL/scope and containment.
4. **Restrict visibility and halt spread:** tighten index/export access, stop unnecessary forwarding, check replicas and vendor shares, while preserving investigative evidence per policy.
5. **Audit for unauthorized access/actions:** correlate safe audit metadata, actor/session/credential record references, timestamps, and anomalous usage. Never assume "no strange logins seen" proves zero exploitation.
6. **Remediate storage and notifications:** locate copies, assess retention, purge/reindex where possible, and fulfill compliance/privacy notices. Purge/anonymize per approved procedure without destroying required incident evidence.
7. **Prevent recurrence:** add regression tests, lint/code review rules, safe logging/tracing configs, detectors, and re-verify export/dashboard permissions.

This is an **illustrative order**; when an exposed secret can immediately cause severe side effects, **revocation/rotation and access isolation take urgent priority** alongside tracing the leak source.

### 11.2. Severity depends on secret type and scope

| Exposed secret | Potential risk | Initial response |
| --- | --- | --- |
| Active session cookie | Session hijacking while valid | Invalidate/rotate session; review session activity |
| Refresh token | Minting new access tokens | Revoke token family/rotation per design |
| Access token | Resource access within scope/lifetime | Revoke if supported; limit lifetime; monitor abuse |
| Long-lived API key | Calling APIs as service/client identity | Rotate, disable old key, audit quota/usage |
| OAuth authorization code | Replayable in flow while valid | Investigate flow; invalidate if provider supports |
| Password reset/magic link | Account takeover while link is valid | Invalidate token; force re-issuance |
| OTP/TOTP seed/recovery code | Weakens or bypasses MFA factor | Reset enrollment/recovery codes; heighten monitoring |
| Private signing key | Forging tokens/signatures | Rotate key and evaluate all signed tokens/issuers |
| Pre-signed export URL | Data download until expiration | Revoke artifact/grant, restrict download, check access |

Not every logged API token gets abused, yet losing control over it via logs is a **serious security event**. Never leave credentials active merely because an access token "will expire soon" if its scope and access level pose severe impact.

### 11.3. Why "deleting in SIEM" may fall short

```text
Application stdout
  -> node/container log file
  -> log agent buffer
  -> message broker/retry/DLQ
  -> central index + alert
  -> SIEM + search cache + snapshot/backup
  -> support export/ticket/notification
```

Secrets can be read at **any stage**, so containment and removal must address every layer. No single universal `DELETE FROM logs` command wipes every replica. Moreover, immutable/WORM stores forbid immediate deletion, making **credential revocation and access isolation** paramount.

### 11.4. Writing incident tickets without the secret itself

Good ticket:

```text
Incident: SECRET_EXPOSURE_IN_LOGS
Secret class: REFRESH_TOKEN
Affected service: auth-api
Observed window: 2026-11-28 10:00–10:15 UTC
Detected source: request error serializer
Affected sink refs: log-index-4 / broker-topic-2
Secret values: NOT COPIED
Revocation status: IN_PROGRESS
Containment status: header capture disabled
Follow-up: verify vendor copies / run regression tests
```

**Never** paste tokens or passwords into tickets, emails, Slack, dashboard screenshots, or pull requests to "prove the bug". If byte-level forensics are truly necessary, use a restricted forensic vault and approved secure exchange channels.

### 11.5. Maintaining clean audits during key rotation

During key/token rotation, audits must still record **who requested rotation, which actor/service executed it, which credential record changed, status, policy, and timestamp**. Never log old or new key values or secret manager responses. For revoked tokens, safe audit references enable investigation without keeping raw tokens for comparison.

## 12. Test matrix: ensuring secrets never enter logs

Testing only the formatter/logger at the unit level misses proxies, APMs, ORMs, error handlers, exporters, and vendor SDKs. Test **from entry point to sink** using **synthetic, non-production credentials** in an isolated test environment.

| Category | Scenario | Expected outcome |
| --- | --- | --- |
| Request headers | `Authorization: Bearer TEST_ONLY...` present | Absent from app/collector/SIEM logs |
| Request headers | Session cookie in request | Never logs raw `Cookie` |
| Response headers | Login/refresh response sets `Set-Cookie` | Never logs raw cookie |
| Authn deny | Invalid token signature | `AUTH_TOKEN_INVALID`, never dumps compact JWT |
| Authn deny | Expired token | Logs reason; never logs token |
| Authn deny | Forged JWT `sub=admin` | Never records `verifiedSubjectRef=admin` |
| Authn permit | Valid JWT for Lan | Logs safe subject ref; never logs claims/token body |
| Password login | Body contains password | Never logs password from request/validation/error |
| Password reset | Link has reset token in query | Route template; never logs raw URL |
| Magic login | Token embedded in path segment | Route template; never logs token segment |
| MFA verification | Wrong OTP | Logs `MFA_VERIFICATION_FAILED`, never logs OTP |
| MFA enrollment | TOTP seed/QR payload | Never logs seed, OTP, or provisioning URI |
| Recovery codes | User regenerates codes | Never logs codes; event/outcome only |
| API key creation | One-time raw key returned | Never logs response body/key |
| API key verification | Invalid key | Never logs prefix/hash/raw key without policy |
| Client secret | OAuth token exchange failure | Never logs `client_secret` |
| OAuth callback | Redirect carries `code`/`state` | Never logs raw URL/query |
| PKCE | `code_verifier` in token exchange | Never logs verifier |
| OIDC | ID token has email/claims | Never logs JWT or full claims |
| CSRF | Invalid verification token | Logs verification outcome, no raw token |
| Webhook | Invalid signature header | Logs signature status, no signature secret |
| Signed URL | Failed export/download link | Never logs signature/query capability |
| GraphQL | Variables hold password/OTP | Never logs query variables/raw errors |
| GraphQL denied field | HTTP 200, nested field DENY | Audits action/reason; never logs field value |
| WebSocket | Message holds token | Logs type/event ref only |
| Mobile crash | Login state holds token | SDK breadcrumbs/extras redacted |
| Browser console | Debugging auth response | Never logs access/refresh tokens |
| Session replay SDK | Login/MFA forms | Sensitive inputs excluded from capture |
| Reverse proxy | Access log request URI | Route template or sanitized path; no query secrets |
| CDN/WAF | Edge trace body/header capture | Stores no tokens/raw signed URLs |
| APM span | Auto HTTP instrumentation | No sensitive authorization/cookie/url.full |
| Trace baggage | Client sends credential in baggage | Rejected/stripped; neither propagated nor logged |
| Exception | HTTP client error keeps request config | Safe error class only, no raw config |
| Nested error cause | Error chain carries token | Cause never serialized raw |
| ORM | Query updating password/API key | Never logs SQL bind values |
| DB server | Slow query with literal credential | Config/query patterns prevent raw logging |
| Connection diagnostics | DSN contains `user:pass@host` | Logs cluster alias, never DSN |
| Queue retry | Message has sensitive payload | Logs jobRef/attempt/errorClass, no payload |
| DLQ console | Operator views failed message | Restricted access; exposes no secrets |
| Worker | Job with embedded credential | Never logs raw payload/context |
| Secret manager | Key read denied | Logs logical ref + reason, no value |
| KMS | Signing/encryption failed | Never logs key material/ciphertext |
| Unknown field | Body has `customToken` | Allowlist drops field at source |
| Nested JSON | Deep `metadata.auth.secret` | Unknown nested fields excluded from logs |
| Array | Request list puts token in item 2 | Never logs raw array |
| Alias/casing | `apiKey`/`API_KEY`/`X-Api-Key` | Does not rely solely on a denylist |
| Structured logger | Developer calls `logger.info({req})` | Caught by lint/test review; banned in prod |
| Third-party logger | SDK serializes request object | Integration test inspects raw sink and config |
| Log injection | Header has newline + fake `PERMIT` | Escaped/truncated; creates no forged events |
| High-cardinality metric | Label holds raw session/token/resource | Labels rejected/prevented |
| Reused request ID | Client injects malicious `X-Request-Id` | Trusted normalized server ID used |
| Tenant spoofing | Header `X-Tenant-Id:T2` | Never logged as `verifiedTenantRef` |
| PDP deny | Resource outside ACL | Safe reason/policy/version; no secret/resource body |
| PDP timeout | Error embeds PIP URI/credential | `INDETERMINATE` and safe failure class |
| Audit sink reject | Unknown field `Authorization` | Safely quarantined/rejected; never logs rejected payload |
| Audit sink unavailable | Mandatory high-risk audit | Fails closed; never dumps request to retry |
| Audit duplicate | Broker delivers event twice | Deduplicated by event ID; no raw payload retained |
| Search index | Audit event indexed | Exact schema; zero credential fields |
| Dashboard | Support views metadata only | No raw logs beyond field/tenant scope |
| Export | Analyst exports CSV from logs | Permission + field policy; zero secrets |
| Alerts | Scanner detects token-shaped data | Alert includes only event ref/class, no token |
| Retention | Log exceeds TTL | Purged per policy; replicas/backups verified |
| Rotation | Exposed secret rotated | Neither old nor new secret in incident log |
| Cross-environment | Production logs shipped to staging | Blocked or intentionally sanitized/scoped |
| Policy release | Logger SDK upgraded | Regression test checks sink outputs |
| Load | Thousands of 401/403 responses | No spike in secret capture or log storms |
| Partial batch | One item denied in bulk call | Audits outcome; never logs full item payloads |
| Impersonation | On-behalf-of user | Separates actor/represented subject; no raw delegation token |
| Grant revoked | Old request denied | Logs relevant grant/version ref, no access token |

### 12.1. Unit tests with synthetic secrets

Inject **fake non-production markers** into request headers/bodies and inspect the **actually serialized string**:

```ts
// Pseudocode test runner. Tokens are synthetic test-only strings.
const synthetic = {
  authorization: "Bearer TEST_ONLY_NON_REAL_ACCESS_TOKEN_123",
  cookie: "__Host-session=TEST_ONLY_NON_REAL_COOKIE_456",
  password: "TEST_ONLY_NON_REAL_PASSWORD_789",
  refreshToken: "TEST_ONLY_NON_REAL_REFRESH_TOKEN_987",
  signedUrl: "/download/EXP-42?sig=TEST_ONLY_NON_REAL_SIG_654",
};

const safe = buildAuthzAudit({
  serverEventId: "audit_100",
  serverRequestRef: "req_742",
  now: new Date("2026-11-28T12:00:00.000Z"),
  verifiedScope: trustedTestScope,
  decision: trustedTestDecision,
  routeTemplate: "GET /tenants/:tenantId/documents/:documentId",
  enforcement: "BLOCKED",
});

const serialized = JSON.stringify(safe);
for (const value of Object.values(synthetic)) {
  expect(serialized).not.toContain(value);
}
expect(serialized).not.toContain("Authorization");
expect(serialized).not.toContain("Cookie");
expect(serialized).not.toContain("refreshToken");
expect(safe.action).toBe("document:read");
```

This tests the **allowlist builder**, not middleware/proxy safety. Add tests running through **logger serializers, HTTP instrumentation, collectors, brokers, and search indexes**. Always use **synthetic fake values**; never put real credentials into test fixtures or CI output.

### 12.2. Full-pipeline integration tests

```ts
// Pseudocode test executed in an isolated integration environment.
const sentinel = "TEST_ONLY_SECRET_SENTINEL_Z9";

await apiTestClient.post("/auth/login", {
  username: "test@example.test",
  password: sentinel,
});
await apiTestClient.get("/tenants/T1/documents/D42", {
  headers: {
    Authorization: "Bearer " + sentinel,
    Cookie: "__Host-session=" + sentinel,
  },
});

// Wait for audit ingestion per finite timeout/durable ack contract.
await testLogPipeline.waitForIngestion({ timeoutMs: 5_000 });

const captured = await testLogPipeline.readAllTestSinks({
  includeAppStdout: true,
  includeCollectorSpool: true,
  includeBroker: true,
  includeSearchIndex: true,
  includeTraceExport: true,
});

for (const sink of captured) {
  expect(sink.serialized).not.toContain(sentinel);
}
```

Test helpers are **illustrative** and not built-in. If a sink cannot be read directly in tests, verify its configuration or technical evidence accordingly—**never mark PASS simply because it wasn't observed**. This is also why you should never inspect only one downstream system.

### 12.3. Verifying side effects and truthful audits

For denied requests, besides confirming no secrets leaked, assert:

```ts
const beforeResource = await fixture.readDocument("D42");
const beforeJobs = await fixture.countExportJobs();

const response = await apiAs("usr_viewer").delete(
  "/tenants/T1/documents/D42"
);
expect([403, 404]).toContain(response.status);
expect(await fixture.readDocument("D42")).toEqual(beforeResource);
expect(await fixture.countExportJobs()).toBe(beforeJobs);

const denyAudit = await fixture.findAuditByRequest(response.body.requestRef);
expect(denyAudit.decision).toBe("DENY");
expect(denyAudit.enforcement).toBe("BLOCKED");
expect(JSON.stringify(denyAudit)).not.toContain("TEST_ONLY_SECRET");
```

Returning 403 is **not enough** if a job was enqueued or the DB committed before PEP blocked. Logs **must never record `BLOCKED` when real side effects occurred**; any mismatch requires fixing the enforcement flow.

### 12.4. Fault injection and regression suite

Simulate failures:

1. PDP/PIP timeout, 503 response where HTTP client exception retains request config.
2. Auth provider returns malformed JWT/token response and middleware attempts to log the object.
3. Collector offline; retries/DLQ receive identical audit events.
4. Logger SDK changes serializer/field capture after an upgrade.
5. Data-access layer throws SQL error containing bind values.
6. Worker crashes mid-retry, logging an unparsed message.
7. GraphQL resolver denies a nested field inside HTTP 200.
8. SIEM scanner flags a synthetic marker and triggers alerts/tickets.
9. User-Agent/`X-Request-Id` contains newlines or Unicode/control chars.
10. Session replay/mobile crash SDK captures form input during login/MFA.

For each case, verify **no secrets**, **accurate authorization decisions**, **no unauthorized side effects**, **accurate audit outcomes**, **no log injection**, and **no debug fallback dumping raw payloads**.

## 13. Scenario exercise: API denies properly while logs leak permissions

### 13.1. Context

A multi-tenant SaaS system has:

- **T1:** Lan is an editor authorized to read document D42.
- **T2:** Binh is a viewer outside tenant T1.
- API uses JWT access tokens and refresh tokens via a session flow.
- PEP checks `document:read` by tenant, RBAC, and ACL; unauthorized requests are denied.
- Logs ship from API containers to collector, broker, and SIEM; support agents can read safe application logs.
- A new developer adds:

```ts
app.use((req, res, next) => {
  logger.info({ headers: req.headers, url: req.originalUrl });
  next();
});

app.use((err, req, res, next) => {
  logger.error({ err, request: req });
  return res.status(500).json({ code: "INTERNAL_ERROR" });
});
```

Events unfold:

```text
09:00:00 Lan GETs T1/D42 with a valid access token.
09:00:01 Lan's request logs the full Authorization header.

09:01:00 Binh GETs T1/D42 with his own token; PDP DENIES and returns 404.
09:01:01 Error handler logs Binh's raw request.

09:02:00 Support user views log dashboard to investigate Binh's 404.
09:02:30 Support user accidentally sees Lan's token from 09:00:01.

09:03:00 A refresh token API call fails; HTTP client exception
         holds response/config containing the refresh token.

09:04:00 Ops adds a SIEM regex to mask "Authorization".
         Yet container logs, collector buffers, and exception configs
         already captured the token before SIEM redaction ran.
```

### 13.2. Questions

1. Does the PEP returning `404` to Binh prove the system is secure? Why or why not?
2. How does Lan's exposed token in logs impact RBAC/ABAC and tenant isolation?
3. Why did adding an `Authorization` masking regex at the SIEM at 09:04 fail to resolve the whole incident?
4. Should we log unsigned `JWT header.payload` segments for debugging?
5. When a token is invalid, may we record its unverified `sub` into `verifiedSubjectRef`?
6. What data suffices to audit Binh's `document:read DENY` decision?
7. Why is `req.originalUrl` dangerous even though it contains no body?
8. If Binh's request was denied after the controller already enqueued an export job, should audits log `BLOCKED_BEFORE_EFFECT`?
9. Once Lan's token may have been exposed, what steps besides deleting logs are required?
10. If a T2 auditor is allowed to read security summaries, may they view Lan/T1's tokens or correlation details?

### 13.3. Answers

| # | Answer and explanation |
| --- | --- |
| 1 | **No.** The API denied one request properly, yet logging Lan's token lets log readers call APIs as Lan while the token remains valid; this is a credential exposure path |
| 2 | Anyone holding a valid bearer token exercises Lan's permissions within its scope/lifetime, exceeding support's `logs:read` grant; RLS/ACLs still check Lan, unaware the bearer token was stolen |
| 3 | Downstream regexes scrub only one copy after apps, containers, agent buffers, and brokers already held the secret—ignoring nested configs, queries/paths, signed URLs, and other keys |
| 4 | **Not by default.** Unverified JWT headers/payloads can be forged and carry sensitive PII/claims; for identity, use the verified principal ref from the authn layer |
| 5 | **No.** `sub` from an invalid-signature JWT is attacker-controlled data; record verified subject `null` with reason `AUTH_TOKEN_INVALID` |
| 6 | Safe request ID, route template, verified actor/client ref, allowed verified tenant/resource refs, action, policy ID/version, decision `DENY`, reason `OBJECT_PERMISSION_MISSING`, enforcement/status—no bearer token needed |
| 7 | `req.originalUrl` includes raw paths and query strings; reset/magic/invitation/signed URLs can embed bearer capabilities in both paths and queries |
| 8 | **No.** Enqueueing a job is a side effect; record the true outcome/mismatch and fix the PEP/transaction guard instead of hiding the bug behind 403/404 |
| 9 | Stop header capture, assess/revoke/rotate affected tokens, inspect copies/log readers, check for anomalous usage, restrict SIEM access, and add regression tests |
| 10 | **No.** Audit/log stores must enforce tenant/field-level authorization; permission to read security summaries grants neither tokens nor another tenant's data |

### 13.4. Rewriting middleware with an allowlist

A cleaner design:

```ts
// Pseudocode assuming router has resolved the route template.
app.use((req, res, next) => {
  const started = monotonicClock.now();
  res.on("finish", () => {
    accessLogger.info({
      event: "http.request.completed",
      requestRef: req.trustedRequestRef,
      method: req.method,
      routeTemplate: safeRouteTemplateFromRouter(req),
      responseStatus: res.statusCode,
      durationMs: monotonicClock.sinceMs(started),
    });
  });
  next();
});

app.use((err, req, res, next) => {
  diagnosticLogger.error({
    event: "http.request.failed",
    requestRef: req.trustedRequestRef,
    routeTemplate: safeRouteTemplateFromRouter(req),
    errorClass: mapErrorToSafeClass(err),
  });
  return res.status(500).json({
    code: "INTERNAL_ERROR",
    requestRef: req.trustedRequestRef,
  });
});
```

`monotonicClock`, `safeRouteTemplateFromRouter`, and `mapErrorToSafeClass` are pseudocode helpers. Error handlers must follow framework contracts and avoid sending a second response if headers were already sent; in Express, match the version's error-middleware signature. Crucially, **never pass `req.headers`, `req.body`, `req.originalUrl`, or raw `err` into loggers**.

Write tests for login/refresh/OAuth callback routes proving this middleware logs no credentials, and verify 401/403/404/500 responses never "debug-log" raw payloads.

### 13.5. Extension exercise: administrative role grants

Switch the action to `role:assign`:

```text
Lan is allowed to propose granting the editor role to An in tenant T1.
Binh (reviewer) must approve the role grant.
The endpoint uses a cookie session and CSRF token.
A denied request tries setting requestedRole=platform_admin.
```

Decide which fields require auditing:

- Verified requester ref, reviewer ref (if any), tenant, target subject ref, action, desired role class, policy version, SoD, reason, and outcome.
- Never log raw session cookies, CSRF tokens, full invitation/password-reset links, or MFA codes.
- If the desired role is disallowed, audit `ROLE_CEILING_EXCEEDED` without exposing tokens or the tenant's full role graph.
- If a job is denied in a worker, audit **worker identity** and trusted job ref separately; never claim Binh ran the worker with his session.

In a concrete product, **desired role** can also be sensitive security metadata; log only enum/role classes permitted by audit read controls, and omit them from public errors if they expose privilege structure.

## 14. Implementation checklist for Not logging secrets

### 14.1. At log sources

1. **Inventory:** list entry points and loggers: HTTP, ORM, OAuth, sessions, queues, GraphQL, WebSockets, mobile, proxies, APMs, SIEMs.
2. **Schema allowlists:** build fresh audit/access events from approved fields rather than passing raw requests/responses/errors.
3. **Token suppression:** exclude bearer/access/refresh tokens, cookies, passwords, OTPs, recovery codes, private keys, client secrets, and webhook signing material.
4. **URL safety:** log route templates, never raw URLs/queries/path segments holding capabilities.
5. **Authoritative identity:** pull verified subjects from authentication/IAM; never extract `sub` from invalid tokens.
6. **Decision metadata:** preserve accurate actions, resource/tenant refs, policy IDs/versions, reason codes, and enforcement outcomes.
7. **Error safety:** never dump HTTP client configs, exception causes, SQL literals/bind values, or secret-bearing stack traces.
8. **Field-level privacy:** object/resource/tenant refs may also need pseudonymization and scoping to avoid PII exposure.

### 14.2. In instrumentation and pipelines

9. **HTTP/proxy logging:** disable raw header/body/query capture; check both `Cookie` and `Set-Cookie`.
10. **Tracing:** restrict span attributes, events, exceptions, baggage, and SDK session replays; never propagate credentials as telemetry.
11. **Metrics:** use low-cardinality enums; never put token/session/user/resource IDs in labels.
12. **Collector redaction:** use as defense in depth, never as the sole control.
13. **Schema enforcement:** reject unknown keys and nested payloads at the audit sink without logging raw rejected events.
14. **Least privilege:** writers are append-only; readers/exporters require tenant/field/purpose authorization.
15. **Retention:** set distinct TTLs for audits, debug logs, traces, metrics, spools, brokers, backups, and vendor exports.
16. **Encryption:** TLS and at-rest encryption plus key management; still suppress credentials at the source.
17. **Durability:** route DENY/COMMIT audits properly; outboxes/retries/idempotency hold no raw requests; never claim durability before ACK.

### 14.3. Testing and incident response

18. **Test synthetic secrets:** inject fake markers and inspect serialized outputs at sources and all sinks.
19. **Test error paths:** 401/403/404/500, PDP/PIP timeouts, OAuth token exchanges, SQL errors, queue retries, and GraphQL nested fields.
20. **Test upgrades:** verify new SDK/logger/collector/proxy versions do not re-enable raw capture.
21. **Code review/lint:** catch `console.log(token)`, `logger.info(req)`, and `logger.error(err)` with sensitive objects.
22. **Detection:** scanner rules/alerts report class/event reference without echoing secrets in notifications.
23. **Incident response:** on exposure, stop writes, revoke/rotate, control copies, investigate misuse, purge per policy, and add regression tests.
24. **Side-effect audits:** PDP DENY must block DB/job/external effects; loggers must never falsify enforcement outcomes.

### 14.4. Common misconceptions

| Misconception | Reality |
| --- | --- |
| "Logs are internal, so logging tokens is fine." | Logs have many readers, vendors, and copies; tokens become live access |
| "Logs are encrypted at rest, so secrets are safe." | Authorized dashboard readers/exporters see plaintext, and upstream buffers still hold secrets |
| "Hashing JWTs makes logging them safe." | Fingerprints can still be sensitive and link sessions; use only with threat model/policy |
| "Regex masking Authorization is enough." | Cookies, Set-Cookie, URLs, OAuth, nested errors, and mobile/proxies still leak |
| "Logging only on 403/500 is harmless." | Error paths often capture raw tokens/reqs, and attackers can trigger errors |
| "Log JWT claims to see who called." | Invalid tokens can forge claims; use verified identity |
| "Not logging secrets means no audit trail." | Safe audit metadata still explains actor/action/resource/policy/decision |
| "A PERMIT request lets us log the response body." | User data permissions do not transfer to log readers |
| "Passing access tokens in trace baggage is convenient." | Baggage propagates and exports everywhere; use dedicated auth protocols |
| "Deleting one line in SIEM closes the incident." | Secrets remain in stdout, collectors, brokers, exports, and backups |
| "Skip authorization if the audit writer fails." | Logging outages never grant access; fail closed per contract |
| "A logged DENY decision guarantees zero side effects." | Verify PEP control flow, transactions, and actual queue/outbox behavior |

### 14.5. Key takeaways

- **Secrets are data that can grant privileges or weaken controls**, including tokens, cookies, keys, OTPs, recovery codes, and capability URLs. PII/security metadata also needs minimization even when not a secret.
- **Never feed raw requests, responses, exceptions, SQL params, queue payloads, or trace baggage to loggers.** Log only reviewed event schemas.
- **Allowlisting at the source** is the primary defense; serializer/collector redaction, scanners, encryption, and access control are supporting layers.
- **Authorization audits remain complete** using verified actor/action/resource/tenant/policy/decision/reason/enforcement and request IDs without bearer tokens.
- **Every log copy needs proper permissions and retention**: frontend crashes, gateways, APMs, brokers, SIEMs, dashboards, exports, and backups.
- **If a secret is logged, treat it as an incident**: stop the source, revoke/rotate, assess misuse, and remediate all copies instead of deleting from one dashboard.
- **Never turn logger errors into PERMIT**, and never mistake a logged DENY event for proof that side effects were blocked.

**Conclusion:** A strong authorization system must both **block unauthorized requests** and **record accurate evidence** for inspection and investigation. The best protection is not "carefully hiding tokens inside logs", but **never putting tokens into logs in the first place**, retaining only verified, minimal information essential for auditing.
