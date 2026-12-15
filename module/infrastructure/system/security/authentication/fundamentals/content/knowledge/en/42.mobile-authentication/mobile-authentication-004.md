# Deep links — Designing secure deep links for mobile authentication

> **Chapter:** Mobile authentication  
> **Topic:** Deep links  
> **Scope:** Security Authentication Fundamentals — understanding how the OS routes URLs to mobile apps, distinguishing custom schemes from verified app/universal links, and protecting OAuth/OIDC callbacks, magic links, and recovery links against handler hijacking, open redirects, token leakage, replay, and identity confusion.

## Learning objectives

After this lesson, you can:

1. Explain deep links and distinguish internal navigation from callbacks carrying authentication data.
2. Compare custom URL schemes, Android App Links, and iOS Universal Links.
3. Configure domain association so the OS verifies which app is allowed to handle HTTPS links.
4. Design OAuth/OIDC redirects for native apps using an external user-agent, exact redirect matching, `state`, and PKCE.
5. Prevent other apps from hijacking custom schemes, spoofing callbacks, or forwarding codes to unauthorized clients.
6. Protect magic links, email verification links, and account recovery links from leakage, prefetching, and replay.
7. Validate, canonicalize, and route URIs safely; avoid open redirects, parameter pollution, and tenant/account confusion.
8. Safely manage token, session, and transaction state in mobile apps.
9. Build fallbacks when the app is not installed, a link is unverified, or a callback is interrupted.
10. Test deep links across Android/iOS, browsers, email clients, app link associations, and attack scenarios.

## 1. What is a deep link?

A **deep link** is a URL or URI that takes a user to a specific screen, content item, or action inside an app. Rather than merely opening the home screen, a link can jump straight to an order page, profile screen, email verification step, or login flow callback.

Examples:

- Opening an order detail screen inside the app;
- Opening a password reset screen;
- Confirming an email address;
- Returning to the app after the user signs in at an identity provider;
- Opening an MFA or consent screen;
- Inviting a user to join a workspace.

Deep links may carry benign routing parameters, or they may carry authorization codes, `state`, tokens, or single-use secrets. Protection levels must match the data and action the link triggers.

### Two categories to distinguish

| Category | Examples | Security requirements |
| --- | --- | --- |
| Navigation link | Open order or article screen | URI validation, resource authorization, and not trusting route data from callers |
| Authentication/action link | OAuth callback, magic link, email verification, password reset | Binding to transaction/account, expiry, single-use, anti-replay, and anti-leakage |

A URL that successfully opens the app does not prove the opener is authorized to view the resource. The app must still authenticate the session and check authorization on the server.

## 2. Deep links are a trust boundary

When a user taps a link, data passes through multiple components:

1. Email client, browser, chat app, or source application;
2. OS URI resolver selecting a handler;
3. App receiving the URL via intent/activity or universal-link callback;
4. In-app router parsing path and query;
5. Authentication client processing `state`, `code`, or tokens;
6. Backend verifying the transaction and issuing session/permissions.

Every step can be spoofed, altered, logged, or forwarded. Never treat a URL as trusted input simply because the OS launched the application.

### Trust boundary

`````````mermaid
flowchart TD
    A["Email/browser/chat link"] --> B["OS URI resolver"]
    B --> C["App link association / scheme handler"]
    C --> D["Mobile app deep-link router"]
    D --> E["Validate scheme, host, path, state"]
    E --> F["Authentication backend / token endpoint"]
    F --> G{"Transaction and proof valid?"}
    G -- "No" --> H["Reject, clear transient state, audit"]
    G -- "Yes" --> I["Complete flow and establish session"]
`````````

OS association only helps pick a trusted app handler for a domain. It does not authenticate the user, verify resource authorization, or guarantee query parameters were not tampered with by an attacker.

## 3. Types of deep links on mobile

### Custom URL scheme

Illustrative example:

`````````text
acmeapp://auth/callback?code=...&state=...
`````````

The app registers a custom scheme with the OS. When the URL is opened, the OS looks up apps declaring that scheme.

Pros:

- Easy to integrate with legacy apps;
- Usable when an HTTPS domain is not controlled;
- Short URI capable of direct routing.

Risks:

- Other apps can register the same scheme;
- The OS may show a chooser or pick an unexpected handler;
- No default domain-to-app verification;
- Callbacks may be intercepted or observed by another app first;
- Scheme collision and app impersonation.

