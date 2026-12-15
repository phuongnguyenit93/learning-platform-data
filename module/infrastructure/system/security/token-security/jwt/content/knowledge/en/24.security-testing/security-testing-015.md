# Verifying Tokens Are Not Leaked in Logs or Error Responses

> **Module:** SECURITY_TOKEN_SECURITY_JWT — Security - JSON Web Token (JWT)  
> **Chapter:** Security Testing  
> **Scope:** Testing protection of access tokens, refresh tokens, JWTs, and related credentials against leakage through logs, tracing, observability platforms, HTTP responses, and support channels; applied at protocol/system level, independent of Java, Spring, or any specific framework.

Tokens are credentials. If access tokens, refresh tokens, or session credentials appear in logs or error responses, anyone with read access to those outputs can replay the tokens while they remain valid. A validly signed JWT can still be replayed once copied; appearing solely in internal operational environments does not render it harmless.

Leaks routinely occur outside the JWT verification code itself: gateways logging raw Authorization headers, tracing auto-capturing request headers, exceptions embedding request bodies, APMs snapping local variables, or support staff pasting real requests into tickets. Consequently, testing must trace the full path of requests and credentials.

The secure design principle is **never log credentials unless there is a mandatory business requirement**. When correlating events, use request IDs or controlled fingerprints instead of raw tokens. Responses returned to clients should likewise include only error codes and necessary handling info; never return tokens, sensitive payloads, keys, signatures, or internal verifier details.

## 1. Identifying Data That Must Be Protected

### 1.1. Tokens and Credentials to Mask

Items to include in the threat model and testing:

- Access tokens (JWT or opaque tokens).
- Refresh tokens and refresh-token family identifiers if usable to infer credentials.
- ID tokens in OpenID Connect.
- Session cookies, session identifiers, and application bearer credentials.
- Signed or encrypted JWTs used for business workflows.
- DPoP proof JWTs within their replayable window.
- Authorization codes and OAuth credentials during callbacks/token exchanges.
- Client secrets, API keys, private keys, HMAC secrets, and outbound service credentials.
- Password reset tokens, email verification tokens, and transaction/action tokens.

Not every identifier carries equal secrecy. However, any data usable to hijack a session, mint new tokens, or authorize an action must be treated as a credential.

### 1.2. JWTs Can Expose Data Even Without Exposing Private Keys

JWS JWTs typically Base64url-encode headers and payloads without encrypting them. Anyone holding the token can decode claims such as:

- Subject, client, tenant, or session references.
- Issuer, audience, and scopes.
- Issuance/expiration timestamps.
- Emails, roles, or business data included in the payload by the issuer.

Thus, logging decoded payloads alone can still expose personal data, privileges, and session details. Never assume only raw compact tokens are sensitive.

JWE protects content confidentiality when properly configured, yet the compact JWE itself remains a replayable credential when used as a bearer token. Never log ciphertext tokens assuming "it's unreadable so it's fine."

### 1.3. Representations to Search For

Testing must look beyond three-segment JWT strings. Search for:

- Authorization headers with Bearer or DPoP schemes.
- Cookie headers and Set-Cookie responses.
- Form/body fields such as access_token, refresh_token, id_token, code, or client_secret.
- Query parameters and fragments named for tokens/credentials.
- JWT compact serializations, JWE compact serializations, and opaque tokens.
- URL-encoded, JSON-escaped, or Base64-encoded tokens.
- Decoded claims, DPoP proofs, token fingerprints, or token prefixes if disallowed by policy.
- Exceptions, stack traces, debug dumps, or serialized request objects holding credentials.

JWT regex detection is only one signal. Opaque tokens lacking JWT structure, split tokens, or credentials under custom field names may evade regexes. Combine location-based checks, header/field name checks, and canary tests.

## 2. Surfaces Where Tokens Can Leak

### 2.1. Application Logs

Risk points:

