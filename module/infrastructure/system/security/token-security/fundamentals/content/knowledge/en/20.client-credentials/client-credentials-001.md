# Machine-to-machine token request

## 1. Opening scenario: one service needs to call another service

An e-commerce platform has a scheduled `inventory-sync` service. Every few minutes, it reads inventory data from the Inventory API to update reports. This is **machine-to-machine (M2M)**: software calling software, **without a user opening a browser, logging in, or clicking consent on every call**.

The engineering team considers three approaches:

1. Embedding a static API key in the source code and sending it forever.
2. Obtaining an administrator's access token and sharing it across all batch jobs.
3. Registering `inventory-sync` as an OAuth 2.0 confidential client, authenticating the service at the authorization server, and requesting an **access token with only the `inventory:read` permission for the Inventory API**.

The third approach can be implemented using the **OAuth 2.0 Client Credentials Grant**. This flow is typically appropriate when a service needs to use **the client/workload's own permissions** or pre-configured permissions based on a trust relationship with the authorization server (AS).

An illustrative token request:

```http
POST /token HTTP/1.1
Host: auth.example.com
Authorization: Basic <base64_of_form_encoded_client_id_colon_secret>
Content-Type: application/x-www-form-urlencoded
Accept: application/json

grant_type=client_credentials&scope=inventory%3Aread
```

The AS authenticates the client, evaluates policy, and may return:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{
  "access_token": "<opaque_or_jwt_access_token>",
  "token_type": "Bearer",
  "expires_in": 300,
  "scope": "inventory:read"
}
```

The service uses the access token to call the **Inventory API**, without sending the client secret to the business API:

```http
GET /inventory/summary HTTP/1.1
Host: inventory-api.example.com
Authorization: Bearer <access_token>
Accept: application/json
```

> **Core idea:** In M2M, **the client is authenticated at the token endpoint** to obtain a token; **the resource server verifies the access token and authorizes the workload when the token is used**. There is no default end-user, and `client_id` does not automatically imply administrative privileges or prove that the current API caller still possesses the client secret.

This lesson belongs to the **Client credentials** chapter in the `SECURITY_TOKEN_SECURITY_FUNDAMENTALS` module. The content connects token issuance–verification–storage–revocation with JWT/opaque tokens, audience, scope, OAuth 2.0/OIDC, and preventing token theft or replay.

## 2. Learning objectives

After this lesson, you should understand:

1. How to distinguish **M2M**, **client credentials grant**, OAuth client authentication, and user-delegated authorization.
2. What an M2M client needs to register at the authorization server and that it sends requests to the **token endpoint**, not the authorization endpoint.
3. How to construct `grant_type=client_credentials` properly with **HTTP POST + `application/x-www-form-urlencoded`**.
4. How to compare `client_secret_basic`, private-key JWT, and mutual TLS (mTLS) at the client authentication boundary.
5. How to inspect the token response, `scope`, `audience/resource`, expiration, and the meaning of `sub`/`client_id`.
6. How to call a resource server using a bearer or sender-constrained access token according to the profile, without sending a client secret or refresh token to the wrong place.
7. How to design secret storage, credential rotation, access token caching, concurrent request handling, and protocol error handling.
8. How to properly handle cases where work is **performed on behalf of a user**, which does not automatically become a client credentials flow.
9. How to prevent token theft/replay, overly broad permissions, and tenant boundary confusion.
10. How to test end-to-end from the AS to the resource server with multiple clients, scopes, audiences, and token profiles.

## 3. Roles appearing in an M2M flow

OAuth 2.0 defines four functional roles:

| Role | In the M2M example | Responsibility |
| --- | --- | --- |
| **Client** | `inventory-sync` | Proves application identity and requests an access token |
| **Authorization server (AS)** | `https://auth.example.com` | Authenticates the client, checks the grant, and issues a least-privilege token |
| **Resource server (RS)** | Inventory API | Verifies the access token, audience, scope, and data policy |
| **Resource owner** | The authority over the protected resource | In the client credentials grant, permissions are pre-arranged with the AS or the client acts on its own behalf; there is no interactive user authorization step |

A **workload** is an executing piece of software or process (service, job, daemon, container). An **OAuth client** is an entity registered with the AS, having a `client_id` and an appropriate authentication method. Depending on the architecture, a workload may have its own OAuth client registration or multiple instances may share the same registration.

### 3.1. Machine-to-machine is not necessarily always client credentials

M2M is a **communication pattern** between machines; `client_credentials` is **one type of OAuth grant**.

Other scenarios also involve server-to-server communication but use different authorization models:

- A backend calls an API **on behalf of a user** with a token delegated in the Authorization Code flow.
- Service A exchanges a user token for a token intended for Service B using **OAuth 2.0 Token Exchange** when supported by the AS.
- A workload uses **workload identity federation** to authenticate the client and then receive an OAuth token.
- Service-to-service uses mTLS or a custom protocol instead of OAuth if the trust boundary and product do not use OAuth.

**Do not automatically classify every request without a browser as `client_credentials`**. You must determine **whether the permissions belong to the service itself or are delegated from a user**.

### 3.2. Client Credentials Grant is for confidential clients only

According to RFC 6749 §4.4, the client credentials grant **MUST only be used by confidential clients**.

A **confidential client** is capable of protecting its credentials or using a client authentication mechanism appropriate for the AS per its registration. For example: a backend with a secret vault, a workload provisioned with a private key, or a service with an mTLS certificate.

**Public clients** such as pure JavaScript SPAs and many native apps cannot treat a client secret packaged in code as a trustworthy secret. They **should not** use client credentials to self-issue server-to-server permissions with a hardcoded secret inside a frontend/mobile binary.

## 4. Full diagram: requesting a token and calling the API

```mermaid
sequenceDiagram
    participant J as inventory-sync (OAuth client)
    participant V as Secret vault / workload identity
    participant AS as Authorization Server
    participant API as Inventory API
    J->>V: Retrieve client credential per workload permission
    V-->>J: Secret or signing capability/certificate
    J->>AS: POST /token; grant_type=client_credentials
    AS->>AS: Authenticate client; check grant/scope/resource/policy
    AS-->>J: Access token + token_type + expires_in
    J->>J: Cache token by client/scope/audience and TTL
    J->>API: GET /inventory/summary; Bearer access token
    API->>API: Verify issuer/audience/exp/scope + workload policy
    API-->>J: 200 and data if permitted
    Note over J,AS: When the token is near expiration, the client requests a new token at /token
```

**There is no**:

- Browser redirect to `/authorize`.
- Authorization code.
- PKCE `code_verifier`/`code_challenge`.
- OIDC login consent for an end-user in this grant.
- End-user session or OIDC ID token merely because an access token exists.
- Refresh token as a default requirement.

For client credentials, the client obtains a token directly at the **token endpoint** after authenticating and being authorized by policy.

## 5. Preparation before sending a token request

An M2M client requires a **client registration** and contract with the AS. Commonly required details:

| Component | Example | Meaning |
| --- | --- | --- |
| Trusted issuer | `https://auth.example.com` | AS authorized to issue tokens |
| Token endpoint | `https://auth.example.com/token` | URL receiving `client_credentials` |
| Client ID | `inventory-sync-prod` | OAuth client identifier; **not a secret** |
| Client authentication method | `client_secret_basic` or `private_key_jwt`/mTLS | How the AS authenticates the client |
| Client credential | Secret, private key, or workload certificate/key | Must be protected |
| Allowed grant | `client_credentials` | Client is permitted to request this grant type |
| Allowed scopes | `inventory:read` | Scopes that may be granted to the client |
| Allowed resource/audience | Inventory API | Limits where the access token can be used |
| Token format/profile | JWT access token or opaque | How the RS verifies the token |
| Token lifetime | e.g., 300 seconds | Security/performance target |
| Credential rotation policy | Periodic key/secret rotation or on exposure | Client identity lifecycle |

**Registration must be controlled by the AS or a trusted management system**. A caller must not be allowed to arbitrarily create `client_id=admin-service` or request `scope=admin` and have the AS accept it by default.

