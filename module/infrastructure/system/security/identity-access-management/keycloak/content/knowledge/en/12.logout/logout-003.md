# Front-Channel Logout and Browser Behavior Dependencies

Front-channel logout uses the browser to deliver logout notifications from Keycloak to the applications that participated in an SSO session. This mechanism is convenient because Keycloak does not need to open direct connections to each application, but the outcome depends on whether the browser can load the endpoints, grants access to session state, and continues executing the logout page.

In a centralized identity platform, "logged out of Keycloak" and "all applications have invalidated their local sessions" are two outcomes that must be verified separately. This lesson focuses on OIDC front-channel logout in Keycloak, explaining browser limitations and how to design verifiable application endpoints. The principles are independent of application language or framework.

## 1. Three Types of State to Distinguish

Suppose a user signs into the learning portal and the reporting system through the same Keycloak realm.

| State | Managing Component | What Happens If Only This State Is Cleared |
|---|---|---|
| SSO session at Keycloak | Keycloak | Applications may still retain active local sessions |
| Application session | Each application or its session store | Other applications and the SSO session are not necessarily affected |
| Tokens or data in the browser | Frontend code and browser storage mechanisms | Does not prove the server session has been invalidated |

For example, the reporting application uses a cookie pointing to a session in a database. Keycloak ending SSO does not automatically delete that record. The application must receive a notification or apply another mechanism to terminate session usability.

Conversely, a tab still displaying the user's name may simply be holding stale UI. A resource that actually requires authentication must be called to know whether the session is still accepted. UI, cookies, and server authorization decisions are different pieces of evidence.

## 2. How Does Front-Channel Logout Transport Notifications?

