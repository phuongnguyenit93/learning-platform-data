# Secure configuration review: auditing framework settings to reduce injection risk

> **Chapter:** Framework operations  
> **Lesson:** Secure configuration review  
> **Module:** `SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION` — exploring injection vulnerabilities where untrusted data is interpreted as commands, queries, or executable syntax. Topics cover SQL/NoSQL, OS commands, LDAP, XPath, templates, XSS, and prompt injection, alongside parameterization, output encoding, testing, and context-aware defense.

## Learning objectives

After this lesson, readers can:

1. Distinguish **framework secure configuration**, **secure application code**, and **infrastructure controls**, without treating any single layer as a full substitute for the others.
2. Inventory configurations affecting the path of untrusted data: reverse proxy → request parser → schema validator → authorization → interpreter → response.
3. Read **effective configuration** in the actual runtime environment, accounting for precedence across env variables, flags, config files, code defaults, gateways, and deployment policies.
4. Inspect parsers, decoding, content types, body/depth limits, duplicate keys, URL canonicalization, and forwarded headers.
5. Review template/HTML configuration, CSP, Trusted Types, cookies, sessions, CORS/CSRF, secure headers, and appropriate escaping rules.
6. Audit SQL/ORM, NoSQL, LDAP/XPath, XML/XXE, deserialization, OS commands, file uploads, and URL fetches against the right trust boundaries.
7. Identify configuration differences across local, CI, staging, production, and across multiple replicas/regions.
8. Design **negative tests** proving invalid input is blocked **before sinks and side effects**, rather than checking HTTP 4xx/5xx alone.
9. Establish workflows for code/config review, policy-as-code, regression testing, rollout, monitoring, and controlled recovery.
10. Write findings and checklists applicable across common frameworks without blindly trusting a single flag or middleware.

## 1. What is secure configuration review?

**Secure configuration review** is verifying the settings **actually in effect at runtime** against the application's threat model, design principles, and operational requirements.

Example questions:

- How many bytes does the framework accept for a JSON request?
- When JSON contains unknown or duplicate fields, how do the parser and validator handle them?
- Does the API trust the `X-Forwarded-For` header from every client?
- When the policy service times out, is the action denied or still executed?
- Do HTML templates autoescape? Are there callsites bypassing it via `safe`/raw HTML?
- Does the XML parser allow reading external entities and DTDs?
- Does the service's DB role hold DDL/admin privileges beyond what it needs?
- Are debug, logging, or stack-trace environment variables enabled in production?
- Does the running container's configuration match what was reviewed in Git?
- When config is malformed or missing, does the service **fail closed** or fall back to permissive values?

What is reviewed is not merely a config file: it is **how frameworks, middleware, libraries, and deployment combine** to determine behavior when receiving untrusted data.

## 2. Configuration cannot replace secure source code

An app might:

- Disable debug mode.
- Enable security headers.
- Enforce body size limits.
- Sit behind a WAF and CDN.
- Enable an ORM and CSP.

Yet still suffer from SQL injection if it uses:

```python
sql = "SELECT * FROM users WHERE name = '" + name + "'"
cursor.execute(sql)
```

Conversely, an application using SQL prepared statements that still enables XML external entity resolution or writes secrets to logs is not secure either.

**Layers complement each other**:

| Layer | Primary job | Does not guarantee by itself |
|---|---|---|
| Framework configuration | Parsers/limits/cookies/errors/middleware | Does not automatically parameterize raw SQL |
| Application code | Schemas, authz, safe query and output APIs | Does not automatically isolate filesystem/network |
| Database/OS policy | Least privilege, resource quotas | Does not block business-invalid allowed queries |
| Edge/proxy | TLS, routing, request limits, filtering | Does not understand every data/resource authz rule |
| Test/operations | Detects drift/regressions/incidents | Does not replace preventive controls |

When writing review conclusions, state: **"Configuration X supports invariant Y; code/test Z proves the remainder."**

## 3. Multi-layer configuration model

```mermaid
flowchart TD
    A[Client and external systems] --> B[CDN / WAF / reverse proxy]
    B --> C[Framework router and request parser]
    C --> D[Validation and canonicalization]
    D --> E[Authentication and authorization]
    E --> F[Domain service and safe query builder]
    F --> G[DB / filesystem / OS / URL / LLM tool]
    F --> H[Serializer and template renderer]
    H --> I[Client browser or downstream consumer]
    J[Config sources and deployment policies] -. affects .-> B
    J -. affects .-> C
    J -. affects .-> E
    J -. affects .-> G
    J -. affects .-> H
```

Each layer may have **different defaults, different parsers, and different owners**. A review must locate where limits are first applied and where data is finally consumed.

For instance, if the gateway caps bodies at 1 MiB, yet the service allows decompression up to 100 MiB, you cannot conclude the system enforces a **1 MiB decoded-body limit**.

## 4. Threat modeling before inspecting settings

Ask:

1. Who sends input? Anonymous users, authenticated users, partners, internal services, workers, RAG documents?
2. Which parser receives input? HTTP, JSON, XML, multipart, Protobuf, GraphQL?
3. Can input alter control flow, query structure, or tool arguments?
4. Which assets need protection? Customer data, tenant isolation, credentials, files, outbound network?
5. What sinks exist? SQL, NoSQL, LDAP, XPath, shell, template, browser, model/tool?
6. Is the security goal rejecting malformed grammar, keeping data as data, or bounding resources?
7. When errors occur, what is the safe behavior?
8. Are there multiple environments, replicas, or equivalent codepaths?

A setting **cannot be deemed safe** without knowing the threat model. For example, a public endpoint supporting HTML rich text differs from one accepting only plain usernames; sanitizer/escaping policies differ accordingly.

## 5. Security invariants to verify before picking settings

Common invariants:

- Malformed/oversized requests are rejected before business sinks.
- No raw untrusted data is used as SQL/NoSQL operators, XPath/template source, or shell code.
- Only verified identity can determine principal/tenant.
- Only an explicit Permit allows a protected action to run.
- XML documents cannot access files/network via external entities/resolvers unless required.
- No raw request field becomes HTML/JS source outside the intended rich-text policy.
- URL fetches connect only to policy-approved destinations/redirects.
- When parser/authz/sanitizer fails, execution never falls back to a permissive path.
- Logs/error pages do not leak tokens, PII, query values, or stack traces.
- All production replicas share a consistent policy or follow an explicit versioned rollout.

These invariants serve as **test oracles** for configuration rather than simply checking "the flag is enabled."

## 6. Inventorying effective configuration

List the sources:

| Source | Examples | Risk |
|---|---|---|
| Code defaults | `app.set(...)` | Change on upgrade |
| YAML/TOML/JSON files | `application.yml`, settings modules | Secrets/drift |
| Environment variables | `DEBUG`, proxy trust, credentials | Unreviewed overrides |
| CLI arguments | `--port`, feature switches | Higher precedence than other configs |
| Kubernetes manifests | ConfigMap, Secret, env refs | Drift across deployments |
| Reverse proxy | Nginx/Envoy/ingress config | Different request normalization |
| Managed platform | TLS termination, headers, egress | Cannot be inferred from app code |
| Database settings | Role grants, RLS, extensions | Overly broad permissions |
| Feature flags | Strict validation on/off | Opens bypass paths |
| Runtime library versions | Parser/serializer defaults | Behavior changes on upgrade |

**Effective** means the configuration actually applied at runtime, not merely what sits in the repository. You do not need to dump secrets to verify: record boolean presence, source, checksum/version, and policy outcome.

## 7. Config precedence: one key can have multiple values

Frameworks often merge config from multiple sources, yet **precedence order depends on the framework and bootstrap code**.

```text
Code default
    ↑ override?
Config file
    ↑ override?
Environment variable
    ↑ override?
Command-line or deployment platform
```

Do not assume this diagram always holds. Reviewers must:

1. Determine the precedence order supported by the framework/version.
2. Check whether the app loads `.env` or a config library before/after framework init.
3. Check environment profiles/namespaces.
4. Check whether secrets/config maps override incorrectly.
5. Check feature flags at runtime.
6. Ensure no code alters settings after middleware/router initialization.
7. Use tests or **redacted** config introspection to prove the effective value.

**A file saying `debug=false` while the process runs with `debug=true` is still a debug environment.**

## 8. Secure-by-default and fail-closed

When a configuration key is missing, the app might:

- Run with a safe default.
- Fail startup explicitly.
- Run with a permissive default.
- Use a legacy compatibility mode.
- Disable security middleware.
- Skip a validator due to a dependency failure.

Security-critical settings should have **safe defaults or fail-fast startup validation**, depending on the threat model.

Pseudocode example:

```text
if production and (missing AUTHZ_POLICY_ID or missing TRUSTED_PROXY_SET):
    startup fails
else:
    initialize verified policy and proxy settings

if authorization result != explicit Permit:
    do not execute protected action
```

Never switch to `allow_all` just to keep the app "alive" when the policy server is unavailable. An availability incident and an authorization decision are two separate concerns.

## 9. Separating environment profiles without dropping tests

A system may have:

- Local: dummy accounts and localhost ports.
- CI: in-memory/mock databases.
- Staging: near-production topology, synthetic data.
- Production: public/private endpoints, real secrets, real privileges.

Acceptable differences must be **explicitly documented**. Things that should not diverge without strong justification:

- Runtime input schemas.
- Authorization deny-by-default.
- SQL parameterization paths.
- XML external entity policy.
- Template autoescape.
- File/network egress constraints on protected operations.
- Exception handling that avoids leaking secrets.
- Output encoding and safe renderer APIs.

If staging turns off policy for faster testing, CI may pass while production paths are never verified. Use a **test policy provider** simulating Permit/Deny/Indeterminate instead of bypassing the guard.

## 10. Runtime verification, not just grepping configs

