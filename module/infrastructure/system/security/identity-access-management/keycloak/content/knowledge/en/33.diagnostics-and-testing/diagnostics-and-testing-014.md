# Using HTTP tools with sensitive-data-redacted logs

## 1. Objectives and working principles

When diagnosing Keycloak, HTTP tools help observe requests, responses, TLS, redirects, and latency. Logs correlate those observations with internal processing across Keycloak, proxies, applications, and APIs.

These two evidence sources are only useful when collected deliberately. A request to the token endpoint can hold a refresh token or client secret; a SAML response can hold personal attributes; a HAR capture can hold session-reusable cookies.

The goal is not recording every byte. The goal is retaining just enough facts to test a specific hypothesis while controlling what data is stored and shared.

After this lesson, learners can:

- Choose the right tool for the failure layer under inspection.
- Construct a minimal request to reproduce an issue.
- Distinguish network/TLS, HTTP, protocol, and IAM policy errors.
- Design logs using an allowlist of fields.
- Verify redaction across the entire log collection pipeline.
- Produce a handoff evidence bundle containing zero real credentials.

The content uses HTTP and general IAM concepts, independent of programming language or framework.

## 2. Choosing tools by question

| Tool | Best suited to observe | Caveats |
|---|---|---|
| CLI HTTP tools | DNS, TLS, status, headers, and controlled requests | Commands, outputs, shell history, and process arguments may expose secrets |
| GUI HTTP clients | Repeated requests, test environments, viewing responses | Check storage, cloud sync, and collection sharing settings |
| Browser network tools | Cookies, redirects, CORS, and iframe contexts | HARs, screenshots, and copy-as-request may hold tokens/cookies |
| Application logs | Processing stages, transaction errors, and internal decisions | Require explicit schemas and must avoid logging raw requests/responses |
| Keycloak logs and events | Authentication, token issuance, admin or identity actions | Capabilities and fields depend on version/configuration |
| Proxy or ingress logs | Request routing, status, latency, and upstream hops | URL queries, headers, and bodies may be logged inadvertently |
| APM or distributed tracing | Cross-component correlation, latency, and dependency errors | Auto-capture agents may retain headers/bodies outside app logs |

Do not conclude a browser flow works solely from a passing CLI request. CLI tools do not fully replicate browser SameSite policies, third-party cookies, iframes, or CORS enforcement.

Conversely, a UI error message is not enough to conclude Keycloak is down. Find the very first request producing an unexpected result.

## 3. Starting from a hypothesis and minimal request

Before enabling verbose logging, write a testable question:

- Does discovery advertise an internal issuer?
- Does the token endpoint return a client authentication error?
- Does the callback receive the transaction cookie?
- Is a refresh request being sent twice?
- Does the error originate at the proxy or at Keycloak?

Then identify the minimal evidence required for that question. For example, checking the issuer needs neither user tokens nor token endpoint body logs.

A short reproduction record:

```text
Environment: test, identified artifact
Flow: OIDC discovery
Expected: realm public issuer
Actual: issuer contains internal hostname
Request: GET discovery URL
Evidence: status, four metadata fields, and correlation ID if present
```

Prefer test accounts, clients, and data with least privilege. Never use production admin credentials for a public endpoint check.

## 4. Using HTTP clients to classify failure layers

Analyze sequentially:

```mermaid
flowchart TD
    N[DNS and network connectivity] --> T[TLS and endpoint identity]
    T --> H[HTTP status, headers, and routing]
    H --> P[OIDC, OAuth, or SAML protocol messages]
    P --> I[Session, client, permissions, and IAM policy]
    I --> A[Application and resource behavior]
```

A DNS failure has not yet reached client secret validation. A TLS certificate with a hostname mismatch does not prove an account is locked. HTTP 200 also does not prove an assertion or token was accepted by the application.

### 4.1. Safe public requests to narrow the problem

Example reading partial OIDC metadata with `curl` and `jq`:

```bash
curl --fail --silent --show-error \
  --connect-timeout 5 \
  --max-time 15 \
  'https://sso.example.com/realms/partners/.well-known/openid-configuration' \
  | jq '{issuer, authorization_endpoint, token_endpoint, jwks_uri}'
```

Replace the URL with an authorized test environment. Timeouts in the example merely illustrate tool wait bounds, not universal settings for every system.

This request inspects advertised URLs without sending credentials. If it fails, preserve the exact error type and status; never add certificate-skipping flags to turn failures into passes.

### 4.2. Measuring timing without saving bodies

Against eligible public endpoints, observe outcomes and latency:

```bash
curl --silent --show-error \
  --output /dev/null \
  --write-out 'status=%{http_code} connect=%{time_connect} tls=%{time_appconnect} total=%{time_total}\n' \
  'https://sso.example.com/realms/partners/.well-known/openid-configuration'
```

`/dev/null` is a Unix example; on other platforms use the corresponding discard target. Measured timings reflect observations from where the command runs and do not decompose all internal server processing latency.

Never send `HEAD` to the token endpoint and conclude a grant `POST` will succeed. Method and payload must match the question under test.

## 5. Reproducing credential-bearing requests

Structurally, a token refresh request may look like:

```http
POST /realms/partners/protocol/openid-connect/token HTTP/1.1
Host: sso.example.com
Content-Type: application/x-www-form-urlencoded
Authorization: <client auth method if required>

grant_type=refresh_token&refresh_token=<SECRET>&client_id=<TEST_CLIENT>
```

This is an illustrative template containing no real values. When reproducing:

- Use the exact endpoint, grant, and client authentication method.
- Form-encode properly; never concatenate credentials into URLs.
- Supply secrets via protected local tool mechanisms.
- Check where the tool stores environments, history, and responses.
- Never export collections with secret values intact for handoff.

Using environment variables is not automatically safe. When a shell expands variables into command arguments, values can appear in process listings or diagnostic output. Understand how tools ingest secrets, machine access controls, and command logging channels.

Do not blindly follow redirects on credential-bearing requests. First investigate why the endpoint returned 3xx and how the tool forwards methods/bodies/headers. A misconfigured token endpoint path should be fixed at the source rather than sending secrets across poorly understood redirect chains.

Authorization codes and certain refresh tokens enforce usage or rotation constraints. Resending an already used request may fail properly per policy. Create fresh test transactions when needed instead of endlessly replaying stale messages.

## 6. Verbose, trace, and "copy as curl" must be treated as sensitive data

Verbose or trace modes can record raw headers, URLs, and sometimes bodies. A trace file containing "just network info" can still hold credentials.

Browser "copy as curl" actions routinely copy cookies, authorization headers, and transaction parameters. Before saving or sending commands, strip real values and substitute clear placeholders.

Do not redact tokens by keeping the first/last few characters and assuming safety. Token fragments, session identifiers, OTPs, or correlation material can still be sensitive. If the sole goal is distinguishing two attempts, use dedicated attempt IDs instead of token substrings.

Inspect secondary areas in screenshots too: address bar URLs, query strings, preview tabs, expanded headers, and tooltips can leak secrets even when bodies are masked.

## 7. What data must be excluded from normal logs?

| Category | Examples |
|---|---|
| Authentication credentials | Passwords, OTPs, recovery codes, client secrets, private keys |
| Tokens | Access tokens, refresh tokens, ID tokens, device codes, and exchange tokens |
| Headers/cookies | `Authorization`, `Proxy-Authorization`, `Cookie`, `Set-Cookie`, API keys |
| Protocol parameters | Authorization codes, PKCE verifiers, SAML assertions and messages |
| Restricted transaction data | State, nonce, RelayState, and linking identifiers susceptible to abuse or correlation |
| Personal data | Emails, phone numbers, addresses, user attributes unnecessary for diagnostics |
| Business payloads | Document contents or tenant data unrelated to the failure |

This list is not exhaustive for all integrations. A system may place secrets inside custom fields, nested JSON, URLs, multipart forms, or exception messages.

Base64, URL encoding, or alternate field names do not make data non-sensitive. Regexes matching only JWT-like strings miss opaque tokens, cookies, passwords, and SAML assertions.

## 8. Prefer allowlists over blocklists

Instead of logging entire requests and trying to scrub dangerous fields, construct log records from an explicit allowlist per event type.

Example for a failed refresh attempt:

```json
{
  "schema_version": 1,
  "timestamp": "2026-11-30T08:30:00Z",
  "event": "oidc.refresh.completed",
  "request_ref": "req-84d2",
  "realm_ref": "realm-test-01",
  "client_ref": "client-test-07",
  "route": "/realms/{realm}/protocol/openid-connect/token",
  "method": "POST",
  "status": 400,
  "outcome": "rejected",
  "error_code": "invalid_grant",
  "duration_ms": 47,
  "refresh_generation": 12,
  "instance": "app-a"
}
```

This record contains no refresh token yet tells you the request type, target instance, and whether an old token generation was used.

Realm/client/session references must be designed around operational need and data policy. Realm or client names themselves can reveal organization identities; never assume every identifier is safe for public sharing.

### 8.1. Error descriptions are not automatically safe

An exception message or upstream `error_description` can embed raw input, URLs, usernames, or secret fragments. Never copy strings verbatim into logs merely because they carry an "error" label.

