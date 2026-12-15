# Avoiding Token Copying into Logs, Analytics Tools, and Error Reports

> **Module:** `SECURITY_TOKEN_SECURITY_JWT` — **Security - JSON Web Token (JWT)**. **Chapter:** Data and Privacy. This article applies to all systems that issue, transmit, verify, or store JWTs, independent of programming language, platform, or framework.

## 1. Why Must Tokens Never Be Logged?

Access tokens, refresh tokens, ID Tokens, and many other JWT types can carry authentication data or act as credentials. If a bearer access token is copied, anyone holding that token can use it within the scope and lifetime accepted by the resource server. Refresh tokens can also be used to obtain new access tokens. ID Tokens, authorization codes, session cookies, JWT assertions, and DPoP proofs can likewise disclose information or authorize actions if exposed in the right context.

Writing tokens into logs, analytics tools, or error reports creates extra copies of credentials in systems not designed to store authentication secrets. These copies can:

- be retained longer than the original token's lifetime;
- be replicated across multiple storage tiers, backups, or SIEM platforms;
- be readable by more personnel or vendors than the authentication system itself;
- surface in search results, dashboards, traces, alerts, or support tickets;
- be downloaded to personal workstations or shared via email/chat;
- persist even after the token expires or the grant is revoked.

**Default principle: never record credential values in any log, trace, metric, analytics event, crash report, or support report.** Record authentication events and processing outcomes using selected metadata; never log tokens for "debugging convenience."

## 2. Data That Must Be Treated as Credentials or Sensitive Authentication Data

Three-segment JWT strings are not the only items requiring protection. Opaque tokens, cookies, and transaction codes can carry equivalent value.

| Data | Why Protection Is Needed | Default Handling |
| --- | --- | --- |
| Access token | Can invoke APIs as a bearer credential | Do not log value |
| Refresh token | Can obtain new access tokens | Do not log; strictly protect |
| ID Token | Contains authentication data, subject, and login context | Do not log raw token or payload |
| JWT client assertion / bearer assertion | Can authenticate clients or represent grants | Do not log |
| DPoP proof JWT | Replayable within validity window and carries public key info | Do not log raw proof |
| Session cookie | Can represent an authenticated session | Do not log cookie value |
| Authorization code | One-time credential exchangeable for tokens | Do not log |
| `code_verifier` | PKCE secret used when exchanging authorization codes | Do not log |
| `state` and `nonce` | Binds transactions and protects auth flows | Do not log verbatim values |
| Client secret / private key | Authentication or signing secret | Strictly never log |
| API key / password / recovery code | Credentials capable of granting access | Strictly never log |
| Token fingerprint | Can link multiple events to the same credential | Use only with purpose, protection, and access limits |

Claims inside tokens can also be personal or sensitive data: `sub`, email, name, tenant, groups, roles, scopes, address, device, `auth_time`, `acr`, and `amr`. Never log the entire decoded payload simply because the signature was stripped.

JWS JWTs are usually only signed, not encrypted. The header and payload are Base64URL-encoded, allowing any token holder to read their content. JWE encrypts the payload yet remains a sensitive credential that must not be logged. Never treat Base64URL or signatures as data-hiding controls.

## 3. Where Can Tokens Leak?

A request passes through many components. Blocking logs solely in the main application is insufficient.

| Surface | Examples of Data That May Be Recorded |
| --- | --- |
| Application logs | Authorization headers, cookies, request objects, exception messages |
| Reverse proxy / load balancer | Headers, URLs, query strings, upstream requests |
| API gateway / WAF / CDN | Request/response headers, sampled bodies, security events |
| APM / distributed tracing | Span attributes, HTTP header captures, baggage |
| Error monitoring | Breadcrumbs, request context, local variables, stack context |
| Browser analytics | URLs, form fields, event properties, session replay |
| Crash reporting | Memory snapshots, request objects, local variables, console output |
| Audit logs | Token claims or credentials copied into event content |
| Message broker / queue | Message payloads or metadata containing tokens |
| Database query logs | Bind parameter values or query contents |
| SIEM / log search | Copies forwarded from other sources |
| Support tickets | Tokens pasted into descriptions, screenshots, HARs, or debug files |
| CI/CD and test reports | Test-environment tokens or secrets from pipelines |
| Chat/email | Tokens sent to ask colleagues for troubleshooting help |