Never rely on a custom scheme as the sole proof that a callback reached the right app. If forced to use one, enforce PKCE, `state`, exact redirect URI, transaction binding, and never pass access tokens directly in the URL.

### Android App Links

Android App Links use HTTPS URLs on a domain verified to link with the app. The domain publishes an association file at a well-known path; Android checks the relationship between the website and the app's package/signing certificate.

Example domain association file:

`````````json
{
  "relation": [
    "delegate_permission/common.handle_all_urls"
  ],
  "target": {
    "namespace": "android_app",
    "package_name": "com.example.acme",
    "sha256_cert_fingerprints": [
      "AA:BB:CC:DD:..."
    ]
  }
}
`````````

This file is an abbreviated structural example; production deployments must follow the full Digital Asset Links format and supply fingerprints matching actual signing certificates, including Play App Signing configurations.

### iOS Universal Links

iOS Universal Links use HTTPS URLs and an `apple-app-site-association` (AASA) file on the domain to declare app identifiers/teams and allowed paths that open in the app.

Illustrative example:

`````````json
{
  "applinks": {
    "details": [
      {
        "appIDs": ["ABCDE12345.com.example.acme"],
        "components": [
          { "/": "/auth/*" },
          { "/": "/orders/*" }
        ]
      }
    ]
  }
}
`````````

This is an abbreviated example. The AASA file must match the schema for supported iOS versions, be served over HTTPS, and sit at Apple's required path. The app's Associated Domains entitlement must declare the exact domain.

### Comparison

| Mechanism | Domain/app verification | URI format | Recommendation |
| --- | --- | --- | --- |
| Custom scheme | No default domain association | `appname://` | Use only for compatibility and with added safeguards |
| Android App Links | Digital Asset Links + package/signing fingerprint | `https://` | Preferred for organization-controlled domains |
| iOS Universal Links | AASA + Associated Domains entitlement | `https://` | Preferred for organization-controlled domains |

Verified app/universal links reduce handler hijacking by other apps, but do not replace transaction verification and authorization in the app/backend.

## 4. Configuring domain association securely

Domain association proves that a website authorizes a specific app to handle a set of URLs. Misconfiguration can cause links to open the wrong app, fail to open the app, or open unintended paths.

### Android App Links

- Declare intent filters for required HTTPS scheme, host, and path;
- Enable `autoVerify` per Android configuration;
- Serve `assetlinks.json` over HTTPS at the well-known path;
- Specify the exact package name;
- Use SHA-256 fingerprints of the signing certificates for each environment;
- Verify debug, staging, and production certificates;
- Declare only paths the app actually needs to handle;
- Test domain verification status across target Android versions.

### iOS Universal Links

- Enable the Associated Domains entitlement;
- Declare exact `applinks` domains;
- Serve AASA over HTTPS with valid content type and path;
- Specify accurate Team ID/Bundle ID;
- Allow only necessary paths;
- Check redirects, CDNs, and caching of AASA;
- Re-test after changing app signing or domain configuration.

### Domain management

- Use organization-controlled HTTPS domains;
- Never use URL shorteners or uncontrolled redirectors for auth callbacks;
- Protect DNS, TLS certificates, and association file hosting;
- Monitor changes to AASA/`assetlinks`;
- Avoid overly broad wildcard paths;
- Separate production and non-production domains where appropriate.

If an attacker takes over the domain or modifies the association file, the trust relationship can be altered. Domain ownership and file hosting must be protected as part of authentication infrastructure.

## 5. Designing safe URIs and routes

The deep-link router must treat URIs as untrusted input. Links can be created by users, other websites, QR codes, notifications, other apps, or attackers.

### Structural validation

- Accept only expected schemes;
- Validate exact host;
- Normalize paths and handle encoding consistently;
- Reject `userinfo`, unexpected ports, or anomalous authority components if outside contract;
- Validate required query parameters and reject sensitive duplicate parameters;
- Enforce URI length and parameter count limits;
- Never accept fragments as credential sources unless defined by the flow;
- Avoid parsing one way at a gateway and a different way in the app.

### Canonicalization

Different URI representations can map to the same resource or bypass allowlists if canonicalization is inconsistent. Define rules for:

- Percent encoding;
- Unicode/IDN hostnames;
- Dot segments and repeated slashes;
- Path traversal segments;
- Host/path case sensitivity per routing contract;
- Duplicate query parameters;
- Multiply encoded redirect URLs.

Do not roll a custom URI parser with simple string splitting. Use the platform's standard parser, then match scheme/host/path against policy.

