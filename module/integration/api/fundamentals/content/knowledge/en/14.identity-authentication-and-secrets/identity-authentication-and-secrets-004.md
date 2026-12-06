# Basic Authentication and Transport Protection Requirements

In an integration API, the calling system must prove who it is before accessing data or performing operations. **HTTP Basic authentication** is a simple authentication mechanism: the client sends a *user-id* and password pair in the `Authorization` header of an HTTP request. The server verifies this pair and decides whether to accept the identity.

The most common misconception is that the information sent in the header is **Base64-encoded, not encrypted**. Anyone who reads the Base64 value can immediately recover the user-id and password string. Therefore, using Basic over an unprotected HTTP connection exposes login credentials to interception and immediate reuse.

This lesson belongs to the **Identity, Authentication, and Secrets** chapter of the **INTEGRATION_API_FUNDAMENTALS** module, framed around designing APIs as **communication contracts between systems**. It explains HTTP Basic syntax, the challenge mechanism, transport and system-wide data protection requirements, credential lifecycle management, as well as security, reliability, and compatibility considerations.

After completing this lesson, learners can read a Basic exchange, distinguish Base64 from secure encryption, explain why HTTPS is mandatory, design semantically accurate `401` and `403` responses, identify leak points along the entire request path, and choose an authentication mechanism suited to integration needs.

## 1. What does Basic authentication authenticate?

A private endpoint may require clients to supply a user-id and password to authenticate. Basic specifies only **how credentials are transported over HTTP**; it does not define:

- How users or applications are provisioned accounts.
- How passwords are stored and verified inside the system.
- Which resources the authenticated identity may access.
- What policies govern credential expiration, revocation, or rotation.
- Whether additional measures such as rate limits, IP controls, or mTLS apply.

Therefore, we must distinguish:

| Concept | Question | Partner API example |
|---|---|---|
| **Authentication** | Are the credentials valid, and which identity do they correspond to? | Basic `partner_a` has the right password |
| **Authorization** | What actions can that identity perform on which resources? | `partner_a` may only read orders for tenant A |
| **Transport security** | Is data kept confidential and intact between connection endpoints? | HTTPS/TLS is properly configured and verified |
| **Secret management** | Who holds the password, where is it stored, and how is it rotated and revoked? | Secret manager, rotated periodically or on suspected leak |

A request that **authenticates successfully** can still be rejected for **lack of permission**. Conversely, a TLS-protected transport channel does not prove an account holds valid permissions.

## 2. Authorization header format in HTTP Basic

HTTP Basic is specified in **RFC 7617**. The client joins the user-id and password with the first colon:

```text
user-pass = user-id ":" password
credentials = Base64(encode(user-pass into octets))
Authorization: Basic <credentials>
```

Using completely hypothetical example data:

```text
user-id  = demo
password = secret
String   = demo:secret
Base64   = ZGVtbzpzZWNyZXQ=
```

The request may look like this:

```http
GET /v1/me HTTP/1.1
Host: api.example.test
Authorization: Basic ZGVtbzpzZWNyZXQ=
Accept: application/json
```

The value `ZGVtbzpzZWNyZXQ=` decodes directly to `demo:secret`. The `demo/secret` credentials are purely illustrative, **not credentials to use in real systems**.

### 2.1. Base64 is encoding, not encryption

Base64 turns byte sequences into ASCII characters for convenient transport in HTTP headers. It **uses no secret key** and does not prevent anyone from decoding it.

```mermaid
flowchart LR
  A["user-id + ':' + password"] --> B["Encode to bytes"]
  B --> C["Base64 encoding"]
  C --> D["Authorization: Basic ..."]
  D --> E["Server: Base64 decode"]
  E --> F["Verify credentials"]
```

In the diagram, Base64 only changes the representation of the data. **HTTPS/TLS is the layer that protects information in transit.** If an attacker obtains the Basic header in clear form at any point after TLS decryption, they can still recover the credentials.

### 2.2. Colons and special characters

The **first** `:` in the decoded string acts as the separator:

- `alice:password` → user-id `alice`, password `password`.
- `alice:pass:with:colons` → user-id `alice`, password `pass:with:colons`.
- A user-id **cannot contain `:`** due to Basic's splitting rule.
- Neither user-id nor password may contain prohibited control characters per RFC 7617.

The server must not arbitrarily split on **every** colon and discard the rest of the password. It should also enforce length limits on the header and credentials before decoding to prevent oversized inputs from exhausting resources.

### 2.3. Unicode and the charset parameter

When a user-id or password contains non-ASCII characters, the byte encoding must be agreed upon. RFC 7617 allows the challenge to advertise:

```http
WWW-Authenticate: Basic realm="integration-api", charset="UTF-8"
```

`charset="UTF-8"` is a parameter in the **`WWW-Authenticate` challenge**, not a new parameter inserted into the `Authorization: Basic ...` header. Per RFC 7617, this parameter indicates a requirement to use UTF-8 with appropriate Unicode normalization; server and client must align implementations, especially for accounts with accented characters such as Vietnamese diacritics.

If the challenge omits `charset`, historical Basic compatibility leaves non-ASCII character encoding **ambiguously defined**; clients may interpret it differently. For integration APIs where both ends are controlled, a simple approach is using ASCII account identifiers and randomly generated passwords from a clearly supported character set, or publishing UTF-8 and testing with real clients.

## 3. Challenge mechanism and 401 responses

In HTTP, the server can prompt the client to authenticate using **`401 Unauthorized`** alongside a **`WWW-Authenticate`** header containing at least one challenge suitable for the protected resource.

Example request missing an authentication header:

```http
GET /v1/orders HTTP/1.1
Host: api.example.test
Accept: application/json
```

Server responds:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Basic realm="integration-api", charset="UTF-8"
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://api.example.test/problems/authentication-required",
  "title": "Authentication required",
  "status": 401,
  "detail": "Valid authentication credentials are required to access this API."
}
```

`realm` names a **protection space** so clients understand where credentials may be reused; it is not a tenant-authorization mechanism. Realm names should remain contractually stable and should not include private data or expose internal structure.

The client can receive the challenge, retrieve authorized credentials, and resend the request over HTTPS:

```http
GET /v1/orders HTTP/1.1
Host: api.example.test
Authorization: Basic ZGVtbzpzZWNyZXQ=
Accept: application/json
```

With valid credentials **and permissions**, the server can return:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, no-store

{
  "items": [
    {"id": "ord_101", "status": "created"}
  ]
}
```

In practice, some clients send `Authorization` on the very first request if they already know the endpoint requires Basic. They do not have to wait for an unauthenticated probe request; however, they must still verify the origin and protect credentials.

### 3.1. Distinguishing 401, 403, and 404

| Scenario | Typically appropriate HTTP status | What should the client do? |
|---|---|---|
| Missing `Authorization` on an endpoint requiring Basic | `401` + `WWW-Authenticate` | Prompt for / retrieve valid credentials |
| Malformed Basic header or invalid credentials | `401` + challenge | Stop or fix credentials; avoid infinite retries |
| Valid credentials, lacking permission to export data | `403 Forbidden` | Report restricted access, contact administrator |
| Resource does not exist or must be hidden per security policy | `404 Not Found` | Handle as not found / unavailable |
| Too many attempts per rate-limit policy | Possibly `429 Too Many Requests` | Follow retry guidance, avoid brute force |

`401` represents **missing or failed authentication**, even though the HTTP standard name is *Unauthorized*. `403` typically indicates **the request was understood but refused**; in authenticated systems, that is usually an access-permission issue.

Never return `401` for every permission error, as clients may needlessly re-prompt users for passwords. Conversely, avoid returning `403` with detailed descriptions for resources whose existence policy requires hiding.

### 3.2. Do not leak password-check details

For invalid credentials, the API does not need to state "account exists, password wrong." A generic message such as "Invalid authentication credentials" reduces account enumeration risk. The backend can log specific reason codes internally in a secure, access-controlled manner.

