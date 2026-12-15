# Workload Identity in Service-to-Service Authentication

## 1. What Is Workload Identity?

**Workload identity** is an identity assigned and verified by a trusted system for a **running workload**—such as a Pod, containerized application, batch job, serverless function, or process on a virtual machine. This identity enables the workload to prove *“which component I am and in what scope I am running”* in order to request access to APIs, databases, queues, or cloud services.

In **service-to-service (S2S)** architectures, two services often communicate with no end user directly present. For example, `order-worker` needs to call `inventory-api` to reserve stock. If `inventory-api` relies solely on internal IPs or an `X-Service-Name: order-worker` header, a caller can self-declare its identity. Workload identity binds identity claims to platform-issued proof and then uses that identity in authentication and authorization.

Within the **SECURITY_TOKEN_SECURITY_FUNDAMENTALS** module, this topic connects trust models and secure token lifecycles with OAuth 2.0/OIDC:

- **Workload identity** answers: *which technical component is running and requesting permissions?*
- **Access token** answers: *which proof permits calling which resource server, with which scopes/permissions, and for how long?*
- **Attestation/federation mechanism** answers: *why does the token issuer trust that the workload truly owns the claimed identity?*
- **Authorization policy** answers: *is this verified identity authorized to perform the specific action?*

Workload identity is **not automatically an access token**. A workload may hold a certificate, service account token, or assertion to prove its identity, and then obtain an access token with an `audience` and `scope` suited to the target API.

## 2. Why Shouldn't One Shared API Key or Client Secret Be Used for Every Service?

Suppose a system has 50 replicas of `order-worker` running across different nodes. The legacy approach is placing the same `client_secret` or API key into environment variables on every Pod.

| Practice | Consequence |
|---|---|
| One secret shared across multiple services | Hard to identify who is calling; exposing one secret can impact many workloads |
| Long-lived secret stored in images or configs | Easily leaked via Git, CI/CD, backups, logs, container images |
| Secret issued with administrative privileges | One compromised workload can call APIs beyond its needs |
| Rotating the secret requires updating many places | Prone to outages or leaving old unrevoked secrets active |
| Relying only on IP/VPC or `X-Caller` header | Cannot accurately verify the calling application in dynamic infrastructure |

Workload identity promotes **distinct identities per workload, short-lived proof, and isolated issuance policies**. However, it is not a “zero secrets” mechanism in an absolute sense: tokens, ephemeral private keys, and certificates remain sensitive data. The practical goal is reducing the distribution of **shared long-lived secrets** and limiting blast radius upon compromise.

## 3. Components of the Chain of Trust

A typical design consists of the following components:

| Component | Role |
|---|---|
| **Workload** | Application needing to call an API or access a resource |
| **Workload orchestrator / identity provider** | Kubernetes, platform identity service, or attestation system verifying the running workload |
| **Identity assertion** | Short-lived token or certificate describing the workload identity |
| **STS / Authorization Server** | Trusts configured issuers, evaluates proof, maps identity -> permissions, and issues access tokens |
| **Resource Server** | Target API validating the token/certificate and deciding specific permissions |
| **Trust policy** | Explicit rules regarding issuer, subject, audience, namespace, service account, actor, and allowed permissions |

Example **OIDC workload federation -> OAuth access token -> API** flow:

```mermaid
sequenceDiagram
    autonumber
    participant W as Order Worker
    participant P as Kubernetes / Identity Provider
    participant S as STS / Authorization Server
    participant A as Inventory API
    W->>P: Obtain short-lived workload assertion
    P-->>W: T_identity (iss, sub, aud, exp)
    W->>S: Request token for inventory-api with T_identity
    S->>S: Verify issuer, signature, subject, audience, policy
    S-->>W: T_access (aud=inventory-api, scope=stock:reserve)
    W->>A: Authorization: Bearer T_access
    A->>A: Verify token and stock-reservation permissions
    A-->>W: Result
```

**Only trusted issuers may issue workload identities**, and only an STS/resource server with matching policies may accept that proof. A self-signed JWT created by a client or merely decoded into JSON **proves nothing** without verifying its signature, issuer, and claims.

## 4. Distinguishing Workload Identity, Service Account, OAuth Client, and User Identity

These four concepts often appear together but are not identical:

| Concept | Example | Key Point to Remember |
|---|---|---|
| **Workload identity** | Pod `orders/order-worker` verified by the platform | Identifies the running technical component |
| **Kubernetes ServiceAccount** | `system:serviceaccount:orders:order-worker` | Identity used within Kubernetes; RBAC permissions do not automatically translate to permissions on external APIs |
| **OAuth client identity** | `client_id=order-worker-service` | Identifier of an application registered with the Authorization Server |
| **End-user identity** | User's `sub=alice` | Identifies the human user; do not assume every S2S request has a user |

A workload can be mapped to a corresponding **OAuth client**, but `sub` in a service account token is not necessarily the `client_id`, nor is it necessarily the `sub` of the target access token.

Similarly, **authenticating a workload** does not grant permission to read all of Alice's data. When a service acts on behalf of a user, the system must separate the **calling workload** and the **delegated user/actor**, and enforce policies at both layers.

## 5. Common Workload Identity Deployment Models

### 5.1. Direct Authentication Using Certificates and mTLS

A workload holds a short-lived client certificate bound to its identity. When calling an upstream over **mutual TLS (mTLS)**, the receiver verifies the certificate chain, trust anchor, and identity in the SAN. An architecture such as **SPIFFE/SPIRE** can issue **X.509-SVIDs** to identify workloads.

```text
order-worker
  -- mTLS / client X.509-SVID -->
inventory-api
  -- verify CA/trust bundle + SPIFFE ID -->
allow stock:reserve if policy permits
```

This model may **not require an OAuth Bearer access token** per request. However, a valid certificate only proves identity—it does not automatically decide business permissions. You must verify which endpoints that identity is permitted to call.

### 5.2. Workload Assertion Exchanged for an Access Token

The workload receives an assertion from the platform—for example, a **projected Kubernetes ServiceAccount token** or an assertion issued by an identity provider. The STS validates the assertion and issues an access token dedicated to the internal API:

```text
workload assertion: aud=sts.example.com
        ↓ STS verifies proof + policy
API access token: aud=inventory-api, scope=stock:reserve
        ↓
inventory-api verifies token + resource permissions
```

This is a common model when an organization wants to use **OAuth 2.0** to manage resource audiences, scopes, lifetimes, issuers, and authorization.

### 5.3. Workload Using Identity to Obtain Ephemeral Cloud Credentials

Cloud platforms provide mechanisms to bind a service account/workload to an IAM principal. For example, ecosystems provide **AWS IAM Roles for Service Accounts**, **Google Cloud Workload Identity Federation**, or **Microsoft Entra Workload ID**. Protocol details, trust relationship configuration, and token/role names **vary by provider**.

What they share is that the cloud STS/identity service **verifies the workload assertion and trust policy** before issuing short-lived credentials to the exact workload. Do not assume all providers directly use RFC 8693 or the same type of OAuth token.

### 5.4. Machine-to-Machine Using OAuth 2.0 Client Credentials

A service can use `grant_type=client_credentials` to obtain an access token under its own client identity. If the client authenticates via **mTLS/`private_key_jwt`** using ephemeral keys provisioned to the workload, workload identity supports securing client authentication. If using a static shared `client_secret`, the system still needs to manage and rotate the secret as before.

**Client credentials do not represent an end user.** If a service must access data on behalf of Alice, an appropriate delegation or token exchange mechanism and permissive policy are required.

## 6. Kubernetes: How Are ServiceAccount Tokens Bound to Workloads?

Kubernetes can issue **ServiceAccount tokens via the TokenRequest API** and project them into a Pod using a **projected volume**. Unlike distributing a static key, the token can be configured with a specific audience and short lifetime, and kubelet refreshes it prior to expiration through projection.

Example for service account `order-worker` in namespace `orders`:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: order-worker
  namespace: orders
spec:
  serviceAccountName: order-worker
  automountServiceAccountToken: false
  containers:
    - name: worker
      image: registry.example.com/order-worker:1.0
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
              audience: "sts.example.com"
              expirationSeconds: 3600
