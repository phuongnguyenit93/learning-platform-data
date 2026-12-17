# Invalid_request, unauthorized_client, and unsupported_grant_type

When an OAuth 2.0 client sends a request to an authorization server (AS), the AS may reject it because the request is malformed, the client is not permitted to use a grant, or the AS does not support the requested grant type. The three errors **invalid_request**, **unauthorized_client**, and **unsupported_grant_type** frequently appear near each other in logs, yet they indicate three distinct root causes. Accurate diagnosis helps fix the right configuration layer without relaxing redirect URIs, disabling client authentication, or switching to a weaker grant.

**invalid_request** indicates that the request is missing or has invalid parameters or structure; **unauthorized_client** indicates that the client was identified but is not permitted to use the grant/flow; **unsupported_grant_type** indicates that the AS does not support the `grant_type` value sent to the token endpoint. Identify the endpoint, HTTP method, request parameters, and response before drawing conclusions.

## 1. Reading an OAuth error response correctly

RFC 6749 specifies that the AS returns the error code in the `error` parameter, optionally accompanied by `error_description` for a human-readable explanation and `error_uri` pointing to documentation. How the error is returned depends on the endpoint:

| Location | Common format | What to check |
|---|---|---|
| Authorization endpoint | Redirect to a valid redirect URI with `error` and optionally `state`; or a local error page if redirecting safely is not possible. | Client ID, redirect URI, response type, scope, state, and request structure. |
| Token endpoint | HTTP error response with a JSON body containing `error`, and optionally `error_description` and `error_uri`. | `grant_type`, grant parameters, client authentication, and client grant configuration. |

Token endpoint example:

~~~http
HTTP/1.1 400 Bad Request
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{
  "error": "invalid_request",
  "error_description": "The grant_type parameter is missing"
}
~~~

Clients should use `error` as the machine-readable code. `error_description` is supplemental information that may vary across providers and should not be parsed to drive business logic. Do not display raw technical descriptions to users if they expose internal configuration or data.

Do not log access tokens, refresh tokens, authorization codes, client secrets, private keys, or the full `Authorization` header. During investigation, log the endpoint, timestamp, client ID, correlation/request ID, error code, and relevant parameter names after redacting sensitive values.

## 2. Distinguishing the three error codes

| Error code | OAuth 2.0 meaning | Common causes | First check |
|---|---|---|---|
| invalid_request | Missing a required parameter, invalid parameter value, duplicate parameter, or invalid request structure. | Missing `grant_type`/`code`, wrong `redirect_uri`, parameter in wrong location or wrong encoding, malformed request. | Compare the actual request against the endpoint and flow requirements. |
| unauthorized_client | The client is not authorized to use the corresponding authorization grant or response type. | Grant not enabled for the client, client type/policy forbids the flow, response type not registered. | Check client registration and policy. |
| unsupported_grant_type | The token endpoint does not support the submitted `grant_type` value. | Typo in grant type string, extension grant not implemented/enabled, wrong endpoint called. | Verify exact `grant_type` and AS capabilities. |

Do not infer the root cause solely from UI messages. Some providers display generic messages or internal codes; compare the error code, endpoint, and actual request against the provider's documentation.

## 3. invalid_request: malformed request or missing parameters

`invalid_request` usually indicates an issue in the outgoing request itself rather than invalid credentials or client permissions. RFC 6749 uses this error when a request is missing a required parameter, includes an invalid parameter value, includes a parameter more than once, or is otherwise malformed.

Example token request missing `grant_type`:

~~~http
POST /token HTTP/1.1
Host: id.example.com
Content-Type: application/x-www-form-urlencoded

code=AUTHORIZATION_CODE&
redirect_uri=https%3A%2F%2Fapp.example.com%2Fcallback
~~~

For the Authorization Code Grant, the request must include `grant_type=authorization_code` and `code`; `redirect_uri` must be sent when flow rules require matching against the authorization request. A client using PKCE must send `code_verifier`. A confidential client must also authenticate using its registered method.

Basic structure example:

~~~http
POST /token HTTP/1.1
Host: id.example.com
Content-Type: application/x-www-form-urlencoded

grant_type=authorization_code&
code=AUTHORIZATION_CODE&
redirect_uri=https%3A%2F%2Fapp.example.com%2Fcallback&
code_verifier=ORIGINAL_PKCE_VERIFIER
~~~

Common causes:

- Missing `grant_type`, `code`, `refresh_token`, `client_id`, or another required grant parameter.
- Sending a parameter to the wrong endpoint, such as `code_verifier` at the authorization endpoint instead of the token endpoint.
- Sending JSON when the token endpoint requires `application/x-www-form-urlencoded` per OAuth core.
- Incorrect URL/form encoding that alters `redirect_uri`, `scope`, or a grant parameter.
- Sending the same parameter multiple times with different values.
- `redirect_uri` does not match the URI used in the authorization request or does not match the client registration.
- Using an extension parameter that the AS does not support or for which the profile requires a different format.