When verifying secrets, avoid insecure comparisons susceptible to timing leaks and use appropriate password storage/verification mechanisms. For human credentials, use a dedicated password-hashing algorithm (such as Argon2id or an equivalently strong algorithm with proper policy), with per-password salts and attempt throttling; never store plaintext passwords merely because the API uses Basic.

## 4. Why must Basic be protected with HTTPS/TLS?

Basic repeats credentials in the header of every authenticated request. Over unencrypted HTTP, anyone observing the network path can see the entire header and **decode** the user-id/password pair. They can then call the API with the same credentials until the account is locked or the secret is rotated.

```text
Without TLS:
Client -- HTTP (Authorization: Basic ...) --> Server
               ^
               |
       Network observer can read and Base64-decode

With properly verified TLS:
Client == HTTPS/TLS: encryption + integrity check ==> Server
                |
       Path observer cannot see plaintext headers
```

HTTPS/TLS provides protection for the **properly established and verified TLS connection segment**:

- **Confidentiality:** network eavesdroppers cannot read headers or bodies inside the TLS connection.
- **Integrity:** protects data from unauthorized tampering in transit within TLS's security model.
- **Server authentication:** the client must verify the server's certificate and identity to avoid sending credentials to an imposter.

TLS **does not** automatically protect credentials once they appear in plaintext inside process memory, logs, debug tools, or systems after TLS decryption. Therefore, security requirements must span client, proxy, gateway, and backend.

### 4.1. Minimum requirements when using HTTPS

1. Send Basic credentials only to **`https://`** URLs whose target server is trusted.
2. Enable certificate-chain and hostname verification; never disable certificate checks "as a quick fix" in production.
3. Use TLS versions and cipher suites accepted by current organizational security policies; avoid deprecated versions.
4. Never allow endpoints to accept Basic over plaintext HTTP, even in internal networks assumed to be "trusted."
5. Control redirects: clients must not automatically forward credentials to another origin or downgrade to HTTP.
6. For browsers, HSTS can reduce HTTP exposure, though it does not replace calling HTTPS from the start.

**Never rely on an HTTP-to-HTTPS redirect to protect a request initially sent over HTTP.** If a client sends `Authorization: Basic ...` on the initial `http://` request, the credentials may already be exposed before the server can reply with `301` or `308`.

### 4.2. TLS termination and internal hops

In a common architecture:

```mermaid
flowchart LR
  C["Integration Client"] -- "HTTPS/TLS" --> G["API Gateway / TLS termination"]
  G -- "Connection protected per policy" --> S["Backend API"]
  S --> V["Credential store"]
  S --> D["Business data"]
```

At the gateway, TLS may terminate, leaving the request as plaintext inside the gateway process. If the gateway forwards `Authorization` to the backend, the next hop must also be protected via an appropriate connection and policy, such as HTTPS/mTLS inside the service network. Do not assume an internal network is secure enough if lateral access, traffic capture, or misconfiguration risks remain.

Some deployments let the gateway **verify Basic** and pass verified identity info to the backend over a trusted channel. In that setup, the backend must not accept or trust client-supplied identity headers; the gateway must strip/overwrite external headers, authenticate its connection to the backend, and restrict direct backend access.

Determining whether a request used HTTPS at a backend behind a reverse proxy must rely on **trusted-proxy configuration**. Never blindly trust `X-Forwarded-Proto: https` from arbitrary clients to bypass TLS enforcement.

### 4.3. HTTPS still does not prevent secret theft at endpoints

Examples:

- The client logs all request headers and accidentally stores `Authorization`.
- The gateway enables verbose access logs containing authentication headers.
- APM/tracing tools automatically capture sensitive headers or bodies.
- The application stores passwords in a config file with overly broad read permissions.
- Staff paste Basic header values into tickets, screenshots, or chat.
- The client machine is infected with malware or the server is compromised.

In these cases, TLS cannot protect a secret **already exposed where it is used**. Treat `Authorization` as sensitive data that must be masked across all observability systems.

