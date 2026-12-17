# Advertised capabilities: grant, response, scope, and auth method

An authorization server (AS) and OpenID Provider (OP) can publish metadata so applications know which endpoints are exposed and which protocol capabilities are supported. In OpenID Connect (OIDC), clients typically fetch the discovery document at the issuer's `/.well-known/openid-configuration`. For OAuth 2.0, Authorization Server Metadata is defined in RFC 8414. Metadata documents help clients configure workflows without guessing endpoints or authentication methods.

Within the `SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC` module, four key capability groups are grant types, response types, scopes, and client authentication methods at the token endpoint. Understanding what each field means helps web, mobile, and service applications choose appropriate flows, verify configuration, and avoid confusing server capabilities with permissions granted to a specific client. The content applies universally across platforms and programming languages.

## 1. Metadata describing authorization server capabilities

An OIDC Discovery document typically includes identifier and endpoint fields, for example:

```json
{
  "issuer": "https://identity.example.com",
  "authorization_endpoint": "https://identity.example.com/authorize",
  "token_endpoint": "https://identity.example.com/token",
  "userinfo_endpoint": "https://identity.example.com/userinfo",
  "jwks_uri": "https://identity.example.com/.well-known/jwks.json",
  "response_types_supported": ["code"],
  "grant_types_supported": ["authorization_code", "refresh_token", "client_credentials"],
  "scopes_supported": ["openid", "profile", "email", "offline_access", "orders.read"],
  "token_endpoint_auth_methods_supported": ["client_secret_basic", "private_key_jwt", "none"],
  "code_challenge_methods_supported": ["S256"]
}
```

This is an illustrative example for a hypothetical provider. Some fields in metadata are required while others are recommended or optional; not every server publishes the same set of values. The four core capability fields mean:

| Metadata field | Description |
| --- | --- |
| `grant_types_supported` | Grant types that the token endpoint can process. |
| `response_types_supported` | `response_type` values supported by the authorization endpoint. |
| `scopes_supported` | Scopes that the AS/OP declares it supports. |
| `token_endpoint_auth_methods_supported` | Client authentication methods supported at the token endpoint. |

Clients fetch metadata over HTTPS from a configured issuer and must verify that the `issuer` value matches the issuer expected by the application exactly. Never accept an arbitrary metadata URL from user input and trust the endpoints or keys advertised by that document. Discovery documents are configuration data that directly affect where a client sends authorization requests, token requests, and where it fetches verification keys.

## 2. Grant type: how a client obtains tokens

`grant_types_supported` indicates which grant types the AS supports at the token endpoint. A grant type describes the credential or workflow a client uses to request tokens. It answers the question: **what does the client exchange to receive tokens?**

| Grant type | Purpose | Common use cases |
| --- | --- | --- |
| `authorization_code` | Exchanges an authorization code received after the authorization step for tokens. | Web apps, SPAs, and native apps using Authorization Code; public clients pair it with PKCE. |
| `refresh_token` | Uses a valid refresh token to request a new access token. | Maintaining access sessions without requiring the user to sign in again each time an access token expires. |
| `client_credentials` | The client authenticates itself to receive a token representing the application/service itself. | Service-to-service communication that does not act on behalf of an end user. |
| `urn:ietf:params:oauth:grant-type:device_code` | Completes the Device Authorization Grant flow using a device code. | Devices with constrained input UI or lacking a convenient browser. |
| `urn:ietf:params:oauth:grant-type:token-exchange` | Exchanges an existing token for another token per AS policy. | Intermediary services needing a token with an audience or attributes tailored to a downstream service. |

Not every AS supports all grants listed above. Clients must select a grant type that is both advertised and permitted in that specific client's registration configuration. Metadata stating the server supports `client_credentials` does not mean every client is authorized to use that grant.

### Grant type vs. response type

These two concepts are often confused because both appear in OAuth flows:

- `response_type` belongs in the authorization request sent to the authorization endpoint. It specifies the type of response the client expects from the authorization step.
- `grant_type` belongs in the token request sent to the token endpoint. It specifies which mechanism the client is using to request tokens.

Example with the Authorization Code Flow:

```http
GET /authorize?response_type=code&client_id=shop-web&redirect_uri=https%3A%2F%2Fshop.example.com%2Foauth%2Fcallback&scope=openid%20orders.read&state=s-123&code_challenge=...&code_challenge_method=S256 HTTP/1.1
Host: identity.example.com
```

After the user completes the authorization step, the client receives an authorization code. The token request example below assumes the client is a public client, so it sends `client_id` and `code_verifier` without embedding a client secret. Confidential clients must authenticate using their registered method. The client exchanges the code at the token endpoint:

```http
POST /token HTTP/1.1
Host: identity.example.com
Content-Type: application/x-www-form-urlencoded

grant_type=authorization_code&code=...&redirect_uri=https%3A%2F%2Fshop.example.com%2Foauth%2Fcallback&client_id=shop-web&code_verifier=...
```

Here `response_type=code` describes the response at the authorization endpoint; `grant_type=authorization_code` describes the code-exchange request at the token endpoint. Both values belong to the same workflow but are not interchangeable.

### Choosing a grant by client type and purpose

- Web applications with a backend can use the Authorization Code Flow and authenticate the client at the token endpoint using an appropriate method.
- SPAs and native applications are public clients and cannot hold long-lived client secrets. Use Authorization Code + PKCE with `S256`; never embed secrets in frontend code or mobile installation packages.
- Backend services calling APIs under their own service identity can use Client Credentials when the AS and API support this model. This grant does not create a user login session.
- The Refresh Token Grant should only be used when the client is issued a refresh token and can store it safely. For public clients, apply appropriate protections such as refresh token rotation or sender-constrained tokens where supported by the system.

The Implicit Grant and Resource Owner Password Credentials Grant are legacy mechanisms carrying higher risk in many scenarios. For new applications, prefer Authorization Code + PKCE; do not choose a grant merely because it appears in metadata or was used in a legacy system. Metadata advertises capability, whereas flow selection must follow current security guidance and application requirements.

If `grant_types_supported` is omitted from metadata, metadata specifications define default values to preserve compatibility; for instance, OIDC Discovery defines defaults of `authorization_code` and `implicit`. Therefore, the absence of a field does not equate to an empty list. When explicit configuration is needed, consult provider documentation and observed behavior rather than interpreting omission as "no grants supported."

## 3. Response type: the authorization endpoint response

`response_types_supported` lists the `response_type` values supported by the authorization endpoint. In OIDC, this field is required in OpenID Provider Metadata. Response type describes the data returned in the authorization response, not the grant type used at the token endpoint.

Common OIDC values include:

| `response_type` | Expected authorization response result | Notes |
| --- | --- | --- |
| `code` | Authorization code | Authorization Code Flow; aligned with modern recommendations when paired with PKCE. |
| `token` | Access token | Implicit flow; access token is returned via the front channel. |
| `id_token` | ID Token | Implicit flow; token is returned via the front channel. |
| `id_token token` | ID Token and access token | Implicit response; weigh front-channel token exposure risks. |
| `code id_token` | Authorization code and ID Token | Hybrid Flow. |
| `code token` | Authorization code and access token | Hybrid Flow. |
| `code id_token token` | Code, ID Token, and access token | Hybrid Flow. |

Response types containing `token` or returning an ID Token directly over the front channel belong to older implicit/hybrid models. Do not assume they are a good choice simply because the server advertises support. For most new web and native applications, `response_type=code` paired with PKCE should be preferred. In OIDC Authorization Code Flow, the ID Token is returned in the token response after the client exchanges the code; thus there is no need to send the ID Token over the front channel.

`response_type` is also distinct from `response_mode`. Response mode governs how the authorization response is delivered, such as query or `form_post`; if the provider advertises `response_modes_supported`, that is a separate capability. Clients must not infer response mode solely from the response type list.

`response_types_supported` describes general OP capability. A client may still be restricted by registration configuration, tenant policy, client type, or security requirements. Clients should send only response types that are both supported by the server and permitted for that client.

## 4. Scope: requested permission boundaries

`scopes_supported` is the list of scopes advertised by the AS/OP; OIDC Discovery recommends publishing this field. Scopes are space-separated strings in the `scope` parameter of an authorization request or token request, depending on the grant and protocol. A scope represents a permission group the client wants granted, such as reading a profile or viewing orders.

Standard OIDC scopes:

| Scope | Primary meaning |
| --- | --- |
| `openid` | Mandatory for a request to be treated as an OIDC authentication request. |
| `profile` | Requests standard profile claims, depending on what the OP provides. |
| `email` | Requests email claims such as `email` and `email_verified`, if available and permitted. |
| `address` | Requests address claims. |
| `phone` | Requests phone number claims. |
| `offline_access` | Requests access when the user is not present; the OP may issue a refresh token subject to policy and consent conditions. |

APIs may also define custom scopes, such as `orders.read`, `orders.write`, or `inventory.manage`. These names are conventions agreed upon between the API system and the AS, not standard OIDC scopes.

Example request:

```text
scope=openid profile email orders.read
```

This request asks for OIDC authentication, certain profile information, and order-read permission. The AS may grant all of them or a policy-permitted subset. The client must rely on the actual scopes granted in the token or associated response, never assuming every requested scope was approved.

Scopes are not the entirety of an authorization policy. For example, `orders.read` permits a set of read operations, yet the resource server must still check whether the user is allowed to view that specific order, tenant, or record. Broad scopes also do not justify skipping resource ownership checks.

If `scopes_supported` does not appear in metadata, it may simply mean the OP does not publish a scope list. Do not infer that only `openid` or no scopes are supported. Clients should consult provider documentation or approved registration configuration. Metadata also does not guarantee that every scope will be granted to every client or every user.

## 5. Token endpoint authentication method: how does the client authenticate to the AS?

`token_endpoint_auth_methods_supported` lists the methods a client can use to authenticate at the token endpoint. This is **client authentication**, typically applicable to confidential clients or clients holding keys/certificates. It is neither an end-user authentication method nor how a resource server validates an access token.

Common methods:

| Method | How it works | Notes |
| --- | --- | --- |
| `client_secret_basic` | Sends `client_id` and `client_secret` via HTTP Basic Authentication. | Common for confidential clients; always use TLS and protect the secret. |
| `client_secret_post` | Sends `client_id` and `client_secret` in the token request body. | May be supported for compatibility; avoid leaking request bodies containing secrets into logs and use only when required by provider configuration. |
| `client_secret_jwt` | Client builds a JWT assertion signed with the shared secret; AS verifies the signature. | Requires secret management, assertion expiration, and replay protection. |
| `private_key_jwt` | Client signs a JWT assertion with its private key; AS verifies using the registered or appropriately published public key. | Avoids sharing symmetric secrets; requires key management, `kid`, expiration, and key rotation. |
| `tls_client_auth` | Client authenticates using a CA-issued TLS certificate in mutual TLS. | Suitable for environments with certificate management and PKI infrastructure. |
| `self_signed_tls_client_auth` | Client uses a pre-registered self-signed TLS certificate for authentication. | AS must bind the certificate to the exact client and manage certificate changes. |
| `none` | No client secret or client authentication method is used at the token endpoint. | Intended for public clients; requires PKCE and other appropriate controls. |

A public client such as an SPA or mobile app cannot keep a shared secret in source code or an installation package. Putting `client_secret_basic` in frontend code does not make a client confidential; the secret can be extracted. These clients normally register the `none` method and use Authorization Code + PKCE. Conversely, a backend can store secrets in a secret manager or use private keys/certificates if supported by the provider.

If `token_endpoint_auth_methods_supported` is omitted, OIDC Discovery specifies `client_secret_basic` as the default. Nevertheless, clients must verify their own registered method and provider guidance. Do not automatically fall back to another method when authentication fails; changing auth methods must be configured and registered consistently on both sides.

### Distinguishing three security layers

- **Client authentication at the token endpoint:** proves which client application/service is calling the token endpoint, e.g., via a secret, private key, or certificate.
- **User authentication at the OP:** verifies the user, e.g., via password, passkey, or other authentication factors. This is the OP's login process.
- **Access token validation at the resource server:** verifies that the token was issued by a trusted issuer, intended for the API, and still valid; then enforces scopes and resource policies.

These three layers may all appear within a single flow but answer three different questions. `token_endpoint_auth_methods_supported` describes only the first layer.

## 6. Server metadata, client configuration, and runtime requests

To avoid confusion, separate three distinct stages:

| Stage | Example fields | Meaning |
| --- | --- | --- |
| AS/OP publishes metadata | `grant_types_supported`, `response_types_supported`, `scopes_supported`, `token_endpoint_auth_methods_supported` | Capabilities the server declares it supports. |
| Client registration with AS | `grant_types`, `response_types`, `scope`, `token_endpoint_auth_method`, `redirect_uris` | Configuration boundaries permitted for a specific client. |
| Client runtime request | `grant_type`, `response_type`, `scope`, `redirect_uri`, `code_challenge` | Flow and permissions the client is requesting in a specific transaction. |

For instance, metadata may advertise `client_credentials`, while client `shop-mobile` is registered only for `authorization_code` and `refresh_token`. The mobile client cannot arbitrarily use Client Credentials just because it sees that grant in metadata. Similarly, the server may support `private_key_jwt`, yet a client can use it only if that method is configured and its corresponding key is registered.

## 7. Process for reading metadata and choosing configuration

A practical verification process can follow this order:

1. **Identify a trusted issuer:** obtain the issuer from application configuration or an approved administrative source. Fetch metadata over HTTPS and confirm `issuer` matches exactly.
2. **Read required endpoints:** identify `authorization_endpoint`, `token_endpoint`, and `jwks_uri`; use the exact endpoints advertised by the issuer rather than guessing URLs.
3. **Check grants and responses:** choose `authorization_code` with `response_type=code` for the Authorization Code flow; confirm both are supported and permitted for the client.
4. **Check scopes:** request only scopes needed for the feature. For OIDC, include `openid`; confirm API scopes and `offline_access` against authorization policy.
5. **Select auth method:** public clients typically use `none` with PKCE; confidential clients choose an advertised and registered method while protecting secrets or keys.
6. **Check PKCE:** if the server advertises `code_challenge_methods_supported`, prefer `S256`; never use `plain` when `S256` is available.
7. **Test against the actual client:** verify valid requests succeed, requests using disallowed grants/responses/scopes/auth methods are rejected, and issued tokens carry the expected audience and permissions.

Metadata can change when a provider enables/disables features, changes endpoints, or rotates keys. Applications should have a controlled metadata update and verification workflow, manage caching per policy, and avoid continuing to trust stale configuration when the issuer or trust source changes unexpectedly.

## 8. Common misconceptions

- **Treating grant type and response type as identical:** `response_type=code` appears at the authorization endpoint; `grant_type=authorization_code` appears at the token endpoint.
- **Assuming metadata support means any client may use it:** server capabilities remain bounded by client registration, tenant, consent, and policy.
- **Assuming requested scopes are guaranteed to be granted:** the AS may grant fewer scopes or deny the request; clients must check actual granted permissions.
- **Using an ID Token or access token for client authentication:** issued tokens and client credentials serve different purposes.
- **Embedding a client secret in an SPA or mobile app:** secrets distributed to end users cannot stay confidential. Use a public client with PKCE.
- **Choosing implicit simply because metadata lists it:** technical support does not equal security recommendation. Prefer Authorization Code + PKCE for new apps.
- **Interpreting `none` as skipping all protections:** `none` only means no client authentication method at the token endpoint; clients must still use proper flows, PKCE, and state/nonce validation where applicable.
- **Interpreting a missing field as unsupported:** some metadata fields have specification-defined defaults or are only recommended for publication. Read metadata specifications before drawing conclusions.

## 9. Self-check on a configuration

Using the example metadata at the start of the lesson, suppose mobile app `shop-mobile` needs to sign users in and read orders. Check:

1. Can `response_type=code` and `grant_type=authorization_code` be selected?
2. Which scopes are needed for OIDC sign-in and reading orders?
3. Why should the mobile app not use `client_secret_basic` with a secret embedded in the installation package?
4. If the client is registered only for `authorization_code` and `refresh_token`, can it call `client_credentials` simply because server metadata lists that grant?
5. If metadata omits `scopes_supported`, what should be checked before concluding `orders.read` is unsupported?

A sound configuration for this scenario is Authorization Code + PKCE with `response_type=code`, minimal scopes such as `openid orders.read`, and client authentication method `none` if the OP allows public clients. The AS must still validate the client, redirect URI, PKCE, and consent per policy; the resource server continues to verify the access token and per-order access permissions.
