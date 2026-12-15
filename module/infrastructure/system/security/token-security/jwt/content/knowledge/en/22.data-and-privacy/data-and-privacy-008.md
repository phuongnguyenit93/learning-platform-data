# Masking Tokens During Debugging and Using Synthetic Sample Data

JWT access tokens, refresh tokens, ID Tokens, and session credentials are all sensitive data. When they appear in logs, screenshots, traces, support tickets, or documentation examples, anyone with read access to those artifacts can extract and reuse those credentials. Safe debugging must therefore start where data is collected, log only strictly necessary fields, and substitute controlled synthetic values for real credentials.

This lesson belongs to the **Data and Privacy** chapter of the **Security – JSON Web Token (JWT)** module. It covers masking tokens in logs and observability tools, distinguishing masking from pseudonymization, generating sample data free of real secrets, and establishing safe debugging/testing workflows across any language, runtime, or platform.

## 1. Why Must Tokens Be Hidden During Debugging?

Bearer tokens are credentials: any party possessing a valid token can attempt to use it within its granted permissions. Tokens can surface outside official storage in many situations:

- HTTP request/response logging at clients, gateways, reverse proxies, or resource servers.
- Distributed tracing, APM, telemetry, and error reporting.
- Exception messages, crash dumps, diagnostic bundles, and support bundles.
- Browser developer tools, console output, and mobile device logs.
- CI/CD output, test reports, build artifacts, and pipeline variable dumps.
- Support tickets, internal chat, email, screenshots, and technical docs.
- Database audits, analytics events, message queues, and replay logs.

A token written to logs can outlive the token inside the application because logs are replicated, indexed, backed up, and shared across systems. Revoking the token can curtail future use, yet does not erase previously stored copies.

### 1.1. JWT Does Not Mean Secret Encrypted Data

JWS typically protects integrity and issuing origin via signatures/MACs. A JWS Compact payload can be Base64url-decoded and read without any secret key. Thus, never place PII, credentials, or sensitive business data into payloads under the assumption that only key holders can read them.

JWE encrypts content, yet the entire JWE remains a credential requiring protection. Anyone holding a valid JWE access token can still present it per the resource server's policy.

Principles:

- Never log raw JWTs, whether JWS or JWE.
- Never log the full payload just to inspect one claim.
- Never assume masking only the signature suffices; headers and payloads can still expose sensitive data.
- Never assume expired tokens make logs harmless.
- Never use real tokens in documentation, screenshots, examples, or test fixtures.

## 2. Identify Which Data Must Be Protected

Fields named `token` are not the only secrets. Identify credentials by both context and field name.

| Data | Sensitivity Level | Handling During Logging/Debugging |
| --- | --- | --- |
| Access token/JWT | Highly sensitive | Do not log value; redact completely |
| Refresh token | Highly sensitive | Do not log value; redact completely |
| ID Token | Sensitive | Do not log raw token; claims may contain PII |
| Authorization header | Highly sensitive | Redact entire header value |
| Cookie/Set-Cookie with session | Highly sensitive | Redact cookie value |
| Client secret/private key | Highly sensitive | Do not log; manage in secret store |
| Authorization code | Highly sensitive | Redact; codes exchange for tokens |
| Password/OTP/recovery code | Highly sensitive | Do not log value |
| `sub`, email, phone, tenant ID | Identifying data | Log only when needed and per privacy policy |
| `iss`, `aud`, `scope`, `typ` | Security metadata | Can allowlist-log if non-revealing |
| `exp`, `iat`, `nbf` | Time metadata | Can log for diagnostics |
| `jti`, `sid` | Token/session identifiers | Treat as linkable sensitive data; limit and pseudonymize if needed |

This list is a starting point. Every system must maintain a data inventory covering the headers, cookies, bodies, query parameters, claims, log fields, and telemetry attributes it actually processes.

### 2.1. Do Not Log Full Claims for Convenience

Payloads can contain:

- Email, name, phone number, or employee ID.
- Tenant, groups, roles, and permissions.
- Session identifiers or account-linking identifiers.
- Device details, location, or authentication methods.
- Business data that log readers have no need to see.

To verify a token mapped properly, log only allowlisted, minimized metadata. For instance, log the issuer profile, normalized audience, scope decision, and validation outcome instead of dumping all claims.

