# Bearer token leakage

## 1. Objective of the security requirement

Bearer token leakage is an incident in which an access-granting token appears in a location or in the possession of a party not authorized to hold it. When specifying security requirements, the goal is not merely "encrypt the token," but rather to identify:

- Which tokens need protection and which components genuinely need to touch them.
- Which paths can carry tokens outside trusted boundaries.
- What actions a holder of a leaked token can perform.
- How the system can constrain, detect, and terminate that usability.
- What evidence proves the requirement is implemented at every layer.

This lesson frames the problem in a hypothetical sales system. Users log in, the app receives an access token and calls the orders API via a gateway. The gateway, Java app, error-tracking system, and logging platform can each observe parts of requests. Operations support staff may view logs yet are unauthorized to act under customer identities.

Requirements must ensure log-viewing privileges never inadvertently become privileges to call customer APIs. All requirement IDs, thresholds, and data in the examples below are constructed for the learning scenario; they are not mandatory configurations for every product.

## 2. Why bearer token leakage is dangerous

### 2.1. Usage rights attach to possessing the token

Bearer tokens allow any party possessing them to access resources without proving additional possession of a cryptographic key. Hence tokens require protection both in transit and at rest. For HTTP APIs using Bearer authentication, a request format is:

```http
GET /orders HTTP/1.1
Host: orders.example.test
Authorization: Bearer <ACCESS_TOKEN_PLACEHOLDER>
```