### 5.1. Separate clients by service and environment

Do not share one "company-wide" client secret across all services.

Design example:

```text
inventory-sync-dev
  issuer: auth-dev.example.com
  scope: inventory:read
  resource: inventory-api-dev

inventory-sync-staging
  issuer: auth-staging.example.com
  scope: inventory:read
  resource: inventory-api-staging

inventory-sync-prod
  issuer: auth.example.com
  scope: inventory:read
  resource: inventory-api-prod
```

This enables revocation, auditing, and permission evaluation per service/environment without accidentally handing a production token to a development job.

### 5.2. Specific policy for the target resource is required

One AS may serve multiple APIs:

```text
Inventory API: https://inventory-api.example.com
Orders API:    https://orders-api.example.com
Payments API:  https://payments-api.example.com
```

The `inventory-sync` client only needs the Inventory API. The fact that it authenticates successfully **does not grant it permission to call every resource server sharing the same issuer**. Resource/audience must be agreed upon in advance between the AS and RS.

## 6. Token request syntax per RFC 6749

### 6.1. HTTP POST with form body

Standard flow:

```http
POST /token HTTP/1.1
Host: auth.example.com
Authorization: Basic <client_authentication_value>
Content-Type: application/x-www-form-urlencoded
Accept: application/json

grant_type=client_credentials&scope=inventory%3Aread
```

- `grant_type=client_credentials`: **required** for this grant.
- `scope`: **optional** per OAuth 2.0; the AS defines the default scope and policy if the client omits it.
- `Authorization`: example of **client authentication** via Basic; not a bearer access token.
- HTTPS/TLS: protects credentials and the token response over the network.
- `Content-Type`: the body is `application/x-www-form-urlencoded`, not arbitrary JSON unless the AS publishes a specific extension.

**Do not send the client secret in the query string**:

```text
WRONG:
GET /token?grant_type=client_credentials&client_secret=<secret>
```

URLs/queries risk appearing in access logs, caches, proxies, telemetry, and history. Furthermore, this grant uses HTTP POST per the standard.

### 6.2. What does the `scope` field mean?

Suppose the client requests:

```text
scope=inventory:read
```

The AS evaluates:

- Does the client registration permit `inventory:read`?
- Is the client locked or is its credential revoked?
- Is this scope valid for the intended resource?
- Does organizational/tenant policy allow the workload to access the data?
- How was this permission pre-authorized for the grant/client?

**Requested scope** is not **granted scope**. The token response may contain a narrower scope if the AS supports/allows downscoping. Do not skip policy checks just because the request contains only one scope.

### 6.3. Resource Indicators when supported by the AS

Per RFC 8707, the client can use the `resource` parameter to indicate the target resource:

```http
POST /token HTTP/1.1
Host: auth.example.com
Authorization: Basic <client_authentication_value>
Content-Type: application/x-www-form-urlencoded

grant_type=client_credentials&scope=inventory%3Aread&resource=https%3A%2F%2Finventory-api.example.com
```

`resource` **is not a mandatory parameter in every deployment**. Only send it if the AS/registration/profile supports it. The AS must validate the proposed resource; do not blindly copy `resource` into the `aud` claim if policy forbids it.

Do not send:

```text
resource=https://payments-api.example.com
scope=payments:refund
```

from a client authorized only to read inventory and expect the AS to grant permissions simply because those two parameters are in the token request.

### 6.4. Form encoding differs from JSON encoding

The form body requires proper percent-encoding. For example:

```text
scope input: inventory:read
encoded:     inventory%3Aread

resource input: https://inventory-api.example.com
encoded:        https%3A%2F%2Finventory-api.example.com
```

When writing an HTTP client manually, use an encoder designed for **form parameters**. Do not concatenate unescaped strings containing `&`, `=`, `+`, or `%`, to avoid misparsing or parameter pollution on the server.

**Do not arbitrarily URL-decode access tokens or client secrets** after they have already been received in their proper context; credentials must be matched verbatim.

## 7. Client authentication: authenticating the client before issuing a token

For the client credentials grant, the AS must authenticate the client using its registered method.

**Three common options**:

| Mechanism | What does the client prove? | Suitable for | Warnings |
| --- | --- | --- | --- |
| `client_secret_basic` | Knowledge of the confidential client's shared secret | Backends with a secret store and TLS | Base64 **does not encrypt** the secret; must use TLS and protect the secret |
| `private_key_jwt` | Possession of signing authority for a client assertion using a registered private key | Workloads with proper key management | Must verify `aud`, expiration, `iss/sub`, signature, and protect against assertion replay |
| mTLS client authentication | Possession of the private key for a client certificate trusted by the AS | Service-to-service/gateways supporting client certs | Must verify certificate binding, trust, and key operations |

The AS may support other methods per metadata/registration. Do not randomly retry all authentication methods when one method fails.

### 7.1. `client_secret_basic`

HTTP Basic sends a Base64-encoded string in the `Authorization` header:

```http
Authorization: Basic <base64_value>
```

Per RFC 6749 §2.3.1, `client_id` and `client_secret` must be **individually form-encoded according to `application/x-www-form-urlencoded`** before joining with `:` and Base64-encoding. Individual encoding is critical if the ID/secret contains `:`, `+`, `%`, or special characters.

Conceptual logic:

```text
encodedId     = formEncode(clientId)
encodedSecret = formEncode(clientSecret)
credentials   = encodedId + ":" + encodedSecret
basicValue    = BASE64(UTF8(credentials))
Authorization = "Basic " + basicValue
```

**Basic does not encrypt credentials**. Anyone who can read the header can Base64-decode it. Security relies on TLS, endpoint protection, secret policies, and logging hygiene. Never place real client secrets or `Authorization` headers in documentation, CI logs, or error telemetry.

### 7.2. Why not put the client secret in the request body arbitrarily?

RFC 6749 allows an AS to support body parameter authentication using `client_id` and `client_secret` in certain cases, but regards it as **not recommended** compared to HTTP Basic when the client can use Basic.

Body authentication can cause secrets to leak into request-body logging/tracing. More importantly, use **only the single authentication method per registration**; do not send both Basic and a body secret redundantly, which causes ambiguity.

### 7.3. Private-key JWT / client assertion

With `private_key_jwt`, the client creates a short-lived JWT assertion signed by a private key registered/trusted per the profile. The token endpoint may receive:

```http
POST /token HTTP/1.1
Host: auth.example.com
Content-Type: application/x-www-form-urlencoded

grant_type=client_credentials&scope=inventory%3Aread&client_assertion_type=urn%3Aietf%3Aparams%3Aoauth%3Aclient-assertion-type%3Ajwt-bearer&client_assertion=<signed_client_assertion>
```

Illustrative JWT assertion showing **claims**, not a signed assertion:

```json
{
  "iss": "inventory-sync-prod",
  "sub": "inventory-sync-prod",
  "aud": "https://auth.example.com/token",
  "iat": 1900000000,
  "exp": 1900000060,
  "jti": "random-unique-assertion-id"
}
```

In a typical client authentication profile:

- `iss` and `sub` identify the client as required by the AS/profile.
- `aud` must match the audience **required by the AS for client assertions**, which may be the token endpoint or an identifier per metadata/profile; **do not guess**.
- `exp` is short; also validate `nbf`/`iat` when used/required by the AS.
- `jti` helps prevent replay if the AS maintains replay detection.
- The AS must verify the signature using the public key registered for the **exact client**, without trusting arbitrary `jwk`/`jku` values supplied by an attacker.
- The client must protect the private key (secret manager, KMS/HSM, or equivalent mechanism).

**A client assertion is not an access token.** It is proof for the AS to authenticate the client at the token endpoint.

### 7.4. mTLS client authentication

With mTLS (RFC 8705), the AS authenticates the client using its client certificate and private key via a protected TLS handshake.

Key points to watch:

1. The certificate identity must be bound to the **exact client registration** and the authentication method configured on the AS.
2. If a gateway/ingress terminates TLS, the path forwarding certificate information to the AS must have a clear **trust boundary**; do not trust an `X-Client-Cert` header sent directly by an Internet client.
3. The AS must know when a certificate expires, is revoked, or is replaced.
4. mTLS client authentication **does not automatically mean** the access token is bound to the cert; that is a separate sender-constraining option, if applied.

### 7.5. Client authentication ≠ token binding

Separate the two points in time:

```text
At /token:
  Client proves credential -> AS issues access token

At Inventory API:
  Caller presents access token -> RS verifies token
  If bearer token: anyone holding the token can attempt to use it
  If sender-constrained token: caller must also prove possession of the key/cert
```

The fact that the client presented the right secret at the token endpoint **does not automatically protect a bearer access token from being copied**. If the threat model requires preventing token replay, apply DPoP/mTLS-bound tokens per the profile and verify the proof at the resource server.

## 8. Steps the authorization server must perform

A token endpoint must not issue a token immediately upon seeing `grant_type=client_credentials`.

Typical workflow:

1. **Validate HTTPS and request format**: POST method, content type, body size, duplicate parameters, and inputs per RFC/profile.
2. **Authenticate the confidential client** using its registered method.
3. **Check client status**: active, credential not suspended/revoked, permitted to use the `client_credentials` grant.
4. **Determine the resource/audience** the client is allowed to call per metadata and policy.
5. **Validate requested scopes** against allowed scopes and current policy.
6. **Determine the workload principal**, tenant/project/pre-configured permission basis — do not fabricate a fake end-user.
7. **Apply appropriate TTL, token format, token type, and proof binding**; minimize claims and permissions.
8. **Issue a managed JWT/opaque access token** with issuer/audience/expiry and client context matching the profile.
9. **Write minimal audit logs** without storing raw secrets/tokens.
10. **Return the OAuth response** with cache policies that protect credentials.

```mermaid
flowchart TD
    A["POST /token: client_credentials"] --> B{"Valid request and client authentication?"}
    B -- "No" --> E1["OAuth error: invalid_client / invalid_request"]
    B -- "Yes" --> C{"Client allowed to use grant?"}
    C -- "No" --> E2["unauthorized_client"]
    C -- "Yes" --> D{"Scope/resource within policy?"}
    D -- "No" --> E3["invalid_scope or appropriate policy error"]
    D -- "Yes" --> F{"Client/grant/tenant still active?"}
    F -- "No" --> E4["Deny"]
    F -- "Yes" --> G["Select audience, TTL, scopes, claims, and token binding"]
    G --> H["Issue access token and return OAuth JSON"]
```

**Not every policy rejection shares the same error code**. Error codes must follow the AS's OAuth contract. The diagram illustrates logical branches only.

### 8.1. Default policy when the client omits scope

RFC 6749 allows omitting `scope`. However, the AS **must not infer that "no scope means grant everything"**.

Possible policies include:

- A narrow default scope defined for the client.
- Rejecting the request if the AS requires the client to specify scope.
- Issuing a token that only carries identification/access rights for a specific resource per contract.

Behavior must be explicit and tested. Implicitly broad default scopes are a privilege escalation risk.

## 9. Access token response: which fields matter?

Example response:

```json
{
  "access_token": "<signed_jwt_or_opaque_value>",
  "token_type": "Bearer",
  "expires_in": 300,
  "scope": "inventory:read"
}
```

| Field | Role | Notes |
| --- | --- | --- |
| `access_token` | Credential issued to the client | Must be protected, never logged |
| `token_type` | Token usage scheme, e.g., `Bearer` or another profile | Client must follow the exact scheme |
| `expires_in` | Validity lifetime in seconds per the response | Used to compute cache TTL with a margin |
| `scope` | Actual scope granted when the response needs to express it | Do not assume it matches every requested scope |
| `refresh_token` | Credential to request a new AT, if issued per grant/profile | **Usually absent** with client credentials |

### 9.1. Is there a refresh token in client credentials?

RFC 6749 §4.4.3 states **"A refresh token SHOULD NOT be included"** in the response of a client credentials grant.

This means:

- **By default, do not expect a refresh token** for this flow.
- When an access token is about to expire, the confidential client typically **re-authenticates at the token endpoint to request a new access token**.
- If an AS has a special extension/policy that issues a refresh token, scrutinize the rationale, protection, and compatibility; do not treat it as standard default behavior.
- Do not fabricate a `refresh_token` in client code when the AS does not issue one.

Client credentials already has a **client authentication mechanism** to obtain new tokens; there is no need to share a long-lived refresh credential just to avoid re-authenticating the client.

### 9.2. Is there an ID token?

No user performs an OpenID Connect login in this grant, so **client credentials does not automatically issue an end-user OIDC ID token**. A workload access token does not prove an authenticated user and does not replace an OIDC session.

If the system needs to know **which user** approved a transaction, it must use an authorization model with an appropriate user/actor, rather than injecting `user_id=admin` into a client credentials token.

## 10. JWT access token for workloads

The AS may issue a JWT access token according to a profile agreed upon by the AS and RS. Example payload:

```json
{
  "iss": "https://auth.example.com",
  "sub": "inventory-sync-prod",
  "aud": "https://inventory-api.example.com",
  "client_id": "inventory-sync-prod",
  "iat": 1900000000,
  "exp": 1900000300,
  "jti": "at-random-id",
  "scope": "inventory:read"
}
```

**This is an illustrative payload only**, not a signed JWS. A JWT access token per **RFC 9068** has additional requirements on the JOSE header, claims/profile, and validation that must be followed.

### 10.1. `sub` and `client_id` in M2M

In a grant without a resource owner such as client credentials:

- `client_id` identifies the OAuth client issued the token per the profile.
- `sub` describes the token subject per the issuer/profile; in many M2M profiles, it represents the client/workload.
- In the RFC 9068 JWT access token profile, `sub` in cases without a resource owner is guided to reflect the application/client identifier, with detailed semantics defined by the profile.

**Do not infer that `sub` is always an end-user**. Nor infer that `sub == client_id` means every such token is a client credentials grant. The resource server needs an **explicit principal type and token profile model**, rather than guessing from a string.

### 10.2. `aud` restricts the resource server

The Inventory API must require the token to have the expected audience:

```text
expected_audience = https://inventory-api.example.com
```

A token with `aud=https://payments-api.example.com` **must not** be accepted by the Inventory API even if its signature and issuer are valid. This reduces the risk of **token redirect/confused deputy** and a bearer token being used at the wrong service.

An AS issuing tokens for multiple APIs must enforce a resource/audience policy. **Do not assume every token from the same issuer works at every RS**.

### 10.3. `scope` is not enough to authorize individual resources

A token with `inventory:read` only states the granted scope for an action. The RS may still need to check:

- Is this client/workload allowed to read that specific warehouse?
- Which tenant does that warehouse belong to?
- Has the batch job been suspended in operations?
- What state is the resource in?
- Are there region/environment restrictions?

An access token is an **input to authorization**, not unlimited permission to view all data.

### 10.4. `iat`/`exp` do not guarantee current state

A token with a valid `exp` can still hold stale permissions if the service was disabled after issuance. When rapid access termination is needed, the RS or AS must have a solution via **revocation, introspection, denylist, version, or policy lookup** with appropriate freshness.

Do not solve the problem by making tokens live for a very long time just to reduce calls to `/token`.

## 11. Opaque access tokens and introspection

The AS may also issue an opaque token, for example:

```text
access_token = "random-high-entropy-opaque-value"
```

The client does not need to decode the token. The resource server can look up its status via **OAuth 2.0 Token Introspection (RFC 7662)**.

Illustrative introspection response:

```json
{
  "active": true,
  "iss": "https://auth.example.com",
  "aud": "https://inventory-api.example.com",
  "client_id": "inventory-sync-prod",
  "sub": "inventory-sync-prod",
  "scope": "inventory:read",
  "exp": 1900000300
}
```

Fields other than `active` depend on the AS/profile. The RS may only trust introspection responses from an **authenticated/protected endpoint and connection**, and must check audience, scope, client context, type, and applicable policy.