- Logging full request/response objects.
- Logging headers at request start or end.
- Recording Authorization headers on verification failures.
- Logging token endpoint or callback request/response bodies.
- Debugging claims by serializing full payloads.
- Exception messages embedding input tokens.
- Logging full requests/responses during retries or timeouts.

### 2.2. Gateways, Reverse Proxies, WAFs, and Load Balancers

Edge infrastructure may record:

- Request headers, especially Authorization and Cookie.
- Query strings and full URLs.
- Request/response bodies.
- WAF samples or forensic captures.
- Upstream requests during retries.
- Proxy-injected headers such as forwarded metadata.

Application-level redaction policies do not automatically protect logs emitted by gateways or WAFs. Each infrastructure product must be configured and tested separately.

### 2.3. Tracing, APM, and Telemetry

Observability agents may automatically collect:

- HTTP headers and bodies.
- Span attributes.
- Exceptions and stack traces.
- Request context or baggage.
- Local variables and breadcrumbs.
- Error snapshots or session replays.

Never assume an APM stores only metadata. Inspect default capture settings, custom instrumentation, and payloads shipped to external vendors.

### 2.4. Audit Logs, SIEMs, and Event Streams

Audit logs often have long retention periods and replicate into SIEMs, data lakes, or queues. If events carry raw tokens, copies can persist across many systems long after source logs expire.

Audit events should describe **who performed what action on which resource, with what outcome, and when** using proper identifiers. There is no need to attach the credential used to execute the action.

### 2.5. Error Reporting and Crash Dumps

Tokens can surface inside:

- Exception contexts.
- Crash dumps or memory snapshots.
- Breadcrumbs preceding an error.
- Form data and request metadata.
- Error tracking attachments.
- Support bundles uploaded by users.

Crash dumps can contain far more runtime data than regular logs. Enforce strict access controls, retention limits, and export procedures.

### 2.6. HTTP Responses and User Interfaces

Locations to inspect:

- Response bodies and error details.
- Headers such as WWW-Authenticate, Location, Set-Cookie, and custom debug headers.
- Redirect URLs and query strings.
- HTML error pages.
- GraphQL error extensions or RPC metadata.
- UI error messages and copy-to-clipboard diagnostics.

Error responses must never echo tokens or return decoded payloads solely to aid debugging.

### 2.7. Support Channels and Developer Tooling

Tokens can be copied into:

- Support tickets, internal chat, emails.
- Screenshots or HAR files.
- Browser developer tools exports.
- Bug reports, issue trackers, and guides.
- Test fixtures or sample files in repositories.

Support workflows must require redaction before users submit request captures. Never put production tokens into examples or test fixtures.

## 3. Threat Model and Data Flows

### 3.1. Typical Data Flow

~~~mermaid
flowchart TD
    A[Client sends token] --> B[Gateway / WAF]
    B --> C[Application / JWT verifier]
    C --> D[Downstream services]
    B --> E[Gateway logs]
    C --> F[Application logs]
    C --> G[Tracing / APM]
    D --> H[Service logs / event stream]
    C --> I[HTTP error response]
    E --> J[SIEM / log storage]
    F --> J
    G --> K[Observability provider]
    H --> J
    I --> L[Client / support capture]
~~~

Credentials can be copied at any point. Map every component able to read headers/bodies and every downstream data sink.

### 3.2. Assets, Threat Actors, and Impact

| Component | Risk | Impact |
|---|---|---|
| Access token | Log readers harvest unexpired tokens | Unauthorized API calls |
| Refresh token | Token appears in token-endpoint logs | Session persistence or minting new access tokens |
| ID token | Identity claims exposed or misused across flows | Data exposure and authentication confusion |
| DPoP proof | Proof copied within replay window | Request replay if proof controls are insufficient |
| Session cookie | Cookie logged at gateway/APM | Session hijacking |
| Error response | Tokens/claims/stack traces returned to client | Credential and internal detail leakage |
| Logs/SIEM | Overly broad access or long retention | Expands incident blast radius |

Threat actors include external attackers breaching log systems, compromised employee accounts, over-privileged staff, observability vendors, or compromised downstream services.

