# Service Accounts and Machine Identity

## 1. Why Does a Service Need Its Own Identity?

In distributed systems, humans are not the only ones accessing protected resources. An order-processing worker calling an inventory API, a nightly job writing reports, a Kubernetes workload accessing a database, or an IoT device sending telemetry all need answers to:

1. **Who is calling?** Which process, service, workload, or device is it?
2. **How does the caller prove its identity?** Secret, private key, certificate, workload-bound token, or another mechanism?
3. **What is it authorized to do?** Which APIs/resources, scopes, tenants, and for how long?
4. **How are identity and permissions revoked?** When a workload is deleted, a credential leaks, or a task ends, how does the system prevent further use?

These questions belong to the **Authentication** portion of token security fundamentals. In OAuth 2.0/OIDC, a machine identity can be authenticated by an authorization server (AS) and issued an **access token** to call a resource server. Machine login capability and the access permissions represented by tokens must be managed separately.

**Running scenario:** The `orders-worker` service needs to read stock levels from `inventory-api`. The right requirement is a token intended for `inventory-api`, carrying `inventory.read`, short-lived, and bound to the `orders-worker` identity. Never use an employee's personal account or a random user's access token to run automated tasks.

## 2. Distinguishing Service Accounts, Machine Identities, and Credential Types

### 2.1. Easily confused terms

| Term | Meaning | Example | Notes |
| --- | --- | --- | --- |
| **Machine identity / workload identity** | Non-human identity of software, process, device, or workload | `spiffe://prod.example/ns/orders/sa/orders-worker` | Identity is the trusted subject; not necessarily a row in a user database |
| **Service account** | Record/account used by a system to represent a service or workload | `orders-worker` in IAM/Kubernetes | One concrete way to identify a machine; semantics and capabilities vary by platform |
| **Principal** | Subject evaluated by authentication and authorization policies | `client_id=orders-worker` | Can be a user, service, role, or workload |
| **Credential** | Evidence used to prove identity | Client secret, private key, certificate, workload assertion | Must be protected and rotated |
| **Access token** | Granted access permission for a client to call a resource server | Bearer JWT or opaque token | Must have right audience, scope, lifetime, and policy |
| **ID token** | End-user authentication information for an OIDC client | OIDC JWT with client ID as `aud` | Never substitute for an access token to call APIs |
| **Refresh token** | Credential to obtain new access tokens per supported grants | String issued in certain OAuth flows | Typically unnecessary and should not be issued in client credentials flow |

**Machine identity is not synonymous with an access token.** The `orders-worker` identity may exist long-term over the service's lifecycle, whereas each access token represents short-lived access rights for that service to **a specific resource**. A service account may also possess multiple credential types; having a credential does not automatically grant permission to call every API.

### 2.2. How do humans and machines differ?

| Aspect | Human identity | Machine identity |
| --- | --- | --- |
| Subject | Employees, customers | Services, cron jobs, containers, devices |
| Common authentication methods | Passwords, passkeys, MFA, federated login | Private keys, mTLS, client secrets, workload federation |
| Common OAuth flows | Authorization Code + PKCE, OIDC login | Client Credentials; JWT assertions; token exchange per architecture |
| Lifecycle | Account creation/termination, user login sessions | Deployment, scaling, instance replacement, credential rotation, workload deletion |
| Permissions | Based on user role and context | Based on service task and environment |
| Prominent risks | Account and session takeover | Secret/token leaks, workload spoofing, overly broad permissions, identities persisting after service retirement |

A service **may perform requests on behalf of a user**. In that case, an appropriate delegation/identity-propagation model is needed; never assume a token issued to the service itself encompasses every user's permissions. This distinction is clarified in section 9.

## 3. Chain of Trust When a Machine Calls an API

Machine identity crosses two boundaries: **client authentication at the authorization server** and **access token verification at the resource server**.

~~~mermaid
sequenceDiagram
    autonumber
    participant W as orders-worker (machine identity)
    participant AS as Authorization Server
    participant API as inventory-api (resource server)
    W->>AS: Prove identity (secret / key / mTLS / assertion)
    AS->>AS: Authenticate client and evaluate issuance policy
    AS-->>W: Access token (aud=inventory-api, scope=inventory.read)
    W->>API: GET /inventory + Bearer access token
    API->>API: Trust configured issuer/JWKS or introspection endpoint
    API->>API: Validate aud, exp, scope, tenant, and resource permissions
    API-->>W: 200 or reject 401/403