A rigorous approach:

1. Read the setting declaration.
2. Find all overrides.
3. Verify the framework version and semantics.
4. Verify the setting applies **before request handling**.
5. Verify other middleware/routes cannot bypass it.
6. Observe the effective value via safe API introspection.
7. Write a negative integration test verifying the effect.
8. Inspect deployment manifests and running instance metadata.
9. Check across replicas and regions.
10. Record evidence in review: version, env, setting source, test ID.

**Never print connection strings, tokens, or raw secret values just to prove a setting loaded.**

## 11. Configuration-as-code and auditability

Prefer:

- Versioned configuration.
- Immutable artifact/image digests.
- Code review for policy changes.
- Signed/approved deployment artifacts where appropriate.
- Secret references instead of secret literals.
- Clear diffs between staged and production values.
- Change owners and rollback plans.
- Deployment markers in monitoring.
- Machine-readable checks with bounded outputs.
- Never hot-editing a production setting while leaving Git source-of-truth stale.

If an emergency change is needed, ensure **auditing, expiration, and reconciliation** back to config-as-code after the incident.

## 12. Secrets are not just `password`

Secrets can include:

- Database DSNs/credentials.
- JWT/private signing keys.
- API tokens and session signing keys.
- Encryption keys and webhook signing secrets.
- Cloud service account keys.
- Cookies/auth headers.
- URLs containing embedded access tokens.
- Proxy credentials.
- Connection strings with username/password.

Review:

1. Use an appropriate secret manager/keystore.
2. Never commit secrets into source/config files.
3. Separate identities by environment.
4. Enforce rotation/revocation and short-lived credentials where feasible.
5. Restrict secret visibility in diagnostics, metrics, and crash dumps.
6. Never log full config objects.
7. Secret presence validation **never prints the value**.
8. When secrets are missing/invalid, never fall back to `guest/admin`.
9. Never pass secrets into untrusted template/LLM/tool contexts.

**Even a "private" settings file in a repository is not a safe place for plaintext secrets.**

## 13. Request body size and decode limits

A reverse proxy may cap **wire body bytes**, while app parsers also handle:

- Nested JSON objects.
- Multipart parts.
- XML entity expansion.
- Compressed-to-decompressed ratio.
- GraphQL depth/complexity.
- Repeated Protobuf fields.
- Base64-decoded binaries.
- Image/document processing.
- Unicode text normalization cost.

Review must define:

- Max wire bytes.
- Max decompressed/decoded bytes.
- Max JSON/XML nesting/depth/element count.
- Max field count/key length/string length.
- Max multipart parts/file sizes.
- Max processing time/concurrency/queue depth.

**An initial cap is insufficient if a downstream decoder can expand data without bounds.**

## 14. Content-Type and parser dispatch

Example of an API accepting JSON only:

```text
POST /api/orders
Content-Type: application/json
```

Verify:

- Unsupported content types return 415 or a contract-specific rejection.
- Requests are not silently reparsed under another parser if JSON parsing fails.
- Charset policy and invalid UTF-8 handling are explicit.
- Supported Content-Encoding has decompression limits.
- `application/octet-stream` cannot become an arbitrary deserialized object.
- Multipart/form-urlencoded is enabled only on routes that genuinely need it.
- Body parsers are not invoked twice leading to ambiguous views.

Frameworks vary in routing and media-type behavior. **Review the actual request path and middleware ordering**, not just parser package names.

## 15. JSON unknown fields, duplicate keys, and prototype-like names

A JSON object can be syntactically valid yet invalid against the contract:

```json
{"role":"viewer","role":"admin"}
```

Or:

```json
{"filter":{"unexpectedOperator":"value"}}
```

Review:

- Does the schema reject unknown fields?
- How does the parser handle duplicate keys?
- Can schemas running after `JSON.parse` still see duplicate keys? **Usually not**, because the parser already collapsed them.
- Are nested objects treated as query/operator trees?
- Are fields spread/merged verbatim into ORM/NoSQL filters?
- Are prototype-sensitive keys blocked when merging into regular objects?
- Can type coercion select privileges or resources?
- Does error handling fall back to raw parsed bodies?

If the contract requires rejecting duplicate keys, a parser/streaming hook must check **during parsing**, not just in post-parse schema validation.

## 16. Runtime schemas must be enforced at the boundary

In TypeScript:

```typescript
interface SearchBody {
  status: string;
  sort: string;
}
const body = req.body as SearchBody;
```

A type assertion **does not validate JSON at runtime**. A runtime DTO must check:

- Exact object shape.
- Exact types.
- Unknown field policy.
- Length/range/nesting.
- Enum values.
- Null/empty behaviors.
- Array vs object.
- JSON numeric bounds.
- Contextual domain validation.

After validation, repositories/workers must consume the **approved DTO**, never falling back to `req.body`.

## 17. URL percent decoding and canonical resource IDs

Typical flaw:

```text
Gateway validates a raw or once-decoded path
               |
               v
Framework/router decodes again
               |
               v
Handler resolves a different resource
```

Review:

- Do gateway/framework have policies for encoded slashes/dot segments?
- Does `+` in query strings mean space in form-urlencoded contexts?
- Are header, URL, HTML entity, and JSON decoders mixed up?
- Where are client-controlled tenant/resource IDs normalized?
- Do authorization and actual resource lookup use **the same canonical ID**?
- Do cache keys use the same representation?
- How are invalid percent/UTF-8 sequences rejected?

**Canonicalization is a domain/protocol rule, not a "decode everything" helper.** Never decode again after authorization if doing so changes resource semantics.

## 18. Reverse proxies: trust forwarded headers within strict scope

Proxies commonly add `X-Forwarded-For`, `X-Forwarded-Proto`, or the standard `Forwarded` header. If an app trusts them from **every connection**:

- Clients can spoof source IP.
- The app misreads request scheme/host.
- Secure redirect/cookie policies can break.
- Rate limits or audit logs rely on untrusted sources.
- URL generation can produce the wrong host.
- Authentication challenge/callback URLs may be affected if no allowlist exists.

Review:

1. Trust only verified proxy IPs/hops or an mTLS gateway with provenance.
2. Have ingress strip/overwrite client-sent forwarded headers.
3. Match the framework trust-proxy setting to actual topology.
4. Do not trust arbitrary `Host` headers for password reset links.
5. Maintain an allowed host/origin policy.
6. Test client header spoofing in staging.
7. Never use inferred client IP as authorization identity.

`trust proxy=true` is often inappropriate when the app can be reached directly or proxy paths are unfixed.

## 19. Path normalization and routing

Check:

- Multiple slashes, dot segments, URL encoding.
- Upper/lower-case policy for routes and resource IDs.
- Trailing slashes and redirects.
- Dynamic route IDs and wildcard routes.
- Route ordering and catch-all handlers.
- Static file path confinement.
- API gateway rewrite/strip-prefix behavior.
- Encoded separators inside path params.
- Normalization before vs after authorization.

Protecting `/admin/{id}` does not mean every alias to the admin resource is protected if middleware matches a **raw prefix** while the router resolves a different canonical path.

## 20. HTTP headers: field values must be structured when serialized

Fields often holding user-entered metadata:

- Download filename in `Content-Disposition`.
- Redirect `Location`.
- Custom tracing/request IDs.
- Email headers passed through a mail gateway.
- Cookies.
- CORS/Cache-Control metadata.

Requirements:

- Use framework header APIs instead of raw concatenation.
- Reject invalid CR/LF/control characters.
- Limit header counts/sizes.
- Prevent callers from overriding auth-related headers.
- Set explicit Content-Type/charset.
- Do not echo raw stacks/error input via headers.
- Test duplicate security-critical headers.

Header sanitization **does not replace** URL validation for `Location` or filename/path policy for downloads.

## 21. CORS: browser sharing policy, not server authorization

CORS governs whether a browser lets JavaScript on another origin read a response. CORS **does not block non-browser clients** from calling an API and does not replace authentication/authorization.

Review:

- Explicit origin allowlist, never reflecting arbitrary Origins.
- Credentials support is intentional and paired with the allowlist.
- Minimal necessary allowed methods/headers.
- Preflight and actual request behavior.
- `Vary: Origin` when responses genuinely depend on Origin and caches must distinguish.
- Never treat CORS as a reason to drop CSRF protection on cookie-authenticated endpoints.
- Never reflect requested headers/methods unchecked.
- CORS does not protect data from SQL/HTML injection.

**Even a strict CORS response can still have SQL injection or BOLA on the backend.**

## 22. CSRF, cookies, and session configuration

For applications using cookie-based authentication, audit:

- CSRF protection on unsafe methods per framework/threat model.
- Cookie `Secure` when serving over HTTPS.
- `HttpOnly` on session tokens when JS access is unnecessary.
- `SameSite` aligned with user flows and domain layout.
- Session rotation on login/logout/revocation.
- Session signing/encryption secrets.
- Session fixation and privilege changes.
- Request origin/referer checks when required by policy.
- Trusted proxy scheme detection for secure cookies.
- Whether token-based APIs truly avoid relying on ambient cookies.

CSRF is an issue of **authorizing actions from a browser context**, not injecting into query grammar, yet misconfiguration can trigger side effects even when query values are parameterized.

## 23. Authorization: default-deny must hold on every route

Frameworks often let you configure authentication in routers/middleware, yet authorization must also verify:

- Action/role.
- Tenant/resource ownership.
- Field-level permissions.
- Batch operations.
- Background tasks.
- Cache-hit paths.
- Service-to-service calls.
- Exception paths and policy timeouts.

Review:

1. Do all new routes have explicit policies?
2. Are public endpoints allowed **explicitly**, not via global allow?
3. Can a handler run before protective middleware due to router ordering?
4. Does Permit apply to the exact resolved resource rather than just the route pattern?
5. Are Deny and Indeterminate distinguished in error reporting?
6. If the authz dependency fails, does anything fall back to allow?
7. Do workers/tools enforce independent guards close to side effects?