Prefer mapped error codes or error categories alongside controlled metadata. If deeper detail is needed during an active diagnostic session, restrict scope, access controls, retention, and sanitization workflows.

### 8.2. Normalize routes instead of storing raw URLs

Full URLs can carry codes, state, emails, or resource IDs in queries/paths. Logging route templates and selected fields preserves context without capturing arbitrary values.

For example:

```text
route=/realms/{realm}/protocol/openid-connect/auth
```

is far more useful than saving complete authorization URLs with transaction parameters. If one specific parameter is needed, define its rationale and handling rules explicitly.

## 9. Redaction must happen before persistence in every channel

A filter in the log viewer UI does not erase raw data already persisted by proxies, collectors, or raw archives.

```mermaid
flowchart LR
    R[Requests and IAM processing] --> S[Build events with allowlisted fields]
    S --> L[Structured logs]
    L --> C[Collectors and transport]
    C --> V[Search store and archives]
    V --> E[Exports or tickets]
    R --> P[Proxies, WAF, and APM need separate policies]
```

Control every collection source:

- Application logs and HTTP middleware.
- Keycloak server logs.
- User events and admin events.
- Reverse proxies, ingress, WAF, or gateways.
- APM, tracing, error tracking, and crash reporters.
- Console output, CI logs, and HTTP client history.
- Temporary debug files, HARs, and support bundles.

Changing an application logger does not alter an APM agent's body-capture policy. Similarly, masking the authorization header at a proxy does not stop the application from logging a refresh token inside a form body.

For admin events, storing representations can increase the volume of configuration or user data logged. Verify actual contents and appropriate settings on the exact running version; never assume all credential fields are automatically masked by every layer.

## 10. Redaction techniques and limits

### 10.1. Structure-aware processing

If a redacted copy of a payload is strictly required, parse according to Content-Type and supported schemas:

- JSON: traverse nested objects and arrays.
- Form URL encoded: decode exact field names and values, including repeated keys.
- Headers: names are case-insensitive; handle variants consistently.
- Query: retain only allowlisted parameters.
- SAML/XML: prefer omitting entire messages; extract permitted diagnostic metadata using a safe parser.

If a payload fails to parse or uses an unsupported content type, drop the body and log a state like `body_omitted` instead of falling back to raw logging "so evidence isn't lost."

### 10.2. Do not rely on a sole blocklist

A blocklist of `password`, `token`, `secret` misses custom field names, casing differences, or data embedded in exceptions. It can serve as a secondary layer, never a replacement for allowlists and endpoint awareness.

Token issuance, login, assertion exchange, and credential management endpoints rarely need raw bodies in operational logs.

### 10.3. Preventing log injection and bounding sizes

Inputs may contain newline characters or huge payloads. Use structured serializers, enforce size limits, and avoid raw string concatenation so inputs cannot forge fake log lines or flood logging pipelines.

Truncation is not secret redaction. A field holding a token still needs removal, not merely trimming from thousands of characters down to a few hundred.

### 10.4. Correlating events without token fingerprints

Use request references, internal transaction references, or state generation numbers to correlate. Do not assume hashing a token is always safe: a stable digest still enables activity correlation, and low-entropy secrets can be guessed if hashed plainly.

If a special correlation digest is ever required, design its mechanism, access controls, lifecycle, and data risk explicitly. Most HTTP diagnostics require no digests derived from credentials.

## 11. Correlation across proxy, Keycloak, and application

A request reference locates the same transaction across components without placing credentials into logs. Know which component generates it and how it propagates.

Never blindly trust request IDs supplied by external clients. Gateways can generate fresh IDs or validate/constrain format before forwarding. Structured loggers must treat inputs strictly as data, never as control text.

Not all components support identical headers or emit identical correlation IDs automatically. When needed, combine minimal fields such as timestamp, route, client reference, instance, and error code; confirm exact capabilities of the running deployment.

Node clocks must stay synchronized for meaningful timeline correlation. Measure durations locally within each process; never compute precise latency by subtracting two timestamps from drifting hosts.

## 12. Practical diagnostic workflow

Suppose an application reports intermittent refresh failures.

1. **Lock scope:** Pick a test account/client and a bounded reproduction window.
2. **Observe request:** Confirm endpoint, method, Content-Type, and HTTP status; never log tokens.
3. **Read protocol errors:** Separate `invalid_grant`, `invalid_client`, timeouts, and proxy errors.
4. **Correlate events:** Locate the request reference and records sharing the context.
5. **Check concurrency:** Inspect refresh generation numbers and started/success/rejected counts.
6. **Pinpoint cause:** E.g., two instances concurrently using an old generation.
7. **Fix in the right spot:** Coordinate refreshes and update state rather than raising all timeouts.
8. **Verify:** Reproduce concurrently within test scope and confirm zero secrets entered logs.
9. **Tear down diagnostics:** Disable extra collection and clean temporary files per policy.