~~~

Components to keep distinct:

- **Trusted issuer/AS:** Authoritative source of tokens that the resource server is configured to accept.
- **Credential proving machine identity:** Used when requesting a token; e.g., `orders-worker`'s private key. Never automatically forward this credential to the resource server.
- **Access token:** Short-lived authorization outcome used when calling `inventory-api`. The resource server must check that the token is intended for it, even when the signature is valid.
- **API authorization policy:** `inventory.read` may permit reading inventory; it does not automatically permit altering stock counts or accessing all tenants.

A resource server cannot rely on a client self-declaring `client_id` in an HTTP header. It must receive identity/permissions verified by the AS via a trusted token or a purpose-built direct authentication mechanism.

## 4. How Do Machines Prove Identity?

### 4.1. Shared secret / OAuth client secret

The client is registered at the AS with `client_id` and `client_secret`. When requesting a token, the client supplies the secret for the AS to verify.

**Advantages:** easy integration for traditional server applications. **Disadvantages:** a single leaked copy can be used to impersonate the client; distributing and rotating secrets becomes hard at high instance counts. Secrets must be stored in a secret manager or suitable secret store, transmitted over TLS, and never placed into source code, images, logs, or public config files.

A secret is not an access token. Never send `client_secret` to `inventory-api` instead of `Authorization: Bearer ...`.

### 4.2. Private keys and JWT client assertions

Instead of a shared secret, a client can sign a **client assertion** with its private key, and the AS verifies it with the registered public key. For instance, OAuth `private_key_jwt` (under JWT client authentication mechanisms) submits a short-lived assertion to the token endpoint.

A typical assertion contains claims such as:

~~~json
{
  "iss": "orders-worker",
  "sub": "orders-worker",
  "aud": "https://auth.example.test/oauth2/token",
  "iat": 1795400000,
  "exp": 1795400060,
  "jti": "unique-request-id"
}
~~~

Timestamps and addresses above merely illustrate structure. In this mechanism, the `aud` of the **client assertion** is normally the token endpoint/AS identifier per contract, **different** from the `aud` of the **access token** issued for `inventory-api`. The assertion proves the client controls the private key; the AS still decides which permissions and scopes to grant. Signature, issuer/subject, audience, timestamps, and assertion replay protections must be verified per AS policy. Private keys should be protected by KMS/HSM or an appropriate secret store whenever possible.

### 4.3. Mutual TLS (mTLS)

The client presents a certificate during the TLS handshake; the AS (or an API configured for direct authentication) verifies the certificate chain and maps the identity. OAuth 2.0 defines mTLS client authentication and certificate-bound access tokens (RFC 8705).

With **certificate-bound access tokens**, simply holding the token is insufficient: the caller must also prove possession of the private key corresponding to the certificate. This reduces the risk of copied bearer tokens, though all participating components must support verifying the binding.

### 4.4. Workload identity and federation

Many platforms can attest a running workload using short-lived platform-managed evidence:

- Kubernetes service account tokens projected into Pods with specific scope/audience and expiration.
- Cloud workload identities issued via provider mechanisms and/or token exchange.
- SPIFFE/SPIRE issuing workload identities as X.509-SVIDs or JWT-SVIDs in supported environments.

A **Security Token Service (STS)** or AS can trust the platform issuer, verify the workload assertion, and **exchange it for a target access token** with appropriate audience/scopes (the RFC 8693 token exchange model where supported). This reduces the need to put long-lived secrets in containers, yet trust relationships must be tightly configured: which issuer, which namespace/service account, which audience, and which workload may impersonate which role.

**Key takeaway:** Not every token labeled "service account" is an OAuth access token that every API must accept. A token has meaning only to **a verifier with an established trust relationship** and for the matching purpose/audience.

## 5. OAuth 2.0 Client Credentials: Machine-to-Machine Flow

OAuth 2.0's `client_credentials` grant (RFC 6749, section 4.4) is commonly used when a **confidential client** accesses resources using its own permissions or pre-agreed permissions, without interactive user involvement.