A credential can be logged at a gateway before the request even reaches the application. If redaction occurs only in the application logger, copies at the proxy or WAF remain.

Map the full data path from clients to resource servers, authorization servers, telemetry, log stores, backups, vendors, and support workflows.

## 4. Commonly Overlooked Locations

### 4.1. HTTP Headers

Headers requiring control include:

- `Authorization`;
- `Proxy-Authorization`;
- `Cookie`;
- `Set-Cookie`;
- custom headers such as `X-Access-Token`, `X-Api-Key`, `X-Session-Token`;
- `DPoP` and headers carrying assertions/proofs per profile;
- headers injected by middleware or gateways to forward credentials.

HTTP header names are case-insensitive. Redaction must normalize header names before matching, avoiding redacting `Authorization` while missing `authorization` or other casing variants.

For `Cookie`, the safe default is omitting the entire header. If logging a non-sensitive cookie part is genuinely required, the parser must properly parse cookie syntax and allowlist permitted cookie names. Never use naive string slicing, which may redact the wrong value or expose subsequent cookies after delimiters.

`Set-Cookie` is a response header; it can contain fresh session credentials. Redact both requests and responses.

### 4.2. URLs and Query Strings

Never put bearer tokens in URLs. URLs can appear in browser history, reverse proxy logs, analytics, referrers, caches, error pages, and monitoring systems.

If legacy systems still accept tokens in query strings, redact parameters such as:

- `access_token`;
- `refresh_token`;
- `id_token`;
- `token`;
- `code`;
- `code_verifier`;
- `client_secret`;
- `assertion`;
- `session`;
- `state` and `nonce` when tied to authentication transactions.

Parameter names may vary in casing or be URL-encoded. Redaction must properly parse queries, decode parameter names according to proper rules, and match against sensitive-name allowlists. Never rely solely on searching for a fixed substring in the URL.

### 4.3. Request and Response Bodies

Tokens can appear in JSON, form-urlencoded, multipart, GraphQL variables, RPC metadata, or response bodies. For instance, the token endpoint returns access tokens and refresh tokens in JSON; if an HTTP client automatically logs response bodies on errors, credentials are persisted.

Never enable global body capture for authentication endpoints. For observable endpoints, record only safe metadata such as status code, content type, response size, and processing time. If logging bodies is required to investigate business data, enforce a schema allowlist and strip credential fields before data leaves the process.

### 4.4. Exceptions and Error Messages

An exception may embed the entire request, URL, headers, or response body. Never concatenate tokens into messages for easier debugging. Never serialize raw request/response objects inside error handlers.

Safe error messages should describe the failure category and processing stage, such as `token_signature_invalid`, `token_expired`, or `refresh_grant_revoked`; never include token values, sensitive claims, or request dumps in messages.

## 5. Designing Logs with an Allowlist

The safest approach is defining a log schema containing only fields required for operations and investigation. Exclude credentials by default, then explicitly add approved metadata.

Safe event example:

~~~json
{
  "event_type": "jwt_validation",
  "request_id": "req-7f31",
  "issuer_alias": "primary-identity-provider",
  "client_alias": "customer-portal",
  "resource_alias": "orders-api",
  "token_profile": "access",
  "validation_result": "rejected",
  "reason_code": "token_expired",
  "http_status": 401,
  "duration_ms": 8,
  "token_size_bucket": "1-2kb",
  "timestamp": "2026-11-16T10:20:30Z"
}
~~~

