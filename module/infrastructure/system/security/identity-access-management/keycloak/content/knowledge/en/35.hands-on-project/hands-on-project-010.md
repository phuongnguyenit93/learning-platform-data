# Testing Logout Across Multiple Applications

## Lab Objectives

A user may access multiple applications using the same Keycloak SSO session. When they log out from application A, you must determine precisely what happens to the SSO session, application B's state, and tokens accepted by an API. Those three outcomes do not necessarily change at the same moment.

In this lab, you build an environment with two browser OIDC applications and one JWT-verifying API. You will test local logout, Keycloak logout, logout detection in the second app, refresh validity, and lifetimes of issued access tokens. An extension section explains how to test front-channel and backchannel logout when backend-backed apps are available.

The lab uses JavaScript to provide a lightweight cross-platform setup. Conclusions rest on protocols, session boundaries, and enforcement points, independent of Java, Spring Security, or specific backend frameworks.

## 1. Defining the Logout Contract Before Testing

"Log out of all applications" can mean several different things:

| Layer | State to Observe | Example |
| --- | --- | --- |
| Initiating app | A's local tokens or session | A no longer shows signed-in state |
| Keycloak SSO | Realm browser session | B cannot mint new tokens from the terminated SSO session |
| Other apps | B's local state | B detects logout and stops authenticated operations |
| API | Decision on already-issued tokens | Token rejected per expiration or API revocation mechanism |
| Other devices | Other sessions of the same user | Terminated or preserved per operation scope? |
| External IdP | Upstream session if brokered | Continues auto-logging in without prompting for password? |

An example product contract might state:

> Standard logout ends the current SSO session and prevents refreshing from it. Applications detect the change via configured mechanisms. APIs performing local JWT verification continue accepting valid access tokens until expiration. Logging out all devices is a separate operation.

Another product might require APIs to reject tokens immediately upon logout. That requires additional enforcement mechanisms and proof at the API; simply shortening token lifespans or changing UI labels does not satisfy an immediate-revocation requirement.

For the baseline lab, we deliberately configure the API for local JWT verification without querying Keycloak session state. This clearly exposes the boundaries of logout with respect to unexpired access tokens.

## 2. Lab Model

```mermaid
flowchart LR
    U[Browser sharing profile] --> A[App A :8401]
    U --> B[App B :8402]
    A --> K[Keycloak realm logout-lab]
    B --> K
    A --> R[API :8500]
    B --> R
    R --> J[Keycloak JWKS]
```

The two apps use two distinct clients:

```text
Realm:        logout-lab
Client A:     logout-app-a
Client B:     logout-app-b
API audience: logout-lab-api

App A:        http://127.0.0.1:8401/
App B:        http://127.0.0.1:8402/
API:          http://127.0.0.1:8500/protected

Local issuer:
http://127.0.0.1:8080/realms/logout-lab
```

Separate clients help uncover per-application configuration bugs and behaviors. Opening two tabs of the same client does not substitute for multi-application logout testing.

All HTTP addresses here belong to a local loopback learning setup. When deploying to real networks, configure HTTPS and proper hostnames for Keycloak, apps, and APIs. Never use lab dev servers in production.

## 3. Preparing Realm and Clients

### 3.1. Accounts and Lifetimes

Create realm `logout-lab` and a test account `learner01`. Complete any required actions before measuring logout. Create a second user `learner02` if verifying one user's logout leaves other users unaffected.

To keep tests brisk, set Access Token Lifespan to around 2 minutes in the lab realm while keeping SSO Session Idle/Max longer, such as covering a lab session. Record actual values; 2 minutes is a lab choice, not a universal production recommendation.

The sample API sets `clockTolerance=0`, so tokens are rejected once expired per the API host's clock. Sync clocks before evaluating delays.

### 3.2. Configuring App A and App B

Create two public OIDC clients:

| Setting | `logout-app-a` | `logout-app-b` |
| --- | --- | --- |
| Client authentication | Off | Off |
| Standard Flow | On | On |
| Direct Access Grants | Off | Off |
| Implicit Flow | Off | Off |
| PKCE method | S256 | S256 |
| Valid Redirect URIs | `http://127.0.0.1:8401/` | `http://127.0.0.1:8402/` |
| Valid Post Logout Redirect URIs | `http://127.0.0.1:8401/` | `http://127.0.0.1:8402/` |
| Web Origins | `http://127.0.0.1:8401` | `http://127.0.0.1:8402` |
| Front Channel Logout | Off for baseline lab | Off for baseline lab |
| Backchannel Logout URL | Empty | Empty |
| Admin URL | Empty | Empty |

Two SPAs lack backend session stores to receive backchannel logouts. Do not point a Backchannel Logout URL at an HTML page expecting it to destroy tokens sitting in a browser tab.

In this lab, applications initiate logout via the adapter. The second app's logout-detection mechanism will be toggled deliberately during tests. Logout mechanisms in Keycloak are described in the [Server Administration Guide](https://www.keycloak.org/docs/latest/server_admin/).

### 3.3. API Audience

Create API-identifying client `logout-lab-api`; no token-issuing flows need enabling on this client. Create an OIDC client scope, e.g. `logout-lab-api-audience`, with an **Audience** mapper:

- Included Client Audience: `logout-lab-api`.
- Add to access token: On.
- Add to ID token: Off.

Assign that scope as a default client scope on both A and B. The sample API requires `aud` to contain `logout-lab-api` rather than accepting any JWT solely because it has a valid signature.

Keep the access token signature algorithm as `RS256` to match the sample API profile. If choosing another algorithm, adjust the API's trusted algorithm list intentionally.

## 4. Building Both Apps from One Codebase

You need Node.js and npm compatible with Vite and the chosen libraries. Vite currently specifies Node.js 20.19+ or 22.12+; pick a supported runtime branch and record exact versions. See the [Vite guide](https://vite.dev/guide/).

In a fresh lab directory, run:

```text
npm init -y
npm install keycloak-js jose
npm install --save-dev vite
```

Preserve `package-lock.json` to reproduce via `npm ci`. Never save tokens or user credentials inside project files.

### 4.1. `index.html`

```html
<!doctype html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Logout lab</title>
</head>
<body>
  <h1 id="title">Logout lab</h1>
  <p>Each button executes one isolated action for clear observation.</p>
  <button id="login">Log in</button>
  <button id="local">Clear local state</button>
  <button id="global">Log out at Keycloak</button>
  <button id="refresh">Force refresh</button>
  <button id="capture">Hold test access token in memory</button>
  <button id="current-api">Call API with current token</button>
  <button id="held-api">Call API with held token</button>
  <button id="drop">Clear held test token</button>
  <h2>Status</h2>
  <pre id="status"></pre>
  <h2>Events</h2>
  <pre id="events"></pre>
  <script type="module" src="/main.js"></script>
</body>
</html>
```

### 4.2. `main.js`

Update `KEYCLOAK_URL` if your lab instance runs at another URL. Keep `MONITOR_SESSION=false` during the first test round.

```javascript
import Keycloak from 'keycloak-js';

const KEYCLOAK_URL = 'http://127.0.0.1:8080';
const REALM = 'logout-lab';
const MONITOR_SESSION = false;
const API_URL = 'http://127.0.0.1:8500/protected';
const clients = {
  '8401': 'logout-app-a',
  '8402': 'logout-app-b'
};
const clientId = clients[location.port];
if (!clientId) throw new Error('Run app only on registered lab ports.');
const home = `${location.origin}/`;
const keycloak = new Keycloak({
  url: KEYCLOAK_URL,
  realm: REALM,
  clientId
});
let heldToken;
let heldExpiry;
const events = [];

function record(message) {
  events.push(`${new Date().toISOString()} ${message}`);
  if (events.length > 40) events.shift();
  document.querySelector('#events').textContent = events.join('\n');
}

function render() {
  document.querySelector('#title').textContent = clientId;
  const exp = keycloak.tokenParsed?.exp;
  document.querySelector('#status').textContent = JSON.stringify({
    clientId,
    monitorSession: MONITOR_SESSION,
    authenticated: Boolean(keycloak.authenticated),
    currentTokenSecondsLeft: typeof exp === 'number'
      ? Math.max(0, exp - Math.floor(Date.now() / 1000)) : null,
    hasHeldToken: Boolean(heldToken),
    heldTokenSecondsLeft: typeof heldExpiry === 'number'
      ? Math.max(0, heldExpiry - Math.floor(Date.now() / 1000)) : null
  }, null, 2);
}

// Never write JWTs, refresh tokens, or callback URLs into the event log.
keycloak.onAuthSuccess = () => { record('AUTH_SUCCESS'); render(); };
keycloak.onAuthLogout = () => { record('AUTH_LOGOUT_DETECTED'); render(); };
keycloak.onAuthRefreshSuccess = () => { record('REFRESH_SUCCESS'); render(); };
keycloak.onAuthRefreshError = () => { record('REFRESH_ERROR'); render(); };
keycloak.onTokenExpired = () => { record('ACCESS_TOKEN_EXPIRED'); render(); };

async function callApi(token, label) {
  if (!token) {
    record(`${label}: NO_TOKEN`);
    return;
  }
  const response = await fetch(API_URL, {
    headers: { Authorization: `Bearer ${token}` },
    cache: 'no-store'
  });
  record(`${label}: HTTP_${response.status}`);
}

function bind(id, action) {
  document.querySelector(`#${id}`).addEventListener('click', async () => {
    try {
      await action();
    } catch {
      record(`${id}: ACTION_FAILED`);
    }
    render();
  });
}