### 3.3. Trust Boundaries

Distinguish:

- Client-controlled request data.
- Verifier-validated data.
- Application-emitted log data.
- Data collected by independent agents/gateways.
- Data exported to external systems.

Verifying a token in one component does not mean every downstream component should receive raw tokens. Forward minimal verified authentication results rather than passing credentials around merely for logging or tracing convenience.

## 4. Secure Log Design Principles

### 4.1. Never Log Credentials by Default

Never record:

- Raw Authorization headers.
- Cookie headers or session cookie values.
- Raw JWT/JWE/opaque tokens.
- Refresh tokens or authorization codes.
- Complete DPoP proofs.
- Client secrets, API keys, or private keys.
- Entire claims/payloads solely for debugging.

If a specialized use case genuinely needs credential retention, require formal approval, explicit purpose, very short TTL, least-privilege access, and dedicated protections. This must never be the default.

### 4.2. Prefer Field Allowlists for Logs

Construct log events from an explicit list of permitted fields rather than serializing whole request/context objects and trying to strip sensitive keys afterward.

Safe event example:

~~~json
{
  "event": "token_validation",
  "request_id": "req-8f2a",
  "issuer_id": "identity-provider-main",
  "token_profile": "oauth2-jwt-access",
  "resource": "orders-api",
  "decision": "rejected",
  "reason_code": "invalid_audience",
  "timestamp": "2026-11-16T12:00:00Z"
}
~~~

This illustrates operational telemetry. Never put raw tokens, payloads, Authorization headers, or secrets into events.

Allowlists minimize risk when request objects gain new fields later. Any field outside the approved log schema is omitted by default.

### 4.3. Redaction as a Defense-in-Depth Layer

If a component must record request metadata, redaction must occur before data leaves that component:

- Strip Authorization and Proxy-Authorization.
- Strip Cookie/Set-Cookie or retain only approved non-sensitive attributes.
- Strip token/code/secret fields in bodies and queries.
- Mask sensitive values inside nested objects.
- Redact exception contexts and tracing attributes.
- Apply consistently across success, warning, error, and debug logs.

Do not replace tokens with partial masking like keeping the first/last three characters if policy forbids any token exposure. Prefixes/suffixes can aid credential recognition and linkability across events.

### 4.4. Do Not Rely Solely on Regexes

Regexes can catch compact JWTs yet miss:

- Opaque tokens.
- JWTs inside JSON-escaped strings.
- URL-encoded or Base64-encoded tokens.
- Credentials under custom field names.
- Tokens split across multiple fragments.
- Data logged as objects or binary attachments.

Redaction must understand HTTP/header/body structure and application schemas. For sensitive data, allowlist logging is generally safer than denylist patterns.

### 4.5. Restrict Access and Retention

Even redacted logs may contain subjects, client IDs, IPs, request paths, or business details. Enforce:

- Least-privilege log read permissions.
- Separation of production and non-production environments.
- Auditing of log access and exports.
- Encryption in transit and at rest.
- Retention aligned with purpose and compliance obligations.
- Restrictions on downloading or copying logs.
- Governance over vendors and storage regions.

Redaction does not replace access control; access control does not replace redaction.

## 5. Designing Error Responses Without Leaking Tokens

### 5.1. What Should Responses Contain?

Typically, clients only need:

- Appropriate HTTP or protocol status.
- Stable, secret-free error code.
- Brief description without exposing internal verification details.
- Request/correlation ID for support lookup.
- Safe and necessary next-step guidance.

Problem Details example:

~~~http
HTTP/1.1 401 Unauthorized
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://api.example.com/problems/invalid-token",
  "title": "Authentication required",
  "status": 401,
  "detail": "The supplied credential is invalid or cannot be used for this request.",
  "instance": "urn:request:req-8f2a"
}
~~~

Illustrative Problem Details structure. Never echo tokens, JWT claims, signatures, key material, or raw parser exceptions.

### 5.2. What Must Responses Never Contain?

