# Client Credentials flow

## Learning objectives

In the **OAuth2 flows** chapter of the token security module, the **Client Credentials flow** is an OAuth 2.0 flow that allows an application/service registered and authenticated with the **Authorization Server (AS)** to obtain an **access token based on the client's own permissions**, rather than on behalf of a signed-in user. This flow is especially important in backend systems, batch jobs, microservices, and automated tasks.

After this lesson, you will be able to:

1. Explain the conditions for using **`grant_type=client_credentials`** and distinguish a **client/service principal** from an **end-user**.
2. Accurately describe the roles of **Client**, **Authorization Server**, and **Resource Server**, as well as requesting tokens at the **token endpoint**.
3. Understand **client authentication**, `client_id`, `client_secret_basic`, `private_key_jwt`, and mTLS; distinguish client authentication from the granted permission scope.
4. Design **scopes**, **resource indicators**, and **audiences** per API, avoiding using a single service token as global authority.
5. Implement illustrative access token acquisition/caching in Java/Spring Security, handling expiration, errors, and credential rotation.
6. Identify **confused deputy** flaws, cross-tenant privilege escalation, mistaking a service token for a delegated user token, and bearer token theft/replay risks.

## 1. What is the Client Credentials flow?

**Client Credentials** is an **authorization grant** in OAuth 2.0, defined in **RFC 6749, Section 4.4**. The client uses its own credentials to request an access token from the AS. Per the OAuth 2.0 specification, this grant **must only be used by confidential clients**—applications capable of properly protecting their credentials in their deployment environment.

Real-world examples:

- **Billing Worker** runs hourly, fetching system-authorized invoices for reconciliation.
- **Orders Service** calls the Billing API to check payment status for an authorized internal workflow.
- **Report Export Job** calls the Reports API using permissions of an organization-approved service account.
- **Monitoring Agent** reads a diagnostics endpoint protected by an access token scoped exclusively for monitoring.

In these scenarios, machines operate when **no end-user is sitting at a browser**. The AS does not need to redirect a user to a login page and consent screen for **every token request**.

### What this flow does NOT mean

| Statement | True or false? | Explanation |
|---|---|---|
| "The client uses the application's own identity to request a token." | **True**. | The AS authenticates the client and evaluates the application/service's allowed permissions. |
| "There is no browser redirect step in this grant." | **True**. | The primary exchange is a direct request from the client to the token endpoint. |
| "No user needs to log in every time the worker requests a token." | **True**. | It is not a delegated end-user grant. |
| "The token automatically holds the permissions of all users." | **False**. | Service permissions do not automatically become user permissions. |
| "Having `client_id` is enough to authenticate a confidential client." | **False**. | `client_id` is an identifier, not a secret. |
| "Client Credentials requires the access token to be a JWT." | **False**. | The AS may issue a JWT access token or an opaque token. |
| "Once a token is issued, every Resource Server trusting the same AS must accept it." | **False**. | Each RS checks its own audience, scope, and policy. |
| "This grant always includes a refresh token." | **False**. | RFC 6749 states that a refresh token **SHOULD NOT** be included in a Client Credentials response. |

> **Core takeaway:** The Client Credentials flow is **authorization for an application/service** under AS policy, not a way to bypass authorization checks or "log in on behalf of a user."

## 2. Who does what in this transaction?

### Roles

| OAuth role | In the reconciliation example | Responsibility |
|---|---|---|
| **Client** | `billing-worker` | Authenticates itself to the AS, requests scope/resource, holds the token, and calls the API. |
| **Authorization Server** | `https://auth.example.test` | Authenticates the client, validates grant/policy, and decides token issuance, audience, scope, and lifetime. |
| **Resource Server** | `billing-api` | Receives the access token, verifies the token, and enforces service and data permissions. |
| **Resource Owner** | The organization or principal that pre-arranged appropriate permissions | Authorizing the client to use this grant must be established beforehand via policy/governance, not per-request user consent. |

Per RFC 6749, Client Credentials is appropriate when the Client accesses resources **under its own control**, or resources of another Resource Owner for which access was **previously arranged** with the AS. In enterprise systems, this is typically represented through **client registration**, service accounts, admin approval, and per-tenant policies.

### Overall flow

~~~mermaid
sequenceDiagram
    participant Worker as Billing Worker (confidential client)
    participant AS as Authorization Server
    participant API as Billing API (Resource Server)
    Worker->>AS: POST /token: client authentication + grant_type=client_credentials + scope
    AS->>AS: Authenticate client, check grant, scope, resource, and policy
    alt Client not eligible
        AS-->>Worker: OAuth error, no token issued
    else Permitted
        AS-->>Worker: Access token, token_type, expires_in, scope if needed
        Worker->>API: GET /invoices + access token
        API->>API: Verify token, audience, scope, principal, tenant, and data permissions
        API-->>Worker: Permitted data or denial
    end
~~~

**Points to remember:** This flow has **no authorization code**, **no PKCE redirect**, **no user login/session**, and no user OIDC ID token by default. Nevertheless, the AS must still make a **policy-based authorization decision**, and the RS still enforces data permissions.

## 3. Prerequisites before the Client requests a token

A client cannot simply send `grant_type=client_credentials` to any AS and receive a token. A **registration and trust contract** must exist.

### Example client registration

~~~yaml
# Illustrative metadata, NOT a standard format of any specific AS vendor.
client_id: billing-worker
client_type: confidential
allowed_grants:
  - client_credentials
client_authentication:
  method: private_key_jwt
allowed_resources:
  - billing-api
allowed_scopes:
  - billing:read
token_policy:
  access_token_ttl_seconds: 600
  sender_constrained_required: false
tenant_policy:
  allowed_tenants:
    - tenant-a
~~~

Key details:

1. **`client_id`:** application identifier, **not a secret**; tells the AS which client is making the request.
2. **Client authentication method:** how the client proves its identity—such as a secret, private-key assertion, or TLS client certificate.
3. **`allowed_grants`:** the AS must permit the client to use `client_credentials`; merely having a client registration does not enable every grant.
4. **Allowed resource/audience:** Billing Worker might only be allowed to request tokens for the Billing API.
5. **Maximum scopes:** the service should only request operations required for its job, e.g. `billing:read`.
6. **Tenant/business permissions:** the client may access only resources of the pre-arranged organization/tenant.
7. **Token lifetime and constraints:** the AS decides TTL and whether bearer or sender-constrained tokens are required based on risk.