## 3. Masking, Redaction, and Pseudonymization Differ

Data-protection techniques serve distinct goals. Do not label all of them generically as "masking tokens."

| Technique | How It Works | Can Original Data Be Recovered? | Appropriate Example |
| --- | --- | --- | --- |
| Redaction | Strips sensitive values from records | Not from the redacted record | `Authorization: [REDACTED]` |
| Masking | Replaces part of a value with masking characters | Can partially reveal data | `user-****42` |
| Pseudonymization | Replaces identifiers with linkable pseudonyms under controlled mechanisms | Re-linkable with key/mapping table | HMAC subject ID |
| Anonymization | Transforms data so re-identification is no longer reasonably possible | Should not be recoverable | Sufficiently large aggregate statistics |
| Synthetic data | Generates fresh data without using real secrets as inputs | No real counterpart exists | Fake users, tenants, and JWTs for tests |

For bearer tokens, **complete redaction** is the default choice. Partial masking—such as keeping the first/last 8 characters—still produces a stable identifier capable of correlating records and disclosing unnecessary details. Use fingerprints only for specific investigative purposes after risk assessment.

### 3.1. Redaction

Before redaction:

~~~http
Authorization: Bearer <SYNTHETIC_TOKEN_VALUE>
~~~

After redaction:

~~~http
Authorization: [REDACTED]
~~~

Do not strip only the word `Bearer`; remove the entire credential value. If `[REDACTED]` appears only in a dashboard UI while raw values stay in backend storage, the pipeline still retains secrets.

### 3.2. Partial Masking Is Not a Safe Default for Tokens

Example of a partially masked value:

~~~text
eyJhbGci...signature
~~~

Truncated values can still:

- Allow correlating requests across multiple systems.
- Reveal header/payload prefixes or token structure.
- Aid searching for the token in other records.
- Be combined with other data to identify credentials.

For tokens, retaining prefixes/suffixes is unnecessary for normal debugging. Log request IDs, issuer profiles, validation results, or keyed fingerprints when correlation is genuinely needed.

### 3.3. Pseudonymization via HMAC Fingerprints

When determining whether two events involve the same token without storing the token, compute a fingerprint via HMAC with a dedicated logging key:

~~~text
token_fingerprint = HMAC-SHA-256(logging_key, raw_token)
~~~

An HMAC fingerprint is not a substitute token and is never sent to resource servers. It serves solely as a log correlation key.

Requirements:

- Use a dedicated HMAC key for logging; never reuse signing keys, encryption keys, or client secrets.
- Store the key in a secret manager and restrict usage permissions.
- Never log the HMAC key.
- Evaluate whether fingerprints create cross-system user/session linkability.
- Enforce rotation and retention for keys/fingerprints.
- Never substitute fingerprints for raw-token redaction.

Fingerprints are unnecessary in most operational logs. Request IDs or trace IDs usually suffice to tie together events within a request.

## 4. Where Must Redaction Occur?

Redaction works best **before sensitive data enters logs, traces, or telemetry exporters**. Masking only in log-viewing UIs is insufficient because raw values may persist in backend storage, indexes, archives, or replicas.

~~~mermaid
flowchart LR
    A["HTTP request / token"] --> B["Source instrumentation"]
    B --> C["Allowlist and redaction"]
    C --> D["Structured log / trace"]
    D --> E["Collector / exporter"]
    E --> F["Log/APM storage"]
    F --> G["Dashboard / support"]
    X["Raw credential"] -. "Must not enter" .-> D
~~~

### 4.1. Layers to Inspect

| Layer | Data That May Be Recorded | Required Action |
| --- | --- | --- |
| Client/browser | Console, network capture, local diagnostics | Never log tokens; scrub data before sending reports |
| Mobile app | Device logs, crash reports, analytics | Redact headers/credentials; control diagnostic bundles |
| CDN/WAF/load balancer | Request headers, URLs, queries | Disable sensitive header logging; redact credential queries |
| API gateway/reverse proxy | Authorization, Cookie, upstream headers | Configure field-level redaction before access logs |
| Resource service | Request dumps, exceptions, debug logs | Structured logging with allowlists |
| Service mesh | Proxy access logs and trace attributes | Redact headers at sidecar/gateway proxies |
| APM/tracing | Span attributes, baggage, request capture | Never place credentials in spans/baggage |
| Error tracker | Breadcrumbs, request context, stack context | Scrub prior to export and inspect stored payloads |
| CI/CD | Env dumps, command output, test reports | Mask secrets and avoid printing request headers |
| Support workflow | Tickets, chat, screenshots | Share only synthetic or scrubbed data |

