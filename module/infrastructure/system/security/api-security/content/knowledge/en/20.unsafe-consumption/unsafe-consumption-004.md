# Preventing Confused Deputy When Passing Credentials

An API service often needs to call another service on behalf of a user or to complete a business operation. For instance, an application receives a customer request to download an invoice and calls `document-service`; a backend receives a URL to fetch an image from a partner; or a service uses an organization API key to call a payment provider. If a service uses a broadly privileged credential without binding that credential to the requester, action, and target resource, an attacker can trick the service into using its own authority to access data or perform actions the caller is not allowed to perform.

This is a **confused deputy** scenario: a legitimately authorized component is abused as an intermediary to misuse that authority. The risk grows when credentials are forwarded across multiple services, when a service accepts client-controlled URLs/destinations, or when a system uses a shared service account across many users.

In API Security, credential propagation must keep the end user's identity, the identity of the service making the request, the delegation scope, the token audience, and the target resource explicit. Not every credential a service holds may be forwarded; not every authenticated service is permitted to access every object.

After this lesson, the reader will be able to:

- Explain confused deputy and ambient authority in API call flows.
- Distinguish token relay, token exchange, delegated credentials, and service credentials.
- Design credentials with minimal audience, scope, actor, subject, and lifetime.
- Prevent clients from controlling credential selection, downstream targets, or credential destinations.
- Prevent token leaks through redirects, URLs, logs, traces, exceptions, and proxies.
- Test scenarios with a valid calling service where the end user lacks permission on the resource.

## 1. Confused Deputy When Services Propagate Credentials

Consider an application providing an API for customers to view invoices:

```mermaid
flowchart LR
    U[Customer A] --> G[API Gateway]
    G --> O[Order Service]
    O --> D[Document Service]
    D --> S[(Document Store)]
```

`document-service` holds a service credential authorized to read every invoice in the system. `order-service` calls it to fetch Customer A's invoice. If `order-service` only sends `invoiceId` and `document-service` only verifies `order-service`'s token, a caller could swap the ID to Customer B's invoice. Document service properly authenticated the calling service, yet omitted end-user authorization on the invoice.

Another variant occurs when a backend holds a provider API key. The client sends an arbitrary `providerAccount`, `resourceId`, or URL; the backend uses its high-privilege API key to access the corresponding resource and returns the result. Here the client does not possess the API key directly, yet controls how the backend exercises that credential.

### 1.1. Why Is It Called a Deputy?

A deputy is a component granted authority to perform a legitimate task. It becomes a confused deputy when it fails to distinguish between:

- The permissions the service itself needs to operate.
- The permissions the end user has been authorized for.
- The permissions requested by the specific incoming request.
- The resources the credential can access versus the resources the caller is allowed to select.

A service often holds broader technical privileges than a user. If the service exercises those broad privileges without enforcing policy over subject, action, and resource, it becomes a bypass around authorization.

### 1.2. Ambient Authority

Ambient authority is privilege implicitly available in the execution environment that code can unintentionally use—such as an API key stored in an environment variable, a service account permitted to read every bucket, or a credential automatically attached to every outbound HTTP request.

A function accepting a `url` without explicitly accepting credentials or policy can silently use a global credential. Callers do not see which authority is being used, while inner code can access resources beyond the original intent.

Reduce ambient authority by passing dependencies and authority explicitly: separate clients per service, per-workload credentials, narrow-operation interfaces, short-lived tokens, and policy checks before making outbound calls.

## 2. Distinguishing Credential Types and Identities

Multiple identities can coexist in a multi-service request:

| Component | Example | Meaning |
|---|---|---|
| Subject/end user | `user-A` | The end user whom the action serves or affects |
| Actor/calling service | `order-service` | The workload directly sending the downstream request |
| Client application | `web-bff` | The application initiating the access flow |
| Service credential | `order-service`'s token | Proves the workload is authenticated and allowed to call certain APIs |
| Delegated token | Token representing user A to `document-api` | Carries delegated authority for a specific resource server |
| Resource/audience | `document-api` | The API for which the token was issued |
| Object | Invoice `INV-200` | The specific resource requiring an authorization check |

Do not collapse everything into a single `userId` field or one shared token. Service identity proves who is connecting; user identity proves the end principal; delegated authority describes the allowed scope of actions on behalf of that principal.

An access decision can be expressed as:

```text
subject = user-A
actor = order-service
action = invoice:read
audience = document-api
resource = invoice INV-200
context = tenant T-1, request-id R-123

ALLOW when:
  actor is allowed to call document-api for this delegated action
  AND subject has invoice:read permission
  AND invoice INV-200 is within subject's accessible scope
  AND token has matching audience/scope
  AND business state permits reading
```

A valid token does not automatically grant access to every object ID. A scope like `invoice:read` may permit invoking the invoice-reading function, but the service still needs to verify whether user A has permission on the specific invoice.

## 3. Credential Propagation Patterns and When to Use Them

### 3.1. Token Relay: Forwarding the User Access Token

The gateway or BFF forwards the user's access token to downstream services. Downstream verifies the token itself and enforces authorization by subject.

The benefit is preserving end-user identity without trusting a self-asserted upstream user ID header. However, the token must be issued for an audience appropriate for the downstream service. A token scoped exclusively to `order-api` must not be accepted by default at `document-api`.

When relaying:

- Forward the token only to trusted services in the flow that require it.
- Verify issuer, signature, expiration, audience, and scopes at the resource server.
- Never forward tokens to client-supplied URLs or hosts.
- Never blindly forward the entire `Authorization` header across every hop.
- Never log tokens in logs, URLs, trace attributes, or error messages.
- Downstream must still enforce object- and property-level authorization.

Token relay fits when the original token already carries the right audience/scopes and the architecture expects downstream services to evaluate user permissions directly. Otherwise, use token exchange or an appropriate delegation mechanism.

### 3.2. Token Exchange: Exchanging Tokens for Downstream

When the initial access token is not intended for the downstream service or has unsuitable scopes, an authorized service can exchange it for a new token scoped to the target resource server. OAuth 2.0 Token Exchange is defined in RFC 8693.

Logical example:

```text
Inbound token:
  subject = user-A
  audience = order-api
  scope = order:read

Order service requests token for:
  audience = document-api
  scope = invoice:read

Authorization server issues delegated token:
  subject = user-A
  actor/client = order-service (per configured profile)
  audience = document-api
  scope = invoice:read
  expiry = short lifetime
```

The authorization server must control which clients can exchange tokens, which subject tokens are accepted, which audiences/resources can be requested, and which scopes can be granted. Downstream verifies the new token and checks the specific object.

Never mint tokens yourself by copying user claims and signing with a service key. Never escalate scopes during exchange just because the calling service has broader privileges than the user. Token exchange is only safe when the authorization server enforces delegation policy.

### 3.3. Service Credentials: Acting Under Workload Authority

OAuth Client Credentials, workload identity, or mTLS are appropriate when a service acts under its own authority rather than on behalf of a specific end user—such as periodic cleanup jobs or service health checks.

If a user initiates an operation on private data, a bare service credential carries no user authority. In that case, use a delegated token or a verified user context with equivalent policy enforcement. Never send `X-User-Id: user-A` alongside a service token and assume the service is authorized to act on user A's behalf.

Service credentials must be scoped by workload, API, action, environment, and lifetime. Separate credentials across dev, staging, and production; avoid sharing one API key across multiple services or tenants.

### 3.4. Signed Assertions or User Context

Some systems use a service token to authenticate the workload and a separate signed assertion to carry subject/tenant/action. Downstream verifies the assertion signature, issuer, audience, expiration, and binding to the calling service.

If using internal headers such as `X-User-Id`, the gateway must strip any identically named headers sent by external clients before setting trusted headers. Downstream must accept these headers only over authenticated connections and verified service identities, with a strict trust boundary. Unsigned, unbound, non-expiring headers are trivial to spoof.

Do not confuse user context with authorization. An assertion proves the origin of the context; the authorization service must still evaluate subject/action/resource.

## 4. Never Forward Credentials to Client-Controlled Destinations

A critical vulnerability is accepting a URL from a client and attaching backend credentials to the outbound request:

```java
// Unsafe: URL is caller-controlled while backend attaches privileged credentials.
HttpRequest request = HttpRequest.newBuilder(URI.create(requestUrl))
        .header("Authorization", "Bearer " + serviceAccessToken)
        .GET()
        .build();
```

If `requestUrl` points to an attacker-controlled server, the backend can exfiltrate the service token. If the URL points to an internal address, the request can become SSRF and abuse the backend's network access to reach non-public services.

### 4.1. Selecting Destinations from Trusted Configuration

Prefer accepting a registered resource ID or partner identifier instead of an arbitrary URL. The server maps that ID to a configured base URL and matching credential.

Example:

```java
PartnerConfig partner = partnerRegistry.requireEnabled(partnerId);
URI target = partner.baseUri().resolve("/v1/resources/" + validatedResourceId);
Credential credential = credentialProvider.forPartner(partner.id());
partnerClient.fetch(target, credential);
```

