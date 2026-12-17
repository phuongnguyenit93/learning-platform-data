# Handling Error Callbacks Without Leaking Data

## Lesson Objectives

After this lesson, learners can identify error responses at an OAuth 2.0/OpenID Connect (OIDC) callback, validate `state` and issuer before processing, distinguish errors from the authorization endpoint from errors during code exchange at the token endpoint, display safe messages to users, and record sufficient logs for investigation without exposing authorization codes, tokens, authentication secrets, or personal data.

This lesson belongs to the **SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC** module. The module helps distinguish OAuth 2.0 used for authorization from OIDC used for authentication, and covers authorization codes, PKCE, scopes, access tokens and ID tokens, token verification, session management, consent, refresh and revocation, attack defenses, and application across web, mobile, and services. The content is at the general protocol and security architecture level, independent of Java, Spring, or any specific framework.

## When Do Error Callbacks Occur?

In the Authorization Code Flow, the client redirects the user agent to the authorization endpoint so the user can sign in and grant permissions. After processing the request, the authorization server redirects the browser back to the registered `redirect_uri`. The response may be a success with an authorization code or an error if the request cannot be completed.

For example, the user denies consent, the client is not permitted to use the requested grant, authorization request parameters are invalid, or the provider is temporarily unavailable. In these situations, the authorization server may return error parameters to the callback instead of returning `code`.

An error response is not a successful transaction. The client must not attempt to exchange a nonexistent authorization code, must not create a login session from an error response, and must not bypass callback checks simply because the user sees a notice from the provider.

## Shape of an Error Response

For a query-based authorization response, the callback might receive a URL similar to:

```http
GET /oauth/callback?error=access_denied&state=STATE_VALUE HTTP/1.1
Host: app.example.com
```

Common error parameters:

| Parameter | Meaning | Safe Handling |
|---|---|---|
| `error` | Machine-readable error code, such as `access_denied` or `invalid_request`. | Match against a known list of error codes; do not use directly as HTML content or page names. |
| `error_description` | Textual error description intended for developers or readers. | Treat as external input; do not reflect verbatim into the UI or logs. |
| `error_uri` | Reference URI with information about the error. | Do not automatically redirect users to this URI; use only per trust policy and source validation. |
| `state` | Value binding the response to the initial authorization request if the client sent state. | Match against the pending transaction before trusting or processing the error. |
| `iss` | May appear in the authorization response under issuer identification mechanisms, if supported by the provider. | Match against the issuer bound to the initial transaction to avoid authorization server confusion. |

A successful response typically contains `code` and `state`; an error response typically contains `error` along with optional fields. The client must handle these two forms as separate branches. Depending on the response mode, the response may be delivered via query string, fragment, or a POST to the callback, so the endpoint must support the registered method and format.

The following example merely illustrates an error response; actual content depends on the provider:

```text
https://app.example.com/oauth/callback
  ?error=access_denied
  &error_description=The%20user%20denied%20the%20request
  &state=STATE_VALUE
```

Do not assume `error_description` is always present, uses a fixed language, or is suitable for direct display to end users.

## Order of Processing an Error Callback

The callback is a security boundary. Before displaying messages or changing session state, the client must verify that the response belongs to a transaction it initiated.

```mermaid
flowchart TD
    A[Receive callback] --> B[Validate HTTP method and response format]
    B --> C[Look up pending authorization transaction]
    C --> D{State valid and matching?}
    D -- No --> X[Reject response, log security event]
    D -- Yes --> E{Issuer sent and matching?}
    E -- Mismatch --> X
    E -- Matches or N/A --> F{error parameter present?}
    F -- Yes --> G[Map error code to safe message]
    G --> H[Close transaction, clear temporary data]
    H --> I[Redirect to clean result page]
    F -- No --> J[Validate code and proceed to code exchange]
```

A practical sequence:

1. **Receive callback on the right endpoint.** Process callbacks only at the registered URI and configured response mode. Never accept a callback URL designated by an untrusted parameter.
2. **Locate the pending transaction.** Retrieve the transaction/session corresponding to the browser or client that started authorization. The transaction must have an expiration time and be created prior to redirecting the user.
3. **Validate `state`.** If the client sent state, the response must return the corresponding state and the value must match the incomplete transaction exactly. Missing state, mismatched state, expired state, or already-used state are all reasons to reject the entire response.
4. **Validate issuer where applicable.** For applications supporting multiple authorization servers, confirm the response came from the issuer bound to the transaction. If the provider supports the `iss` parameter in the authorization response, verify it using the implemented mechanism.
5. **Branch on success or error.** If `error` is present, execute the error branch; do not call the token endpoint. If no error is present, validate required success parameters such as the authorization code before proceeding with PKCE and token exchange.
6. **Terminate the transaction.** Mark the transaction as processed once and delete temporary state, nonce, and PKCE verifier per policy, even when the user denies consent or the provider returns an error.
7. **Return a safe result.** Redirect the user to a result page containing no sensitive parameters in the URL. Do not reflect provider-sent content into HTML.

State validation remains essential when a callback contains an error. If the client skips state checks on the error branch, an attacker can forge error responses, disrupt user transactions, or cause the application to display incorrect state.

## Common Errors at the Authorization Endpoint

`error` is a machine-readable code. Common codes in OAuth 2.0/OIDC include:

| Error Code | Possible Cause | Appropriate Response |
|---|---|---|
| `access_denied` | The user denied consent or the authorization server denied permission per policy. | Inform the user that permission was not granted and allow them to return to the app; do not auto-retry to force approval. |
| `invalid_request` | Missing required parameter, duplicate parameter, or invalid value. | Log transaction ID and error code; inspect request configuration on the developer side. User only needs a generic notice. |
| `unauthorized_client` | Client is not permitted to use the requested grant, response type, or operation. | Report that login/connection is currently unavailable; investigate client configuration. |
| `unsupported_response_type` | Authorization server does not support the requested response type or client lacks permission to use it. | Halt the transaction and check protocol configuration. |
| `invalid_scope` | Scope is invalid, unauthorized, or unsupported. | Do not silently drop required security scopes; review scopes and request only appropriate permissions. |
| `server_error` | Authorization server encountered an unexpected error processing the request. | Display a temporary error with a reference code; avoid disclosing internal details. |
| `temporarily_unavailable` | Provider is temporarily unable to handle the request. | Allow bounded retry later; avoid continuous redirect loops. |

OIDC may additionally use errors such as `login_required`, `interaction_required`, `consent_required`, or `account_selection_required` depending on the flow and context. The client should handle only codes supported by the protocol/provider; unknown codes must be treated as unknown errors and handled via a safe branch.

Do not infer a specific root cause from a single error code if the provider does not guarantee that meaning. For example, `access_denied` could result from user denial or server policy, so a neutral message like “Unable to complete the authorization request” is often more appropriate than asserting an unconfirmed cause.

## Distinguishing Callback Errors from Token Endpoint Errors

Callback errors occur in the authorization response via the user agent. Token endpoint errors occur after the client receives a valid authorization code and sends a back-channel request to exchange the code. The two error classes differ in where they occur, their data, and how they are handled.

| Distinction | Authorization Callback | Token Endpoint |
|---|---|---|
| Communication channel | Typically via browser or registered response mode. | Client calls authorization server directly over HTTPS. |
| Key data | `error`, `state`, possibly `error_description`, `error_uri`, `iss`. | Error code in token endpoint response; not a browser callback. |
| Examples | `access_denied`, `invalid_request`, `temporarily_unavailable`. | `invalid_grant`, `invalid_client`, `invalid_scope`, `unauthorized_client`. |
| Primary checks | Validate state, issuer, and pending transaction. | Check error code, code status, PKCE, redirect URI, and client authentication per context. |
| Action | Do not exchange code; close transaction and display safe result. | Do not use tokens; handle error by type, do not retry infinitely, and do not expose credentials. |

For example: if the callback returns `error=access_denied`, the client has no authorization code to exchange. If the callback returns a code but the token endpoint returns `invalid_grant`, the client passed authorization but code exchange failed—possibly due to an expired code, already-used code, wrong redirect URI, or mismatched PKCE verifier. Do not collapse both situations into a single technical message in logs.

## Preventing Data Leakage via URLs and Logs

Callbacks may carry data that requires protection. In the Authorization Code Flow, the authorization code appears in the callback URL under the common query response mode. Error callbacks may contain `error_description`, state, and other parameters. Although state is not typically a secret like the verifier, the full URL can still reveal information about the transaction or user.

### Places That May Store Callback URLs