### 4.2. Redact at Source and at Collector

Use defense-in-depth layers:

1. Applications never emit logs containing credentials initially.
2. HTTP instrumentation strips sensitive headers/cookies prior to serialization.
3. Proxy/gateway redaction guards edge request captures.
4. Collectors apply fallback defensive rules if sensitive data slips past.
5. Dashboards enforce strict access controls and retention.

Collector-side redaction is a safety net, not an excuse for applications to continue emitting raw tokens.

## 5. Use Allowlists Instead of Logging Everything and Trying to Redact

Denylist redaction hides only known fields. A new field like `session_credential`, `jwt_value`, or `delegation_token` slips through if developers forget to add rules.

With structured logging, prefer allowlisting permitted fields:

~~~json
{
  "event": "jwt.validation",
  "request_id": "req-7f31",
  "issuer_profile": "corporate",
  "audience": "https://billing-api.example",
  "token_type": "access_token",
  "signature_valid": true,
  "time_valid": true,
  "scope_decision": "invoice:read",
  "authorization_result": "allowed",
  "duration_ms": 8
}
~~~

This example contains no raw JWT, Authorization header, refresh token, or full claims. Issuer profile names and audiences should be logged only when they do not expose sensitive configuration.

### 5.1. Fields to Exclude by Default

~~~text
authorization
proxy-authorization
cookie
set-cookie
access_token
refresh_token
id_token
token
client_secret
client_assertion
assertion
password
otp
recovery_code
authorization_code
private_key
~~~

This list is non-exhaustive. Field names vary across APIs and applications; base rules on data inventories and empirical testing.

### 5.2. Look Beyond Field Names

Credentials can reside in:

- Authorization headers or custom headers.
- Cookie or Set-Cookie headers.
- Query strings and paths.
- JSON/form bodies.
- Nested objects or arrays.
- Library-generated exception messages.
- Trace baggage or custom span attributes.
- Redirect URLs or Referer headers.

Do not rely on a single regex to guard every format. Parse request structures per protocol, pinpoint credential locations, and strip fields prior to logging.

## 6. Safe Logging Examples During JWT Verification

### 6.1. Insecure Log

~~~json
{
  "message": "JWT validation failed",
  "authorization": "Bearer <REAL_TOKEN_WOULD_BE_HERE>",
  "decoded_payload": {
    "sub": "real-user-identifier",
    "email": "person@example.com",
    "role": "billing-admin",
    "tenant": "customer-17"
  }
}
~~~

Issues:

- Raw bearer tokens can be replayed.
- Email and subject are written to logs.
- Role and tenant can expose permission structures and customers.
- Log readers may not need this data to diagnose errors.

### 6.2. Minimized Log

~~~json
{
  "event": "jwt.validation",
  "request_id": "req-7f31",
  "issuer_profile": "corporate",
  "validation_stage": "signature",
  "result": "rejected",
  "failure_code": "invalid_signature",
  "duration_ms": 4
}
~~~

To identify which claim failed, log controlled error codes such as `expired`, `wrong_audience`, `unknown_issuer`, or `invalid_signature`. Never put tokens, verbatim payloads, or credential-bearing exceptions into messages.

### 6.3. Avoid Over-Detailed Responses

Client responses should be clear enough to handle errors, without returning:

- Raw tokens or partial tokens.
- Public/private key material.
- Full payloads.
- Sensitive claim values.
- Internal details of JWKS lookups or issuer registries.

Return generic error codes and use request IDs so operations teams can inspect scrubbed logs.

## 7. Generating Safe Sample JWTs for Docs and Testing

Sample data should be generated fresh for illustration. Never take tokens from production, staging with real data, or employee/customer accounts and tweak a few characters.

### 7.1. Rules for Generating Synthetic Data

