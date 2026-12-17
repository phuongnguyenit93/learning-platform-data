# Collecting error details without copying real tokens

When integrating OAuth 2.0 and OpenID Connect (OIDC), errors can occur at multiple stages: redirecting to the authorization server, login and consent, callback, exchanging the authorization code, refreshing tokens, verifying the ID token, calling UserInfo, or accessing a resource server. To find the root cause, engineering teams need sufficiently detailed evidence about timing, components, processing steps, and error codes. However, tokens and authentication artifacts are sensitive credentials. Copying them into tickets, chats, emails, screenshots, or logs can turn an operational bug into an account compromise incident.

The safe diagnostic principle is to **collect necessary events and metadata, never collect credentials**. Record the failure stage, standard error code, request ID, application version, environment, and validation outcomes. Strip access tokens, refresh tokens, ID tokens, authorization codes, PKCE verifiers, cookies, client secrets, private keys, and proofs from logs at the source. Never ask users to send real tokens to prove a bug.

In the SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC module, this lesson guides collecting OAuth/OIDC error evidence safely, producing structured logs, redacting sensitive data, reproducing bugs with test accounts and test credentials, and responding when real tokens are discovered exposed. The content applies to web, mobile, APIs, and service-to-service integrations; it does not depend on Java, Spring, or Spring Security.

## What does diagnosis actually need to know?

A useful report must help the responder determine:

1. At which step in the flow did the error occur?
2. Which component detected the error: client, browser, authorization server, token endpoint, UserInfo, or resource server?
3. Which environment, application, and version did the request belong to?
4. What was the error code or which check failed?
5. Can the issue be reproduced using a test account?
6. Is there a request ID or trace ID to locate corresponding server-side events?
7. Are there signs of credential exposure or anomalous usage?

This information is usually sufficient to distinguish configuration errors, protocol errors, network errors, clock errors, token validation errors, and permission errors. Real token values are rarely needed to answer any of these questions.

## Data that must never appear in tickets or general logs

Never copy the following values into support tickets, team chats, emails, screenshots, telemetry, or logs not specifically designed to hold credentials:

| Data | Why it is sensitive | Handling |
|---|---|---|
| Access token | Can authorize API calls under granted permissions | Strip completely; log only token validation result and request ID |
| Refresh token | Can mint new access tokens and maintain access | Never log or transmit in tickets; if exposed, treat as credential compromise |
| ID token | Can contain subject, personal claims, and authentication details | Never log full token or decoded payload; log only needed validation outcome |
| Authorization code | Can be exchanged for tokens if the transaction and PKCE are compromised | Redact from callback URLs, proxy logs, and browser history captures |
| PKCE `code_verifier` | Secret bound to the code exchange transaction | Never log; log only whether verifier check matched |
| Client secret | Authenticates a confidential client | Never log; store in a secret manager and reference only by secret ID |
| Private key | Can impersonate the client or sign tokens/proofs | Never export or attach; use an approved key ID/thumbprint |
| Client assertion | Can authenticate the client within its validity window | Never log JWT assertions; log only method type and verification outcome |
| Cookie/session ID | Can hijack application sessions | Mask the entire value; use a separate request ID for correlation |
| DPoP proof | Can carry public key, request binding, and session info | Never log raw proof JWTs; log validation result and error code |
| mTLS private key or certificate bundle with key | Can impersonate the client | Never attach; log only appropriately classified certificate serial/thumbprint |
| SAML assertion or legacy token | Can contain claims and access rights | Never attach verbatim; inspect using tools inside a secure environment |

Authorization codes are typically single-use and short-lived, yet they remain sensitive data. Never put a code in a ticket just because it expires quickly. PKCE verifiers, `state`, and `nonce` also require protection as transaction data: `state` and `nonce` are not access tokens, yet exposing them at the right moment can aid flow correlation or hijacking.

A decoded JWT is not harmless data. Its payload can contain `sub`, email, tenant, roles, scopes, addresses, or other personal data. A JWS signature protects integrity—it does not encrypt the payload. Never paste JWTs or full payloads into tickets just because a token looks like JSON.