This event supplies diagnostic context without needing the token. Issuer/client/resource names are replaced by configured aliases when real URLs or IDs could disclose topology or tenants.

A log schema can permit:

- event type and reason code;
- credential-free request/correlation IDs;
- service name or issuer/resource aliases;
- token profile type;
- verification outcome;
- status code and latency;
- token size bucket;
- policy or key-set version;
- timestamp and processing region;
- pseudonymized subject/client references when genuinely required.

Never log by default:

- raw JWTs or opaque tokens;
- Authorization/Cookie/Set-Cookie headers;
- entire claims payloads;
- private keys, client secrets, or passwords;
- authorization codes, PKCE verifiers;
- full request/response bodies;
- raw `sub`, email, name, or tenant ID unless required;
- verbatim nonces, `jti`, or DPoP proofs.

## 6. Redaction Must Happen Before Data Leaves the Source

Redaction at a central logging platform serves as a useful secondary defense, yet if a gateway or APM has already received and stored the token, masking in the SIEM does not erase the original copy.

Apply in order:

1. **At the application/client:** never pass tokens into log statements, exceptions, analytics events, or crash contexts.
2. **At middleware and HTTP clients/servers:** strip credential headers, cookies, body fields, and query parameters before logging.
3. **At proxies/gateways/WAFs:** disable credential capture; configure header, cookie, URL, and body redaction per endpoint.
4. **At APM/error SDKs:** disable automatic collection of sensitive headers/bodies; enable only allowlisted fields.
5. **At collectors and SIEMs:** apply supplementary redaction to catch upstream misconfigurations.
6. **At storage:** restrict access, retention, exports, and backups.

Never treat downstream redaction as an excuse to continue emitting raw tokens upstream. Every component requires separate configuration and verification.

### 6.1. Prefer Schema-Aware Redaction

Redaction should understand data structures:

- match header names case-insensitively;
- parse cookies and query parameters with proper syntax;
- parse JSON/forms per permitted schemas;
- redact the entire value of sensitive fields;
- traverse nested objects and arrays;
- handle aliased field names via allowlists;
- never serialize credential-bearing objects prior to redaction.

Regex can act as a supplementary detection layer, not the sole mechanism. Opaque tokens do not necessarily contain dots; JWTs may be encoded, escaped, or placed in unexpectedly named fields. A regex matching three-segment strings can miss tokens while falsely redacting non-credential data.

### 6.2. Redact the Entire Value

Do not partially mask a token and retain the remainder—such as preserving the first/last few characters—unless a clear, evaluated policy requires it. Partial tokens still enable correlation, identification, or unintended structural disclosure.

Use a simple replacement placeholder such as `[REDACTED]`. Never log decoded tokens, signature-stripped payloads, or re-encrypted tokens. Those variants may still expose sensitive data or usable credentials.

### 6.3. Fail Closed When Redaction Fails

If a logger cannot parse a field that might hold credentials, the safe choice is dropping that field or dropping the entire body/header from logs. Never log raw data simply because "redaction failed."

For token endpoints, OIDC callback endpoints, and refresh endpoints, disable body logging by default. Log only separately allowlisted technical metadata.

## 7. Configuring APM and Distributed Tracing

APMs often capture HTTP requests/responses automatically for diagnostics. This can inadvertently persist tokens inside spans.

Enforce controls:

- never capture `Authorization`, `Proxy-Authorization`, `Cookie`, `Set-Cookie`, `DPoP`, or custom credential headers;
- never capture bodies of token, callback, login, refresh, or credential-bearing endpoints;
- never place tokens in span names, attributes, events, or exception details;
- never put tokens, authorization codes, nonces, or session IDs in trace baggage;
- never record span URLs containing sensitive query strings;
- inspect auto-instrumented agents for attributes added before export;
- restrict trace read permissions and retention windows.

Trace context/baggage can propagate across many services. A token placed in baggage can spread across the entire service graph. Propagate only correlation IDs or safe metadata; never use baggage as credential transport.

