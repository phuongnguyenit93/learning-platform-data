# Believing an API Key Is Sufficient for Sensitive Resources

API keys are useful for identifying an application, partner, or integration calling an API. However, a static API key is usually a bearer secret: anyone who obtains the key can use it under the client identity the key represents. The fact that a request carries a valid key only proves the caller possesses that credential; it does not prove who the end user is, which records they have access to, or whether the current action fits business rules.

The anti-pattern occurs when the backend treats a valid API key as the sole condition for reading or modifying sensitive resources. For example, an application sends an X-API-Key header and the backend returns any customer record, invoice, or document as long as the key exists. If the key is embedded in the frontend, committed to a repository, written to logs, or shared across multiple partners, anyone obtaining that key inherits those overly broad permissions.

API keys still have a place in security design. They can identify clients, enforce quotas, distinguish environments, or protect low-sensitivity APIs. For sensitive data, keys must sit inside a defense-in-depth model: authenticating the appropriate principal, enforcing function authorization, checking permissions on individual objects, and applying business rules based on resource state.

## 1. What does an API key actually prove?

An API key is typically a random string issued to a client or integration. The client sends the key in a header, for example:

~~~http
GET /api/documents/8f2a HTTP/1.1
Host: api.example.test
X-API-Key: sk_live_example_secret
~~~

The server looks up the key, verifies the secret, and finds the corresponding credential record. That record may be bound to a client, tenant, environment, quota, scope, or expiration date.

If designed properly, the server can conclude:

- The request is using a credential issued to a specific client/integration.
- The credential has not been revoked or expired.
- The credential belongs to the configured environment/tenant.
- The client may be permitted to call certain functional groups under policies attached to the key.

However, the key by itself does not prove:

- Which end user is holding or triggering the key.
- Whether the end user is logged in or still belongs to the tenant.
- Whether the caller is allowed to read a specific customer, invoice, document, or order.
- Whether the caller is allowed to perform sensitive actions such as export, approve, refund, or delete.
- Whether the request came from the official application or a script that copied the key.
- Whether the credential has been copied to another machine.
- Whether the action aligns with the current state of the resource or workflow.

A key can identify a service account without identifying an end user. If an application needs to act on behalf of a user, there must be a delegation mechanism and permission checks for that user.

### 1.1. Distinguishing client authentication and user authentication

| Identity | Question | Typical credentials |
|---|---|---|
| Application/client | Which app or integration is calling? | API key, OAuth client credentials, mTLS |
| End user | Which person is performing the action? | User access token, session |
| Workload/service | Which service is calling another service? | Workload identity, OAuth client credentials, mTLS |
| Delegated actor | On whose behalf is the service acting? | Delegated access token, token exchange, or equivalent delegation mechanism |

Never replace user identity with a shared frontend or backend API key. If a service receives an app's key while operating on multiple users' data, it must resolve a trusted user/tenant context and check the user's permissions on the resource.

### 1.2. An API key with scopes is still not enough for object authorization

An API key record may be assigned scopes such as documents:read or payments:create. This restricts which functions the client can invoke.

However, having the documents:read scope does not mean the client may read every document in the system. The server must still verify which tenant, project, customer, or case the document belongs to and whether the principal has a valid access relationship.

Think of the layers as:

- Authentication: is the key valid?
- Client authorization: which operations is this client permitted to call?
- User authorization: what permissions does the acting user hold?
- Object authorization: does the user/client have permission on this specific resource?
- Business rules: is the resource in a state allowing this action?

Skipping any layer can introduce BOLA/IDOR or business-logic abuse.

## 2. Why is relying solely on an API key dangerous?

### 2.1. A leaked key means a copied credential

Static API keys can typically be copied and reused until they expire or are revoked. An attacker does not need to compromise a user account if they can extract a key from:

- JavaScript bundles or mobile application packages.
- Git repositories, CI logs, build artifacts, or configuration files.
- Browser local storage, extensions, or developer tools.
- Application, API gateway, reverse proxy, or APM logs.
- URL/query strings, analytics, browser history, or referrers.
- Support tickets, emails, chats, or onboarding docs.
- Developer machines, partner machines, or staging environments.
- A weakly protected integration/subprocessor that was issued a key.

Obfuscation, minification, or variable renaming does not turn a key in client-side code into a secret. Any user controlling the browser/device can observe requests and extract the credential.

### 2.2. A single shared key creates a large blast radius

If multiple users, tenants, or partners share one key, the system struggles to identify who actually made a request. When the key leaks, you cannot easily revoke a single user's access without disrupting every consumer sharing the key.

Shared keys also weaken auditability: logs only show integration A called the API, not whether user X or Y read a record. If the service reads a user ID from the request body without verifying it, attackers can spoof the actor.

### 2.3. Overly broad keys turn minor leaks into major incidents

A key granted permission to read all customers, download all files, and export all transactions has a massive blast radius. Even if the key is exposed briefly, an attacker can exfiltrate significant data before detection.

Endpoint or tenant restrictions help narrow scope, but must be enforced server-side. Never share a single key across staging and production; never use a read-only key for write operations; never grant admin permissions to an integration that only needs one narrow function.

### 2.4. Keys do not carry user context

An API key generally does not reflect current membership, assignment, consent, purpose, or user session state. If a user leaves a tenant while the integration key remains active, the backend may continue granting access to that tenant's data if it fails to check membership.

Similarly, an employee might be permitted to view metadata but not download original files. A generic API key cannot express that permission boundary on its own.

### 2.5. Replay and request spoofing

With a static key sent in a header, anyone obtaining the key can replay requests. HTTPS protects data in transit, but does not prevent key exposure on client endpoints, logs, servers, or observability tools.

If an API uses HMAC request signing, the signature can bind method, path, timestamp, and body digest, yet the system still needs replay protection via nonce/timestamp windows and required state storage. HMAC proves the request was signed with the client's secret; it does not prove the end user is authorized on the object.

## 3. Common variants of the anti-pattern

| Variant | Why it is wrong | Consequence |
|---|---|---|
| Embedding API key in frontend JavaScript | Any visitor can extract the key | Key reused outside the application |
| One key for all users | No distinct actor identity | Cannot revoke or audit per user |
| One key across multiple tenants | Key does not isolate data | Cross-tenant exposure |
| Any valid key allowed on all endpoints | No function authorization | Privilege escalation |
| Read scope grants access to all objects | Missing object authorization | BOLA/IDOR |
| Trusting client-supplied tenant ID | Untrusted context | Tenant spoofing |
| Keys never expire or rotate | Long-lived credentials | Extended exploitation window |
| Putting keys in query strings | Likely to appear in URL logs/history/referrers | Credential leakage |
| Logging raw keys for debugging | Logs become a credential store | Credential compromise |
| Enforcing only at API gateway | Direct upstream paths may exist | Gateway bypass |
| Relying on CORS allowed origin to protect key | CORS does not authenticate callers or hide secrets | Key still extracted and replayed |
| Using API keys instead of MFA or user login | Does not verify the user | Sensitive actions lack appropriate authentication |

## 4. When is an API key an appropriate choice?

API keys are not always wrong. The problem is using them as the sole identity for high-sensitivity resources or granting broad privileges.

API keys can be appropriate for:

- Identifying clients calling a low-sensitivity public API.
- Enforcing rate limits, quotas, billing, or analytics per integration.
- Distinguishing projects/environments.
- An internal service when network boundaries and other identity/authorization layers are already in place.
- Legacy integrations in the process of migrating to OAuth2 or workload identity.

Even in these cases, keys should have narrow scopes, clear quotas, expiry/rotation, revocation capability, and auditing.

Static API keys should not be used as the sole mechanism for:

- Reading customer, financial, health, or legal records.
- Downloading private documents or tenant data.
- Changing roles, permissions, or memberships.
- Approving, refunding, transferring, deleting, or performing financially impactful actions.
- Acting on behalf of end users.
- Accessing admin/control planes or secret management.
- Accessing multiple tenants with one credential lacking object-level policies.

If a key is restricted to a capability for reading one exact object and one action, with a short expiry and revocability, it is functioning as a specialized capability token. Model and manage it as a scoped capability rather than treating it as a generic API key with broad read access to sensitive resources.

## 5. Choosing authentication mechanisms by caller type

### 5.1. Browsers and mobile apps

Do not embed shared secret API keys in JavaScript or mobile binaries. Any secret inside a user-controlled client can be extracted.

For applications with logged-in users:

- Use Authorization Code Flow with PKCE for public clients.
- Obtain short-lived access tokens bound to the user and target audience.
- Request minimal scopes for the needed operations.
- Enforce object-level authorization on every request at the backend.
- Use refresh token rotation and protect sessions per identity provider guidance.
- Never place tokens in URLs or logs.

Mobile apps may use attestation mechanisms or secure storage to reduce risk, but these should not be treated as sole proof that the caller may read arbitrary resources.

### 5.2. Service-to-service

For workloads or backend services, prefer workload-specific identities:

- OAuth2 Client Credentials issuing short-lived access tokens with restricted audience and scopes.
- Mutual TLS for transport-level service authentication.
- Deployment platform workload identities where available.
- Secret managers to provision and rotate credentials.

If an API key must remain for a legacy integration, bind it to a specific service principal, explicit tenant/environment, narrow scopes, quotas, and expiry. Consider mTLS or HMAC signing as supplemental layers depending on the threat model. The receiving service must still check resource and business permissions.

### 5.3. Services acting on behalf of a user

Use delegated user tokens or token exchange aligned with your identity platform. Tokens must carry actor/delegation and audience claims; the service should receive only necessary scopes.

Never use an integration's client credentials and then trust a userId field in the body to make authorization decisions. Client-sent user IDs can be altered. If an API requires an actor ID, obtain it from the verified token or a signed/authenticated delegation context.

### 5.4. Partner APIs

For server-to-server partners, combine:

- Individual partner identities.
- OAuth2 client credentials or equivalent credentials.
- mTLS or request signing when stronger channel/client verification is needed.
- Server-side scope and tenant binding.
- Object-level policies and business constraints.
- Quotas, rate limits, monitoring, and revocation procedures.

A partner key should represent only the registered partner integration. If the partner serves multiple end customers, propagate and verify customer context using controlled delegation or tenant mapping.

## 6. Authorization model for sensitive resources

An access decision should evaluate principal, action, resource, and context.

| Component | Data to verify |
|---|---|
| Principal | Authenticated user, client, service account, or delegated actor |
| Tenant | Tenant from verified identity/server-side membership |
| Action | read metadata, download, update, approve, export, delete |
| Resource | Specific customer, invoice, document, order, or record |
| Relationship | Owner, member, assignee, ACL, parent project |
| Context | Purpose, environment, risk, session, time, approval |
| State | Resource active, not revoked, valid workflow state |
| Decision | Allow/deny and reason code for audit |

### 6.1. Resolve tenant from a trusted source

Do not take a tenant ID from query/body/header and query data directly with it. Tenant must come from a verified token, membership lookup, or server-side client binding.

For example, a service principal might be bound to tenant A in the credential registry. If a request sends tenant B, the backend must ignore it or deny the request rather than switching context to tenant B.

### 6.2. Check permissions on each object

A user with the documents:read scope still needs checks confirming the document belongs to a tenant/project they are permitted to access.

Constrained query example:

~~~sql
SELECT d.*
FROM documents d
JOIN project_members pm ON pm.project_id = d.project_id
WHERE d.id = :documentId
  AND d.tenant_id = :verifiedTenantId
  AND pm.user_id = :authenticatedUserId
  AND pm.can_read_documents = TRUE
  AND d.status = 'AVAILABLE';
~~~