### 5.1. Step by step

1. Register `orders-worker` as an OAuth client at the AS, specifying client authentication mechanism and granted permissions.
2. When work is needed, the client authenticates with the AS's token endpoint and requests scope `inventory.read`, optionally with resource indicator/audience as supported by the AS.
3. The AS validates credentials and policy, then issues a short-lived access token for `inventory-api`.
4. The client sends the access token to the API via the `Authorization: Bearer <token>` header over HTTPS.
5. The API validates the token (JWT/JWKS or opaque/introspection), audience, scope, and resource permissions.
6. When the token expires, the client re-authenticates with the AS to request a new access token. Per RFC 6749, **refresh tokens should not be issued for the client credentials grant**.

Example token request using HTTP Basic client authentication:

~~~http
POST /oauth2/token HTTP/1.1
Host: auth.example.test
Authorization: Basic <base64-of-properly-encoded-client-id-and-client-secret>
Content-Type: application/x-www-form-urlencoded

grant_type=client_credentials&scope=inventory.read
~~~

HTTP Basic only encodes credentials for representation; **Base64 does not secure secrets**. Communication must use HTTPS. This is an example request: actual endpoint path, audience selection mechanism, and scopes depend on the specific AS.

The response might be:

~~~json
{
  "access_token": "<access-token-string>",
  "token_type": "Bearer",
  "expires_in": 300,
  "scope": "inventory.read"
}
~~~

`expires_in=300` means the token is valid for 300 seconds from issuance. The access token string may be JWT or opaque; **clients must not guess permissions from the string format**. Some AS implementations return additional metadata, and some use resource indicators per RFC 8707 to target tokens to an API.

The API is called with:

~~~http
GET /v1/inventory/sku-123 HTTP/1.1
Host: inventory.example.test
Authorization: Bearer <access-token>
~~~

Never send the client secret, private key, or refresh token in this request. An access token meant for `inventory-api` must not be arbitrarily reused at `billing-api`.

### 5.2. What client credentials **do not** prove

- The token does not automatically represent a "current human user"; `sub` may represent the client/service per AS profile, or carry other AS-defined semantics.
- There is no per-request user consent step. Service account permissions must therefore be tightly scoped right in IAM/AS configuration.
- It is not an OIDC ID token for user login. **OIDC != every OAuth token is an ID token**.
- It does not automatically permit sensitive actions on every record. APIs must still enforce policy, tenant, and resource permissions.

## 6. Resource Server Validation of Machine Access Tokens

Suppose the AS issued the following JWT access token:

~~~json
{
  "iss": "https://auth.example.test",
  "sub": "orders-worker",
  "client_id": "orders-worker",
  "aud": ["inventory-api"],
  "scope": "inventory.read",
  "iat": 1795400000,
  "exp": 1795400300,
  "jti": "token-unique-id"
}
~~~

The payload merely illustrates claims; raw JSON **is not a valid token** unless signed and verified per profile. Resource servers never read `sub`, `client_id`, `scope`, or `aud` from client-supplied JSON outside a trusted token channel.

For a **JWT access token**, the API must:

1. Trust only the configured issuer `https://auth.example.test`; fetch public keys via the JWKS published by that issuer and verify algorithm/signature using a reputable library.
2. Require `iss` to match the issuer, `aud` to contain `inventory-api`, `exp` to be unexpired, and `nbf`/`iat` and token profile to be valid where applicable. Never treat `kid` or a `jku` URL inside the token as an independent trust source.
3. Verify this is an **access token** intended for a resource server, not confusing an OIDC ID token or a JWT client assertion for an access token.
4. Read `scope` per AS profile/contract and require `inventory.read` for read endpoints; enforce additional tenant, account, and system policies.

For an **opaque access token**, the API calls the **configured introspection endpoint of the authoritative AS** over TLS using resource server credentials, checking `active` along with resource/audience/scope bindings and policy conditions. `active: true` does not automatically authorize reading all resources. When introspection fails or cannot verify, the API must **fail closed**.

**Distinguishing two decisions:**