In OIDC, Keycloak acts as the OpenID Provider, abbreviated OP; the application is the Relying Party, abbreviated RP. The OP generates a page containing iframes pointing to the registered logout URI of each RP. The browser loads those URIs and the applications handle local logout. The mechanism is defined in [OpenID Connect Front-Channel Logout 1.0](https://openid.net/specs/openid-connect-frontchannel-1_0.html).

```mermaid
sequenceDiagram
    participant U as User
    participant B as Browser
    participant K as Keycloak
    participant A as Learning Portal
    participant R as Reporting System
    U->>B: Select sign out
    B->>K: Request SSO session termination
    K-->>B: Logout orchestration page containing iframes
    par Load application A endpoint
        B->>A: GET /oidc/frontchannel-logout?iss=...&sid=...
        A->>A: Identify and invalidate matching sessions
        A-->>B: Minimal response, no cache
    and Load application R endpoint
        B->>R: GET /oidc/frontchannel-logout?iss=...&sid=...
        R->>R: Identify and invalidate matching sessions
        R-->>B: Minimal response, no cache
    end
```

The diagram shows the expected success flow. The iframes are separate requests and do not form an atomic distributed transaction. One application succeeding does not imply another application also succeeded.

The application's logout address must be reachable from the user's browser. This differs from requiring "the Keycloak server can reach that address". A URL that only exists inside a container network may work for internal connections but is unsuitable as a URL for the browser to load.

### Distinguishing Similar-Sounding Mechanisms

| Mechanism | Primary Role |
|---|---|
| RP-Initiated Logout | Application asks the OP to terminate the session |
| Front-channel logout | OP notifies RPs through the browser |
| Back-channel logout | OP sends notifications directly to RPs over server connections |
| Iframe session status check | Application detects session changes via a separate mechanism |

A single logout may begin with RP-Initiated Logout and then use front-channel to notify other applications. `post_logout_redirect_uri` is the post-logout destination, not a notification receiver for all RPs. See the [RP-Initiated Logout specification](https://openid.net/specs/openid-connect-rpinitiated-1_0.html).

Using iframes also does not mean two iframe-based mechanisms do the same job. An iframe created during logout to call an RP differs from an adapter's periodic session-status-check iframe.

## 3. Client Configuration in Keycloak

In the logout section of an OIDC client, three settings need to be understood:

| Setting | Meaning to Verify |
|---|---|
| Front channel logout | Chooses whether to receive logout via front-channel for the client |
| Front-channel logout URL | Application endpoint loaded by the browser to process logout |
| Front-channel logout session required | Requests including `iss` and `sid` in the notification to identify the session |

Keycloak documentation notes that the front-channel URL defaults to the Home URL if not explicitly declared. A home page without logout handling will not become a logout endpoint just because it is used as the default. Configure a dedicated URL and verify its behavior. See [Logout settings in the Server Administration Guide](https://www.keycloak.org/docs/latest/server_admin/index.html).

Design example:

```text
Realm: employees
Client: learning-portal
Front channel logout: enabled
Front-channel logout URL:
  https://learn.example.com/oidc/frontchannel-logout
Front-channel logout session required: enabled
```

The values above illustrate a contract between Keycloak and the application. Enabling settings in Keycloak does not automatically create routes, a session store, or session-invalidation code in the application.

Do not use a page with a "Confirm logout" button as the notification endpoint. This endpoint is loaded in an iframe and needs to complete its work without requiring the user to interact with a hidden UI. It also must not be redirected to a login page by middleware if the session is already gone.

## 4. Identifying Sessions Using `iss` and `sid`

`iss` identifies the issuer; `sid` identifies the session relative to the issuer. When either parameter is sent, the specification requires sending both. The RP can compare them against the corresponding claims of the ID token from the current or recent session and ignore mismatched notifications. The specification also recommends responding with `Cache-Control: no-store`. See [RP processing rules](https://openid.net/specs/openid-connect-frontchannel-1_0.html).

A server-side session design can store a mapping after verifying the ID token through the standard OIDC flow:

```text
(issuer, application's configured client, sid from valid ID token)
                         ↓
               set of associated local sessions
```

This is an illustrative design. Do not assume `sid` is the application's cookie value, nor assume you can arbitrarily substitute another claim from the access token.

### Why Is Server-Side Mapping Useful?

If the application only looks up sessions via a cookie sent with the request, an iframe missing the cookie can prevent the endpoint from knowing who to log out. If the application already maintains an `iss` and `sid` mapping, the endpoint can invalidate server-side sessions without needing the cookie present in that request.

This is a design deduction from the mapping model, not a guarantee that every library or application does this automatically. The browser still must be able to send the request; frontend data in other tabs is also not guaranteed to be cleared immediately.

Pseudocode for an endpoint that identifies sessions via mapping:

```text
on GET /oidc/frontchannel-logout:
    require iss and sid per the chosen client contract
    reject missing, overly long, or malformed parameters
    match iss strictly against the configured issuer

    localSessions = lookup(issuer, configuredClient, sid)
    invalidate all matching local sessions in the session store
    remove refresh tokens or server credentials attached to them

    if the browser sent the application cookie:
        instruct the browser to delete the cookie with the exact scope it was set

    return minimal HTML
    set Cache-Control: no-store
    do not return user info or disclose whether a session existed
```

Key properties of this design are safe idempotent handling on repeats, strict scoping, and actually changing authentication state on the server. An already-invalidated session should not turn a subsequent notification into a business error.

`iss` and `sid` in the query string are not a signed logout token. They do not by themselves prove the request was signed by Keycloak or sent over an authenticated channel. Do not rely on username, email, or an arbitrary parameter to allow logging out other accounts. Control the mapping scope, protect session identifiers, and assess forged-logout risks according to protocol characteristics.

## 5. Cookies: Top-Level Navigation and Iframe Are Two Different Contexts

An endpoint working when opened directly in a tab does not prove it works when embedded under Keycloak's logout page.

Cookies with `SameSite=Lax` are typically sent in certain safe top-level navigations but not in cross-site iframes; `SameSite=Strict` is even more restrictive. For cross-site cookie delivery, `SameSite=None` paired with `Secure` is the relevant setting, though it remains subject to browser cookie policies. See the [Set-Cookie reference](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Set-Cookie).

Example to separate clearly:

```text
Scenario A:
  Browser directly opens https://reports.example.net/logout

Scenario B:
  Page https://sso.example.com contains an iframe pointing to
  https://reports.example.net/logout
```

In A, the browser is at the application's top-level. In B, the application is in a cross-site embedded context. Thus, an endpoint seeing the cookie in A but not in B is a reasonable diagnostic hypothesis that must be confirmed via DevTools.

Two applications with different origins are not necessarily different sites. For instance, two subdomains of the same registrable domain may be same-site when schemes match, even though they have different origins. An origin is defined by scheme, host, and port; do not use the term "cross-origin" as a synonym for "third-party cookie". See [same-origin policy](https://developer.mozilla.org/en-US/docs/Web/Security/Defenses/Same-origin_policy).

Do not change all cookies to `SameSite=None` just to make a logout test pass. Doing so alters the contexts in which cookies are sent and must align with the application's request-protection design. If sessions can be invalidated via server mapping, evaluate that approach before adding more dependency on cross-site cookies.

## 6. Cookie Blocking and Storage Partitioning

Correct cookie attributes do not eliminate anti-tracking policies. Browsers, private browsing modes, user settings, or extensions may block third-party cookies. Thus `SameSite=None; Secure` is not an order forcing the browser to allow the cookie. See the [third-party cookies guide](https://developer.mozilla.org/en-US/docs/Web/Privacy/Guides/Third-party_cookies).

Browsers may also partition storage by top-level site. In that case, an application's data inside an iframe under Keycloak may reside in a different partition from the data the application sees when opened top-level. Clearing data inside the iframe does not prove the application tab's storage partition was cleared. See [State Partitioning](https://developer.mozilla.org/en-US/docs/Web/Privacy/Guides/State_Partitioning).

Pay special attention to `sessionStorage`: data is scoped by origin and tab. A logout page inside an iframe is not a tool with permission to access `sessionStorage` across other tabs. See [Web Storage API](https://developer.mozilla.org/en-US/docs/Web/API/Web_Storage_API).

The practical consequence is to separate two outcomes:

- **Loss of session usability:** the server rejects protected requests because the session was invalidated.
- **UI synchronization:** open tabs clear displayed data and transition to a logged-out state.

The application can add cross-tab notifications or re-check state when a tab becomes active, but those measures must be designed separately. Do not treat an iframe successfully running JavaScript as proof that all tabs have cleaned up their state.

## 7. CSP and Embedding Policies Can Impact Both Sides

There are two distinct questions:

| Policy Location | Question |
|---|---|
| Parent page containing the iframe | Which application addresses is this page allowed to load in an iframe? |
| Application endpoint response | Which parent pages is this endpoint allowed to be embedded by? |

`frame-src` controls the iframe sources of the parent page; if omitted, fallback may apply through `child-src` and then `default-src`. See [CSP frame-src](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Content-Security-Policy/frame-src).

`frame-ancestors` controls which pages are permitted to embed the response. It differs from `frame-src` and does not inherit from `default-src`. An endpoint blocked by an anti-embedding policy such as `frame-ancestors 'none'` or `X-Frame-Options` may fail to run its frontend logic as designed. See [CSP frame-ancestors](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Content-Security-Policy/frame-ancestors).

Example response policy **specifically for the logout endpoint**, allowing only the expected Keycloak page to embed it:

```http
Content-Security-Policy: default-src 'none'; frame-ancestors https://sso.example.com
Cache-Control: no-store
Content-Type: text/html; charset=utf-8
```

This example assumes the endpoint needs no JavaScript or subresources. It is not a policy to copy across the entire application. When deploying, also check headers injected by reverse proxies or gateways; a route configuration does not reliably reflect all headers the browser receives.

Do not conclude "logout did not run" solely from an iframe embedding block error. If session invalidation occurs when the server handles the GET, the request may have reached the server before the browser refused to embed the response. Correlate Network, processing logs, and session state to know the true impact.

Also do not add a wildcard CORS header as a generic fix. Loading a document in an iframe and allowing JavaScript to read a cross-origin response are two different things. Fixing the wrong control layer neither resolves the root cause nor avoids unnecessarily widening access.

## 8. Closing Tabs, Network Errors, and Early Navigation

Keycloak documentation notes that a user closing the browser before the logout page is rendered or before notifications are sent can leave application sessions un-invalidated. The documentation also recommends considering back-channel for more reliable client session termination. See [Front-channel Logout in the Administration Guide](https://www.keycloak.org/docs/latest/server_admin/index.html).

An orchestration page can encounter:

- An application's endpoint failing to respond or hitting DNS/TLS errors.
- The browser canceling requests when the user closes the tab or navigates away.
- An endpoint redirecting to login and then getting blocked by an embedding policy.
- The request being processed while the response is lost, leaving observers unsure of the outcome.

Endpoint design should do minimal work and complete session invalidation before rendering UI. Do not depend on user clicks, large frontend libraries, or multiple auxiliary requests to perform the core task.

In an application cluster, invalidation must take effect wherever subsequent requests are checked. If only the in-memory session on the node that received the iframe is deleted, the load balancer may route the next request to another node that still holds the session. This is an application session-design problem that cannot be solved by increasing timeouts on Keycloak's page.

## 9. Valid Access Tokens and Limits of Logout Conclusions

An API validating JWTs locally may continue accepting an unexpired access token even after the SSO session ends. Therefore, you must clarify whether the business requirement is ending web sessions, preventing new token issuance, or immediately blocking all API access.

For browser applications using Keycloak's JavaScript adapter, documentation notes that when browsers restrict third-party cookies, logout detection via the session-status iframe can be disabled; the application discovers logout when attempting to refresh tokens rather than being notified immediately. This is a different limitation of a session-checking mechanism and should be distinguished from the front-channel notification covered here. See [JavaScript adapter browser limitations](https://www.keycloak.org/securing-apps/javascript-adapter).

For example, after logout:

```text
T0: Keycloak terminates the SSO session
T1: Application A invalidates its server session
T2: Tab B still displays previously loaded data
T3: API B receives the old access token and checks signature and expiry locally
T4: B's token refresh attempt is rejected
```

These milestones may reflect distinct mechanisms rather than a single bug. When immediate API blocking is required, appropriate validation and revocation mechanisms must be designed at the authorization layer; front-channel logout alone does not provide that guarantee.

## 10. Practical Verification Procedure

Prepare two test applications A and B with separate sessions, both logging in through one realm. For each run, record browser version, private mode, cookie settings, and hostname topology; do not rely on a generic label like "tested on Chrome".

### Steps

1. Log into A and then B in the same browser profile. Confirm both genuinely have permission to call protected resources.
2. Enable Preserve log in Network. Clear entries from prior runs while keeping the sessions under test.
3. Initiate logout from A following the designed flow.
4. Check whether the logout page issues a request to B's endpoint; record URL, status, redirects, and any browser blocking reasons.
5. Check whether cookies are present in the request if the endpoint relies on cookies; if it relies on `iss` and `sid`, check the mapping and count of sessions invalidated on the server.
6. Reopen a protected resource on B. Distinguish an old cached page from a new request sent to the server.
7. Separately test refresh capability and the behavior of already-issued access tokens if they are within requirement scope.

Do not record raw tokens, cookies, or `sid` values verbatim in shared reports. Use correlation IDs and truncated or hashed identifiers per the system's observability procedures.

### Minimum Test Matrix

| Variant | Outcome to Observe |
|---|---|
| Third-party cookies allowed | Baseline flow when the browser is less restrictive |
| Third-party cookies blocked | Can the endpoint still identify the right session? |
| Private browsing mode | Differences in cookies/storage and protection level |
| Same-site vs. cross-site apps | Isolate the source of cookie impact |
| Close tab immediately after logout | Which applications did not receive or process the notification? |
| Endpoint returns error or times out | How do UI and server state reflect it? |
| Repeated notification or missing session | Does the endpoint handle it safely and idempotently? |
| Multi-node application sessions | Do other nodes continue accepting the old session? |

### Reading Evidence by Level

| Observation | What Can Be Concluded | What Cannot Yet Be Concluded |
|---|---|---|
| Keycloak shows completion page | Flow at the OP reached that page | All RPs have destroyed their sessions |
| Network shows GET to RP | Browser initiated that request | The right session was invalidated |
| RP returns HTTP 200 | Endpoint succeeded at the HTTP layer | The session store changed properly |
| Session store logs invalidation | Server state was updated | All tabs cleared tokens/UI |
| Protected resource rejects session | Access using that session is blocked | All other user tokens are invalid |

## 11. When to Choose Another Mechanism?

Front-channel fits when applications genuinely support embedded endpoints and operations accepts browser-mediated delivery limits. If server-session termination must not depend on the user keeping a tab open, consider back-channel.

Back-channel uses server-to-server requests carrying a logout token; the RP must validate the token per the specification before processing. This avoids iframe cookie dependencies but still requires proper connectivity, error handling, and session stores. It also does not automatically clear displayed data across all tabs. See [OpenID Connect Back-Channel Logout](https://openid.net/specs/openid-connect-backchannel-1_0.html).

For each client, verify the exact mechanism selected in Keycloak rather than assuming both are enabled and one will rescue every failure of the other. Furthermore, logout notifications do not replace setting session lifetimes, token lifetimes, and handling rejected refreshes.

## 12. Scenario Exercise

A reporting system has a logout endpoint that works when opened directly. When logging out from Keycloak, the browser calls the endpoint inside an iframe, receives HTTP 200, yet the reporting application remains accessible. The endpoint currently looks up sessions only by cookie; Network shows the iframe request does not send the application cookie.

Explain why HTTP 200 is not enough and choose the next investigative steps.

A sound solution is to verify that the endpoint returned "session not found" without invalidating any record. Then inspect the same-site/cross-site context, cookie attributes, and browser policies. If the client contract uses `iss` and `sid`, evaluate adding a server-side session mapping to reduce cookie dependency. Finally, repeat verification against a protected resource across all relevant nodes.

If after the change the server session is gone but the old tab still displays the user's name, continue testing a fresh request rather than concluding invalidation failed. That may be missing UI synchronization, which needs to be addressed in frontend design.