Actual schemas may vary. The key takeaway is that object, tenant, and principal constraints must all participate in the decision. Never retrieve an object globally and rely on the frontend or an optional check to filter data.

### 6.3. Separate functional permissions from data permissions

A principal may be allowed to call GET /documents/{id} only to read metadata. Permissions to download bytes, preview, share, export, and delete should be modeled separately when risks differ.

Similarly, payments:read does not automatically permit refunding. orders:write does not automatically permit approving all orders. Check role/scope, object relationships, and workflow state independently.

## 7. Designing API keys safely when they are still required

If a system must continue supporting API keys, restrict each key to a client-identifying credential with server-configured permissions.

### 7.1. Generate keys with strong entropy

- Use a cryptographic random number generator (CSPRNG).
- Ensure sufficient entropy to resist guessing; avoid timestamps, weak-random UUIDs, or sequential strings.
- Include a prefix to identify environment/key type if helpful, recognizing the prefix is not secret.
- Separate the public key identifier from the secret component for efficient record lookup.
- Display the full secret once upon creation; never allow viewing the raw key again.
- Never encode tenant, role, or permission inside the key string and trust those values without verification.

Illustrative format:

~~~text
ak_live_7F3K9Q.<high-entropy-secret>
~~~

The prefix and identifier only assist lookup/operational handling. Actual permissions must reside in the server-protected credential record.

### 7.2. Key storage and verification

Do not store raw keys in the database unless recoverability is strictly required. Store the public identifier alongside a hash of the secret using an algorithm suitable for high-entropy secrets, with salt/pepper as designed. Upon receiving a key:

1. Validate format and length.
2. Look up the credential record using the public identifier.
3. Compute the hash under current configuration.
4. Perform a suitable constant-time comparison.
5. Check active status, expiry, revocation, environment, and client binding.
6. Load scopes/quotas from the server-side record.
7. Build the authenticated client principal.

For high-entropy keys, specialized fast hashing may fit better than slow password hashing; choose storage based on threat model and internal standards. Do not apply password-style assumptions to low-entropy API keys without evaluating brute-force risk. Protect peppers/master secrets via a secret manager/KMS.

### 7.3. Least privilege and credential records

A credential record should contain at minimum:

| Attribute | Purpose |
|---|---|
| key_id/public_id | Lookup and audit |
| secret_hash | Secret verification |
| client_id | Owning client/integration |
| tenant_id | Tenant bound to the client, if any |
| environment | Development/staging/production |
| scopes/permissions | Permitted functions |
| resource constraints | Restricted resources/projects/accounts |
| rate_limit/quota | Usage thresholds |
| created_at/expires_at | Lifecycle timestamps |
| last_used_at | Activity tracking |
| revoked_at/revocation_reason | Revocation metadata |
| created_by | User or process that issued the key |

Do not let callers submit scopes or tenant to override the record. When permissions change, update the server-side record/policy and ensure caches/replicas sync within an acceptable window.

### 7.4. Separate keys by environment and purpose

Use separate keys for development, staging, and production. Use separate keys for read-only, upload, billing, or distinct integrations if they have different lifecycles and risk profiles.

Never copy production keys into personal config files, test fixtures, or CI logs. CI must fetch credentials from a secret store with minimal permissions and lifetimes.

### 7.5. Expiry, rotation, and revocation

- Set expirations suited to the integration type.
- Maintain a rotation process prior to expiration.
- Support a brief overlap window between old and new keys when simultaneous cutover is impossible.
- Monitor last_used_at and revoke unused keys.
- Support revocation by key, client, or tenant during incidents.
- Invalidate caches/replicas within a defined SLA upon revocation.
- Audit who creates, views at issuance, rotates, or revokes keys.

Never use perpetual keys for systems handling sensitive data. Never leave overlap windows open indefinitely, as that turns rotation into an extra active credential running in parallel.

## 8. Key transport, browsers, and CORS

### 8.1. Use HTTPS and an appropriate header