| Check | Example question | On failure |
| --- | --- | --- |
| Authentication/validation | Was the token issued by a trusted AS, still valid, and intended for this API? | Reject token, typically HTTP 401 |
| Authorization | Does this machine identity hold the scope and permission to read SKUs of the current tenant? | Reject operation, typically HTTP 403 |

Exact HTTP status conventions depend on root cause and RFC 6750; when introspection infrastructure errors occur, distinguish service outages from rejected tokens for monitoring, yet never grant access by default.

## 7. Kubernetes Service Account and Workload Token Example

A Kubernetes **ServiceAccount** is an identity for processes running inside a Pod when interacting with the Kubernetes API and integrations that trust the Kubernetes issuer. It can be declared as:

~~~yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: orders-worker
  namespace: orders
automountServiceAccountToken: false
~~~

`automountServiceAccountToken: false` prevents automatically mounting the default token; for workloads needing purpose-specific tokens, request a **projected service account token**:

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: orders-worker
  namespace: orders
spec:
  serviceAccountName: orders-worker
  automountServiceAccountToken: false
  containers:
    - name: worker
      image: registry.example.test/orders-worker:1.0
      volumeMounts:
        - name: workload-identity
          mountPath: /var/run/workload-identity
          readOnly: true
  volumes:
    - name: workload-identity
      projected:
        sources:
          - serviceAccountToken:
              path: token
              audience: workload-federation
              expirationSeconds: 3600
~~~

This is an illustrative configuration; `workload-federation` must match the audience configured by the **assertion recipient** (e.g., STS). The token resides at `/var/run/workload-identity/token` inside the container, and kubelet refreshes projected tokens prior to expiration. Applications/SDKs must re-read the token as needed and avoid holding stale token copies indefinitely.

Flow using this token to call APIs outside Kubernetes:

~~~mermaid
flowchart LR
    P["Pod: orders-worker"] -->|"Projected SA assertion"| STS["STS / Authorization Server"]
    STS -->|"Verify issuer + namespace/SA + aud"| POLICY["Workload federation policy"]
    POLICY -->|"Issue access token aud=inventory-api"| P
    P -->|"Bearer access token"| API["inventory-api"]
    API -->|"JWT validation or introspection"| AS["Trusted token source"]
~~~

**Avoid this misconception:** A service account token with an audience meant for the Kubernetes API or STS **is not automatically accepted** by `inventory-api`. An API only accepts tokens directly if it **explicitly trusts the issuer, profile, audience, and policy** of that token type. An application may simply need token exchange to get a standard AS access token that the API already trusts.

Avoid creating long-lived service account token Secrets merely for "convenience"; prefer TokenRequest/projected short-lived tokens when platform and integrations support them. A ServiceAccount does not automatically possess Kubernetes admin rights: Kubernetes API permissions come from corresponding RBAC bindings.

### 7.1. Role of SPIFFE/SPIRE

In service meshes or multi-platform environments, a SPIFFE ID such as `spiffe://prod.example/ns/orders/sa/orders-worker` can serve as a workload identifier. SPIRE or an equivalent system attests workloads and issues SVIDs via appropriate mechanisms. Two common forms are **X.509-SVID** for mTLS and **JWT-SVID** for presenting JWT proof to recipients with a trust agreement.

Never automatically treat a JWT-SVID as an OAuth access token; if calling an OAuth API, the system must map and issue tokens per the designed model. Verifiers must check trust domain, audience, expiration, and profile-compliant evidence.

## 8. Java/Spring: Configuring Client Credentials for a Service

In Spring Boot/Spring Security, an application acts as an **OAuth2 client** to obtain access tokens before calling another API. The example below assumes the AS registered client `orders-worker` and granted scope `inventory.read`:

~~~yaml
spring:
  security:
    oauth2:
      client:
        provider:
          company-as:
            token-uri: https://auth.example.test/oauth2/token
        registration:
          inventory:
            provider: company-as
            client-id: orders-worker
            client-secret: ${ORDERS_WORKER_CLIENT_SECRET}
            authorization-grant-type: client_credentials
            client-authentication-method: client_secret_basic
            scope: inventory.read
~~~

The variable `ORDERS_WORKER_CLIENT_SECRET` is an **example of referencing a secret**, never hardcode real values. Secret managers, secret injection, and secret access controls must be configured for each environment. When using federation/mTLS/`private_key_jwt`, configure the corresponding client authentication instead of a shared secret.

