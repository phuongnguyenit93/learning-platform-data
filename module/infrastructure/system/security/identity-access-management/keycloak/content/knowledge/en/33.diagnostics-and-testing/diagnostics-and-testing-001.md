# Invalid redirect URI, wrong client, or wrong client secret

## 1. Diagnostic objectives

These three error groups commonly appear when an application starts integrating with Keycloak, switches environments, changes domains, or rotates credentials. They can produce the same external symptom—"cannot sign in"—but they occur at different steps and require different inspection methods.

This lesson focuses on OAuth 2.0/OpenID Connect applications using Keycloak as the centralized identity system. The methodology applies to websites, desktop applications, mobile apps, API clients, and background services, independent of programming language or framework.

After this lesson, learners can:

- Determine whether the error occurs in the authorization request, token request, or application callback.
- Match `redirect_uri` against the exact client in the exact realm.
- Distinguish Client ID, display name, internal ID, and client credentials.
- Inspect public/confidential client configuration, authentication method, and the secret actually used by the application.
- Fix configuration based on evidence while preserving redirect boundaries and credential security.

Tab names, authentication policies, and error messages may vary across Keycloak versions. When troubleshooting, consult the documentation for the running version and record the HTTP status, OAuth error code, endpoint, and server-side event. A UI error message alone is insufficient to conclude the root cause.

## 2. Placing the error at the right step of the flow

With Authorization Code, the application sends the browser to Keycloak, receives an authorization code at the callback, and exchanges the code for tokens. The user and the client are authenticated at different steps.

```mermaid
sequenceDiagram
    participant B as Browser
    participant A as Application
    participant K as Keycloak
    B->>A: Initiate sign-in
    A-->>B: Redirect to authorization endpoint
    B->>K: client_id + redirect_uri + PKCE + state
    K->>K: Validate realm, client, flow, and redirect
    Note over K: Client/redirect errors may appear here
    K-->>B: Login page and MFA per policy
    B->>K: Complete user authentication
    K-->>B: Redirect to callback with authorization code
    B->>A: Application callback
    A->>K: Token request + code + redirect_uri + PKCE
    Note over A,K: Confidential client must also authenticate client
    K-->>A: Tokens or OAuth error
```

The diagram depicts an application with a backend. For a public client, the code exchange step may reside in a desktop, mobile, or browser-based application depending on the appropriate design. Whether a secret can be kept confidential determines the client model; having a login screen does not automatically mean a client secret is needed.

| Observation point | Common symptom | First inspection branch |
| --- | --- | --- |
| Authorization endpoint, before login page | Invalid redirect URI, client not found, or disabled | Realm, `client_id`, `redirect_uri`, client type, and flow |
| Token endpoint after callback | JSON containing `invalid_client` | Client identification, authentication method, credentials |
| Token endpoint after callback | JSON containing `invalid_grant` | Code, transaction redirect, PKCE, expiration, or code reuse |
| Token endpoint when using client credentials | Token not issued | Client authentication and permission to use the service grant |
| Application callback returns 404 | Keycloak redirected, but the application has no matching route | Application route, ingress, and public path |
| Browser reports CORS | JavaScript cannot read the response | Origin, CORS, and actual request; cannot yet conclude wrong secret |