### Routes do not grant permissions

Example link:

`````````text
https://links.example.com/orders/ORD-1042
`````````

The app can open order screen `ORD-1042`, but the backend must still verify the session and check whether the caller is authorized to view that order. Never treat an ID in a URL as an authorization decision.

## 6. Deep links and OAuth/OIDC on native apps

Native apps are typically public clients: binaries installed on user devices cannot protect client secrets like confidential servers. Never embed a client secret in an app expecting it to stay secret.

### External user-agent

Best practice for native apps is using the browser/system authentication session as an external user-agent so users sign in directly at the identity provider. Avoid collecting IdP passwords inside an app-controlled embedded WebView.

On iOS, `ASWebAuthenticationSession` or an equivalent system mechanism can be used. On Android, the browser via Custom Tabs or an appropriate external user-agent mechanism can be used.

### Authorization Code Flow + PKCE

Typical flow:

1. App generates random `state` and random `code_verifier`;
2. App derives `code_challenge` from the verifier per PKCE;
3. App opens the authorization endpoint in the external user-agent;
4. IdP authenticates the user and returns an authorization code to the redirect URI;
5. OS delivers the HTTPS app link or custom scheme callback to the app;
6. App verifies `state` matches a pending transaction;
7. App sends `code` and `code_verifier` to the token endpoint;
8. Authorization server verifies PKCE and issues tokens;
9. App validates tokens per library/protocol profile and stores them securely.

### Sequence diagram

`````````mermaid
sequenceDiagram
    participant App as Native app
    participant Browser as System browser
    participant IdP as Identity provider
    participant OS as Mobile OS
    App->>App: Generate state and PKCE verifier
    App->>Browser: Open authorization request
    Browser->>IdP: User authentication
    IdP-->>Browser: Redirect with code and state
    Browser->>OS: HTTPS app link callback
    OS->>App: Deliver callback URI
    App->>App: Validate state and transaction
    App->>IdP: Exchange code + PKCE verifier
    IdP-->>App: Tokens
`````````

### Callback checks

- Redirect URI must exactly match a registered URI;
- `state` must exist, be unused, unexpired, and belong to the right login transaction;
- Authorization code may be exchanged only once;
- PKCE verifier must remain private to the transaction;
- Verify `issuer`/authorization server if the client supports multiple IdPs;
- Validate OIDC ID tokens: signature, issuer, audience, expiry, and `nonce` if sent;
- Never establish a session solely upon receiving a `code` parameter;
- Clear transient transaction state after success or failure.

`state` prevents callback injection/CSRF and binds the response to the request; PKCE protects the code from being exchanged by another app that obtains it. Both complement each other and neither replaces the other.

## 7. Redirect URIs and the risk of callback hijacking

### Custom scheme collision

If two apps register the same custom scheme, the OS may not guarantee the callback goes to the intended app. An attacker can publish a spoofed app registering the same scheme to receive authorization codes.

### Defenses

- Prefer claimed HTTPS redirects such as App Links/Universal Links where supported;
- Use Authorization Code + PKCE;
- Never pass access tokens directly in redirect URIs;
- Register exact redirect URIs without host/path wildcards;
- Validate `state` and transaction;
- Verify `issuer` when multiple authorization servers exist;
- Reject callbacks without a pending transaction;
- Never log raw callback URLs.

### Custom schemes when mandatory

If an ecosystem or IdP requires a custom scheme:

- Use a reverse-domain namespaced scheme owned by the app;
- Restrict callback paths and validate thoroughly;
- Use PKCE S256;
- Use random, single-use `state`;
- Use short-lived, single-use authorization codes;
- Validate redirect URIs at the authorization server;
- Never trust self-reported package names in callbacks;
- Test against another app attempting to register the same scheme.

Custom schemes lack domain verification comparable to App Links/Universal Links. PKCE reduces code interception impact, but does not by itself verify that the receiving app is authentic in all scenarios.

## 8. State, nonce, and transaction binding

Authentication deep links must bind the callback to an app-initiated transaction. Never process a callback as an isolated request.

### State

`state` is a random value binding the authorization response to the initiating transaction. The app stores `state` in protected transaction storage, bound to redirect/issuer, and marks it consumed.

### Nonce

In OIDC, `nonce` is sent in the authentication request to bind the ID token to that request. The client validates the `nonce` claim in the ID token if a `nonce` was sent. `state` and `nonce` serve distinct purposes.

### Transaction record

Transient storage example:

`````````json
{
  "transaction_id": "tx-9c31",
  "state_hash": "server-or-client-side-verifier",
  "issuer": "https://id.example.com",
  "redirect_uri": "https://links.example.com/mobile/callback",
  "pkce_verifier_ref": "secure-local-reference",
  "nonce": "random-oidc-nonce",
  "created_at": "2026-11-22T06:30:00Z",
  "expires_at": "2026-11-22T06:35:00Z",
  "status": "PENDING"
}
`````````

This is a conceptual schema example. Never log `code_verifier` or tokens. Secrets must reside in protected app storage and persist only as long as the transaction needs.

### Preventing duplicate callbacks

- `state` is accepted only once;
- Expired transactions are rejected;
- Callbacks with wrong issuer/redirect/tenant are rejected;
- Two concurrent callbacks must not both complete the transaction;
- Completed callbacks must not create a second session;
- Transient data is deleted per policy upon success/failure.

## 9. Magic links, email verification, and recovery links

Magic links let users tap an email link to sign in or finish an action. Convenience aside, the URL becomes a bearer secret if it embeds an authentication token.

### Risks

- Emails forwarded or mailboxes compromised;
- Links recorded in browser history, proxy logs, or analytics;
- Email security scanners automatically opening links ahead of the user;
- Links copied to another device/app;
- Tokens replayed within their validity window;
- Misconfigured Universal Link associations;
- App displaying account data before the backend verifies the token.

### Token design

- Random high-entropy tokens;
- Store hash/verifier on the server instead of plaintext where appropriate;
- Bind token to account, purpose, and transaction;
- Short expiry scaled to risk;
- Single-use with atomic consumption;
- Never reuse the same token across login, email verification, and password reset;
- Rate-limit link requests;
- Notify users when links are used or sensitive credentials change.

### Email scanners and GET side effects

Many email/security systems automatically fetch URLs to check for phishing. If a GET request immediately consumes the token and alters account state, the scanner can invalidate the link before the user clicks it.

For sensitive actions, a plain GET should not complete side effects. Use an intermediate confirmation page where GET renders the transaction and an explicit user action sends a POST to verify/consume the token; or design another prefetch-resilient handoff. Evaluate token exposure and ensure the intermediate page cannot become an open redirect.

### Never put access tokens in deep links

Never send bearer access tokens or refresh tokens in callback URLs. URLs can enter browser/app logs and be routed to other apps. For native OAuth, use authorization code + PKCE and exchange the code at the token endpoint.

## 10. App not installed, fallbacks, and deferred deep links

When a user opens a link without the app installed, the domain can render a web fallback. Fallbacks must behave predictably and avoid leaking tokens.

### Safe fallbacks

- An HTTPS webpage on a controlled domain;
- Display only content permitted prior to authentication;
- Provide an official app-store install button;
- Never pass tokens/secrets into store URL query parameters;
- Never redirect to arbitrary domains;
- After install, if deferred deep linking is supported, the server must re-verify transaction and expiry.

### Deferred deep links

Deferred deep linking attempts to bring users to the right content after installing the app. Never store raw authorization codes or bearer tokens in the clipboard, install referrer, or attribution parameters. Store an opaque transaction reference, then have the server verify status, account binding, expiry, and user intent when the app launches.

### Fallbacks must not elevate privileges

If the app fails to open, the browser fallback must not assume the user is authenticated. Every action must proceed through a secure web or app authentication flow.

## 11. Handling callbacks on Android

Android receives deep links via intent filters and passes URLs to an Activity. Apps must validate URIs before routing.

### Intent filter

Illustrative example:

`````````xml
<activity
    android:name=".AuthCallbackActivity"
    android:exported="true">
    <intent-filter android:autoVerify="true">
        <action android:name="android.intent.action.VIEW" />
        <category android:name="android.intent.category.DEFAULT" />
        <category android:name="android.intent.category.BROWSABLE" />
        <data
            android:scheme="https"
            android:host="links.example.com"
            android:pathPrefix="/mobile/callback" />
    </intent-filter>
</activity>
`````````

This is an illustrative configuration. Verify `exported`, intent filters, host/path, app signing, and verified link state per Android version. If an Activity is exported, any app can send intents directly to it; callbacks must therefore be verified in both the app and server without trusting the intent source.

### Intent checks

- Process only `ACTION_VIEW` with a data URI matching contract;
- Parse using the `Uri` API;
- Check exact scheme/host/path;
- Reject duplicate `code`/`state` or anomalous parameters;
- Never trust arbitrary `extras` from callers;
- Never auto-route to a WebView or arbitrary URL;
- Prevent duplicate processing upon Activity recreation or `onNewIntent`;
- Verify transaction state before calling the token endpoint.

