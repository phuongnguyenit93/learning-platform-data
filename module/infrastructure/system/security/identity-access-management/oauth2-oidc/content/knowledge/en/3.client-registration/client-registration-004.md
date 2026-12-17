# Registering Redirect URIs and Post-Logout Redirect URIs

In OAuth 2.0 and OpenID Connect (OIDC), a redirect URI specifies where the authorization server is permitted to send the user's browser or user agent back after an authorization step. With OIDC, a post-logout redirect URI specifies where the OpenID Provider is permitted to send the user back after handling a logout request. Both addresses are part of the per-client trust configuration.

In the `SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC` module, properly registering and validating these URIs helps protect the Authorization Code flow, PKCE, login sessions, and logout across web, mobile, and service applications. The principles below apply independently of programming language or framework.

## 1. What Is a Redirect URI?

`redirect_uri` is the endpoint to which the authorization server (AS) sends the authorization response after the user completes or denies the request. In the Authorization Code Flow, if the user approves, the response typically contains an authorization code and `state`; if the request is denied, the response contains error details. The client receives the code at this endpoint and then sends the code to the token endpoint to exchange it for tokens.

Example of a web application registering a callback:

```text
https://shop.example.com/oauth/callback
```

When the client sends an authorize request, it supplies the registered `redirect_uri`. The AS checks this address before returning the response. If the user approves, the browser is redirected to the callback with the authorization code. The callback needs to verify `state`, process the response matching the initiated request session, and complete the code exchange according to OAuth rules.

Redirect URI is not an arbitrary URL for the client to pass on every login. The AS must know in advance which addresses the client is permitted to receive responses at. This list is typically configured in the identity provider's admin portal or declared via Dynamic Client Registration.

## 2. Registering Redirect URIs for a Client

When registering a client, the `redirect_uris` attribute contains the list of endpoints receiving authorization responses. Example registration metadata for a web application:

```json
{
  "client_name": "Shop Web",
  "redirect_uris": [
    "https://shop.example.com/oauth/callback",
    "https://admin.example.com/oidc/callback"
  ]
}
```

This is an illustrative configuration example. Providers may use an admin UI or registration API with corresponding representations. Each URI must point to an endpoint controlled by the application and be configured specifically for the right client.

When processing an authorize request, the AS must match the submitted URI against the registered list. Current OAuth security guidance requires exact string matching of redirect URIs, except for the dynamic port exception for loopback redirect URIs of native applications. Do not normalize URIs automatically, ignore trailing `/`, accept wildcards, or treat similar-looking paths as equivalent.

For example, if the client registered:

```text
https://shop.example.com/oauth/callback
```

then the following addresses are not the same registered value:

```text
https://shop.example.com/oauth/callback/
https://shop.example.com/oauth/other-callback
http://shop.example.com/oauth/callback
https://shop.example.com:8443/oauth/callback
```

Differences in scheme, host, port, or path can cause the AS to reject the request. Therefore, the client must send the exact configured URI. If `redirect_uri` is sent in the authorize request, the client must also use the exact same value in the authorization code exchange request at the token endpoint according to OAuth 2.0 rules.

### Choosing URIs by Application Type

| Client type | Common URI format | Security notes |
| --- | --- | --- |
| Web server-side | `https://app.example.com/oauth/callback` | Use HTTPS in deployment environments; endpoint must be controlled by the application. |
| SPA running in browser | HTTPS callback of the application origin or a dedicated endpoint | Clients running in the browser are public clients; use Authorization Code + PKCE and do not rely on a client secret embedded in frontend code. |
| Mobile app | Claimed HTTPS URI (Universal Links/App Links) or app-specific custom scheme | Prefer HTTPS links with verified domain ownership. If using a custom scheme, pick a unique scheme; use the system browser and PKCE. |
| Desktop app | Loopback URI on `localhost` or loopback IP address | Can use a dynamic port per run; AS must apply the loopback exception for native apps rather than requiring a fixed port. |