Troubleshooting workflow: identify the endpoint; record parameter names without secrets/tokens; verify against the flow; check content type and encoding; check for missing, duplicate, or misplaced parameters; verify `redirect_uri`; then initiate a fresh request. Authorization codes are typically single-use—do not replay an old code unless you are certain the AS has not consumed it.

## 4. unauthorized_client: client is not permitted to use the flow/grant

`unauthorized_client` is not synonymous with "wrong client ID or secret." It indicates that the client is not authorized to use the authorization grant or response type under the AS policy. The client may exist and be properly identified, yet lack permission for that grant.

Examples:

- Client `web-reporting` is registered only for the Authorization Code Grant, but the application sends `grant_type=client_credentials`.
- A public client attempts to use a grant or authentication method restricted by policy to confidential clients.
- The client requests a response type/flow not included in its allowed configuration.
- The grant is enabled in the test environment but not enabled in production.

Check the client registration, especially the `grant_types` and `response_types` lists. Example:

~~~json
{
  "client_id": "web-reporting",
  "grant_types": ["authorization_code", "refresh_token"],
  "response_types": ["code"]
}
~~~

If this client sends a Client Credentials Grant, the AS may return `unauthorized_client` because the grant is not enabled. Do not enable every grant for every client. Choose the flow based on the use case: Authorization Code + PKCE for user-facing apps; Client Credentials/workload identity for machine-to-machine services; Device Authorization for input-constrained devices if supported by the AS.

### Distinguishing from invalid_client

`invalid_client` relates to failed client authentication, such as a wrong secret, an unrecognized client, or an invalid authentication method. `unauthorized_client` concerns whether an already identified client is allowed to use a specific grant/flow.

| Scenario | Possible error |
|---|---|
| Client ID does not exist or secret is incorrect. | invalid_client |
| Client authenticates successfully, but `client_credentials` grant is not allowed. | unauthorized_client |
| Client sends malformed `grant_type` or is missing a parameter. | May be `invalid_request` or `unsupported_grant_type` depending on the error. |

Do not rotate secrets or reset credentials when the response is `unauthorized_client`; doing so will not fix grant permissions.

## 5. unsupported_grant_type: AS does not support the requested grant

`unsupported_grant_type` typically appears at the token endpoint when the `grant_type` value is not supported by the AS. Causes include typos/encoding mistakes, using an unimplemented grant type, an extension grant not being enabled, or calling the wrong endpoint.

Example grant type values:

~~~text
authorization_code
refresh_token
client_credentials
urn:ietf:params:oauth:grant-type:device_code
urn:ietf:params:oauth:grant-type:token-exchange
~~~

The URIs above are examples from their respective specifications; support depends on the AS. Do not assume every provider supports the Device Authorization Grant or Token Exchange.

Verify the exact `grant_type`, especially extension URIs; do not accidentally send `response_type` in `grant_type`; check whether a gateway/proxy rewrites or decodes requests; confirm the token endpoint matches the correct issuer; and check the AS version and capability metadata/provider documentation.

Core distinction:

- **unsupported_grant_type:** The AS does not support the specified grant type.
- **unauthorized_client:** The AS identifies the client, but the client is not permitted to use that grant.

An AS might support `client_credentials` for certain clients while disallowing it for `web-reporting`; that yields `unauthorized_client`. If the AS does not implement Token Exchange, requesting that grant type can return `unsupported_grant_type`, even when the client is properly configured for other grants.

## 6. Diagnostics by endpoint and flow

| Stage | Key request data | Errors / items to check |
|---|---|---|
| Discovery/configuration | Issuer metadata | Is the issuer correct; what is the token endpoint; does the AS support the required capability? |
| Authorization endpoint | `response_type`, `client_id`, `redirect_uri`, `scope`, `state`, `nonce`, PKCE challenge | `invalid_request` from missing/invalid parameters; `unauthorized_client` if the response type/flow is not permitted. |
| Token endpoint – authorization code | `grant_type=authorization_code`, `code`, `redirect_uri`, `code_verifier` | `invalid_request` from parameters; `unauthorized_client` from client policy; `unsupported_grant_type` if the AS does not support the grant. |
| Token endpoint – refresh | `grant_type=refresh_token`, `refresh_token` | Is the grant allowed; is the token still valid; what is the rotation/reuse policy? |
| Token endpoint – client credentials | `grant_type=client_credentials`, client authentication, `scope` | Is the client allowed to use the grant, and are the scopes valid? |
| Token endpoint – extension | Grant type URI and extension parameters | Does the AS implement the extension, and is the client authorized to use it? |

The authorization endpoint follows different error-return rules from the token endpoint. If `redirect_uri` is valid and the AS can determine a safe response, the error may be sent back to the client via redirect along with `state`. If the redirect URI is invalid or untrusted, the AS must not redirect to that URI just to report an error; the AS may display an error locally.

## 7. Repeatable isolation procedure