**Authentication middleware proves identity only, not permission to read every record or invoke every tool.**

## 24. Policy timeouts, caching, and fail closed

A policy service can time out:

```text
Request
  → authenticate principal
  → query authorization service
       → Permit / Deny / Indeterminate
  → execute only on explicit Permit
```

Settings to review:

- Timeout/retry budgets.
- Cache TTL, policy version, revocation semantics.
- Default decision when policy is unavailable.
- Circuit breaker behavior.
- Privileged-action safeguards.
- Audit attribution of policy decisions.
- Request deadlines and cancellation.
- Last-known-good policy **only if explicitly designed, signed, time-bounded, and privilege-scoped**.

Wrong:

```javascript
if (decision !== "deny") {
  await performProtectedAction();
}
```

Right direction:

```javascript
if (decision === "permit") {
  await performProtectedAction();
} else {
  throw new Error("NOT_AUTHORIZED_OR_POLICY_UNAVAILABLE");
}
```

Responses may return 403 for Deny and 503 for unavailable, yet **neither may execute the protected action**.

## 25. Database roles, permissions, and network reachability

Review DB config:

- Does each service have its own DB role?
- Does the app role hold only SELECT/INSERT/UPDATE/DELETE on needed objects?
- Are unnecessary privileges to create tables, extensions, functions, roles, or superuser absent?
- Are migration/admin credentials separated from runtime?
- Is Row Level Security/tenant isolation configured where appropriate?
- Are session variables used for RLS set strictly by trusted service logic?
- Does the connection pool reset tenant-related session state between requests?
- Do DB TLS and certificate verification meet the threat model?
- Are secrets rotated and DSNs kept out of logs?
- Are query timeouts, statement limits, and result-size bounds enforced?
- Do network policies restrict DB access?

**Least privilege limits injection blast radius**, yet does not make a string-concatenated query safe.

## 26. SQL parameterization is a code/API choice

A setting like `use_orm=true` does not mean every SQL query binds values.

Safe with an appropriate driver:

```python
cursor.execute(
    "SELECT id, status FROM orders "
    "WHERE tenant_id = %s AND status = %s",
    (principal.tenant_id, status)
)
```

Unsafe:

```python
cursor.execute(
    "SELECT id FROM orders WHERE status = '" + status + "'"
)
```

Even with framework input validation, **values must be bound at the sink**. Verify placeholder syntax against the real driver.

For identifiers such as `ORDER BY`, use a **server-owned mapping**; never assume bind placeholders can represent arbitrary SQL keywords/column names.

## 27. ORM defaults do not protect raw-query escapes

Common ORM escape hatches:

- Raw SQL APIs.
- Native query/HQL/JPQL string interpolation.
- Dynamic sort fragments.
- Vendor-specific query expressions.
- Unsafe where fragments.
- Stored procedures containing internal dynamic SQL.
- Custom query builders taking identifiers from requests.

A code review checklist:

1. Does the query API bind values or build raw source?
2. Are dynamic field/table/order names allowlisted?
3. Is the tenant predicate always applied?
4. Is entity mass assignment field-restricted?
5. Does the ORM-generated query change when filters combine?
6. Did a library update alter escaping/parameter semantics?
7. Does the error handler fall back to raw queries?
8. Do SQL logs print bind values/secrets?

**Framework configuration cannot rescue a repository that actively builds raw SQL from input.**

## 28. NoSQL: typed filters instead of raw objects

An application might parse JSON and pass it straight in:

```javascript
// Unsafe if req.body.filter is client-controlled.
const results = await collection.find(req.body.filter).toArray();
```

NoSQL query operators/keys are also **query syntax**.

Right direction:

```javascript
const dto = validateSearch(req.body); // Strict runtime schema.
const query = {
  tenantId: req.auth.tenantId,
  status: dto.status
};
const results = await collection.find(query)
  .limit(100)
  .toArray();
```

Verify:

- Unknown fields/keys are rejected.
- Nested objects are never spread into queries.
- Status, range, and sort operators are server-constructed.
- Tenant comes from the verified principal.
- DB permissions/collection access are scoped.
- Regex/fulltext query costs are bounded.
- Error paths do not retry with raw filters.

**Disallowing a few special characters in JSON does not replace a strict DSL or safe query builder.**

## 29. XML parsers: preventing XXE and resource expansion

An XML parser may process:

- DOCTYPE/DTD.
- External general/parameter entities.
- External schemas/resources.
- XInclude.
- XSLT imports or extension functions.
- Entity expansion and document depth.

If these capabilities are unnecessary, policy should **disable/reject** them and bound bytes/nodes/depth/time.

Python example when receiving untrusted XML:

```python
from defusedxml import ElementTree as SafeET

def parse_partner_xml(xml_bytes: bytes):
    if not isinstance(xml_bytes, bytes):
        raise ValueError("XML bytes required")
    if len(xml_bytes) > 100_000:
        raise ValueError("XML exceeds size limit")

    return SafeET.fromstring(xml_bytes)
```

`defusedxml` adds defense layers during XML parsing; confirm exact parser/version and expansion risks across the entire pipeline, especially downstream XSLT/XInclude steps. The 100,000-byte cap is illustrative.

**Preventing XXE does not automatically prevent XPath injection**, because XPath expression construction is a separate boundary.

## 30. LDAP and XPath: controlling expression construction

Example using `lxml` with XPath variable binding:

```python
from lxml import etree

FIND_USER = etree.XPath(
    "/directory/user[@tenant=$tenant and @name=$name]"
)

def lookup(root, principal, name):
    return FIND_USER(
        root,
        tenant=principal.tenant_id,
        name=name
    )
```

When reviewing:

- Is the expression source constant/allowlisted?
- Is user text bound as a string value?
- Are dynamic attribute/path names mapped to server-owned templates?
- Is namespace resolution fixed per XML schema?
- Is unrestricted XPath/XQuery source prevented from running with file/network rights?
- Do error paths avoid falling back to broad searches?
- Are LDAP filter values escaped/bound **per LDAP grammar** or via a safe builder, rather than substituting SQL/HTML escaping?
- Does directory access also enforce authorization/resource scope?

**Parser flags protect document parsing; variable binding protects expression grammar.**

## 31. Template autoescape: good default, but requires context

Template engines differ across:

- Default autoescape and extension-dependent behavior.
- SafeString/`mark_safe` helpers.
- Custom filters and raw blocks.
- Template include/import paths.
- Server-side template compilation from strings.
- Markdown-to-HTML pipelines.
- HTML attribute, JavaScript, CSS, and URL contexts.

Review:

1. Are template sources server-owned?
2. Is user text passed strictly as data?
3. Is autoescape enabled in HTML templates?
4. Are there raw output escape hatches needing audit?
5. Do URL attributes enforce additional scheme/origin policies?
6. Do template loaders restrict search paths?
7. Do custom functions hold file/network/tool rights?
8. Do rendering errors avoid falling back to raw HTML?
9. Do browser-side DOM APIs bypass server autoescape?

**HTML autoescape is not automatically safe for inline JavaScript or URL schemes**; design templates to avoid embedding untrusted strings directly into executable contexts.

## 32. Django: reviewing critical settings

Production-oriented settings example (values must match deployment):

```python
# settings.py — illustrative; never copy blindly without checking topology.
DEBUG = False

ALLOWED_HOSTS = ["app.example.test"]

SESSION_COOKIE_SECURE = True
SESSION_COOKIE_HTTPONLY = True
CSRF_COOKIE_SECURE = True

SECURE_HSTS_SECONDS = 3600  # Only once end-to-end HTTPS has been verified.
SECURE_CONTENT_TYPE_NOSNIFF = True

# Configure only if a trusted reverse proxy strips/overwrites incoming
# client headers and direct connections are untrusted.
# SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
```

Additional questions:

- Does `ALLOWED_HOSTS` avoid unnecessary wildcards?
- Is `DEBUG=False` truly effective in production?
- Is `CSRF_TRUSTED_ORIGINS` scoped to valid origins?
- Do Django templates keep autoescape on and avoid `mark_safe` on untrusted data?
- Do ORM querysets use safe filters rather than raw SQL from callers?
- Do file uploads enforce limits at proxy/app/storage?
- Do `SECURE_SSL_REDIRECT`/TLS termination avoid redirect loops?
- Are `SECRET_KEY`/credentials sourced from a secret manager rather than plaintext repository files?
- Do error templates/logging mask PII and query values?

`SECURE_HSTS_SECONDS` should not be cranked up blindly before assessing domain/subdomain HTTPS readiness; HSTS is a browser transport control, not a fix for SQL injection.

## 33. Django ORM and raw SQL require separate review

Standard Django ORM filter:

```python
orders = Order.objects.filter(
    tenant_id=principal.tenant_id,
    status=status
)
```

The query still needs per-object authorization and business validation. Danger arises when using dynamic raw SQL or injecting fragments:

```python
# Anti-pattern: untrusted sort becomes SQL syntax.
sql = "SELECT id FROM orders ORDER BY " + sort_text
```

Django's `order_by` accepts field names as arguments; enforce a server-owned allowlist and prevent callers from supplying arbitrary traversals/expressions if policy forbids them.

Review Django templates and HTML paths separately from the ORM; a field stored safely via the ORM can still become stored XSS in a consumer calling `mark_safe` or DOM `innerHTML`.

## 34. Node.js/Express: middleware and proxy config

Illustrative configuration example:

```javascript
const express = require("express");
const helmet = require("helmet");

const app = express();

app.disable("x-powered-by");

// Accurate only if the app truly trusts proxies exclusively on loopback.
// Replace with verified trusted hops/subnets upon deployment.
app.set("trust proxy", "loopback");

app.use(helmet());

app.use(express.json({
  limit: "32kb",
  strict: true,
  type: "application/json"
}));

app.post("/api/orders/search",
  authenticate,
  validateSearchBody,
  authorizeSearch,
  searchHandler
);

// Error handler must come after routes.
app.use((err, req, res, next) => {
  if (res.headersSent) return next(err);
  // Log reason code safely, without logging req.body.
  res.status(500).json({ error: "INTERNAL_ERROR" });
});
```

`authenticate`, `validateSearchBody`, `authorizeSearch`, and `searchHandler` are application-specific, **not provided by Express**. This example only illustrates middleware ordering.

Important caveats:

- `strict: true` requires a top-level JSON array/object per standard Express parser semantics; it is **not a strict business schema** and does not reject unknown/duplicate fields.
- `type` selects which media type the parser handles; unsupported content types need an explicit route-level 415 policy rather than assuming Express rejects all cases by default.
- The catch-all 500 handler here is simplified; production should classify parse errors as 400, schema errors as 422, authz as 403, and dependency unavailability appropriately.
- `helmet()` provides defense-in-depth headers; CSP policies must be tailored to the app's assets/scripts.
- `trust proxy` must match topology, never blindly `true` when clients have direct connection paths.

## 35. Express: error handling does not waive validation

A common flaw:

```javascript
app.use(express.json());
app.post("/api/search", async (req, res) => {
  const filter = req.body.filter;
  const rows = await collection.find(filter).toArray();
  res.json(rows);
});
```

The parser only converts JSON bytes into an object. It **does not confirm that `filter` is a scalar/allowed structure**.

Fix per contract:

```javascript
function parseSearchBody(body) {
  if (!body || typeof body !== "object" ||
      Array.isArray(body) ||
      Object.keys(body).some(k => k !== "status") ||
      !["open", "closed"].includes(body.status)) {
    throw new Error("INVALID_SEARCH_BODY");
  }
  return { status: body.status };
}

app.post("/api/search",
  authenticate,
  async (req, res, next) => {
    try {
      const dto = parseSearchBody(req.body);
      const query = {
        tenantId: req.auth.tenantId,
        status: dto.status
      };
      const rows = await collection.find(query)
        .limit(100)
        .toArray();
      res.json(rows);
    } catch (err) {
      next(err);
    }
  }
);
```

Production requires middleware classifying `INVALID_SEARCH_BODY` as 400/422 (not 500), a declared database connection, trustworthy auth context structure, and tests proving invalid bodies never invoke `collection.find`.

## 36. FastAPI/Pydantic: strict schemas in Pydantic v2

FastAPI example using Pydantic v2:

```python
from typing import Literal
from fastapi import FastAPI
from pydantic import BaseModel, ConfigDict, Field

class SearchRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    status: Literal["open", "closed"]
    sort: Literal["created_desc", "created_asc"]
    limit: int = Field(ge=1, le=100)

app = FastAPI()

@app.post("/api/orders/search")
async def search_orders(body: SearchRequest):
    # Example shows typed input boundary only.
    # Actual handler must obtain verified principal via dependency,
    # authorize resource, then bind DB values/query identifiers.
    return {
        "status": body.status,
        "sort": body.sort,
        "limit": body.limit
    }
```

Notes:

- `extra="forbid"` rejects unknown fields under this schema; `strict=True` curbs implicit runtime type coercions in Pydantic v2. Neither automatically rejects duplicate raw JSON keys already collapsed by the parser.
- `Literal`/`Field` verify domain values but do not replace SQL parameterization.
- FastAPI provides validation error responses out of the box; do not mask every input error with a generic 500.
- Framework request body limits also depend on the ASGI server, proxy, and middleware; place explicit caps at ingress and verify decoded bytes too.
- Real routes serving protected data must include authentication/authorization dependencies and resource-scoped queries. The snippet above demonstrates parsing only, not a production-protected endpoint.
- Pydantic v1 uses a different config API; state the exact version when applying.

## 37. FastAPI: dependency guards must bind the right resource

Sketch of per-resource authorization:

```python
from typing import Annotated
from fastapi import Depends, FastAPI, HTTPException, Path

app = FastAPI()

async def require_order_read(
    order_id: Annotated[str, Path(min_length=1, max_length=64)],
    principal = Depends(current_authenticated_principal),
):
    decision = await policy_client.evaluate(
        principal=principal,
        action="orders.read",
        resource_id=order_id
    )
    if decision != "permit":
        raise HTTPException(status_code=403)
    return principal

@app.get("/api/orders/{order_id}")
async def get_order(
    order_id: str,
    principal = Depends(require_order_read)
):
    return await order_repo.get_scoped(
        order_id, tenant_id=principal.tenant_id
    )
```

`current_authenticated_principal`, `policy_client`, and `order_repo` are illustrative dependencies. The handler must use **the exact `order_id` that was authorized**, and `get_scoped` must enforce tenant/resource scope. If policy is unavailable, deny or return 503 per contract — **never permit the action**.

Using `Depends` does not prove the guard is secure if the dependency omits the resource or if another path calls the handler bypassing the guard.

## 38. Spring Security: configuring explicit route authentication

Modern Spring Security style example:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Bean
SecurityFilterChain filterChain(HttpSecurity http) throws Exception {
    return http
        .authorizeHttpRequests(auth -> auth
            .requestMatchers("/health").permitAll()
            .anyRequest().authenticated()
        )
        .build();
}
```

This is an **example of URL-layer authentication policy**, insufficient on its own to authorize reading individual orders. Method/service-level authorization or policy checks against the resolved resource are required.

Review:

- Public endpoints are allowlisted precisely.
- Paths/methods/gateway rewrites cannot bypass the filter chain.
- If cookie authentication is used, CSRF handling is configured properly (not disabled casually).
- CORS policies do not replace auth.
- Security filter chains have proper ordering and routing scope.
- Error handling never turns timeouts into Permit.
- Async methods/events/worker paths have appropriate guards.
- Session/authority mapping comes from a trusted identity.

## 39. Spring Boot/Jackson: unknown fields and mass assignment

A Java API may use DTOs, yet unknown-field behavior depends on Jackson configuration and annotations.

DTO example:

```java
public record UpdateProfileRequest(
    String displayName,
    String timezone
) {}
```

Review:

- Does the deserializer reject unknown properties when required by contract?
- Does code map raw `Map<String,Object>`/`JsonNode` straight onto persistence entities?
- Are unknown fields silently ignored, causing API contract drift?
- Are validation annotations (`@NotBlank`, `@Size`, etc.) activated via `@Valid`?
- Does the DTO expose only writable fields?
- Can fields like `role`, `tenantId`, or `isAdmin` be mass-assigned?
- Is Jackson type metadata/polymorphic deserialization enabled on untrusted types?
- Does duplicated JSON keys have a parser policy? `FAIL_ON_UNKNOWN_PROPERTIES` does not handle duplicate keys.
- Does the controller/service enforce per-resource authorization?
- Are raw SQL/JPA native queries reviewed separately?

A possible configuration:

```properties
spring.jackson.deserialization.fail-on-unknown-properties=true
```

Verify property binding and behavior on the exact version in use; this setting does not replace runtime business validation, authz, or SQL binding.

## 40. ASP.NET Core: typed JSON contracts and versioning

With ASP.NET Core minimal APIs on .NET 8+:

```csharp
using System.Text.Json.Serialization;

var builder = WebApplication.CreateBuilder(args);

builder.Services.ConfigureHttpJsonOptions(options =>
{
    options.SerializerOptions.UnmappedMemberHandling =
        JsonUnmappedMemberHandling.Disallow;
});

var app = builder.Build();
app.MapGet("/health", () => Results.Ok("ok"));
app.Run();
```

This setting rejects JSON properties that do not match the model on **API paths using these options**. For MVC/controllers, JSON options are configured separately; test the actual pipeline.

Caveats:

- Does not automatically reject duplicate keys if the parser still picks one value.
- Does not replace authorization/policies on resources.
- Does not replace safe query construction.
- Broad polymorphic deserialization from untrusted type names must not be enabled.
- Kestrel/reverse proxy limits and forwarded-header trust are configured separately.
- Routes with custom model binders/converters require tests.

## 41. CSP, Trusted Types, and HTML rendering points

**Content Security Policy (CSP)** and **Trusted Types** (where supported by browsers) can reduce XSS execution likelihood or dangerous DOM sink usage.

Review:

- Is CSP running in enforce mode or only Report-Only?
- Does it rely broadly on `unsafe-inline`?
- Is nonce/hash generation fresh and tied accurately to each response?
- Are script origin allowlists overly broad or wildcarded?
- Which Trusted Types policies are created, and who is allowed to use them?
- Is there a custom bypass wrapper turning untrusted text into TrustedHTML?
- Do violation reports leak raw sensitive URLs/DOM data outside policy?
- What browser support and fallback controls exist?
- Do framework templates enforce autoescape/JS embedding per context?

**CSP does not replace output encoding.** A DOM sink calling `innerHTML` on untrusted text remains a source–sink flaw that must be fixed with safe DOM APIs or an appropriate sanitizer.

## 42. Uploads and multipart: configuring both parser and storage

An upload pipeline:

```text
HTTP multipart
    → parser
    → schema/media validation
    → authorization
    → server-owned storage key
    → post-processing / scanning
    → download response
```

Review:

- Limits on body/part count/file size/memory vs disk.
- Allowed content types and content inspection.
- Filename is **metadata only**, never a storage path.
- Uploaded objects lack unnecessary execute permissions.
- Archive extraction checks path/size/entry count/symlinks.
- Temporary files are cleaned up on failure.
- Object ACLs/tenant scopes enforced on both upload and download.
- Background processing runs under quotas and least privilege.
- `Content-Disposition` filenames are serialized safely.
- User-supplied MIME types are never treated as proof a file is safe.

A multipart parser accepting filenames containing slashes is not automatically a bug; the bug happens when **the app uses that metadata as a privileged filesystem path**.

## 43. OS processes: restricting shells, privileges, and resources

Python example:

```python
import subprocess