Java example using an authorized client manager to obtain/refresh an access token via client credentials:

~~~java
@Bean
OAuth2AuthorizedClientManager authorizedClientManager(
        ClientRegistrationRepository registrations,
        OAuth2AuthorizedClientService clients) {

    var manager = new AuthorizedClientServiceOAuth2AuthorizedClientManager(
            registrations, clients);

    manager.setAuthorizedClientProvider(
            OAuth2AuthorizedClientProviderBuilder.builder()
                    .clientCredentials()
                    .build());

    return manager;
}

// Inside the service calling inventory-api:
OAuth2AuthorizeRequest authRequest = OAuth2AuthorizeRequest
        .withClientRegistrationId("inventory")
        .principal("orders-worker")
        .build();

OAuth2AuthorizedClient client = authorizedClientManager.authorize(authRequest);
if (client == null || client.getAccessToken() == null) {
    throw new IllegalStateException("Failed to obtain access token");
}

String accessToken = client.getAccessToken().getTokenValue();
String inventory = restClient.get()
        .uri("https://inventory.example.test/v1/inventory/sku-123")
        .headers(headers -> headers.setBearerAuth(accessToken))
        .retrieve()
        .body(String.class);
~~~

This snippet illustrates usage inside a bean/application class, assuming `restClient` is configured and required Spring Security classes are imported. `principal("orders-worker")` is the context key used by the client manager to track the authorized client; it **does not by itself authenticate or create an identity**. The AS authenticates the client via the configured token endpoint mechanism. Synchronize refresh/retry under concurrent requests and keep access tokens only in memory/caches protected per policy.

On the `inventory-api` side, Spring Security resource server must validate bearer tokens using a trusted `issuer-uri`/JWKS or introspection URI. Add audience validation for `inventory-api`, scope checks, and business rules. OAuth2 client configuration in `orders-worker` **does not replace** token validation at the target API.

## 9. Service Identity vs. “On Behalf of a User”

Consider three scenarios:

| Scenario | Subject needing authorization | How to reason |
| --- | --- | --- |
| Nightly job aggregating stock | The service/job itself | Client credentials with appropriate business scope |
| User Alice clicks "view order"; frontend calls backend | Alice and the operating client | User-delegated access token; verify `sub` and Alice's permissions |
| Backend A calls backend B to fulfill Alice's task | May need both Alice and A's identity | Use delegation/token exchange supported by AS and API; preserve actor, subject, and audience where needed |

**Never use a high-privilege service token to bypass Alice's permissions.** If backend A receives a request from Alice and uses a service token to fetch orders, backend A must still verify Alice has permission for that order before acting, or use a standard delegation model verifiable by backend B.

Conversely, never use an employee's access token to run long-lived batch jobs. When the employee leaves, changes MFA, or their session expires, operations break; worse, audit trails get attributed to an individual instead of the actual service.

## 10. Lifecycle of Machine Identities and Tokens

A secure design manages both **long-lived identity** and **short-lived credentials/tokens**:

| Stage | Action | Control points |
| --- | --- | --- |
| 1. Registration | Create distinct identity for `orders-worker` per environment/tenant | Owner, purpose, environment label, accountable person |
| 2. Permission assignment | Grant scope `inventory.read` and audience `inventory-api` | Least privilege; avoid wildcards unless necessary |
| 3. Bootstrap | Issue secret/key/cert or establish federation trust | Only the right workload can obtain the credential |
| 4. Authentication | Workload proves identity to AS/STS | Verify credential, issuer, assertion, mTLS, or attestation per mechanism |
| 5. Token issuance | AS issues short-lived access token | Bind audience/scope, TTL, subject, sender when supported |
| 6. Usage | Client sends token to intended API | TLS; API validates issuer, status, audience, and authorization |
| 7. Renewal | Request new token near expiry | Re-authenticate/re-exchange; controlled caching; do not assume refresh tokens |
| 8. Rotation/revocation | Rotate secrets/keys, revoke credentials and tokens when supported | Emergency playbooks, check JWKS/introspection cache |
| 9. Decommissioning | Delete workload, remove bindings, delete unused identity/credentials | Audit orphan identities, revoke rights at AS/IAM |