## 8. Analytics Tools, Session Replay, and Telemetry

Browser analytics and session replay can record URLs, clicks, form inputs, DOM text, or network requests. Prevent these tools from collecting:

- access/refresh/ID tokens;
- session cookies;
- authorization codes;
- passwords, OTPs, and code verifiers;
- authentication form contents;
- response bodies from token endpoints;
- claim data or personal profiles unnecessary for analytics.

Configure masking on both client and collector sides. If the tool supports an allowlist mode, emit only explicitly defined events and properties. Never rely solely on masking input fields, because tokens can reside in URLs, JavaScript state, network payloads, or DOM attributes.

Appropriate analytics events include `login_completed`, `token_refresh_failed`, or `authentication_step_up_required`, paired with outcome, client type, and standardized reason codes. Never send tokens, emails, `sub`, or full claims as event properties.

## 9. Error Reports, Crash Dumps, and Technical Support

### 9.1. Error Monitoring

Error-reporting SDKs can automatically gather breadcrumbs, request contexts, local variables, and network metadata. Before exporting data externally:

- disable capture of sensitive headers/bodies;
- scrub request URLs and queries;
- remove credentials from breadcrumbs;
- never embed tokens in exception messages;
- disable local-variable capture when variables may hold tokens;
- limit allowed attached context data;
- inspect actual payloads transmitted to the vendor.

### 9.2. Crash Dumps and Memory Snapshots

Memory dumps can contain tokens even when the application never logs them. Evaluate whether full dumps are genuinely required; if so, enforce strict access controls, encryption in transit and at rest, tight retention limits, and download controls.

Never attach raw request objects or full authentication contexts to crash reports when stack traces, build versions, and reason codes suffice. Treat dump artifacts as sensitive data.

### 9.3. Support Tickets and Diagnostic Files

Never ask users to send real JWTs, refresh tokens, cookies, or authorization codes for troubleshooting. Instruct them to provide:

- request ID/correlation ID;
- timestamp and timezone;
- endpoint alias;
- HTTP status and reason code;
- client type and application version;
- token profile and size bucket;
- pseudonymized details per procedure.

If reproduction is required, use synthetic tokens in a test environment with dedicated test keys. HAR files, network traces, screenshots, and console exports must be inspected and redacted before sharing.

## 10. Correlation Without Storing Raw Tokens

Operations teams sometimes need to determine whether multiple events involve the same credential—for instance, investigating refresh token reuse. Storing raw tokens is unnecessary for this.

One option is computing an HMAC fingerprint using a secret key dedicated exclusively to correlation:

~~~text
fingerprint = truncate(
    HMAC_SHA256(correlationKey, rawToken),
    128_bits
)
~~~

Enforce these conditions:

- use a dedicated HMAC key; never reuse signing keys or encryption keys;
- manage versioning and rotation for the correlation key;
- restrict who can read fingerprints;
- generate fingerprints only for approved investigative purposes;
- never use fingerprints as high-cardinality metric labels;
- never substitute fingerprints for token validation or authorization;
- limit retention and cross-system linkability.

A fingerprint remains pseudonymized data capable of linking events to the same credential. It is not fully anonymous data. If token-level correlation is unnecessary, do not generate fingerprints.

Never default to unkeyed raw SHA-256 of tokens without evaluation. HMAC prevents someone with only log access from testing candidate tokens offline without the HMAC key, though the HMAC key itself must be protected.

## 11. Minimizing Claim Data in Audits and Telemetry

Even after redacting tokens, logs can still capture copied claims. Logging full `sub`, `email`, `groups`, `roles`, `tenant_id`, `acr`, and `amr` creates sensitive behavioral profiles.

Distinguish:

- **Authentication events:** which user/app authenticated, outcome, and timestamp at required granularity.
- **Authorization events:** allow/deny decision, resource class, action, and reason code.
- **Token lifecycle events:** issuance, refresh, revocation, expiry, or reuse detection.
- **Security incident events:** suspected credential exposure, failed proof, or replay.