bind('login', () => keycloak.login({ redirectUri: home }));
bind('local', () => {
  heldToken = undefined;
  heldExpiry = undefined;
  keycloak.clearToken();
  record('LOCAL_STATE_CLEARED');
});
bind('global', () => keycloak.logout({ redirectUri: home }));
bind('refresh', async () => {
  try {
    await keycloak.updateToken(-1);
    record('FORCED_REFRESH_COMPLETED');
  } catch {
    keycloak.clearToken();
    record('FORCED_REFRESH_FAILED_LOCAL_STATE_CLEARED');
  }
});
bind('capture', () => {
  if (!keycloak.token) {
    record('CAPTURE: NO_TOKEN');
    return;
  }
  heldToken = keycloak.token;
  heldExpiry = keycloak.tokenParsed?.exp;
  record('TEST_TOKEN_CAPTURED_IN_MEMORY');
});
bind('drop', () => {
  heldToken = undefined;
  heldExpiry = undefined;
  record('TEST_TOKEN_REMOVED');
});
bind('current-api', () => callApi(keycloak.token, 'CURRENT_TOKEN_API'));
bind('held-api', () => callApi(heldToken, 'HELD_TOKEN_API'));

try {
  const authenticated = await keycloak.init({
    onLoad: 'check-sso',
    flow: 'standard',
    pkceMethod: 'S256',
    checkLoginIframe: MONITOR_SESSION,
    checkLoginIframeInterval: 5,
    redirectUri: home,
    enableLogging: false
  });
  record(authenticated ? 'INIT_AUTHENTICATED' : 'INIT_UNAUTHENTICATED');
} catch {
  record('INIT_FAILED');
}
render();
setInterval(render, 1000);
```

API buttons intentionally do not auto-refresh before sending requests. This cleanly separates access token validation from Keycloak refresh outcomes. This is a lab observation tool; real applications need proper token expiration and auth-failure handling.

The held test token stays strictly in memory to simulate a captured copy of an issued token. It is never written to UI, console, `localStorage`, or `sessionStorage`. When the adapter clears its state, the test copy remains until explicitly dropped or the tab reloads/closes; this is strictly for testing unexpired token artifacts.

`logout`, `clearToken`, `updateToken`, and session-status iframe limitations are described in the [Keycloak JavaScript adapter](https://www.keycloak.org/securing-apps/javascript-adapter).

## 5. Building the Token-Verifying API

Create `api.mjs` in the same directory:

```javascript
import { createServer } from 'node:http';
import { createRemoteJWKSet, jwtVerify } from 'jose';

