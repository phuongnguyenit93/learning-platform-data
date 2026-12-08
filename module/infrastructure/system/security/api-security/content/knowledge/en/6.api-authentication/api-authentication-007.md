# Do Not Treat API Keys as Sufficient for Sensitive Resources

An API key is a simple way to identify the application or integration calling an API. However, an API key is usually a static secret string: anyone who obtains the key can send requests using the identity of the application bound to that key. A key does not independently prove who the end user is, what permissions that user has on a specific record, or whether the operation fits the business context.

Therefore, API keys can be useful for public APIs, quotas, distinguishing partners, or certain low-risk automated tasks. For personal data, financial data, internal information, write/delete operations, administration, or multi-tenant resources, presenting a valid API key should not be treated as sufficient to grant access. Select an authentication mechanism matching the client type and resource sensitivity, then enforce functional permissions, per-object permissions, and business conditions on the server.

## 1. What Does an API Key Actually Prove?

An API key is typically a random value issued by an API provider to an application, partner, or project. The client sends the key in a request so the server can look up the key record, identify the application, and apply the policy associated with that key.

Example:

```http
GET /v1/catalog/products HTTP/1.1
Host: api.example.test
X-API-Key: <api-key>
Accept: application/json
```

The server can look up the key to know the request came from integration `partner-catalog-01`, confirm the key is active, and apply quotas. Yet that result only shows the request possesses a secret issued to this integration. It does not independently answer:

- Which user is operating the partner application?
- Did that user log in, and by what method were they authenticated?
- Which specific profiles, invoices, or transactions is that user permitted to read?
- Does that user belong to the tenant owning the requested data?
- Does the operation require MFA, transaction confirmation, or additional approval?

### 1.1. API Keys Are Bearer Credentials

Most API keys follow the *bearer secret* model: whichever party holds the key value can present it to be recognized as the registered client. If the key is copied from logs, source code, a browser, or a build machine, an attacker can replay requests from another machine.

A sufficiently long, randomly generated key makes guessing difficult, but high entropy only reduces brute-force risk. It does not prevent a stolen key from being used validly under the protocol. HTTPS protects keys in transit between TLS endpoints, but it does not prevent keys from leaking at client endpoints, logs, proxies, malware-infected devices, or code repositories.

### 1.2. Distinguishing API Keys from Other Identity Types

| Mechanism | Typically Represents | Additional Checks Needed |
|---|---|---|
| API key | Application, project, or integration | Application permissions, quota, key status, and API scope |
| User password | Logged-in user | MFA, account status, session, and business permissions |
| Session cookie | User's login session | Session signature/state, CSRF, expiration, and object permissions |
| OAuth 2.0 access token | Client or user granted access | Issuer, audience, expiry, scope, subject, and resource authorization |
| OpenID Connect ID token | User authentication result for client | Issuer, audience, nonce, and intended purpose; never use instead of access token for APIs |
| mTLS client certificate | Workload/client holding matching private key | Workload identity, certificate status, and granted permissions |
| Request signature/HMAC | Party possessing signing key | Signature verification, timestamp, nonce, body, and replay protection |

Mechanisms can be combined. For instance, a partner may use mTLS to prove workload identity, OAuth 2.0 to convey client permissions, and a delegated access token to access the API. Do not assume that stacking multiple authentication headers automatically produces stronger security; each mechanism must have a clear purpose, trust boundary, and validation rule.

## 2. Why Are API Keys Insufficient for Sensitive Resources?

### 2.1. Exposed Keys Can Be Replayed

If an API key is a static secret not bound to a device or private key, an attacker can copy the key and call the API from elsewhere. IP allowlisting may mitigate certain scenarios but is not reliable proof of identity: IPs can be shared via NAT, change across networks, or an allowlisted host itself may be compromised.

### 2.2. Cannot Distinguish End Users

A mobile app or web frontend may be installed by thousands of users. If all installations embed the same API key, the server sees only a single client key. The server cannot easily tell whether a request came from user A or user B unless the application has a separate user authentication mechanism.

This weakens authorization, auditing, and revocation. When one user leaves an organization, you cannot revoke only that user's access by rotating a key shared across the entire application.

### 2.3. Difficult to Limit Permissions by User and Object