`partnerRegistry`, `baseUri`, and credentials must come from authoritative configuration; `partnerId` must be checked to ensure the caller is permitted to use that integration. `validatedResourceId` must be URL-encoded and validated per contract to prevent path traversal or host alteration.

### 4.2. If Accepting a URL Is Unavoidable

If a business feature requires fetching a user-supplied URL, never attach default internal credentials. Use an isolated fetcher with no secrets, restricted network egress, and content validation. If a partner credential must be used, allow only registered hostnames and credentials strictly bound to that partner.

Required controls:

- Allow only required schemes, typically `https`; reject `file:`, `gopher:`, `ftp:`, and unused schemes.
- Parse URLs with a standard library; reject user-info, disallowed ports, and non-allowlisted hostnames.
- Check DNS and all resolved IPv4/IPv6 addresses; block loopback, private, link-local, multicast, reserved, and metadata endpoints.
- Mitigate DNS rebinding by ensuring the validated IP is the exact IP connected to, or use an egress proxy.
- Disable redirects or re-validate every redirect; never send credentials across redirects to other hosts.
- Set timeouts, response size limits, content-type limits, and call limits.
- Block internal network access at the firewall/security group level, not solely in application validation.

### 4.3. Redirects and Credential Forwarding

HTTP clients may automatically follow redirects. Never assume a library always strips `Authorization` when redirecting to a different host; behavior depends on the client and configuration. For requests carrying credentials, disable automatic redirects or verify scheme/host/port at every hop. If the destination changes, determine whether the credential is authorized for the new target.

Never forward sensitive headers like `Authorization`, `Cookie`, `Proxy-Authorization`, or custom API keys across uncontrolled redirects. Also check relative redirects, multi-hop redirects, and redirects pointing back to internal addresses.

## 5. Constraining Credentials by Audience, Scope, and Lifetime

A secure credential should be narrowly scoped:

- **Audience/resource:** tokens should target only the intended API, such as `document-api`, rather than all services.
- **Scope/action:** grant only `invoice:read` when reading invoices is needed; never grant `document:*` or `admin:*` for convenience.
- **Subject/actor:** preserve both the end user and the acting service per the supported token profile.
- **Tenant/resource scope:** restrict tenant or resource scope when supported by the authorization server and API.
- **Expiry:** keep access tokens short-lived; never issue credentials that outlive their need.
- **Sender constraint:** for high-assurance systems, consider mTLS-bound tokens or DPoP to reduce the usability of stolen tokens from other clients.

Scopes usually describe functional capabilities, not full per-object permissions. For instance, `invoice:read` does not mean the user can read every invoice. Downstream must still check owner, tenant, assignment, and state.

Never place tokens in query strings. URLs can be captured in access logs, browser history, proxies, traces, or analytics. Send credentials via `Authorization` headers over TLS and redact them from logs.

## 6. Avoiding Credential Substitution and Confused Deputy via Headers/Body

Never let callers select which credential the server uses. Risky patterns include:

- The client sends `apiKey`, `accessToken`, or `Authorization` inside a JSON body for the backend to use instead.
- The client sends `tenantId`, `accountId`, or `partnerAccount` and the backend picks a high-privilege credential by that value without checking permissions.
- The client sends a secret name or secret reference so the backend loads an arbitrary credential.
- Headers like `X-User-Id`, `X-Role`, or `X-Tenant-Id` are trusted without verifying origin.
- A generic endpoint lets callers specify host, path, method, and headers, and the backend dispatches the request with internal credentials.

Instead, clients should only send allowlisted business identifiers. The server selects credentials based on the authenticated principal and trusted integration config, verifies permission to use the integration, and builds the downstream request from a controlled template.

If the business flow requires users to connect their own accounts, credentials must be bound to the specific user/tenant, stored in a secret/token vault, encrypted at rest, and retrieved only after successful authorization. Never use one tenant's credential to serve another tenant's request.

## 7. Secure Credential Management in Applications

### 7.1. Secret Storage and Access

Never commit API keys, client secrets, private keys, or refresh tokens into repositories, container images, public config files, or logs. Use a secret manager or workload identity to provision credentials. Restrict secret-read permissions by service and environment; applications should fetch only the exact secrets they require.

Never share a single secret across all services. Segregate credentials by:

- Service/workload and environment.
- Partner or resource server.
- Purpose/action.
- Tenant if the integration model requires per-tenant credentials.