Use controlled internal identifiers or pseudonymized subject references when investigation is required. Never use email or name as default log identifiers. When role/scope context is needed, log policy categories or standardized permissions rather than full claims.

Also cap metric cardinality. Never use tokens, `sub`, `jti`, email, or session IDs as metric labels; they inflate storage and can disclose identity. Metrics should use reason codes, token profiles, client classes, resource aliases, and buckets.

## 12. Access Controls, Retention, and Log Data Sharing

Redaction is the first step; stored log data still requires governance.

- Enforce role-based access control by job need.
- Separate log administration rights from authentication system access where possible.
- Encrypt logs in transit and at rest.
- Audit searches, exports, and sharing of sensitive data.
- Limit retention to operational purpose and legal obligations.
- Govern backups, snapshots, archives, and vendor replicas.
- Restrict downloading logs to personal devices.
- Purge or expire data on defined schedules across manageable copies.
- Evaluate storage locations, vendors, and cross-border access.
- Never paste logs containing sensitive data into public workspaces or unapproved AI tools.

If a token is discovered in a log store, inspect all replicas, access controls, retention, and backups; never assume deleting one record from a dashboard erases every copy.

## 13. Before-and-After Redaction Examples

### 13.1. Insecure Log

~~~text
POST /oauth/token?client_id=portal
Authorization: Basic [CLIENT-CREDENTIAL]
Content-Type: application/x-www-form-urlencoded

grant_type=refresh_token&refresh_token=[REFRESH-TOKEN]

Response:
{
  "access_token": "[ACCESS-TOKEN]",
  "refresh_token": "[ROTATED-REFRESH-TOKEN]",
  "token_type": "Bearer",
  "expires_in": 300
}
~~~

If an HTTP logger records requests and responses like this, it stores the client credential, the old refresh token, and the newly issued tokens.

### 13.2. Safer Log

~~~json
{
  "event_type": "oauth_token_refresh",
  "request_id": "req-a81c",
  "client_alias": "portal",
  "grant_reference": "grant-9d2f",
  "result": "success",
  "access_token_ttl_seconds": 300,
  "refresh_rotation": "performed",
  "http_status": 200,
  "duration_ms": 42,
  "timestamp": "2026-11-16T10:20:30Z"
}
~~~

The second event captures outcomes and essential metadata without logging token responses, request bodies, or Authorization headers.

### 13.3. Exceptions Should Not Contain Response Bodies

Insecure:

~~~text
Refresh failed. Response was: [FULL TOKEN RESPONSE]
~~~

Safer:

~~~text
Token refresh rejected: reason=refresh_grant_revoked request_id=req-a81c
~~~

Reason codes should come from a standardized set. Never log arbitrary server payloads or unsanitized attacker inputs, which can also cause log injection.

## 14. Redaction Rollout Workflow

An applicable workflow:

1. **Inventory credentials:** identify all tokens, cookies, codes, keys, and sensitive headers.
2. **Map data flows:** list clients, gateways, proxies, services, APMs, analytics, crash reporting, SIEMs, backups, and support.
3. **Define an allowlist log schema:** specify permitted fields per event type.
4. **Disable default capture:** especially for Authorization, Cookie, Set-Cookie, authentication endpoint bodies, and query strings.
5. **Implement source-side redaction:** scrub headers, cookies, URLs, bodies, exceptions, and telemetry prior to export.
6. **Add defense-in-depth:** apply supplementary detection/redaction at collectors and SIEMs.
7. **Minimize personal data:** pseudonymize subjects, alias issuers/clients, and drop unneeded claims.
8. **Secure log stores:** enforce RBAC, encryption, auditing, retention, and export controls.
9. **Test every sink:** inject synthetic canary credentials to verify none appear in logs/traces/reports.
10. **Monitor configuration:** re-verify after every upgrade to agents, gateways, SDKs, or newly added services.

