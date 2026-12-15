# Implementing Authorization Code with PKCE Using a Platform-Neutral Client

## Lab Objectives

In this lab, you build a command-line client that signs in through Keycloak using OpenID Connect Authorization Code and PKCE `S256`. The user enters credentials in the browser at Keycloak. The client receives the authorization code via a loopback address, exchanges the code for tokens, and verifies the identity.

The reference client uses Node.js so it can run on Windows, Linux, and macOS. Messages are constructed using standard HTTP, URLs, and common cryptographic primitives without a Keycloak adapter or web framework. You can therefore port the exact implementation to another language while keeping the protocol contract intact. The `jose` library only assists with JWT signature and claim validation to avoid writing signature verification by hand.

Upon completion, you must prove that:

- A public client signs in successfully without holding a client secret.
- A `code_verifier` is generated uniquely per transaction and sent only to the token endpoint.
- Keycloak enforces PKCE `S256`, even if a client deliberately omits PKCE parameters.
- The client rejects callbacks with an invalid `state` and ID tokens with an invalid `nonce`.
- The client verifies the ID token's signature, issuer, audience, and lifetime before accepting the identity.
- A consumed authorization code cannot be exchanged for tokens a second time.

This lab targets a test realm and test account. The concepts covering applications, tokens, and identities apply broadly and do not depend on Java or Spring Security.

## 1. Client Architecture and Boundaries

The model comprises three components:

| Component | Role |
| --- | --- |
| Keycloak | Authorization Server and OpenID Provider; handles login, issues codes and tokens |
| System browser | Renders login page and follows redirect steps |
| Command-line client | Holds transaction state, opens loopback listener, exchanges code, verifies ID token |

```mermaid
sequenceDiagram
    participant C as Command-line client
    participant B as Browser
    participant K as Keycloak
    C->>C: Generate verifier, challenge, state, nonce
    C->>C: Listen on 127.0.0.1:8400
    C->>B: Print login URL for user to open
    B->>K: Authorization request with S256 challenge
    K->>B: Login and MFA steps if configured
    K->>B: Redirect with code and state
    B->>C: Loopback callback
    C->>C: Verify state and response issuer if supported
    C->>K: POST code + verifier + redirect_uri
    K->>K: Validate code, client, and PKCE
    K-->>C: Token response
    C->>K: Fetch public keys from JWKS
    C->>C: Verify ID token and nonce
    C->>K: Call UserInfo with access token
    K-->>C: User claims
    C->>C: Match sub, print minimal output
```

The callback uses `http://127.0.0.1:8400/callback` because the listener runs strictly on the same device's loopback interface. This is an appropriate redirect pattern for native apps per [RFC 8252](https://datatracker.ietf.org/doc/rfc8252/). The loopback HTTP exception does not permit sending codes or tokens over HTTP on a real network. When using a remote Keycloak instance, its issuer and endpoints must use HTTPS.

This sample handles a single transaction and exits. It does not build a session-backed website, store long-lived refresh tokens, or implement a resource server. That scope is sufficient to observe the full Authorization Code with PKCE flow.

## 2. Distinguishing PKCE, State, and Nonce

These values serve distinct purposes:

| Value | Where Generated? | Where Sent? | Where Verified? |
| --- | --- | --- | --- |
| `code_verifier` | Client, via cryptographic RNG | Token endpoint | Keycloak recomputes challenge and compares |
| `code_challenge` | Client, derived from verifier | Authorization endpoint | Keycloak binds to the transaction's code |
| `state` | Client, unique per transaction | Authorization request and callback | Client matches against pending state |
| `nonce` | Client, unique per OIDC transaction | Authorization request and ID token | Client matches inside verified ID token |

Formula for the `S256` method:

```text
code_challenge = BASE64URL_NO_PADDING(SHA256(ASCII(code_verifier)))
```