## 5. What security risks does Basic introduce?

| Risk | What can happen? | Primary mitigation |
|---|---|---|
| Plaintext HTTP sniffing | Attacker captures Base64 and recovers password | Enforce HTTPS/TLS, never send Basic over HTTP |
| Server spoofing | Client sends credentials to the wrong endpoint | Verify certificates, hostname, and origin |
| Log/tracing leaks | Basic header gets stored and viewed/copied | Redact `Authorization`, restrict sensitive logging |
| Credential reuse/replay | Leaked credentials reused across many requests | Least privilege, rotate/revoke, monitor |
| Brute force / credential stuffing | Trying many account/password pairs | Rate limiting, brute-force defenses, strong secrets |
| Shared accounts across systems | Cannot identify caller, cannot selectively revoke | Dedicated credentials per application/partner |
| Overly long-lived credentials | One leaked secret stays usable for months/years | Lifecycle, expiration, rotation, and revocation |
| Uncontrolled redirects | Client sends or resends headers to unintended hosts | Control redirects, bind credentials to origin |
| Missing object authorization | Valid account reads another tenant's data | Per-resource / per-tenant authorization |
| Browser caching credentials | Side-effecting actions triggered from another browser context | Context-appropriate Origin/CSRF controls, browser policies |

**Basic has no built-in replay protection**: an exposed header is inherently a reusable credential, not a one-time per-request signature. TLS protects the secret in transit, while preventing reuse of stolen secrets requires credential management and stronger authentication mechanisms.

## 6. Designing credential lifecycles for machine-to-machine integrations

Basic often appears in legacy integrations or environments where both systems are jointly managed; if Basic is still chosen, treat credentials as high-risk secrets.

### 6.1. Provisioning and storage

- Create **a separate identity per application/integration** instead of sharing a single admin account.
- For service accounts, use high-entropy random passwords and configure tools to support the chosen character set.
- Grant only **necessary permissions** by tenant, endpoint, and action; Basic does not replace authorization.
- Clients store credentials in a **secret manager** or protected secret mechanism; never commit to Git, sample files, container images, pipeline logs, or source code.
- Restrict read and copy permissions for credentials; audit secret administration operations.

An account with a static username and strong password is still a credential pair the client must guard. Never use an employee's personal login password for an automated job, because offboarding, account lockouts, or password resets will break the integration.

### 6.2. Rotation and revocation

A baseline policy can include:

1. Issue new credentials over a secure channel and store them in the secret manager.
2. Verify the integration using the new credentials within the intended permission scope.
3. Switch clients to the new credentials via a safe rollout procedure.
4. Revoke the old credentials once migration completes, or revoke immediately if exposure is confirmed.
5. Monitor `401`s, anomalous usage, and integration errors during transition.

When designing rotation, you may need a temporary window where **two credential sets are simultaneously valid** to prevent downtime, applied only for a controlled duration with explicit revocation steps. If the account or platform does not support zero-downtime rotation, the operational contract must specify the maintenance window and switchover steps.

### 6.3. Incident response after a leak

If an `Authorization: Basic ...` value appears in logs or tickets, **treat the underlying user-id/password pair as compromised**, even if only Base64 was visible. Priority remediation is disabling or rotating the credentials, scoping affected permissions, reviewing related logs/audits, and purging copies; **simply deleting the log line does not make a copied password safe again**.

## 7. How can integration clients send Basic safely?

In test environments, use tools with native Basic support rather than manually concatenating strings and headers.

Example with cURL:

```bash
curl --basic --user demo \
  --header "Accept: application/json" \
  "https://api.example.test/v1/me"
```

With this syntax, cURL prompts interactively for `demo`'s password. This example is for terminal use; never put real passwords in documentation or command history. In automated tasks, supply credentials via a managed secret mechanism and pass them appropriately for the runtime, avoiding process arguments or logs.

**Avoid commands containing plaintext passwords:**

```bash
# Example you SHOULD NOT use with real passwords:
curl --user "demo:secret" "https://api.example.test/v1/me"
```