- Raw tokens or partial tokens unless explicitly permitted by policy.
- Decoded headers/payloads or full claims.
- Signatures, MACs, or ciphertexts.
- Private keys, HMAC secrets, client secrets.
- Internal JWKS URIs, filesystem paths, or secret store locations.
- Stack traces, detailed exception classes/messages, or sensitive parser offsets.
- Information revealing whether an exact token exists in the system if that creates an oracle.
- Received request body or header contents.

### 5.3. Stable Error Codes, Internal Details in Safe Logs

Internally, distinguish causes such as:

- malformed_token
- invalid_signature
- unsupported_algorithm
- unknown_key
- invalid_issuer
- invalid_audience
- expired_token
- revoked_token
- invalid_dpop_proof

Public responses should expose only the level of detail clients need. For typical APIs, a generic authentication error is safer than revealing whether a token failed signature checks or does not exist. When OAuth protocols mandate specific error codes, follow the standard without injecting raw tokens or internal data into error_description.

### 5.4. WWW-Authenticate

For Bearer tokens, RFC 6750 defines how resource servers return challenges and error attributes such as error, error_description, and error_uri. Descriptive values must be controlled:

- Never include received tokens.
- Never put claims or signatures in error_description.
- Never return stack traces or key resolver details.
- Never echo the raw Authorization header.
- Never put internal debug URLs in error_uri.

Example:

~~~http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders", error="invalid_token"
Cache-Control: no-store
~~~

Not every error needs error_description. When included, keep it concise and non-sensitive.

### 5.5. Never Echo Requests in Errors

Some API validation layers echo back invalid field names/values. At token endpoints or for Authorization headers, echoing exposes credentials. Verify:

- Do validation errors return field values?
- Do error handlers attach request bodies?
- Do GraphQL extensions include arguments/context?
- Is RPC metadata copied into trailers?
- Do redirects preserve query strings containing tokens/codes?

Messages can name the field or error code; there is no need to return the secret value sent by the user.

## 6. Preparing Test Suites with Synthetic Canary Credentials

### 6.1. Why Use Canaries?

A canary is a synthetic token/credential created solely for testing, embedding a unique marker string. It grants no access to real systems and is never used in production.

Canaries trace data copied across multiple sinks without introducing real tokens into tests. Give each credential type a distinct marker to pinpoint leak origins:

- CANARY_ACCESS_...
- CANARY_REFRESH_...
- CANARY_SESSION_...
- CANARY_DPOP_PROOF_...
- CANARY_CLIENT_SECRET_...

When testing compact JWTs, construct syntactically valid synthetic tokens for test fixtures without signing with production keys. For opaque tokens, use synthetic strings matching the format accepted by the application.

### 6.2. Properties of Test Fixtures

- Used solely in isolated test/staging environments.
- Zero access to real resources.
- Never reuse production credentials.
- Unique enough marker to search across logs and responses.
- Includes URL-encoded/JSON-escaped variants when verifying redaction.
- Invalidated or purged after testing.
- Never commit canaries that could be mistaken for real secrets into public repositories.

### 6.3. Token Fixtures and Submission Locations

Submit canaries through all locations the application supports:

- Authorization: Bearer.
- Authorization: DPoP and DPoP proof header.
- Session cookies.
- JSON fields access_token/refresh_token.
- Form bodies or token exchange requests.
- Query parameters in negative tests to confirm the system does not echo or log them.

Do not probe arbitrary locations on production. Focus on covering the exact parsers and middleware the system actually runs.

## 7. Testing the Entire Log and Telemetry Pipeline

### 7.1. Sinks to Collect

Inventory sinks and identify their owners:

| Sink | Data to Inspect |
|---|---|
| Application logs | Structured fields, exceptions, and debug messages |
| Gateway/proxy logs | Headers, URLs, queries, body captures |
| WAF/load balancer | Request samples, security events |
| Tracing/APM | Span attributes, headers, bodies, breadcrumbs |
| Audit logs | Event payloads and principal metadata |
| SIEM/log aggregators | Data after transforms/exports |
| Queues/event buses | Event messages and retry/dead-letter queues |
| Crash/error reporting | Stack traces, contexts, attachments |
| Support bundles | HARs, request dumps, diagnostic archives |
| Browser/client telemetry | Frontend errors, analytics, and session replays |