Transmit keys over TLS and a dedicated header such as X-API-Key if required by contract. Never send keys in query strings, because URLs appear in access logs, proxy logs, browser history, analytics, and referrers.

Never write raw keys in logs, traces, exceptions, or support tickets. Log the key ID/public identifier and authentication outcome instead of the secret.

### 8.2. CORS does not protect API keys

CORS is a browser policy controlling which origins' JavaScript can read responses. It is not a client authentication mechanism and does not prevent curl, scripts, or attackers from using an extracted key.

A key embedded in the frontend can still be extracted even if the server allowlists a single domain. CORS does not prove a request actually originated from legitimate code on that domain.

### 8.3. Do not use API keys like passwords in the browser

If a browser needs to access sensitive data, the user must be authenticated and the backend must enforce user/object authorization. Do not put a key with access to tenant data into a bundle or local storage for all users to share.

Some providers refer to browser-safe keys as **publishable keys** or **public keys**. Such keys must be designed strictly as public identifiers: they only enable a set of public functions, do not unlock private data, do not permit administrative operations, and cannot be used to derive corresponding secret keys. Rate limiting, domain restrictions, or CORS may help curb abuse, but do not turn a public key into a secret. If a credential can read sensitive resources, treat it as a secret and keep it on the backend.

## 9. Spring example: keys only create a client principal

### 9.1. Dangerous approach

~~~java
@GetMapping("/api/documents/{id}")
public Document getDocument(
        @RequestHeader("X-API-Key") String apiKey,
        @PathVariable UUID id) {

    if (!apiKey.equals(configuredKey)) {
        throw new UnauthorizedException();
    }

    return documentRepository.findById(id)
        .orElseThrow(NotFoundException::new);
}
~~~

This snippet has multiple flaws:

- A single shared key represents all callers.
- No client/tenant identity is modeled explicitly.
- No permission check for the document:read action.
- No permission check on the document itself.
- No handling for expiry, revocation, rotation, or audit.
- Compares keys in a manner unsuitable for secrets.
- May return a document belonging to another tenant if the ID is valid.

### 9.2. Authenticating a key into a service principal

The example below illustrates the concept: a filter verifies the key via a credential service and establishes an authenticated principal. This is not a complete implementation for every system; add exception handling, dependency injection, and authority mapping for your actual framework/version.

~~~java
public class ApiKeyAuthenticationFilter extends OncePerRequestFilter {

    private final ApiKeyService apiKeyService;
    private final AuthenticationEntryPoint authenticationEntryPoint;

    public ApiKeyAuthenticationFilter(
            ApiKeyService apiKeyService,
            AuthenticationEntryPoint authenticationEntryPoint) {
        this.apiKeyService = apiKeyService;
        this.authenticationEntryPoint = authenticationEntryPoint;
    }

    @Override
    protected void doFilterInternal(
            HttpServletRequest request,
            HttpServletResponse response,
            FilterChain chain) throws ServletException, IOException {

        String rawKey = request.getHeader("X-API-Key");

        if (rawKey == null || rawKey.isBlank()) {
            chain.doFilter(request, response);
            return;
        }

        try {
            ApiClientPrincipal principal = apiKeyService.authenticate(rawKey);

            var authentication =
                new UsernamePasswordAuthenticationToken(
                    principal,
                    null,
                    principal.authorities()
                );

            SecurityContextHolder.getContext()
                .setAuthentication(authentication);
        } catch (AuthenticationException ex) {
            SecurityContextHolder.clearContext();
            authenticationEntryPoint.commence(request, response, ex);
            return;
        }

        chain.doFilter(request, response);
    }
}
~~~

In practice, inject AuthenticationEntryPoint and position the filter properly in the Spring Security filter chain. apiKeyService.authenticate must reject invalid, expired, revoked, or environment/client-mismatched keys with AuthenticationException. If an endpoint requires a key and none is present, the authorization entry point must return 401; if a key is supplied but invalid, do not silently fall back to anonymous. Only let keyless requests proceed when the endpoint legitimately allows anonymous access or accepts another authentication scheme.