Passwords can remain in shell history, appear in process listings depending on the environment, leak when copying snippets, or get captured by output collectors. Never enable debug/verbose logging containing request headers in environments with real credentials unless sensitive data masking is verified.

### 7.1. Client algorithm to follow

1. Verify the trusted HTTPS origin and dedicated integration account.
2. Retrieve credentials from the secret store per policy; never put them in URLs.
3. Use Basic strictly for the matching endpoint; if Unicode is required, follow the published encoding.
4. Send `Authorization` over a verified TLS connection; never forward the header to other hosts.
5. On `401`, check configuration/credential lifecycle; never retry endlessly with the same password.
6. On `403`, handle the permission error; do not automatically swap passwords.
7. On timeouts or network errors during writes, retry only under the endpoint's idempotency contract; Basic **does not** provide idempotency.

### 7.2. Peculiarities of HTTP Basic in browsers

Some browsers show an authentication prompt upon receiving `401` with `WWW-Authenticate: Basic ...`, cache credentials for that protection space, and automatically send them on subsequent requests. There is no simple standard HTTP Basic "logout" equivalent to invalidating a server session token; clearing cached credentials depends on browser and environment behavior.

Consequently, for interactive web applications, session management, MFA, logout, and UX usually motivate choosing a better-suited solution. If a browser can automatically attach Basic credentials to side-effecting requests, evaluate CSRF and Origin policies for the real model; **CORS is neither authentication nor a complete CSRF defense**.

## 8. Backend implementation guidance: validating headers and enforcing boundaries

The pseudocode below illustrates **control steps**, not a production-complete Basic authentication library:

```javascript
async function authenticateBasic(request) {
  // HTTPS must be enforced at the edge / trusted reverse proxy.
  assertTrustedSecureTransport(request);

  const header = getSingleAuthorizationHeader(request);

  if (!header || !hasBasicScheme(header)) {
    throw authenticationRequired({
      status: 401,
      wwwAuthenticate: 'Basic realm="integration-api", charset="UTF-8"'
    });
  }

  // Reject oversized credentials and invalid Base64 before deep processing.
  const userPassBytes = strictDecodeBasicWithLengthLimit(header);
  const credentials = parseUserIdAndPassword(userPassBytes, {
    charset: "UTF-8",
    splitAtFirstColon: true
  });

  if (!credentials) {
    throw invalidCredentials(); // 401, do not expose details.
  }

  const principal = await credentialService.verify({
    userId: credentials.userId,
    password: credentials.password
  });

  if (!principal || !principal.active) {
    throw invalidCredentials();
  }

  return principal;
}

async function listOrders(request) {
  const principal = await authenticateBasic(request);
  requirePermission(principal, "orders.read");

  // Queries must be scoped by tenant/permissions from the trusted principal.
  return orderService.listVisibleTo(principal);
}
```

`assertTrustedSecureTransport` must rely on the actual TLS connection or information from a **trusted configured reverse proxy**, never on an arbitrary client-attached header. Production implementations also need rate/attempt limiting, secure password storage, constant-time/timing-safe checks, request/header size limits, and audit policies.

Notes:

- Parse credentials using a **tested library** or RFC-compliant implementation, rejecting malformed input.
- Never log `header`, `userPassBytes`, or `password` in logs or traces.
- Never return those values in responses or exceptions.
- Centralize authentication enforcement and separate authorization; a valid identity alone does not grant access to every record.
- Protect all endpoints consistently, including GraphQL, uploads, WebSocket handshakes, or health endpoints if they require dedicated protection.
- Do not vary error responses in ways that leak account existence or why a password failed.

## 9. Comparing Basic with other authentication mechanisms

Basic's strength is **ease of implementation and broad HTTP client support**. However, re-sending a password on every request and lacking built-in token expiration or permission scopes at the Basic layer make it suboptimal for many modern systems.