1. Record the error code, HTTP status, endpoint, timestamp, client ID, and correlation ID.
2. Determine whether it is the authorization endpoint or token endpoint; do not conflate callback errors with token exchange errors.
3. Identify the flow: Authorization Code, Refresh Token, Client Credentials, Device Authorization, or an extension grant.
4. Check the HTTP method, content type, required parameters, parameter names, encoding, and duplicate parameters.
5. Verify that `grant_type` matches the specification and is supported by the AS.
6. Verify that the client has registered that grant/response type and that the client type is appropriate.
7. If the error is `invalid_client`, check the authentication method and credentials; do not confuse it with `unauthorized_client`.
8. Check provider-specific policies: consent, scope, resource, tenant, environment, or extension configuration.
9. Run a controlled test with a fresh request and transaction identifiers; do not replay a used authorization code or rotated refresh token.
10. Update the configuration for the right client/environment, add a regression test, and retain the correlation ID.

### Condensed decision tree

~~~mermaid
flowchart TD
    A[OAuth request fails] --> B{Which endpoint?}
    B -->|Authorization| C{Missing or invalid parameters?}
    C -->|Yes| D[Check client_id, redirect_uri, response_type, scope, state]
    C -->|No| E[Check client policy and response type]
    B -->|Token| F{grant_type present and valid syntax?}
    F -->|No| G[invalid_request: fix request structure]
    F -->|Yes| H{Does AS support grant type?}
    H -->|No| I[unsupported_grant_type: check capability/endpoint]
    H -->|Yes| J{Is client permitted to use grant?}
    J -->|No| K[unauthorized_client: check client registration]
    J -->|Yes| L[Check grant parameters, token, and client authentication]
~~~

The decision tree provides directional guidance; the actual AS response and flow specification remain the authoritative source.

## 8. Scenario-based diagnostic examples

**Scenario A – omitted `grant_type`:** A client sends an authorization code to the token endpoint without `grant_type`. The AS returns `invalid_request`. Inspect the form body and add `grant_type=authorization_code` in the right place; do not rotate the client secret or enable new grants.

**Scenario B – Client Credentials not enabled for client:** A service authenticates successfully but sends `grant_type=client_credentials` while its registration only permits `authorization_code` and `refresh_token`. The AS returns `unauthorized_client`. If the machine-to-machine use case is valid, configure a separate confidential client with least-privilege permissions; do not enable this grant for a browser client.

**Scenario C – AS does not support Token Exchange:** A client sends `urn:ietf:params:oauth:grant-type:token-exchange`, but the AS does not implement RFC 8693. The AS returns `unsupported_grant_type`. Verify capabilities/provider version; do not arbitrarily change the grant type to another value.

**Scenario D – confusing with `invalid_client`:** A wrong secret can cause `invalid_client`; a valid secret where the client is not permitted to use the grant can cause `unauthorized_client`. Verify client authentication separately from grant authorization.

## 9. Log security, retries, and client-side error handling

Log the timestamp, environment, issuer alias, endpoint name, client ID, grant/response type, error code, HTTP status, correlation ID, missing/invalid parameter names, and provider request ID if available.

Do not log authorization codes, access tokens, refresh tokens, ID tokens, device codes, client secrets, private keys, client assertions, `Authorization` headers, PKCE verifiers, session cookies, CSRF tokens, or callback URLs containing `code`/`state`.

Do not retry `invalid_request`, `unauthorized_client`, or `unsupported_grant_type` indefinitely; these are typically configuration or request issues that must be fixed. Retries are only appropriate for transient errors per policy, with backoff and limits. Do not replay a used authorization code or a rotated refresh token; initiate a new transaction following the proper flow.

The client should display a safe, understandable message to the user while keeping technical error details in access-controlled internal logs. Do not expose raw `error_description` strings if their contents could reveal configuration or sensitive data.

## 10. Checklist before concluding and applying fixes

1. Confirmed whether the error occurred at the authorization endpoint or token endpoint.
2. Recorded the exact `error`, HTTP status, and correlation ID.
3. Identified the flow/grant the client actually intended to use.
4. `invalid_request`: verified required parameters, duplicate parameters, content type, encoding, and redirect URI.
5. `unauthorized_client`: verified allowed grants/response types in the client registration and AS policy.
6. `unsupported_grant_type`: verified the exact grant type value, endpoint, and AS capabilities.
7. Distinguished `unauthorized_client` from `invalid_client` (client authentication failure).
8. Verified public/confidential client status and the appropriate client authentication method.
9. Checked environment/config versions to rule out differences between test and production.
10. Avoided enabling unnecessary grants or downgrading flows just to make the error disappear.
11. Verified no tokens, codes, secrets, verifiers, cookies, or private keys are logged.
12. Added regression tests for a valid request, missing parameter, unauthorized grant, and unsupported grant.

`invalid_request`, `unauthorized_client`, and `unsupported_grant_type` point respectively to request structure errors, client grant permissions, and AS grant support. Accurate diagnosis requires examining the endpoint, request, and response together. Once these three layers are separated, operations teams can fix parameters, client registration, or authorization server capabilities in the exact right place while keeping OAuth/OIDC protections intact.