Apply the filter only to routes requiring API keys. If a route supports both bearer tokens and API keys, define clearly whether they are OR alternatives or must both be present; use appropriate request matchers/filter chains or an authentication provider implementing those semantics. Never let an API key filter silently overwrite a user principal already authenticated by a bearer filter.

Never log raw keys or store the key inside principal details. The principal should contain only the key ID, client ID, tenant binding, and required authorities.

### 9.3. Checking scope and object in the service

~~~java
@Service
public class DocumentService {

    @PreAuthorize("hasAuthority('SCOPE_documents:read')")
    public Document read(
            UUID documentId,
            ApiClientPrincipal client,
            CurrentUserPrincipal user) {

        Document document = documentRepository
            .findVisibleTo(documentId, client.tenantId(), user.id())
            .orElseThrow(NotFoundException::new);

        documentAuthorization.requireCanRead(
            client, user, document);

        return document;
    }
}
~~~

This example models both client and user contexts. Not every service requires both; if a workload operates strictly under service identity, policies must scope resources by service principal and tenant binding. When acting on behalf of a user, user identity must be verified via delegation rather than taken from the request body.

findVisibleTo should apply tenant/relationship conditions at the query layer. requireCanRead checks additional policies and must never be replaced by a boolean sent by the frontend.

### 9.4. Do not trust tenant IDs from requests

Do not write:

~~~java
String tenantId = request.getHeader("X-Tenant-Id");
return repository.findByTenantIdAndId(tenantId, documentId);
~~~

unless that header is overwritten and signed/verified by a trusted gateway and the backend only accepts requests from that gateway inside its trust boundary. Normally, tenant context must come from the authenticated principal or server-side binding. A client may send a tenant selector to choose context, but the server must check membership/authorization before using it.

## 10. Combining API keys with OAuth2, mTLS, and request signing

No single scheme fits every integration. Multiple layers can be combined when the threat model calls for it.

| Mechanism | What does it help verify? | Limitations |
|---|---|---|
| API key | Client/integration holds an issued credential | Static bearer secret can be copied/replayed |
| OAuth2 client credentials | Workload client received a token and scopes from the identity provider | Does not prove end user or permission on every object |
| OAuth2 delegated token | Action is bound to user/delegation context | Still requires object/business authorization |
| mTLS | Peer presents a trusted client certificate | Does not decide application data permissions |
| HMAC request signing | Request is signed with client secret, can bind method/path/body | Requires replay protection; does not authenticate end users |
| DPoP or sender-constrained tokens | Token is bound to client key per protocol | Requires end-to-end support and still needs authorization |

### 10.1. HMAC signing

If HMAC must be used, the signature should bind required elements such as HTTP method, canonical path/query, timestamp, nonce, and body digest. The server must canonicalize identically to the client, enforce a timestamp window, and reject reused nonces to mitigate replay.

Do not invent an ad-hoc request signing protocol. Differences in canonicalization, encoding, or proxy rewrites can cause verification failures or bypasses. Use vetted standards/libraries and test negative cases.

### 10.2. mTLS and workload identity

mTLS authenticates the service peer at the transport layer. After verifying the certificate, the gateway or application must map the certificate identity to a workload principal and policy. Do not treat every certificate issued by the same CA as having identical permissions.

### 10.3. OAuth2 tokens do not replace object authorization

Short-lived access tokens with issuer, audience, and scopes reduce the exposure window of compromised credentials and bind identity more clearly. Yet a valid token can still be misused if the service fails to check tenant/object/action. Never assume migrating from API keys to JWTs has solved BOLA.

## 11. Rate limits, quotas, and blast radius

Individual credentials improve rate limiting and auditing, but limits should span multiple dimensions:

- Per key/client to protect the integration.
- Per user if actions represent end users.
- Per tenant so multiple keys do not multiply tenant quotas.
- Per endpoint/action based on cost and sensitivity.
- Global guardrails to protect the service and downstream systems.