### 7.2. Rotation and Revocation

Design rotation before an incident happens: support an overlap window between old and new credentials, update consumers, verify operation, and revoke the old credential. When token/key exposure is detected, revoke or rotate, audit usage logs, determine data scope, and restrict remaining access.

Never store refresh tokens in logs or unprotected queues. When refreshing is needed, use an OAuth client/credential manager with proper lifecycle and concurrency controls so parallel requests do not race and invalidate rotating refresh tokens.

### 7.3. Minimizing Credential Lifetime and Exposure

Fetch credentials just before calling the service that needs them; avoid keeping tokens in global objects or thread-locals longer than necessary. Cache tokens keyed by issuer/audience/scope/client and respect expiration. Never fall back to a broad-scope token when a delegated token cannot be obtained.

If token exchange or the authorization service fails, sensitive operations should fail closed. Never switch to a high-privilege service credential to "keep the request going."

## 8. Secure Flow Example with Spring Boot

Suppose user A calls an endpoint to view an invoice. The gateway authenticates the user; the order service calls the document service using a delegated token issued specifically for `document-api`.

Processing flow:

1. The gateway verifies the user access token and strips client-supplied identity headers.
2. The order service verifies user context and checks permission to read the order.
3. The order service requests a token exchange for audience `document-api` and scope `invoice:read`.
4. The authorization server issues the token only if client, subject, and scope satisfy policy.
5. The document service verifies the token, extracts subject and actor, and queries the invoice within tenant scope.
6. The document service checks whether user A is authorized to read the specific invoice and returns a field-bounded DTO.

Example service layer in the document service:

```java
@Transactional(readOnly = true)
public InvoiceResponse getInvoice(UUID invoiceId,
                                  DelegatedPrincipal principal) {
    Invoice invoice = invoiceRepository
            .findByIdAndTenantId(invoiceId, principal.tenantId())
            .orElseThrow(InvoiceNotFoundException::new);

    authorizationService.requireCanReadInvoice(
            principal.subject(),
            principal.actor(),
            invoice);

    return invoiceMapper.toResponse(invoice);
}
```

`DelegatedPrincipal` is constructed from the verified token, not bound from the request body. `subject` represents user A; `actor` records the order service; tenant is derived from trusted claims/context and matched against the object's data. `requireCanReadInvoice` validates relationships, actions, and business state. Service authentication must still be enforced at the resource server or workload identity layer.

This example does not imply that token exchange itself validates the invoice ID. Token exchange grants delegated authority scope; the document service still decides whether the user has permission on the specific object.

## 9. Controlling HTTP Clients and Proxies

Create dedicated HTTP clients per upstream with explicit base URLs, credential providers, and policies. Avoid a generic client that takes arbitrary URLs and headers from callers.

Principles:

- Attach credentials in a client layer aware of the host/audience, rather than attaching a global interceptor to all outbound requests.
- Forward only allowlisted headers; strip unnecessary cookies and authorization headers.
- Never forward credentials when host, scheme, or port changes.
- Bound redirects, timeouts, response size, connection pools, and concurrent requests.
- Do not let callers control `Host`, `X-Forwarded-*`, proxy settings, or arbitrary DNS resolution.
- Use TLS and verify certificates; use mTLS when mutual workload authentication is needed.
- Distinguish upstream authentication errors from end-user authorization errors; never retry using another broader-privilege credential.

If a service acts as a proxy, strictly define which methods, paths, and headers the proxy endpoint allows. Do not let an endpoint become an "authenticated open proxy" that callers can abuse to reach internal or external resources.

## 10. Logs, Traces, and Error Messages Must Not Leak Credentials

Credentials can leak outside the request body:

- Access logs recording raw `Authorization` headers.
- HTTP clients logging full request/response headers at debug level.
- Trace attributes capturing tokens or query strings containing secrets.
- Exception messages containing URLs with query parameters or authentication details.
- Redirect URLs, error pages, or callbacks echoing credentials back.
- Crash dumps or diagnostic endpoints exposing environment variables.

Configure redaction for `Authorization`, `Cookie`, `Set-Cookie`, API keys, client secrets, and tokens. Log request ID, upstream name, audience, action, and authentication outcome safely instead of raw tokens. If identifying a token in audit logs is needed, use a controlled fingerprint/hash rather than the credential value.

Error messages returned to clients should be generic. Never return upstream response bodies that might contain credentials, stack traces, or system details. Never reflect invalid tokens back to the client for "debugging."

## 11. Testing Confused Deputy Prevention in Credential Propagation