Do not assume an illustrative YAML file alone secures the system. Permissions must be **enforced at the AS and RS**, and keys/secrets must be managed outside public data.

### Confidential client does not mean "safe just because it runs internally"

A backend/service can protect credentials **only when properly operated**: secret manager, restricted host permissions, TLS, rotation, log configuration, and access control over who can use the keys.

Conversely, **a browser SPA or user-distributed mobile app cannot protect a shared client secret as a true secret**. Never use Client Credentials directly from the frontend to skip user login; that breaks the grant model and exposes service privileges.

## 4. Detailed token issuance steps

Suppose Billing Worker wants to read invoices via `billing-api`.

### Step 1 — Client prepares the request

The client specifies:

~~~text
Token endpoint:  https://auth.example.test/token
Client ID:       billing-worker
Grant type:      client_credentials
Target API:      billing-api
Requested scope: billing:read
~~~

If the AS supports **Resource Indicators (RFC 8707)**, the client can add `resource` describing the target resource URI:

~~~text
resource=https://api.example.test/billing
~~~

Not all ASes support `resource`. When an AS does not, audience binding must be **explicitly configured between the AS and RS** via client registration or a supported mechanism; never arbitrarily infer audience from scope names.

### Step 2 — Client authenticates to the AS

The client sends a request to the **token endpoint over HTTPS** using its registered authentication method. For `client_secret_basic`, the Authorization header carries HTTP Basic credentials shown with a placeholder:

~~~http
POST /token HTTP/1.1
Host: auth.example.test
Authorization: Basic <BASE64_STANDARD_ENCODED_CLIENT_CREDENTIALS>
Content-Type: application/x-www-form-urlencoded
Accept: application/json

grant_type=client_credentials&scope=billing%3Aread
~~~

**Technical note:** HTTP Basic uses **standard Base64**, not Base64URL. The angle-bracketed value is only a placeholder, not a real credential. When constructing HTTP Basic per RFC 6749 `2.3.1`, `client_id` and `client_secret` are form-encoded before joining as username/password; **avoid assembling the header manually** and use an appropriate OAuth/HTTP library.

Example request with the `resource` parameter when supported by the AS:

~~~http
POST /token HTTP/1.1
Host: auth.example.test
Authorization: Basic <BASE64_STANDARD_ENCODED_CLIENT_CREDENTIALS>
Content-Type: application/x-www-form-urlencoded

grant_type=client_credentials&scope=billing%3Aread&resource=https%3A%2F%2Fapi.example.test%2Fbilling
~~~

**Never** place `client_secret` in URL query strings, source code, tickets, logs, or analytics. RFC 6749 requires clients **not to transmit client ID/client secret using more than one authentication method in the same request**; configure one explicit method per client.

### Step 3 — AS verifies and evaluates policy

The AS must check at minimum:

- **Client authentication:** secret/assertion/certificate matches registration and has not been revoked.
- **Permitted grant:** is `client_credentials` included in registered grant types?
- **Audience/resource:** which APIs is Billing Worker allowed to request tokens for?
- **Permitted scope:** is `billing:read` actually within the client's and target resource's allowed set?
- **Tenant/service identity:** is the client permitted to access the requested tenant according to a trusted source?
- **Operational policy:** token lifetime, proof-of-possession, service account status, and operation risk.

Never copy every `scope`/`aud` straight from the request into a JWT. **The client requests permissions; the AS decides what is actually granted.**

### Step 4 — AS returns the access token

Illustrative successful response:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{
  "access_token": "<OPAQUE_ACCESS_TOKEN_PLACEHOLDER>",
  "token_type": "Bearer",
  "expires_in": 600,
  "scope": "billing:read"
}
~~~

`access_token` may be an **opaque string** or a JWT depending on the AS. `expires_in` is the lifetime reported in **seconds**. `token_type=Bearer` means the token is presented using the bearer scheme; when the AS issues a DPoP-bound token under its profile, the token type and usage differ.

In OAuth 2.0, if the granted scope **differs** from the requested scope, the `scope` field in the token response must reflect that difference per spec; when identical, the response **may omit** `scope`. The client must know its actual effective scope from the response/contract rather than assuming all requested scopes were granted.

**RFC 6749 `4.4.3`: a refresh token SHOULD NOT be included in a Client Credentials response.** Typically, when the access token approaches expiration, the client uses its **client credentials** to request a new token rather than holding a long-lived refresh token. If an AS has a specialized profile that behaves otherwise, verify that exact policy rather than assuming it.

### Step 5 — Client calls the Resource Server

~~~http
GET /invoices HTTP/1.1
Host: api.example.test
Authorization: Bearer <ACCESS_TOKEN_FOR_BILLING>
Accept: application/json
~~~

The Resource Server verifies the token per its configured model and then enforces **scopes and policies on actual invoices**. Holding an AS-issued token does **not** mean the client can read every invoice.

## 5. Whose identity does an application-issued token carry?

In a user-delegated grant, tokens typically relate to both a **user and a client**. In Client Credentials, there is no end-user delegating authority per call; the token typically describes a **service/client principal** per AS rules.

### Illustrative JWT access token

~~~json
{
  "iss": "https://auth.example.test",
  "sub": "billing-worker",
  "client_id": "billing-worker",
  "aud": "billing-api",
  "scope": "billing:read",
  "iat": 1893456000,
  "nbf": 1893456000,
  "exp": 1893456600,
  "jti": "sample-access-token-id"
}
~~~

**This is a mock payload, not a signed JWT.** The example uses identical values for `sub` and `client_id` following a service-principal AS model. **Not every token format/provider represents claims this way**; the RS must rely on a trusted profile. In **RFC 9068 JWT Profile for OAuth 2.0 Access Tokens**, for Client Credentials grants, `sub` may identify the client application per the profile and must not be automatically interpreted as a user ID.

### Claims to distinguish