def inspect_file(approved_path: str):
    return subprocess.run(
        ["/usr/bin/file", "--", approved_path],
        shell=False,
        check=True,
        timeout=5,
        capture_output=True,
        text=True
    )
```

Caveats:

- `--` works only if the executable supports option terminators.
- `approved_path` must come from a server-owned storage mapping/allowed path policy.
- Command-line options have their own grammar; argv arrays do not prevent **argument injection** if users control flags.
- Run the service account/OS sandbox with least privilege.
- Bound stdout/stderr and max concurrency; `capture_output=True` in this example has no output-size limit and requires a wrapper/runtime policy in production.
- Never log raw stderr if it may contain secrets/paths/customer data.
- Error paths must never fall back to `shell=True`/elevated user privileges.

**Keeping executables fixed and using argv arrays is an essential measure, yet does not cover all process execution controls.**

## 44. SSRF: URL fetch policies and network egress

A framework HTTP client may:

- Follow redirects automatically.
- Use system proxies.
- Resolve DNS at multiple points in time.
- Support unexpected schemes/ports.
- Send cookies/credentials by default based on client context.
- Process oversized responses/decompression.

Review:

1. Strict URL parsing and scheme/origin/port allowlist.
2. DNS/IP classification for the actual connection target.
3. Block private/link-local/metadata endpoints per policy.
4. Revalidate every redirect hop or disable redirects.
5. Appropriate egress firewall/network policy.
6. Never send credentials to origins outside policy.
7. Timeouts, max redirects, response byte caps.
8. Domain canonicalization and IDNA policy.
9. Separate trusted service URLs from user-controlled URLs.
10. Never fall back to a generic fetcher when the secure client fails.

**Configuring allowed hosts alone is insufficient if the final URL can escape scope via redirects/DNS/proxies.**

## 45. Deserialization: framework convenience does not waive type review

Some libraries deserialize objects carrying type metadata or instantiate complex graphs. Risk increases if:

- Untrusted input selects the class/type.
- Custom converters invoke code with side effects.
- Unsafe binary object serialization formats are used.
- Polymorphic default typing has broad capabilities.
- Object hooks/magic methods run along the decode path.
- Payloads are excessively deep/large.
- Error fallbacks use `eval`/`pickle`/unsafe YAML loaders.

Defenses:

- Prefer JSON/Protobuf with strict typed DTOs.
- Allow only approved subtypes, never raw client class names.
- Never deserialize arbitrary objects when trust is absent.
- Bound bytes/depth/count.
- Do not invoke untrusted hooks prior to validation.
- Pin/scan libraries and versions.
- Test that malformed/unknown types trigger no file/network/DB side effects.
- Keep XML parser hardening distinct from XPath query construction.

**A "reject unknown fields" setting does not prevent unsafe polymorphic type construction**; the serializer and converters' real capabilities must be reviewed.

## 46. Regex and parser resource budgets

Regex-based validators can also be overloaded if patterns trigger catastrophic backtracking.

Review:

- Regex engine, version, and flags.
- Do patterns contain nested ambiguous quantifiers?
- Is input capped to a maximum length before regex evaluation?
- Are possessive quantifiers/atomic groups or a non-backtracking engine used where suitable?
- Does regex handling of Unicode match policy semantics?
- Do timeouts/cancellations genuinely fire at runtime?
- Can a large input run synchronously on an event loop and block all requests?
- Error paths never fall back to a weaker validator.

**Successful regex compilation does not prove every input string runs within acceptable bounded time.** Run bounded performance tests alongside independent pattern code reviews.

## 47. GraphQL: depth, complexity, aliases, and resolver authorization

A GraphQL server has its own parser grammar. Configuration may need:

- Query depth/complexity budgets.
- Alias/fragment/batching limits.
- Introspection policy aligned with the threat model.
- Persisted/allowlisted operations where appropriate.
- Per-field/per-object authorization.
- Variable type coercion and input constraints.
- Request body/decompression limits.
- Resolver timeout/retry controls.
- Error extensions redaction.
- Observability per logical operation.

An HTTP 200 response can carry an `errors` field and partial `data`. Monitoring 5xx alone can miss failures or data exposure.

**A valid GraphQL parser does not guarantee every resolver uses parameterized SQL/NoSQL or enforces resource permissions.**

## 48. WebSocket and gRPC: configuring state, not just the handshake

For WebSockets:

- Handshake origin/subprotocol policy.
- Message size and frame reassembly limits.
- Authentication state transitions.
- Authz on **every protected message**, not only on connect.
- Logout/token expiry/revocation.
- Close/reset behavior.
- Rate limits per session/principal.
- JSON schemas on message payloads.
- Scoped streaming uploads/subscriptions.

For gRPC:

- Max received/decompressed message bytes.
- Deadlines/cancellation.
- Metadata/authn provenance.
- Protobuf unknown fields/enum semantics per contract.
- Server interceptor ordering.
- Unary and streaming message-level guards.
- Retries/idempotency, especially for writes.
- Per-resource authorization at handlers/workers.

An established connection **does not equal Permit for every message/action**. With gRPC, typed Protobuf values can still become SQL/CLI syntax if the app concatenates them into command sources.

## 49. Prompt injection and AI/tool execution settings

Systems using LLMs, RAG, or agents must check:

- Is content from users, webpages, emails, or documents marked as untrusted data?
- Can system/developer policies be mixed into strings modifiable by external content?
- Tool schemas and allowlisted tool names/actions.
- Verified principal/action/resource/destination enforced at the **tool gateway**.
- Permission checks independent of whatever the model claims.
- User confirmation for sensitive actions when required by policy.
- Tool-call rate/budget/depth/timeout limits.
- Outbound URL restrictions for browser/fetch tools.
- Secret handling and prompt/log retention.
- Does it fail closed when policy is unavailable?
- Are retrieval poisoning and tool output provenance checked?

**Prompt templates and guardrail configs are only one layer.** A model proposing a tool call does not carry the user's authority to execute it; tools must verify authorization against trusted context.

## 50. Distinguishing functions of HTTP security headers

| Header/policy | What it helps with | What it does not replace |
|---|---|---|
| CSP | Restricts script sources and XSS execution surface | HTML context escaping/DOM safety |
| `X-Content-Type-Options: nosniff` | Reduces MIME-sniffing in some browser contexts | Safe upload and response serialization |
| HSTS | Instructs browsers to use HTTPS for the host per policy | SQL/NoSQL parameterization |
| `Referrer-Policy` | Reduces leakage via referrer | URL allowlist/SSRF controls |
| `Permissions-Policy` | Restricts browser capabilities | Server authz |
| `Content-Security-Policy: frame-ancestors` | Restricts embedding/clickjacking | CSRF/transaction authorization |
| `Cache-Control` | Controls sensitive caching | Tenant isolation if cache keys are wrong |
| `Content-Disposition` | Governs download handling | Filesystem filename safety |

A "passing" security-header scan **does not prove the application has no injection**. Review sources, sinks, and corresponding routes.

## 51. Error handling config and information disclosure

A parser/driver error may carry:

- SQL text and bind values.
- Stack traces and file paths.
- JWT/auth headers.
- Connection strings.
- XML document fragments.
- LDAP/XPath expressions.
- Template source.
- Internal hostnames/IPs.
- Raw user input.

Production error responses should use stable codes and useful messages without exposing internal data.

Review:

1. Are `DEBUG`/developer exception pages enabled?
2. Does central exception mapping cleanly distinguish 400/401/403/404/422/429/5xx?
3. Are raw error messages echoed into the body?
4. Does logging include redaction + access control?
5. Do unknown errors return a safe 500 while preserving audit correlation?
6. If the error handler itself fails, can an alternate path expose stack traces?
7. Are DB syntax errors mistaken for confirmed injection attacks?
8. Are 4xx rejections distinguished from server availability failures?

**A generic error response does not prove a query/worker failed to execute an unauthorized side effect.**

## 52. Logging config: useful, yet do not collect everything

Log server-owned fields:

```json
{
  "eventType": "request.validation.rejected",
  "routeId": "orders.search",
  "reasonCode": "INVALID_FILTER_TYPE",
  "source": "schema_validator",
  "result": "blocked",
  "requestId": "server-generated-opaque-id"
}
```

Do not log by default:

- Full request bodies/responses containing PII.
- Raw Authorization headers/cookies.
- Raw SQL bind values.
- Complete XML/GraphQL/LLM contexts.
- Session tokens/API keys.
- Signed URLs or query parameters holding credentials.
- Exception text as metric labels.
- Unencoded user-supplied CR/LF characters.

Logging configuration must examine the **final formatter/exporter/collector/dashboard**, not just `logger.info` calls. Structured log fields can still capture raw values if an interceptor attaches the entire payload automatically.

## 53. Metrics and auditing: check coverage while avoiding cardinality explosion

Track separately:

- 4xx validation rejects.
- 401/403 authn/authz.
- Indeterminate policy outcomes.
- 5xx/latency/saturation.
- SQL/NoSQL parser/query errors.
- Edge WAF blocks.
- XML DTD rejects.
- Template compilation failures.
- Tool policy denials.
- DB role permission errors.
- Telemetry drops/exporter health.

Metric labels should use **bounded categories** (`routeId`, `errorClass`, `version`), not raw paths, userIds, tokens, or SQL strings.

A fail-closed policy can spike 503s during a policy engine outage; that is an **availability incident with proper security enforcement** provided protected side effects do not happen.

## 54. Dependency versions, framework defaults, and supply chain

A "secure" configuration depends on:

- Framework version.
- Parser/security middleware versions.
- Runtime/JVM/.NET/Python/Node behavior.
- Transitive libraries.
- Proxy and gateway versions.
- DB driver and ORM versions.
- Container/base image.
- Package manager lockfiles.

Review:

1. Lock/pin dependencies per the release process.
2. Scan vulnerability advisories and supported versions.
3. Maintain an upgrade cadence and risk ownership.
4. Read migration notes about **changed defaults**.
5. Test unknown-field/duplicate-key/URL parser/cookie behaviors after upgrading.
6. Verify deprecated options actually remain in effect.
7. Ensure no middleware gets removed silently during a dependency bump.
8. Verify artifact integrity and package download permissions.
9. Maintain a rollback plan and regression suite.

**Never copy a config snippet verbatim across major versions without verifying the new API and semantics.**

## 55. Default drift: same option name, changed behavior

When upgrading a framework:

- Default JSON/body size limits may change.
- Parsers may accept/reject a different encoding.
- Cookies/SameSite/scheme detection may behave differently.
- HTML templates may autoescape differently across engines.
- Security filter ordering/router matching may change.
- XML parser provider/JAXP feature support may differ.
- CORS defaults or error mappings may change.
- Trust proxy handling may change when topology changes.
- DB driver placeholder syntax or raw-query wrappers may change.

Run **behavioral tests on the new version**, not merely checking that a config key exists. Tests should fail if a security-critical option is ignored or a route shifts to a permissive default.

## 56. Startup validation: catching dangerous configs early

A startup validator can check:

```text
production requires:
  DEBUG=false
  explicit trusted proxy definition
  secret store connected
  explicit authz policy version
  no default admin credentials
  request limits present
  log redaction configured
  DB runtime account not superuser
  mandatory security middleware registered