RFC 6749 distinguishes `invalid_client`, `invalid_grant`, `unauthorized_client`, and `invalid_request`. A client authentication error can stem from a non-existent client, missing credentials, wrong credentials, or an unsupported authentication mechanism; do not equate `invalid_client` with "definitely wrong secret." [Token endpoint errors in RFC 6749](https://datatracker.ietf.org/doc/html/rfc6749#section-5.2)

## 3. Preparing a reference dataset

Suppose the system requires the following configuration:

| Attribute | Sample value |
| --- | --- |
| Environment | Staging |
| Realm | `workforce` |
| Issuer | `https://sso.staging.example.com/realms/workforce` |
| Client ID | `employee-portal` |
| Client protocol | OpenID Connect |
| Application callback | `https://portal.staging.example.com/oidc/callback` |
| Application model | Website with a backend holding credentials |
| Flow | Authorization Code with PKCE |
| Client authentication | Registered mechanism for confidential client |

The sample data is not Keycloak's default configuration. When diagnosing, build a similar table from three sources:

1. **Expected configuration:** deployment documentation or managed environment configuration.
2. **Keycloak configuration:** the realm and client currently in use.
3. **Effective application configuration:** values the process actually reads after rendering environment variables, secret references, and runtime configuration.

Then compare against the actual request. A configuration file that has been edited but not yet reloaded by the process is not the effective configuration. A new secret in the vault does not prove every replica of the application is using it.

Do not collect secrets, authorization codes, access tokens, or refresh tokens into the diagnostic table. Record only the secret reference name, secret version, update timestamp, and check result. If sharing HAR files or Network screenshots, strip sensitive data before sending.

## 4. Diagnosing Invalid redirect URI

### 4.1. Capturing the exact value Keycloak receives

Open the browser's Network tool and locate the request to Keycloak's authorization endpoint. Do not look only at the application page URL or the callback expected in documentation.

Example request before URL-encoding for readability:

```text
GET https://sso.staging.example.com/realms/workforce/protocol/openid-connect/auth

client_id=employee-portal
response_type=code
scope=openid
redirect_uri=https://portal.staging.example.com/oidc/callback
state=<transaction-value>
code_challenge=<PKCE-value>
code_challenge_method=S256
```

In the actual request, `redirect_uri` is encoded to fit inside the query string. Network tools usually offer both raw and parsed views. Compare the parameter value decoded once by the parser; do not repeatedly decode it manually until the URL looks as desired.

Example:

```text
redirect_uri=https%3A%2F%2Fportal.staging.example.com%2Foidc%2Fcallback
```

If after one decode you still get `https%3A%2F%2F...`, the application may have double-encoded it. If the parameter contains its own query, `&` inside the callback must also be properly encoded so it does not become another parameter of the authorization request.

### 4.2. Checking the right client in the right realm

In the Admin Console, select realm `workforce`, open the client with **Client ID** `employee-portal`, and check the **Valid Redirect URIs** list. Do not check a client with the same name in another realm or an Admin Console tab for a different environment.

Keycloak compares redirect URIs according to registration rules; documentation describes case-sensitive exact string matching and the ability to use wildcards at the end of a URL pattern. Registering complete callbacks reduces ambiguity and limits where authorization codes can be received. [OIDC client redirect URI configuration](https://github.com/keycloak/keycloak/blob/main/docs/documentation/server_admin/topics/clients/oidc/con-basic-settings.adoc)

With the registered sample callback, check each part:

| URI sent by application | Difference to examine |
| --- | --- |
| `http://portal.staging.example.com/oidc/callback` | Scheme is HTTP instead of HTTPS |
| `https://portal.example.com/oidc/callback` | Production domain instead of staging |
| `https://portal.staging.example.com:8443/oidc/callback` | Port differs from the callback contract |
| `https://portal.staging.example.com/OIDC/callback` | Case mismatch in path |
| `https://portal.staging.example.com/oidc/callback/` | Extra trailing `/` |
| `https://portal.staging.example.com/app/oidc/callback` | Extra or missing application prefix |
| `https://portal.staging.example.com/oidc/callback?tenant=a` | Extra query in callback |
| `http://localhost:3000/oidc/callback` | Local callback used in staging |

The table points out differences for diagnosis; not every variant should be added to the allowlist. Choose one canonical callback per application and environment, and make outgoing requests conform to that contract.

Do not assume different URL strings will be normalized by Keycloak into the same URI. Specifically, `localhost`, `127.0.0.1`, machine names, dynamic ports, and different paths must not be treated as equivalent just because they run on the same host. Native apps using loopback or custom redirect mechanisms must follow the rules corresponding to the app type and deployed version.

### 4.3. Do not edit the wrong field

| Configuration field | Function | Relation to current error |
| --- | --- | --- |
| Valid Redirect URIs | Restricts callbacks in the login flow | Where the authorization request's `redirect_uri` is matched |
| Web Origins | CORS policy for browser requests | Adding an origin does not substitute for registering a callback |
| Home URL | URL back to the application in relevant contexts | Does not implicitly allow all callbacks beneath that URL |
| Root URL | Base for relative URLs per client configuration | Does not replace validating the actually resolved callback |
| Valid post logout redirect URIs | Restricts redirect target after logout | Used for `post_logout_redirect_uri`, not login callbacks |

An error that only occurs during logout must be investigated in the logout flow, not by widening login callbacks to test. Similarly, a 404 callback page after Keycloak has redirected is not solved by adding a broad wildcard in Keycloak.

### 4.4. Query, fragment, and post-login landing page

Do not use a different callback per business page if the application can use a single stable callback. For example, the callback can always be `/oidc/callback`; the application stores the transaction's target page server-side or via a protected and validated `state`.

`state` must be bound to the login transaction and verified upon return. If it carries navigation info, the application still needs to restrict valid target pages so it does not create an open redirect on the callback itself.

Do not use a `#...` fragment as part of a registered redirect URI. Keycloak upgrades have introduced changes regarding query and wildcard matching, so behavior that worked on an older version does not replace reading the migration guide. [Redirect URI validation changes on upgrade](https://www.keycloak.org/docs/latest/upgrading/index.html)

### 4.5. Scoped fixes

- If the request sends the wrong callback due to application config, fix the application config and verify the emitted value after deployment.
- If the new callback is an intentional product change, register that exact callback on the right client of the right environment.
- If a proxy causes the application to construct callbacks from internal URLs, fix the external URL configuration and how the application trusts the proxy.
- If an old callback is no longer used, remove it after checking still-active application versions.

Do not set `*` to "see if it works" on a client serving users. The disappearance of the error message when opening all redirects only proves the guardrail was relaxed; it does not show the application builds the right URL.

## 5. Wrong callback behind a reverse proxy

There are two URL systems to distinguish:

```text
Keycloak public URL
    https://sso.staging.example.com

Application public URL
    https://portal.staging.example.com

Internal addresses may differ
    http://keycloak:8080
    http://portal-backend:8080
```

Keycloak uses its configured hostname to advertise its own URLs. The application uses its external URL or trusted proxy information to construct application callbacks. Fixing `KC_HOSTNAME` does not automatically fix wrong callbacks that the application sends in `redirect_uri`.

Keycloak's hostname affects advertised URLs such as discovery and endpoints. Full hostname configuration can pin the public scheme, host, port, and path; it does not change the port the process listens on. [Keycloak hostname configuration](https://www.keycloak.org/server/hostname)

Useful questions:

1. Does TLS terminate at the proxy or at the application/Keycloak?
2. Does the proxy send accurate public scheme and host information?
3. Does the receiving component trust the right proxy and the right header type?
4. Are prefixes like `/sso` or `/portal` preserved or stripped at which forwarding hop?
5. Can requests reach the backend directly to spoof forwarded headers?

For Keycloak, choose `forwarded` or `xforwarded` according to actual proxy configuration. The proxy must overwrite those headers instead of arbitrarily forwarding externally supplied values. Context path behavior also needs to match between proxy and server. [Keycloak reverse proxy guide](https://www.keycloak.org/server/reverseproxy)

Example cause:

```text
User opens:
https://portal.staging.example.com

Backend sees request from proxy over HTTP and builds:
http://portal-backend:8080/oidc/callback

Keycloak receives this internal callback and rejects it.
```

In that case, adding the internal address to Valid Redirect URIs neither lets the user's browser reach the backend nor keeps configuration aligned with the public contract. How the application determines its external URL must be fixed.

## 6. Diagnosing wrong client

### 6.1. Distinguishing four identifiers

| Identifier | Example | Where it is used |
| --- | --- | --- |
| Realm | `workforce` | Issuer path and per-realm endpoints |
| Client ID | `employee-portal` | OAuth `client_id` parameter |
| Display name | `Employee Portal` | Admin UI or user-facing screens |
| Client internal ID | A UUID in Admin REST API | Administrative identifier for the client resource |

Authorization requests do not use the display name or administrative UUID in place of Client ID. A client with the same Client ID in two realms is still two separate configurations.

### 6.2. Checking in order

1. Confirm the issuer matches the environment.
2. Confirm the endpoint belongs to the right realm.
3. Verify the actual `client_id`, including case, whitespace, and unsubstituted environment variable placeholders.
4. Check that the client is enabled and uses the OpenID Connect protocol for the flow being tested.
5. Check that the client is permitted to use the intended flow/grant.
6. Confirm the authorization request and token request use the same client.

Common configuration mistakes:

```text
client_id=${OIDC_CLIENT_ID}
```

That value may be sent literally if the configuration system does not support the interpolation syntax used. Or the application uses the staging client during redirect, while the backend uses the production client when exchanging the code.

A pair of requests illustrating the mismatch:

```text
Authorization request:
realm=workforce
client_id=employee-portal

Token request:
realm=workforce
client_id=employee-portal-api
```

An authorization code belongs to the transaction and client to which it was issued. Exchanging the code using another client does not become valid just because the second client has a valid secret.

### 6.3. Using discovery to reduce endpoint mistakes

Keycloak exposes metadata at:

```text
https://sso.staging.example.com/realms/workforce/.well-known/openid-configuration
```

Compare `issuer`, `authorization_endpoint`, `token_endpoint`, and advertised token endpoint authentication methods. Do not construct the token endpoint by concatenating an unverified base URL, or assume every system has an `/auth` prefix. [Keycloak OIDC endpoints](https://www.keycloak.org/securing-apps/oidc-layers)

Discovery is evidence of a configured issuer's endpoints, not a reason to trust an arbitrary issuer supplied by an external request. Applications need an explicit issuer contract, especially when multiple tenants use multiple realms.

## 7. Diagnosing wrong client secret

### 7.1. First determine whether the client needs a secret

| Application type | Ability to keep a secret | Common model |
| --- | --- | --- |
| Website with a controlled backend | Can store credentials server-side | Confidential client with registered authentication mechanism |
| Background service | Can use a secret manager or private key | Confidential client per allowed flow |
| SPA running entirely in the browser | Cannot keep a shared secret from users | Public client with suitable flow, typically Code + PKCE |
| Desktop/mobile app distributed to users | Embedded secrets can be extracted | Public client with Code + PKCE and suitable callback |

Do not change a confidential backend to public just so the token request no longer needs a secret. That is a security model change, not a harmless test on production configuration. Conversely, do not embed a secret into JavaScript to satisfy a client mistakenly configured as confidential.

In Keycloak, when **Client authentication** is enabled, inspect the client's **Credentials** and **Client Authenticator**. With Client ID and Secret selected, check both the secret and the accepted secret transmission mechanism; a valid secret sent via a disallowed method can still fail. [Confidential client credentials](https://www.keycloak.org/docs/latest/server_admin/index.html#_client-credentials)

If the client uses signed JWT, certificate, or another mechanism, adding `client_secret` is not the default fix. Diagnose the exact registered credential type.

### 7.2. Distinguishing secrets and tokens

A client secret authenticates the application to Keycloak. It is distinct from:

- A user's password.
- An access token or refresh token.
- A single login's authorization code.
- A registration access token used for managing client registration.
- The secret of another client or of another realm/environment.

MFA and a user's recent successful login do not prove the client secret is valid. If the browser received a code but the backend reports `invalid_client`, focus on checking client authentication at the token endpoint before changing the user's MFA flow.

### 7.3. Checking the effective secret source

Build a check table using secret metadata:

| Location | Data safe to record in incident ticket |
| --- | --- |
| Keycloak | Client, authentication method, credential rotation timestamp |
| Secret manager | Reference name, selected version, and update timestamp |
| Deployment configuration | Reference used by the application |
| Running process | Startup or reload timestamp and loaded secret version if tracked |
| Replicas | Which replicas succeed, which replicas fail |

Common errors are stale secrets remaining in environment variables, mounted files not reread by the application, pipelines writing to the wrong namespace, or a subset of replicas not yet rolled out. Do not print all environment variables or log secrets to troubleshoot.

At the secret reading point, check for trailing newlines, spaces, preserved quotes, or double-encoded values. Do not blindly `trim` every secret as a bug-fix rule: if that character belongs to the actual secret, stripping it changes the credential. Fix the storage/reading step according to the defined format.

### 7.4. Inspecting the HTTP request and encoding

Two common secret-based methods have metadata names `client_secret_basic` and `client_secret_post`. The system must use a method permitted for the client.

Example request skeleton with HTTP Basic; no real secret in the example:

```http
POST /realms/workforce/protocol/openid-connect/token HTTP/1.1
Host: sso.staging.example.com
Authorization: Basic <CLIENT_CREDENTIALS_ENCODED>
Content-Type: application/x-www-form-urlencoded

grant_type=authorization_code&code=<NEW_CODE>&redirect_uri=https%3A%2F%2Fportal.staging.example.com%2Foidc%2Fcallback&code_verifier=<VERIFIER>
```

Example with client secret in form body:

```http
POST /realms/workforce/protocol/openid-connect/token HTTP/1.1
Host: sso.staging.example.com
Content-Type: application/x-www-form-urlencoded

grant_type=authorization_code&client_id=employee-portal&client_secret=<SECRET_FORM_ENCODED>&code=<NEW_CODE>&redirect_uri=https%3A%2F%2Fportal.staging.example.com%2Foidc%2Fcallback&code_verifier=<VERIFIER>
```

These are request skeletons for reading structure, not messages to send verbatim. Placeholders must be properly substituted and encoded by the library.

Points to compare:

- Choose one appropriate client authentication mechanism; do not send multiple conflicting sets of credentials in the same request.
- The token endpoint accepts form URL-encoded payloads for sample requests; arbitrary JSON is not equivalent to a form body.
- With form bodies, characters like `+`, `&`, `=`, and `%` in the secret must be handled by the proper encoder, not manual string concatenation.
- With Basic, use an appropriate OAuth library to apply OAuth credential encoding rules before constructing the header; Base64 is not security encryption.
- Do not place the client secret in query strings or browser redirect URLs.

If a proxy sits between the application and Keycloak, verify whether it preserves the authorization header and body using redacted data. Do not copy a Basic header containing real credentials into a ticket; masking the secret in the body while leaving the Basic header intact still exposes the secret.

### 7.5. Secret rotation and intermittent errors

After regenerating or rotating credentials, confirm the new secret has reached all consuming instances. If a mechanism allows old and new secrets to coexist temporarily, read the exact policy of the deployed version. Do not assume the old secret always remains valid or is always invalidated immediately.

Operational procedures should have observable milestones:

```text
New credentials generated per policy
    -> update secret reference/version
        -> application loads new credentials
            -> all replicas authenticate successfully
                -> end transition window per policy
```

If only some requests fail after a rollout, a subset of instances having different configuration is a strong hypothesis. Compare deployment versions and secret references per replica before regenerating again. Repeatedly regenerating can cause even newly fixed instances to end up with stale credentials.

## 8. When the secret is right but the token request still fails

### 8.1. `invalid_grant` after receiving an authorization code

A request can authenticate the client successfully and still be rejected during grant validation. Check sequentially:

- Does the code belong to the same realm and client?
- Is the code still valid and unused?
- Does `redirect_uri` in the token request match the value used for the transaction?
- Does the PKCE verifier belong to the exact login initiation?
- Was the callback processed twice or did code exchange retry after an ambiguous response?

Do not reuse an old authorization code to test a series of credential variants. Each full test must start a new transaction and obtain a new code. If a code exchange already succeeded but the application lost the response, a repeated request may fail because the code was already consumed.

### 8.2. `unauthorized_client` or disabled flow

Compare the flow the application requires with the capabilities enabled for the client. Authorization Code, client credentials, and other grants are not interchangeable. A client allowed to sign in users is not automatically allowed to obtain tokens for a service account.

Do not enable Direct Access Grants or Service Accounts just to find a way to obtain tokens for every situation. If client credentials are used to test a service designed for that grant, the result only proves the corresponding application authentication branch; it does not verify callbacks, PKCE, or user login.

### 8.3. User errors

Wrong user password, locked account, wrong OTP, or blocking login policies belong to the user authentication branch. They are distinct from client secret errors. Always keep two questions separate:

```text
Did this user authenticate successfully?
Did this application authenticate properly and is it allowed to use this grant?
```

This helps avoid changing application credentials when the problem is user-side, or relaxing user policies when the problem is a wrong backend secret.

## 9. Collecting Keycloak-side evidence

Find events in the same time window as the request, in the right realm and client. The incident record should contain:

| Field | Purpose |
| --- | --- |
| Timestamp with timezone | Correlate logs across application, proxy, and Keycloak |
| Environment, realm, Client ID | Rule out misconfiguration |
| Endpoint and HTTP method | Identify protocol phase |
| HTTP status and OAuth error code | Classify response |
| Correlation/request ID if available | Trace a single attempt |
| Replica or node | Spot configuration drift |
| Redacted Redirect URI | Verify callback |
| Server-side event type and error code | Add diagnostic context |

Keycloak can store user events when Save events is enabled and specific event types and retention are configured. Choose deliberately rather than storing indefinitely; events only appear when collection is properly configured. [Configuring audit events](https://www.keycloak.org/docs/latest/server_admin/index.html#_events)

Specific event names and log details may vary by version or code path. Use events to confirm hypotheses, without assuming a single log line always contains the root cause. For instance, credential errors may intentionally avoid overly granular distinction to prevent leaking client information.

If log verbosity must be increased, limit scope, duration, and access. Turn off extra logging after collecting evidence. Do not ask users to send raw callback URLs containing codes or full Authorization headers.

## 10. End-to-end incident handling workflow

### Step 1: Perform a controlled single reproduction

Record the timestamp, application, environment, test user, and triggering action. Start a fresh flow instead of refreshing an error page or replaying an old code.

### Step 2: Identify the first failing request

If Keycloak never reaches the login step, check the authorization request. If the callback reached the application, inspect the token endpoint call. If tokens were issued but the application still fails, investigate the application session or token validation branch; do not keep rotating secrets out of habit.

### Step 3: Verify identifiers

Check issuer, realm, Client ID, protocol, and environment across the browser, backend, and Admin Console.

### Step 4: Inspect data by branch

- Redirect branch: request value, allowlist, public callback, and proxy.
- Client branch: enabled state, flow, identifiers, and consistency across steps.
- Secret branch: client type, authenticator, HTTP method, secret version, and replicas.

### Step 5: Change one evidence-backed cause

Fix a specific configuration or deployment step; avoid changing URLs, regenerating secrets, and enabling additional grants simultaneously, as you lose the ability to tell which change resolved the error.

### Step 6: Re-verify the complete flow

Create a new login transaction, confirm callback, code exchange, application session creation, and logout behavior if related to the change. Check other replicas and clients affected by the same configuration.

### Step 7: Document root cause and preventive conditions

Example good conclusion:

> The staging backend loaded an old secret version because the process only reads environment variables at startup. After redeploying all replicas with the correct secret reference, new code exchanges all succeeded.

A conclusion stating "regenerated the secret so it works" does not explain why the error happened, why the change took effect, or the risk of remaining stale instances.

## 11. Three illustrative scenarios

### Scenario A: Login fails after moving application under `/portal` prefix

The application is publicly at `https://apps.example.com/portal`, so the right callback is `/portal/oidc/callback`. The backend still builds `/oidc/callback` because the external path was not updated.

How to identify: compare `redirect_uri` in the request with the deployment contract and actual routes. How to fix: align the application's external URL and register the intended callback. Then test a new request and verify whether the callback hits the right route.

Adding both paths to the allowlist might make the first error disappear but still send the user to a non-existent route. Evidence must be traced to the end of the flow.

### Scenario B: Right Client ID, wrong realm

The application sends `client_id=employee-portal` to realm `customers`. Operations looks at client `employee-portal` in realm `workforce` and concludes the client exists.

How to identify: read the full actual issuer URL and endpoints. How to fix: fix the application's realm/issuer configuration; fetch discovery for the right realm and test a new transaction. Do not create a duplicate client in the wrong realm just to mask a config mistake.

### Scenario C: Intermittent `invalid_client` error

Two out of six backend replicas still hold the old secret. The load balancer causes users to hit errors depending on which request lands where, while a single test on an admin's machine always succeeds.

How to identify: correlate error timestamps with handling replicas, secret references, and configuration load timestamps. How to fix: finish rollout or supported reload on the remaining replicas, then monitor new transactions across the entire instance pool. One successful test is not enough to prove all replicas are consistent.

## 12. Post-fix testing and recurrence prevention

| Test | Expectation |
| --- | --- |
| Exact registered callback | Login flow completes |
| Callback outside allowlist | Rejected, code not sent to unknown address |
| Non-existent Client ID in test realm | No code/token issued for that client |
| Wrong secret on test confidential client | Client authentication fails |
| Valid secret, permitted method | Client authentication branch succeeds |
| Fresh authorization code, valid client and redirect | Code exchanged per expected flow |
| Already used code | Cannot be reused to obtain additional tokens |
| Login via public domain behind proxy | No internal callback or issuer appears |
| Replicas after credential update | Uniform behavior |
| Frontend bundle and logs | Contain no client secrets or sensitive tokens |

Tests intentionally using invalid credentials or callbacks should use test clients and test data within controlled boundaries, avoiding load or alert noise on user-serving systems.

Useful preventive measures:

- Manage per-environment callbacks alongside deployment configuration rather than unrecorded manual edits.
- Verify issuer, Client ID, and public callback at startup or via config tooling, with sensitive values masked.
- Plan credential distribution and reloading before rotating secrets.
- Include basic rejection tests in integration testing rather than only testing happy-path login.
- Consult the migration guide on upgrades, especially changes related to URIs, proxies, and client policies.

## 13. Practice exercise

Given a system expected to use realm `workforce`, Client ID `employee-portal`, callback `https://portal.staging.example.com/oidc/callback`, and a confidential client with Authorization Code + PKCE.

Analyze three independent symptoms:

1. The authorization request has callback `http://portal-backend:8080/oidc/callback`.
2. After the callback is fixed, the backend receives `invalid_client` at the token endpoint; another replica succeeds.
3. After credentials are unified, an attempt to replay the old token request returns `invalid_grant`.

For each symptom, document:

- The failing protocol step.
- Two pieces of evidence to gather before changing configuration.
- One testable hypothesis.
- A clearly scoped fix and a new test to confirm.

The intended approach is to inspect external URL/proxy in the first case, secret and effective configuration per replica in the second case, and start a fresh transaction and verify code lifecycle in the final case. No single change like widening redirects or regenerating secrets correctly solves all three root causes.