**Revoking a credential != revoking already-issued access tokens.** If a secret leaks and is rotated, previously issued JWTs may remain valid until `exp` if the API validates offline without an additional denylist/introspection check. Understand the limitations of each AS and resource server.

For opaque tokens, introspection can reflect revocation status sooner, though caching `active: true` responses creates an acceptance window for revoked tokens. For JWTs, pick short TTLs and key rotation/denylist strategies based on risk. For certificate-based credentials, rotation also involves trust anchors and certificate validity.

### 10.1. Lifetimes and storage locations

- **Client secrets/private keys:** store in dedicated secret management, restrict read access, audit access, and rotate on schedule/incidents. For private keys, avoid exporting keys outside KMS/HSM if architecture permits.
- **Access tokens:** avoid long-term persistence, prefer memory or protected caches, keep out of URLs, logs, crash reports, metrics labels, or broadly accessible observability tools.
- **Projected workload tokens:** mount only into containers that need them, keep audience narrow, and support re-reading when rotated by the platform.
- **Backups/CI/CD:** never bake secrets into Docker images, artifacts, or repositories; protect pipelines and deploy permissions because they can mint or access tokens.

## 11. Real-World Threats and Defenses

| Threat | What can happen | Controls |
| --- | --- | --- |
| **Secret committed to Git** | Others impersonate the client to request tokens | Secret scanning, immediate revoke/rotate, secret manager, audit issued tokens |
| **Access token in logs** | Anyone reading logs uses the token as bearer | Redact headers, avoid logging tokens, short TTL, narrow audience, monitoring |
| **Overly broad service account permissions** | Compromising one job enables cross-system actions | Separate identities per service/environment, minimal scopes/roles |
| **Metadata endpoint abuse** | SSRF or compromised process steals cloud/workload credentials | Block SSRF, restrict egress, protect metadata service, bind workload identity |
| **Forged workload assertion** | Attacker swaps assertions for high-privilege tokens | Verify issuer, signature, audience, namespace, service account, subject, and binding |
| **Wrong-audience token usage** | Token for API A is sent to API B | API B validates its own audience, not just signature |
| **Bearer token replay** | Copied token can be replayed until expiry | mTLS/DPoP sender constraints when supported; short TTL, TLS, minimize exposure |
| **Orphan identities** | Deleted job still has active secrets/roles | Periodic inventory, automated deprovisioning, credential expiry |
| **Signature validation without issuer binding** | Self-signed token accepted because key is fetched from token URL | JWKS/issuer allowlist, validate `alg`, `iss`, `aud`, and profile |
| **Overly long status cache** | Revoked token continues to be accepted by API | Risk-aligned cache TTL, never exceed `exp`, support invalidation when needed |

**Bearer tokens grant access to the holder**: nothing in a pure bearer token automatically proves the current sender is the workload that was issued the token. DPoP (RFC 9449) or certificate-bound tokens (RFC 8705), when properly integrated and verified, reduce stolen-token usability by binding tokens to keys/certificates.

A unique `jti` field inside a JWT or access token **does not by itself prevent replay**. To detect reuse, the verifier must actually persist state/enforce replay policy, or use an appropriate proof-of-possession mechanism.

## 12. Designing Across Three Scenarios

### Scenario A: Traditional worker calling inventory API

**Requirement:** Job runs on a VM, only needs to read inventory; AS supports client credentials and a secret manager.

**Design:** Register OAuth client `orders-worker-prod`; retrieve secret from secret manager; use `client_credentials` with scope `inventory.read`; AS issues short-TTL token with `aud=inventory-api`; `inventory-api` validates token and checks permissions. Separate client `orders-worker-dev` from production to prevent cross-environment credential use.

**Failure test:** If `aud` is changed to `billing-api`, inventory read requests are rejected even if the token signature is valid.

### Scenario B: Kubernetes Pod calling a cloud API

**Requirement:** Many Pods scale continuously; avoid embedding a long-lived client secret in every Pod.

**Design:** Use a dedicated service account and projected token with audience for the STS; STS trusts the Kubernetes issuer and namespace/service account binding; STS exchanges the assertion for a cloud API token. Pods re-read the projected token after rotation; narrow permissions in Kubernetes RBAC, federation policy, and API IAM.