The placeholder above is not a real token. In test environments, use only credentials issued specifically for isolated environments. Header transport and channel protection requirements are defined in [RFC 6750, Sections 2.1 and 5.2](https://www.rfc-editor.org/rfc/rfc6750.html).

A stolen valid token typically needs no modification. The holder can simply resend the raw token to the API. Thus, passing signature validation does not prove a request originated from the original application or user.

### 2.2. Token format does not determine replayability

Distinguish two independent axes:

| Axis | Question to answer |
|---|---|
| Format | Is the token an opaque string or does it carry JWT claims? |
| Usage condition | Is the token alone enough or is proof of key possession also required? |

JWTs can be signed, encrypted, or combine both mechanisms. Signed-only JWTs do not conceal their payload; JWT structure is described in [RFC 7519, Section 3](https://www.rfc-editor.org/rfc/rfc7519.html#section-3). Therefore, never put passwords, private keys, or unnecessary personal data in claims.

Encrypting token contents also does not automatically stop someone holding the raw token string from replaying it. Limiting that requires an additional usage condition enforced by the recipient. Similarly, opaque tokens avoid exposing claims directly yet remain usable while still valid bearer tokens.

### 2.3. Distinguish access tokens, refresh tokens, and signing keys

In the example system's design:

- Access tokens call the orders API for a short duration.
- Refresh tokens are used at the authorization server to obtain new access tokens; the orders API does not accept them as credentials.
- Signing keys belong to token-issuance or verification infrastructure, not data sent with every user request.

Each category needs its own incident playbook. A leaked access token does not prove the signing key leaked. Conversely, if a refresh token and its usage authority are compromised, merely waiting for the current access token to expire may not end the incident. Never use one generic "rotate secret" action for all three scenarios.

## 3. Identify assets and trust boundaries

Before writing requirements, map where tokens appear. A minimal diagram for the example scenario is:

```mermaid
flowchart LR
    C[Client] -->|Token over protected channel| G[Gateway]
    G -->|Token to authorized API| A[Orders API]
    A -->|Authentication decision| R[Resource access]
    G -->|Filtered events| O[Logs and tracing]
    A -->|Filtered events| O
    O --> S[Operations staff]
```

The two arrows to logging represent credential-stripped data streams, not full copies of requests. If an APM automatically captures requests prior to the application's filtering point, the real diagram contains an extra leak path to remediate.

For each point, document:

| Component | Need to use token | Requirement question to resolve |
|---|---|---|
| Client | Holds token to call API | Which components can read it, and how long does it persist? |
| Gateway | Validates or routes to exact API | Are headers stored, reflected, or forwarded elsewhere? |
| Orders API | Verifies and evaluates permissions | Does the token enter exceptions, audits, or queues? |
| Authorization server | Issues and manages validity | Which tokens and grants does revocation affect? |
| Logs, tracing, APM | Observe decisions and errors | Can observability work without retaining credentials? |
| Support and admin tools | Investigate by event ID | Do they need raw tokens or only reference IDs? |

"Internal" is not a concrete access right. Staff reading dashboards, an exporter shipping data to vendors, and a service processing orders are three principals with distinct privileges.

## 4. Threat model by leak vector

### 4.1. Paths to examine

| Leak path | Scenario in example system | Impact to block |
|---|---|---|
| URL | Frontend appends token to order download link | Credentials enter history, URL logs, or analytics tools |
| Header capture | Gateway or HTTP client logs full headers | Log readers obtain unexpired credentials |
| Error capture | Library attaches request context to exceptions | APM or tickets receive token copies |
| Client memory | Untrusted script reads token | Token or privileged actions hijacked |
| Wrong-target forwarding | HTTP client retains Authorization across redirects | Out-of-scope services receive tokens |
| Support tools | User submits DevTools screenshots or cURL commands | Tickets and chats become credential stores |
| Caches or dumps | Token-issuance responses are cached | Tokens persist beyond intended lifecycle and access rights |
| CI and testing | Real credentials pasted into fixtures or output | Artifact readers gain API access |

RFC 9700 forbids clients from passing access tokens via URI queries as in the legacy query bearer mechanism, while recommending narrow audiences and privileges to limit impact if leaked. See [RFC 9700, Sections 4.3.2 and 2.3](https://www.rfc-editor.org/rfc/rfc9700.html#section-4.3.2).

For URLs, Referer leakage risk depends on where data sits in the URL, browser policy, and navigation target; never assume every URL leaks full credentials. Nevertheless, blocking tokens from URLs by design eliminates an entire class of incidents to manage.

### 4.2. A concrete abuse case

**AC-BTL-01 — Using a token from the logging system**

1. A legitimate user sends a request to the orders API.
2. Middleware enables full-header logging on failed requests.
3. Logs containing `Authorization` are shipped to the observability platform.
4. An account with log-read-only access retrieves the token.
5. That account attempts calling the orders API with the harvested credential.

The failure point is the credential crossing from the request-processing flow into an observability flow with a broader reader audience. TLS on the user's connection does not remove copies already written at endpoints.

An abuse case must trace back to at least three requirement groups: preventing credential logging, limiting token privileges, and terminating validity during incidents.

## 5. Illustrative security requirement set

The words **must** and **must not** in this section form the contract of the example sales system. Every requirement needs an owner and verification evidence; a line like "tokens must be secure" is insufficient for acceptance.

### BTL-01 — Accept access tokens only in declared locations

The orders API must use the `Authorization` header for access tokens; it must not accept the same credential from query strings, paths, or arbitrary body fields. If a request supplies credentials in multiple locations, the API must reject before business processing rather than picking one via implicit precedence.

Endpoints serving other purposes, such as token issuance or revocation, must define separate contracts. This rule does not imply every OAuth endpoint uses the same body structure.

**Owner:** API team and gateway team.

**Evidence:** Requests placing valid tokens in query parameters do not authenticate successfully; the system does not reflect sensitive query values into error messages.

### BTL-02 — Protect every hop carrying credentials

Clients may send tokens only to configured HTTPS origins. Gateway-to-API links must use protected channels per the approved deployment model. HTTP clients must verify peer identity; never use certificate-verification bypass settings in operational environments.

If a URL redirects to a different origin, the client must not automatically carry `Authorization` there. "Different origin" must evaluate scheme, host, and port—not just compare a domain suffix.

**Owner:** Platform team and HTTP client maintainers.

**Evidence:** Out-of-list targets never receive the header; requests fail when certificate validation fails. Clients never send tokens over HTTP expecting server redirects to HTTPS to retroactively protect them.

### BTL-03 — Credentials must not enter routine observability flows

Gateways, apps, tracing, APM, and telemetry exporters must strip `Authorization`, refresh tokens, and authenticating session cookies before writing or exporting data. This applies to successful requests, rejected requests, timeouts, and exceptions.

Design should favor allowlists of permitted log fields. Header-name denylists are only an extra layer since credentials can appear in request bodies or error strings.

OWASP lists access tokens and authentication secrets among data to exclude from direct logging; see [Logging Cheat Sheet, Data to exclude](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html#data-to-exclude). In this example, the chosen policy is stripping credential values from routine telemetry.

**Owner:** Observability team alongside each service owner.

**Evidence:** Use identifiable test credentials and inspect every declared sink. Checking only application-emitted logs is insufficient evidence for the whole pipeline.

### BTL-04 — Declare the client token-retention strategy

Client specs must state client type, where tokens live, who can read them, and deletion conditions. For the hypothetical web app using backend-for-frontend, access tokens stay on the backend; browsers use session cookies under a separate contract.

This is an architectural choice for the example, not a claim that all apps must use backend-for-frontend. If an SPA holds tokens directly, the design team must document same-origin JavaScript risks and make explicit persistence decisions.

`HttpOnly` cookies restrict JavaScript from reading cookies directly; they do not guarantee malicious scripts cannot trigger in-session requests. When browsers send cookies automatically, designs also need CSRF controls and proper cookie policies. Moving tokens from `localStorage` to cookies does not conclude the security analysis.

**Owner:** Frontend and backend-for-frontend teams.

**Evidence:** Data-flow diagrams accurately show where tokens live; logout clears client state per contract without leaving tokens in analytics or unexpected persistent state.

### BTL-05 — Constrain permissions and audience

The example authorization server must issue tokens only for needed resources. The orders API must verify tokens were issued for itself and evaluate action, object, and tenant permissions on every request.

For example, an order-read token must not edit shipping addresses. A tenant A token must not read tenant B orders even though both hit the same endpoint. Scopes do not replace per-object permission checks.

**Owner:** Identity team and API team.

**Evidence:** Requests with wrong audience, wrong action, or wrong tenant are rejected. When testing wrong-tenant access, use a resource that genuinely exists in the other tenant to avoid mistaking "not found" for working access control.

### BTL-06 — Declare usage time bounds

In the example, access tokens have a maximum lifetime of 300 seconds. Resource servers allow at most 15 seconds of clock skew under shared policy. These are illustrative values chosen by the design team, not OAuth standards.

Requirements must distinguish token lifetime, login session lifetime, and refresh token lifetime. A long session does not require each access token to live correspondingly long.

**Owner:** Identity team and platform team.

**Evidence:** Verify expiry boundaries on representative nodes, including skew boundaries. Report actual deployed effective lifetimes rather than merely reading issuer configuration values.

### BTL-07 — Scoped revocation with clear propagation bounds

For sensitive admin operations in the example, once a revocation event is accepted by the authoritative system, all in-scope resource servers must reject revoked tokens within at most 45 seconds.

Design must specify the enforcement mechanism: online status checks, distributed revocation lists, or an equivalent solution. JWTs checked locally only for signature and expiration do not automatically meet this early-revocation requirement.

RFC 7009 defines the revocation protocol and notes propagation delays may exist. Hence a response from the revocation endpoint does not replace proving every API applied the change; see [RFC 7009, Section 2.1](https://www.rfc-editor.org/rfc/rfc7009.html#section-2.1).

**Owner:** Identity team, API team, and operations.

**Evidence:** Measure from revocation acceptance to rejection at the last node in the test pool, covering warm caches and delayed event delivery to a node.

If infrastructure can only wait for tokens to expire, requirements must state that exact limit. Never describe a logout button as "immediately invalidating all tokens" if servers do not enforce it.

### BTL-08 — Specify behavior when state cannot be checked

For admin APIs in the example, resource servers must reject requests when revocation state is staler than approved thresholds and cannot be refreshed. Never default to unlimited acceptance to preserve availability.

Lower-risk APIs may make different decisions, yet must document how long stale data may be used and who accepts the risk. This behavior must align with the 45-second limit if still claiming compliance with BTL-07.

**Owner:** API owners and business risk approvers.

**Evidence:** When disconnecting the state-update stream in an isolated environment, APIs behave per contract and emit alerts without logging tokens.

### BTL-09 — Reduce reusability when only the token leaks

For high-risk admin flows, the example design selects sender-constrained tokens. If choosing DPoP, resource servers must verify proofs and key bindings per the deployed profile—not merely check that a header exists.

DPoP provides application-layer proof of key possession. This control has limits when the client environment is compromised and attackers can also use keys or signing functions. See [RFC 9449, Section 11](https://www.rfc-editor.org/rfc/rfc9449.html#section-11).

**Owner:** Identity team and admin API team.

**Evidence:** Copying a token to a client lacking the corresponding key is insufficient for access; invalid or replayed proofs are handled per profile. This changes token usage conditions beyond pure bearer-only semantics.

### BTL-10 — Limit copies and reflection

Orders API error responses must never echo back credentials, full request headers, or request dumps. Support tools receive only request IDs and filtered details.

At token-issuing endpoints, responses carrying tokens must carry protocol cache-prevention policies. OAuth specifies headers like `Cache-Control: no-store` and `Pragma: no-cache` for responses holding sensitive data; see [RFC 6749, Section 5.1](https://www.rfc-editor.org/rfc/rfc6749.html#section-5.1).

**Owner:** API team, identity team, and support team.

**Evidence:** Inspect success and error responses at the exact endpoints; do not infer from one route's cache config across all other routes. Anti-cache headers do not replace stripping tokens from proxy logs.

### BTL-11 — Investigability without requiring original tokens

Audits must hold enough data to correlate authentication decisions with requests and business operations. Fields may include server time, server-managed request ID, route ID, auth outcome, reason code, and verified subject identifier.

Never log raw tokens, fully decoded tokens, or token substrings out of habit. If a per-token correlation ID is genuinely needed, it requires dedicated design for algorithm, keys, read rights, and retention; that correlation ID can itself remain sensitive data.

**Owner:** Security engineering and observability teams.

**Evidence:** Investigators reconstruct event chains from reference IDs without copying credentials from logs into other tools.

### BTL-12 — Incident actions tied to owners

Once token leakage is confirmed, workflows must designate who is authorized to revoke tokens or grants, who closes the leak path, who assesses impact scope, and who notifies stakeholders.

Never submit system credentials to public token-inspection websites to "see if they are still alive." Verification must use authorized infrastructure and create no out-of-scope copies.

**Owner:** Incident commander alongside identity and service owners.

**Evidence:** A drill with test credentials demonstrates steps, execution rights, timelines, and forensic data sources.

## 6. Estimating the risk window instead of merely saying "short TTL"

Suppose a token leaks at time `t_leak`. Milestones in the example model:

- `t_exp`: when the token expires.
- `s`: maximum expiry tolerance actually enforced by resource servers.
- `t_detect`: when the incident is detected and handling begins.
- `d_contain`: total time from detection until blocking controls take effect across the in-scope surface.

If both expiry checks and blocking controls operate as modeled, the remaining abuse window post-leak is estimated as:

```text
W = max(0, min(t_exp + s, t_detect + d_contain) - t_leak)
```

This formula is a lesson analytical model, not a standard protocol formula. It omits cases where attackers mint new tokens, data was already copied before blocking, or APIs sit outside revocation scope.

Example using seconds from issuance:

```text
Issued:                       0
Token leaked:               120
Detected & revoke received: 180
Revocation effective:       225
Nominal expiry:             300
Skew tolerance ends:        315

With 45s revocation:        W = 225 - 120 = 105 seconds
Waiting for expiry only:    W = 315 - 120 = 195 seconds
```

If detected at 180 yet requiring another 30 seconds to accept the revocation request, total time to block is no longer 45 seconds from detection. Requirements must state the exact start point of each measurement.

Similarly, if a refresh token remains usable to mint new tokens, one access token's expiration is not the upper bound of the incident. Containment scope must include ongoing issuance capability.

## 7. Example spec ready for implementation tickets

A complete requirement can be written as:

```yaml
id: BTL-03
title: Credentials never appear in telemetry
risk: Telemetry readers use customer credentials to call APIs
scope:
  - edge gateway
  - orders-api
  - tracing collector
  - error reporting agent
trigger:
  - successful requests
  - rejected requests
  - exceptions before and after authentication
required_behavior:
  - Strip credentials before logging or exporting
  - Log only fields in the approved audit schema
  - Prevent debug modes from bypassing filtering rules
verification:
  credential_type: Use test-only tokens in an isolated environment
  evidence:
    - Capture configurations for each component
    - Search results for marker values across every sink
    - Sample responses for error branches
owner: Observability team and service owners
failure_condition: Any in-scope sink contains raw credentials
```

This is a requirement-content template, not a library execution config. It prevents closing a ticket "mask tokens in Java logger" while gateways or agents still emit tokens.

An illustrative audit event:

```json
{
  "event": "access_decision",
  "request_id": "request-example-042",
  "route_id": "orders.list",
  "outcome": "denied",
  "reason": "token_inactive",
  "service": "orders-api"
}
```

Events do not need credentials to show the API rejected an inactive token. A `subject_id` is added only per data policy and from trusted verification outcomes; never log unverified claims as authenticated identities.

On the Java side, avoid indirect logging paths such as `request.toString()`, auto-generated `toString()` on credential-bearing DTOs, HTTP interceptors, and exceptions embedding exchange details. Business loggers emitting safe fields alone do not prove these paths are controlled.

## 8. Verification criteria and expected evidence

This section designs verification scenarios for requirements; it is not a report that any system has run and passed tests.

| ID | Condition and action | Required result | Evidence to collect |
|---|---|---|---|
| V-01 | Call API with test token in correct location | Request proceeds per granted permissions | Response and filtered audit |
| V-02 | Place token in Orders API query parameter | Does not authenticate via query | Response and URL logs free of credentials |
| V-03 | Send credentials in both header and query simultaneously | No business processing via implicitly chosen credential | Error code and decision trace |
| V-04 | Trigger exceptions before and after authentication | Credentials absent across all declared sinks | Gateway, app, APM, and collector logs |
| V-05 | Redirect client to a different test origin | Target origin never receives Authorization | Receiver-side capture using dummy data |
| V-06 | Valid signature yet wrong audience or tenant | Cannot access unauthorized resources | Response and rejection event |
| V-07 | Send requests right around expiry and skew boundaries | Decisions match published boundaries | Server timestamps and per-node outcomes |
| V-08 | Revoke while one node retains stale cached state | All in-scope nodes block within limit | Timestamps of final acceptances and rejections |
| V-09 | Sever revocation-state update stream | Approved stale-data policy enforced | Access decisions and alerts |
| V-10 | Under DPoP profile, copy token without key | Cannot access using token alone | Rejection codes and proof-verification traces |
| V-11 | Inspect token-issuance responses and API error responses | Tokens not cached against contract; credentials not reflected | Sanitized headers and bodies |
| V-12 | Log out then retry old token from another test client | Outcome matches published logout scope and latency | Logout, revocation, and API decision timestamps |

Distinguish two failure outcomes: "rejected due to invalid token" and "rejected due to insufficient permissions." If all negative cases only use malformed tokens, there is no evidence audience, tenant, or revocation enforcement works.

When searching for marker values, account for actual export formats such as JSON escaping, compression, and encoding. Never assume a single plain-text grep across one file covers all copies. Conversely, never paste real tokens into search dashboards just to gather evidence.

## 9. Response once leakage is detected

Exact sequences depend on the incident, yet the example system's plan includes these action groups:

1. **Contain scope:** which tokens, types, issued to whom, which audiences, where data appeared, and who had read access. Never send original credentials in notification channels.
2. **Close the leak path:** disable capture branches or fix export configs while preserving audits needed for investigation.
3. **Terminate usability:** revoke tokens, sessions, or grants per determined scope; check re-issuance capability if refresh tokens are affected.
4. **Confirm at point of use:** verify resource servers actually reject tokens, not merely that an admin screen shows "revoked."
5. **Assess impact:** what access occurred, which records were read or modified, and whether cross-tenant actions happened.
6. **Control copies:** restrict read access to affected logs, tickets, and artifacts; manage retention, evidence preservation, and purge per approved policy.
7. **Close requirement gaps:** assign owners to leak paths and re-verify using test credentials.

Never immediately wipe all logs upon finding a token, as forensic trails can be lost. Also do not keep propagating unfiltered copies merely to "preserve evidence"; evidence vaults need separate access controls and workflows.

Rotating signing keys is a measure for certain scenarios with broader scope that can impact many tokens. If the root cause is merely middleware logging `Authorization`, rotating keys while leaving middleware intact will immediately leak the new tokens too.

## 10. Design conclusions to avoid

| Inaccurate conclusion | Verifiable way to write the requirement |
|---|---|
| "HTTPS is enabled so tokens cannot leak" | Specify every transit hop and every endpoint authorized to process credentials |
| "JWT is signed so stolen tokens are useless" | Evaluate reuse of unexpired tokens and key-possession conditions if any |
| "Deleting tokens on client at logout suffices" | Declare validity of token copies residing elsewhere |
| "CORS stops other clients from using tokens" | Resource servers enforce credentials and rights; CORS is no barrier to arbitrary HTTP clients |
| "MFA is enabled so leaked tokens are blocked" | Specify which operations genuinely require re-authentication or additional confirmation |
| "Masking the last four characters is safe" | Exclude credential values from routine sinks; use purpose-built correlation IDs if needed |
| "Short TTL means no incident response needed" | Measure abuse windows, new-token minting capability, and accessed data scope |
| "Got 200 from revoke endpoint so blocking is done" | Measure latency and verify at resource servers across entire committed scope |

A sound specification connects assets, leak paths, mandatory behaviors, owners, and evidence. For bearer token leakage, success means minimizing places holding credentials, bounding privileges if compromised, and accurately stating revocation capability. Never turn assumptions like "internal logs," "safe JWTs," or "logged out" into unproven security guarantees.