Native applications are public clients because they cannot keep shared secrets inside installations on user devices. RFC 8252 recommends using an external user-agent, such as the system browser, and Authorization Code with PKCE. For custom URI schemes, use a scheme based on a reverse domain controlled by the organization to reduce collision or hijacking risks by other apps. For loopback redirects, listen only on the loopback interface and only for the duration needed to receive the response.

## 3. Why Must Redirect URIs Be Matched Exactly?

Authorization codes are sent through the user agent. If the AS sends a code to an address controlled by an attacker, the attacker can attempt to obtain the code and exchange it for tokens. PKCE prevents a party that only steals the code from using it without `code_verifier`, but PKCE is not a reason to accept arbitrary redirect URIs.

Exact matching mitigates attack patterns such as:

- **Open redirect:** an endpoint registered to receive responses redirects the user to an arbitrary URL specified by an input parameter. An attacker can abuse this trusted endpoint to route responses or codes elsewhere.
- **Overly broad wildcard registration:** if `https://*.example.com/callback` is accepted, a hijacked or weakly configured subdomain can become an unintended response destination.
- **Similar or mutated URIs:** stripping trailing `/`, dropping ports, or altering encoding can cause the AS to accept an endpoint different from the one the client owner registered.
- **Sharing a callback across multiple clients without validation:** a response may be sent to the wrong application or wrong environment if client configuration and checks are not strict.

The callback should process the OAuth/OIDC response and then redirect the user to a defined internal page. Avoid building the callback as a generic redirect service accepting `return_to`, `next`, or `url` from untrusted data. If the application needs to return to the original page, store the destination in client-side session state and permit only controlled internal paths.

`state` binds the authorize response to the initiated request and helps prevent CSRF. PKCE binds the authorization code to the client that created `code_verifier`. The two mechanisms complement each other and do not replace proper redirect URI registration.

## 4. Post-Logout Redirect URI in OpenID Connect

Logging out of an application and logging out of the Single Sign-On session at the OpenID Provider are related but distinct operations. An application can clear its local session; if it wants to end the session at the OP, the application can initiate OIDC RP-Initiated Logout.

In this mechanism, the client sends a request to the OP's logout endpoint (usually published via OIDC metadata) and may supply `post_logout_redirect_uri`. After processing the logout request, the OP may redirect the user back to this address. The URI must be pre-registered in the client's `post_logout_redirect_uris` metadata.

Configuration example:

```json
{
  "client_name": "Shop Web",
  "redirect_uris": [
    "https://shop.example.com/oauth/callback"
  ],
  "post_logout_redirect_uris": [
    "https://shop.example.com/logout/callback",
    "https://shop.example.com/goodbye"
  ]
}
```

The two lists serve distinct purposes:

| Attribute / parameter | When used | Meaning |
| --- | --- | --- |
| `redirect_uris` / `redirect_uri` | During the authorize flow | Destination receiving authorization responses, such as the authorization code. |
| `post_logout_redirect_uris` / `post_logout_redirect_uri` | During OIDC RP-Initiated Logout | List of addresses permitted to receive the user after the OP processes logout. |

The plural attribute name in registration metadata is `post_logout_redirect_uris`; the singular parameter in the logout request is `post_logout_redirect_uri`. This is an extension of OIDC RP-Initiated Logout, not a standardized logout parameter in OAuth 2.0 core. A system implementing only OAuth 2.0 without OIDC support may have its own logout mechanism.

The OP must verify whether the requested `post_logout_redirect_uri` exactly matches a registered URI for the client before redirecting the user. An address being in `redirect_uris` does not automatically make it valid for the logout step; it must be registered separately in the post-logout list if required by the OP.

Example of a simplified OIDC logout request:

```http
GET /connect/logout?post_logout_redirect_uri=https%3A%2F%2Fshop.example.com%2Flogout%2Fcallback&state=logout-7f3a HTTP/1.1
Host: identity.example.com
```

The application may also send `id_token_hint` so the OP identifies the associated session or user. If `state` is sent, the application must verify the returned value to bind the response to the initiated logout request. Do not treat the browser returning to the callback as sole proof that every session across every system has ended: the application must still clear its local session, while logout status in other systems depends on corresponding coordination mechanisms.