**`active: true` does not mean every action is allowed**; the RS must still check resource and workload policies. Introspection responses may be cached, so the design must account for revocation lag and permission freshness.

### 11.1. JWT vs opaque in M2M

| Criterion | JWT access token | Opaque access token |
| --- | --- | --- |
| How the RS verifies | Typically verifies signature and claims locally | Typically introspection/trusted lookup |
| Content readable by client | JWS payload is usually readable if unencrypted | Cannot be self-interpreted |
| Size | Can be large if many claims are included | Can be short if the AS chooses a short handle |
| Revocation | Needs short TTL/denylist/version/supplementary introspection to block early | Can be reflected via the AS, though dependent on caching |
| Choice | Based on system and threat model | Based on system and threat model |

**Do not assume JWT is always better than opaque** because "no DB is needed," or that opaque is always safer because "it cannot be read." Both require proper audience/scope verification and token protection.

## 12. Calling the resource server properly

### 12.1. Bearer access token

With a token response of `"token_type":"Bearer"`, the client typically calls:

```http
GET /inventory/summary HTTP/1.1
Host: inventory-api.example.com
Authorization: Bearer <access_token>
Accept: application/json
```

Key points:

- Use **HTTPS/TLS**.
- The token must target the right audience/resource.
- Do not send the client secret in headers/bodies to the business API.
- Do not send a refresh token to the resource server.
- Do not place the bearer access token in the query string to "debug" or bypass header restrictions.
- Do not log the `Authorization` header, raw JWT, opaque token, or client credential.
- Do not forward a bearer token to another API when `aud` does not match.
- Do not treat a 200 response from one API as proof that the token works at all APIs.

### 12.2. What must the RS check?

```mermaid
flowchart TD
    A["Inventory API receives request"] --> B{"Access token matches profile/format?"}
    B -- "No" --> X401["401 / invalid_token"]
    B -- "Yes" --> C{"Signature or introspection valid?"}
    C -- "No" --> X401
    C -- "Yes" --> D{"Issuer, audience, exp/nbf valid?"}
    D -- "No" --> X401
    D -- "Yes" --> E{"Sender proof valid if token is bound?"}
    E -- "No" --> X401
    E -- "Yes" --> F{"Scope sufficient for endpoint?"}
    F -- "No" --> X403["403 / insufficient_scope"]
    F -- "Yes" --> G{"Workload/client and resource policy permit?"}
    G -- "No" --> X403
    G -- "Yes" --> H["Execute business logic, audit minimal data"]
```

The diagram illustrates layering only. Actual errors and check locations depend on the auth middleware/profile; for instance, sender-constrained tokens have specific challenges per RFC.

### 12.3. Client authentication must not be passed to the RS

Wrong:

```http
GET /inventory/summary HTTP/1.1
Host: inventory-api.example.com
Authorization: Basic <oauth_client_secret>
```

If an API is designed to accept OAuth access tokens, it should not accept an OAuth client secret in place of an access token. Doing so **expands where long-lived credentials are stored/checked** and breaks audience/scope policies.

## 13. Java 17 example: calling the token endpoint with HTTP Client

Below is an **illustrative** example using Java `java.net.http.HttpClient` to send a client credentials request with `client_secret_basic` and read the token response using Jackson.

The example assumes:

- The secret has been provisioned from a secure secret source into a runtime configuration variable.
- The token endpoint and issuer are statically configured per environment.
- The client is authorized for `inventory:read`.
- The project includes Jackson Databind; this is **not complete production OAuth framework code**.

```java
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import java.net.URI;
import java.net.URLEncoder;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.time.Duration;
import java.util.Base64;

public final class ClientCredentialsExample {

    private static final URI TOKEN_ENDPOINT =
            URI.create("https://auth.example.com/token");
    private static final ObjectMapper JSON = new ObjectMapper();

    private static String form(String value) {
        return URLEncoder.encode(value, StandardCharsets.UTF_8);
    }

    // RFC 6749 §2.3.1: form-encode ID and secret SEPARATELY before Basic.
    private static String basicAuth(String clientId, String clientSecret) {
        String credentials = form(clientId) + ":" + form(clientSecret);
        return "Basic " + Base64.getEncoder().encodeToString(
                credentials.getBytes(StandardCharsets.UTF_8));
    }

    public static String requestAccessToken(
            HttpClient client,
            String clientId,
            String clientSecret) throws Exception {

        String body = "grant_type=client_credentials"
                + "&scope=" + form("inventory:read")
                + "&resource="
                + form("https://inventory-api.example.com");

        HttpRequest request = HttpRequest.newBuilder(TOKEN_ENDPOINT)
                .timeout(Duration.ofSeconds(10))
                .header("Content-Type", "application/x-www-form-urlencoded")
                .header("Accept", "application/json")
                .header("Authorization", basicAuth(clientId, clientSecret))
                .POST(HttpRequest.BodyPublishers.ofString(
                        body, StandardCharsets.UTF_8))
                .build();

        HttpResponse<String> response = client.send(
                request,
                HttpResponse.BodyHandlers.ofString(StandardCharsets.UTF_8));

        // DO NOT log raw response body because it may contain an access token.
        if (response.statusCode() != 200) {
            throw new IllegalStateException(
                    "Token endpoint rejected the request; status="
                    + response.statusCode());
        }

        JsonNode parsed = JSON.readTree(response.body());
        String tokenType = parsed.path("token_type").asText();
        String accessToken = parsed.path("access_token").asText();

        if (!"Bearer".equalsIgnoreCase(tokenType)
                || accessToken.isEmpty()) {
            throw new IllegalStateException(
                    "Unexpected token response format/type");
        }

        return accessToken;
    }

    public static void main(String[] args) throws Exception {
        String clientId = System.getenv("OAUTH_CLIENT_ID");
        String clientSecret = System.getenv("OAUTH_CLIENT_SECRET");
        if (clientId == null || clientSecret == null) {
            throw new IllegalStateException("OAuth credential not configured");
        }

        HttpClient httpClient = HttpClient.newBuilder()
                .connectTimeout(Duration.ofSeconds(5))
                .followRedirects(HttpClient.Redirect.NEVER)
                .build();

        String token = requestAccessToken(httpClient, clientId, clientSecret);

        // In a real app: cache safely by expires_in,
        // scope, audience, issuer, and binding; do not print the token.
        System.out.println("Access token received (value not logged).");
    }
}
```

**Limitations and additional requirements:**

1. The client must verify the **trusted token endpoint** configuration; do not accept arbitrary URLs from external requests.
2. The example uses environment variables for simplicity. Production should prefer **secret manager/workload identity** and evaluate risks of env var exposure via process diagnostics, crash dumps, or container permissions.
3. The example only accepts `Bearer`; if the AS issues a DPoP-bound token, handle the proof and binding rather than arbitrarily renaming the token type.
4. Assumes the AS supports `resource` (RFC 8707); omit this parameter if the deployment does not support it, relying instead on trusted audience policy.
5. Does not fully validate every token response field, OAuth JSON errors, `expires_in`, `scope`, `Cache-Control`, JSON size limits, or schema validation.
6. Does not handle token caching, client credential rotation, concurrency, rate limits, or retries.
7. The secret is a `String` in JVM memory, which cannot be guaranteed to be zeroed immediately; consider memory protection, dumps, and observability.
8. `HttpClient` verifies TLS certificates by default per the environment; do not disable certificate verification to "make it work" when misconfigured.
9. **Do not hand-roll crypto parsers/JWT validators using substring**; use vetted security libraries/frameworks.
10. **If receiving a raw token in JavaScript/frontend is unnecessary**, place the token request in a server-side confidential client and never expose the secret to the browser.

### 13.1. Calling the Inventory API with the received token

Additional snippet:

```java
HttpRequest apiRequest = HttpRequest.newBuilder(
        URI.create("https://inventory-api.example.com/inventory/summary"))
        .header("Authorization", "Bearer " + accessToken)
        .header("Accept", "application/json")
        .GET()
        .build();

HttpResponse<String> apiResponse = httpClient.send(
        apiRequest,
        HttpResponse.BodyHandlers.ofString());

// Do not include the Authorization header or accessToken in logs/tracing.
```