API keys usually bind to an integration rather than individual accounts, profiles, or records. If an endpoint only checks the key and queries by a client-supplied `accountId`, callers can try other people's IDs. This is Broken Object Level Authorization (BOLA/IDOR).

A valid key does not equal permission to read every order, document, or tenant. The server must obtain the principal from an appropriate authentication mechanism and verify the relationship between the principal and the data object at every endpoint.

### 2.4. Key Permissions Tend to Grow Overly Broad

To avoid disrupting integrations, operations teams may issue a long-lived key with broad read/write/admin privileges. When that key leaks, the blast radius expands accordingly. If multiple applications or environments share the key, pinpointing the request source and revoking a single client becomes very difficult.

### 2.5. Lacks Authentication Context and Fraud Prevention

An API key alone does not indicate whether a user recently completed MFA, whether the device is trustworthy, whether a transaction was confirmed by the user, or whether account takeover signals exist. For fund transfers, payout changes, bulk data exports, or permission updates, systems may require step-up authentication and contextual risk evaluation.

## 3. Classify Resources Before Selecting an Authentication Mechanism

Not every endpoint needs the same authentication level. Classify data and operations based on the impact if a credential is compromised.

| Level | Example Resources / Operations | Typically Appropriate Design Direction |
|---|---|---|
| Public | Public product catalogs, API documentation, non-sensitive data | May not require authentication; API key used only for quotas/client identification if needed |
| Restricted | Partner data, integration status, operational info without sensitive personal data | Explicit client identity, separate keys, narrow scopes, quotas, and monitoring |
| Sensitive | Personal profiles, private orders, invoices, customer data, internal reports | Appropriate user or workload authentication, short-lived access tokens, function and object/tenant authorization |
| Highly sensitive / high impact | Payments, money transfers, beneficiary updates, administration, bulk exports, privilege grants | Strong authentication, step-up/MFA or transaction confirmation, separation of duties, fraud controls, and audit |

Classification must reflect real impact and applicable regulations. A read endpoint can be just as sensitive as a write endpoint if it returns personal information or trade secrets. A public endpoint may still need quotas to prevent resource abuse, though quotas are not authorization.

### Endpoint Classification Examples

| Endpoint | Data / Operation | Should It Rely Solely on an API Key? |
|---|---|---|
| `GET /catalog/products` | Public catalog | Key may be used for quota/identification; do not treat key as private data access |
| `GET /partners/{id}/status` | Partner integration status | Partner's dedicated key may be part of auth; still verify exact partner ID and scope |
| `GET /users/{id}/profile` | Personal profile | No; requires user identity and profile permission checks |
| `GET /accounts/{id}/transactions` | Financial transactions | No; requires user/workload authentication and account/tenant authorization |
| `POST /payments` | Create payment | No; requires business permissions, transaction limits, and risk-based confirmation |
| `PATCH /admin/users/{id}/roles` | Modify roles | No; requires strong admin auth, function/object controls, and auditing |

## 4. Choosing an Authentication Mechanism Matching Client Type

### 4.1. Users Accessing via Web or Mobile

For applications with end users, use an OAuth 2.0/OpenID Connect login flow suited to the client type. Public web or mobile apps typically use Authorization Code Flow with PKCE. Users authenticate at the authorization server; the client receives tokens per the registered flow; the API receives access tokens to evaluate permissions.

Requirements to enforce:

- Use Authorization Code + PKCE for public clients; never embed a static `client_secret` in JavaScript or mobile binaries.
- Verify issuer, audience, expiration, signature, or token status according to token type.
- Access tokens must carry only necessary scopes, target the exact resource server, and use appropriate lifetimes.
- Refresh tokens must be protected, rotated, and revoked upon reuse detection or when the user logs out/revokes consent.
- If the app uses session cookies, protect cookies with `Secure`, `HttpOnly`, appropriate `SameSite`, and CSRF defenses.
- For sensitive operations, require step-up authentication or transaction confirmation per policy.

Never put your system's API keys into frontend JavaScript or mobile apps expecting them to remain secret. Code running on user devices can be inspected, extracted, and modified. If calling a third-party service requires a secret, place the secret on an organization-controlled backend and have the frontend call that backend under an authenticated user session.