### Android App Links

Ensure `assetlinks.json` is served accurately and package/fingerprint match the release build. Test app link verification after changing signing keys, app IDs, or domains. Never assume an intent filter proves the domain was verified.

## 12. Handling callbacks on iOS

iOS Universal Links are delivered to the app through the appropriate lifecycle callback, typically scene delegate or app delegate depending on architecture.

### Universal Links

- Configure the Associated Domains entitlement;
- Serve AASA on the exact domain;
- Handle user activity continuation;
- Validate URL host/path against allowlist;
- Verify `state`/transaction before exchanging the authorization code;
- Handle cases where the app does not open and the browser renders the website.

### Custom URL schemes

Custom schemes arrive through the URL handling callback. Because other apps can register the same scheme, treat them as untrusted input and enforce PKCE/`state`/exact redirect matching.

### Do not trust a callback just because iOS invoked the app

OS routing does not prove a callback belongs to a pending transaction. The app must validate transaction ID/`state`, issuer, expiry, redirect URI, and server-side single-use semantics.

## 13. Open redirects and link wrapping

Some email or marketing providers wrap links through a redirector to measure clicks. If the redirector is uncontrolled, it can leak tokens or create open redirect paths.

### Open redirects

If an app/web endpoint accepts arbitrary destination URLs from query parameters, an attacker can craft a link that looks hosted on a trusted domain but redirects users to a spoofed website.

Controls:

- Reject arbitrary redirect targets;
- Use an origin/path allowlist;
- Prefer opaque route IDs over full URLs;
- Canonicalize before comparing;
- Block non-HTTPS schemes unless defined;
- Never redirect with authorization codes/tokens to other hosts;
- Preserve `state` and transaction binding across legitimate steps.

### Link wrapping

If an email provider wraps URLs, authentication callbacks must traverse only an evaluated, explicitly configured redirector domain. Better yet, use a first-party domain for magic links/OAuth callbacks. Never allow redirectors to log query strings containing secrets.

### Referrer and browser leakage

Landing pages receiving tokens in URLs should set an appropriate `Referrer-Policy`, avoid loading third-party resources, avoid sending full URLs to analytics, and strip secrets from URLs as early as possible. Headers cannot erase copies already logged by intermediaries; token design must limit impact upon exposure.

## 14. URI parameter pollution and parser confusion

Attackers can append duplicate parameters or vary encodings so the app and backend interpret the URI differently.

Examples:

`````````text
https://links.example.com/auth/callback?state=expected&state=attacker
https://links.example.com/auth/callback?code=one&code=two
`````````

### Rules

- For sensitive parameters such as `code`, `state`, `issuer`, and `tenant`, accept only the exact multiplicity defined by the protocol;
- Reject duplicate parameters where semantics forbid them;
- Apply the same parser/canonicalization policy end-to-end;
- Never mix query and fragment as dual credential sources;
- Reject oversized URIs or malformed encodings;
- Never use substring matching for host validation;
- Never treat a domain suffix as proof of organizational ownership.

Host validation must compare the parsed, canonicalized hostname—not check whether the string contains `links.example.com`. For example, `attacker.example.com?next=links.example.com` is not a trusted domain.

## 15. Token storage and app lifecycle

Once a deep link completes authentication, the app must store tokens/sessions appropriately for the platform and threat model.

### Token storage

- Prefer Keychain on iOS and Android Keystore-backed storage;
- Never store tokens in logs, clipboards, URLs, or analytics;
- Avoid storing bearer tokens in plaintext `SharedPreferences`/`UserDefaults`;
- Use access tokens with appropriate lifetimes;
- Protect refresh tokens with rotation/reuse detection;
- Revoke tokens on logout, account recovery, or compromise;
- Exclude secrets from uncontrolled cloud backups.

### App lifecycle

- Never keep authorization codes in global variables longer than necessary;
- Clear `state`/PKCE verifiers after exchange or transaction expiry;
- Handle the app being killed mid-flow and callbacks arriving after relaunch;
- Never complete a transaction twice after process recreation;
- Lock sensitive screens when backgrounded per risk;
- Never display private content from notifications/deep links before session verification.

### Device binding

If sender-constrained tokens or key-based proofs are needed, generate and store keys in the platform keystore where feasible. Device binding carries its own threat model: root/jailbreak or malware can alter assurance, and a device must not be declared trusted based on a single signal.