| Field | In the example | How to understand it accurately |
|---|---|---|
| **`iss`** | `https://auth.example.test` | The issuer must match an issuer trusted by the RS. |
| **`sub`** | `billing-worker` | Service/client principal per contract, **not a user by default**. |
| **`client_id`** | `billing-worker` | Client associated with the token by the AS; an **identifier**, not a password. |
| **`aud`** | `billing-api` | Which RS is allowed to accept the token. |
| **`scope`** | `billing:read` | Which actions the client may request on the API. |
| **`exp`, `nbf`, `iat`** | NumericDate | Validity/issuance timestamps in Unix seconds. |
| **`jti`** | Illustrative token ID | Can aid tracking/revocation if managed by the system; does not prevent replay on its own. |

For an **opaque token**, the RS can obtain trusted metadata via **token introspection (RFC 7662)**:

~~~json
{
  "active": true,
  "client_id": "billing-worker",
  "sub": "billing-worker",
  "aud": "billing-api",
  "scope": "billing:read",
  "exp": 1893456600
}
~~~

`active=true` only indicates status; the RS must still check **audience, scope, service identity, and data permissions**. If introspection lacks metadata required by the RS contract, **do not accept it by default**.

### Never use an ID token to call APIs

An **OIDC ID token** is intended for the **Relying Party/Client** to verify user authentication results under OIDC. Client Credentials is not a user login flow and normally **does not issue a user ID token**. Never "borrow" an ID token from another flow to act as a service access token, or send a refresh token to the Billing API.

## 6. Scopes and audience must restrict service privileges

### Why `scope` is not global permission

Suppose a system has:

| Resource Server | Audience | Related scope | Meaning in the example |
|---|---|---|---|
| Billing API | `billing-api` | `billing:read` | Read invoices the service is authorized to see. |
| Billing API | `billing-api` | `payments:refund` | Request refunds under dedicated policy. |
| Orders API | `orders-api` | `orders:read` | Read authorized orders. |
| Reports API | `reports-api` | `reports:export` | Export approved reports. |

Billing Worker's access token with `aud=billing-api` and `scope=billing:read`:

- **Must not** be used at the Orders API even if both APIs trust the same issuer.
- **Must not** call refund endpoints simply because it can read invoices.
- **Must not** read invoices belonging to another tenant unless policy allows it.
- **Is not** automatically valid at another API that happens to have a similarly named `read` scope.

RFC 8707 `resource` allows the client to specify the target resource when supported by the AS. **`resource` does not have to equal the `aud` string verbatim**; for instance, the AS may map `https://api.example.test/billing` to `billing-api`.

### Request separate tokens per API

Across multiple RSes, a risk-reducing practice is to request access tokens with **the exact audience and scope of the API being called**, avoiding multi-audience tokens unless there is a clear architectural reason. A multi-audience token can be valid when intentionally issued by the AS and accepted by each RS under policy, but it widens where a leaked token can be used.

Never give a reconciliation-only worker a token with `scope=payments:refund reports:export admin` "for convenience"; that amplifies damage if the credential/token is compromised.

## 7. What policy must the Authorization Server enforce?

Successful client authentication is **insufficient** for the AS to issue just any token. Client authentication answers **"which application is asking?"**, whereas authorization policy answers **"what is this application permitted to do and where?"**.

### Illustrative policy evaluation

~~~text
authenticated_client = billing-worker
grant_type           = client_credentials
requested_resource   = billing-api
requested_scopes     = {billing:read, payments:refund}

client_allowed       = {billing:read}
resource_supported   = {billing:read, payments:refund}
tenant_policy        = {billing:read}
service_entitlement  = {billing:read}

=> May grant billing:read if policy permits partial grant;
   or reject the entire request per AS policy.
=> NEVER automatically grant payments:refund.
~~~

Intersecting permission sets is only a **visualization**. Real policy also evaluates client status, tenant, data classification, time constraints, organizational approvals, credential type, and assurance level.

### AS-side pseudocode

~~~text
issueClientCredentialsToken(request):
    client = authenticateConfidentialClient(request)
    if not client:
        deny invalid_client

    if "client_credentials" not in client.allowedGrants:
        deny unauthorized_client

    requestedResource = parseResourceIndicatorIfSupported(request)
    resource = resolveTrustedAudience(requestedResource, client)
    if resource not allowedFor client:
        deny invalid_target_or_policy_error

    requestedScopes = parseScope(request.scope)
    decision = issuePolicy.evaluate(
        client, resource, requestedScopes, tenantEntitlement, risk
    )
    if decision.deny or decision.grantedScopes empty:
        deny accordingToOAuthProfile

    return newAccessToken(
        issuer=configuredIssuer,
        principal=servicePrincipalFor(client),
        clientId=client.id,
        audience=configuredAudience(resource),
        scope=decision.grantedScopes,
        expiresIn=decision.accessTokenTtl,
        senderBinding=decision.bindingIfRequired
    )
~~~

This is **educational pseudocode, not a full OAuth implementation**. The name `invalid_target` comes from Resource Indicators when the AS applies RFC 8707; implementations must choose error codes matching the supported spec/profile.

The AS must never mint an over-privileged token merely because the client sent `scope=admin` in the form. When policy/entitlement sources cannot be verified, the safe rule is **never grant default permissions**.

## 8. How does the Resource Server verify the access token?

The Billing API should accept only access tokens with the **right issuer, audience, token type, status, and granted scopes**.

~~~mermaid
flowchart TD
    A["Billing Worker sends access token"] --> B{"Valid format and accepted token type?"}
    B -- No --> E1["401 / Reject token"]
    B -- Yes --> C{"Verify trusted issuer and integrity/status?"}
    C -- No --> E1
    C -- Yes --> D{"aud includes billing-api, exp/nbf valid, access token?"}
    D -- No --> E1
    D -- Yes --> S{"Sender proof valid if required?"}
    S -- No --> E1
    S -- Yes --> F{"scope sufficient for action?"}
    F -- No --> E2["403 / Insufficient permissions"]
    F -- Yes --> G{"Service allowed on tenant, invoice, and status?"}
    G -- No --> E2
    G -- Yes --> OK["Execute action within limits"]
~~~

### JWT access tokens

The RS uses a trusted JOSE/JWT library to:

1. Trust only configured **issuers**; use the right JWKS/keys and allowed algorithms, and verify signature/MAC.
2. Check **`aud`** matches the API identifier, never using substring matching.
3. Check `exp`, `nbf`, and profile requirements; never accept an OIDC ID token simply because its signature is valid.
4. Check token status/revocation/type and proof-of-possession if required by policy.
5. Only then extract `client_id`, `sub`, `scope`, and tenant metadata from AS/RS-approved sources for authorization.

**Base64URL-decoding a JWT is not signature verification.** Never construct service authorities from unverified claims.

### Opaque access tokens

The RS uses **introspection** or an authenticated status lookup source. Authenticate the channel and responder, then verify `active`, audience, scope, principal, and mandatory metadata. Introspection caches can delay revocation visibility; cache TTL must align with risk.

### Object-level authorization is still required

Example verified token:

~~~text
client_id = billing-worker
aud       = billing-api
scope     = billing:read
allowed_tenant = tenant-a  (only when verified by policy)
~~~

Meanwhile, an invoice:

~~~text
invoice_id = inv-999
tenant_id  = tenant-b
status     = CONFIDENTIAL
~~~

The Billing API **must deny** access when the service lacks explicit cross-tenant rights. Having `billing:read` does not grant access to every invoice; a valid `client_id` does not bypass tenant, owner, and data sensitivity checks.

## 9. Java/Spring Security: calling the token endpoint and API safely

With Spring Security, a **confidential service** can use **OAuth2 Client** supporting `client_credentials` rather than hand-crafting JSON, encoding Basic headers, and managing tokens manually.

### Illustrative client registration configuration

~~~yaml
spring:
  security:
    oauth2:
      client:
        registration:
          billing-service:
            provider: company-auth
            client-id: billing-worker
            client-secret: "<INJECT_FROM_SECRET_MANAGER>"
            client-authentication-method: client_secret_basic
            authorization-grant-type: client_credentials
            scope:
              - billing:read
        provider:
          company-auth:
            token-uri: https://auth.example.test/token
~~~

**Configuration security:** `<INJECT_FROM_SECRET_MANAGER>` is only a placeholder. Never commit real client secrets into source control; use controlled secret manager/credential injection. The example uses `client_secret_basic` for clarity, not to imply it is always better than private-key JWT or mTLS.

RFC 8707 `resource` is **not guaranteed to be sent automatically** by the configuration above alone. If the AS requires a resource indicator or profile-specific parameter, configure **Spring/provider-supported token request customization** rather than assuming the token automatically gets the right audience.

### AuthorizedClientManager for userless backends

For batch jobs or backend services, `AuthorizedClientServiceOAuth2AuthorizedClientManager` is appropriate to manage authorized clients **without depending on an HTTP servlet request**.

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.oauth2.client.OAuth2AuthorizedClientManager;
import org.springframework.security.oauth2.client.OAuth2AuthorizedClientService;
import org.springframework.security.oauth2.client.AuthorizedClientServiceOAuth2AuthorizedClientManager;
import org.springframework.security.oauth2.client.registration.ClientRegistrationRepository;
import org.springframework.security.oauth2.client.OAuth2AuthorizedClientProvider;
import org.springframework.security.oauth2.client.OAuth2AuthorizedClientProviderBuilder;

@Configuration
class ServiceOAuthClientConfig {

    @Bean
    OAuth2AuthorizedClientManager serviceAuthorizedClientManager(
            ClientRegistrationRepository registrations,
            OAuth2AuthorizedClientService authorizedClients) {

        OAuth2AuthorizedClientProvider provider =
                OAuth2AuthorizedClientProviderBuilder.builder()
                        .clientCredentials()
                        .build();

        AuthorizedClientServiceOAuth2AuthorizedClientManager manager =
                new AuthorizedClientServiceOAuth2AuthorizedClientManager(
                        registrations, authorizedClients);
        manager.setAuthorizedClientProvider(provider);
        return manager;
    }
}
~~~

The manager can **reuse an unexpired access token and acquire a new one when needed** according to Spring Security's authorized-client management. Token storage, clock skew handling, store security, concurrency, and caching strategy must fit the deployment environment.

### Service client calling the Billing API

~~~java
import org.springframework.http.HttpHeaders;
import org.springframework.security.oauth2.client.OAuth2AuthorizeRequest;
import org.springframework.security.oauth2.client.OAuth2AuthorizedClient;
import org.springframework.security.oauth2.client.OAuth2AuthorizedClientManager;
import org.springframework.stereotype.Service;
import org.springframework.web.client.RestClient;

@Service
class BillingApiCaller {
    private final OAuth2AuthorizedClientManager authorizedClientManager;
    private final RestClient http = RestClient.create();

    BillingApiCaller(OAuth2AuthorizedClientManager authorizedClientManager) {
        this.authorizedClientManager = authorizedClientManager;
    }

    String readInvoices() {
        OAuth2AuthorizeRequest request = OAuth2AuthorizeRequest
                .withClientRegistrationId("billing-service")
                .principal("billing-worker-service")
                .build();

        OAuth2AuthorizedClient client = authorizedClientManager.authorize(request);
        if (client == null || client.getAccessToken() == null) {
            throw new IllegalStateException("Unable to obtain service access token");
        }

        String tokenValue = client.getAccessToken().getTokenValue();
        return http.get()
                .uri("https://api.example.test/invoices")
                .headers(headers -> headers.setBearerAuth(tokenValue))
                .retrieve()
                .body(String.class);
    }
}
~~~

This example uses modern Spring APIs; it is **not a complete standalone runnable application** without adding appropriate Spring Boot dependencies and configuration. The string `principal("billing-worker-service")` here is an **identifier key for authorized-client management**—it **does not turn the grant into a user token** and cannot set the `sub` claim at the AS.

In real deployments, ensure:

- Configure HTTP client timeouts, TLS, bounded retries, and handling for 401/403 from the API.
- Never log `tokenValue`; never pass it to the UI/browser.
- Verify the issued token has the **right audience**, scope, and token type; the example assumes the AS returns a **Bearer token**.
- If the AS mandates DPoP or certificate-bound tokens, replace the Bearer header approach and configure sender proof/TLS per profile; **do not use this bearer example verbatim**.
- Avoid sending the same token to multiple APIs just because they share an OAuth client registration.