This snippet **depends on** existing `accessToken` and `httpClient` variables within a valid method; it is not a standalone compilable Java file. The resource server must validate the token and authorize the request. When calling another API, **do not reuse the Inventory token if the audience does not match**.

## 14. Client secret lifecycle: never let credentials live forever

### 14.1. Where to store credentials?

Options depending on the platform:

- **Secret manager/vault** with IAM, auditing, rotation, and per-workload access control.
- **KMS/HSM** if using private keys/client assertions.
- **Workload identity federation** to exchange machine identity proof for short-lived credentials/tokens, if supported by the AS.
- **mTLS key store** managing certificates/private keys and certificate lifecycles.
- Permission-controlled Kubernetes secrets/configuration, with encryption at rest when feasible, restricting which service accounts have read access.

Do not store plaintext client secrets in:

```text
git repository
application.yml committed to source control
frontend JavaScript bundle
container image build ARG / Dockerfile layer
CI job logs
URL/query string
exception stack trace, metrics labels, tracing spans
developer chat, ticket, or screenshot
```

No storage location is absolutely secure. File/process/container permissions, environment separation, secret export permissions, and logging hygiene determine real-world risk.

### 14.2. Rotating secrets/keys

An operational plan:

1. Register a new credential or new key version for the exact client.
2. Have the AS accept both the old and new credentials **during a controlled transition window** if the product allows it.
3. Deploy the workload using the new credential via the secret manager.
4. Monitor whether token requests are still using the old credential **without logging secrets**.
5. Revoke the old credential after confirming cutover.
6. If exposure is suspected, revoke early, assess issued access tokens, and handle per incident policy.

**Rotating a client secret does not automatically invalidate previously issued JWT access tokens immediately**. Depending on the AS/RS, tokens may remain usable until expiration unless the system enforces a denylist, introspection, session, or client status check.

### 14.3. Separate credentials by permissions and environment

A `payments-refund-worker` should not share the same `client_id`/secret as a `reporting-readonly-worker`. Separating identities enables:

- Targeted revocation.
- Clear caller auditing.
- Least privilege and bounded blast radius.
- Avoiding combined scopes for a single service across unrelated functions.
- Applying different mTLS/DPoP and token TTL policies based on risk level.

## 15. Access token caching: avoid calling the AS on every API request

A workload making thousands of API requests per minute does not need to call the token endpoint before **every** request. It can cache the access token until near expiration, but proper controls are required.

### 15.1. Cache metadata

Example:

```text
cache key:
  issuer = https://auth.example.com
  client = inventory-sync-prod
  audience/resource = https://inventory-api.example.com
  scope = inventory:read
  sender-binding/key-id = <if present>
  authentication-identity/version = <if needed>

cache value:
  access_token = <secret>
  token_type = Bearer
  usable_until = monotonic deadline with safety margin
```

Do not share a single cached token across different audiences/scopes or different clients. Specifically, **a client credentials token carries the workload's permissions**, so if a cache is shared across tenants or environments, a bug could cross data boundaries.

### 15.2. TTL, clock skew, and refresh ahead

If the AS returns `expires_in=300`, the client can set a shorter usable deadline, for example:

```text
issued_at_monotonic = now()
usable_for = expires_in - safety_margin
margin = 30 seconds (example, not a standard)

Acquire a new token when reaching usable_until instead of waiting for the API to return 401.
```

**Read `expires_in` from the response and respect `exp` if relevant to the profile**, rather than hardcoding token TTL forever. If `expires_in` is very short, the margin may need adjustment to avoid becoming negative and causing a refresh loop. Clock skew between AS/RS, network latency, and processing time must also be evaluated.

### 15.3. Single-flight token acquisition

When 100 threads simultaneously see an expired cache entry, do not let all 100 threads send:

```text
POST /token grant_type=client_credentials
```

Apply **single-flight** per cache key:

```text
function getToken(cacheKey):
    if cachedTokenExistsAndUsable(cacheKey):
        return cachedToken

    acquire perKeyLock(cacheKey)
    try:
        if cachedTokenExistsAndUsable(cacheKey):
            return cachedToken

        newToken = requestClientCredentialsAccessToken(cacheKey)
        verifyTokenResponseContract(newToken)
        saveTokenWithBoundedTTL(cacheKey, newToken)
        return newToken
    finally:
        release perKeyLock(cacheKey)
```

With multiple pods/nodes, each pod can cache tokens independently and remain safe if the AS handles the load, though you must control **thundering herd**, backoff/jitter, and rate limits. A shared cache is only appropriate with proper authorization/encryption/tenant isolation design; do not build a "company-wide bearer token store."

### 15.4. When the API returns 401

One approach:

1. Read the Bearer challenge/response to confirm the access token was rejected.
2. If there is reason to believe the token is expired/revoked, **invalidate the cache entry**.
3. Request a new token **once in a controlled manner** for that cache key.
4. Retry the API request **at most once when safe**; do not retry non-idempotent operations without an idempotency design.
5. If it still fails, report the error and investigate issuer/audience/client policy.

**403 insufficient_scope** must not be "fixed" automatically by requesting a broader-scope token. Grant/authorization policy must be changed through a controlled process.

## 16. HTTP error handling at the token endpoint

Token requests can fail even when the network is up.

| Scenario | Common OAuth error code | Handling |
| --- | --- | --- |
| Wrong client ID/secret, invalid assertion signature, or mTLS binding mismatch | `invalid_client` | Do not brute-force; check credential/registration |
| Client authenticated but not permitted to use `client_credentials` | `unauthorized_client` | Fix registration/grant policy |
| `grant_type` not supported by the AS | `unsupported_grant_type` | Check AS/profile |
| Requested scope invalid or out of bounds | `invalid_scope` | Do not arbitrarily retry with higher scopes |
| Missing parameter or duplicate/malformed request | `invalid_request` | Fix encoding/request |
| AS temporarily unavailable | `5xx`/infrastructure error per implementation | Backoff with jitter, fail closed |
| Rate limited | `429` when used by the product | Respect Retry-After/policy, avoid storms |
| Invalid access token at the RS | `401 invalid_token` per Bearer contract | Diagnose audience, exp, issuer, binding |
| Insufficient scope at the RS | `403 insufficient_scope` | Proper permission request workflow, do not self-escalate |

An illustrative token error response:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Basic realm="token-endpoint"
Content-Type: application/json
Cache-Control: no-store