## 16. Multi-account, tenants, and account linking

An app may support multiple signed-in accounts or tenants. Deep links must specify which account/tenant a transaction belongs to without letting callers alter the binding.

### Risks

- Account A's callback processed inside account B's context;
- Tenant ID tampered in the URL;
- Magic link sent for email A opened while signed into email B;
- Invitation link used to escalate privileges on another account;
- App auto-linking accounts based on unverified email addresses.

### Controls

- Bind transactions to subject/tenant or explicitly unassigned state;
- Verify `issuer` and `audience`;
- Reconcile account context after token exchange;
- For account linking, require authentication/consent for both identities;
- Never use an `email` claim as the sole linking key if issuer/verification semantics are insufficiently trusted;
- Audit link, unlink, and tenant switch events;
- Prevent invite links from granting roles above policy.

If a magic link is used to sign in, the server must determine the account from the issued token record. Never trust an account ID or email passed by the URI caller.

## 17. Logging, monitoring, and privacy

Deep links can carry codes, `state`, tokens, or identifiers. Logging full URLs is a common source of leakage.

### Do not log

- Authorization codes;
- Access/refresh/ID tokens;
- Magic-link or password-reset tokens;
- PKCE verifiers;
- Raw CSRF/`state`/`nonce` values;
- Session cookies;
- Raw URL query/fragment if secrets may be present;
- Private keys or raw assertions.

### Events to log

| Event | Suggested fields |
| --- | --- |
| `mobile.deeplink.received` | App version, route class, sanitized source context |
| `mobile.deeplink.rejected` | Reason code, scheme/host class, request ID |
| `mobile.deeplink.association_failed` | Platform, domain, association status |
| `mobile.auth.callback.started` | Transaction reference, issuer reference |
| `mobile.auth.callback.state_failed` | Transaction reference, reason code |
| `mobile.auth.callback.completed` | Transaction reference, result |
| `mobile.magic_link.consumed` | Token reference, purpose, result |
| `mobile.magic_link.replay_rejected` | Token reference, time and source context |
| `mobile.session.created` | Subject reference, auth method, session reference |

### Monitoring

- App link association failure rates;
- Callback `state` mismatches;
- Authorization code exchange failures;
- Duplicate/replayed callbacks;
- Expired/reused magic links;
- Redirects to hosts outside allowlists;
- Unusual app versions or signing fingerprints;
- Browser/app fallback rates;
- Token issuance from anomalous callbacks;
- Deep links opening unauthorized resources.

Logs need correlation IDs for investigation without recording URLs containing secrets. Log route templates, host classes, and token references instead of raw queries.

## 18. Threat model: deep link attacks

| Risk | How it occurs | Control |
| --- | --- | --- |
| **Custom scheme hijacking** | Another app registers the same scheme to receive callbacks | Verified HTTPS links, PKCE, `state`, exact redirect |
| **App impersonation** | Malicious app spoofs handler or UI | Domain association, app signing, transaction verification |
| **Open redirect** | Link redirects to attacker-controlled host | Allowlists, canonicalization, reject arbitrary URLs |
| **Authorization code interception** | Code read by another app via callback | PKCE S256, short-lived single-use codes |
| **Callback injection** | Sending a callback with no transaction | `state`/`nonce` binding, pending transaction check |
| **Callback replay** | Resubmitting a completed callback | Atomic consume and single-use codes |
| **Magic link leakage** | Token exposed in email/logs/history | Opaque single-use tokens, `no-store`, redaction, short expiry |
| **Email scanner prefetch** | Scanner opens link before user | GET performs no side effects, explicit confirmation |
| **Parameter pollution** | Duplicate `state`/code/tenant causes parser divergence | Strict parser and reject duplicates |
| **Host confusion** | Substring check instead of parsed hostname | Exact host validation |
| **Cross-account confusion** | Account A link used inside session B | Subject/tenant transaction binding |
| **Deferred link abuse** | Install referrer holds stale token | Opaque reference, server-side expiry and verification |
| **Token in fragment/query** | Token logged or forwarded | Never place bearer tokens in URLs |
| **Universal link misconfiguration** | Association file permits overly broad paths/apps | Least privilege for domains/paths and monitoring |
| **AASA/assetlinks takeover** | Domain hosting or DNS compromised | Domain security, TLS, change review |
| **WebView credential capture** | App collects IdP password in embedded WebView | External user-agent |
| **Session fixation** | Callback elevates an old session | Rotate session ID after authentication |
| **Intent spoofing** | Another app sends intents directly | Treat intents as untrusted input, verify transaction server-side |