```

However, startup checks are **policy assertions** and can vary by deployment. For example, a service not sitting behind a reverse proxy may explicitly disable proxy trust rather than requiring a subnet.

When a security-critical setting cannot be verified, **fail startup** or block protected capabilities per approved design; never silently switch to a permissive default.

## 57. Policy-as-code for configuration

A repository can store policies asserting:

- Production does not enable debug pages.
- Wildcard origins are disallowed with credentialed CORS.
- Wildcard trusted proxies are disallowed in sensitive topologies.
- Containers do not run privileged unnecessarily.
- Metrics/admin/debug routes are not exposed publicly.
- Apps are never granted DB root accounts.
- Uncontrolled network egress to metadata/private endpoints is forbidden.
- Secrets are absent from ConfigMaps/source.
- Arbitrary type deserialization is forbidden.
- Authorization cannot be disabled when dependencies fail.

Policies can be enforced via an appropriate policy engine for YAML/IaC/Kubernetes/manifests. **Policy-as-code must have tests against false positives and bypasses**, and inspect running deployments rather than static YAML alone.

## 58. Black-box testing: from settings to behavior

A simple matrix:

| Configuration / contract | Test input | Oracle |
|---|---|---|
| Body cap | Body exceeding limit | Rejected before query/worker |
| Unknown fields | JSON with unknown field | 400/422 per contract |
| Duplicate keys | Duplicate security-critical JSON key | Rejected in parser if policy requires |
| Debug disabled | Trigger safe exception | Generic error, no stack trace |
| Authz default deny | Protected route without token | No side effect |
| Policy outage | Stub returns Indeterminate | No protected action |
| XML DTD disabled | Dummy DOCTYPE XML | Rejected/no resolver calls |
| Template autoescape | Plain text with `<`/`>` | DOM text, no active markup |
| Upload path | Filename with separator | Server-owned storage key |
| URL egress | Redirect to unapproved test host | No connection to unapproved destination |
| DB role least privilege | Restricted test operation | Permission denied, no admin fallback |
| Proxy trust | Fake forwarded header from untrusted source | Does not alter trusted scheme/IP/host |

**Tests should inspect side effects** using spies/fake repositories/DB fixtures, not just HTTP status codes.

## 59. pytest example: validation rejection does not touch repository

FastAPI-style integration test example using application-created fixtures:

```python
from unittest.mock import AsyncMock
import pytest

@pytest.mark.asyncio
async def test_unknown_field_rejected_before_repo(
    api_client, repo_stub
):
    repo_stub.search = AsyncMock()

    response = await api_client.post(
        "/api/orders/search",
        json={
            "status": "open",
            "sort": "created_desc",
            "limit": 20,
            "rawQuery": "not allowed"
        }
    )

    assert response.status_code == 422
    repo_stub.search.assert_not_awaited()
```

`api_client`/`repo_stub` fixtures are application-specific. In a real system, ensure `repo_stub` is injected into the dependency actually used by the handler, rather than mocking an unrelated object. The test also needs valid authn fixtures if the route is protected.

**Rejecting an unknown field counts as successful protection only when the request cannot slip through another sink.**

## 60. Node.js example: parser/schema failure tests check side effects

Sketch with test runner:

```javascript
const test = require("node:test");
const assert = require("node:assert/strict");

function validatedSort(value) {
  const allowed = {
    created_desc: "created_at DESC",
    created_asc: "created_at ASC"
  };

  if (typeof value !== "string" ||
      !Object.prototype.hasOwnProperty.call(allowed, value)) {
    throw new Error("INVALID_SORT");
  }
  return allowed[value];
}

test("untrusted sort does not create SQL fragment", () => {
  for (const value of [
    "other", "created_at DESC", null, {}, ["created_desc"]
  ]) {
    assert.throws(() => validatedSort(value));
  }

  assert.equal(
    validatedSort("created_desc"),
    "created_at DESC"
  );
});
```

This is an allowlist unit test; **it does not yet verify middleware order, query driver bindings, CORS/cookies/proxies, or authz**. Real integration tests are needed for those parts.

## 61. Java/Spring tests: security filter order and DTOs

Test with MockMvc or an appropriate integration test stack:

```text
Given:
  unauthenticated user
When:
  POST protected resource route
Then:
  response is 401/403 per security contract
  controller/service/DB operation not invoked

Given:
  authenticated user but resource owned by another tenant
Then:
  no protected read/write, even if path valid

Given:
  JSON has unknown role or isAdmin field
Then:
  parser/DTO policy rejects or ignores by documented rule
  persistence entity does not gain unexpected privilege

Given:
  authz service timeout
Then:
  no protected side effect
```

Note that in many frameworks, 401 vs 403 depends on exception translation/auth mechanisms. **The invariant is that protected actions must never execute without authority**, rather than a single fixed status code across every deployment.

## 62. Property-based and metamorphic tests

Useful properties:

- Every string accepted by a validator becomes only a **DB bound value**.
- Every unknown sort field is rejected or mapped via a server enum; none creates a new query identifier.
- Reordering JSON object fields does not change meaning when the protocol defines object order as irrelevant.
- Swapping equivalent Unicode representations preserves identity only if business canonicalization policy specifies it.
- Changing raw client `tenant` cannot alter the action's verified tenant.
- Changing `X-Forwarded-For` from a direct untrusted connection does not alter the principal.
- The same URL is canonicalized identically by parser and gateway or rejected.
- Policy Indeterminate prevents any protected action.
- Oversized bodies produce no DB/job/file side effects.
- HTTP errors never cause raw payloads to appear in logs.

From **properties** and **test oracles**, generate bounded cases with Hypothesis/fast-check/fuzz harnesses when suitable. Never send unbounded random payloads against production.

## 63. Fuzzing protocol/config boundaries in a sandbox

Categories to check:

- HTTP header CR/LF, duplicate critical headers.
- Query percent encoding, plus/space, and encoded delimiters.
- JSON duplicate keys, wrong types, and nesting.
- Malformed/DTD/deep XML.
- Multipart filenames/boundaries/truncation.
- WebSocket actions before auth.
- gRPC unknown/oversized fields.
- GraphQL complexity/aliases/field authorization.
- URL redirects/DNS classification toward **dummy local endpoints**.
- Differing Unicode normalization across layers.

Goal: find where one parser/guard **interprets input differently** from a consumer or where an error enables bypass. A mismatch does not prove exploitability on its own; verify the resource/action and side effects.

## 64. Configuration drift detection

A production deployment can drift from Git because of:

- Manual hotfixes.
- Unversioned env variables.
- Replicas deployed from old images.
- Unupdated sidecar/proxy configs.
- Changed platform defaults.
- Feature flags enabled per user cohort.
- Database grants not applied/rolled back in sync.
- Secret rotations missing a region.
- CSP/template settings differing across services.

Requirements:

1. Compare source-of-truth with **redacted** effective config.
2. Attach deployment/config policy versions to telemetry.
3. Check all replicas/regions or a justified representative sample.
4. Route security-critical differences to the right owner.
5. Maintain rollback and exception expiry.
6. Never auto-print/sync raw secrets into logs.
7. Verify end-to-end behavior after reconciliation.
8. Audit configuration changes.

**A correct YAML file does not mean every production process is executing that file.**

## 65. Rollout: configuration changes require canary and rollback

A new security setting can:

- Block valid clients due to API contract mismatch.
- Spike 400/422 errors because of strict parsing.
- Spike 503 errors due to policy dependencies.
- Block third-party scripts when CSP changes.
- Cause uploads to fail due to lowered size limits.
- Break redirects/callbacks because of misconfigured proxy TLS scheme.
- Alter caching so private data is handled differently.

Rollout plan:

1. Document risks and expected behavior.
2. Run automated tests in production-equivalent staging.
3. Canary on traffic with sufficient coverage using safe data.
4. Monitor 4xx/5xx, latency, security rejections, and data-safety signals.
5. Never use `permitAll` or strip validation just to lower error rates.
6. Roll back to a **last-known-good trusted configuration** with approval/audit.
7. Verify policy/resource constraints after rollback.
8. Monitor drift across replicas/config versions.
9. Define owner, timeframe, and rollout completion criteria.

**A safe rollback does not mean returning to an old vulnerable config**; evaluate whether last-known-good still meets current security requirements.

## 66. Runbook when a security configuration causes an incident

When the system behaves abnormally after a config deploy:

1. **Scope:** environment, version, service, region, routes.
2. **Inspect effective state:** runtime settings, proxy config, authz policy version.
3. **Check telemetry health:** log exporter, metrics scrape, audit coverage.
4. **Classify:** syntax/parser rejects, authz denies, policy indeterminate, 5xx.
5. **Measure user impact:** affected actions/tenants, latency, backlog.
6. **Confirm security invariants:** which resources remain protected?
7. **Locate change:** deploy, feature flag, secret rotation, policy migration.
8. **Do not fail open:** never turn on unsafe parsers or global allow.
9. **Controlled recovery:** fix/roll back to trusted config with review.
10. **Verify side effects:** DB transactions, export jobs, queue retries.
11. **Preserve evidence:** audit/version markers, no raw PII dump.
12. **Run regression:** valid/invalid input, wrong tenant, policy unavailable.
13. **Monitor recovery:** error ratios, no-data, security events.
14. **Postmortem:** why CI/drift detection missed it, owner, and remediation deadline.

**The goal is safe recovery, not just turning dashboards green.**

## 67. Case study 1: Express trusts forwarded headers in the wrong topology

### Context

An Express service sits behind a reverse proxy, yet is also reachable directly over a secondary network path. The team enables:

```javascript
app.set("trust proxy", true);
```

With this setting, the app may trust client-supplied forwarded headers in an unprotected topology. Several components rely on `req.ip`/`req.protocol` for auditing, redirects, or rate limiting.

### Dataflow

```text
Untrusted client header
   → proxy forwarding
   → Express trust proxy evaluation
   → req.ip / req.protocol
   → logging, throttling, security decisions