### Resource Server with Spring Security

The Billing API can enforce method security after middleware has verified the access token:

~~~java
import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.stereotype.Service;

@Service
class InvoiceReadService {

    @PreAuthorize("hasAuthority('SCOPE_billing:read')")
    public InvoiceDto readInvoice(String invoiceId) {
        // Must verify service principal, tenant, and specific invoice
        // at policy/service/repository layers before returning data.
        return loadAuthorizedInvoice(invoiceId);
    }
}
~~~

With the common default JWT converter, Spring Security maps OAuth scopes to authorities prefixed with `SCOPE_`. **`hasRole("billing:read")` is not equivalent** to `hasAuthority("SCOPE_billing:read")`. A dedicated **audience validator for the Billing API** must be configured and verified; configuring `issuer-uri` alone must not be assumed to enforce exact audience.

## 10. Caching, expiration, and acquiring new access tokens

Client Credentials does not require a round-trip to the AS **for every single API call** if an already-issued access token remains valid and policy permits reuse.

### Typical lifecycle

~~~mermaid
flowchart TD
    A["Need to call Billing API"] --> B{"Cached access token for exact audience/scope/key?"}
    B -- No --> C["Authenticate client and request token from AS"]
    B -- Yes --> D{"Sufficient remaining lifetime for request?"}
    D -- No --> C
    D -- Yes --> E["Use metadata-verified token"]
    C --> F{"Did AS issue a valid token?"}
    F -- No --> X["Handle error safely; never use stale expired token"]
    F -- Yes --> G["Store token in properly scoped protected cache"]
    G --> E
    E --> H["Call API over TLS with matching token"]
    H --> I{"Result"}
    I -- 401 --> J["Evaluate token, revocation, config, and bounded retry"]
    I -- 403 --> K["Insufficient permission/policy; do not auto-request broader scope"]
    I -- 2xx --> L["Complete processing"]
~~~

### Never cache solely by `client_id`

If the same client can request tokens for multiple RSes/scopes, the token cache must distinguish **audience/resource, scope, token type/binding, and other constraints**. A cache keyed solely on `billing-worker` might accidentally return an `aud=orders-api` token when the worker needs Billing.

Conceptual cache key example:

~~~text
cache_key = (
    configured_issuer,
    client_registration_id,
    resource_or_audience,
    granted_scope_set,
    sender_key_or_certificate_binding_if_any
)
~~~

Not every library uses this exact structure; understand the **actual caching behavior** of your library. If tokens are issued strictly per fixed registration, the library may isolate sufficiently by registration/principal; when scaling to multiple audiences, verify configuration prevents token substitution.

### Refresh slightly early

`expires_in=600` does not mean waiting until second 600 before requesting a new token. Avoid races between **client-side check time** and **RS verification time**. Libraries typically support an expiration clock-skew buffer or equivalent mechanism.

### Avoiding token request storms

When 100 worker threads simultaneously notice a token nearing expiration, they must not stampede the AS with identical credential requests:

- Use cache/thread coordination and single-flight deduplication where needed.
- Apply reasonable backoff for 429/503 or transient AS errors.
- Bound retries and apply appropriate timeouts/circuit breakers.
- Never fall back to an expired token, another issuer, a broader scope, or bypass authorization to keep things running.

### 401 is different from 403

A **401 from the RS** may indicate an expired or revoked token, wrong issuer/audience, or proof failure. The client may evaluate and request a fresh token **with bounded retries** if appropriate; infinite retries cannot fix a wrong audience.

A **403** usually indicates a valid token lacking required scope/permission or lacking access to the resource. Never attempt requesting an `admin` token or automatically escalating scopes just to "fix" a 403.

## 11. Protecting client credentials and access tokens

### Two distinct credentials

1. **Client credential** (secret/private key/certificate): used to authenticate the client to the AS.
2. **Access token**: issued by the AS for the client to present to the RS for a specific duration and permission scope.

Leaking a client secret/key can let an attacker **continuously mint fresh access tokens** within the client's privileges—far worse than leaking a single short-lived access token. Manage both lifecycles separately.

| Asset | Risk | Appropriate controls |
|---|---|---|
| **Client secret** | Leaked via source code, CI/CD, config, logs. | Secret manager, least privilege, rotation, restrict secret read/display. |
| **Private key (`private_key_jwt`)** | Key exported or used without authorization. | Keystore/HSM where appropriate, signing access control, key rotation, and assertion verification. |
| **mTLS certificate/key** | Cert/key exposure, misconfigured TLS/proxy. | Key protection, TLS verification, cert rotation, clear trust boundaries. |
| **Access token** | Copied from logs/traces/caches. | TLS, no-store logs, short TTL, narrow audience/scope, revocation, sender proof if needed. |
| **Token cache** | Audience mix-up, leaked via memory dump or backup. | Context-scoped cache keys, memory/store protection, bounded retention, purge on revocation. |

### HTTPS is mandatory for credentials

Never send client secrets, client assertions, or access tokens over insecure HTTP. Validate TLS certificates of both the AS and RS; never disable certificate verification when hitting environment errors.

If a reverse proxy or service mesh terminates TLS, inspect the **entire path** of credentials and forwarded headers. Do not let backends trust authentication metadata that an Internet caller could spoof.

### Never use Bearer tokens when theft risk is unassessed

An unexpired Bearer access token can be replayed by anyone holding a copy. Having the AS authenticate the client at issuance **does not prove that a subsequent RS caller is still that client**.

For sensitive workloads, the AS/RS can support **sender-constrained access tokens**:

- **DPoP (RFC 9449):** the client signs a per-request proof with a private key; the token is bound to JWK thumbprint `cnf.jkt`. The RS verifies the proof, `htm`, `htu`, `iat`, `jti`, `ath`, and nonce when required.
- **mTLS certificate-bound tokens (RFC 8705):** the AS binds the token to the client certificate thumbprint `cnf["x5t#S256"]`; the RS verifies that the actual TLS connection certificate matches.

**mTLS client authentication at the AS does not automatically make tokens certificate-bound when calling the RS.** Binding must occur at token issuance **and** be enforced at the recipient. Sender constraints reduce risk when an attacker steals only the token, though they cannot automatically stop an attacker who controls the private key or host running the service.