If a key leaks, limits scoped by tenant, scope, and object help contain the impact. Alert on anomalies such as keys used from unexpected regions/ASNs, sudden rate spikes, out-of-pattern object access, frequent authorization errors, or first-time calls to sensitive endpoints.

Never use rate limiting as a substitute for authorization. An attacker reading a small amount of data per hour is still performing unauthorized reads. Deny unauthorized requests before processing data, and then enforce appropriate quota/rate policies.

## 12. Auditing and monitoring

Audit logs should capture:

- Key ID/public identifier, client ID, and workload/user principal.
- Verified tenant.
- Action and resource ID.
- Authentication and authorization outcomes.
- Reason code for denials.
- Request ID, timestamp, and connection source per policy.
- Key creation/rotation/revocation and the actor performing it.

Never log raw API keys, Authorization headers, tokens, HMAC signatures, or sensitive request bodies. Never log full URLs if they contain query signatures. Use event metadata and internal identifiers for investigations.

Monitor for indicators:

- Keys used from anomalous IPs/regions.
- Old keys suddenly becoming active after long inactivity.
- An integration experiencing a sudden jump in request volume or downloaded bytes.
- A key probing multiple tenant/resource IDs.
- A key invoking admin/write endpoints outside normal behavior.
- Multiple keys under the same tenant hitting quotas simultaneously.
- Revoked keys still appearing in traffic due to stale caches or replicas.

Alerts need runbooks: identify the key record, revoke, rotate, inspect logs/traces, and assess accessed data.

## 13. Incident response when an API key leaks

1. Identify the affected key ID, client, tenant, environment, and scopes.
2. Revoke the leaked key; if client-level compromise is suspected, revoke all credentials belonging to that client.
3. Issue a new key via a secret manager or secure provisioning process.
4. Review request history, accessed/modified resources, exports, and downstream side effects.
5. Identify the leak source: source control, frontend bundle, logs, CI, support tickets, or partner machines.
6. Scrub the secret from storage and copies according to procedure; do not merely hide it on a dashboard.
7. Verify caches/replicas/gateways enforce the revocation within the committed SLA.
8. Assess personal/financial data exposure and incident notification obligations.
9. Add tests and update processes to prevent recurrence.

If a key entered git history, deleting the current file does not remove the old credential from commit history. Revoke/rotate first, then remediate the repository per appropriate procedures. Never assume a leaked secret went unused merely because no alert fired.

## 14. Security testing for API keys and sensitive resources

Use dummy keys and test data in local/staging environments. Test authentication, authorization, object isolation, lifecycle, and logging.

| Test category | Scenario | Expected result |
|---|---|---|
| Missing key | Omit API key on a protected endpoint | 401 |
| Invalid key | Nonexistent key or wrong secret | 401 |
| Expired key | Expired key | 401 |
| Revoked key | Revoked key | 401 |
| Environment binding | Staging key calling production | Denied |
| Scope | Read-only key calling write/approve | 403 |
| Object boundary | Tenant A key/client accessing tenant B object | 403/404 per policy |
| User delegation | Altering user ID in body/path | Does not alter principal or permissions |
| Shared key | Multiple users behind one client key | Audit still distinguishes actors via user token/delegation; if absent, must not assume user identity |
| Key rotation | Old and new keys during defined overlap | Works only within overlap window |
| Revocation propagation | Revoke and call across all replicas/gateways | Denied within revocation SLA |
| Rate limit | One key exceeds threshold | 429; other keys/tenants not wrongly blocked |
| Query leakage | Sending key in query on unsupported endpoint | Rejected; key absent from logs |
| Browser exposure | Search JS bundles/source maps for keys | No production secrets |
| Logging | Marker key in request | Raw key absent from app/proxy/APM logs |
| Gateway bypass | Call upstream directly in test network | Blocked or enforces equivalent policy |
| HMAC replay | Resend identical nonce/request signature | Replay rejected |
| Audit | Read/deny/rotate/revoke | Event records key ID and actor without secret |
| Cross-operation | Read-only key calling export/delete | Denied |