```

### Review/fix

- Block direct paths to the app if architecture requires it.
- Strip/overwrite client-sent forwarded headers at the edge.
- Configure trusted hops/subnet ranges matching topology.
- Never use client IP as identity/authorization.
- Enforce allowed hosts and trusted scheme policies.
- Test forged headers from both trusted and untrusted paths.
- Check secure cookies/HTTPS redirects and rate limiting.
- Never just verify the setting exists; test which hop `req.ip` actually resolves from.

**Configuring `trust proxy` is a trust-boundary decision**, not an unreviewed trick to fix URL generation.

## 68. Case study 2: Django debug and raw template output

### Context

A Django app deploys to production with `DEBUG=True` via an env override; meanwhile an admin template uses `mark_safe` on a partner-submitted description field.

### Two distinct risks

- **Debug exposure:** app errors can expose technical/stack information and configuration context inappropriate for public responses.
- **Output injection:** a text value marked as safe HTML can become active markup without appropriate sanitization/trust policies.

### Review plan

1. Verify effective `DEBUG=False` across running instances.
2. Check `ALLOWED_HOSTS`/secret settings.
3. Audit `mark_safe`, `safe`, and custom template filters.
4. Keep autoescape enabled for HTML templates.
5. If only plain text is needed, never mark raw HTML safe.
6. If rich HTML is required, use a policy-verified content sanitizer.
7. Test HTML/DOM output with safe text fixtures containing special characters.
8. Verify generic error responses leak no raw config/secrets.
9. Verify logs/monitoring do not contain the same sensitive stack data.

**Turning off debug does not fix XSS; enabling autoescape does not prevent leaks from debug error pages.**

## 69. Case study 3: Spring/Jackson drops privileged fields inconsistently

### Context

A profile update endpoint accepts a DTO with `displayName`/`timezone`. Another controller maps raw JSON fields straight onto a persistence entity containing `isAdmin` and `tenantId`.

A team enables rejecting unknown properties and assumes mass assignment is blocked.

### Places to review

- Do both endpoints use the same runtime DTO?
- Does a custom ObjectMapper/`JsonNode`/Map route bypass the setting?
- Does the controller copy raw request fields onto the entity?
- Does the DTO include only editable fields?
- Is authorization for the target user/resource accurate?
- Does persistence update enforce a field-level allowlist?
- Is the unknown-fields policy tested with JSON arrays/nested objects?
- Are duplicate JSON keys collapsed by the parser before validation?
- Does error handling fall back to raw mapping?

### Tests

- Body adding `isAdmin`/`tenantId` → rejected/ignored per contract, **no privilege escalation**.
- Different tenant profile ID → denied.
- Valid displayName update → succeeds.
- Both controller and direct service calls share authorization.
- Audit records actor from verified principal.
- DB write spy confirms only allowed columns changed.

**A JSON deserialization setting cannot save code that manually maps raw objects onto entities or lacks per-resource authorization.**

## 70. Case study 4: Safe XML parser at API while worker uses a different parser

### Context

An XML import API disables DTD/external entities. However, a worker receives the same XML over a queue and parses it using a different XML library with default settings.

### Dataflow

```text
Untrusted partner XML
  → API hardened XML parser
  → raw bytes stored/queued
  → Worker XML parser with different settings
  → XPath / transform / storage
```

### Fix

- Enforce a shared parser policy/approved library across all ingestion paths.
- Store only a validated typed representation when appropriate, or ensure the worker **re-parses safely** before touching raw bytes.
- Disable/reject DTD/external resource access in every parser.
- Enforce XML byte/depth/entity limits.
- Use fixed expressions/variables for XPath.
- Restrict XSLT/XInclude/URI resolvers separately.
- Test the worker directly with dummy DOCTYPE without hitting real network/files.
- Ensure queue failure paths never fall back to a permissive parser.
- Ensure logs exclude raw XML/partner credentials.

**Auditing one parser does not prove every consumer of the same data is safe.**

## 71. Case study 5: ORM raw-query compatibility fallback

### Context

A new ORM version changes query-builder behavior. A legacy compatibility mode meant to "reduce errors" constructs SQL dynamically whenever a prepared query throws an exception.

```text
Prepared query fails
   |
   v
Compatibility fallback concatenates raw sort/filter
   |
   v