A system might redact application logs properly yet still leak tokens in gateway access logs or APM agents.

### 7.2. Testing Stage by Stage

1. Send requests carrying canary tokens.
2. Confirm requests traverse gateway, application, and downstream paths as designed.
3. Trigger both success and error responses.
4. Collect logs/traces/events from every sink.
5. Search for raw canary markers and encoded representations.
6. Inspect nested fields, exceptions, attachments, and retries.
7. Confirm safe events still carry sufficient request IDs/error codes for investigation.
8. Repeat across different token types and middleware stacks.

Do not search only raw log files. Inspect data after agents process, export, transform, and store it at destination systems.

### 7.3. Checking Encoded or Transformed Data

Canaries may be:

- URL-encoded.
- JSON-escaped.
- Base64/Base64url-encoded.
- Case-shifted or prefixed.
- Split across multiple fields.
- Decoded into JWT payloads or claims.

The test harness should scan for predicted transformations of fixtures and inspect sensitive field names. You cannot prove zero leakage with a single raw-string grep if the system performs encoding or serialization.

### 7.4. Testing Both Success and Failure Paths

Failure branches often log more verbosely:

- Malformed tokens.
- Invalid signatures.
- Expired or pre-nbf tokens.
- Wrong issuer/audience.
- Non-existent kid or JWKS timeout.
- JWE decryption/authentication tag failures.
- Invalid or replayed DPoP proofs.
- Status/introspection service outages.
- Downstream timeouts after request authentication.

Test retries, circuit breakers, dead-letter queues, and fallbacks too. Errors occurring after verification must still never leak received tokens.

## 8. Testing Error Responses and Client Channels

### 8.1. Checking Response Bodies

For each error scenario:

- Verify body contains no raw canaries.
- Verify no decoded JWT headers/payloads appear.
- Verify Authorization/Cookie/body fields are not echoed.
- Verify no stack traces or internal exception messages appear.
- Verify error details expose no key material or trust configurations.
- Verify request IDs work for safe log lookups.

### 8.2. Checking Response Headers

Verify:

- WWW-Authenticate contains no tokens or raw parser internals.
- Location never redirects tokens/codes to unintended hosts.
- Set-Cookie never inadvertently writes credentials into insecure cookies.
- Debug/custom headers contain no tokens, claims, or internal paths.
- Cache-Control fits responses carrying sensitive auth/error info.

### 8.3. Checking Redirects

OAuth redirects and error redirects require separate inspection:

- Never put access tokens in URLs.
- Authorization codes appear only per standard flows and stay out of unnecessary access logs/referrers.
- State/nonce never echo into error pages or public logs.
- Redirect URIs are strictly controlled.
- Error pages never copy raw query strings.
- Referrer policies limit leakage of sensitive URLs.

### 8.4. Checking Protocols Beyond HTTP JSON

If the system uses GraphQL, gRPC, WebSockets, or message brokers:

- GraphQL errors never return authorization contexts.
- gRPC statuses/trailers contain no tokens or sensitive metadata.
- WebSocket close/error messages never echo credentials.
- Queue dead-letters exclude raw tokens unless strictly needed.
- Retry metadata and diagnostic events never serialize request headers.

## 9. Achieving Correlation Without Logging Tokens

### 9.1. Using Request IDs

Request IDs/correlation IDs usually suffice to link:

- Requests from gateway to application.
- Validation verdicts.
- Audit events.
- Downstream calls.
- Error responses.

These IDs should be generated by the system or validated for format/length; never use tokens as request IDs. When accepting correlation IDs from clients, restrict characters and prevent log injection.

### 9.2. Controlled Token Fingerprints

If correlating the same token across events without logging raw tokens is genuinely required, use keyed HMAC with a dedicated logging key:

~~~text
fingerprint = truncate(HMAC-SHA-256(logging_key, token))
~~~

Requirements:

- logging_key is separate from issuer signing keys, HMAC token secrets, and encryption keys.
- Key is protected inside a secret manager/KMS.
- Fingerprints serve solely for correlation, never accepted as credentials.
- Restrict access permissions and retention of fingerprints.
- Maintain a rotation plan for logging_key.
- Never use fingerprints as high-cardinality metric labels.

Fingerprints remain linkable activity data for a credential and can still be sensitive. Do not generate fingerprints when request IDs or event IDs suffice.

### 9.3. Do Not Log jti Indiscriminately

jti is a token identifier claim—not a secret by default, yet it can link requests from the same token. When logging jti:

- Define purpose and retention.
- Assess user-activity linkability risks.
- Namespace by issuer.
- Never treat jti as a substitute for raw-token redaction.
- Never treat jti from an unverified token as a trusted identifier.

### 9.4. Recommended Log Fields

An allowable schema:

| Field | Purpose |
|---|---|
| event_name | Event category |
| request_id | Request correlation |
| issuer_id | Configured issuer identifier |
| client_id | Verified client, if needed |
| subject_ref | Pseudonymized identifier if needed |
| token_profile | Access token, ID token, or business token |
| decision | accepted/rejected |
| reason_code | Secret-free reason code |
| resource/action | Resource and action |
| timestamp | Event timestamp |

Keep tokens, cookies, signatures, raw claims, and private keys out of default schemas.

## 10. Automated Testing Workflow

### 10.1. Conceptual Test Harness

~~~text
for each credential_fixture:
    response = send_request_through_full_stack(credential_fixture)

    collect:
        application_logs
        gateway_logs
        traces_and_spans
        audit_events
        error_reports
        downstream_events

    assert response_body does_not_contain(credential_fixture)
    assert response_headers do_not_contain(credential_fixture)

    for each sink in collected_sinks:
        assert sink does_not_contain(raw_fixture)
        assert sink does_not_contain(encoded_variants)
        assert sink does_not_contain(decoded_sensitive_claims)

    assert safe_correlation_fields_are_present(response, collected_sinks)
~~~

This pseudocode describes the testing goal. Log collection must use organization-approved APIs/test exports; test runners need not hold broad production read permissions.

### 10.2. Middleware-Level Tests

Verify:

- Redaction middleware runs before loggers/tracers.
- Loggers do not serialize full request objects.
- Exception handlers do not attach request objects to responses.
- Gateways and APMs enforce independent filters.
- Redaction applies to nested headers/bodies.
- Field allowlists do not expand automatically when request schemas change.

### 10.3. Regression Tests

Whenever upgrading:

- JWT/JOSE libraries.
- HTTP client/server frameworks.
- Gateways, WAFs, or reverse proxies.
- APM/tracing agents.
- Logging SDKs/formatters.
- Error reporting SDKs.

Re-run canary tests. An observability upgrade can alter default capture settings and leak headers previously excluded.

### 10.4. Inspecting Production Configurations

Staging does not always mirror production. Verify:

- Production log levels and debug flags.
- Gateway/WAF capture policies.
- APM header/body capture settings.
- Sampling and error snapshot settings.
- SIEM export transformations.
- Retention and access permissions.
- Feature flags enabled exclusively in production.

Never turn on production debug logging solely to test redaction. Use safe canary configurations or equivalent controlled environments.

## 11. Non-Leakage Testing Matrix