### 14.1. Testing BOLA even with a valid key

Use two tenants A/B, two client principals, and multiple resources:

- Client A's key requests a document ID belonging to tenant A.
- Client A's key swaps the ID to a document belonging to tenant B.
- User A has read scope but is not a member of the project containing the document.
- Client has metadata read scope but requests content/download.
- Client has read permission but attempts update/delete.
- Tenant membership or ACL is revoked, then the call is retried.
- An export job created by client A includes a tenant B object.

Results must reflect object-level policies. Possessing a valid API key must not alter the outcomes of these checks.

### 14.2. Verifying keys are not leaked

Create a marker test key such as TEST_API_KEY_DO_NOT_LOG_4c82 and send it through relevant request paths. Search for the marker across:

- Application logs.
- Gateway/reverse proxy access logs.
- APM/tracing events.
- Exception messages.
- CI/build outputs.
- Error reporting and support artifacts.

If the marker appears in any sink, treat it as a secret exposure and fix the collection point.

## 15. Migration roadmap away from the anti-pattern

If a system currently relies on a shared API key for sensitive resources, migrate in stages:

1. **Inventory:** list consumers, keys, endpoints, tenants, scopes, and accessed data types.
2. **Classify:** tag endpoints as public, low-risk, sensitive, or high-impact.
3. **Narrow:** scope down existing keys by client, environment, scope, quota, and resource constraints.
4. **Add identity:** introduce user identity or workload identity matching the caller type.
5. **Enforce object policy:** check tenant, owner, membership, ACL, and action in services/repositories.
6. **Migrate consumers:** issue new credentials, support time-bound overlap, and communicate contract changes.
7. **Observe:** track legacy keys, auth errors, usage, and unmigrated consumers.
8. **Revoke:** revoke shared keys after confirming consumer migration.
9. **Verify:** execute negative tests, cross-tenant tests, revocation propagation checks, and log scans.

Never leave legacy keys active indefinitely just because one consumer has not migrated. Assign an owner and deadline to each integration; if an exception is needed, strictly bound its scope and resources.

## 16. Pre-release checklist

- [ ] API keys identify clients/integrations and do not automatically represent end users.
- [ ] Production secrets are never embedded in browser JavaScript, mobile binaries, or public repositories.
- [ ] Credentials include a key ID, high-entropy secret, expiry, rotation, and revocation.
- [ ] Raw keys are never stored, logged, or displayed again after issuance.
- [ ] Keys are bound to client, tenant, and environment server-side.
- [ ] Scopes and quotas come from verified credential records, not from requests.
- [ ] User-delegated actions carry a verified user identity.
- [ ] All sensitive operations enforce function authorization.
- [ ] All private resources enforce object/tenant/relationship authorization.
- [ ] Business state and approvals are checked prior to side effects.
- [ ] CORS is not used as a protection mechanism for API keys.
- [ ] Keys are never passed in URLs/queries and never appear in logs/traces.
- [ ] Gateways and upstreams have no policy-bypass paths.
- [ ] Rate limits exist per key/client, user, tenant, and global guardrails.
- [ ] Audits cover access, denials, key issuance, rotation, and revocation.
- [ ] Tests cover missing/invalid/expired/revoked keys, scopes, BOLA, cross-tenant, replay, logging, and revocation propagation.
- [ ] A migration roadmap and deadline exist to retire shared keys.

An API key is a useful credential for identifying clients and controlling usage, but possessing a key does not mean having permission to read all sensitive resources. Authenticate the proper user or workload, restrict functions by scope, verify tenant and permissions on every object, and enforce business rules before returning data or causing side effects. Keeping API keys in their proper role as client credentials with tightly managed lifecycles lets systems benefit from key simplicity without turning one leaked secret into system-wide access.