## 5. Designing a Secure Logout Endpoint

The post-logout callback typically displays a signed-out page or takes the user to a fixed page in the application. This endpoint should:

1. Serve only the client and registered URIs; never accept arbitrary target URLs from users.
2. Verify `state` if the application sent state in the logout request.
3. Clear local session cookies with matching cookie attributes and invalidate the server-side session if the architecture uses server-side sessions.
4. Never display tokens, authorization codes, or sensitive information in URLs, error pages, or logs.
5. Never assume that the callback being invoked means every SSO session, sessions in other apps, or tokens have been revoked.

Logging out at the OP and revoking tokens are separate mechanisms. RP-Initiated Logout asks the OP to handle the user's login session according to the OP's capabilities; if refresh tokens or access tokens must be invalidated, the client or session management system must use an appropriate revocation mechanism. An already-issued JWT access token may continue to be accepted by an RS until expiration if the RS lacks additional state or revocation checks.

## 6. Managing Redirect URIs by Environment

Each environment typically has its own hostname and callbacks. Configure explicit lists for development, staging, and production, for example:

| Environment | Authorization callback | Post-logout callback |
| --- | --- | --- |
| Development | `http://localhost:3000/oauth/callback` (used only in development per appropriate policy) | `http://localhost:3000/logout/callback` |
| Staging | `https://staging.shop.example.com/oauth/callback` | `https://staging.shop.example.com/logout/callback` |
| Production | `https://shop.example.com/oauth/callback` | `https://shop.example.com/logout/callback` |

Do not include development addresses in production clients unless there is a clear requirement. Permission to alter client configuration must be restricted to responsible personnel, under change control, and reviewed when domains, applications, or environments are decommissioned. When changing hostnames or callback paths, update client configuration and application code synchronously before deployment.

## 7. Common Misconfiguration Scenarios

- **Using wildcards to reduce management effort:** wildcards broaden the scope of endpoints that can receive codes or logout responses. Register each URI explicitly.
- **Using HTTP for production web callbacks:** response data can be observed or modified in transit. Use HTTPS for web callbacks outside the native exceptions permitted by standards.
- **Confusing authorize callbacks with logout callbacks:** the two parameters serve two different phases and two different registered lists. Manage them independently.
- **Letting callbacks redirect to arbitrary URLs:** the endpoint becomes an open redirector. Redirect only to defined and controlled internal destinations.
- **Checking URIs only on the client:** the client can be modified or requests crafted manually. The AS/OP must perform matching against the registered list.
- **Assuming PKCE allows skipping redirect URI checks:** PKCE protects authorization codes from being used by parties lacking the verifier, but does not fix misdirected redirects or overly broad trust configurations.
- **Using generic custom schemes for multiple mobile apps:** other apps can register the same scheme and compete to receive callbacks. Use a unique reverse-domain scheme or verified claimed HTTPS URIs.
- **Not checking state after logout:** responses can be mismatched with another request. Bind state to the pending logout request and verify it on return.

## 8. Pre-Deployment Checklist

- [ ] Each client has a specific list of redirect URIs controlled by the organization.
- [ ] Production web callbacks use HTTPS and contain no wildcards.
- [ ] The AS performs exact URI matching; loopback port exceptions apply strictly to native apps.
- [ ] Authorization requests and token requests use the same `redirect_uri` when required by OAuth rules.
- [ ] Callbacks verify `state`, use PKCE for public clients, and do not act as open redirectors.
- [ ] OIDC clients separately register `post_logout_redirect_uris` for allowed logout destinations.
- [ ] Logout requests use only registered `post_logout_redirect_uri` values and verify `state` if sent.
- [ ] Local sessions, OP sessions, and token state are handled by the proper mechanism at each layer.
- [ ] Environment-specific URIs are reviewed upon domain changes, application deployments, or service decommissioning.

Accurate URI registration ensures the AS and OP forward responses only to endpoints declared by the client. Combined with `state`, PKCE, HTTPS, session management, and configuration change controls, applications reduce the risk of authorization code leakage, misdirected redirects, and inconsistent logout handling.