```

This is an **illustrative configuration**: operators still need to create the ServiceAccount, adjust admission policies, configure the exported issuer/JWKS, and specify how the STS recognizes the cluster. `automountServiceAccountToken: false` prevents mounting the default token automatically, while the explicitly declared `serviceAccountToken` volume still provides the token to the application.

The workload reads the token from `/var/run/workload-identity/token` as proof for the STS **if the STS accepts that issuer/audience**. The application should re-read the file when a fresh token is needed; do not cache the raw token in memory indefinitely, as projected token contents are rotated.

An illustrative token (the payload alone **is not sufficient proof of validity**, and exact claims may vary by Kubernetes version):

```json
{
  "iss": "https://k8s-issuer.example.com",
  "sub": "system:serviceaccount:orders:order-worker",
  "aud": ["sts.example.com"],
  "iat": 1730000000,
  "nbf": 1730000000,
  "exp": 1730003600,
  "kubernetes.io": {
    "namespace": "orders",
    "serviceaccount": {
      "name": "order-worker"
    },
    "pod": {
      "name": "order-worker",
      "uid": "example-pod-uid"
    }
  }
}
```

The timestamps above are illustrative only and not an active token. Do not copy payloads and sign them with arbitrary keys to fake a “workload identity”.

**Essential constraints:**

1. `iss` must be the trusted issuer for the **exact cluster** recognized by the STS.
2. `sub` must match the exact authorized namespace + ServiceAccount, not merely end with `order-worker`.
3. `aud` must include the intended audience of the **STS** (if used to call the STS). A token intended for the Kubernetes API or another resource must not be accepted by mistake.
4. `exp`, `nbf`, signature, and key ID must be verified against permitted algorithms/keys.
5. If live Pod or ServiceAccount existence is required, verification against Kubernetes **TokenReview** or an equivalent mechanism may be necessary; **offline signature verification does not guarantee immediate detection when a Pod is deleted**.

A Kubernetes token used to call the Kubernetes API and a token used to federate with an STS can be configured with **different audiences**. Having cluster RBAC permission `get pods` does not by default grant `stock:reserve` in `inventory-api`.

## 7. OIDC Federation: Turning Workload Identity into API Permissions

### 7.1. Bridging Trust Domains

Suppose an organization has:

- **Kubernetes Issuer**: `https://k8s-issuer.example.com`.
- **Workload**: `system:serviceaccount:orders:order-worker`.
- **STS**: `https://auth.example.com/oauth2/token`.
- **Downstream API**: `inventory-api`.
- **Maximum permission**: `stock:reserve`.

The STS configures a trust rule along these lines:

```text
WHEN issuer == "https://k8s-issuer.example.com"
 AND subject == "system:serviceaccount:orders:order-worker"
 AND audience contains "sts.example.com"
 AND token signature/expiry/binding are valid
THEN permit issuing token for
     audience = "inventory-api"
     scopes <= {"stock:reserve"}
ELSE deny
```

This is a **policy description**, not directly usable syntax for a specific STS. Real configurations may also constrain cluster, namespace, Pod identity, organization, network, or other conditions.

An overly broad rule like `subject startsWith "system:serviceaccount:"` allows multiple service accounts to share trust, leading to **confused deputy** attacks and privilege escalation. If two clusters share the same namespace/ServiceAccount names, the policy must distinguish **issuer/trust domain** to avoid confusing distinct workloads as the same identity.

### 7.2. Is RFC 8693 Mandatory?

**No.** Workload federation is a trust-relationship concept; the protocol for exchanging an assertion for a credential depends on the Authorization Server/STS. Systems can use OAuth 2.0 Token Exchange (**RFC 8693**), JWT bearer assertions (**RFC 7523**), cloud-specific protocols, or certificate-based authentication.

If the STS **supports OAuth 2.0 Token Exchange per RFC 8693**, the request can take this illustrative form:

```http
POST /oauth2/token HTTP/1.1
Host: auth.example.com
Content-Type: application/x-www-form-urlencoded

grant_type=urn:ietf:params:oauth:grant-type:token-exchange&
subject_token=<workload-assertion>&
subject_token_type=urn:ietf:params:oauth:token-type:jwt&
requested_token_type=urn:ietf:params:oauth:token-type:access_token&
audience=inventory-api&
scope=stock%3Areserve
```

In a real request, the body must be properly form-encoded; `<workload-assertion>` is a placeholder and **not** a real token. The **OAuth client authentication** method (mTLS, client assertion, permitted public client, or appropriate mechanism) must conform to the STS; do not assume the assertion alone suffices for every endpoint. Some STSs require `subject_token_type=urn:ietf:params:oauth:token-type:access_token` instead of `jwt` when the input token is categorized as an access token. Use the **exact token type matching the STS contract**, not merely whether the string looks like a JWT.