- Use fake subjects such as `demo-user-01`, never real emails/names.
- Use fake tenants such as `demo-tenant`.
- Use reserved example domains such as `identity.example` or `api.example`.
- Use narrowly scoped fake scopes and roles.
- Use fixed timestamps in tests or simulated clocks.
- Never embed personal data, customer IDs, phone numbers, or real transaction records.
- Never use production private keys, shared secrets, or signing keys.
- Isolate fixtures in separate test environments and exclude them from production runtimes.

Synthetic payload example:

~~~json
{
  "iss": "https://identity.example",
  "sub": "demo-user-01",
  "aud": "https://api.example",
  "scope": "profile:read",
  "tenant": "demo-tenant",
  "iat": 2000000000,
  "nbf": 2000000000,
  "exp": 2000000300,
  "jti": "demo-token-0001"
}
~~~

This is an illustrative payload, not a signed token, and represents no real account. Fixed timestamps suit tests with controlled clocks; never use them as defaults in production.

### 7.2. Clear Placeholders for Documentation

When docs only need to show where a token sits in a request, use placeholders that cannot be mistaken for credentials:

~~~http
GET /v1/profile HTTP/1.1
Host: api.example
Authorization: Bearer <SYNTHETIC_ACCESS_TOKEN>
~~~

Never use partially masked real tokens as examples. Never copy a token from browser developer tools and edit its payload; the original token may linger in clipboards, undo histories, screenshots, or temporary files.

### 7.3. JWT Fixtures Should Be Built in Test Environments

When tests require a validly signed JWT:

1. Use dedicated test issuers and audiences.
2. Generate random test keys completely isolated from all other environments.
3. Configure only the corresponding public key in test verifiers.
4. Limit lifetime and permissions of test tokens.
5. Never share test keys with production or staging.
6. Retire/rotate test keys according to fixture lifecycles.
7. Ensure production never trusts test issuers or test keys.

A validly signed fixture is valid only in its test profile. Never commit static private keys or HMAC secrets into repositories thinking "it's just for tests"; if production accidentally trusts that key/issuer, fixtures become accepted credentials.

## 8. Using Sample Data Across Test Scenarios

A solid fixture suite covers both valid and failure cases, with all values synthetic.

| Fixture | Goal | Sample Data |
| --- | --- | --- |
| Valid access token | Success flow | `demo-user-01`, test API audience, `profile:read` scope |
| Expired token | Test expiration | `exp` earlier than test clock |
| Not-yet-valid token | Test `nbf` | `nbf` later than test clock |
| Wrong audience | Test resource boundaries | `aud` set to `https://other-api.example` |
| Unknown issuer | Test trust registry | `iss` set to `https://untrusted.example` |
| Invalid signature | Test integrity | Token signed by a test key outside registry |
| Missing claim | Test schema | Omit `exp` or `sub` per test profile |
| Wrong claim type | Test parser | `exp` as a string instead of a number |
| Oversized token | Test input bounds | Controlled large synthetic payload |
| PII redaction | Test log scrubber | Fake email/phone marked test-only |

Never use production credentials as negative-test fixtures. Real tokens can accidentally reach real endpoints if environment settings are misconfigured.

### 8.1. Separating Test Data from Production Environments

- Use separate issuers, audiences, JWKS, and keys.
- Isolate secret stores and access controls.
- Separate endpoints, network routes, and accounts.
- Block production from calling test authorization servers and vice versa.
- Use deployment guards to flag test issuers/keys in production configs.
- Never place test tokens in sample configs that might be copied verbatim to production.

## 9. Safe Debugging by Scenario

### 9.1. When a Token Fails Verification

Never print the entire token to diagnose failures. Log:

- Request ID or trace ID.
- Selected issuer profile (when safely determined).
- Failure stage: parse, key lookup, signature, issuer, audience, time, or schema.
- Standardized error code.
- Key ID if allowed by policy; never log key material.
- Config/validator version.

To reproduce, mint a synthetic fixture exhibiting the same error: bad signature, wrong audience, expired, or missing claim.

### 9.2. When Claims Must Be Inspected

Never dump the full payload. View only required allowlisted claims, preferring synthetic or pseudonymized values. For example, log `audience_match=false` rather than logging the entire `aud`.