| Mechanism | What the client sends | Strengths | Limitations to consider |
|---|---|---|---|
| **HTTP Basic** | User-id and password in Base64 | Simple, widely supported | Long-lived secret sent on every request; needs TLS, rotation, permission limits |
| **Bearer access token** | Token in `Authorization: Bearer ...` | Can be short-lived, integrates OAuth scopes and lifecycle management | Stolen tokens can still be replayed; still needs TLS and storage controls |
| **OAuth 2.0 Client Credentials** | Client authenticates to authorization server to obtain access token | Fits many machine-to-machine integrations with explicit permissions and token lifetimes | Requires managing client credentials, authorization server, and token validation |
| **mTLS** | Client certificate during TLS handshake | Mutual connection authentication, useful in service environments | PKI management, certificate issuance/rotation, binding identity to permissions |
| **Request signing** | Request-bound signature, timestamp/nonce per protocol | Can reduce message replay risk and verify content integrity | Canonicalization design, key management, anti-replay, and clock complexity |

Mechanisms can be **combined**. For example, a system might use OAuth access tokens at the API layer and mTLS between services. Do not swap Basic for a static API key and assume secret-exposure risks disappeared; static API keys also require transport protection and lifecycle management.

### When can Basic still be considered?

Basic can be acceptable for **closed integrations with few clients, well-controlled environments, and simple requirements**, provided end-to-end HTTPS exists across the trust boundary, credentials are dedicated, least privilege is enforced, storage is secure, and rotation plus log/access controls are in place. If the system needs end-user login, explicit logout, MFA, scoped delegation, or short-lived tokens, alternatives like OAuth 2.0/OpenID Connect are usually a better fit.

## 10. Defining Basic in OpenAPI

OpenAPI describes HTTP Basic using a **security scheme** with `type: http` and `scheme: basic`. Minimal example:

```yaml
openapi: 3.1.0
info:
  title: Integration Orders API
  version: 1.0.0
servers:
  - url: https://api.example.test
components:
  securitySchemes:
    basicAuth:
      type: http
      scheme: basic
      description: >
        Requires HTTPS. Dedicated integration account, least privilege,
        never log Authorization headers.
paths:
  /v1/me:
    get:
      security:
        - basicAuth: []
      responses:
        "200":
          description: Authenticated identity
        "401":
          description: Missing or invalid authentication credentials
          headers:
            WWW-Authenticate:
              description: Basic authentication challenge
              schema:
                type: string
        "403":
          description: Authenticated identity lacks permission
```

This YAML only illustrates the scheme and responses; complete documentation needs response schemas, integration account management, realm, rate limits, errors, and per-operation permission policies. An OpenAPI declaration **does not configure TLS, encrypt secrets, or replace authentication middleware**.

Operational documentation should clearly specify:

- Both test and production environments require HTTPS.
- Clients must verify certificates and hostnames.
- Which endpoints require Basic, which realm is published, and whether UTF-8 is used.
- How credentials are obtained, stored, rotated, and revoked; who holds admin rights.
- Permission scopes, tenant isolation, and error conditions.
- Retry policies, rate limits, and handling credential expiration.
- Where the system prohibits logging or echoing secrets.

## 11. Protecting secrets in logging, tracing, and operations

A request traverses many observability layers: web server, CDN/API gateway, reverse proxy, application middleware, service mesh, APM, and log collectors. **A single layer logging the Authorization header can undo transport protection for that captured copy.**

Safer logging approach:

```json
{
  "requestId": "req_8F2",
  "method": "GET",
  "route": "/v1/orders",
  "authScheme": "Basic",
  "principalId": "integration-partner-a",
  "status": 200,
  "durationMs": 34
}
```

This example logs the scheme name and verified principal ID without storing `Authorization` values or passwords. When logging identifiers, comply with organizational privacy and log-access policies.

Avoid:

```json
{
  "authorization": "Basic ZGVtbzpzZWNyZXQ=",
  "password": "secret"
}
```

That is an **unsafe** example, even with purely illustrative credentials. Redaction must happen **before logs/traces leave to external collectors**, including exception paths, debug request dumps, and support exports. Hiding values only in the log viewer UI after storage is insufficient.