The response when issuing an **OAuth access token** can be:

```json
{
  "access_token": "<issued-access-token>",
  "issued_token_type": "urn:ietf:params:oauth:token-type:access_token",
  "token_type": "Bearer",
  "expires_in": 300,
  "scope": "stock:reserve"
}
```

The gateway or workload keeps the returned token and only sends it to `inventory-api` if that token matches the target audience. For a **JWT** access token, the API verifies claims and signature; for an **opaque token**, the API uses introspection or a system-defined verification mechanism. A JWT decoded to extract `sub` is not valid proof until mandatory checks pass.

### 7.3. When Using JWT Bearer Assertions per RFC 7523

When an Authorization Server supports the JWT bearer profile, a workload can use a JWT as an **authorization grant** or **client authentication assertion**, depending on configuration. This is a distinct mechanism from token exchange:

```text
grant_type=urn:ietf:params:oauth:grant-type:jwt-bearer
assertion=<signed-jwt>
```

Do not arbitrarily swap `grant_type` between the two mechanisms. The STS must explicitly publish which issuers are trusted, which audience must appear in the assertion, how clients authenticate, and which tokens will be issued.

## 8. SPIFFE/SPIRE and Identifying Workloads with SVIDs

**SPIFFE** defines how to identify workloads within a trust domain using a **SPIFFE ID**, for example:

```text
spiffe://example.org/ns/orders/sa/order-worker
spiffe://example.org/ns/inventory/sa/inventory-api
```

The path portion is an identifier structure chosen by the organization; do not assume every SPIFFE deployment uses `/ns/.../sa/...`. **SPIRE** is an implementation capable of node/workload attestation and issuing SPIFFE identities according to policy.

Two common **SVID** forms:

| Form | Proves Identity Via | Usage |
|---|---|---|
| **X.509-SVID** | Short-lived certificate and private key | mTLS between services, verifying the URI SAN containing the SPIFFE ID |
| **JWT-SVID** | JWT signed by a trusted SPIFFE issuer with an audience | Verification where JWT-SVIDs are supported, including audience validation |

A SPIFFE ID is only an **identifier**, not self-sufficient proof. The resource server must validate the X.509 chain/trust bundle or JWT-SVID per specification before using that ID for authorization.

Example policy at `inventory-api`:

```text
allow "POST /internal/reservations"
if authenticated_peer_spiffe_id ==
   "spiffe://example.org/ns/orders/sa/order-worker"
```

This is illustrative policy logic; conditions for tenant, action type, and resource permissions can be added. When federating multiple trust domains, accepting SVIDs from another domain requires an appropriate **federation/trust bundle**; do not blindly trust any identifier prefixed with `spiffe://`.

**X.509-SVIDs and JWT-SVIDs are not automatically equivalent to OAuth access tokens.** To use them to issue access tokens, the STS must define explicit mapping and verification mechanisms.

## 9. Binding Identity to Permissions: Authentication Is Not Authorization

A strong identity with an overly broad policy is still insecure. For instance, `order-worker` needs to call `inventory-api` to reserve stock, whereas `report-worker` only needs to query statistics.

| Authenticated Workload | Target API | Valid Permissions |
|---|---|---|
| `orders/order-worker` | `inventory-api` | `stock:reserve` |
| `reports/report-worker` | `inventory-api` | `stock:read` |
| `billing/invoice-worker` | `billing-api` | `invoice:write` |
| `unknown/default` | `inventory-api` | No permissions granted |

Policies should bind **identity + exact target + scope/action + business conditions**. Never grant all permissions simply because a workload runs in the `prod` namespace or holds a certificate signed by an internal CA.

When calling an API with a Bearer access token, the resource server still must verify:

1. **Signature/JWKS** with allowed algorithms if it is a JWT; never trust claims merely because they parse.
2. **Issuer `iss`** matching the configured Authorization Server; prevent cross-issuer confusion.
3. **Audience `aud`** containing the exact current resource server; never treat an ID token or a token meant for the STS as an API access token.
4. **Lifetime `exp`, `nbf`** and a reasonable bounded clock skew.
5. **Scope/permission** corresponding to the endpoint; add checks on specific objects such as tenant, order ID, or account when needed.
6. **Proof-of-possession binding (`cnf`)** if the token is configured as sender-constrained.
7. **Revocation status** if required by the architecture and supported by a viable mechanism (introspection, denylist, or short token lifetime).