### 4.2. Service-to-Service or Partner Servers

For workloads or partner backends, authentication should bind to the workload/client identity. Options include:

- OAuth 2.0 Client Credentials to obtain a service-scoped access token with narrow scopes and audience.
- mTLS for mutual authentication between workloads and API gateways/services.
- `private_key_jwt` or client assertion mechanisms so clients prove private-key possession when requesting tokens.
- Platform-issued workload identity or short-lived credentials instead of long-lived static secrets.
- HMAC request signing for specific integration protocols, provided canonicalization and replay protections are explicit.

In service-to-service calls, an end user is not always present. Even so, the server must know which workload is calling, what permissions the token/key holds, which data belongs to that tenant/partner, and whether the operation complies with policy. If a service acts on behalf of a user, carry or forward user delegation context under a trusted design; never infer user permissions solely from the service's client identity.

### 4.3. Combining API Keys with Other Mechanisms

API keys remain useful as a supplementary identification layer. For example:

- An API key identifies the partner for quota enforcement, while an OAuth access token defines client/user permissions.
- An API key selects integration configuration, while mTLS authenticates the connecting workload.
- An API key serves telemetry or traffic classification, while data authorization relies on a separate principal.

When combining mechanisms, the server must explicitly define what each proof is used for. Never allow an API key to grant broader permissions than the token or override an authenticated principal. If two credentials conflict, reject the request and log the event; never pick the higher-privileged identity.

## 5. Limiting How API Keys Are Used

When API keys are used, design them as credentials with clear lifecycles and scopes.

### 5.1. Dedicated Provisioning and Least Privilege

- Generate keys with a cryptographic random number generator and sufficient entropy; avoid strings derived from company names, sequential IDs, or timestamps.
- Issue separate keys per partner, application, environment, and purpose. Never share production keys with staging or across unrelated integrations.
- Attach owner, client ID, purpose, scopes, creation date, expiration date, status, and accountable contact to every key.
- Grant only necessary endpoints, actions, and quotas. A key meant solely for reading catalogs must never modify data or access admin APIs.
- Separate read, write, and administrative permissions; restrict by tenant, resource group, or source IP/network when appropriate for the deployment model.

### 5.2. Storage and Transmission

- Send keys only over HTTPS in a designated header such as `X-API-Key`; never place them in query strings, paths, or URL fragments.
- Never embed secret keys in frontends, source maps, mobile apps, public config files, images, or repositories.
- Store keys in a secret manager; grant read permissions only to the intended workload and avoid printing keys to terminals/logs.
- On the server, store a hash/HMAC of the key rather than the plaintext value when authentication design allows; use a non-secret prefix/ID for record lookup.
- Redact keys in application logs, gateways, tracing, APMs, crash reports, and analytics systems.

Do not treat a custom header as encryption. `X-API-Key` is merely a header name; the secret still requires TLS and secret management processes.

### 5.3. Expiration, Rotation, and Revocation

Keys should have expiration dates or review cycles. Rotation typically involves issuing a new key, updating the client, verifying requests have switched to the new key, and revoking the old key. If an overlap period is required, set a strict end time and notify ahead of expiration.

Systems must be able to revoke individual keys without disabling all partners. When a key leaks, treat it as compromised: revoke or disable it, hunt for anomalous requests, check downstream secrets accessible via the key, and rotate dependent credentials if needed.

### 5.4. Abuse Limits

Enforce quotas, rate limits, concurrency limits, request size limits, timeouts, and cost caps per client/key. Monitor traffic spikes, unfamiliar endpoints, unusual IPs/ASNs, off-hours activity, and high error rates. These controls reduce blast radius when a key is abused, though they do not replace authentication or authorization.

## 6. Independent Authorization Checks Beyond the API Key

A request to a sensitive resource must pass distinct validation layers:

1. **Transport/client authentication:** TLS connection, mTLS if needed, and workload/client identity verification.
2. **Principal authentication:** verify access token/session or appropriate user/workload identity mechanism.
3. **Functional authorization:** does the principal hold permission for actions like `invoice:read`, `payment:create`, or `user:role:update`?
4. **Object authorization:** does the principal have rights over the exact invoice, account, payment, user, or tenant requested?
5. **Business conditions:** do account state, limits, timing, approvals, step-up authentication, and fraud rules permit the operation?
6. **Resource limits and auditing:** does the request stay within quotas/rate limits, and is the event safely logged?