## 19. Design scenario: logging into an app from an email magic link

A retail app sends emails containing HTTPS links. When tapped, the link opens the app and signs the user in automatically. Currently, the system stores tokens in plaintext in the database, tokens expire after one day, and the GET request consumes the token immediately. The app also accepts custom scheme callbacks for older devices.

### Flaws in the initial design

1. Email scanners can open the link ahead of the user and invalidate the token;
2. Tokens have a long lifetime and are stored in plaintext;
3. Links may be logged in proxy/email/browser logs;
4. Custom schemes can be registered by other apps;
5. Callbacks lack `state` or transaction binding;
6. The app could sign in account A inside a context currently set to account B;
7. A token could be reused if two concurrent requests read `pending` state simultaneously;
8. Error responses reveal whether an email has an account.

### Redesign

1. Generate high-entropy random tokens; store verifiers/hashes and token references server-side.
2. Bind tokens to account, `purpose=login`, transaction, and short risk-aligned expiry.
3. Use domain-verified HTTPS Universal Links/App Links as the primary path.
4. GET loads only the page/transaction confirmation; sensitive consumption requires explicit user action and POST.
5. When opening the app, the app sends the opaque token reference/transaction proof to the backend over TLS for verification.
6. The server consumes the token atomically; the second request is rejected.
7. The app reconciles subject/tenant against session context before finalizing login.
8. For OAuth federation, use an external user-agent, authorization code + PKCE, and `state`/`nonce`.
9. Never place access/refresh tokens in URIs; never log queries or fragments.
10. If falling back to a custom scheme, still enforce PKCE/`state` and accept callbacks only for pending transactions.
11. Upon success, create a new session, revoke old sessions per policy, and notify via an appropriate channel.
12. Public responses avoid account enumeration; internal audit logs retain reason codes.

### Expected outcomes

- Email scanners cannot auto-complete login;
- Exposed tokens have limited lifetime and scope;
- Other apps cannot complete callbacks merely by intercepting the URL;
- Links cannot arbitrarily switch accounts/tenants;
- Under concurrent replay, only one request succeeds;
- Safe web fallback works if the app is not installed.

## 20. Acceptance test suite

| Case | How to test | Expected result |
| --- | --- | --- |
| Verified Android App Link | Open HTTPS link on device with verified app | Opens exact app/path |
| Android unverified domain | Open link when association is invalid | App is not assumed to be a trusted handler |
| Android wrong fingerprint | Use mismatched `assetlinks` fingerprint | Domain verification fails |
| iOS Universal Link | Open link with valid AASA/entitlement | Opens exact app |
| iOS AASA mismatch | Wrong Team ID/Bundle ID/path | Link is not handled by app as verified |
| Custom scheme collision | Install test app registering same scheme | Flow remains protected by PKCE/`state`; no tokens issued to rogue app |
| Wrong scheme | Send URI scheme outside allowlist | Reject |
| Wrong host | Send host resembling trusted domain | Reject |
| Wrong path | Send path outside callback allowlist | Reject or route safely |
| Duplicate `state` | Send `state` twice in query | Reject |
| Duplicate `code` | Send two authorization codes | Reject |
| Missing transaction | Send callback with no pending login | Reject |
| `state` mismatch | Send `state` differing from transaction | Reject |
| `state` replay | Resubmit completed callback | Do not create new session |
| Expired transaction | Send callback past TTL | Reject |
| PKCE mismatch | Supply verifier not matching challenge | Token endpoint rejects |
| Redirect URI mismatch | Use URI not matching registration | Authorization/token flow rejects |
| Wrong issuer | Send callback from different issuer | Reject |
| OIDC `nonce` mismatch | ID token contains wrong nonce | Client rejects |
| Authorization code replay | Exchange code a second time | Token endpoint rejects |
| Access token in URL | Inspect links/callbacks | No bearer tokens in URIs |
| Magic link scanner | Automated GET mimicking email scanner | Sensitive action not completed |
| Magic link consume | User confirms valid link | Token consumed exactly once |
| Magic link race | Send two concurrent POSTs with same token | Only one request succeeds |
| Magic link expiry | Use link past expiry | Reject |
| Wrong account context | Use account A link while app is in account B | Prompt confirmation/switch per policy; never silently link |
| Open redirect | Set return URL to external domain | Rejected |
| Host confusion | Use `attacker.example?next=links.example.com` | Rejected |
| Percent encoding | Try anomalous path/host encodings | Consistent canonicalization, reject ambiguity |
| Oversized URI | Send overly long URI/query | Safe rejection |
| Intent spoofing | Another app sends intent directly to exported activity | Does not complete without transaction/proof |
| App lifecycle replay | Deliver callback after process recreation | Transaction processed at most once |
| App not installed | Open link on device without app | Safe HTTPS fallback |
| Deferred deep link | Install app after opening link | Server re-verifies reference/expiry/user intent |
| Token storage | Inspect storage/logs/backups | Tokens protected, no plaintext logs |
| Referrer leakage | Open landing page with token context | Secrets not leaked to third-party resources |
| Account enumeration | Request magic link for existing/non-existing email | Consistent public responses |
| Audit redaction | Inspect events/logs | No raw codes, tokens, `state`, or verifiers |