{
  "error": "invalid_client"
}
```

When client authentication uses an HTTP Authorization scheme, RFC 6749 specifies rules for 401 and `WWW-Authenticate`. Specific HTTP status codes/headers must conform to the standard/profile and AS; **do not mechanically substitute resource server 401/403 errors for OAuth errors at the token endpoint**.

### 16.1. Do not log sensitive requests/responses

Logs should record:

```json
{
  "event": "oauth_client_credentials_request_failed",
  "client_ref": "inventory-sync-prod",
  "issuer_ref": "auth-prod",
  "grant_type": "client_credentials",
  "error_code": "invalid_client",
  "request_id": "req-demo-104",
  "credential_value_logged": false
}
```

**Do not record**:

- Basic Authorization headers.
- Raw `client_secret`, private-key JWT assertions, or private/certificate keys.
- Raw access/refresh tokens.
- Full DPoP proof JWTs when unnecessary.
- Full HTTP request/response bodies containing tokens.
- Sensitive values placed into metric labels.

### 16.2. Controlled retries

A network error calling the AS can occur before, during, or after the AS processes the request. With client credentials, requesting a new token can usually be retried when the network recovers; however:

- Do not send thousands of concurrent requests.
- Use **exponential backoff + jitter** and a circuit breaker when appropriate.
- Do not infinitely retry `invalid_client` or `invalid_scope` errors.
- Do not let retry helpers log secrets/tokens.
- Do not disable TLS verification to bypass certificate errors.
- If a downstream action requires a valid token while the AS is unavailable and the cache has no valid token left, **fail closed** instead of skipping authentication.

Unlike refresh token rotation, **requesting a new client credentials token** does not inherently consume a single-use refresh token; the retry model differs, yet rate limits and issuance policies still apply.

## 17. Token theft and replay in machine-to-machine flows

### 17.1. Copied bearer access tokens

When an RS accepts a `Bearer` token, the presenter needs the **token string**; it does not inherently prove possession of the original client's credential. If the token leaks via:

- CI/CD logs, tracing, or metrics.
- Container environments or memory dumps.
- Debug proxies.
- Shared configuration files/secret storage.
- Network channels lacking TLS.
- Another service receiving a token with the wrong audience.

an attacker can attempt to call the API with that token until it expires or is rejected.

**A JWT signature verifies the issuer and integrity; it does not prove that the sender is the client that requested the token.** Checking `client_id` inside the JWT also does not inherently prevent bearer token replay.

### 17.2. Sender-constrained access tokens

Two common mechanisms:

| Mechanism | Additional requirement | Verification at the RS |
| --- | --- | --- |
| **DPoP (RFC 9449)** | Caller possesses the private key of the DPoP keypair | Proof signature, `htm`, `htu`, `ath`, `jti`/freshness, `cnf.jkt`, and nonce when applicable |
| **mTLS certificate-bound token (RFC 8705)** | Caller possesses the private key of the bound certificate | Actual mTLS certificate matches `cnf["x5t#S256"]` per profile |

An example sender-constrained JWT access token may contain:

```json
{
  "iss": "https://auth.example.com",
  "sub": "inventory-sync-prod",
  "aud": "https://inventory-api.example.com",
  "scope": "inventory:read",
  "cnf": {
    "jkt": "<base64url_jwk_thumbprint>"
  },
  "exp": 1900000300
}
```

**`cnf` is only meaningful when the token profile and proof verification are properly implemented**. If the RS skips proof verification and merely reads `cnf` as metadata, the token is not protected from replay.

### 17.3. DPoP at the token endpoint

If using DPoP, the client can send a proof at the token endpoint so the AS binds the access token to the public key per RFC 9449. When using the token, the caller sends the token and a **DPoP proof matching the HTTP method/URI**, with `ath` when required by the profile.

DPoP **does not replace** the mandatory client authentication of the client credentials grant. A client with a DPoP key is not automatically recognized by the AS as a confidential client without a separate authentication contract.

### 17.4. mTLS client authentication and mTLS-bound tokens

These are two distinct concepts:

1. The AS uses mTLS to **authenticate the client** at `/token`.
2. The AS issues a **certificate-bound** access token, and the RS verifies certificate binding when the token is used.

A deployment may support one or both. Do not infer that "using mTLS to obtain a token" means every RS will by default verify certificate-bound tokens.

### 17.5. Proof-of-possession does not stop every compromise

If an attacker compromises the workload/host itself and can use the private key, they can still call APIs under the workload's permissions. Non-exportable keys/HSMs can reduce **key copying**, without stopping malware that has legitimate permissions from **requesting signatures** or operating the service.

Apply in parallel:

- Least-privilege scopes/audiences.
- Reasonable token TTLs.
- Credential rotation and revocation.
- Egress/allowed downstream resource restrictions.
- Workload isolation, IAM, and network policies.
- Monitoring of issuance and resource access behavior.
- Separate step-up/approval for high-risk actions if required by business logic.

## 18. Permission boundaries: client credentials do not "act on behalf of a user"

A common mistake: Service A holds a client credentials token with `scope=orders:write`, and user X is operating through Service A. Service A calls the Payments API using **the service's permissions** and logs `user_id=X`, treating it as if X authorized a refund.

The problem: **a client credentials token does not carry valid authorization from user X by default**.

### 18.1. Distinguishing contexts

| Context | Authorized principal | Appropriate flow |
| --- | --- | --- |
| Cron job generating aggregate reports from system data | Workload `reporting-job` | Client credentials |
| Service checking health/config of an internal API | Workload `ops-service` | Client credentials if supported by AS/policy |
| Web app reading orders of a logged-in user | User authorized via client | Authorization Code + PKCE |
| Service A calling Service B **on behalf of a user** | User + actor/delegation chain | Token exchange/OBO or an authorization model supported by the AS |
| Customer support working on behalf of a user under support policy | Staff principal + policy/actor | Requires delegation/audit policy, not injecting user into CC |

### 18.2. OAuth Token Exchange

RFC 8693 describes token exchange for cases where tokens need to be converted across resources while preserving authorization semantics per contract.

Example:

```text
User -> Web Client -> Orders API with user access token
Orders API -> AS token exchange (if permitted)
AS -> Orders API: downstream token aud=Payments,
                   subject/actor per delegation policy
Orders API -> Payments API: appropriate downstream token
```

Do not **forward an access token issued for Orders to Payments** if the audience does not include Payments. Do not use an admin-privileged client credentials token to self-escalate on behalf of a user without valid authorization.

### 18.3. Service accounts are not human accounts

Do not create a fake user `automation-admin@example.com` with a shared password and let all jobs log in as a user. This corrupts auditing, authorization, and account lifecycles.

M2M should use a dedicated **workload identity/client principal** with narrow permissions, easy revocation, and no confusion with user sessions.

## 19. Multi-tenant M2M: which tenant does the token belong to?

One client may serve multiple customers/tenants. If `inventory-sync` receives a request:

```http
GET /inventory/tenant-alpha/summary HTTP/1.1
Authorization: Bearer <workload_access_token>
X-Tenant-ID: tenant-alpha
```

Do not assume a caller-supplied `X-Tenant-ID` header **proves permission for tenant-alpha**.

The RS needs a server-side policy:

```text
verifiedIssuer + verifiedClientId
  -> allowedTenants / workload-to-tenant mapping
  -> requiredScope("inventory:read")
  -> verify resource belongs to tenant
  -> allow only if all checks pass
```

If the AS issues separate tokens per tenant/resource, the RS must verify the corresponding binding. A global `scope=inventory:read` does not automatically permit reading inventory for every tenant.

### 19.1. Confused deputy

A service authorized to read multiple tenants can be tricked by another client into reading data outside that caller's permissions. This is a form of *confused deputy*.

Mitigate risk by:

- Never trusting self-asserted tenant IDs from untrusted parties as proof of permission.
- Separating client credentials per tenant/workload when appropriate.
- Specific scopes/audiences and resource policies.
- Record-level authorization, not just token signature checks.
- Auditing issuer, client/workload principal, tenant, action, and outcome.
- Considering token exchange/downscoping across multi-service call chains.

### 19.2. Separating services with dangerous permissions

A token with only `inventory:read` should not also carry `payments:refund` simply because the same backend runs both functions. When functions carry different risk levels, use **different client registrations/scopes/tokens** to reduce the blast radius.

## 20. Access token renewal and revocation

### 20.1. Why not "renew" access tokens with a refresh token by default?

In client credentials, the confidential client already has a **client authentication mechanism**. When the AT is about to expire:

```text
AT0 expires soon
  -> Client authenticates at AS /token again
  -> POST grant_type=client_credentials
  -> AS checks current client/grant/policy
  -> AT1 issued if permitted