This workflow catches race conditions without ever seeing the refresh token string. If a log feels useful only when it contains real tokens, revisit the observability design before expanding logging.

## 13. Testing redaction

Test both allowlisted-field policies and channels capable of unintended capture.

Use synthetic, searchable sentinels holding zero real auth value:

```text
TEST_ONLY_PASSWORD_SENTINEL
TEST_ONLY_REFRESH_SENTINEL
TEST_ONLY_COOKIE_SENTINEL
```

Place them into tested positions in a controlled environment: headers, queries, forms, nested JSON, error messages, and payload formats the system actually accepts.

Then verify:

| Test case | Required outcome |
|---|---|
| Successful request containing sensitive fields | Sentinels never appear in inspected log sinks |
| Rejected request | Exception/error paths still omit raw payloads |
| Mixed-case headers | Still stripped per header rules |
| Repeated or nested form/JSON fields | Values never leak through alternate branches |
| Malformed payload or unsupported Content-Type | Body dropped, never falls back to raw |
| Configured verbose/APM capture | Creates no out-of-policy collection channel |
| Log exports or support bundles | Do not re-inject secrets from raw sources |
| Newlines/oversized inputs | Logs remain structured and properly bounded |

Search for encoded forms tools may write too, such as URL-encoded or Base64 representations, when they belong to real processing paths. Do not grep only for one sample JWT prefix and conclude all secrets are masked.

Check every identified sink: console, files, collectors, APM, search archives, and CI artifacts if involved. Never claim system-wide verification after unit-testing only a single redaction helper.

## 14. Handoff evidence bundle

A concise evidence bundle typically includes:

- Environment, versions, and relevant artifacts.
- Expected vs. actual description.
- Sample request with credentials replaced by placeholders.
- Method, route, status, and necessary error codes.
- A structured log excerpt verified clean of sensitive data.
- Timestamps, request references, and instances.
- Recent changes and verified hypotheses.

Response examples used to show structure must clearly mark substituted data:

```json
{
  "access_token": "[REDACTED]",
  "refresh_token": "[REDACTED]",
  "expires_in": 300,
  "token_type": "Bearer"
}
```

Never treat this illustrative snippet as a reason to log token responses in operations. Knowing a token was issued and its TTL is adequately captured by a success event with allowlisted fields.

Before sending an evidence bundle, re-inspect the final payload, including attachments and metadata. Redacting inside one UI pane does not guarantee a file exported from a tool is also redacted.

## 15. When credentials are discovered in logs

If real credentials are found in logs, address both the persisted values and the leaking source:

1. Stop or narrow the offending logging/capture mechanism.
2. Identify credential type, scope, and all locations stored/forwarded.
3. Revoke, rotate, or terminate sessions per applicable capabilities and procedures.
4. Restrict access and purge/handle copies per operational policy.
5. Fix the logger/capture config and re-test before re-enabling collection.

Deleting a line from a log-viewer UI does not guarantee data vanished from archives, indexes, exports, or other artifacts. Nor does masking in a dashboard replace rotating still-valid credentials.

Response severity depends on credential type and real exposure; establish facts before broadening actions.

## 16. Applied exercise

A team uses a GUI HTTP client to diagnose token errors. Collections are synced via a cloud sync service; one request carries a refresh token in a form body, while another carries client authentication in a header. The app does not log bodies, yet APM auto-captures requests and responses.

Formulate a response plan:

1. Where could credentials already have been persisted?
2. Which minimal request separates network errors, client auth, and grant errors?
3. Which log fields suffice to detect two refreshes using the same generation?
4. Why does masking `Authorization` at the proxy fail to cover the form-body refresh token?
5. How do you test redaction across both happy paths and exceptions?
6. What evidence bundle can be handed off without real tokens?
7. What must change before continuing to sync or export collections?

A sound outcome strips requests down to essential data, moves secrets into protected local mechanisms, constrains APM capture, and emits allowlisted event logs. Then reproduce the issue and verify sinks with synthetic sentinels before expanding collection.

## 17. Key principle to remember

HTTP tools show what was sent and received; structured logs explain what the system did. Link the two sources through diagnostic context, never by copying credentials.

Collect based on hypotheses, validate TLS, preserve protocol boundaries, and build logs from field allowlists. Redaction is proven only when every real path and storage sink participating in operations has been tested.