Responses containing personal data or secrets must also carry appropriate cache controls, such as `Cache-Control: no-store` when warranted. Distinguish **not caching sensitive responses** from **not logging sensitive request headers**: they are risks at different layers and both must be addressed.

### 11.1. Observing without exposing passwords

You can monitor:

- Successful/failed Basic authentication counts by endpoint and verified principal where appropriate.
- Changes in `401` rates after credential rotation.
- `403` errors due to permission or tenant policies.
- `429` counts, source addresses, or unusual attempt patterns within legal/policy bounds.
- Credential verification latency and credential-store health.
- Usage of expiring or revoked credentials.

Never turn metrics, trace tags, or alerts into password storage. When investigating incidents, trace via request IDs and audit events; never ask users to send passwords or Basic headers in support tickets.

## 12. Integration testing and edge cases

Your test suite should cover both **HTTP Basic semantics** and **end-to-end secret protection**:

| Case | Setup | Expected verification |
|---|---|---|
| Missing credentials | Call protected endpoint without `Authorization` | `401`, with `WWW-Authenticate: Basic ...` |
| Wrong user-id or password | Send hypothetical invalid Basic credentials | `401`, without revealing which accounts exist |
| Malformed header | Invalid Base64 or missing colon separator | No crash; rejected per contract, typically `401` |
| Accented characters | Unicode user-id/password per policy | Client/server agree on UTF-8/charset without mismatch |
| Colon `:` in password | String like `demo:pass:extra` | Split on the first colon only |
| Plaintext HTTP | Call `http://` with Basic | Credentials not accepted over HTTP |
| Untrusted certificate | Server presents wrong hostname / untrusted cert | Client rejects without disabling TLS verification |
| Cross-origin redirect | Server redirects to a different host | Basic credentials not forwarded to that host |
| Gateway handles auth | TLS terminates at gateway, backend behind it | Every sensitive hop protected; identity headers cross a trust boundary |
| Valid credentials, lacking permission | Identity unauthorized for tenant B | `403` or `404` per visibility policy |
| Repeated wrong attempts | Send burst of failed auth requests | Rate limiting / monitoring triggers per policy |
| Rotation | Change integration account password | New client works, old credentials revoked on schedule |
| Post-leak revocation | Disable old credentials | Revoked credentials can no longer be used |
| Logs and traces | Send both successful and failing requests | No `Authorization`/password stored in any log path |
| Response caching | Call private data endpoint | No data leaked across users/tenants |
| Browser auto-attaching Basic | Attempt side-effecting request from browser context | CSRF/Origin controls enforced per model |
| Retrying write operations | Timeout after side-effecting request | No duplicate actions; idempotency applied where supported |

Beyond functional tests, run **deployment configuration checks** confirming plaintext HTTP is disabled and TLS certificates are verified in live environments. In multi-proxy setups, test header stripping and masking across 4xx, 5xx, and timeout paths.

## 13. Practical scenario: partner syncing orders

A partner calls `GET /v1/orders` every 5 minutes to sync orders. Initially, the partner proposes:

```text
URL: http://api.example.test/v1/orders
Authorization: Basic <base64(partner:password)>
Account: shared admin across multiple partners
Config storage: file committed in repository
Logging: full request headers for easy debugging
```

This design has multiple flaws:

1. Plaintext HTTP fails to protect passwords in transit.
2. An overly privileged shared account makes per-partner revocation impossible and weakens auditing.
3. Passwords in repositories spread to developer laptops, CI, clones, and Git history.
4. Logging request headers leaks credentials even after later upgrading to HTTPS.

A more suitable operational contract:

```text
Base URL: https://api.example.test
Authentication: HTTP Basic, realm="partner-orders"
Credentials: dedicated identity per partner
Transport: verified TLS, never redirect credentials to another origin
Authorization: orders.read permission scoped to assigned tenant only
Secrets: secret manager; documented rotation/revocation process
Logging: redact Authorization, correlate via requestId
Error handling: clearly separate 401/403/429
```