- Access logs of web servers, reverse proxies, load balancers, CDNs, or WAFs.
- APM, distributed tracing, error trackers, and analytics systems.
- Browser history, screenshots, or support transcripts.
- The `Referer` header when the callback page loads resources or navigates to another domain.
- Debug logs, exception messages, and client-side crash reports.

### Leakage Mitigation Measures

1. **Do not log full callback query strings.** Configure web servers, proxies, CDNs, APM, and applications to strip or mask parameters such as `code`, `state`, `error_description`, `access_token`, `id_token`, and `refresh_token` from logs. Do not log Authorization headers or session cookies.
2. **Keep tokens out of URLs.** Authorization Code Flow returns only a code via the callback; do not use the implicit flow or place access/refresh tokens in query strings or fragments. Do not place verifiers or client secrets in URLs.
3. **Redirect to a clean URL after processing.** Once the callback has been verified and processed, the backend can return a `303` redirect to a clean result page. For browser-based applications, replace the current URL with a clean URL after storing needed state. Do not retain codes or error descriptions in the URL of the subsequent page.
4. **Restrict third-party resources.** The callback page should be minimal, loading no third-party analytics, ads, images, or scripts before stripping transaction data from the URL.
5. **Set protective headers.** Consider `Cache-Control: no-store` and `Pragma: no-cache` for callback responses; use `Referrer-Policy: no-referrer` to prevent the callback URL from being sent in Referer. Apply an appropriate CSP if the page contains HTML content.
6. **Do not store raw errors in telemetry.** Record only normalized error codes, transaction IDs, identified issuers, and necessary timestamps. Strip personally identifiable information and uncontrolled description content.

Example redirect after processing a callback:

```http
HTTP/1.1 303 See Other
Location: https://app.example.com/sign-in/result
Cache-Control: no-store
Pragma: no-cache
Referrer-Policy: no-referrer
```

The clean result page should receive only a random reference ID or a short-lived internal status code, never the full `error_description` or token in the query string.

## Displaying Safe Messages to Users

User-facing messages should be clear enough for them to know whether the action succeeded and what the next step is, without revealing client configuration, internal endpoints, stack traces, database table names, secrets, or raw provider response payloads.

A safe mapping approach:

| Scenario Group | Displayable Message |
|---|---|
| User denied permission | “You did not grant connection permission. You can go back and try again when ready.” |
| Provider requires interaction/re-login | “Your login session has expired. Please start signing in again.” |
| Provider temporarily unavailable | “The sign-in service is currently unavailable. Please try again later.” |
| Client request or configuration error | “Unable to complete sign-in. If the issue persists, contact support and provide the reference code.” |
| Unknown error | “An error occurred while connecting the account. Please try again or contact support.” |

Display principles:

- Use a list of known error codes to select pre-written messages.
- Do not insert `error_description` directly into HTML, templates, JavaScript, or support notices.
- If a provider-sent value must be displayed, encode it for the output context and bound its length; however, standardized messages are normally preferable.
- Never display access tokens, authorization codes, refresh tokens, client secrets, state, nonce, verifiers, or ID tokens.
- Do not reveal whether a user exists in the system if doing so could aid account enumeration.
- Provide a reference code so support can locate the internal event without asking the user to send a URL containing transaction data.

## Logging and Monitoring Without Recording Secrets

Logs are valuable for troubleshooting errors and detecting attacks, but they do not need credentials or raw callback data. A structured event might record:

```json
{
  "event": "oauth_callback_error",
  "correlation_id": "corr-7f31a9",
  "issuer_id": "provider-main",
  "client_id": "calendar-web",
  "error_code": "access_denied",
  "state_validation": "passed",
  "transaction_result": "denied",
  "timestamp": "2026-12-04T10:30:00Z"
}
```

This is an illustrative example. `correlation_id` should be an internal reference ID containing no personal information. You can record configured client/issuer IDs, normalized error code, state validation outcome, transaction outcome, and timestamp. Do not log full URLs, query strings, bodies containing credentials, tokens, cookies, or login credentials.

Operational measures:

- Enforce role-based access control on logs and limit retention according to need.
- Redact sensitive data at every layer, including proxies, APM, and support tools.
- Alert on spikes in error callbacks, state mismatches, wrong issuers, or unusual repeated errors.
- Do not log raw state solely for searching; use an internal correlation ID linked to the transaction.
- When deep investigation is needed, retrieve additional details from a controlled, audited transaction store rather than asking users to send tokens or callback URLs.

## Handling Errors Without Creating Open Redirects or XSS