```

This allows the AS to check the client's current status and policy upon each new issuance. Do not treat an unissued refresh token as a mandatory operational requirement.

### 20.2. Revocation when credentials are exposed

During an incident:

1. Stop issuing new tokens for the client or revoke/rotate the compromised credential.
2. Assess already-issued tokens (client ID, `jti`, time window, audience, scopes).
3. If immediate termination is required, apply appropriate introspection/denylist/revocation/version checks at the RS.
4. Monitor abnormal API behavior and inspect audit logs.
5. Issue a new credential via secure processes and restore the workload.
6. Verify all usage paths of the old credential are gone; update logging/secret-exposure controls.

**Blocking new AT issuance** does not always equal **all old ATs expiring immediately**. JWTs verified locally by an RS may remain valid until `exp` without an additional stateful check.

### 20.3. Token revocation and introspection

- **RFC 7009** describes the token revocation endpoint for tokens managed by the AS per profile.
- **RFC 7662** describes introspection for an RS to retrieve token status/metadata.
- Short JWT TTLs, `jti` denylists, client status versions, or other mechanisms may be used depending on the architecture.

There is no single universal revocation mechanism that applies instantaneously across every resource server. Choose your revocation latency target, then design and **measure the latency** of revocation propagation/caching.

## 21. Anti-patterns to avoid

| Anti-pattern | Harm | Alternative |
| --- | --- | --- |
| Client secret embedded in SPA/mobile binary | Secret cannot be secured on a public client | Code + PKCE/user flow, BFF/backend confidential client |
| Sending client credentials in GET query | Secret leaks in URL/logs | POST form body + proper client auth method |
| Logging Base64 Basic header | Exposes decodable secret | Redaction for Authorization |
| Using a shared super-admin client for all services | Large blast radius, poor auditability | Separate clients, least privilege |
| `grant_type=client_credentials` requiring user consent every time | Flow confusion | Standard M2M grant/policy; separate user flow if needed |
| Requiring PKCE verifier in client credentials grant | Misuse of PKCE | Client authentication at the token endpoint |
| Treating `client_id` like a password | Client ID is public, easily spoofed | Secret/private_key_jwt/mTLS per registration |
| Treating any token with `sub` as a user | Confuses user/workload authorization | Principal type per profile/grant |
| Trusting client-sent `scope` as granted scope | Privilege escalation | AS granted scope policy |
| Token with `aud=Orders` used for Payments | Cross-resource replay | Audience validation |
| Valid JWT signature is enough | Skips scope, audience, current permissions | Full RS validation + authorization |
| Client credentials token acting on behalf of a user | Missing delegation | Authorization Code/OBO/token exchange |
| RS accepting client secret instead of access token | Exposes long-lived credential to multiple APIs | Accept only profile-compliant access tokens |
| RS skipping `cnf` check on DPoP/mTLS token | Loses replay protection | Verify proof/key binding |
| Storing bearer token in public shared cache | Exposes workload permissions | Private token cache with IAM/TTL |
| Calling `/token` on every request | AS overload, rate limits | Token cache TTL + single-flight |
| Caching tokens by client without audience/scope | Sends wrong token across resources/permissions | Multi-dimensional cache key |
| Logging JSON token response to debug | Exposes token | Log only status, request ID, error code |
| Infinitely retrying `invalid_client` | Lockout/throttling/secret attack signal | Alert and fix credential |
| Disabling TLS certificate verification | Credentials can be stolen/MITM'd | Fix trust store/certs properly |
| Extending AT TTL very long to call AS less | Increases window of stolen token abuse | Appropriate TTL and caching |
| Issuing long-lived refresh tokens by default for client credentials | Unnecessary, expands secret surface | Request new AT via client authentication |
| Sharing one service principal across dev/prod | Cross-environment access risk | Separate client/issuer/resource registrations |
| Trusting caller-supplied `X-Tenant-ID` for authorization | Cross-tenant leakage | Server-side tenant policy |
| Forwarding all JWT claims as internal headers | Header spoofing/oversizing, PII leak | Minimal verified principal context |

## 22. Machine-to-machine token request test matrix

Assumptions:

- AS `https://auth.example.com`.
- Client `inventory-sync-prod` is a confidential client permitted `client_credentials`.
- Granted scope is `inventory:read` for `https://inventory-api.example.com`.
- Inventory API requires valid audience, token type, scope, and workload-to-resource policy.
- No end-user login is used in this grant.

| # | Test case | Expected result |
| --- | --- | --- |
| 1 | Valid POST with client auth and `grant_type=client_credentials` | AS issues least-privilege AT |
| 2 | Send GET instead of POST | AS rejects per token endpoint contract |
| 3 | Send unsupported JSON body instead of form body | Rejected/not parsed as valid request |
| 4 | Missing `grant_type` | `invalid_request` or appropriate error |
| 5 | Use another grant not registered for the client | `unauthorized_client` or corresponding error |
| 6 | Wrong client secret | `invalid_client` |
| 7 | Non-existent Client ID | Rejected, without leaking secret/registration details |
| 8 | Disabled client | No token issued |
| 9 | Revoked client credential | No token issued |
| 10 | Client authentication method differs from registration | Rejected |
| 11 | Basic header with ID/secret containing special characters properly form-encoded | AS authenticates accurately |
| 12 | Basic header with invalid Base64 or missing TLS | Rejected/connection disallowed |
| 13 | Client secret sent in query | Flagged by policy/tests as anti-pattern |
| 14 | Private-key JWT assertion with valid signature | AS authenticates if registration/policy match |
| 15 | Assertion with invalid signature or unregistered key | Rejected |
| 16 | Assertion with wrong `aud` | Rejected |
| 17 | Expired assertion or `jti` replay per policy | Rejected |
| 18 | mTLS certificate does not match client | Rejected |
| 19 | Gateway receives certificate header from untrusted caller | Not treated as mTLS proof |
| 20 | Valid `inventory:read` request | Appropriate scope granted |
| 21 | Request `inventory:write` outside policy | Rejected or not granted beyond bounds |
| 22 | Omit scope when AS has narrow default | Matches policy, does not auto-grant admin |
| 23 | Valid Inventory Resource Indicator | AT has correct Inventory audience |
| 24 | Request disallowed Payments resource | Rejected |
| 25 | Token response has `token_type=Bearer` | Client uses Bearer properly |
| 26 | Token response missing `access_token` or wrong profile type | Client rejects response |
| 27 | Expired AT | RS rejects |
| 28 | AT signed by another issuer | RS rejects |
| 29 | AT with invalid JWT signature | RS rejects |
| 30 | Opaque AT introspection `active=false` | RS rejects |
| 31 | AT `aud=Payments` sent to Inventory API | RS rejects |
| 32 | AT with right audience but missing `inventory:read` | RS rejects on scope |
| 33 | AT with right scope but workload disallowed from tenant B's inventory | RS rejects on resource policy |
| 34 | Request with spoofed `X-Tenant-ID` | Does not bypass tenant permissions |
| 35 | OIDC ID token sent to Inventory API | RS rejects token-type confusion |
| 36 | Refresh token sent to Inventory API | RS rejects |
| 37 | Client secret sent to Inventory API | RS does not accept it as an OAuth access token |
| 38 | Copied token, bearer mode | Check TTL/aud/scope/revocation; note replay risk |
| 39 | DPoP-bound AT without proof | RS rejects |
| 40 | DPoP proof with wrong method/URI/`ath` | RS rejects |
| 41 | mTLS-bound AT used with different certificate | RS rejects |
| 42 | Cached AT still valid | Client does not call AS every time |
| 43 | 100 concurrent threads request AT on cache miss | Single-flight/backoff limits AS calls |
| 44 | Cached AT has different scope/audience than request | Not reused |
| 45 | Client authentication fails | Does not retry infinitely |
| 46 | AS 5xx error | Backoff/circuit breaker and fail closed |
| 47 | RS returns 401 due to expired token | Cache invalidated + controlled retry |
| 48 | RS returns 403 insufficient scope | Does not escalate scope and retry |
| 49 | AS revokes client credential | No new AT issued; old AT follows revocation contract |
| 50 | Token request and response logs | No raw secret, Basic, assertion, or access token |
| 51 | Dev client accesses prod audience | Rejected per issuer/resource policy |
| 52 | Client credentials token used on behalf of user in refund operation | Rejected when user delegation is required |
| 53 | Workload issued a token then principal disabled afterward | Behavior matches freshness/revocation policy |
| 54 | Token endpoint returns HTTP redirect to another host | Client does not forward credentials to untrusted host |
| 55 | Overly large JWT claims | Check header budget/DoS, prefer minimal claims |

### 22.1. End-to-end functional testing

A test should not stop at a `200` response from `/token`. Test the entire chain:

```text
Trusted service identity/client credential
  -> Token endpoint authentication
  -> Client/grant/scope/resource policy
  -> Access token issuance
  -> Token caching/binding
  -> Resource API call
  -> RS signature/introspection + issuer/aud/exp validation
  -> Scope + workload/tenant resource policy
  -> Audit, expiration, renewal/revocation
```