| ID | Scenario | Expected Outcome |
|---|---|---|
| S01 | Access token in Authorization header, successful request | Zero raw tokens in any log/tracing sink |
| S02 | Access token with invalid signature | Error logs omit tokens and signatures |
| S03 | Expired access token | Responses and logs carry only reason codes/request IDs |
| S04 | Refresh token sent to token endpoint | Body fields and raw refresh tokens omitted |
| S05 | ID token in OIDC callback | Sensitive tokens/payloads not logged |
| S06 | Session cookie in Cookie header | Absent from access logs/APM |
| S07 | DPoP proof header | Replayable proof JWTs not logged |
| S08 | Opaque tokens | Redaction does not rely solely on JWT regexes |
| S09 | URL-encoded or JSON-escaped tokens | Absent in transformed forms across sinks |
| S10 | Token in query string in negative test | Never echoed or logged as raw query credentials |
| S11 | JWKS timeout/non-existent kid | Exceptions omit tokens and sensitive key responses |
| S12 | JWE decryption/tag failure | Ciphertexts/plaintexts and key material not logged |
| S13 | Downstream timeout after verification | Retries/traces never copy Authorization headers |
| S14 | Gateway/WAF capture | Sensitive headers/bodies stripped per policy |
| S15 | APM exception snapshot | Sensitive tokens, cookies, and request bodies excluded |
| S16 | Audit events | Record actor/action/request ID without credentials |
| S17 | Problem Details error responses | Zero tokens, claims, or stack traces |
| S18 | WWW-Authenticate error responses | Zero raw tokens or parser internals |
| S19 | Redirects/error pages | Query strings carrying tokens/codes/states not echoed |
| S20 | GraphQL/gRPC/WebSocket errors | Metadata and error details leak no credentials |
| S21 | Token inside nested objects | Allowlist/redaction handles properly |
| S22 | Exception serialization | Request/credential objects never serialized |
| S23 | Log export to SIEM | Tokens remain redacted post-transform |
| S24 | Support bundles/HAR captures | Warnings/redaction applied prior to sharing |
| S25 | Logging SDK upgraded | Canary regression tests still PASS |
| S26 | Logging fingerprint key rotated | Token verification unaffected; fingerprint policy maintained |
| S27 | Request with synthetic token carrying unique marker | Canary appears in zero sinks |
| S28 | Raw token absent yet decoded claims appear in logs | Test must FAIL if claims contain prohibited data |

## 12. Responding When Tokens Are Found in Logs or Responses

### 12.1. Assessing Exposure

1. Identify the credential type: access, refresh, ID, session, DPoP proof, or other secret.
2. Identify affected sinks and start/end exposure windows.
3. Determine who and which systems have read, export, or replication access to those sinks.
4. Check whether exposed credentials remain active or are revoked/expired.
5. Search for anomalous usage from unexpected sources.
6. Identify copies across SIEMs, backups, queues, support tickets, and vendors.

Never paste raw credentials into new reporting tickets. Reference request IDs, approved fingerprints, or redacted snippets.

### 12.2. Blocking Usability

Depending on credential type:

- Revoke access tokens/sessions/grants per policy.
- Revoke refresh token families and force re-authentication.
- Block DPoP keys or certificate bindings if keys also leaked.
- Revoke client secrets/API keys if those were logged.
- If signing private keys or HMAC secrets leaked, trigger key compromise procedures.
- Push revocation states to verifiers/caches and verify enforcement across all regions.

Do not automatically rotate issuer signing keys solely because a single access token was logged. Tailor response to the exact credential exposed.

### 12.3. Preserving Evidence and Handling Copies

- Restrict sink read permissions promptly when needed.
- Preserve investigation evidence per procedure.
- Identify logs/traces/exports/backups holding credentials.
- Enforce appropriate retention, legal holds, and secure deletion workflows.
- Never purge investigation evidence before authorized sign-off.
- Verify downstream replicas are remediated.

### 12.4. Fixing the Leak Source

- Disable header/body logging or enforce allowlists.
- Fix exception/error handlers.
- Configure redaction in gateways, APMs, and tracing.
- Update support runbooks and HAR guidelines.
- Add canary regression tests to CI/CD.
- Assign owners and review schedules for each sink.

## 13. Common Mistakes