Tests must separate service authentication, delegation, and object authorization. Minimum matrix:

| Calling service | User context | Target/resource | Expected outcome |
|---|---|---|---|
| Invalid service | Authorized user | Document API | Reject service authentication |
| Valid service | Missing user/delegation | Sensitive invoice | Reject if endpoint requires a delegated user |
| Valid service | Authorized user A | User A's invoice | Allow within matching scope/audience |
| Valid service | Unauthorized user A | User B's invoice | Reject even if service credential has broad read privileges |
| Valid service | Wrong-audience token | Document API | Reject token |
| Valid service | Token missing scope | `invoice:read` | Reject |
| Valid service | Client-spoofed `X-User-Id` header | User B's invoice | External header is untrusted; reject |
| Valid service | User A | Client URL pointing to attacker host | Do not send service credential to that host |
| Valid service | User A | Redirect to different host | Do not forward credential to new host |
| Valid service | User A | URL to loopback/private/metadata IP | Block per SSRF/egress policy |
| Valid service | User A | Expired/revoked token | Reject; do not fall back to broad service privilege |
| Valid service | User A | Tenant B resource | Reject without leaking data |

Key tests:

1. Send the same service token while swapping subject/object; verify object authorization still executes.
2. Send a validly signed token with the wrong audience, issuer, expiry, or scope.
3. Attempt a token exchange requesting scopes broader than policy permits.
4. Attempt to use workload A's service credential at an API restricted to workload B.
5. Spoof user/tenant headers in an external request; the gateway must strip them and rebuild trusted context.
6. Use malicious URLs, redirects, DNS changes, and private addresses; verify credentials are not sent out.
7. Verify logs, traces, exceptions, and responses do not contain tokens or secrets.
8. Verify token caches are keyed by audience/scope/client and do not serve expired tokens.
9. Verify downstream rejects requests when token exchange or the policy service is unavailable.
10. Verify audits record subject, actor, action, and resource without recording credentials.

The core test is: **a calling service with a valid credential where the end user lacks permission on the object must be rejected, and privileged credentials must never be used to bypass that decision.**

## 12. Monitoring and Incident Response

Monitor these signals:

- A service credential used from an unusual workload, network, or time.
- A service account accessing multiple unrelated tenants or objects.
- Spikes in token exchanges, unusual audience/scope requests, or repeated rejections.
- Downstream frequently receiving requests with a service token but missing subject/delegation context.
- HTTP clients sending credentials to non-allowlisted hosts or encountering unusual redirects.
- Rising `401`/`403` rates at a specific hop in the call chain.
- Credentials appearing in logs/traces or flagged by secret scanning.

Audits should record subject, actor service, client, audience, scope/action, resource ID, tenant, request ID, and allow/deny decision. Never record raw tokens or secrets. When credential exposure is suspected, revoke/rotate, identify accessed services and resources, inspect the audit trail, disable any abused proxy path, and add regression tests.

## 13. Implementation Checklist

- [ ] Subject/end user, actor service, client application, and resource server are clearly distinguished.
- [ ] Every credential has an explicit owner, purpose, audience, scope, and lifecycle.
- [ ] Token relay, token exchange, or service credential is chosen to match the action type.
- [ ] Broad-privilege service credentials are not used in place of delegated user context.
- [ ] Tokens/assertions are verified for issuer, signature, audience, expiry, and scope.
- [ ] The resource-owning service checks permissions on object, tenant, relationship, and state.
- [ ] Clients cannot arbitrarily select credentials or secret references.
- [ ] `Authorization`/cookies are not forwarded across untrusted hosts or redirects.
- [ ] Client-controlled URLs never receive privileged credentials; SSRF and egress are restricted.
- [ ] HTTP clients enforce host allowlists, timeouts, response limits, and redirect policies.
- [ ] Secrets are stored in a secret manager with least-privilege access and rotation/revocation processes.
- [ ] Logs, traces, exceptions, and responses redact credentials.
- [ ] Tests cover valid service + unauthorized user, wrong audience/scope, spoofed context, and redirects.
- [ ] Sensitive operations fail closed when delegation or policy cannot be verified.

## Conclusion

Preventing confused deputy attacks during credential propagation requires services to know whose authority they are exercising, on whose behalf, toward which API, and on which resource. Separate service identity from end-user identity, use token relay or token exchange with strict audience/scope, scope credentials per workload, and never attach secrets to client-controlled destinations. The resource-owning service must still enforce per-object authorization; a valid credential merely enables communication and never replaces business authorization.