### Resource Server Example with Spring Security

Configuring the issuer URI for a service receiving JWTs issued by the Authorization Server:

```yaml
spring:
  security:
    oauth2:
      resourceserver:
        jwt:
          issuer-uri: https://auth.example.com/
```

**Configuring issuer alone does not replace audience checking.** Illustrative example showing how to additionally require `aud=inventory-api` in a Spring Security application using `NimbusJwtDecoder`:

```java
@Bean
JwtDecoder jwtDecoder() {
    String issuer = "https://auth.example.com/";
    NimbusJwtDecoder decoder =
            (NimbusJwtDecoder) JwtDecoders.fromIssuerLocation(issuer);

    OAuth2TokenValidator<Jwt> standard =
            JwtValidators.createDefaultWithIssuer(issuer);

    OAuth2TokenValidator<Jwt> audience = jwt ->
            jwt.getAudience().contains("inventory-api")
                    ? OAuth2TokenValidatorResult.success()
                    : OAuth2TokenValidatorResult.failure(
                            new OAuth2Error("invalid_token",
                                    "Unexpected token audience", null));

    decoder.setJwtValidator(
            new DelegatingOAuth2TokenValidator<>(standard, audience));
    return decoder;
}
```

This snippet requires imports/bean declarations matching your Spring Security version and only illustrates **JWT validation**. The application must still configure HTTP security, scope authorities, and business authorization checks. Do not use it to validate Kubernetes ServiceAccount tokens directly in an API if that token's issuer/audience was designed **only for the STS**.

## 10. Workload Identity When End Users Are Present: Avoiding Subject Confusion

An S2S call can occur under two models:

**Model A — Pure System Task**

```text
order-worker (identity: workload)
  -- client credentials / STS -->
access token (subject/service identity)
  -- stock:reserve -->
inventory-api
```

There is no end user; the resource server validates the workload and scope, then enforces business policies.

**Model B — Task on Behalf of a User**

```text
Alice -- access token for public API --> orders-api
orders-api (workload identity) + delegation proof from Alice
       -- delegation / token exchange permitted by STS -->
token intended for inventory-api
       -- verify actor + subject + scope + tenant -->
inventory-api
```

In Model B, workload identity answers **which service is acting**, while the user token/context answers **on whose behalf**. When using OAuth 2.0 Token Exchange, the STS can express actor information in the token—for instance, via the `act` claim under a supported delegation model.

**Never treat service-to-service calls as having permission to do anything on a user's behalf.** If Alice only has permission to view orders, the workload must not turn Alice's proof into a token with permission to delete orders or access another tenant. Likewise, never use a workload token as Alice's ID token.

## 11. Token/Certificate Lifecycles and Revocation Mechanisms

Workloads change constantly: Pod restarts, autoscaling, node replacements, image updates, or ServiceAccount permission changes. Credentials should therefore be short-lived and automatically rotatable.

| Stage | What Must Be Handled |
|---|---|
| **Issuance** | Valid attestation, correct issuer/trust domain, specific audience, short lifetime |
| **Usage** | Protect tokens/keys in process and in transit; use TLS/mTLS; never log them |
| **Rotation** | Kubernetes projected tokens and SVIDs auto-update; applications reload tokens/certs before expiry |
| **Caching** | Cache by exact identity, actor, audience, scope, tenant, and policy; TTL must not exceed token lifetime |
| **Revocation** | Distinguish immediate revocation, online status checks, and waiting for credential expiry |
| **Workload teardown** | Revoke permissions in trust policy, block API/network access, and address remaining live credentials |

**Signed JWTs can continue validating offline until expiration**, even right after a Pod is deleted. Deleting a Pod/ServiceAccount does not always guarantee instant JWT invalidation across all verifiers. If rapid revocation is required, select TokenReview/introspection/denylists or very short-lived credentials tailored to system requirements.

**Bearer tokens can be replayed** if stolen even when issuer/audience are valid. Use short lifetimes, narrow audiences, and TLS-protected endpoints to reduce risk; where high protection is needed, apply **sender-constrained access tokens** such as mTLS-bound tokens or DPoP under supported profiles. Key-possession proof must be verified at the actual hop of use; you cannot simply forward a key-bound token to another service and pretend that service holds the key.