## Safe metadata to collect

Prefer an allowlist of predefined fields instead of logging entire requests and trying to redact afterward. A diagnostic event can typically include:

| Field | Example | Notes |
|---|---|---|
| `timestamp` | `2026-12-04T12:30:45Z` | Use UTC with appropriate precision |
| `request_id` | `req-7d31c2` | Random ID containing no tokens or PII |
| `trace_id` | `4bf92f3577b34da6a3ce929d0e0e4736` | Follow tracing standard if used |
| `environment` | `staging` | Read from server config; never trust caller-supplied values |
| `service` | `orders-api` | Handling component name |
| `app_version` | `4.8.1` | Relevant client or server version |
| `operation` | `token_exchange` | Processing step name without request body |
| `protocol_stage` | `token_endpoint` | Authorization, callback, token, UserInfo, or resource API |
| `issuer_alias` | `corporate-idp-prod` | Configured alias; avoid logging arbitrary request issuers |
| `client_id` | `portal-prod` | Client ID is usually public, yet still govern per policy |
| `grant_type` | `authorization_code` | Grant type, without logging codes or tokens |
| `response_type` | `code` | Non-credential flow parameter |
| `http_status` | `400` | HTTP status code |
| `oauth_error` | `invalid_grant` | Standard error code if returned |
| `validation_result` | `issuer_mismatch` | Internal reason code, without logging tokens |
| `duration_ms` | `184` | Processing time |
| `correlation_id` | `corr-91a0` | ID linking related logs |

Not every field is appropriate in every environment. Client ID, tenant ID, issuer, scope, IP address, or user identifier may be classified as sensitive under organizational policy. Use aliases, pseudonyms, or data classification as needed; collect only fields serving a concrete investigative purpose.

A request ID should be randomly generated and never derived from tokens, emails, phone numbers, or session IDs. Request IDs may be propagated across trusted components to correlate logs, but must never be used as credentials.

## Classifying errors by OAuth/OIDC stage

Effective diagnosis begins by identifying how far the flow progressed:

| Stage | Failure symptom | Useful metadata |
|---|---|---|
| Discovery | Cannot fetch metadata or issuer mismatch | Issuer alias, discovery host, HTTP status, metadata validation result |
| Authorization request | OP returns error or request rejected | `response_type`, `client_id`, classified scope names, redirect URI alias, OAuth error |
| Login/consent | User cancels, locked out, or consent denied | Interaction outcome, general error code, correlation ID; avoid logging login inputs |
| Callback | `state` mismatch, wrong issuer in response, or redirect error | Callback route alias, state validation result, issuer check result |
| Token exchange | `invalid_grant`, `invalid_client`, or timeout | `grant_type`, `client_id`, endpoint alias, HTTP status, OAuth error |
| ID token validation | Invalid signature, issuer, audience, nonce, or expiry | Validation failure code, `kid` alias, clock skew, issuer alias |
| UserInfo | Invalid token or `sub` mismatch | Endpoint alias, status, `sub`-match result; do not log response containing claims |
| Resource API | `401 invalid_token` or `403 insufficient_scope` | API audience, scope decision, token validation result, request ID |
| Refresh | `invalid_grant`, rotation replay, or timeout | Refresh operation ID, protected token family reference, error code; do not log refresh token |
| Logout/revocation | Endpoint error or session remains active | Operation, provider alias, response status, session invalidation result |

An error code provides only part of the picture. For instance, `invalid_grant` can involve an expired/used code, redirect URI or PKCE mismatch, a revoked refresh token, or an invalidated grant. Examine the stage, timing, and authorization server logs via correlation ID rather than guessing from one error code.

## OAuth errors and HTTP status codes

OAuth/OIDC can return error codes in authorization responses or token responses. Common errors include:

| Error | General meaning | Investigation direction |
|---|---|---|
| `invalid_request` | Request missing, invalid, or has invalid parameters | Check parameter names/components, redirect URI, and request schema |
| `unauthorized_client` | Client is not permitted to use that flow/grant | Check client registration and enabled grant types |
| `access_denied` | User or policy denied the request | Check consent, policy, and user status |
| `unsupported_response_type` | OP does not support the requested response type | Check flow and client configuration |
| `invalid_scope` | Requested scope is invalid or not granted | Check registered scopes and policy |
| `server_error` | OP encountered a processing error | Use request ID to inspect OP logs |
| `temporarily_unavailable` | Service temporarily unavailable | Check service health and retry policy |
| `invalid_client` | Invalid client authentication | Check credential reference, keys/certificates, and client registration |
| `invalid_grant` | Authorization grant or refresh grant is no longer valid | Check code/refresh lifecycle, PKCE, redirect URI, rotation, and revocation |
| `unsupported_grant_type` | Token endpoint does not support grant type | Check request and provider capabilities |

Do not log `error_description` verbatim without inspection. Error descriptions may expose internal URLs, request data, usernames, or deployment details. Normalize to internal error codes and restrict detailed explanations to access-controlled security logs.

HTTP status codes must also be interpreted in context:

- **400:** request or grant issue; inspect the OAuth error code.
- **401:** missing or invalid token; inspect `WWW-Authenticate` and validation result.
- **403:** token may be valid, yet permissions are insufficient or policy denied access.
- **429:** rate limited; inspect quota and `Retry-After`.
- **5xx:** server/gateway failure; use request ID and trace to identify the failing component.
- **Timeout/TLS/DNS:** uncertain whether the request reached the server; inspect network telemetry and server-side correlation.

Do not retry `invalid_grant` or `invalid_client` indefinitely. Retries are appropriate only for transient errors and must include backoff, jitter, retry limits, and protection against concurrent refresh-token submissions.

## Diagnosing ID token validation without logging tokens

When ID token validation fails, logs should record which check failed rather than the whole token:

| Check | Suggested diagnostic code |
|---|---|
| Signature fails verification | `signature_invalid` |
| No matching key found | `signing_key_not_found` |
| Issuer mismatch | `issuer_mismatch` |
| Audience does not contain client ID | `audience_mismatch` |
| Invalid `azp` when required | `authorized_party_mismatch` |
| Nonce mismatch | `nonce_mismatch` |
| Token expired | `token_expired` |
| Token not yet valid per `nbf` | `token_not_yet_valid` |
| Disallowed algorithm | `signing_algorithm_rejected` |
| Clock skew exceeds threshold | `clock_skew_exceeded` |

`kid` or public key thumbprints may be logged if policy permits, yet never log private keys, full JWT headers/payloads, or tokens. `kid` is metadata referencing a key, not a secret; nevertheless, guard against attacker-controlled values causing log injection or log bloat.

When token validation relies on JWKS, log the issuer alias, JWKS cache age, key fetch outcome, `kid` lookup result, and cache status. Avoid logging the entire JWKS contents unnecessarily; never automatically fetch keys from URLs supplied by a token.

## Diagnosing resource servers and access permissions

When an API rejects a request, distinguish:

- Invalid token: wrong signature, issuer, audience, `exp`, `nbf`, or token profile.
- Valid token, yet missing scope/permission.
- Subject lacks permission on the specific resource.
- Tenant context mismatch.
- Invalid sender constraint: DPoP proof or mTLS certificate binding failed.
- Policy denial due to account status, risk signal, or reauthentication requirement.

Logs should record check outcomes as structured codes, for example:

~~~json
{
  "timestamp": "2026-12-04T12:30:45Z",
  "request_id": "req-7d31c2",
  "service": "orders-api",
  "environment": "staging",
  "operation": "GET /orders",
  "authn_result": "valid",
  "issuer_alias": "idp-staging",
  "audience_result": "match",
  "scope_result": "missing_required_scope",
  "http_status": 403
}
~~~

This is an example of credential-scrubbed logging. Never log `Authorization` headers, cookies, token payloads, or personal claims merely to explain a decision. If identifying the subject is necessary, use a controlled pseudonymous reference stored only with business justification.