If inspecting real personal data is unavoidable during a real incident, follow an approved data-access workflow with restricted viewers, defined purpose, time bounds, and auditing. Never put that data into regular logs or broad-access tickets.

### 9.3. When Reproducing Requests

Construct a fresh sample request:

~~~http
GET /v1/invoices/demo-invoice-01 HTTP/1.1
Host: billing-api.example
Authorization: Bearer <SYNTHETIC_ACCESS_TOKEN>
X-Request-ID: req-demo-0001
Accept: application/json
~~~

Never export HARs, curl commands, or Postman collections containing real credentials and send them as-is. Before sharing, scrub headers, cookies, queries, bodies, and URLs; better yet, rebuild requests with synthetic data.

## 10. Commonly Missed Leakage Sources

### 10.1. Browser and Mobile Diagnostics

- Browser consoles may print request or response objects holding headers.
- HAR files can contain Authorization, Cookie, and query strings.
- Screenshots can expose tokens in network panels.
- Mobile crash reports can attach request metadata or memory context.
- Clipboards, autofill, recent apps, and backups can retain data unexpectedly.

Share diagnostic bundles only after scrubbing and manual inspection. Disable or restrict network capture in production environments.

### 10.2. CI/CD and Test Output

- Shell tracing or verbose mode can print commands containing tokens.
- Environment dumps can print secret variables.
- Test assertions can print entire requests on failure.
- Snapshot tests can persist headers and payloads.
- Build artifacts can include config files, fixtures, or request dumps.

CI/CD masking is only an auxiliary layer. Keep secrets out of command lines and output; use proper secret injection, disable shell tracing, and inspect artifacts before storing them.

### 10.3. Proxies, APMs, and Tracing Baggage

An application may redact access logs while an APM agent still collects request headers automatically. Distributed tracing baggage can travel across multiple services and persist in spans.

- Disable capturing sensitive headers.
- Never place tokens into baggage or span attributes.
- Check whether sampling/debug modes enable request/response body capture.
- Confirm redaction executes prior to export.
- Inspect stored traces, archived copies, and vendor-transmitted payloads.

## 11. Incident Response When a Real Token Leaks

If a raw token appears in logs, tickets, screenshots, or diagnostic bundles, treat it as a credential exposure incident. Deleting a record from the UI does not guarantee copies are gone.

Core workflow:

1. **Identify credential type:** access token, refresh token, ID Token, authorization code, or client secret.
2. **Assess usability:** is it still unexpired, what audience, what scopes, is it sender-constrained?
3. **Limit misuse:** revoke associated tokens/grants or sessions where supported; rotate exposed secrets/keys.
4. **Scope all copies:** log indexes, archives, traces, tickets, chats, artifacts, backups, and downloads.
5. **Restrict access:** lock read or sharing permissions on credential-bearing records.
6. **Clean up per retention policy:** handle copies under deletion/retention procedures and applicable legal rules.
7. **Investigate misuse:** inspect audit events using request IDs, keyed token fingerprints, or safe metadata.
8. **Fix the emission source:** configure redaction in instrumentation, proxies, collectors, and test pipelines.
9. **Regression test:** send a synthetic canary token and confirm no sink logs raw values.

Never paste a real token into analysis tools, chatbots, issue trackers, or external utilities to "check if it's still valid." When verification is necessary, use controlled internal validators under incident response procedures.

## 12. Testing Redaction

Test redaction as a security control, not merely by glancing at a dashboard.

### 12.1. Testing Credential Locations

| Location | Test Input | Expected Outcome |
| --- | --- | --- |
| Authorization header | Bearer synthetic token | Header value completely redacted |
| Proxy-Authorization | Synthetic credential | Value redacted |
| Cookie | Fake session cookie | Cookie value redacted |
| Set-Cookie | Fake session cookie | Secret value absent from logs |
| Query string | `access_token=synthetic` | Query value stripped or redacted |
| JSON body | `refresh_token` in nested object | Sensitive field redacted |
| Exception | Error message holding fake token | Token absent from error report |
| Trace span | Fake header/token attribute | Attribute stripped before export |
| CI output | Secret test marker | Marker absent from output/artifacts |
| Screenshot/HAR | Request with synthetic credential | Shared file contains no raw value |