mTLS certificates also require handling **rotation, trust bundle updates, and private key compromise**. If a private key is exported and stolen, the SVID can still be abused during its validity period, depending on key-protection and revocation policies.

## 12. Attack Scenario Analysis

### Scenario 1 — Stealing a Pod's Token

A buggy library in `order-worker` leaks the projected token through debug logs. An attacker retrieves the token and attempts to send it to an administrative API.

- **Wrong:** The administrative API only checks the signature and accepts any token from the Kubernetes issuer.
- **Right:** The token has `aud=sts.example.com`, so the administrative API rejects it for wrong audience. The STS checks the exact `issuer + subject + audience` and policy, and never grants administrative permissions to this workload.
- **Limitation:** The attacker could still replay the token to the STS during its validity window if the assertion is a bearer token without additional binding. Protect the workload, lifetime, auditing, and STS policies.

### Scenario 2 — Spoofing a Same-Named Service Account in Another Cluster

A test cluster also has a ServiceAccount `orders/order-worker`, but it is controlled by an attacker.

- **Wrong:** The STS only matches `sub=system:serviceaccount:orders:order-worker`.
- **Right:** The STS verifies the **exact issuer/trust domain**, signature of the trusted issuer, `aud`, and declared workload conditions.

### Scenario 3 — Wildcard IAM Permissions

A trust policy allows any ServiceAccount in the `production` namespace to exchange assertions for a role with database administration rights.

- **Wrong:** Any new Pod in the `production` namespace can implicitly obtain powerful privileges.
- **Right:** Bind specific workload identities to least-privilege roles/targets/scopes, separate service accounts by task, and restrict who can deploy Pods using those identities.

### Scenario 4 — Confused Deputy When Calling on Behalf of a User

A client sends a token permitting only `orders:read` and asks the Gateway/STS to exchange it for a `payments:refund` token.

- **Wrong:** The workload uses its own cloud privileges to obtain an admin token for any client request.
- **Right:** The STS checks the user's authorization source, workload/actor identity, target, scope, and tenant, and rejects the privilege-escalation request.

### Scenario 5 — Trusting the Internal Network Alone

The `inventory-api` service accepts any request from in-cluster IPs and reads `X-Caller: order-worker`.

- **Wrong:** A compromised Pod sends the same header and bypasses authentication.
- **Right:** The API authenticates tokens or mTLS SVIDs and authorizes based on verified identity; network policies act only as an additional defense layer.

## 13. Common Misconfigurations

| Mistake | Why Is It Dangerous? | Remediation |
|---|---|---|
| Letting multiple workloads share the `default` ServiceAccount | Hard to authorize and audit per workload | One ServiceAccount per workload or group sharing a trust boundary |
| Granting IAM roles via overly broad rules | Other Pods can receive out-of-scope privileges | Exact-match issuer/subject/audience; restrict namespaces/roles |
| Reading JWT payloads without verifying signatures | Attackers can forge claims | Verify signature, algorithm, issuer, audience, and expiration |
| Using tokens with Kubernetes API audience for cloud STS | Tokens reused in the wrong context | Use projected tokens with the proper audience |
| Treating Kubernetes RBAC as resource server permissions | Two systems' permissions have no automatic correlation | Configure separate workload -> API scope/action mappings |
| Storing service account tokens in long-lived environment variables | Do not auto-update on rotation; easily logged by mistake | Use file projection and reload over lifecycle |
| Automatically falling back to powerful API keys/secrets when STS fails | Bypasses workload identity controls | Fail closed; bounded error handling and clear observability |
| Letting APIs accept any certificate from an internal CA | Valid certificate from the wrong workload still succeeds | Verify specific SPIFFE ID/subject and policies |
| Checking only scope while ignoring tenant/ownership | Cross-data access becomes possible | Enforce object-level permissions at the resource server |
| Caching access tokens by `aud` alone | Other users/workloads receive the wrong token | Cache key includes subject, actor, scope, tenant, audience, and policy |

## 14. End-to-End Testing

Testing must observe **workload proof**, **STS token-issuance decisions**, and **API authorization results**. Never use production tokens in commands, logs, or echo services.