401 and 403 should not be collapsed into a single generic error. 401 typically indicates credential authentication failure; 403 typically indicates an authenticated yet unauthorized request. APIs must return consistent error responses without exposing internal details to callers.

## Designing redaction at the source

Redaction must happen before data is written to logs, traces, crash reports, or telemetry. If tokens are logged first and scrubbed later by a batch job, tokens may already have been copied into storage backends, backups, search indexes, or alerts.

### Prefer allowlists

Design logs around a list of permitted fields:

- timestamp, request ID, trace ID.
- environment and service name.
- operation/stage and HTTP status.
- normalized error code.
- validation outcomes as booleans or reason codes.
- duration and retry count.
- classified issuer/client/resource aliases.

Never log full request/response objects, header maps, cookie jars, token responses, or raw exception contexts. Allowlists are generally safer than denylists because libraries and protocols may introduce new fields unknown to older filters.

### Redacting sensitive headers and bodies

Fields to exclude from logs include:

~~~text
Authorization
Proxy-Authorization
Cookie
Set-Cookie
access_token
refresh_token
id_token
client_secret
client_assertion
code
code_verifier
assertion
DPoP
~~~

Production lists must cover field name variants, custom headers, and nested fields per implementation. Do not filter only exact case matches; normalize header names and handle URL-encoded, JSON, form body, and nested payloads.

Do not rely on simple regexes as the sole layer masking JWTs. Tokens can appear inside URLs, exception strings, serialized objects, or custom headers. Design loggers not to capture sensitive data in the first place, then back them with redaction tests.

### Testing redaction

- Craft test requests containing dummy tokens with recognizable markers.
- Send them through logging, tracing, proxy, analytics, and crash-reporting pipelines.
- Search for the markers across every authorized sink and index.
- Confirm dummy tokens never appear in raw logs or replicas.
- Check headers, query strings, bodies, exceptions, and retry logs.
- Re-run tests whenever upgrading SDKs, HTTP clients, gateways, or APM agents.

Never use production tokens to test redaction. Dummy tokens must use untrusted test issuers/keys in production and carry zero access to real resources.

## Writing safe bug reports

A good report describes reproduction steps, expected results, actual results, and evidence free of credentials.

Template:

~~~text
Title: Token exchange returns invalid_grant in staging

Environment: staging
Application version: 4.8.1
Client ID: portal-staging
Issuer alias: idp-staging
Operation: authorization_code token exchange
Timestamp UTC: 2026-12-04T12:30:45Z
Request ID: req-7d31c2
HTTP status: 400
OAuth error: invalid_grant
Observed stage: token endpoint
Expected: access token issued after valid callback
Actual: token endpoint rejected grant
Reproduction: test account, clean browser, single login and callback
Credential attached: none
Sensitive data: redacted
~~~

If HAR files, screenshots, or traces must be attached:

1. Generate the capture using a test account and test environment.
2. Redact `Authorization`, `Cookie`, `Set-Cookie`, `code`, `state`, `nonce`, `code_verifier`, and all tokens.
3. Inspect query strings, request bodies, response bodies, redirect URLs, and headers.
4. Remove unrelated personal data.
5. Reopen the redacted file and search for markers/token patterns.
6. Record who generated it, who reviewed it, and use an approved sharing channel.

HAR files typically record all headers, cookies, redirect URLs, and response bodies. Never share raw HAR files simply because browser tools export them automatically.

## Reproducing bugs with test data

When deeper analysis is needed, reproduce conditions without production credentials:

- Use test tenants and test accounts with synthetic data.
- Use test/staging client registrations and issuers.
- Use dummy tokens or test tokens with minimal scopes.
- Generate a fresh request ID per attempt.
- Record application version, configuration aliases, and UTC timestamp.
- Change one variable at a time to isolate the cause.
- Never copy production refresh tokens onto developer machines.
- Never ask users to send passwords, OTPs, authorization codes, or tokens.

If an issue happens only in production, collect redacted server logs and correlation IDs. There is no need to copy real tokens to personal machines for debugging. If credentials ever must be inspected during incident handling, do so inside an approved secure environment with least-privilege access and auditing.