### 12.2. Using Synthetic Canary Secrets

Create a dedicated test canary string such as:

~~~text
CANARY_SECRET_DO_NOT_LOG_7F31A9
~~~

Inject the canary into each controlled test location, send requests across the entire pipeline, and search for the canary in:

- Application logs.
- Proxy/gateway logs.
- Trace/APM storage.
- Error reports.
- CI output and test artifacts.
- Diagnostic bundles.

The check passes when the raw canary appears in zero log stores, leaving only redacted placeholders or safe audit events.

Canaries are fake data; never use them as real credentials. Never run canary tests against production without proper operational planning and approval.

### 12.3. Auditing Allowlists

Whenever adding a new field to structured logs:

1. Exclude the field by default.
2. The data owner defines its purpose and sensitivity.
3. The field is reviewed and added to the allowlist only if genuinely needed.
4. Tests verify the field carries no unexpected tokens/PII.
5. Monitor schema changes and inspect collectors/downstream consumers.

## 13. Checklist for Safe Debugging and Sample Data

### Before Debugging

- [ ] Identify where logs, traces, screenshots, HARs, and diagnostic bundles will be stored.
- [ ] Use synthetic accounts, tenants, and tokens.
- [ ] Never copy production tokens into debugging tools.
- [ ] Disable unnecessary wire logging and body capture.
- [ ] Identify claim fields holding PII or sensitive identifiers.

### When Logging

- [ ] Redact Authorization and Proxy-Authorization.
- [ ] Redact Cookie, Set-Cookie, and token fields in bodies/queries.
- [ ] Never log raw JWTs or entire payloads.
- [ ] Use structured logging with allowlists.
- [ ] Log failure codes, request IDs, and validation stages instead of credentials.
- [ ] Never put tokens into trace baggage, span attributes, or exceptions.
- [ ] Prefer request IDs for correlation; use HMAC fingerprints only when justified.

### When Creating Fixtures

- [ ] Subject, tenant, email, and resource IDs are all synthetic.
- [ ] Issuers, audiences, and endpoints use test/example domains.
- [ ] Test keys and secrets are completely isolated from production.
- [ ] Fixtures contain no real personal data or real credentials.
- [ ] Production does not trust test issuers/keys.
- [ ] Sample tokens in docs use clear placeholders.

### When Sharing Results

- [ ] Scrub HARs, screenshots, curl commands, Postman collections, and tickets.
- [ ] Inspect log storage, archives, and exports.
- [ ] Share only on a need-to-know basis.
- [ ] Enforce appropriate retention and access controls.
- [ ] Maintain revocation/rotation procedures if raw tokens leaked.

## 14. Real-World Scenarios

### Scenario A — Debug Logs Record Full Authorization Headers

A 401 error prompts a team to enable request logging. Logs capture the entire Authorization header and ship it to an APM accessible by multiple teams.

**Lesson:** redaction must happen prior to logging/export; debugging never requires raw bearer tokens.

### Scenario B — Dashboard Masks Tokens While Storage Retains Raw Values

The log UI displays `[REDACTED]`, yet the collector stored the raw header in indexes and archives.

**Lesson:** inspect raw events in storage and all replicas; UI masking is insufficient.

### Scenario C — Partial Masking of JWTs

Support teams keep prefixes/suffixes to recognize tokens across logs. Those values still enable linking and can reveal structure.

**Lesson:** redact completely; use request IDs or keyed HMAC fingerprints when correlation is needed.

### Scenario D — Production Token Left in a Postman Collection

An engineer exports a collection to share with a teammate. Real tokens remain inside Authorization headers and environment variables.

**Lesson:** rebuild requests with synthetic tokens; scrub collections, environments, history, and attachments.

### Scenario E — Tests Share a Signing Key with Production

Test fixtures signed with a hardcoded secret are reused in production. Sample tokens could be accepted by production if issuer/audience/profile align.

**Lesson:** isolate issuers, keys, audiences, and secrets per environment; never share test keys.

### Scenario F — PII Claims Surface in Exceptions

A validator throws exceptions containing the entire payload to aid debugging. An error tracker collects the exceptions and transmits them externally.

**Lesson:** exceptions should contain only failure codes and request IDs; never embed raw payloads or PII.