| Test Case | Expected Result |
|---|---|
| `orders/order-worker` presents valid assertion with `aud=sts.example.com` | STS validates and issues `aud=inventory-api` token with minimal scope |
| Expired assertion, invalid signature, or wrong issuer | STS rejects; no access token issued |
| Same-named ServiceAccount from another cluster | Not recognized as an authorized workload |
| Token from `orders/order-worker` requests `billing-admin` | STS rejects out-of-policy target/scope |
| `default` Pod uses its own token | Cannot claim `order-worker` permissions |
| Token issued for `inventory-api` calls `payments-api` | Payments rejects due to mismatched audience |
| Kubernetes token used directly at an API trusting only an OAuth issuer | API rejects due to wrong issuer/audience/token type |
| Pod deleted or workload permissions revoked | Per design: block new issuance, enforce revocation/binding if required |
| Certificate with wrong SPIFFE ID from the same trust bundle | API rejects because workload identity is not in the allowlist |
| Two workloads with same aud/scope call concurrently | Do not share cached tokens across wrong identities |
| STS timeout or JWKS unreachable | Do not skip authentication; return observable errors |
| Application logs and traces | Contain no assertions, access tokens, certificate private keys, or secrets |

For test runs, use a test workload with read-only policies or mock permissions. Log telemetry such as `route`, `audience`, appropriately hashed/categorized `principal_id`, policy decisions, error codes, and trace IDs; **never log raw tokens**, especially `Authorization` headers and ServiceAccount token file contents.

Distinguish error types: **401** generally applies to missing or invalid authentication; **403** when the principal is authenticated but lacks permission; **5xx** or another appropriate status when the STS/token issuer fails. Never turn an STS timeout into a “temporarily accepted” token.

## 15. Secure Deployment Checklist

1. **Establish explicit identities:** define each service's workload/namespace/ServiceAccount or SPIFFE ID; avoid shared accounts.
2. **Build the trust chain:** document who authenticates workloads, which issuers are trusted, and how signatures/certificates and trust domains are verified.
3. **Bind audiences at every hop:** assertions sent to the STS differ from access tokens meant for APIs; every receiver validates its own audience.
4. **Enforce least privilege:** map identity -> target resource -> scope/action/tenant; never infer permissions from internal networking alone.
5. **Define user delegation model:** distinguish standalone service execution from services acting on behalf of a user.
6. **Manage lifecycles:** short-lived tokens/SVIDs, reload upon rotation, bounded caching, and appropriate revocation mechanisms.
7. **Protect secrets:** TLS/mTLS, never commit/log tokens or keys, restrict read permissions on projected volumes and secrets.
8. **Test failure modes:** issuer/subject/audience mismatches, stolen tokens, wildcard permissions, cross-tenant access, and Gateway bypasses.
9. **Monitor STS and resource servers:** token issuance rates, 401/403 responses, timeouts, policy denials, certificate/token rotation, and per-workload audits.
10. **Clarify incident procedures:** narrow trust policies, disable compromised workloads, rotate keys/credentials, and address still-valid tokens.

**Core principle:** Workload identity provides a way to verify *which service is actually calling*, while OAuth access tokens, mTLS, and policies decide *what that service can do*. A secure system requires **trustworthy identity proof**, **purpose-specific audience/scope**, **least privilege**, and **a controlled token lifecycle**.

### Standards for Further Reading

- [RFC 6749 — OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): OAuth clients, token endpoints, and the client credentials grant.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): transmitting and protecting Bearer access tokens.
- [RFC 7523 — JWT Profile for OAuth 2.0 Client Authentication and Authorization Grants](https://www.rfc-editor.org/rfc/rfc7523): JWT bearer assertions.
- [RFC 8693 — OAuth 2.0 Token Exchange](https://www.rfc-editor.org/rfc/rfc8693): subject tokens, actor tokens, audience/resource, and issuing new tokens.
- [RFC 8725 — JSON Web Token Best Current Practices](https://www.rfc-editor.org/rfc/rfc8725): validating JWTs, preventing token confusion, and proper audience usage.
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705): mTLS client authentication and sender-constrained tokens.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): OAuth 2.0 security recommendations.
- [Kubernetes — Service Accounts](https://kubernetes.io/docs/concepts/security/service-accounts/): managing ServiceAccount identities and tokens.
- [Kubernetes — Projected Volumes](https://kubernetes.io/docs/concepts/storage/projected-volumes/): ServiceAccountToken projection, audience, lifetime, and rotation.
- [SPIFFE — Workload Identity Overview](https://spiffe.io/docs/latest/spiffe-about/overview/): SPIFFE IDs, SVIDs, trust domains, and service-to-service applications.