## Time synchronization and clock skew diagnostics

Tokens carry timestamps such as `exp`, `nbf`, and `iat`. Clock drift across the client, authorization server, and resource server can cause tokens to appear expired or not yet valid.

Collect:

- UTC clock from each component.
- NTP or time service synchronization status.
- Estimated clock offset and request latency.
- Error codes such as `token_expired`, `token_not_yet_valid`, or `clock_skew_exceeded`.
- Configured clock tolerance/leeway.

Never log a full token just to read `exp`/`iat`. Log the check timestamp and comparison outcome instead; if inspecting time claims directly is needed, use test tokens. Clock tolerance must remain reasonably bounded—never inflate it excessively to hide sync failures.

## Diagnosing TLS, DNS, CORS, and redirects

Not every login failure is a token error. Many failures happen before any token is issued:

| Symptom | Safe evidence |
|---|---|
| DNS fails to resolve endpoint | Host alias, resolver result, timestamp, and error code |
| TLS handshake fails | Endpoint alias, TLS version, certificate chain validation result, error code; never send private keys |
| CORS blocks callback/API | Classified origin, method, preflight status, relevant response headers |
| Redirect URI mismatch | Redirect URI alias/registration ID and exact-match outcome; avoid logging queries with `code` |
| Proxy timeout | Request ID, upstream alias, connect/read timeout, and duration |
| JWKS fetch fails | Issuer alias, JWKS endpoint alias, status, cache age |

Never disable TLS verification to "see if it works." Never add arbitrary wildcard redirect URIs or CORS origins to resolve production incidents. Configuration changes must go through approved change management with bounded scope.

## Step-by-step diagnostic workflow

1. **Determine scope:** environment, application, version, affected users via pseudonymous references, and timestamps.
2. **Identify protocol stage:** discovery, authorization, callback, token, UserInfo, API, refresh, or logout.
3. **Find request ID/trace ID:** link events across client, gateway, OP, and resource server.
4. **Read error code:** classify OAuth error, HTTP status, or validation reason.
5. **Check published configuration:** issuer, client registration, redirect URI, audience, scopes, endpoint aliases, and lifetimes.
6. **Check infrastructure:** DNS, TLS, clock sync, proxies, CORS, rate limits, and service health.
7. **Reproduce with test account:** use test credentials and synthetic data.
8. **Collect redacted evidence:** structured logs, filtered traces, token-free screenshots.
9. **Check for compromise indicators:** check for refresh replays, anomalous logins, key/certificate anomalies, or tokens appearing in unintended sinks.
10. **Fix and verify:** update config/policy, rerun tests, confirm zero data leakage, and document investigation outcomes.

Do not change multiple variables simultaneously. Changing issuer, redirect URI, scope, and clock tolerance all at once obscures the true root cause and risks masking a security flaw behind a weaker configuration.

## If a real token was exposed

If a real access token, refresh token, authorization code, or credential is discovered in a ticket, log, or chat:

1. Do not copy or forward the value again to "verify" it.
2. Restrict access to the location holding the exposed data and record location, timestamp, and who accessed it.
3. Identify credential type, issuer, client, grant, lifetime, and related resources using safe metadata.
4. For refresh tokens or still-usable credentials, perform revocation/rotation per incident response procedures.
5. For access tokens, assess TTL, audience, and blocking capability via introspection, denylists, or session state; self-contained JWTs may remain valid until `exp`.
6. If an authorization code was exposed, evaluate the transaction, PKCE binding, redirect URI, and whether the code was exchanged; cancel related grants/sessions if needed.
7. Delete or restrict copies across tickets, chats, log indexes, traces, exports, and backups per retention/incident policy.
8. Inspect access logs to determine whether the credential was misused.
9. Record response actions using request ID, credential reference, and timestamp—never the credential value.

Do not assume deleting one message or ticket is sufficient. Credentials may have propagated into notifications, exports, backups, emails, or integrated tools. Follow incident response and data retention policies.

## Example: refresh token written to debug logs

A backend application encountered a refresh error and its debug logger wrote the full token response. Operations discovers logs containing refresh tokens:

1. Pause the logger or offending version to halt further credential logging.
2. Identify all log sinks, indexes, exports, dashboards, and how long the data persisted.
3. Use request IDs and timestamps to identify affected clients/grants; never copy refresh tokens into tickets.
4. Revoke affected refresh tokens/grants per policy and check for refresh replays or anomalous requests.
5. If access tokens were minted from those refresh tokens, assess invalidation options and remaining validity windows.
6. Restrict log access, purge/redact copies per approved procedure, and check backups/retention.
7. Rebuild the logger around an allowlist, add marker tests, and confirm dummy tokens no longer appear.
8. File an incident report documenting scope, timeline, revocation actions, and verification results.

Never settle for masking tokens solely in the log viewer UI. Capture must be prevented at the source, and existing copies must be remediated.

## Common mistakes

- Asking users to send access tokens or refresh tokens to reproduce a bug.
- Pasting decoded ID tokens into tickets assuming payloads are insensitive.
- Logging entire HTTP requests/responses or `Authorization` headers for debugging.
- Assuming authorization codes are short-lived enough to log safely.
- Redacting only `access_token` while forgetting `refresh_token`, `id_token`, `code_verifier`, or `client_assertion`.
- Redacting only after logs have been shipped to SIEM/APM.
- Relying on regex denylists as the sole defense.
- Using real emails or `sub` claims as correlation IDs.
- Logging verbatim `error_description` strings without inspecting their contents.
- Using production tokens to test loggers or share HAR captures.
- Inflating clock tolerance excessively or disabling TLS validation to silence errors.
- Retrying `invalid_grant` indefinitely or sending concurrent requests with the same refresh token.
- Deleting tokens only from tickets while forgetting log indexes, exports, notifications, and backups.
- Confusing `401 invalid_token` with `403 insufficient_scope`.

## Evidence collection checklist

- [ ] Identified environment, service, version, UTC timestamp, and protocol stage.
- [ ] Generated random request IDs/trace IDs to correlate logs.
- [ ] Collected client ID, issuer alias, grant type, and endpoint alias per policy.
- [ ] Logged OAuth error code, HTTP status, validation reason, and duration.
- [ ] Excluded access tokens, refresh tokens, ID tokens, authorization codes, and PKCE verifiers.
- [ ] Excluded client secrets, private keys, client assertions, DPoP proofs, and cookies.
- [ ] Excluded JWT payloads, UserInfo responses, and personal claims from tickets.
- [ ] Built loggers with allowlists and source-level redaction.
- [ ] Tested headers, queries, bodies, redirect URLs, exceptions, traces, and crash reports.
- [ ] Reproduced using test accounts, test clients, and test tokens with synthetic data.
- [ ] Inspected clocks, DNS, TLS, CORS, redirect URIs, JWKS, and rate limits using safe metadata.
- [ ] Triggered incident response, revocation/rotation, and copy cleanup if real credentials were exposed.
- [ ] Restricted access, retention, and sharing channels for collected evidence.
- [ ] Verified post-fix that logs no longer capture credentials.

## Self-check

1. Why should you never ask users to send access tokens or refresh tokens when reporting bugs?
2. How do authorization codes, `state`, `nonce`, and PKCE verifiers differ in role and protection?
3. Why can a decoded JWT still contain sensitive data?
4. Which metadata suffice to investigate a token exchange error without real tokens?
5. How do you distinguish `invalid_grant`, `invalid_client`, `401 invalid_token`, and `403 insufficient_scope`?
6. Why must redaction occur at the source rather than after logs are stored?
7. Why is an allowlist logger generally safer than logging full requests with a denylist?
8. When ID token validation fails, which reason codes should be logged instead of the token?
9. Which locations must be checked and cleaned up if a refresh token appeared in logs?
10. Why should bugs be reproduced using test accounts and test credentials?

Learners have mastered this lesson when they can write actionable OAuth/OIDC bug reports, classify errors by protocol stage, implement structured logging with source-level redaction, reproduce failures with test data, and follow proper incident procedures when real credentials are exposed.