For new integrations, the team can evaluate OAuth 2.0 Client Credentials and short-lived access tokens to avoid sending long-lived passwords on every request. Whichever mechanism is chosen, transport protection, permission scoping, and secret storage management remain mandatory.

### Self-check questions

1. Why is `Basic ZGVtbzpzZWNyZXQ=` not considered securely encrypted data?
2. A client calls HTTP and receives a redirect to HTTPS: why might the password already be leaked?
3. Valid credentials accessing another tenant's resource: is this an authentication or authorization error?
4. Why is marking the `Authorization` header as "hidden in the log UI" insufficient?
5. When a Basic account shared by 10 partners leaks, what is the biggest difficulty with revocation?

**Suggested answers:** (1) Base64 can be decoded without any key; (2) the header already traveled over the initial HTTP connection; (3) authorization and visibility policy, typically `403` or `404`; (4) data may already have been persisted, transmitted, or copied before UI masking; (5) inability to isolate or selectively revoke the leaked source—all partners may have to rotate credentials, and permissions were overly shared.

## 14. Checklist when HTTP Basic must be used

- [ ] Call the API only over HTTPS/TLS with verified certificates and hostnames.
- [ ] Never send `Authorization` over plaintext HTTP, cross-origin redirects, or less secure protocols.
- [ ] Gateway, proxy, and backend enforce explicit trust boundaries and protected channels.
- [ ] `Authorization: Basic ...` syntax, realm, and Unicode/charset policies are documented.
- [ ] Return `401` with a standard `WWW-Authenticate` challenge when auth is missing or invalid.
- [ ] Separate authentication from authorization; scope permissions by tenant, resource, and action.
- [ ] Dedicated credentials per application/integration with strong passwords; no shared admin accounts.
- [ ] Store secrets in a secure secret manager; never put them in source code, URLs, shell history, or process args.
- [ ] Have processes for rotation, revocation, leak response, and auditing.
- [ ] Logs, traces, and error responses never contain Basic headers, passwords, or recoverable secrets.
- [ ] Enforce rate limits, brute-force defenses, anomaly monitoring, and consistent error handling.
- [ ] Test Unicode, colons, malformed headers, TLS, proxies, redirects, and CSRF when browsers are involved.
- [ ] Client retries are bounded without infinite wrong-password loops; write operations define idempotency policies.
- [ ] Evaluate whether Basic still fits requirements for user sessions, MFA, permission granularity, and credential lifecycles.

**HTTP Basic is a mechanism for transmitting a user-id/password pair in a header, not a mechanism for protecting passwords by itself.** Base64 formats the data; **properly verified TLS** protects it in transit; and secret management, authorization, safe logging, and credential lifecycles protect the integration end to end. When these conditions cannot be met, adopt a more suitable authentication method rather than merely changing header encoding.

### Standard references

- **RFC 7617 — The 'Basic' HTTP Authentication Scheme**: https://www.rfc-editor.org/rfc/rfc7617
- **RFC 9110 — HTTP Semantics**, sections on HTTP Authentication, `401 Unauthorized`, and `403 Forbidden`: https://www.rfc-editor.org/rfc/rfc9110
- **RFC 8446 — The Transport Layer Security (TLS) Protocol Version 1.3**: https://www.rfc-editor.org/rfc/rfc8446
- **RFC 9457 — Problem Details for HTTP APIs**: https://www.rfc-editor.org/rfc/rfc9457
- **OpenAPI Specification 3.1**, HTTP Basic security scheme: https://spec.openapis.org/oas/v3.1.1.html
- **OWASP — Authentication Cheat Sheet**: https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html
- **OWASP — Transport Layer Security Cheat Sheet**: https://cheatsheetseries.owasp.org/cheatsheets/Transport_Layer_Security_Cheat_Sheet.html
- **OWASP — Secrets Management Cheat Sheet**: https://cheatsheetseries.owasp.org/cheatsheets/Secrets_Management_Cheat_Sheet.html