### Scenario G — Tokens Leak in Trace Baggage

An application adds the Authorization header to baggage for convenient downstream access. Traces are exported and retained across multiple systems.

**Lesson:** baggage is not a credential store; pass credentials over protected request channels and never record them in traces.

## 15. Privacy and Debugging Test Matrix

| Scenario | Expected Outcome |
| --- | --- |
| Logging requests with synthetic bearer tokens | Only placeholders appear |
| Logging responses with Set-Cookie | Cookie value is redacted |
| Token inside nested JSON body | Sensitive field is redacted |
| Token inside query string | Absent from URL logs |
| Exception with token in context | Error report contains no token |
| APM header capture enabled | Authorization/Cookie stripped prior to export |
| Trace baggage containing canary | Canary is not exported |
| Newly created test fixtures | No production credentials or real PII |
| Test key present in production config | Deployment/policy check rejects |
| Dashboard shows redacted event | Raw storage and archives also lack secrets |
| HMAC fingerprint enabled | Uses dedicated logging key; unusable as bearer credential |
| Real token discovered in logs | Can revoke token and scope stored logs |
| New field added to log schema | Blocked until reviewed and allowlisted |
| Shared HAR/Postman exports | No Authorization, Cookie, or secret environments |

## 16. Self-Check

| Question | Answer |
| --- | --- |
| Should raw JWTs be logged to debug signature errors? | **No.** Log validation stage, failure code, and request ID; reproduce with synthetic tokens. |
| Is a JWS payload secret because it is Base64url-encoded? | **No.** Base64url is encoding; payloads are readable without JWE. |
| Is masking tokens in the dashboard sufficient? | **No.** Raw values may already reside in collectors, indexes, archives, or exports. |
| Should leading/trailing characters of bearer tokens be kept? | Not by default; redact completely and use request IDs or controlled fingerprints when needed. |
| Can an HMAC fingerprint replace a raw token? | No. It only aids correlation and requires a dedicated logging key. |
| Can production tokens be used as fixtures after modifying part of the payload? | **No.** Use completely synthetic data and keys. |
| Should test tokens share signing keys with production? | **No.** Isolate issuers, keys, audiences, and secrets per environment. |
| Do claims like email, `sub`, and tenant require privacy review? | **Yes.** They can be identifying or user-linking data. |
| Should logs use allowlists or log everything and denylist-redact? | Prefer allowlists; pair with layered redaction as supplementary defense. |
| If a real token leaks into logs, is deleting it from the dashboard enough? | **No.** Assess, revoke credentials, scope copies, and handle retention. |

## 17. Takeaways

- JWTs and related tokens are credentials; never log raw access tokens, refresh tokens, ID Tokens, or Authorization headers.
- JWS payloads are generally readable; Base64url is not encryption. JWE still requires protection as a credential.
- Redaction must occur before logs, traces, or telemetry are serialized/exported.
- Use structured logging with allowlists; never dump full claims or request objects.
- Redact headers, cookies, queries, bodies, exceptions, trace baggage, APMs, CI output, and diagnostic bundles.
- Partial masking is not a safe default for tokens; prefer complete redaction.
- When correlation is needed, use request IDs; HMAC fingerprints are only a secondary option with dedicated logging keys.
- Build completely synthetic sample data; issuers, audiences, keys, tenants, and subjects must be isolated from production.
- When real tokens leak, treat as credential exposure: assess and revoke/rotate, scope copies, fix log sources, and run regression tests.

### Standards and References

- [RFC 7519 – JSON Web Token (JWT)](https://www.rfc-editor.org/rfc/rfc7519)
- [RFC 7515 – JSON Web Signature (JWS)](https://www.rfc-editor.org/rfc/rfc7515)
- [RFC 7516 – JSON Web Encryption (JWE)](https://www.rfc-editor.org/rfc/rfc7516)
- [RFC 6750 – OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750)
- [RFC 6973 – Privacy Considerations for Internet Protocols](https://www.rfc-editor.org/rfc/rfc6973)
- [RFC 9110 – HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110)
- [OWASP Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html)
- [OWASP Secrets Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Secrets_Management_Cheat_Sheet.html)
- [OWASP REST Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/REST_Security_Cheat_Sheet.html)