Raw SQL execution
```

### Review/fix

1. Locate all raw-query call sites.
2. Remove string-concatenation fallbacks.
3. Use server-owned sort/column mappings.
4. Bind all scalar values through the driver.
5. Failed queries return a generic 5xx/appropriate error without widening scope.
6. Audit DB role least privilege and tenant predicates.
7. Pin/upgrade the ORM version after regression tests.
8. Test that prepared-query exceptions do not generate a broader query.
9. Monitor SQLSTATE, raw query family IDs, and latency after rollout.
10. Never show SQL/bind values to clients.

**Reducing error rates by dropping parameterization converts an availability regression into an injection vulnerability.**

## 72. Case study 6: Tool policy rendered ineffective by environment flag override

### Context

A reporting assistant agent uses an LLM + API tools. In staging, tool policy is enabled, yet production carries a feature flag `TOOL_AUTHZ_ENABLED=false` from a legacy config override.

When the model reads an external document, it can propose inappropriate actions. If the execution gateway also bypasses authz, this becomes an **authority-flow failure**.

### Fix

- Tool authorization must be mandatory for protected actions.
- Startup validation rejects production boot if mandatory guards are disabled.
- Verified user/action/resource/destination come from trusted context.
- Model arguments are only proposed data, never a grant.
- Combine with a confirmation policy for sensitive actions.
- Bound tool call counts/side effects.
- Redact secrets from logged tool inputs/outputs.
- Tests: forged tool arguments and policy timeouts execute no action.
- Check effective flags across all deployments and audit changes.

**Do not rely on prompt promises or UI-level config flags to replace guards at the tool executor.**

## 73. Case study 7: CSP changes while client still uses raw HTML

### Context

A web app deploys a strict CSP, yet legacy code still inserts user content into `innerHTML`. Some browsers/CSP modes may block certain execution vectors, yet HTML markup is still parsed and policies often get loosened for compatibility.

### Review

- Use `textContent` or safe framework text rendering for plain text.
- Rich HTML must pass through a policy-specific sanitizer.
- Never use unsafe-inline or Trusted Types bypasses to "silence errors."
- CSP is defense-in-depth, not a replacement for context encoding.
- URL-bearing attributes require allowed schemes/origins.
- CSP reports require privacy/retention controls.
- Test the resulting DOM, not merely header presence.
- Test downgrade/cross-browser fallbacks.

**A good CSP header does not prove the app has eliminated dangerous DOM XSS sinks.**

## 74. Worksheet: documenting a configuration for review

| Field | Example |
|---|---|
| Service/environment | `orders-api/production` |
| Framework/runtime | `FastAPI + Python, version pinned` |
| Setting | `Request body size / schema extra fields` |
| Source | `Ingress manifest / Pydantic model` |
| Effective value | `32 KiB wire; unknown fields forbidden` |
| Threat boundary | `Untrusted JSON → DTO → NoSQL query` |
| Expected invariant | `Unknown keys rejected; no DB call` |
| Verified by | `Integration test + runtime deployment review` |
| Change owner | `API/Security/SRE` |
| Rollback criteria | `Expected rejects and user impact monitored` |
| Remaining risk | `Duplicate raw JSON keys not yet checked` |
| Action | `Implement duplicate-key parser policy if required` |

The worksheet's purpose is to **tie each setting to a verifiable behavior**, rather than listing unverified checkboxes.

## 75. Sample code/config review comments

An insufficient comment:

> "Configuration is insecure, enable strict mode."

A useful comment:

> "Endpoint `/api/orders/search` uses the Express JSON parser without a runtime schema rejecting unknown fields; the handler passes `req.body.filter` directly into the NoSQL query. The body parser's `strict:true` does not block nested operator objects. Recommend creating an allowlisted DTO, building filters from scalar fields, and reading tenant from the verified principal. Add an integration test verifying unknown nested objects → 422/400 and `collection.find` is not called."

A finding should include:

- Config/framework/version.
- Input source and sink.
- Actual effective setting or missing condition.
- Violated security invariant.
- Substantiated consequence and confidence.
- Fix at the right boundary.
- Tests and rollout/rollback criteria.

**Do not label something "exploited" when only an unverified config gap has been found.**

## 76. Framework review matrix

| Stack | Key checkpoints | What must never be assumed |
|---|---|---|
| Django | DEBUG, allowed hosts, proxy, CSRF, templates, ORM, uploads | ORM/autoescape cover every raw path |
| Flask/Jinja | JSON parsing, sessions, Jinja autoescape, routing, extensions | All template strings are trusted |
| FastAPI/Starlette | Pydantic schemas, dependencies, ASGI/proxy limits | Type annotations = authz and body cap |
| Express/Node | Middleware order, trust proxy, JSON body, Helmet, sessions | `express.json` = strict domain validation |
| NestJS | Validation pipes, guards, interceptors, DTO transformations | Decorators protect direct worker calls |
| Spring Boot | SecurityFilterChain, Jackson, controllers, JPA/native SQL | `authenticated()` = per-object permission |
| ASP.NET Core | Forwarded headers, JSON options, authz policies, MVC/minimal API | One JsonOptions config covers every pipeline |
| Rails | Strong Parameters, escaping, sessions, CSRF, ActiveRecord raw SQL | Strong Parameters protect raw SQL/HTML |
| Go frameworks | HTTP parser, middleware, context deadlines, templates, exec | Stdlib checks tenant/resource automatically |
| GraphQL/gRPC | Operation/stream limits, schema/field authz | Transport validation replaces resolver/tool guards |

Each entry is only a **starting point**; actual versions, custom plugins, deployment topology, and side effects must be verified.

## 77. Remediation prioritization by harm potential

Suggestions:

**Prioritize high first** when:

- Production protected routes run without authorization.
- App DB roles hold unnecessary admin privileges alongside reachable raw SQL paths.
- Tool executors turn model output into actions without permission checks.
- Untrusted XML input has external file/network resolution enabled.
- Untrusted URL fetches can reach internal/metadata destinations.
- Debug/error logging exposes credentials or sensitive data.
- Multi-tenant cache/query scopes are misconfigured.

**Address in parallel**:

- Unclear size/depth/time limits.
- CORS/CSRF/cookie policies misaligned with auth model.
- Template autoescape/sanitizer bypasses.
- Inconsistent unknown-field/duplicate-key parsing contracts.
- Raw/high-cardinality log labels or missing audit provenance.
- Undetected production config drift.

Severity must consider actual reachability, assets, privileges, and test evidence — never just counting "off" flags.

## 78. Common misconceptions

### "Strict JSON is enabled, so NoSQL injection is impossible"

No. Strict JSON grammar does not stop a raw nested object from acting as a NoSQL query operator tree.

### "Using an ORM means all queries use prepared statements"

No. Raw/native queries and dynamic identifiers must be reviewed separately.

### "A good CSP means XSS is impossible"

No. Output/DOM sinks must still be encoded/sanitized for their context.

### "Disabling debug is enough to secure production"

No. Secrets, authz, parsers, SQL/NoSQL, and network paths still need inspection.

### "Just set `trust proxy=true` behind a load balancer"

No. Proxy hops/subnets must match topology and direct untrusted paths must be blocked.

### "CORS is authorization"

No. CORS is primarily a browser sharing policy; APIs still need identity/resource checks.

### "Enabling CSRF prevents SQL injection"

No. CSRF and injection address two separate boundaries.

### "Framework defaults are safe in every version"

No. Defaults can change or be bypassed by custom middleware/plugins.

### "A valid YAML file proves production is using it"

No. Runtime overrides, feature flags, replicas, and platform settings can differ.

### "SQL is parameterized, so results always match the tenant"

No. BOLA/IDOR occurs when per-resource authorization is missing.

### "403/500 proves no side effects happened"

No. DB commits, queue enqueues, or network calls may already have run before the response.

### "More verbose logs make detecting injection easier"

No. Raw logs can leak PII/secrets and enable log forging or high-cardinality DoS.

### "Disabling XXE means XPath expressions are safe"

No. Parsers and evaluators are separate boundaries.

### "A passing security scanner means the review is complete"

No. Tools see only part of config/source/sink; manual review and behavioral tests remain essential.

## 79. Secure configuration review checklist

- [ ] Framework, runtime, parsers, middleware, and versions are explicitly recorded.
- [ ] Threat model covers ingress, parser, authz, interpreter, output, and tool sinks.
- [ ] Inventory exists for both source-of-truth and effective config.
- [ ] Precedence across code/config/env/CLI/platform is verified.
- [ ] All environments enforce security-critical defaults or fail-fast.
- [ ] Production debug/error details are safely disabled.
- [ ] No plaintext secrets in source/config; secret store/rotation accurate.
- [ ] API ingress enforces request/header/body size limits.
- [ ] Compressed/decoded input and nested parsers have dedicated budgets.
- [ ] Content-Type/charset and unsupported-format behavior are explicit.
- [ ] JSON runtime schemas reject wrong types/unknown fields per contract.
- [ ] Duplicate security-critical JSON keys have a policy at the raw parsing boundary.
- [ ] Raw JSON filters/objects are never spread into NoSQL/ORM.
- [ ] Dynamic SQL identifiers/sort fields use server-owned mappings.
- [ ] SQL scalar values are parameterized at driver/query APIs.
- [ ] ORM raw/native queries receive dedicated review.
- [ ] DB runtime role has least privilege, with migration role separated.
- [ ] DB connection pool/RLS tenant state cannot leak between requests.
- [ ] LDAP/XPath expressions use safe builders/variables matching grammar.
- [ ] XML parsers enforce policy on DTD/external entities/XInclude.
- [ ] Unsafe type metadata/deserialization is restricted.
- [ ] Template sources are trusted; autoescape matches context; no arbitrary raw HTML bypasses.
- [ ] Browser DOM uses safe text APIs for plain text.
- [ ] CSP/Trusted Types/headers serve as defense-in-depth, not escaping replacements.
- [ ] Redirect/header/filename APIs are structured; CR/LF control validation present.
- [ ] URL fetches check origin, scheme, IP, redirects, and network egress.
- [ ] Uploaded filenames never become filesystem storage paths.
- [ ] Archive extraction/path handling enforces confinement and quotas.
- [ ] CLI executables/argv/operands use allowlists and least privilege.
- [ ] Regex input/pattern resource budgets are tested.
- [ ] WebSocket/gRPC/GraphQL enforce state/message/complexity limits and authz.
- [ ] AI/LLM tool actions have verified principal/action/resource guards.
- [ ] CORS is not used instead of authz; CSRF matches browser auth model.
- [ ] Cookies/sessions/TLS/proxy trust match deployment topology.
- [ ] Host/origin controls do not trust headers from untrusted clients.
- [ ] URL path canonicalization matches across gateway/router/backend.
- [ ] Cache-hit/private resource paths enforce authz/tenant scoping.
- [ ] Policy errors/timeouts trigger no protected side effects (never fail open).
- [ ] Exception paths never fall back to raw SQL/HTML/NoSQL/CLI.
- [ ] Logs, metrics, and error responses contain no raw secrets/PII.
- [ ] Audit events carry provenance and bounded labels.
- [ ] Telemetry health/ingest lag/drop alerts exist.
- [ ] Running replicas/regions match source-of-truth config.
- [ ] Parser/framework upgrades review changed defaults.
- [ ] CI config lint/policy-as-code tests cover bypasses and exception expiry.
- [ ] Valid-request tests, negative-input tests, and authz tests exist.
- [ ] Security tests inspect DB/job/file/network side effects, not just HTTP status.
- [ ] Property/fuzz tests examine parser differences in a sandbox.
- [ ] Canary/rollout/rollback strategy and deployment markers exist.
- [ ] Incident runbooks never widen permissions to reduce error rates.
- [ ] Findings document source→sink, setting, effective behavior, and remediation.
- [ ] No claim of academic QA or production validation when only a draft is complete.

## 80. Summary

**Secure configuration review** ensures that settings actively running across **frameworks, middleware, libraries, proxies, databases, and deployments** enforce one coherent data-handling and authorization policy.

Six core principles:

1. **Review effective config, not files alone.** Versions, precedence, environment, flags, and running replicas can all alter behavior.
2. **Start from trust boundaries.** Raw bytes pass through parsers/normalization/validators/authorization before reaching SQL, NoSQL, XML, CLI, templates, browsers, or tools.
3. **Never conflate controls.** Strict parsers do not replace SQL parameterization; autoescape does not replace URL validation; authentication does not replace per-resource authorization.
4. **Fail closed and enforce least privilege.** If required policy/config cannot be verified, never execute the protected action; keep DB/OS/network permissions minimal.
5. **Verify via behavior and side effects.** Use positive/negative tests, check canonical resources, DB/queue/file/tool calls, telemetry privacy, and cross-environment drift.
6. **Manage the configuration lifecycle.** Versioning, review, testing, canaries, rollouts, monitoring, rollbacks, and postmortems prevent regressions or config drift in production.

An applicable workflow:

```text
Threat model and protected invariants
   → map actual framework/deployment config
   → resolve precedence and runtime effective state
   → review source/transform/sink boundaries
   → test normal, invalid, denied and outage paths
   → verify authorization and side effects
   → deploy with approval, canary and monitoring
   → detect drift and retain regression tests
```

The goal is not enabling as many security flags as possible, but **proving that the configuration actually in effect keeps untrusted data as data, grants no unintended authority, expands no execution surfaces, and creates no unsafe fallback paths during failures**.