const ISSUER = process.env.KC_LAB_ISSUER
  ?? 'http://127.0.0.1:8080/realms/logout-lab';
const AUDIENCE = 'logout-lab-api';
const allowedOrigins = new Set([
  'http://127.0.0.1:8401',
  'http://127.0.0.1:8402'
]);
const issuerUrl = new URL(ISSUER);
const localHttp = issuerUrl.protocol === 'http:'
  && ['127.0.0.1', '[::1]'].includes(issuerUrl.hostname);
if ((issuerUrl.protocol !== 'https:' && !localHttp)
    || issuerUrl.search || issuerUrl.hash
    || issuerUrl.username || issuerUrl.password
    || ISSUER.endsWith('/')) {
  throw new Error('Invalid lab issuer configuration.');
}
const keys = createRemoteJWKSet(
  new URL(`${ISSUER}/protocol/openid-connect/certs`),
  { timeoutDuration: 5000 }
);

const server = createServer(async (request, response) => {
  response.setHeader('Cache-Control', 'no-store');
  response.setHeader('Content-Type', 'application/json');
  response.setHeader('Vary', 'Origin');
  const origin = request.headers.origin;
  if (origin && !allowedOrigins.has(origin)) {
    response.writeHead(403).end(JSON.stringify({ decision: 'DENY' }));
    return;
  }
  if (origin) response.setHeader('Access-Control-Allow-Origin', origin);
  response.setHeader('Access-Control-Allow-Headers', 'Authorization');
  response.setHeader('Access-Control-Allow-Methods', 'GET, OPTIONS');

  const url = new URL(request.url, 'http://127.0.0.1:8500');
  if (url.pathname !== '/protected') {
    response.writeHead(404).end('{}');
    return;
  }
  if (request.method === 'OPTIONS') {
    response.writeHead(204).end();
    return;
  }
  if (request.method !== 'GET') {
    response.writeHead(405).end('{}');
    return;
  }

  try {
    const match = /^Bearer ([^\s]+)$/.exec(request.headers.authorization ?? '');
    if (!match) throw new Error('Missing bearer token');
    await jwtVerify(match[1], keys, {
      issuer: ISSUER,
      audience: AUDIENCE,
      algorithms: ['RS256'],
      requiredClaims: ['sub', 'iat', 'exp'],
      clockTolerance: 0
    });
    response.writeHead(200).end(JSON.stringify({ decision: 'ALLOW' }));
  } catch {
    response.writeHead(401).end(JSON.stringify({ decision: 'DENY' }));
  }
});
server.listen(8500, '127.0.0.1', () => {
  console.log('Lab API listening on loopback :8500');
});
```

The API fetches keys from the preconfigured issuer. It makes no introspection calls, does not know whether the Keycloak session still exists, and maintains no revocation list. `jwtVerify` verifies signature and supplied JWT constraints; see the [jose documentation](https://github.com/panva/jose/blob/main/docs/jwt/verify/functions/jwtVerify.md).

Consequently, unexpired access tokens may continue to be accepted after the SSO session ends. That is expected behavior of the sample API, not a test defect or proof that Keycloak failed to log out.

This API is solely for observing token validation. It contains no business data, role gates, or object-level authorization policies.

## 6. Starting Processes and Establishing Baseline

Open three terminals in the lab directory.

API terminal:

```text
node api.mjs
```

App A terminal:

```text
npx vite --host 127.0.0.1 --port 8401 --strictPort
```

App B terminal:

```text
npx vite --host 127.0.0.1 --port 8402 --strictPort
```

If changing the frontend issuer, update `KC_LAB_ISSUER` on the API to match. PowerShell example:

```powershell
$env:KC_LAB_ISSUER = 'https://sso.lab.example/realms/logout-lab'
node .\api.mjs
```

Using a single browser profile:

1. Open A and sign in as `learner01`.
2. Open B; B should acquire login via SSO without re-prompting for credentials unless extra auth conditions apply.
3. Call the API from both A and B; both must return HTTP `200`.
4. In B, click Hold test access token in memory and note remaining lifetime.
5. Inspect the active session in Keycloak, confirming both client A and client B belong to the session under test.

If the API does not return `200` before logout, do not evaluate logout yet. Fix issuer, audience, algorithm, CORS, or expired tokens first. A pre-existing audience failure is not evidence of effective logout.

## 7. Case L01: Clearing Local State Only in App A

Keep `MONITOR_SESSION=false`.

1. From baseline, click **Clear local state** in A.
2. Observe A transitions to `authenticated=false`.
3. In B, click Force refresh and call API with current token.
4. In A, click Log in again.

Expected results:

- B still refreshes and calls the API successfully.
- A can regain SSO login automatically while the Keycloak session remains alive.
- Clearing local state does not end the SSO session.

This test distinguishes behaviors. A button labeled "Logout" that only invokes `clearToken()` or deletes app cookies cannot be described as system-wide SSO logout.

## 8. Case L02: Keycloak Logout from A, Observing B

Re-establish baseline; hold an unexpired token with ample remaining lifetime in B.

1. From A, click **Log out at Keycloak**.
2. Complete any confirmation pages Keycloak displays per configuration.
3. Wait for redirect back to A, or follow the return link if Keycloak displays a confirmation screen.
4. Observe A is no longer signed in after `check-sso` initialization.
5. Do not reload B yet; record its current UI state.
6. In B, call the API with the held token while it remains unexpired.
7. In B, click **Force refresh**.
8. Wait until the held token expires, then call the API with that held copy again.

Results to classify:

| Observation | Expected Outcome for Lab Config |
| --- | --- |
| Corresponding SSO session in Keycloak | Terminated |
| B's state prior to a fresh check | May still display signed-in |
| API with unexpired held token | May continue returning `200`; sample API only verifies JWT |
| Forced refresh on B | Fails because the underlying session is gone |
| B's local state after refresh failure handling | Cleared by lab code |
| API with held token past `exp` | `401` |

The adapter updates state when performing checks or handling refreshes. Keeping the session iframe disabled in this round prevents B from auto-detecting logout before you inspect it.

You must use `updateToken(-1)` for the refresh test. `updateToken(5)` can observe the token still has sufficient validity and skip sending a refresh request; that outcome would not prove the SSO session is still active.

The flow initiated by A corresponds to RP-Initiated Logout. The post-logout destination must belong to the client's allowed set. See [OpenID Connect RP-Initiated Logout](https://openid.net/specs/openid-connect-rpinitiated-1_0.html).

### Where Does Compliance Stop?

If your system's contract permits JWTs to remain valid until expiration, record that window explicitly in results. If the requirement is blocking the API immediately upon logout, a `200` response after logout fails that requirement even though it matches the sample API's design.

Immediate revocation requires mechanisms such as status lookups, server sessions, or enforcement-point revocation. When changing designs, test caches and every API instance; never infer from a failed refresh that the API blocked old tokens.

## 9. Case L03: Enabling Session Monitoring in Apps

Set `MONITOR_SESSION=true` in `main.js`, reload both A and B, and establish a fresh baseline. Never edit files mid-test as the dev server may hot-reload and discard held memory tokens.

1. Sign in to A then B within the same browser profile.
2. In B, hold a test token if re-testing the API.
3. Log out at Keycloak from A.
4. Observe events and how quickly B updates state.
5. Record browser, version, hostname topology, and cookie policies.

Where the session-status iframe is supported, B can detect logout without waiting for a user-triggered refresh. Where browsers restrict third-party cookies/tracking or iframes fail, behavior may fall back to token/refresh detection.

Do not promise that `checkLoginIframeInterval=5` means every browser logs out in exactly 5 seconds. Iframe execution constraints, background-tab throttling, and browser policies all impact timing. Measure across every browser in your product's support matrix.

The adapter's session-status iframe and OIDC Front-Channel Logout are two separate mechanisms. Never label iframe polling as "front-channel logout tested."

## 10. Case L04: Multiple Browser Profiles and All-Device Logout

Open a second browser profile sharing no cookies with the first. Sign in as the same `learner01` in A/B across both profiles. Observe two independent sessions in Keycloak.

Run two distinct experiments:

### Standard Logout in the First Profile

Log out from A in the first profile. Check both profiles via forced refresh.

The expected scope of standard logout is the session bound to that transaction; do not assume it terminates all sessions for the account. Record actual behavior and verify against your version/configuration policy.

### Logging Out All Sessions for the Account

Re-establish both sessions, then use the administrative action to terminate all sessions for `learner01` in the lab realm. Never use realm-wide logout-all when targeting a single account.

Verify:

- Refreshes fail in both browser profiles for `learner01`.
- Apps handle failures and clear local state properly.
- Sessions belonging to `learner02`, if any, remain untouched outside scope.
- Issued JWTs continue being evaluated per the API's validation model; logging out all sessions does not add state lookups to the sample API.

An administrative command returning success only proves the request was accepted. Application-level checks prove the observable impact.

## 11. Extension: Testing Backchannel Logout with Backend Apps

This section requires two backend applications maintaining server-side sessions and supporting OIDC Back-Channel Logout. The two SPAs in the basic lab do not meet that requirement. Never claim backchannel logout is tested merely because the SPA lab passed.

### 11.1. Preparing the Logout Receiver

For each backend:

- Store the mapping between local sessions and issuer plus `sid`/`sub` at login.
- Expose a `POST` form endpoint receiving `logout_token` per protocol.
- Verify the logout token before invalidating the matching local session.
- Ensure Keycloak can reach the endpoint over the network; `localhost` inside a Keycloak container is not the app machine's loopback.
- Configure **Backchannel Logout URL** to the exact endpoint, and disable Front Channel Logout to select the desired mechanism in Keycloak client settings.
- If identifying sessions by `sid`, configure and verify both sides agree on this claim.

Token verification must follow [OpenID Connect Back-Channel Logout](https://openid.net/specs/openid-connect-backchannel-1_0.html): signature, issuer, audience, issued-at, logout event claim, session/user identifier, absence of nonce, and replay protection per implementation profile. Never accept an ordinary ID token as a logout command merely because Keycloak signed it.

Backchannel requests carry no browser session cookies. The endpoint must use verified token contents to locate the session to destroy. Receiving the same valid request multiple times must be idempotent and never destroy unrelated sessions.

### 11.2. Backend Test Suite

| Case | Action | Observation Required |
| --- | --- | --- |
| B01 | Log out at A while both A and B hold local sessions | B receives logout token; B's session is invalidated |
| B02 | Close tab B before logging out at A | Backend B still processes notification without an open tab |
| B03 | Log out test account from Admin Console | Scoped backends receive and execute logout properly |
| B04 | Keep old B session cookie and call protected resource | Cookie can no longer access the destroyed session |
| B05 | Block network route to B's endpoint in lab | Propagation failure is detected; do not report all apps logged out |
| B06 | Send forged artifact with bad signature/issuer/audience | Endpoint rejects; valid sessions remain unaffected |
| B07 | Two concurrent sessions or two users exist | Destroys strictly the session identified in the logout token |

For B04, the cookie still sitting in the browser does not fail the test. Backchannel logout does not clear browser cookies directly; what must be proven is that the server rejects the cookie because its backing session is invalid.

An HTTP `200` from the logout endpoint is insufficient if the handler merely logs and ignores it. You must call a protected resource using the old session cookie to prove actual invalidation. Do not assume Keycloak retries infinitely or that every app received notice when an endpoint is briefly unreachable; measure and operate per real implementation mechanics.

## 12. Extension: Testing Front-Channel Logout

For clients genuinely supporting front-channel logout, configure the receiving URL per specification. That endpoint must destroy app state as designed when loaded by the browser, checking issuer/session parameters if used.

The test suite should cover:

1. Normal logout allowing the logout page to finish completely.
2. Closing the browser prematurely during logout.
3. Browsers enforcing strict third-party cookie/content restrictions.
4. CSP, `frame-ancestors`, or headers blocking iframe embedding.
5. Re-calling protected resources after notification.

When browsers fail to load the iframe or omit required context, local sessions may survive unintentionally. Inspect network traces, app logs, and resource outcomes; an HTTP `200` iframe load does not prove the right session was destroyed.

Never weaken CSP globally just to turn a test green. Adjust design and trust scopes properly. See [OpenID Connect Front-Channel Logout](https://openid.net/specs/openid-connect-frontchannel-1_0.html).

## 13. Scenarios with External IdPs or SAML

When Keycloak federates with an external IdP, logout in the application realm and logout at the IdP are distinct states to observe separately. After logout, a user might immediately sign back in via an active upstream session. That can be a brand-new SSO transaction rather than an unrevoked old Keycloak session.

To distinguish them, record timestamps and session identifiers before and after, inspect fresh authorization requests, and verify IdP logout configuration. Never rely solely on whether the browser prompts for a password.

If your application set includes SAML service providers, add separate tests for SAML Single Logout and SP local sessions. Passing OIDC logout across two clients proves nothing about SAML SLO. Certificates, endpoints, bindings, and per-SP/IdP support must each be tested within scope.

Offline access also requires separate tests. Do not request `offline_access` in the basic lab; never infer that all offline tokens are revoked solely from normal browser-session refresh results.

## 14. Recording Evidence and Measuring Propagation Time

For each test run, record at minimum:

- Browser/profile, version, and cookie policy.
- Participating clients and enabled logout mechanisms.
- Operation scope: local, current SSO session, or all sessions for an account.
- Command issuance time, Keycloak processing time, and app detection time.
- Refresh outcomes and resource calls using old token artifacts.
- Relevant access token expiration timestamps.
- Untested components or failures occurring prior to reaching the branch under test.

Sample report:

```yaml
testId: L02
clients: [logout-app-a, logout-app-b]
mechanism: rp-initiated-logout
sessionMonitor: false
scope: current-sso-session
keycloakSessionEnded: true
appBForcedRefresh: rejected
appBLocalStateCleared: true
capturedTokenBeforeExpiry: accepted
capturedTokenAfterExpiry: rejected
apiValidationMode: local-jwt
result: PASS_FOR_DECLARED_LAB_CONTRACT
```

This template reflects the lab's declared contract. If product requirements demand immediate API revocation, the same observation `capturedTokenBeforeExpiry: accepted` must yield a failure against that requirement.

Use aliases for users and sessions when sharing evidence. Never store raw JWTs, refresh tokens, logout tokens, cookies, or secrets in reports. Use test IDs and safe correlation IDs to link logs across components.

## 15. Completion Matrix

| Check | Deciding Question |
| --- | --- |
| Local logout | Proved local clearing differs from ending SSO? |
| Logout from A | Scoped Keycloak session terminated? |
| App B | Which mechanism detected logout and after how long? |
| Refresh | Forced an actual refresh rather than checking local token validity? |
| Old access token | When did the API actually accept vs reject it? |
| Multiple profiles | Distinguished current session from all account sessions? |
| Other users | Maintained strict impact boundaries? |
| Iframe-restricted browsers | Documented support limits and fallback behavior? |
| Backends if present | Server session destroyed; old cookie no longer grants access? |
| SAML/external IdP if present | Tested explicitly rather than inferred from OIDC? |

Deliver client configs, lab code, dependency versions, and a redacted results table. Mark front-channel, backchannel, SAML, or external IdP coverage as tested only when matching components exist and their tests have run.

Finish by clearing held test tokens, closing test browser contexts, stopping the three lab processes, and cleaning up test clients/accounts per environment rules. If token lifespans were shortened in a shared realm, restore approved values and document the change.