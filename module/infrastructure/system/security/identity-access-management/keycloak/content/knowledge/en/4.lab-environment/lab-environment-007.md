# Exploring the Discovery Document and Endpoints

An OIDC application needs to know where to send users to sign in, where to exchange authorization codes, and where to fetch public keys to verify responses. Instead of configuring each URL individually by guessing paths, an application can read the **discovery document** of a trusted issuer.

This lesson belongs to the **Lab Environment** chapter and uses HTTP requests and PowerShell to observe discovery, JWKS, and the roles of Keycloak endpoints. The main practice only reads public metadata, requiring no admin password, client secret, or access token. Steps that depend on a registered client are marked separately.

## 1. Practice objectives

After this lesson, learners will be able to:

- Construct the discovery URL from a known Keycloak realm issuer.
- Read and verify key fields in the JSON metadata.
- Distinguish public metadata endpoints from endpoints requiring tokens or client authentication.
- Fetch JWKS and explain common public key properties.
- Distinguish capabilities advertised by the server from what a specific client is permitted to use.
- Isolate hostname, HTTPS, base path, and realm errors via discovery.
- Explain why successfully fetching metadata does not prove a login cycle is configured properly.

The principles are presented independently of application programming language. In real integrations, use a suitable OIDC library to handle discovery, response validation, and key management per the protocol.

## 2. What questions does the discovery document answer?

The discovery document is a JSON document describing the OIDC provider: issuer identifier, endpoint addresses, and advertised protocol capabilities.

It answers questions such as:

```text
Who issues authentication results?    -> issuer
Where do users start sign-in?         -> authorization_endpoint
Where does the client exchange codes? -> token_endpoint
Where to fetch the public key set?    -> jwks_uri
Which algorithms are advertised?      -> *_supported lists
```

It is not:

- A list of users or clients in the realm.
- A token proving a user has signed in.
- The full business authorization policy.
- A complete configuration for a specific client.
- An administrative endpoint for modifying the realm.