## 12. Multi-tenant and confused deputy risks

**Confused deputy** occurs when a high-privilege service performs an action on behalf of a caller lacking permission for that action, because the service fails to validate the caller–resource–permission relationship.

### Scenario to avoid

~~~text
Billing Worker holds service token:
  aud   = billing-api
  scope = billing:read
  service is allowed for tenant-a

A caller in tenant-b sends:
  GET /billing-proxy?tenant=tenant-a&invoice=inv-001

If Billing Proxy uses its service authority to read inv-001
and immediately returns data to the tenant-b caller:
  => data leak via confused deputy.
~~~

Even when both the service token and TLS are valid, an intermediary endpoint **must verify caller permissions** and the caller's relationship to the tenant/invoice before exercising service privileges for the request.

### Three models to distinguish

| Business case | What the token should represent | Security condition |
|---|---|---|
| **Internal job acting on its own** | Service principal with appropriate scope/tenant. | AS/RS verify service and object permissions. |
| **User-invoked service accessing user data** | Delegated user token or AS-supported on-behalf-of/token exchange, **or** the service validates both caller and data before using a service token. | Never rely solely on service privileges to bypass user authorization. |
| **Service A calls Service B for an internal operation** | Token for B's audience with A's authorized service permissions. | Never forward `aud=A` tokens to B; verify B's audience/scope/policy. |

**Token Exchange (RFC 8693)** can issue a downstream token with the right audience, scope, and subject/actor context when supported by the AS. **That is a separate grant/transaction**, not manually editing `sub` or `aud` claims on a Client Credentials token.

### Tenant headers in requests are not proof of authorization

An `X-Tenant-Id` header or `tenant_id=tenant-a` query parameter is **caller-manipulable input**. If used to select data, the RS must verify whether that tenant is **bound to the service principal and active permissions**.

A service having `billing:read` in tenant A is not inherently allowed to read tenant B. A service legitimately granted cross-tenant authority by the organization requires explicit policy, scoping, and auditing—never a global `SYSTEM_ADMIN` role by default.

## 13. Java: data authorization policy after token verification

The snippet below illustrates **business authorization only**. `VerifiedServiceAccess` must be constructed by middleware after the RS verifies issuer, signature/introspection, audience, expiration, token type, and sender proof when needed.

~~~java
import java.util.Objects;
import java.util.Set;

record VerifiedServiceAccess(
    String clientId,
    Set<String> audiences,
    Set<String> grantedScopes,
    Set<String> entitledTenants,
    boolean active
) {}

record Invoice(String id, String tenantId, boolean confidential) {}

final class BillingAuthorizationPolicy {
    static boolean canRead(
            VerifiedServiceAccess token,
            Invoice invoice) {
        if (token == null || invoice == null || !token.active()) {
            return false;
        }
        if (!Objects.equals("billing-worker", token.clientId())) {
            return false;
        }
        if (token.audiences() == null
                || !token.audiences().contains("billing-api")) {
            return false;
        }
        if (token.grantedScopes() == null
                || !token.grantedScopes().contains("billing:read")) {
            return false;
        }
        if (invoice.tenantId() == null
                || token.entitledTenants() == null
                || !token.entitledTenants().contains(invoice.tenantId())) {
            return false;
        }
        // Confidential invoices require a different permission in this example policy.
        return !invoice.confidential();
    }
}
~~~

The `!invoice.confidential()` check is only an **example policy**; real systems may use dedicated permissions or data classification evaluation. **`entitledTenants` must come from a trusted source and remain policy-compliant**, never populated from caller-supplied headers.

### Why must data still be checked at the RS?

An AS-issued access token can carry scopes and a client ID, but **the AS does not necessarily know which tenant a newly created invoice belongs to or its current state**. Those attributes are governed by the Billing API or trusted data systems. The RS must verify them at request time, especially when permissions or record states change.

## 14. Protocol errors and how to respond

### Errors at the Authorization Server

| Case | Common OAuth error code | Handling |
|---|---|---|
| Invalid client secret/assertion | `invalid_client` | Do not fall back to anonymous/bearer; inspect credentials/rotation. |
| Client not permitted for this grant | `unauthorized_client` | Fix registration/policy via governance; do not switch grants arbitrarily. |
| `grant_type` unsupported by AS | `unsupported_grant_type` | Check AS capabilities/profile. |
| Requested scope invalid or disallowed | `invalid_scope` | Do not escalate scopes indiscriminately; align permission contracts. |
| Resource indicator invalid or disallowed | `invalid_target` when using RFC 8707 | Verify registered resources/audiences. |
| AS temporarily unavailable or rate-limited | May be HTTP 429/5xx per implementation | Retry with bounded backoff; never use invalid tokens. |

Example error response:

~~~http
HTTP/1.1 400 Bad Request
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{
  "error": "invalid_scope",
  "error_description": "Requested scope is not permitted for this client"
}
~~~

`invalid_client` has specific HTTP status/header rules depending on the client authentication method per RFC 6749; do not hardcode every token endpoint error as HTTP 400. **Never return client secrets, private keys, access tokens, or sensitive policy details in `error_description`.**

### Errors at the Resource Server

| Case | Typical HTTP status | Notes |
|---|---|---|
| Missing token, wrong issuer/signature, expired, revoked, or wrong audience | **401 Unauthorized** | May include `WWW-Authenticate: Bearer` and `invalid_token` as appropriate. |
| Valid token lacking required scope/action | **403 Forbidden** | May return `insufficient_scope` per RFC 6750. |
| Valid token and sufficient scope, but unauthorized on invoice/tenant | **403** or **404** | May return 404 to avoid disclosing resource existence. |
| Unable to verify token due to AS/JWKS/introspection failure | **Do not authorize** | May return an appropriate temporary error; never fail-open. |

~~~http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer realm="billing", error="insufficient_scope", scope="billing:read"
~~~

A client receiving **403** must not try Client Credentials using a different, higher-privilege client ID. Permission changes require valid approval/policy, not retry tactics.

## 15. Audit, operations, and incident response

### What should be in audit logs