**Failure test:** An assertion from a different namespace or wrong audience must be rejected by the STS, even if both workloads share the same cluster.

### Scenario C: API handling an end-user request across multiple services

**Requirement:** Alice is allowed to read her own orders; service A must call service B.

**Design:** Maintain boundaries between user and service permissions: use user delegation/token exchange when supported, or verify Alice's permissions before service A performs privileged operations on B. API B trusts only access tokens intended for itself while enforcing actor/subject policies if present.

**Failure test:** User Bob must not be able to read Alice's orders merely because the backend holds a stronger service token.

## 13. Operations Checklist and Self-Check

Before putting a machine identity into production, verify:

1. **Identity:** Is there a distinct identity per service, environment, tenant, and clear owner? Have employee accounts been avoided?
2. **Bootstrap trust:** Does the AS/STS check the right credential, issuer, key, certificate, namespace/SA, and assertion audience?
3. **Token:** Is the token short-lived, properly scoped and audienced, and of the right access token type? Is a refresh token misused?
4. **Resource server:** Does it verify issuer, signature or introspection, expiration, audience, scope, and business policy?
5. **Secrets and replay:** Are credentials/tokens protected from logs, source code, metadata SSRF, and unauthorized reads? Are sender constraints considered where needed?
6. **Lifecycle:** Are rotation, emergency revocation, deprovisioning, orphan-identity audits, and token issuance/401/403 monitoring in place?

**Question 1:** Is a Kubernetes ServiceAccount automatically a registered OAuth client at an external AS?

**Answer:** No. Explicit trust/federation mechanisms or client registration are needed. A projected service account token can act as an assertion at an STS if the STS trusts the corresponding issuer, subject, and audience.

**Question 2:** Should an API accept an access token merely because the JWT has a valid signature and `scope=inventory.read`?

**Answer:** No. The API must also trust the issuer/key source, verify token profile, `aud=inventory-api`, expiration, and resource/tenant permissions.

**Question 3:** Does rotating `client_secret` immediately invalidate all previously issued JWT access tokens?

**Answer:** Not necessarily. Access token revocation depends on the AS, token mechanism, TTL, and resource server state/denylist checks.

**Question 4:** When a job has no logged-in human user, does it need an ID token or refresh token to call an API?

**Answer:** Typically only an access token obtained via client credentials or appropriate token exchange is needed. ID tokens serve OIDC user authentication; refresh tokens are generally not issued with the client credentials grant.

## Standards References

- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749), section `4.4`: client credentials and refresh tokens.
- [RFC 6750 — Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): transmitting access tokens and error handling.
- [RFC 7523 — JWT Profile for OAuth 2.0 Client Authentication and Authorization Grants](https://www.rfc-editor.org/rfc/rfc7523): JWT assertions.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): verifying opaque tokens and `active` state.
- [RFC 8693 — OAuth 2.0 Token Exchange](https://www.rfc-editor.org/rfc/rfc8693): exchanging assertions/tokens via STS.
- [RFC 8705 — OAuth 2.0 mTLS](https://www.rfc-editor.org/rfc/rfc8705) and [RFC 9449 — OAuth 2.0 DPoP](https://www.rfc-editor.org/rfc/rfc9449): sender-constrained tokens.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707): requesting tokens for specific resources.
- [RFC 8725 — JWT Best Current Practices](https://www.rfc-editor.org/rfc/rfc8725), [RFC 9068 — JWT Access Token Profile](https://www.rfc-editor.org/rfc/rfc9068): validating JWTs and purpose-specific access tokens.
- [Kubernetes — Service Accounts](https://kubernetes.io/docs/concepts/security/service-accounts/) and [Projected Volumes](https://kubernetes.io/docs/concepts/storage/projected-volumes/): workload identity/token projection.
- [SPIFFE — Overview](https://spiffe.io/docs/latest/spiffe-about/overview/): workload identity and SVIDs.

**Conclusion:** A service account is one way to represent a **machine identity**, credentials are evidence to authenticate that identity, and an **access token** represents granted API access within a defined scope and timeframe. Secure design requires trusting the right issuer/STS, validating audience and scope, protecting credentials, revoking privileges, and managing the entire workload lifecycle.