Error callbacks often tempt applications to send users to a result page or back to the previous page. This is an easy place to introduce an open redirect if the application accepts a target URL from the query string, `error_uri`, `state`, or `return_to` and redirects without validation.

- Redirect only to internal paths or approved redirect URIs.
- If preserving the page the user wanted to return to, store a validated relative path in the server-side transaction; do not trust arbitrary URLs from provider responses.
- Never use `error_uri` as an automatic navigation target.
- Do not render raw error data onto the page; encode data for context if display is truly necessary.
- Do not build HTML from error strings, provider names, or callback parameters without safe handling.
- Set an appropriate CSP and avoid unnecessary inline scripts on the callback page.

An attacker can send a forged request directly to the callback with `error_description` containing HTML or JavaScript. If the application reflects this content, the callback becomes an XSS vector. State validation identifies the transaction, but does not replace output encoding and redirect controls.

## Handling Retries and Transaction State

Not every error should be retried automatically. A user denying consent is a decision to respect; a misconfigured request must be fixed in the application; transient errors may be retried later with limits; invalid state must be rejected immediately.

| Situation | Should Auto-Retry? | Handling Approach |
|---|---|---|
| `access_denied` | No. | Close transaction and wait for user to initiate again intentionally. |
| `invalid_request`, `unauthorized_client`, `unsupported_response_type` | Do not repeat the same request. | Log configuration error and fix the root cause. |
| `temporarily_unavailable`, `server_error` | Possibly, but only when permitted by user or policy. | Use backoff, cap retry count, and avoid redirect loops. |
| Missing/mismatched state or wrong issuer | No. | Reject callback, do not exchange code, and do not create session. Log security event safely. |
| `invalid_grant` at token endpoint | Do not retry old code indefinitely. | Cancel current code transaction and initiate a new authorization if needed. |

Each authorization transaction should be processed only once. Once an error callback has been validated, the client marks the transaction complete and deletes the verifier, nonce, state, and related temporary data. This prevents an old response from being replayed to alter application state.

If the application cannot find a matching transaction, it must not automatically create a new transaction from callback parameters. Reject the response and return the user to a safe starting point.

## Example: User Denies Calendar Connection

A calendar application requests the `calendar.read` scope. The user signs in at the provider but chooses to deny consent. The provider redirects the browser back to the callback with `error=access_denied` and the original state.

The backend looks up the pending transaction, verifies that state matches, and confirms the issuer is the selected provider. Because the response contains `error`, the backend does not call the token endpoint. The application marks the transaction as denied, deletes temporary PKCE verifier and nonce, and logs an `oauth_callback_error` event with a reference ID and normalized error code. The backend returns a redirect to a clean result page.

The user sees the message “You did not grant calendar connection permission. You can try again when ready.” The page does not display `error_description`, the callback URL, or state. Logs contain no query strings or credentials. The user can intentionally start a new transaction if desired.

## Error Callback Handling Checklist

- Did the callback arrive at the exact registered URI and response mode?
- Does the authorization transaction exist, remain valid, and remain unprocessed?
- Is `state` validated on both success callbacks and error callbacks?
- Is the issuer bound to the transaction and verified when supported?
- When `error` is present, does the application stop before the authorization code exchange step?
- Are `error_description` and `error_uri` treated as untrusted external data, never reflected or auto-navigated?
- Do logs across the application, proxy, CDN, and APM strip query strings and credentials?
- Does the callback page avoid third-party resources and use appropriate anti-cache/referrer headers?
- Do users receive standardized messages with a reference code instead of internal errors?
- Is the transaction terminated once with temporary state, nonce, and verifier deleted?
- Does retry logic respect user denials and avoid redirect loops?

## Self-Check

1. How does an authorization callback error differ from an error at the token endpoint?
2. Why must `state` be verified even when the callback response contains `error`?
3. What risks can `error_description` and `error_uri` introduce if displayed or used directly?
4. Which infrastructure components can inadvertently record callback URLs?
5. Why should you redirect to a clean URL after processing a callback?
6. Which fields should be logged to investigate errors without storing authorization codes or tokens?
7. When a user denies consent, why should the application not automatically repeat the authorization request?

When handling error callbacks, verify the transaction and issuer first, classify the error code, terminate the transaction strictly once, and display only standardized messages. Protecting URLs, logs, callback pages, and redirect paths enables the application to handle failures clearly without turning error responses into data leaks or attack vectors.