- **Verified client identity:** client ID, registration/policy version.
- **Token issuer/audience** and grant type, from trusted metadata.
- **Action/Resource Server/tenant** plus allow/deny decision.
- **Reason code:** wrong audience, missing scope, unauthorized client, resource out of tenant, revoked token.
- **Timestamp and correlation ID** per logging policy, without over-exposing sensitive identifiers.

Never write **raw client secrets, access tokens, private keys, refresh tokens, `Authorization` headers**, or session cookies into logs, traces, exceptions, or support tickets.

### When a secret is compromised

1. Identify affected clients/secrets and disable or **rotate credentials** per procedure.
2. Inspect associated tokens/grants and assess the scope of unauthorized use.
3. Revoke access tokens or shorten TTLs/apply state checks within AS/RS capabilities; **unexpired JWTs may still be accepted if RSes only check signatures and timestamps**.
4. Review behavioral logs, tenants, accessed data, and all systems using the old credential.
5. Update secret stores/CI/CD, secret read permissions, alerts, and credential rotation plans.

### Never use user credentials as a shortcut

Never store a user's password so a worker can log in every hour to acquire tokens; Client Credentials solves a **pre-authorized machine-to-machine** need. If the business workflow truly requires acting with user permissions, use an appropriate **delegation** model rather than turning a service principal into a fake user.

## 16. Common misconceptions

| Misconception | Why is it wrong? | Correct understanding |
|---|---|---|
| "Client Credentials is a browserless user login." | There is no user delegation in this grant. | It is app/service authorization. |
| "`client_id` is a secret, so sending `client_id` alone suffices." | Client ID is a public identifier. | Confidential clients must authenticate via registered method. |
| "An SPA can use Client Credentials if the secret is minified." | Browser code can be inspected/extracted. | Never distribute service credentials to public frontends. |
| "Successful client authentication grants every scope." | Client auth differs from authorization policy. | AS checks resource/scope/tenant/entitlements. |
| "A service token has `sub`, so `sub` is a user ID." | Service principals can be token subjects. | Interpret per grant and token profile. |
| "Having `billing:read` allows reading every invoice." | Scopes do not replace object authorization. | RS checks tenant/owner/classification. |
| "A refresh token must be issued with Client Credentials." | RFC 6749 specifies SHOULD NOT. | Typically request a new access token via client credentials. |
| "Access tokens must always be JWTs." | OAuth does not mandate JWT format. | Support JWT or opaque per AS/RS. |
| "A client secret proves the holder of a bearer token at the API." | Client auth happens only at the AS during token issuance. | Use sender proof if holder binding is required. |
| "A Billing token can be forwarded to Orders since they share an AS." | Wrong audience. | Acquire a token scoped and targeted for each API. |
| "Since a service can call Billing, it may return data to any caller." | Confused deputy / cross-tenant leakage. | Verify caller and data permissions before delegating. |
| "If a token is unexpired, permissions haven't changed." | Policy/tenant/secret may have been revoked. | Combine TTL, revocation, and current permission checks. |
| "Both 401 and 403 just mean request a new token." | Missing scope/permission isn't fixed by refreshing. | Classify errors and handle policies properly. |
| "For speed, temporarily skip token verification if the AS fails." | Fail-open creates access bypasses. | Fail closed; handle availability separately. |

## 17. Client Credentials flow test matrix

Assume `billing-worker` is a confidential client permitted by the AS for `client_credentials`, audience `billing-api`, scope `billing:read`, and tenant A access. The Billing API requires a valid access token and per-invoice permission.

| Scenario | Expectation | Reason |
|---|---|---|
| Client authenticates properly, requests `billing:read` for Billing | **Token may be issued**. | Registration and policy match. |
| Client lacks valid credentials | **AS rejects**, typically `invalid_client`. | Client could not authenticate. |
| Public SPA client sends a secret embedded in bundle | **Must not be treated as confidential**. | Secret can be extracted. |
| Client not allowed to use `client_credentials` | **AS rejects**. | Grant not in registration policy. |
| Billing Worker requests `payments:refund` | **Must not auto-grant**. | Exceeds allowed scopes. |
| Billing Worker requests a token for Orders API | **Reject or refuse that target**. | Unauthorized resource/audience. |
| Client Credentials request self-asserts `username=user-123` | **Does not switch principal to that user**. | No end-user delegation. |
| AS issues Bearer token `aud=billing-api`, `scope=billing:read` | **Billing may consider accepting** after validation. | Correct target and granted action. |
| Same token sent to Orders API | **Orders rejects**. | Wrong audience. |
| Token with valid signature but expired | **RS rejects**. | Token lifetime invalid. |
| Token has `scope=billing:read` but requests a refund | **RS rejects**, typically 403. | Missing scope/action. |
| Service has right scope but reads tenant B invoice | **RS rejects**. | Missing tenant entitlement. |
| Opaque token introspection returns `active=false` | **RS rejects**. | Token is no longer active. |
| Opaque `active=true` but missing required audience | **RS rejects**. | Does not prove token is intended for Billing. |
| JWT `client_id` claim decoded without verifying signature | **Do not trust claims**. | Unverified claims. |
| Copied unexpired Bearer access token | **Replay risk exists**. | No sender proof. |
| DPoP-bound token without proof or wrong key | **RS rejects**. | Mandatory sender constraint. |
| Secret rotated; worker uses old secret | **AS rejects per credential status**. | Credential invalidated. |
| Worker caches Orders token and reuses for Billing | **Billing rejects**; exposes wrong cache key. | Audience mismatch. |
| AS temporarily returns 503; many workers call token endpoint at once | **Bounded retry/backoff**, never fail-open. | Prevents request storms and auth bypass. |
| Billing Worker returns tenant A invoice to tenant B caller | **Rejected at intermediary API/RS**. | Blocks confused deputy. |
| Valid token, but service policy revoked | **Rejected per current status/permission check**. | Signature does not override policy. |

Testing must cover both the **token endpoint and Resource Server**, distinguishing **401/403**, network errors, secret rotation, expiry/skew, multiple audiences, lookalike scopes, multi-tenancy, sender proof, and token cache behavior. A unit test verifying only "the request has a Bearer header" **does not prove the OAuth system is secure**.

## 18. Self-practice scenarios

**Scenario A — Userless worker.** A nightly cron job must read reports with no employee logged in. Is Client Credentials appropriate?

