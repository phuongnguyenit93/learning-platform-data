# Refresh Token

A refresh token is a credential used by a client to request new access tokens from an authorization server. It enables an application to continue operating when short-lived access tokens expire, while the granted authorization remains valid. Refresh tokens are issued according to policy; not every application or every OAuth flow receives one. [RFC 6749, Section 1.5](https://www.rfc-editor.org/rfc/rfc6749.html#section-1.5)

In IAM, refresh tokens introduce a trade-off: users have to re-authenticate less frequently, yet the system must protect a credential capable of sustaining access longer than a single access token. Understanding refresh tokens properly is therefore tied directly to permission lifecycles, login sessions, and access revocation capability.

## 1. Distinguishing Access Token, Refresh Token, and Session

Access tokens and refresh tokens have different places of use. The client presents the access token to the API; the refresh token is sent only to the authorization server during the process of requesting a new token. [RFC 6749, Section 1.5](https://www.rfc-editor.org/rfc/rfc6749.html#section-1.5)

Running example throughout the lesson: Lan uses the OrderDesk application to view orders. The hypothetical system comprises OrderDesk, an IAM service, and Orders API.

| Component in the example | Meaning | How it is used |
| --- | --- | --- |
| Access token `AT1` | Permits OrderDesk to call Orders API within granted scope | Sent with requests to Orders API |
| Refresh token `RT1` | Permits OrderDesk to ask IAM to issue the next access token | Sent to IAM's token endpoint |
| OrderDesk session | State of Lan actively using the application | Managed by OrderDesk according to its architecture |
| IAM session | Lan's sign-in state at the identity provider | Managed by IAM |

These are related states, yet they are not one single state. OrderDesk may still be open in the browser when `AT1` has already expired. Conversely, closing the browser window does not prove all tokens have been revoked.

A refresh token is also not a "long-lived access token". If OrderDesk sends `RT1` to Orders API in place of `AT1`, the application has used the wrong credential type.

## 2. Visualizing a Refresh

Suppose a test policy sets the access token lifetime to 5 minutes. OrderDesk has completed the initial authorization process and received `AT1` along with `RT1`. Later, when a new access token is needed, the application exchanges `RT1` with IAM.

```mermaid
sequenceDiagram
    participant Client as OrderDesk - Client
    participant AS as IAM - Authorization server
    participant API as Orders API - Resource server

    Note over Client,AS: Already received AT1 and RT1 from initial authorization flow
    Client->>API: Call API with valid AT1
    API-->>Client: Return permitted data
    Note over Client: Need new access token
    Client->>AS: Request refresh with RT1
    AS->>AS: Validate token, client, and policy
    AS-->>Client: AT2 and RT2 if rotation applies
    Client->>Client: Save new token state
    Client->>API: Call API with AT2
    API-->>Client: Return permitted data
```

The diagram illustrates each component's responsibilities and does not list all protocol protections.

In this scenario, `AT1` is not modified to live longer. IAM issues `AT2`, and the client uses the new value for subsequent requests. Orders API is not responsible for holding OrderDesk's refresh token to renew tokens on its behalf.

A successful refresh also does not mean OrderDesk can perform any action. Under the example policy granting only order-viewing permissions, a delete-order request is still denied.

## 3. What Does a Refresh Request Look Like?

A refresh request uses the token endpoint with `grant_type=refresh_token`, the refresh token value, and optionally `scope`. Requested scopes must not exceed originally granted permissions; confidential clients must authenticate using their configured method. If the response returns a new refresh token, the client must replace the old value with the new value. [RFC 6749, Section 6](https://www.rfc-editor.org/rfc/rfc6749.html#section-6)

The HTTP snippet below illustrates OrderDesk having a confidential-client backend connecting over HTTPS. `BASE64_CLIENT_CREDENTIALS`, `RT1_PLACEHOLDER`, and all tokens in the lesson are dummy values. The client authentication method in an actual deployment must follow IAM configuration.

```http
POST /oauth2/token HTTP/1.1
Host: iam.example.test
Authorization: Basic BASE64_CLIENT_CREDENTIALS
Content-Type: application/x-www-form-urlencoded

grant_type=refresh_token&refresh_token=RT1_PLACEHOLDER&scope=orders.read
```

Hypothetical response from a system with rotation:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
Pragma: no-cache

{
  "access_token": "AT2_PLACEHOLDER",
  "token_type": "Bearer",
  "expires_in": 300,
  "refresh_token": "RT2_PLACEHOLDER",
  "scope": "orders.read"
}
```

In the example, `expires_in: 300` describes the access token lifetime in seconds, not the refresh token lifetime. One must not interpret this field as "RT2 expires in 5 minutes". Information about refresh token expiration must come from IAM's contract and policy rather than guessing from access token lifetime.

If the user wants OrderDesk to also have permission to edit orders, the application must go through an appropriate incremental authorization flow. Replacing `orders.read` with `orders.write` in a refresh request is not a way to request new permissions.

The scope name `orders.read` and path `/oauth2/token` are choices in the example, not mandatory names across all providers.

## 4. Designing Lifetimes Using a Timeline

There is no single fixed refresh token lifetime that fits every system. When crafting policy, answer at least three questions: how long an access token can be used, how long the refresh relationship exists at most, and how long it can sit idle.

Suppose OrderDesk's test environment chooses:

| Illustrative policy | Hypothetical value | Purpose in the example |
| --- | --- | --- |
| Access token | 5 minutes | Limits usage window of a single access token |
| Absolute lifetime of refresh relationship | 7 days from initial grant | Sets an end boundary even if the app is continuously active |
| Maximum idle time | 24 hours without refresh | Ends ability to continue abandoned sessions |

These are figures to understand behavior, not lifetime recommendations for a production system.

If Lan uses OrderDesk every hour, the inactivity timer may continuously reset under the hypothetical policy. Nevertheless, the 7-day absolute cap remains unchanged. If every rotation resets the entire 7-day cap, the application has inadvertently turned an absolute limit into a sliding limit.

Conversely, if Lan does not use the application for over 24 hours, reopening it may require a new authorization flow even though day seven has not been reached.

A clear policy must specify whether lifetimes are measured on the current token, on the rotation chain, or on the original grant relationship. If three places calculate differently, users may be unexpectedly disconnected or retain access longer than intended.

## 5. Rotation and Reuse Detection

Refresh token rotation replaces the refresh token on every refresh. For public clients issued refresh tokens, RFC 9700 requires replay detection via rotation or tokens cryptographically bound to the client instance; confidential clients must also have binding to the issued token checked. [RFC 9700, Section 4.14.2](https://www.rfc-editor.org/rfc/rfc9700.html#section-4.14.2)

In the hypothetical OrderDesk, the token chain can be described as:

```text
RT1 --successful refresh--> RT2 --successful refresh--> RT3

RT1: already used, no longer accepted
RT2: already used, no longer accepted
RT3: current
```

The system must remember relationships among tokens to handle an old token reappearing. Simply generating a new random string while allowing the old string to keep working indefinitely fails to achieve reuse detection.

Consider a hypothetical scenario:

| Timestamp | Event | What the system observes |
| --- | --- | --- |
| T0 | OrderDesk receives `RT1` | Current token exists for an application session |
| T1 | A copy of `RT1` is stolen | System may not know yet |
| T2 | OrderDesk uses `RT1`, receives `RT2` | `RT1` has been replaced |
| T3 | Party holding the copy submits `RT1` again | Old token appears after already being used |

RFC 9700 describes detecting reuse of an invalidated token and revoking the current refresh token of the associated relationship. The server cannot determine from that event alone which party is the legitimate user. [RFC 9700, Section 4.14.2](https://www.rfc-editor.org/rfc/rfc9700.html#section-4.14.2)

For OrderDesk, the outcome may be that Lan has to reconnect to create a new grant relationship. This is the cost of blocking a suspected compromised chain, and should not be hidden by the UI in an infinite refresh loop.

Cryptographically bound tokens require the user to prove possession of an appropriate key. This approach and rotation address different risks than PKCE in the authorization code exchange step. One should not think that having PKCE automatically protects all refresh token uses equivalently.

## 6. Concurrent Refresh: Bugs Can Come from the Client Itself

Not every reappearance of an old token is sufficient to conclude someone stole it. A common application design mistake is multiple requests simultaneously noticing the access token is about to expire and refreshing concurrently.

Suppose OrderDesk runs two tasks A and B:

```text
A reads RT1
B reads RT1
A refreshes RT1 successfully, receives RT2
B proceeds to refresh RT1
```

Under the example's strict rotation policy, request B may be treated as reuse. The user only opened one application, yet is forced to sign in again because the client did not coordinate token updates.

One conceptual way to organize this is coalescing refresh requests for the same session into a single in-flight operation:

```text
getAccessToken(session):
    if current access token is still usable:
        return current access token

    join the session's single refresh operation:
        re-read session and latest token
        if session has ended:
            stop and require sign-in

        if another task already updated access token:
            return latest token

        call IAM with current refresh token
        atomically save new access token, refresh token, and version
        return new access token
```

This is pseudocode illustrating coordination, not a complete OAuth implementation. In a multi-instance backend, an in-memory lock on one instance does not prevent another instance from using the same token. Coordination mechanisms suited to the session store are required.

Updating results must also avoid letting an older response overwrite a newer response. Some cases require checking record version and confirming the session was not signed out while the refresh request was in flight.

Network errors create another difficult scenario: IAM may have received `RT1` and issued `RT2`, yet the response was lost. OrderDesk, unsure of the outcome, blindly resending `RT1` can trigger replay detection. Recovery must follow the provider's contract; do not assume retries are safe by default.

## 7. Storing Refresh Tokens by Application Architecture

Refresh tokens are valuable because they unlock the ability to request subsequent access tokens. Storage locations must match the client's trust boundaries.

| Hypothetical architecture | Approach to consider | Mistakes to avoid |
| --- | --- | --- |
| Web with backend holding tokens | Backend stores tokens; browser uses a protected application session | Putting refresh tokens in HTML or bootstrap data |
| Native application | Use platform secure storage and appropriate key management | Writing tokens to debug files or uncontrolled backups |
| Browser-based application | Evaluate token issuance, replay protection, and JavaScript risks | Treating `localStorage` as an XSS-proof secret vault |
| Server-side service | Restrict token store read permissions and protect client credentials | Letting every service on the internal network read the same token store |

The table lists architectural decisions to evaluate, rather than asserting a single storage location stops every intrusion vector.

If OrderDesk uses a backend holding tokens, session cookies must be configured properly; `HttpOnly` limits JavaScript from reading the cookie, yet does not prevent all dangerous actions via XSS. Keeping tokens out of the browser is a useful boundary, though the backend must still control APIs and protect sessions.

In all models, avoid putting tokens into URLs, logs, telemetry, error messages, or screenshots for support. Logs should use session or event correlation references that carry no credential value.

A public client cannot become a confidential client merely by embedding a `client_secret` in JavaScript or an installation package. Information retrievable by every copy of the app does not create a secret capable of authenticating an individual client instance.

## 8. Distinguishing Refresh Errors from API Call Errors

If Orders API returns an error, one cannot immediately conclude the access token expired. Clients must distinguish token state, operation permissions, and protocol outcomes.

| Situation | Interpretation in OrderDesk |
| --- | --- |
| Access token expired, refresh relationship still valid | May attempt to obtain a new access token per configured mechanism |
| Token endpoint returns `invalid_grant` | Stop using the failing token; handle reconnection or state failure |
| Token endpoint returns `invalid_client` | Check client authentication method and configuration |
| Token endpoint returns `invalid_scope` | Check permissions requested by the application |
| Network error or timeout | Refresh outcome may be unknown; avoid blind retries |
| API denies due to missing edit-order permission | Refresh is not a mechanism to grant additional permissions |

`invalid_grant`, `invalid_client`, and `invalid_scope` belong to the token endpoint error set. An `invalid_grant` error can relate to an invalid, expired, or revoked refresh token, or one not belonging to the client using it. [RFC 6749, Section 5.2](https://www.rfc-editor.org/rfc/rfc6749.html#section-5.2)

In OrderDesk operations, do not repeatedly prompt Lan for her password when the cause is a misconfigured backend client authentication method. Nor should it refresh indefinitely when the user's access has been revoked.

If the application automatically retries a business request after refreshing, evaluate the safety of that operation. Resending a read-orders request differs from resending a create-payment request without knowing whether the first attempt succeeded. Business-level idempotency must be designed separately.

## 9. Revocation, Sign-Out, and Permission Changes

For OrderDesk, a request to "disconnect Lan's account" should be broken down into parts:

1. End the application session and remove tokens from client storage.
2. Perform revocation at IAM according to mechanisms the system supports.
3. Determine how long already-issued access tokens will still be accepted by APIs.
4. Record the event and accurately reflect the outcome to the user.

Revoking a refresh token may cascade to revoking related tokens per server policy. However, distributed systems must handle propagating invalidation state; tokens verified locally by an API do not automatically receive notice merely because the client deleted its copy. [RFC 7009, Sections 2.1 and 3](https://www.rfc-editor.org/rfc/rfc7009.html#section-2.1)

Suppose Lan is transferred out of the customer support group at 10:00. OrderDesk must not treat an old refresh token as a guarantee to retain all support permissions indefinitely. IAM and APIs must enforce the system's permission-change policy with clearly defined latency.

Whether changing a password or signing out at IAM automatically revokes refresh tokens is also behavior to verify with the provider. Do not assert this effect merely from a button labeled "Sign Out". A client still needs to handle tokens becoming invalid earlier than expected.

A successful refresh also does not prove the user just entered a password or completed MFA. If business logic requires re-authentication for a sensitive operation, the application must run the corresponding flow rather than treating a background refresh as proof of user presence.

## 10. Misconceptions to Correct

**"Refresh tokens are always JWTs."** Clients should handle tokens according to the provider's contract, not decode them to extract permissions or alter payloads. Token string shape does not replace server-side checks.

**"If access tokens are short-lived, refresh tokens can be kept forever."** In the hypothetical OrderDesk, a 5-minute access token does not help bound a session to 7 days if the application keeps extending the refresh chain indefinitely.

**"With a refresh token, you never need to sign in again."** Permissions can be revoked, lifetimes can end, and security posture can change.

**"Every time an API returns 401, refresh and retry."** Clients need to understand the cause, limit retry counts, and avoid uncontrolled business-request replays.

**"Rotation is just swapping a string in the response."** Both server and client must manage state: old tokens, current tokens, their relationship, concurrent updates, and failure handling.

## 11. Self-Check

**Scenario 1:** The response contains `expires_in: 300`. Can we conclude the refresh token lives for 300 seconds?

No. That field describes the access token lifetime. Refresh token lifetime must be determined separately.

**Scenario 2:** Two OrderDesk instances both refresh using `RT1`. One receives `RT2`, and the other receives an error. Is that sufficient evidence to conclude Lan's token was stolen?

Not yet. Check request coordination, state updates, and reuse detection policies, while handling the security signal per system procedures.

**Scenario 3:** Lan has `orders.read` and the application wants to delete an order. Can it refresh with `orders.delete` to obtain permission?

No. The application must request permission through an appropriate authorization flow.

**Scenario 4:** OrderDesk deletes the refresh token from its database upon sign-out. Can we conclude all access tokens immediately expire at every API?

No. Revocation mechanisms and enforcement at IAM, APIs, and related components must be determined.

A complete refresh token design must clarify storage location, authorized user/client, time bounds, anti-reuse measures, and behavior when access ends. Convenience for users is only sustainable when those boundaries are enforced consistently.