OIDC Discovery defines metadata and how to retrieve provider configuration from an issuer. [OpenID Connect Discovery 1.0 Specification](https://openid.net/specs/openid-connect-discovery-1_0.html).

A useful mental model is to treat discovery as a protocol map published by the server. The map is only trustworthy when the issuer and transport channel are properly established; it does not choose a trusted provider on the application's behalf.

## 3. Prepare the issuer and environment

Assume the lab has:

```text
Keycloak base URL: http://localhost:8080
Existing realm: acme-lab
Expected issuer: http://localhost:8080/realms/acme-lab
Discovery URL: http://localhost:8080/realms/acme-lab/.well-known/openid-configuration
```

HTTP is used here only for a local lab. For network-accessible environments, use HTTPS and the configured hostname, such as:

```text
https://sso.example.com/realms/acme
```

Do not switch to `master` just to find a realm that returns JSON. If the lab realm does not exist yet, complete realm provisioning through the environment's administrative workflow first; this lesson does not create realms on the operator's behalf.

### 3.1. The issuer is not the server's root URL

In the example:

```text
http://localhost:8080                  Root URL
http://localhost:8080/realms/acme-lab  Realm issuer
```

Passing the root URL where a library expects an issuer can cause the library to build the wrong discovery path or fail `iss` comparisons.

Two realms on the same hostname usually have different issuers because their realm path segments differ. Do not use "same Keycloak server" as a reason for an API to trust tokens from every realm on that server.

### 3.2. Base path is part of the URL

If the system publishes Keycloak under `/identity`, the issuer can be:

```text
https://sso.example.com/identity/realms/acme
```

Corresponding discovery sits at:

```text
https://sso.example.com/identity/realms/acme/.well-known/openid-configuration
```

Do not manually insert `/auth` from an outdated guide. Paths must match actual configuration, not memory of another version.

## 4. Step 1 — Send a discovery request without credentials

Illustrative HTTP request:

```http
GET /realms/acme-lab/.well-known/openid-configuration HTTP/1.1
Host: localhost:8080
Accept: application/json
```

With PowerShell:

```powershell
$issuer = 'http://localhost:8080/realms/acme-lab'
$discoveryUrl = "$issuer/.well-known/openid-configuration"
$discovery = Invoke-RestMethod -Uri $discoveryUrl -Method Get

$discovery | Select-Object `
    issuer, authorization_endpoint, token_endpoint, `
    userinfo_endpoint, jwks_uri, end_session_endpoint
```

If you want to view both status code and headers with curl on Windows:

```powershell
curl.exe --include --header "Accept: application/json" $discoveryUrl
```

Use `curl.exe` to call the curl binary on Windows; some PowerShell sessions define a `curl` alias with different behavior. On other operating systems with curl, use the standard command name.

### 4.1. Expected outcome

A successful response typically returns status `200` and JSON content. A shortened example, not the full response:

```json
{
  "issuer": "http://localhost:8080/realms/acme-lab",
  "authorization_endpoint": "http://localhost:8080/realms/acme-lab/protocol/openid-connect/auth",
  "token_endpoint": "http://localhost:8080/realms/acme-lab/protocol/openid-connect/token",
  "userinfo_endpoint": "http://localhost:8080/realms/acme-lab/protocol/openid-connect/userinfo",
  "jwks_uri": "http://localhost:8080/realms/acme-lab/protocol/openid-connect/certs",
  "end_session_endpoint": "http://localhost:8080/realms/acme-lab/protocol/openid-connect/logout"
}
```

Keycloak publishes discovery under `/realms/{realm-name}/.well-known/openid-configuration`; from there clients can locate related endpoints rather than assembling each URL manually. [Keycloak OIDC discovery and endpoints](https://www.keycloak.org/securing-apps/oidc-layers).

Do not require every response to have the exact same field count or ordering as the example. The JSON may contain many additional fields depending on version and configuration.

### 4.2. If HTML is returned

A status `200` with HTML is not a valid discovery result. The request may have reached a reverse proxy page, an intermediate login page, or another application UI.

Check:

1. Final URL and any redirects.
2. `Content-Type` and response body structure.
3. Whether realm, base path, and hostname are correct.
4. Whether the proxy routes the request to the right backend.

Do not treat a browser rendering a page with a Keycloak logo as proof that the metadata request succeeded.

## 5. Step 2 — Verify the issuer before using endpoints

Per OIDC Discovery, the `issuer` value in metadata must match the issuer used to fetch the configuration and correspond to `iss` in ID tokens issued by that source. This match is a protocol check, not a comparison of "do two URLs point to the same machine." [OIDC Provider Configuration Validation rules](https://openid.net/specs/openid-connect-discovery-1_0.html#ProviderConfigurationValidation).

Example exact string check in the lab:

```powershell
$issuerMatches = [string]::Equals(
    [string]$discovery.issuer,
    $issuer,
    [System.StringComparison]::Ordinal
)

if (-not $issuerMatches) {
    throw 'Discovery issuer does not match expected issuer'
}
```

Do not strip paths, swap HTTP to HTTPS, or trim trailing `/` characters just to make the comparison pass. First determine what the canonical issuer configuration is and fix the discrepancy at its source.

### 5.1. Pairs of URLs to distinguish

```text
https://sso.example.com/realms/acme
https://sso.example.com/realms/partners
```

Two different realms.

```text
https://sso.example.com/realms/acme
http://keycloak-internal:8080/realms/acme
```

Two different issuer values, even though the network may route both to the same cluster.

```text
https://sso.example.com/identity/realms/acme
https://sso.example.com/realms/acme
```

Different base paths.

In production, if discovery advertises an internal hostname or wrong scheme, inspect hostname and proxy configuration. Do not patch it by disabling issuer verification in application libraries.

### 5.2. Where should the issuer be trusted from?

The issuer should come from trusted deployment configuration, an allowlist of permitted providers, or a controlled tenant-registration workflow. Never accept an arbitrary URL from a query string and have the backend fetch discovery and trust whatever endpoints that URL returns.

Beyond trusting the wrong identity, fetching arbitrary URLs can cause the backend to reach unintended network destinations. A multi-tenant handler must control issuer sources and outbound connection policies rather than merely checking whether the JSON has an `issuer` field.

## 6. Step 3 — Read field groups with different meanings

### 6.1. Endpoint addresses

| Field | Question answered |
|---|---|
| `authorization_endpoint` | Where does the browser start the login flow? |
| `token_endpoint` | Where does the client send code-exchange or refresh requests? |
| `userinfo_endpoint` | Where to fetch user info per the protocol? |
| `jwks_uri` | Where is the public key set published? |
| `end_session_endpoint` | Where is the application-initiated logout endpoint? |
| `introspection_endpoint` | Where to check token state via server, if published? |
| `revocation_endpoint` | Where to send token revocation requests, if published? |

Optional fields may be absent. Do not write scripts assuming every OIDC provider must expose every field in the table.

### 6.2. Advertised capabilities

Inspect the lists:

```powershell
$discovery.response_types_supported
$discovery.grant_types_supported
$discovery.code_challenge_methods_supported
$discovery.token_endpoint_auth_methods_supported
$discovery.id_token_signing_alg_values_supported
$discovery.scopes_supported
```

They can help answer:

- Does the server advertise `code` as a response type?
- Does the server advertise PKCE `S256`?
- Which client authentication methods are advertised at the token endpoint?
- Which ID token signing algorithms appear in metadata?
- Which scopes are published by the server?

An omitted field must be interpreted per the specification and provider capabilities. Do not assume an absent field automatically means all features are disabled or all features are allowed.

### 6.3. Server metadata is not client authorization

Suppose metadata includes a grant type in its list. That does not prove `learning-web` is allowed to use that grant type. Clients also have their own configuration, credentials, policies, and protocol capabilities.

Similarly:

- A scope appearing in `scopes_supported` does not guarantee every token will contain the desired claims.
- Supported algorithms do not mean an application should blindly accept whichever algorithm an incoming token specifies.
- A client registration endpoint, if present, does not mean anyone is unconditionally allowed to register clients.
- Reachable discovery does not prove administrative accounts are properly authorized.

A good report writes "the server advertises X" when observing metadata alone, and only writes "client Y can use X" after appropriate client testing.

## 7. Step 4 — Map endpoints by calling party

```mermaid
flowchart LR
    APP[Application / OIDC library] --> D[Discovery]
    D --> A[Authorization endpoint]
    D --> T[Token endpoint]
    D --> J[JWKS]
    D --> U[UserInfo]
    D --> L[Logout]
    B[Browser] --> A
    C[Protocol client] --> T
    V[Token verifier] --> J
    C --> U
    B --> L
```

The diagram only shows common roles. Where the client runs can be a backend, mobile app, or browser depending on the architecture.

| Common Keycloak endpoint | Typical invocation | Credentials needed? |
|---|---|---|
| `/.well-known/openid-configuration` under issuer | `GET` | Normally no user session needed |
| `/protocol/openid-connect/certs` under issuer | `GET` | Normally no token needed |
| `/protocol/openid-connect/auth` under issuer | Browser navigation with protocol parameters | Needs valid client request; may require user authentication |
| `/protocol/openid-connect/token` under issuer | `POST` | Depends on grant and client type |
| `/protocol/openid-connect/userinfo` under issuer | `GET` or `POST` as supported by protocol | Valid access token |
| `/protocol/openid-connect/token/introspect` under issuer | `POST` | Client authentication and token to inspect per policy |
| `/protocol/openid-connect/revoke` under issuer | `POST` | Token parameter and relevant authentication requirements |
| `/protocol/openid-connect/logout` under issuer | Logout request per supported flow | Appropriate parameters and session context |

Keycloak documentation describes these endpoint roles, including UserInfo using a bearer token and introspection being called by a confidential client. [Keycloak endpoint reference](https://www.keycloak.org/securing-apps/oidc-layers).

Do not equate "endpoint reachable from the Internet" with "endpoint allows unauthenticated operations." For protected endpoints, a policy-compliant rejection response may be the expected result.

## 8. Step 5 — Read JWKS

Once the issuer and metadata source are confirmed in the lab, retrieve the URL from `jwks_uri`:

```powershell
if ([string]::IsNullOrWhiteSpace([string]$discovery.jwks_uri)) {
    throw 'Discovery does not contain jwks_uri'
}

$jwks = Invoke-RestMethod -Uri $discovery.jwks_uri -Method Get
$jwks.keys | Select-Object kid, kty, use, alg
```

Shortened structural example, where key strings are placeholders:

```json
{
  "keys": [
    {
      "kid": "sample-key-id",
      "kty": "RSA",
      "use": "sig",
      "alg": "RS256",
      "n": "<public-modulus>",
      "e": "AQAB"
    }
  ]
}
```

### 8.1. Reading the properties

| Property | Indicative meaning |
|---|---|
| `kid` | Identifier helping select the right key within a key set |
| `kty` | Key type, such as RSA or EC |
| `use` | Intended usage, such as signing or encryption if published |
| `alg` | Algorithm bound to the key if published |
| Key material fields | Public components specific to the key type |

A realm may publish multiple keys. Do not pick the first key simply because the lab example showed one entry. Nor assume every key is used to verify the same token types under the same policy.

The JWK/JWKS format is standardized; fields vary by key type and purpose. [RFC 7517 on JSON Web Key](https://www.rfc-editor.org/rfc/rfc7517).

### 8.2. Public key is not private key

Public JWKS enables recipients to verify signatures. It does not grant the ability to sign tokens on Keycloak's behalf.

Distinguish:

```text
Public key  -> can be published to verifiers
Private key -> must be protected by the party authorized to sign
```

Being able to fetch JWKS is not a vulnerability in itself. Verify that it belongs to the right issuer and contains no secret material that must not be published.

### 8.3. Fetching keys is not token verification

Reading JWKS only completes retrieving inputs for one part of validation. A token verifier must still enforce algorithm policy, signature, issuer, audience, timestamps, and constraints specific to the token type being processed.

Base64URL-decoding a JWT to view JSON also performs none of those checks. Never use "able to read the payload" as the criterion for a valid token.

`kid` in the header is data to process within a trust context, not a URL or permission to fetch arbitrary keys from the Internet. Key selection and algorithm handling should be performed by an appropriate library under controlled configuration.

### 8.4. Key rotation and caching

When signing keys rotate, the key set may contain multiple keys to support active in-flight tokens. Applications need a caching and refresh policy suited to the library and metadata; never hardcode a manually copied key in configuration indefinitely.

Nor should you re-fetch discovery and JWKS uncontrollably on every single request just to avoid caching. The architecture must balance freshness, network load, and continued verification capability during transient outages according to chosen policy.

## 9. Step 6 — Observe a protected endpoint without sending secrets

You can send a request without a token to your own lab environment's UserInfo endpoint to see the authentication boundary:

```powershell
curl.exe --include $discovery.userinfo_endpoint
```

The typical result is a rejection response, such as `401`, because the request lacks a bearer token. Exact status code and body depend on proxy routing and implementation; record actual observations rather than altering reports to match an example.

What you can conclude when observing a rejection from the right source:

```text
The request reached this endpoint path and is being rejected under the observed conditions.
```

What you cannot yet conclude:

```text
A valid access token will definitely return every claim the application expects.
All business authorization is correct.
All login or logout flows succeed.
```

Never send an administrator password to UserInfo or the token endpoint to "test connectivity." Admin credentials are not a general-purpose network probe.

The main lab exercise also does not need to call introspection or revocation with real tokens. Those operations depend on client configuration and policies; revocation can also alter the usability of the submitted token.

## 10. Extension step — Connect endpoints to a registered client flow

Only perform this when the lab already has a test client, valid callback, and appropriate OIDC library.

An Authorization Code Flow connects the points as follows:

```mermaid
sequenceDiagram
    participant C as Application client
    participant B as Browser
    participant K as Keycloak
    C->>K: GET discovery from trusted issuer
    K-->>C: Metadata
    C-->>B: Redirect to authorization_endpoint
    B->>K: Code flow request with protective context
    K-->>B: Authenticate / reuse session per policy
    K-->>B: Redirect to app callback with code
    B->>C: Callback
    C->>K: POST token_endpoint, exchange code per client config
    K-->>C: Token response
    C->>K: Fetch JWKS as needed per cache policy
    C->>C: Validate OIDC response
```

In this diagram, the callback is a URL owned by the application. Discovery does not replace registering the callback and does not provide a callback endpoint for the application itself.

If the client is a public client, never embed a client secret into code distributed to users. If the client is a confidential client, client authentication occurs at a location capable of keeping the credential confidential per the architecture. Those decisions must match the flow and library in use.

The goal of the extension step is mapping each request to the right endpoint, not writing a complete custom protocol handler from scratch out of the read URLs.

## 11. Endpoints outside OIDC discovery scope

Keycloak also provides other UIs and endpoints:

```text
/admin/...                         Admin UI and API under corresponding paths
/realms/acme/account/               Account Console
/realms/acme/protocol/saml/...       SAML protocol and metadata per feature
Management interface               Health and metrics when configured
```

OIDC discovery is not a complete directory of the entire server. Do not infer that because a feature is absent from discovery, Keycloak lacks that feature.

SAML uses different metadata and contracts than OIDC. Account Console is a self-service UI. Admin REST API is an authorized administrative interface. Health/metrics belong to operations, not token issuance for applications.

Also distinguish OIDC discovery from other OAuth metadata locations. RFC 8414 specifies authorization server metadata and its own URL construction rules; do not arbitrarily swap `openid-configuration` for another suffix and assume all path rules remain identical. [RFC 8414 on Authorization Server Metadata](https://www.rfc-editor.org/info/rfc8414/).

## 12. Diagnosing via discovery and HTTP requests

| Symptom | Hypothesis to check | Appropriate action |
|---|---|---|
| Cannot connect | Server not running, wrong port, DNS, or firewall | Verify the exact network path from the caller |
| `404` | Wrong realm or base path | Cross-check canonical URL; do not switch realms arbitrarily |
| `200` but returns HTML | Request reached wrong service or got redirected | Inspect headers, final URL, and proxy rules |
| Issuer differs from app config | Wrong scheme, hostname, path, or realm | Fix the corresponding config/hostname source |
| Metadata has internal hostname | Published URL configuration is incorrect | Check hostname and proxy headers |
| JWKS fails to load | Wrong `jwks_uri`, backend network, or TLS error | Test directly from the application's own environment |
| UserInfo rejects tokenless request | Endpoint is enforcing authentication | Record accurately; do not open permissions to get `200` |
| Token endpoint fails when opened in browser | Wrong HTTP method or missing parameters | Use proper client/library and protocol request |
| Metadata loads but sign-in fails | Client, callback, flow, or policy | Investigate the login request separately |
| Application reports key not found | Stale cache, wrong issuer, or rotation | Check `kid`, key set from right source, and library behavior |

Distinguish where requests originate. `localhost` inside an application container refers to that container itself, not the machine running Keycloak outside it. A URL that works in the host's browser is not guaranteed to work from a backend, Pod, or mobile device.

If internal URLs are needed for backend paths, the design must keep the issuer and supported endpoints consistent. Do not bulk-rewrite URL strings inside metadata while ignoring protocol constraints.

## 13. Lab result recording template

Record observed values without filling in passwords or tokens:

```text
Keycloak version:
Test date:
Environment making the request:
Expected issuer:
Discovery URL:
HTTP status and Content-Type:
Does returned issuer match exactly:
Authorization endpoint:
Token endpoint:
JWKS URI:
Number of keys observed:
Published key types / algorithms:
Advertised PKCE methods:
Result of tokenless UserInfo request:
Discrepancies or unverified items:
```

If you only executed discovery and JWKS, explicitly note that the code flow, refresh, logout, or API authorization were not tested yet. Accurately scoping the report prevents readers from mistaking a connectivity check for full security verification.

There is no need to paste the entire key payload or entire response into the report if a field summary table conveys the findings. If a response contains unexpected data, identify and sanitize it before sharing.

## 14. Completion criteria

The lab is complete when the learner:

1. Fetches discovery JSON from a known lab issuer and confirms the source.
2. Verifies `issuer` matches the expected value exactly.
3. Identifies at least the authorization, token, and JWKS endpoints in the response.
4. Classifies which endpoints can be read without credentials and which require a protected context.
5. Fetches JWKS and explains `kid`, `kty`, and the purpose of public keys.
6. Explains the limits of the server's advertised capability lists.
7. Records actual results and unverified steps without leaking secrets.

## 15. Self-check questions

1. How does a realm's issuer differ from the server's root URL?
2. Why is `200 OK` insufficient to prove you received valid discovery metadata?
3. Can two URLs pointing to the same cluster arbitrarily be treated as the same issuer?
4. Does seeing `authorization_code` in metadata prove a specific client is permitted to use that flow?
5. After fetching JWKS, what checks are still missing before accepting a token?
6. Why can't you always use the first key in the `keys` array for every token?
7. What does a rejected tokenless UserInfo request tell you, and what does it not tell you?
8. If discovery works in the browser but the backend fails to fetch it, what network environment differences should be checked?
9. Why can't OIDC discovery replace Admin REST API documentation or SAML metadata?

Discovery turns a scattered set of URLs into a structured contract. Its practical value lies in knowing which source is trusted, which fields describe capabilities, and which verifications still belong to the next integration step.