Diagram:

~~~mermaid
flowchart TD
    A["Request / Response with credential"] --> B["Application and middleware"]
    B --> C["Allowlist event schema"]
    C --> D["Redact headers, cookies, URLs, bodies, exceptions"]
    D --> E["APM / Proxy / Analytics / Error SDK"]
    E --> F["Additional collector redaction"]
    F --> G["Log store / SIEM"]
    G --> H["RBAC, encryption, audit, retention"]
    D --> I["Safe operational metadata"]
    I --> G
    J["Canary tests and config audits"] --> D
    J --> E
    J --> F
~~~

Collector-level redaction is a backup layer. Upstream components must still avoid capturing credentials before emitting data.

## 15. Testing to Detect Leakage

Testing must cover the entire pipeline, not merely logger unit tests.

| Category | Test | Expected Result |
| --- | --- | --- |
| Authorization header | Send canary bearer token | No raw token appears in logs |
| Header casing | Use `authorization`, `AUTHORIZATION` | All variants redacted |
| Cookie | Send session cookie in request | Cookie value does not appear |
| Set-Cookie | Server issues session cookie | Response cookie is not logged |
| Custom header | Send `X-Access-Token` or registered header | Redacted |
| Query | Put token/code in query string | Logged URL contains no sensitive value |
| JSON body | Token inside nested object/array | Sensitive fields stripped |
| Form body | Refresh token and code verifier | Body is not captured |
| Token endpoint response | Response contains access/refresh token | No response body in telemetry |
| Exception | Error containing request/response object | Message and context contain no credentials |
| APM | HTTP auto-instrumentation | Spans contain no credential headers/bodies |
| Analytics | Session replay/form capture | Does not collect tokens or auth fields |
| Crash report | Local context holds token | Token is not attached |
| Support export | HAR and screenshots | Redaction step verified before sharing |
| Log injection | Values with newlines/control characters | Cannot forge log records |
| Correlation | Policy-approved fingerprint enabled | Only HMAC fingerprint allowed; raw token absent |
| Retention | Retention period expires | Data purged per policy across managed copies |
| Config drift | SDK/agent upgrade | Tests confirm redaction remains active |

### 15.1. Using Synthetic Canary Credentials

In a test environment, create a dedicated canary string with zero real privileges, then pass it through all processing paths:

- Authorization headers;
- cookies;
- query parameters;
- request/response bodies;
- exceptions;
- trace attributes;
- analytics events;
- simulated crash reports.

Then search for the canary across every test sink. If it surfaces anywhere, the pipeline fails. Never use production tokens as redaction test data.

### 15.2. Testing After Configuration Changes

Redaction can silently break when:

- adding a new APM agent;
- upgrading a gateway;
- enabling debug mode;
- adding HTTP middleware;
- changing event schemas;
- enabling session replay;
- switching error-monitoring vendors.

Integrate canary tests into CI/CD and periodically audit production configurations. A setting that passed in an earlier version does not guarantee safety after instrumentation changes.

## 16. Handling Tokens Already Written to Logs

If raw tokens or credentials are discovered in logs, treat it as a credential exposure incident and assess data usability.

1. Identify credential type, issuer, client, subject, audience, and logging timestamp.
2. Identify every log sink, index, trace, analytics store, crash report, export, backup, and vendor that received a copy.
3. Determine who has read access or accessed the data.
4. Assess whether the token remains valid; review access logs for anomalous usage.
5. Revoke associated refresh tokens/grants or sessions where applicable.
6. For JWT access tokens, apply revocation/introspection/denylists if supported; otherwise assess remaining validity window and mitigate per policy.
7. If client secrets or private signing keys leaked, rotate credentials/keys under key-management procedures.
8. For authorization codes or PKCE verifiers, inspect transactions and invalidate active grants.
9. Restrict log access and coordinate purging/redacting manageable copies per retention/incident procedures.
10. Fix the logging source and add regression tests before closing the incident.