Testing must run on physical Android/iOS devices across multiple OS versions, browsers, email clients, and uninstalled-app states. Parser unit tests alone do not prove domain association, OS routing, or callback lifecycle safety.

## 21. Deep link implementation checklist

- **Purpose:** Is the link navigation-only or can it alter state/authentication?
- **Scheme/domain:** Are Android App Links/iOS Universal Links preferred for organization-controlled domains?
- **Association:** Are `assetlinks`/AASA, package/bundle ID, signing fingerprints, and paths accurate?
- **Domain security:** Are DNS, TLS, and association file hosting protected?
- **URI validation:** Are scheme, host, path, encoding, duplicate parameters, and length checked?
- **Routing:** Deep links never grant permissions; does the backend check resource authorization?
- **OAuth:** External user-agent, authorization code, PKCE S256, `state`, `nonce`, and exact redirect URI?
- **Callback:** Accept only pending transactions matching issuer/audience and not yet consumed?
- **Custom schemes:** Are collision risks and fallback controls addressed?
- **Magic links:** High-entropy tokens, purpose-bound, short-lived, single-use, verifier stored?
- **Scanners:** GET executes no sensitive side effects; proper user confirmation exists?
- **Token leakage:** No bearer/refresh tokens or verifiers in URLs/logs/analytics?
- **Open redirects:** Return URL allowlisting/canonicalization?
- **Account context:** Subject/tenant bound; never trust caller-supplied account IDs in URIs?
- **App lifecycle:** Duplicate callbacks, process restarts, and concurrent deliveries handled?
- **Storage:** Tokens/secrets kept in platform-protected storage with revocation?
- **Fallbacks:** Browser/install/deferred links never auto-elevate privileges?
- **Monitoring:** Metrics for association failures, callback mismatches, replays, and stale link usage?
- **Privacy:** URL queries/fragments redacted; no third-party scripts reading secrets?
- **Testing:** Tested hijacking, intent spoofing, replay, scanners, open redirects, parser ambiguity, and OS routing?

### Self-check questions

1. How do navigation deep links differ from authentication callbacks?
2. Why are custom URL schemes vulnerable to hijacking by other apps?
3. How do Android App Links and iOS Universal Links verify the app/domain relationship?
4. Does a verified app link prove the user is authorized to view a resource?
5. Why can native apps not hold client secrets like confidential servers?
6. What two distinct risks do PKCE and `state` solve?
7. What role does OIDC `nonce` play in callbacks?
8. Why should access tokens not be placed in URLs?
9. How can email scanners break magic links if GET executes side effects?
10. Why must single-use tokens be consumed atomically?
11. How should a deep-link router handle duplicate parameters and host confusion?
12. When the app is not installed, what must fallback/deferred links re-verify?

## Conclusion

**Deep links arrive from outside the application and must be treated as untrusted input until verified against the exact transaction.** For navigation links, apps must parse URIs safely and the backend must still verify authorization. For authentication callbacks, prefer domain-verified Android App Links/iOS Universal Links; use an external user-agent, exact redirect URIs, authorization code + PKCE, `state`/`nonce`, and single-use transactions. Magic/recovery links require high-entropy tokens, purpose/account binding, short expiry, single-use semantics, and no side effects on GET requests opened by email scanners. Never place bearer tokens in URLs, disallow arbitrary redirects, and never trust caller-passed accounts/tenants. Rotation/revocation, app lifecycle handling, fallbacks, auditing, and testing on physical devices complete the defense boundary across the browser, operating system, mobile app, and backend.