**Explanation:** Potentially yes, if the cron job is a confidential client pre-registered/authorized by the AS and the Reports API supports a service principal with appropriate scope/audience. **Never** grant it blanket access to all data simply because it is an internal job.

**Scenario B — SPA wants to use a service secret.** JavaScript frontend embeds a client secret in its bundle to call `client_credentials`. Should you do this?

**Explanation:** No. A public frontend cannot protect a secret like a confidential client; anyone can extract it to mint service tokens. Place service authority on a backend/BFF if appropriate, or use a user-based flow such as Authorization Code + PKCE.

**Scenario C — Confusing service principal with a user.** A service token has `sub=billing-worker`. Billing API looks up `sub` as a customer ID and returns invoices. What is wrong?

**Explanation:** `sub` in this grant context typically identifies the service principal per profile, not a customer. The API must authorize based on service entitlements and real records rather than treating `sub` as a user ID.

**Scenario D — Overly broad scope.** The AS receives a request for `billing:read payments:refund`, while the client is allowed only `billing:read`. Can the AS grant both because the secret is valid?

**Explanation:** No. Client authentication only proves identity. The AS must reject or grant only policy-permitted scopes, never exceeding limits.

**Scenario E — Wrong audience.** Orders Service uses an `aud=orders-api` token to call Billing. Both APIs trust the same AS. Should Billing accept it?

**Explanation:** No. Billing must verify its own audience. Orders needs a token issued by the AS for Billing under an authorized client credentials/token exchange/delegation model.

**Scenario F — Service holds token, caller lacks permission.** An intermediary API holds a Billing token allowed to read tenant A invoices. A tenant B caller asks the intermediary API for a tenant A invoice. What should happen?

**Explanation:** Deny if the caller is unauthorized. Service privileges do not create permission to disclose data to arbitrary callers; this is a confused deputy risk.

**Scenario G — Missing refresh token.** The AS returns `access_token` and `expires_in` with no `refresh_token`. Is that a bug?

**Explanation:** No. For Client Credentials, RFC 6749 states a refresh token **SHOULD NOT** be issued. The client normally uses its own credentials to obtain a new access token when needed.

**Scenario H — Leaked access token.** An attacker extracts an unexpired bearer access token from logs without knowing the client secret. Can they use it at the Billing API?

**Explanation:** Possibly, within its audience/scope if there is no sender-constraining or revocation. The client secret only authenticates to the AS; a leaked bearer token can be replayed at the RS.

**Scenario I — Leaked secret.** An attacker obtains Billing Worker's client secret, though no access token yet. Why is this incident still severe?

**Explanation:** The attacker can **request new access tokens** until the credential is invalidated, within the client's privileges. Rotate/revoke the credential and audit issued tokens and access events.

**Scenario J — Repeated 403s.** A worker granted `billing:read` gets 403 trying to issue a refund, and re-requests tokens 50 times. What is wrong?

**Explanation:** Read scope is insufficient for refunds. A valid authorization grant and policy for refund operations are required; retrying cannot conjure permissions.

## 19. Client Credentials flow implementation checklist

1. **Choose the right grant:** Client Credentials for pre-authorized app-only workloads; never impersonate users or put client secrets in frontends.
2. **Register confidential clients:** client ID, client authentication method, grant types, resource/audience, max scopes, and tenant entitlements.
3. **Protect credentials:** secret manager/private key/certificate, TLS, rotation, least-privilege read/use access, never log secrets.
4. **Request tokens per protocol:** `POST` to token endpoint over HTTPS, `grant_type=client_credentials`, valid client authentication, accurate scope/resource.
5. **AS authorizes per policy:** never copy requested scopes/audiences blindly; separate client authentication from authorization decisions.
6. **Handle token responses accurately:** `access_token`, `token_type`, `expires_in`, `scope` if applicable; do not expect a refresh token by default.
7. **RS verifies tokens:** issuer, signature/introspection, audience, timestamps, token type, status, and sender proof when mandated.
8. **RS authorizes services:** action-specific scopes, service principal, tenant/resource/owner/classification checks, preventing confused deputy.
9. **Controlled caching and expiration:** cache tokens keyed by audience/resource/scope/binding; refresh slightly early and avoid token request storms.
10. **Proper error handling:** distinguish `invalid_client`/`unauthorized_client`/`invalid_scope`/`invalid_target`, 401/403, bounded retries/backoff.
11. **Mitigate replay:** TLS, short TTL, narrow scope/audience, protect access tokens, and consider DPoP/mTLS-bound tokens for high risk.
12. **Safe auditing:** client/grant/action/tenant/decision reason; scrub tokens, credentials, HTTP `Authorization`, and sensitive details.
13. **Negative testing:** public client, disallowed grant, broad scope, wrong audience, expired/revoked tokens, multi-tenancy, credential rotation, token substitution, and replay of a copied token.

## Key takeaways

The **Client Credentials flow** lets a **confidential client** obtain an access token **based on the application/service's own permissions**, rather than a signed-in end-user's rights. The client authenticates at the **token endpoint**, the AS evaluates **grant/resource/scope/policy** and issues a properly scoped token; the Resource Server still verifies **issuer, audience, lifetime, scope, status, and per-resource permissions**. `client_id` is an identifier, not a secret; **client authentication does not equal authorization**, and a service token **does not authorize acting on behalf of a user**. This flow normally **does not need refresh tokens**; manage client credentials, access tokens, caches, rotation, revocation, and anti-replay controls commensurate with risk.

### References

- [RFC 6749 — The OAuth 2.0 Authorization Framework (Section 4.4, Client Credentials)](https://www.rfc-editor.org/rfc/rfc6749)
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750)
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662)
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707)
- [RFC 8693 — OAuth 2.0 Token Exchange](https://www.rfc-editor.org/rfc/rfc8693)
- [RFC 8705 — Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705)
- [RFC 8725 — JWT Best Current Practices](https://www.rfc-editor.org/rfc/rfc8725)
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068)
- [RFC 9449 — Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449)
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700)
- [Spring Security Reference — OAuth 2.0 Client](https://docs.spring.io/spring-security/reference/servlet/oauth2/client/index.html)
- [Spring Security Reference — OAuth 2.0 Resource Server](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/index.html)