Per [RFC 7636](https://www.rfc-editor.org/rfc/rfc7636.html), the verifier is 43 to 128 characters long from the allowed character set. Generating 32 random bytes and base64url-encoding without padding yields a 43-character verifier. The challenge travels through the browser; the verifier must remain on the client until the code exchange.

PKCE protects the authorization code exchange by requiring the exchanging party to possess the corresponding verifier. It does not turn a public client into a confidential client, does not replace TLS, and does not prevent all consequences if the client host is compromised. `client_id` is a public identifier, not an application password.

In this sample, `state` binds the callback to the open transaction. `nonce` binds the ID token to the OIDC transaction. Never reuse a fixed value across logins, and never reuse the verifier to stand in for the other two values.

## 3. Preparing Keycloak

### 3.1. Prerequisites

You need:

- A running Keycloak instance for learning.
- Administrative permissions for a test realm.
- A browser and command-line client running on the same machine.
- A modern Node.js release compatible with the installed `jose` version; for example, Node.js 22.12+ on the 22 branch or a newer supported branch.
- Loopback port `8400` available.

No framework-based sample app is needed. Nor should you enable Direct Access Grants for this lab: user accounts sign in at the Keycloak login page.

Consistent values used in the lab:

```text
Realm:        pkce-lab
Client ID:    platform-neutral-pkce
Local issuer: http://127.0.0.1:8080/realms/pkce-lab
Redirect URI: http://127.0.0.1:8400/callback
```

If your Keycloak is exposed at another URL, obtain the exact issuer from an administrator-approved configuration. `localhost` and `127.0.0.1` are two distinct hostnames; do not substitute them arbitrarily between steps.

### 3.2. Creating the Public Client

In realm `pkce-lab`, create OIDC client `platform-neutral-pkce`. Tab names and field placement may vary across versions, but the desired state is:

| Setting | Lab Value |
| --- | --- |
| Client type/protocol | OpenID Connect |
| Client authentication | Off (public client) |
| Standard Flow | On |
| Implicit Flow | Off |
| Direct Access Grants | Off |
| Valid Redirect URIs | Exactly `http://127.0.0.1:8400/callback` |
| Web Origins | Leave empty for this command-line client |
| PKCE method / Proof Key for Code Exchange Code Challenge Method | `S256` |
| ID token signature algorithm | `RS256`, matching the sample code's verification profile |

This client does not call the token endpoint from browser JavaScript, so there is no need to open CORS with Web Origins `*`. Never configure a wildcard redirect just to avoid callback errors.

In particular, distinguish "client sends PKCE" from "server requires PKCE." Leaving the PKCE field blank may allow requests without PKCE. To meet the lab objective, the client configuration must require `S256`. This option's meaning is described in the [Keycloak OIDC client basic settings documentation](https://github.com/keycloak/keycloak/blob/main/docs/documentation/server_admin/topics/clients/oidc/con-basic-settings.adoc).

Create a test user, such as `learner01`, and set credentials per realm policy. You can enable MFA via an existing authentication flow; the client will traverse that browser flow without handling passwords or OTPs directly.

### 3.3. Checking Discovery

The discovery endpoint has the form:

```text
{issuer}/.well-known/openid-configuration
```

It provides the authorization endpoint, token endpoint, JWKS URI, and related metadata. Keycloak publishes these endpoints per the [OIDC endpoints guide](https://www.keycloak.org/securing-apps/oidc-layers).

In the sample code, the issuer is preconfigured and must match metadata exactly. Subsequent endpoints must belong to the expected Keycloak URLs under that issuer. Pinning these URLs makes the lab's trust boundary explicit and prevents sending codes/verifiers to an unintended token endpoint.

## 4. Creating the Client Directory

In a fresh lab directory on your machine, run:

```text
npm init -y
npm install jose
```

Keep `package-lock.json` so you can reproduce the exact dependency set using `npm ci` later. Use compatible Node.js and `jose` versions per the [official jose documentation](https://github.com/panva/jose). The code file below uses the `.mjs` extension so ESM syntax works without editing `type` in `package.json`.

Create `pkce-client.mjs` with the contents from the next section. This is sample code for learners to save and run in a lab environment; tokens remain strictly in process memory.

## 5. Complete Client Code

The code supports test modes selected via the `TEST_MODE` variable. The default mode is `normal`.

```javascript
import { createServer } from 'node:http';
import { randomBytes, createHash, timingSafeEqual } from 'node:crypto';
import { createLocalJWKSet, jwtVerify } from 'jose';

const ISSUER = process.env.KC_ISSUER
  ?? 'http://127.0.0.1:8080/realms/pkce-lab';
const CLIENT_ID = 'platform-neutral-pkce';
const REDIRECT_URI = 'http://127.0.0.1:8400/callback';
const MODE = process.env.TEST_MODE ?? 'normal';
const MODES = new Set([
  'normal', 'wrong-verifier', 'omit-verifier',
  'wrong-state', 'wrong-nonce', 'replay'
]);
let stage = 'configuration';

class LabError extends Error {
  constructor(code) {
    super(code);
    this.code = code;
  }
}
const fail = code => { throw new LabError(code); };
const randomValue = () => randomBytes(32).toString('base64url');
const equal = (left, right) => {
  if (typeof left !== 'string' || typeof right !== 'string') return false;
  const a = Buffer.from(left, 'utf8');
  const b = Buffer.from(right, 'utf8');
  return a.length === b.length && timingSafeEqual(a, b);
};

function checkIssuerConfiguration() {
  if (!MODES.has(MODE)) fail('UNKNOWN_TEST_MODE');
  const url = new URL(ISSUER);
  if (url.username || url.password || url.search || url.hash
      || ISSUER.endsWith('/')) fail('INVALID_ISSUER_CONFIGURATION');
  const localHttp = url.protocol === 'http:'
    && ['127.0.0.1', '[::1]'].includes(url.hostname);
  if (url.protocol !== 'https:' && !localHttp) {
    fail('HTTPS_REQUIRED_FOR_REMOTE_ISSUER');
  }
}

async function jsonRequest(url, options = {}) {
  const response = await fetch(url, {
    ...options,
    redirect: 'error',
    signal: AbortSignal.timeout(10000)
  });
  const data = await response.json();
  return { ok: response.ok, status: response.status, data };
}

async function loadMetadata() {
  const result = await jsonRequest(
    `${ISSUER}/.well-known/openid-configuration`
  );
  if (!result.ok) fail('DISCOVERY_HTTP_ERROR');
  const metadata = result.data;
  if (metadata.issuer !== ISSUER) fail('DISCOVERY_ISSUER_MISMATCH');

  const paths = {
    authorization_endpoint: 'auth',
    token_endpoint: 'token',
    jwks_uri: 'certs',
    userinfo_endpoint: 'userinfo'
  };
  for (const [field, suffix] of Object.entries(paths)) {
    const expected = `${ISSUER}/protocol/openid-connect/${suffix}`;
    if (metadata[field] !== expected) fail('UNEXPECTED_ENDPOINT');
  }
  if (!metadata.response_types_supported?.includes('code')) {
    fail('CODE_FLOW_NOT_ADVERTISED');
  }
  if (!metadata.code_challenge_methods_supported?.includes('S256')) {
    fail('S256_NOT_ADVERTISED');
  }
  return metadata;
}

async function receiveCode(expectedState, metadata) {
  let resolveCode;
  let rejectCode;
  const callback = new Promise((resolve, reject) => {
    resolveCode = resolve;
    rejectCode = reject;
  });
  // Attach early handler to avoid unhandled rejection while listener is open.
  callback.catch(() => {});

  let consumed = false;
  let timer;
  const server = createServer((request, response) => {
    response.setHeader('Cache-Control', 'no-store');
    response.setHeader('Referrer-Policy', 'no-referrer');
    response.setHeader('Content-Type', 'text/plain; charset=utf-8');
    response.setHeader('Content-Security-Policy', "default-src 'none'");

    if (request.method !== 'GET'
        || request.headers.host !== '127.0.0.1:8400') {
      response.writeHead(400).end('Invalid request.');
      return;
    }
    const url = new URL(request.url, REDIRECT_URI);
    if (url.pathname !== '/callback') {
      response.writeHead(404).end('Not found.');
      return;
    }
    if (consumed) {
      response.writeHead(409).end('Transaction already finished.');
      return;
    }
    consumed = true;
    clearTimeout(timer);

    try {
      const single = name => {
        const values = url.searchParams.getAll(name);
        if (values.length > 1) fail('DUPLICATE_CALLBACK_PARAMETER');
        return values[0];
      };
      if (!equal(single('state'), expectedState)) fail('STATE_MISMATCH');
      const responseIssuer = single('iss');
      if ((metadata.authorization_response_iss_parameter_supported === true
          && responseIssuer !== ISSUER)
          || (responseIssuer !== undefined && responseIssuer !== ISSUER)) {
        fail('CALLBACK_ISSUER_MISMATCH');
      }
      if (single('error') !== undefined) fail('AUTHORIZATION_DENIED');
      const code = single('code');
      if (typeof code !== 'string' || code.length === 0) {
        fail('MISSING_AUTHORIZATION_CODE');
      }
      response.writeHead(200).end('Callback received. Check terminal output.');
      resolveCode(code);
    } catch (error) {
      response.writeHead(400).end('Login did not complete. Check terminal.');
      rejectCode(error);
    } finally {
      server.close();
      server.closeIdleConnections();
    }
  });
  server.requestTimeout = 5000;
  server.headersTimeout = 5000;
  server.on('error', () => {
    clearTimeout(timer);
    rejectCode(new LabError('LOOPBACK_LISTENER_ERROR'));
  });

  await new Promise((resolve, reject) => {
    server.once('error', reject);
    server.listen(8400, '127.0.0.1', resolve);
  });
  timer = setTimeout(() => {
    consumed = true;
    server.close();
    server.closeAllConnections();
    rejectCode(new LabError('AUTHORIZATION_TIMEOUT'));
  }, 180000);
  return { callback };
}

async function verifyIdentity(tokens, metadata, expectedNonce) {
  if (typeof tokens.id_token !== 'string'
      || typeof tokens.access_token !== 'string'
      || tokens.token_type?.toLowerCase() !== 'bearer') {
    fail('UNEXPECTED_TOKEN_RESPONSE');
  }

  const jwks = await jsonRequest(metadata.jwks_uri);
  if (!jwks.ok) fail('JWKS_HTTP_ERROR');
  const keys = createLocalJWKSet(jwks.data);
  const { payload } = await jwtVerify(tokens.id_token, keys, {
    issuer: ISSUER,
    audience: CLIENT_ID,
    algorithms: ['RS256'],
    requiredClaims: ['sub', 'iat', 'exp', 'nonce'],
    maxTokenAge: '5m',
    clockTolerance: 5
  });

  // Lab profile trusts only a single audience for the ID token.
  const audiences = Array.isArray(payload.aud) ? payload.aud : [payload.aud];
  if (audiences.length !== 1 || audiences[0] !== CLIENT_ID) {
    fail('ID_TOKEN_AUDIENCE_PROFILE_MISMATCH');
  }
  if (payload.azp !== undefined && payload.azp !== CLIENT_ID) {
    fail('ID_TOKEN_AZP_MISMATCH');
  }
  if (typeof payload.sub !== 'string' || payload.sub.length === 0) {
    fail('INVALID_SUBJECT');
  }
  if (!equal(payload.nonce, expectedNonce)) fail('NONCE_MISMATCH');

  if (payload.at_hash !== undefined) {
    const expectedHash = createHash('sha256')
      .update(tokens.access_token, 'ascii')
      .digest().subarray(0, 16).toString('base64url');
    if (!equal(payload.at_hash, expectedHash)) fail('AT_HASH_MISMATCH');
  }

  const userinfo = await jsonRequest(metadata.userinfo_endpoint, {
    headers: { Authorization: `Bearer ${tokens.access_token}` }
  });
  if (!userinfo.ok) fail('USERINFO_HTTP_ERROR');
  if (userinfo.data.sub !== payload.sub) fail('USERINFO_SUBJECT_MISMATCH');
  return payload;
}

async function main() {
  checkIssuerConfiguration();
  stage = 'discovery';
  const metadata = await loadMetadata();

  const verifier = randomValue();
  const challenge = createHash('sha256')
    .update(verifier, 'ascii').digest('base64url');
  const state = randomValue();
  const nonce = randomValue();

  stage = 'callback';
  const { callback } = await receiveCode(
    MODE === 'wrong-state' ? randomValue() : state,
    metadata
  );

  const authorizationUrl = new URL(metadata.authorization_endpoint);
  authorizationUrl.search = new URLSearchParams({
    response_type: 'code',
    response_mode: 'query',
    client_id: CLIENT_ID,
    redirect_uri: REDIRECT_URI,
    scope: 'openid profile',
    state,
    nonce,
    code_challenge: challenge,
    code_challenge_method: 'S256'
  }).toString();

  console.log('Open the following URL in a browser on the same machine:');
  console.log(authorizationUrl.toString());
  console.log('Do not share transaction URLs or enable HTTP logging containing tokens.');

  const code = await callback;
  stage = 'token-exchange';
  const form = new URLSearchParams({
    grant_type: 'authorization_code',
    client_id: CLIENT_ID,
    redirect_uri: REDIRECT_URI,
    code
  });
  if (MODE !== 'omit-verifier') {
    form.set('code_verifier', MODE === 'wrong-verifier'
      ? randomValue() : verifier);
  }
  const exchange = () => jsonRequest(metadata.token_endpoint, {
    method: 'POST',
    headers: { 'Content-Type': 'application/x-www-form-urlencoded' },
    body: form.toString()
  });

  const result = await exchange();
  if (!result.ok) fail('TOKEN_ENDPOINT_REJECTED_REQUEST');
  stage = 'identity-validation';
  const identity = await verifyIdentity(
    result.data,
    metadata,
    MODE === 'wrong-nonce' ? randomValue() : nonce
  );

  if (MODE === 'replay') {
    stage = 'authorization-code-replay';
    const replay = await exchange();
    if (replay.status !== 400 || replay.data.error !== 'invalid_grant'
        || replay.data.access_token !== undefined) {
      fail('AUTHORIZATION_CODE_REPLAY_NOT_REJECTED_AS_EXPECTED');
    }
    console.log('REPLAY_REJECTED: true');
  }

  console.log(JSON.stringify({
    authenticated: true,
    issuer: identity.iss,
    subject: identity.sub,
    idTokenValidated: true,
    userinfoSubjectMatched: true
  }, null, 2));
}

main().catch(error => {
  // Print only technical error code, never token response, callback URL, or stack.
  const code = typeof error?.code === 'string'
    && /^[A-Z][A-Z0-9_]{0,80}$/.test(error.code)
    ? error.code : 'REQUEST_OR_VALIDATION_FAILED';
  console.error(`FAIL: ${code}; stage=${stage}`);
  process.exitCode = 1;
});
```

`createLocalJWKSet` accepts the key set fetched from the pinned endpoint; `jwtVerify` verifies the signature and specified JWT constraints. Validating `nonce`, comparing UserInfo, and checking OIDC profile constraints remain the client's responsibility. You can cross-check options in the [jwtVerify documentation](https://github.com/panva/jose/blob/main/docs/jwt/verify/functions/jwtVerify.md) and [JWTVerifyOptions](https://github.com/panva/jose/blob/main/docs/jwt/verify/interfaces/JWTVerifyOptions.md).

The code deliberately accepts only `RS256`-signed ID tokens and a single audience matching the client. This is a constrained profile for the lab; if a deployment chooses different algorithms or multiple audiences, you must design and verify the corresponding trust set rather than removing checks to let arbitrary tokens pass.

## 6. Running a Valid Login Case

### 6.1. Running with Default Configuration

If using the exact local issuer from the lab, run:

```text
node pkce-client.mjs
```

If using a different issuer, on PowerShell you can run:

```powershell
$env:KC_ISSUER = 'https://sso.lab.example/realms/pkce-lab'
$env:TEST_MODE = 'normal'
node .\pkce-client.mjs
```

On POSIX-style shells:

```bash
KC_ISSUER='https://sso.lab.example/realms/pkce-lab' \
TEST_MODE='normal' node pkce-client.mjs
```

After the client prints the URL, open it in a browser on the same machine. Sign in with the test account. When the browser reaches the callback, return to the terminal.

Expected output looks like:

```json
{
  "authenticated": true,
  "issuer": "http://127.0.0.1:8080/realms/pkce-lab",
  "subject": "<identifier of test account>",
  "idTokenValidated": true,
  "userinfoSubjectMatched": true
}
```

Do not include real production user `subject` values in public reports. In the lab, you can substitute an alias when capturing output.

If the browser already has an SSO session, Keycloak may not prompt for a password again. That does not mean the client bypassed Keycloak: it still traversed the authorization endpoint and received a fresh transaction. Use a private browser window or log out the test account if you need to observe the login screen from scratch.

### 6.2. What to Observe

In the authorization request, identify `response_type=code`, client, redirect, scope, state, nonce, challenge, and method `S256`.

In the callback, you will see `code` and `state`; `iss` and additional parameters may also appear depending on version and configuration. There are no access tokens or refresh tokens in the callback for this flow. The code remains sensitive data even though it is short-lived and bound by PKCE.

The token request is an HTTP POST with an `application/x-www-form-urlencoded` body:

```text
grant_type=authorization_code
client_id=platform-neutral-pkce
redirect_uri=http://127.0.0.1:8400/callback
code=<code received via callback>
code_verifier=<transaction-specific verifier>
```

This shows the logical fields; when actually transmitted, they must be form-encoded like `URLSearchParams` in the code. Never send `code` or `code_verifier` in the token endpoint's query string.

The code exchange request is performed by the Node process, so it will not appear as a page fetch request in Browser DevTools. Do not conclude there was no token request just because it does not appear in the browser's Network tab.

## 7. Verifying ID Token and UserInfo Appropriately

The client uses `scope=openid` to request an OIDC transaction. A successful login is not just the token endpoint returning `200`: the client must also validate the ID token against the trust profile.

In the code:

1. Public keys are fetched from the JWKS URI under the verified issuer.
2. Signature is verified using pre-allowed algorithms.
3. `iss`, `aud`, `exp`, `iat`, and required claims are verified.
4. `nonce` matches the pending transaction.
5. `azp`, if present, must match the lab client.
6. `at_hash`, if present in an `RS256` ID token, is matched against the received access token.
7. UserInfo returns the same `sub` as the verified ID token.

The code allows a 5-second clock skew and requires the ID token to have been issued within 5 minutes. This is a lab choice, not the default expiration of every Keycloak setup. Clock drift can cause verification failures; never fix them by disabling expiration checks.

ID token verification and `sub` matching from UserInfo are described in [OpenID Connect Core](https://openid.net/specs/openid-connect-core-1_0.html). When moving to a full OIDC SDK, understand which checks the SDK performs for the app and which remain application policy.

The access token is used to call UserInfo in this lab. If extending to a business API, configure audience/scope/roles for that API and let the API verify the access token per its policy. Never use an ID token as a bearer token for an arbitrary API, and never infer business permissions solely from the fact that a user authenticated.

## 8. Negative Test Cases That Must Fail

Each run generates a fresh set of values. When testing failures, always start a new transaction; never take a code from one run to infer behavior about a verifier from another.

On PowerShell, select the mode before each run:

```powershell
$env:TEST_MODE = 'wrong-verifier'
node .\pkce-client.mjs
```

Switch to the modes in the table below. On POSIX, you can run `TEST_MODE='wrong-verifier' node pkce-client.mjs`.

| Mode | Intentional Mutation | Expected Result |
| --- | --- | --- |
| `normal` | No transaction mutation | Login and identity verification succeed |
| `wrong-verifier` | Send a different verifier than the one used for challenge | Token endpoint rejects; client does not report authenticated |
| `omit-verifier` | Omit verifier during code exchange | Token endpoint rejects |
| `wrong-state` | Client expects a different state than sent | Client rejects callback before code exchange |
| `wrong-nonce` | Client expects a different nonce than sent | Client rejects ID token; does not call UserInfo |
| `replay` | After a valid transaction, exchange the exact same code again | Second exchange rejected with `invalid_grant` |

Error-inducing modes are expected to exit with `FAIL` and a non-zero exit code. In negative testing, that signal is the desired outcome. If they output `authenticated: true`, stop and inspect your verification logic.

### 8.1. Wrong Verifier

In the `wrong-verifier` case, the challenge is still derived from the original verifier. The code substitutes only the verifier in the token request. Therefore, this case directly proves Keycloak binds code issuance to code exchange.

Example safe output:

```text
FAIL: TOKEN_ENDPOINT_REJECTED_REQUEST; stage=token-exchange
```

The report only needs the test ID, HTTP status, and OAuth error code observed via approved tools. Do not capture full token requests or body logs as evidence.

### 8.2. Wrong State and Wrong Nonce

`wrong-state` fails on the client before the token request. It tests the client's callback protection, not Keycloak's verifier check.

`wrong-nonce` may have already received valid tokens from Keycloak, yet the client refuses to accept the identity. It tests binding the ID token to the expected transaction. Therefore, a `200` from the token endpoint in this case does not make the test case a successful login.

### 8.3. Code Replay

The `replay` mode prints an additional line:

```text
REPLAY_REJECTED: true
```

This case reuses the exact same code and parameters from the successful exchange. If you used a different verifier on the second attempt, you would fail to separate "code already used" from "PKCE mismatch." A server may apply additional revocation measures upon detecting code replay; do not continue using tokens from the replay test in other experiments.

### 8.4. Request Without PKCE

To verify server-side enforcement:

1. Run the client in `normal` mode and copy the printed authorization URL.
2. In a copy of the URL used solely for this test, remove both `code_challenge` and `code_challenge_method` before opening it in the browser.
3. Observe Keycloak rejecting the request that does not satisfy the `S256` configuration.
4. Stop the client if Keycloak displays an error page without redirecting back to the callback.

The expected result is that the token issuance transaction cannot complete for a request missing PKCE. Depending on error type and version, Keycloak may return an error to the callback or show an error page. Do not require all authorization errors to share the exact same presentation.

If a request without PKCE still completes, review the client's PKCE method field and any relevant client policies. Having `normal` succeed only proves the client sends PKCE; it is not sufficient to prove the server rejects clients that omit PKCE.

### 8.5. Unregistered Redirect URI

Craft a test request with a redirect URI whose path or hostname differs from the registered value. Keycloak must refuse to use the unpermitted destination. With an invalid redirect URI, do not expect the server to redirect the error back to that untrusted destination itself.

Do not change the configuration to a wildcard just to bypass a test case. Exact redirect URIs are part of authorization code protection, as emphasized in [OAuth 2.0 Security Best Current Practice](https://www.rfc-editor.org/rfc/rfc9700.html).

## 9. Common Errors and Diagnostic Approach

| Symptom | Possible Cause | Proper Resolution |
| --- | --- | --- |
| `LOOPBACK_LISTENER_ERROR` | Port already in use or listener permissions restricted | Free the port; if changing ports, update registered URI and code together |
| Browser cannot reach callback | Browser running on different machine/VM from client | Run on the same machine or redesign redirects for the app type |
| `DISCOVERY_ISSUER_MISMATCH` | Wrong hostname, context path, or realm | Match published issuer and Keycloak URL configuration |
| `UNEXPECTED_ENDPOINT` | Metadata differs from pinned URL profile | Verify topology before adjusting trusted endpoint list |
| Redirect URI error at Keycloak | Port, path, scheme, or hostname mismatch | Compare the entire URI against client settings |
| Token endpoint rejects | Code expired/used, wrong verifier, wrong client/redirect | Start a fresh transaction and verify all values belong to the same transaction |
| Client asks for secret or reports client auth error | Client authentication is enabled | Use the public client specified by the lab; do not embed secrets in code to bypass misconfiguration |
| Missing ID token | Missing `openid` scope or non-OIDC response | Check scope and flow; never treat an access token as a replacement ID token |
| JWT expired/not yet valid | Clock drift or stale token | Sync clocks, start a new transaction, keep expiration checks |
| Audience/algorithm mismatch | Client or signing profile differs from lab config | Configure the profile properly rather than accepting arbitrary audiences/algorithms |
| UserInfo rejected | Access token invalid or revoked | Inspect responses safely and check session state; do not print tokens to terminal |

`127.0.0.1` is resolved by the browser as the machine running the browser itself. If the client runs inside a container or on a remote host, that callback will not reach the container/remote host. Do not solve this by binding the listener to `0.0.0.0` while still treating it as a loopback client.

## 10. Scaling to Real-World Applications

Key invariants to preserve when switching languages or architectures:

| In the Lab | In a Larger Application |
| --- | --- |
| Values stored in process variables | Short-lived transaction store bound to user session or native instance |
| Single callback | Callback handling concurrent transactions with anti-replay state checks |
| Loopback listener | Redirects designed appropriately for web, native, or mobile |
| No client secret | Public clients stay public; confidential clients authenticate appropriately |
| Fetch JWKS on every run | Bounded key caching and refresh mechanism without trusting token-supplied URLs |
| Keep tokens in memory only | Storage, refresh, logout, and revocation policies aligned to application risk |
| Single preconfigured issuer | Trusted issuer/tenant allowlist binding each transaction to its issuer |

For confidential web backends, PKCE remains useful but does not replace client authentication. For browser apps, you must also address XSS risks and select a token/session management pattern. A terminal-based loopback client does not model all of those risks.

In production systems, prefer a platform-appropriate OIDC library to handle the full protocol profile. The code in this lab exposes each message and validation responsibility, and does not cover all extensions, ID token encryption, session strategies, or refresh token management schemes.

## 11. Deliverables and Completion Criteria

Your lab package should include client code, runtime/dependency versions, and a results table stripped of sensitive data:

| Test Case | Result to Record |
| --- | --- |
| Valid login | Verified ID token and matching UserInfo `sub` |
| Wrong verifier | Token endpoint rejects |
| Missing verifier | Token endpoint rejects |
| Wrong state | Client aborts before code exchange |
| Wrong nonce | Client rejects identity |
| Code replay | Second exchange rejected |
| Missing challenge | Server refuses to complete transaction without PKCE |
| Unregistered redirect | Keycloak refuses untrusted destination |

Do not include tokens, verifiers, codes, or passwords in deliverables. For test records, recording the timestamp, case name, account alias, failure stage, and result code suffices for verification.

When finished, reset `TEST_MODE` to `normal` or unset the failure-testing environment variables. Stop any waiting listener processes and disable or delete lab clients and test accounts if no longer needed. Terminating the client process does not log out the SSO session at Keycloak; if you need to end the test session, log out via the configured mechanism or approved account management tools.