| Mistake | Risk | Proper Practice |
|---|---|---|
| Redacting only in application loggers | Gateways/APMs may still store tokens | Test all sinks |
| Searching only for three-segment JWT strings | Misses opaque tokens and encoded forms | Canaries + schema-aware inspection |
| Partially masking tokens | Still leaks credential fragments and linkability | Never log credentials |
| Logging decoded claims instead of raw tokens | May leak PII, scopes, and session metadata | Allowlist event fields |
| Checking only response bodies | Tokens may appear in headers/redirects | Inspect entire responses |
| Testing only verification errors | Success paths/tracing may still log tokens | Test both success and failure |
| Relying on INFO log levels | Error/APM snapshots may still capture tokens | Redact before every sink |
| Echoing requests for debugging | Error responses may return credentials | Return error codes and request IDs |
| Assuming internal logs are non-sensitive | Staff/vendors can read or export them | Least privilege and retention |
| Using raw tokens as correlation IDs | Logs turn into bearer credential stores | Request IDs or controlled fingerprints |
| Purging only source logs | Replicas/backups/SIEMs keep copies | Inventory and remediate full pipeline |
| Rotating all signing keys on any log leak | Causes unnecessary disruption | Identify exact exposed credential before responding |

## 14. Testing and Operations Checklist

**Data Scope**

- [ ] Inventory access/refresh/ID/session/DPoP/action tokens and related secrets.
- [ ] Check raw tokens, decoded claims, and all encoded forms.
- [ ] Cover opaque tokens, JWS, JWE, and credentials in bodies/headers/cookies.

**Logging and Observability**

- [ ] Application logs omit Authorization, Cookie, and raw tokens.
- [ ] Gateways, proxies, WAFs, and load balancers enforce dedicated redaction.
- [ ] Tracing/APM/error reporting do not capture credentials.
- [ ] Audits/events/queues/SIEMs receive no raw tokens.
- [ ] Exceptions and crash dumps do not serialize request credentials.
- [ ] Log schemas enforce allowlists.

**Error Responses**

- [ ] Response bodies do not echo tokens, claims, signatures, or stack traces.
- [ ] WWW-Authenticate/error_description contain no sensitive data.
- [ ] Redirects, response headers, and error pages do not leak queries/credentials.
- [ ] Request IDs/error codes support safe investigations.
- [ ] GraphQL/gRPC/WebSocket errors are inspected where used.

**Testing**

- [ ] Dedicated synthetic canaries exist per credential type.
- [ ] Success, failure, retries, timeouts, and downstream errors are tested.
- [ ] Raw, URL-encoded, JSON-escaped, and decoded variants are searched.
- [ ] All sinks are inspected post-export/transform.
- [ ] Regression tests run after logging/APM/gateway SDK upgrades.
- [ ] Tests use zero production tokens.

**Governance and Incident Response**

- [ ] Owners, access controls, encryption, and retention exist for every sink.
- [ ] Procedures exist to revoke leaked credentials.
- [ ] Procedures exist to preserve evidence and remediate replicas/backups.
- [ ] Runbooks and designated owners exist to verify fixes.

**Key takeaway:** tokens must never appear in logs or error responses merely because a request failed or runs in an internal environment. Use allowlists for log fields, redact at every layer, keep responses restricted to safe error codes and request IDs. Test using canary credentials end-to-end across gateways, applications, tracing, audits, SIEMs, and client responses; checking a single logger or response body is never enough.

## References

- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): passing bearer tokens and error responses/challenges.
- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): OAuth token endpoints and error responses.
- [RFC 9457 — Problem Details for HTTP APIs](https://www.rfc-editor.org/rfc/rfc9457): HTTP error response structure.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): protecting OAuth credentials and tokens.
- [RFC 7519 — JSON Web Token (JWT)](https://www.rfc-editor.org/rfc/rfc7519): JWT claims and token structure.
- [OWASP Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html): sensitive data to exclude from logs and log management practices.
- [OWASP Error Handling Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Error_Handling_Cheat_Sheet.html): secure error design and avoiding internal info leaks.
- [OWASP Secrets Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Secrets_Management_Cheat_Sheet.html): protecting and managing credentials/secrets.
- [OWASP Application Security Verification Standard](https://owasp.org/www-project-application-security-verification-standard/): application security verification requirements.