Never trust client-supplied `userId`, `tenantId`, roles, or owners in body/query parameters. Derive the principal from a trusted authentication mechanism and match against server-side data. Every endpoint that reads, updates, deletes, or exports data requires object-level permission checks.

### BOLA Example When Checking Only an API Key

Suppose a partner is issued an API key to call a customer profile lookup API. The endpoint looks like:

```http
GET /api/customers/C-1001/profile HTTP/1.1
X-API-Key: <partner-api-key>
```

If the server only checks that the key is valid and returns the profile by customer ID, anyone holding the key can replace `C-1001` with another customer's ID. The API key identifies the partner integration, not that the partner is authorized to access every profile.

The server must verify that the customer belongs to the dataset the partner is authorized to access. If the request acts on behalf of a specific user, authenticate that user and verify their permissions too. Pseudocode example:

```java
public CustomerProfile getProfile(
        UUID customerId,
        AuthenticatedPrincipal principal) {

    Customer customer = customerRepository
            .findByIdAndTenantId(customerId, principal.tenantId())
            .orElseThrow(NotFoundException::new);

    authorizationService.requirePermission(
            principal, "customer:read", customer);

    return CustomerProfile.from(customer);
}
```

`AuthenticatedPrincipal` must be constructed from a verified token/session or workload identity. If a partner integration has access to an authorized customer list, policy must check that list/relationship; never take an arbitrary `tenantId` from the request to construct an access scope.

### Payment Endpoint Example

A partner API key may identify which payment gateway is allowed to send requests, but it is not enough to authorize arbitrary transactions. Before creating a payment, the server must verify:

- Client/workload matches the partner and key/token is valid.
- Initiating user or system holds permissions on the related order/account.
- Amount, currency, beneficiary, and order state match server-side data.
- Transaction has not already been processed; idempotency keys are managed safely to avoid duplicate creation.
- Limits, risk policies, approvals, and step-up authentication are satisfied.
- Event is audited without recording card details or sensitive credentials.

## 7. Authentication Model Example in Spring Security

For sensitive user-facing APIs, a common implementation configures a resource server to verify access tokens, followed by service-layer authorization for object permissions.

Skeleton configuration example:

```java
@Bean
SecurityFilterChain apiSecurity(HttpSecurity http) throws Exception {
    return http
            .authorizeHttpRequests(auth -> auth
                    .requestMatchers("/api/public/**").permitAll()
                    .requestMatchers(HttpMethod.GET, "/api/accounts/**")
                        .hasAuthority("SCOPE_account:read")
                    .requestMatchers(HttpMethod.POST, "/api/payments/**")
                        .hasAuthority("SCOPE_payment:create")
                    .anyRequest().authenticated())
            .oauth2ResourceServer(oauth -> oauth.jwt())
            .build();
}
```

This snippet illustrates JWT authentication and route-level scope checks. It does not yet check permissions on individual accounts/payments; that must happen in service/domain policies. Production configurations also require issuer/audience validation, client-appropriate CSRF rules, strict CORS origins, error handling, and operational controls.

If identifying a partner via API key is needed, place key lookup in a separate filter with narrow permissions that builds a clearly identified client/workload principal. Never automatically assign `ROLE_ADMIN` or skip authorization merely because a key exists. Sensitive endpoints must still require matching principals and scopes; operations acting on behalf of users must have corresponding user delegation mechanisms.

## 8. Detecting and Responding to API Key Exposure

When a key appears in repositories, logs, tickets, source maps, or unauthorized places, treat it as compromised even before suspicious requests appear.

1. **Determine scope:** which client owns the key, which environment, which permissions, and which endpoints/downstream data it can reach.
2. **Revoke or disable:** block the exposed key; if service continuity is needed, issue a new key to the exact client and set a revocation deadline for the old key.
3. **Investigate:** search requests by key ID/client ID, IP, user agent, timestamps, endpoints, record volumes, and anomalous business modifications.
4. **Assess data impact:** determine whether data was read, modified, deleted, or exported; inspect downstream systems bridged by the key.
5. **Rotate dependencies:** rotate downstream secrets if the key granted access to them or could have been exposed alongside them.
6. **Recover and monitor:** verify the client switched to the new key, the old key is rejected, quotas and policies apply, and alerts are enabled.
7. **Fix root cause:** remove secrets from leak sources, add secret scanning/redaction, trim permissions, and update provisioning workflows.