Do not merely delete the token from one dashboard. Check downstream replicas, exports, backups, and downloaded artifacts. If backups cannot be purged immediately, restrict access and allow safe expiration per approved schedules.

## 17. Mistakes to Avoid

- Logging raw JWTs for debugging convenience.
- Thinking signed or Base64URL JWTs need no protection.
- Redacting Authorization while forgetting Cookie, Set-Cookie, DPoP, or custom headers.
- Masking tokens only in application logs while ignoring gateways, proxies, and APMs.
- Disabling redaction in debug mode or staging environments holding real data.
- Logging full request/response bodies from token endpoints.
- Logging exceptions containing request objects or response bodies.
- Sending tokens to analytics, session replay, crash reports, or support tickets.
- Decoding JWTs and logging all claims instead of the raw token.
- Relying on JWT-matching regex as the sole defense.
- Masking only a few leading/trailing characters while keeping the rest.
- Using token fingerprints in metric labels or broadening read access to fingerprints.
- Using unkeyed hashes without assessing correlation and guessing attacks.
- Retaining logs indefinitely or neglecting backups/exports.
- Using production credentials for canary tests.
- Falling back to logging raw data when redaction throws an error.

## 18. Implementation Checklist

**Credential inventory:**

- [ ] List access tokens, refresh tokens, ID Tokens, assertions, DPoP proofs, session cookies, and authorization codes.
- [ ] Add passwords, client secrets, private keys, API keys, PKCE verifiers, and recovery codes to log-prohibition lists.
- [ ] Identify claims/PII to restrict in audits and telemetry.

**Log sources:**

- [ ] Applications, HTTP clients/servers, and middleware do not log credentials.
- [ ] Proxies, gateways, CDNs, and WAFs disable or redact sensitive headers/bodies/queries.
- [ ] APM/tracing does not capture auth headers, cookies, bodies, or credential-bearing baggage.
- [ ] Analytics/session replay and crash SDKs enforce proper masking.
- [ ] Support/HAR/screenshots follow a pre-sharing redaction workflow.

**Redaction and schemas:**

- [ ] Log events follow an allowlist schema.
- [ ] Redaction matches headers case-insensitively.
- [ ] Cookies, Set-Cookie, URLs, JSON/form bodies, and exceptions are handled.
- [ ] Redaction executes before data leaves the source.
- [ ] If redaction fails, fields or payloads are dropped.
- [ ] Regex serves only as a supplementary layer, not the sole control.

**Operations and testing:**

- [ ] Log stores enforce RBAC, encryption, auditing, and retention.
- [ ] Subjects/clients/issuers are aliased or pseudonymized where appropriate.
- [ ] Token fingerprints are used only when needed and are protected.
- [ ] Canary tests check every sink and re-run after SDK/agent upgrades.
- [ ] Procedures exist for handling logged or exported credentials.
- [ ] Production tokens are never used in testing.

## 19. References

- [RFC 6750 — The OAuth 2.0 Authorization Framework: Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): bearer token transport and credential exposure risks.
- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): access tokens, refresh tokens, and authorization codes.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): protecting tokens and mitigating credential leakage.
- [RFC 7519 — JSON Web Token (JWT)](https://www.rfc-editor.org/rfc/rfc7519): JWT structure and registered claims.
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449): DPoP proofs and token binding.
- [OWASP Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html): data to exclude from logs, log controls, and log protection.
- [OWASP Secrets Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Secrets_Management_Cheat_Sheet.html): secret management, lifecycle, and access control.
- [OWASP Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html): access control and least-privilege principles.

**Takeaway:** Tokens are credentials, not debug data. Design logs with allowlists, redact headers/cookies/URLs/bodies at the source, disable automatic capture in APMs and analytics, keep tokens out of exceptions and support reports, and test every sink with synthetic canaries. When tokens are logged, treat and handle the event as a credential exposure incident.