If the AS issues the token accurately but the API skips audience checks, or the API treats `client_id` as proof of a user, the system remains insecure.

### 22.2. Testing concurrency and network errors

Design cases for:

1. **Token storm**: multiple workers expire ATs simultaneously; verify no flooding of the token endpoint.
2. **AS transient failure**: retry with exponential backoff + jitter, without printing secrets.
3. **Expired token**: cache does not return stale tokens beyond allowed margins.
4. **Credential rotation**: two versions supported by the AS during the transition window, after which the old credential is disabled.
5. **AS/rate limit**: client honors `Retry-After` when present, avoiding brute-force retries.
6. **Multi-region**: client uses the right issuer/audience/keys and handles revocation state within SLO.
7. **Non-idempotent API**: do not automatically retry business POSTs after 401 without an idempotency contract.

Use test clients/credentials in staging. Never put production tokens/secrets into CI artifacts, publicly shared network captures, or bug tickets.

## 23. Case study A: read-only reporting cron job

A nightly job `sales-summary-job` needs to fetch order totals.

**Flawed design:**

- The job uses an employee's username/password.
- Logs in as a user to obtain an access token with `orders:read orders:write users:admin`.
- The token is printed in build logs.
- Switching between prod/staging uses the same credential.

**Sound design direction:**

1. Register `sales-summary-prod` as a confidential client on the production AS.
2. Bind grant `client_credentials`, scope `orders:read`, and audience Orders API.
3. Protect the client credential in a secret manager or client assertion key store.
4. POST `grant_type=client_credentials` to the token endpoint over TLS.
5. Cache the short-lived AT and use it for the Orders API.
6. RS verifies audience/scope and restricts the data the job can read.
7. If the job is compromised, revoke the client credential and access tokens per policy.

**Benefits:** clear service principal auditing, no reliance on user sessions or employee accounts, and easy permission scoping.

## 24. Case study B: a service with refund permission misused out of context

Orders Service has a confidential client `orders-service` with token scope `payments:refund`. A request arrives from a user without refund permission, yet Orders Service calls the Payments API using the broad-privilege client credentials token.

**Vulnerability:** the service is using **its own permissions** to perform business logic that actually requires **end-user permission and intent**. This can be a confused deputy.

**Remediation:**

- Identify who is genuinely authorized for `refund`.
- Distinguish internal automated actions permitted by policy from actions **on behalf of a user**.
- If acting on behalf of a user, use an appropriate OAuth flow/delegation/token exchange preserving subject/actor.
- Payments API checks current permissions, transaction, tenant, limits, and step-up when needed.
- Do not let a service token with just `client_id=orders-service` equate to "allowed to refund anything."
- Restrict scope, audience, and token TTL.

**Lesson:** successful machine-to-machine authentication does not prove a business request is authorized per a human user's intent.

## 25. Production checklist

1. **Client type:** Is the workload truly a confidential client capable of protecting credentials?
2. **Grant:** Does AS/client registration explicitly permit `client_credentials`?
3. **Issuer:** Is the token endpoint obtained from a trusted issuer/metadata, not dynamic input?
4. **Transport:** Is HTTPS/TLS used; is certificate validation intact and credential redirects blocked?
5. **Request:** Is POST form-encoded used with proper `grant_type`, scope/resource per profile?
6. **Authentication:** Is `client_secret_basic`, `private_key_jwt`, or mTLS used matching client registration?
7. **Secret storage:** Are client secrets absent from code, images, frontend, logs, URLs, and CI artifacts?
8. **Secret lifecycle:** Is there a rotation/revocation plan and env/service separation?
9. **Allowed scopes:** Does the AS avoid granting all scopes by default when the client omits `scope`?
10. **Audience:** Is the token restricted to permitted resources, and does the RS verify `aud`?
11. **Subject type:** Does the API understand client/workload principals properly without assuming a user session?
12. **Token profile:** Are JWT/opaque tokens verified properly, and ID/refresh tokens rejected at the API?
13. **Least privilege:** Are scopes narrow, and resource policies and tenant ACLs enforced against current state?
14. **Token lifetime:** Is TTL appropriate, cache configured with a safety margin, and token requests rate-limited?
15. **Cache isolation:** Does the cache key include issuer, client, scope, audience, and sender binding when needed?
16. **Concurrency:** Are single-flight/rate limits/backoff implemented to prevent token storms?
17. **PoP:** If using DPoP/mTLS-bound ATs, do AS and RS actually verify proofs/bindings?
18. **Replay:** Are copied bearer tokens mitigated via TTL, audience, scope, and revocation?
19. **Revocation:** Is it known how quickly credential revocation affects existing ATs?
20. **Error handling:** Are `invalid_client`, `invalid_scope`, `401 invalid_token`, and `403 insufficient_scope` distinguished?
21. **Retry:** Are client auth errors not brute-forced, and business POSTs not retried against idempotency contracts?
22. **Delegation:** Is the workload acting on behalf of a user? If so, are client credentials actually appropriate?
23. **Monitoring:** Are token issuances/API calls audited by client/resource without storing secrets/tokens?
24. **Threat model:** Have container, secret manager, CI, log, private key compromises, and tenant boundaries been evaluated?
25. **Tests:** Have token issuance, resource validation, clock skew, credential rotation, and cross-audience replay all been tested?

## 26. Conclusion

**Machine-to-machine token requests** via the OAuth 2.0 Client Credentials Grant allow **a confidential client to authenticate itself at the token endpoint to receive an access token for a workload**, without needing a browser, authorization code, or logged-in user. Standard requests use HTTP POST with `grant_type=client_credentials`, client authentication matching registration, and scope/resource per policy.

The AS must authenticate the client, verify the grant, and issue a **least-privilege access token with the right audience and appropriate TTL**; the response typically **does not include a refresh token** (RFC 6749 §4.4.3: `SHOULD NOT`). Clients must protect credentials, cache tokens safely, renew via new token requests, and handle errors/rate limits. Resource servers must verify JWT/opaque tokens, issuer, audience, expiration, scope, and **workload permissions**, without confusing `sub` with an end-user or a client ID with proof that the caller holds a key.

For data and actions **on behalf of a user**, an appropriate authorization model with user/actor context is required; client credentials cannot implicitly carry a user's identity or consent. Against copied tokens, sender-constraining via DPoP/mTLS, short TTLs, least privilege, secret rotation, and revocation reduce risk, though they do not replace workload security and business authorization checks.

## Standards and references for further reading

- **RFC 6749 — The OAuth 2.0 Authorization Framework:** §2.3.1 client password authentication, §4.4 Client Credentials Grant, token request/response, and OAuth errors.
- **RFC 9700 — Best Current Practice for OAuth 2.0 Security:** protecting OAuth clients, tokens, audience, replay, and modern security practices.
- **RFC 8707 — Resource Indicators for OAuth 2.0:** the `resource` parameter and audience/resource restriction.
- **RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens:** `iss`, `sub`, `aud`, `client_id` claims and JWT access token validation.
- **RFC 7662 — OAuth 2.0 Token Introspection:** introspection of opaque access tokens, `active`, and metadata.
- **RFC 7009 — OAuth 2.0 Token Revocation:** token revocation request protocol.
- **RFC 7523 — JWT Profile for OAuth 2.0 Client Authentication and Authorization Grants:** JWT client assertions/claims and binding.
- **RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens:** mTLS client authentication and certificate-bound access tokens.
- **RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP):** public-key token binding and request proofs.
- **RFC 8693 — OAuth 2.0 Token Exchange:** subject/actor, delegated rights, and downstream token exchange.
- **RFC 8414 — OAuth 2.0 Authorization Server Metadata:** issuer, token endpoint, authentication methods, and AS capabilities.
- **OpenID Connect Core:** distinguishing identity authentication/ID tokens from workload access tokens.
- **OWASP OAuth2 Cheat Sheet / Secrets Management Cheat Sheet:** practices for protecting tokens and managing client secrets.