Removing a key from current files neither invalidates the key nor erases copies in Git history, forks, build artifacts, or logs. You must revoke/rotate the key at the authentication source and audit all copies that may have been accessed.

### Data to Monitor

- Key/client ID, status, scopes, and owner; never log key values.
- Traffic by client, endpoint, tenant, timestamp, and authorization outcome.
- Unusual IPs/ASNs, user agents, network locations, or devices per privacy policy.
- `401`/`403` rates, invalid key attempts, sudden request spikes, and sequential multi-object access.
- Sensitive operations such as data exports, transaction creation, beneficiary edits, new key issuance, or permission changes.
- Key creation, rotation, revocation, and scope-change events.

Investigation logs must avoid containing raw API keys, access tokens, cookies, passwords, or unnecessary sensitive data. Restrict log read access and protect logs against unauthorized alteration or deletion.

## 9. Security Testing

Testing must prove API keys grant only their designed scope and cannot substitute for user identity or object permissions.

| Test Group | Scenario | Expected Result |
|---|---|---|
| Missing/invalid key | Omit key, send random key, or malformed key | Client authentication rejected; no sensitive data returned |
| Expired/revoked key | Use expired or disabled key | Request rejected |
| Wrong environment | Use staging key on production | Rejected |
| Wrong scope | Catalog-read key calls write or admin endpoint | Rejected |
| Cross-tenant access | Partner A's key requests Partner B's data | Cannot access Partner B's data |
| Missing user identity | Only API key sent to endpoint requiring logged-in user | Rejected or requires user authentication flow |
| BOLA/IDOR | Replace object ID in URL/body with someone else's ID | Cannot read/modify out-of-scope objects |
| Frontend keys | Inspect bundles, source maps, binaries, and logs | No production secrets embedded in clients |
| Replay | Replay signed requests or requests with copied credentials | Blocked per expiry/nonce/idempotency/design policy |
| Rate limit | Call beyond quota/rate using a key | Limit enforced and monitoring event emitted |
| Rotation | Client switches to new key, then tries old key | New key works, old key rejected after revocation |
| Audit | Perform sensitive action with valid principal | Sufficient trace logs without raw secrets |

Test end-to-end across API gateways, reverse proxies, and services. A key rejected by the application may still be logged verbatim by the gateway; an endpoint with matching scopes can still harbor BOLA bugs in the service layer.

## 10. Pre-Release Design Checklist

- [ ] Classified data sensitivity and operation impact.
- [ ] Identified which application/workload an API key represents and its purpose.
- [ ] Single API keys are not used for personal profiles, financial data, administration, or high-impact operations.
- [ ] User-facing clients use proper user authentication; service-to-service calls have distinct workload identities.
- [ ] Access tokens have appropriate issuer, audience, lifetime, and scopes; refresh tokens are protected and revocable.
- [ ] API keys are separated per client/environment with narrow scopes, clear owners, and rotate/revoke workflows.
- [ ] Keys are absent from frontends, mobile binaries, URLs, source code, logs, or public artifacts.
- [ ] Authorization checks both functional permissions and object/tenant permissions server-side.
- [ ] Sensitive endpoints check state, limits, and step-up/approvals where required by business logic.
- [ ] Rate limits, quotas, timeouts, request size limits, and anomaly alerts are in place.
- [ ] Tests cover invalid/expired/revoked keys, wrong scopes, cross-tenant access, BOLA, replay, and rotation.
- [ ] Logs/audits store no raw keys/tokens and provide sufficient detail for incident investigation.

API keys are a simple and helpful client identification tool when properly scoped to their intended purpose. For sensitive resources, access decisions must rely on verified user or workload identities, functional permissions, relationships with data objects, and business conditions. When keys act only as one component of an authentication model, restricting permissions, lifetimes, revocation capabilities, and monitoring minimizes damage if a secret leaks.
