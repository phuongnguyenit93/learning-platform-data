# Building a Realm for a Web Application and an API

This hands-on lab builds a small system consisting of Keycloak, a browser-based web application, and an order management API. Users sign in at Keycloak; the web application receives an access token via Authorization Code with PKCE; the API independently verifies the token and checks permissions for each resource.

The goal is not merely to see a successful login screen. Upon completion, you must prove that the API rejects requests missing a token, tokens not intended for the API, and users lacking the required role. The examples use JavaScript so they can run standalone without depending on Java or Spring Security.

## 1. Architecture and Expected Outcomes

```mermaid
sequenceDiagram
    participant U as User
    participant W as Web SPA :3000
    participant K as Keycloak :8080
    participant A as Orders API :4000
    U->>W: Open application and select login
    W->>K: Authorization request + code challenge
    K->>U: Authenticate user
    K-->>W: Authorization code via redirect URI
    W->>K: Exchange code + code verifier
    K-->>W: Access token, ID token, refresh token per configuration
    W->>A: Bearer access token
    A->>K: Fetch discovery/JWKS per trusted configuration
    A->>A: Verify signature, issuer, audience, timestamps, and role
    A-->>W: Data or 401/403
```

The JWKS is fetched and cached by the token verification library as needed; the API does not necessarily call Keycloak on every request. This flow also never passes user passwords through the web application or API.

Addresses and identifiers used consistently throughout the lab:

| Component | Address or Identifier |
|---|---|
| Keycloak | `http://127.0.0.1:8080` |
| Realm | `web-api-lab` |
| Issuer | `http://127.0.0.1:8080/realms/web-api-lab` |
| Web public client | `web-portal` |
| API representative client | `orders-api` |
| Web | `http://127.0.0.1:3000/` |
| API | `http://127.0.0.1:4000` |
| Read permission | Client role `orders-api:orders-read` |
| Sample admin permission | Client role `orders-api:orders-admin` |

This is a local machine environment using HTTP and `start-dev`. When moving to a shared environment, you must deploy HTTPS, fixed hostnames, proper storage, and secret management. Do not expose this lab configuration directly on a public host.

## 2. Design Decisions

### 2.1. A Dedicated Realm for the Lab

A realm holds the system's users, clients, roles, groups, and session policies. Do not use `master` as the application's user realm. `master` is for platform administration; an application realm separates identity configuration and data for the learning scope.

A dedicated realm does not automatically create business authorization between tenants inside the API. If the system holds data for multiple organizations, the API must still verify whether the user is allowed to access the specific organization and object.

### 2.2. Web as a Public Client

JavaScript code is downloaded to the browser and therefore cannot hold a client secret. The `web-portal` client uses Authorization Code with PKCE `S256`, exact redirect URIs, and disables unused flows.

PKCE protects the authorization code exchange if the code is intercepted on its way back to the application. PKCE does not replace user authentication, does not prevent all forms of XSS, and does not allow arbitrary redirect URI configuration.

### 2.3. API as a Resource Server

The API accepts an access token and does not use an ID token as an access credential. It verifies that the token was issued by the right realm and has audience `orders-api`, then checks roles.

The `orders-api` client in Keycloak provides the audience identifier and a place to define client roles. In this lab, the API does not proactively request tokens or call the Admin REST API, so it does not need a client secret to verify JWT signatures. If the API later needs to authenticate to the token endpoint, that is a separate requirement and must have its own client authentication flow designed.

### 2.4. Authentication and Authorization Are Two Steps

- Authentication: Is the token valid and accepted for this API?
- Authorization: Does the identity in the token have permission to perform the requested operation?

A valid token lacking the required role results in `403`. A missing or expired token, wrong issuer, wrong audience, or invalid signature results in `401`. The UI may hide buttons, but the final decision always rests with the API.

## 3. Environment Setup

You need Docker with Compose, a Node.js LTS release compatible with the chosen package versions, and a modern browser. Pin a specific tested Keycloak version; do not use a mutable tag such as `latest` for a reproducible environment.

Project structure to create:

```text
keycloak-web-api-lab/
  compose.yml
  .env
  api/
    package.json
    package-lock.json
    server.mjs
  web/
    package.json
    package-lock.json
    index.html
    main.js
```

The snippets below provide the contents to create in your lab project. Do not commit `.env`, admin credentials, or tokens to a public repository. Record the Keycloak, Node.js, and package versions once completed so subsequent runs use the exact same configuration and lockfiles.

### 3.1. Running Keycloak Locally

Create `compose.yml`:

```yaml
services:
  keycloak:
    image: quay.io/keycloak/keycloak:${KEYCLOAK_VERSION:?must_choose_specific_version}
    command: ["start-dev"]
    environment:
      KC_BOOTSTRAP_ADMIN_USERNAME: lab-admin
      KC_BOOTSTRAP_ADMIN_PASSWORD: ${KEYCLOAK_BOOTSTRAP_PASSWORD:?must_set_lab_password}
    ports:
      - "127.0.0.1:8080:8080"
```

Create `.env` with two real values of your choice:

```dotenv
KEYCLOAK_VERSION=REPLACE_WITH_TESTED_VERSION
KEYCLOAK_BOOTSTRAP_PASSWORD=REPLACE_WITH_RANDOM_LAB_PASSWORD
```

Do not run the literal placeholder values. The example above assumes the selected version supports `KC_BOOTSTRAP_ADMIN_*` variables; if using a different version, check its exact bootstrap mechanism. These variables are for initial administrator creation, not for resetting a password on an existing installation.

Start from the project root directory:

```powershell
docker compose up -d
```

Open `http://127.0.0.1:8080`, enter the Admin Console, and sign in with the bootstrap administrator. Data in this minimal configuration is not managed like a production deployment; replacing or removing the container may lose lab state.

Do not switch back and forth between `localhost` and `127.0.0.1` in this lab. They may point to the same machine, but they are distinct origins and issuer names.

## 4. Creating the Realm and Two Clients

UI field names may vary across versions; what matters is verifying the effective configuration.

### 4.1. Realm `web-api-lab`

Create a realm named `web-api-lab`, and verify the currently selected realm before each subsequent group of operations. To keep the lab straightforward to verify, do not enable public self-registration and do not connect external IdPs or user federation yet.

In the realm token settings, choose an access token lifespan short enough to observe expiration behavior, such as a few minutes. Record the actual value; choosing a number for a lab does not establish a policy suitable for every production application.

Keep the access token signature algorithm as `RS256` to match the sample API. If you change the algorithm, you must update and test the API verification policy at the same time.

### 4.2. Public Client `web-portal`

Create an OpenID Connect client and set:

| Property | Lab Value |
|---|---|
| Client ID | `web-portal` |
| Client authentication | Off |
| Standard flow | On |
| Implicit flow | Off |
| Direct access grants | Off |
| Service account | Not used |
| Authorization services | Not used in this lab |
| Valid redirect URIs | `http://127.0.0.1:3000/` |
| Valid post logout redirect URIs | `http://127.0.0.1:3000/` |
| Web origins | `http://127.0.0.1:3000` |
| PKCE code challenge method | Require `S256` if the version provides this setting |

Configuring PKCE on the Keycloak side ensures authorization requests lacking this requirement are rejected; the web code will also actively request `S256`.

Redirect URI is the address that receives the login result. Web origin is the browser origin permitted to call Keycloak endpoints under CORS. The two settings are related but do not replace each other. Do not use `*` to mask configuration errors.

### 4.3. Client `orders-api`

Create the OpenID Connect client `orders-api`. For a client that only represents a resource in this lab, disable Standard flow, Implicit flow, and Direct access grants; do not enable service account. Client authentication is not used to verify JWTs in the sample API, and no secret needs to be passed to the web app.

Create two client roles inside `orders-api`:

```text
orders-read
orders-admin
```

Do not create them as realm roles in this lab. Defining client roles makes where permissions apply and where claims appear in the token explicit.

## 5. Creating Test Groups and Users

Create the following groups and assign client roles from `orders-api`:

| Group | Assigned Roles |
|---|---|
| `order-readers` | `orders-read` |
| `order-managers` | `orders-read`, `orders-admin` |

This lab assigns both roles directly to the managers group for easy observation. There is no need to create composite roles. If you choose to use composites, you must verify effective permissions and document inheritance relationships.

Create three local users:

| User | Group | Purpose |
|---|---|---|
| `alice` | `order-readers` | Can read but not administer |
| `bob` | Neither of the above groups | Authenticates successfully but has no API permissions |
| `carol` | `order-managers` | Can read and administer |

Set an individual password for each user via the Admin Console. In the lab, you may set non-temporary passwords to focus on the OIDC flow; when building real environments, apply your organization's credential provisioning and required action policies.

Do not assign Keycloak admin roles to these three users. `orders-admin` is a business permission of the API, not permission to enter the Admin Console.

## 6. Defining the Access Token Contract

The token must carry two independent pieces of information:

1. An audience proving the token is intended for `orders-api`.
2. Roles proving the user's permissions at that API.

### 6.1. Restricting the Web Client's Role Scope

In the dedicated client scope of `web-portal`, locate the role scope section and disable `Full Scope Allowed`. Add role scope mappings for the two client roles `orders-read` and `orders-admin` belonging to `orders-api`.

If using a shared client scope instead of the dedicated scope, you must attach that scope properly to `web-portal` and verify it is applied by default or requested correctly. This lab uses the dedicated scope to reduce the number of configurations to coordinate.

Role scope mappings do not grant roles to users. They restrict which roles are allowed to appear in a client's token. Actual permissions still originate from user or group mappings.

Conceptually:

```text
Roles included in the token
  = user's effective roles
    intersected with roles allowed by the client's effective scopes
```

Composite roles and other client scopes can expand the effective set, so you must inspect the full configuration. Disabling `Full Scope Allowed` while ignoring other scopes is not sufficient to prove the token contains only the two intended roles.

### 6.2. Ensuring the Client Role Mapper Is Active

Verify that `web-portal` has the realm's default `roles` client scope attached and that the client role mapper places the data into the access token. Under typical standard configuration, the claim should look like:

```json
{
  "resource_access": {
    "orders-api": {
      "roles": ["orders-read"]
    }
  }
}
```

You do not need to create a duplicate mapper if the standard mapper already emits the right claim. If the realm has been customized and lacks the standard mapper, configure an equivalent client role mapper and verify the actual claim path.

For `bob`, the absence of `resource_access.orders-api` is expected. The API must treat a missing claim as having no permissions, never synthesizing default privileges.

### 6.3. Adding an Explicit Audience for the API

In the dedicated scope of `web-portal`, create an Audience mapper:

| Property | Value |
|---|---|
| Name | `orders-api-audience` |
| Included Client Audience | `orders-api` |
| Add to access token | On |
| Add to ID token | Off |

If your version has additional options for other token types, enable only the type needed for this design. This lab does not use lightweight access tokens.

A static audience mapper ensures `bob`'s token also carries the API audience even without roles. This allows cleanly testing the case where a valid token results in `403`, rather than confusing it with an audience error.

Some configurations have a mapper that infers audience from roles. Do not rely on that inferred behavior in this lab; inspect the actual token and avoid treating audience as access permission. A token with `aud: orders-api` can still lack `orders-read`.

### 6.4. Expected Token Shape

This is an abbreviated illustrative payload, not a real token or signing input:

```json
{
  "iss": "http://127.0.0.1:8080/realms/web-api-lab",
  "aud": "orders-api",
  "sub": "identifier-of-alice",
  "azp": "web-portal",
  "iat": 1796031000,
  "exp": 1796031300,
  "resource_access": {
    "orders-api": {
      "roles": ["orders-read"]
    }
  }
}
```

`aud` can be a string or an array containing multiple audiences. The verification library must support both rather than performing manual string comparisons. `sub` is the user identifier; do not use a display name as a stable identity key.

You can use Keycloak's client scope evaluation feature to preview expected claims per user. A real token obtained after a fresh login remains the final proof for the path under test. Never paste real tokens into public JWT decoder websites.

## 7. Building the Token-Verifying API

Create the `api` directory, initialize the project, and install the packages:

```powershell
npm init -y
npm install express cors jose
```

Commit or preserve the generated lockfile. When reproducing the environment from a tested lockfile, use `npm ci`. The API uses Express for HTTP, `cors` for CORS, and `jose` to verify JWTs; do not write signature verification yourself.

Create `server.mjs`:

```javascript
import express from 'express';
import cors from 'cors';
import { createRemoteJWKSet, jwtVerify } from 'jose';

const ISSUER = 'http://127.0.0.1:8080/realms/web-api-lab';
const AUDIENCE = 'orders-api';
const WEB_CLIENT = 'web-portal';
const WEB_ORIGIN = 'http://127.0.0.1:3000';

// Endpoint is configured from the trusted realm, not taken from the incoming token.
const jwks = createRemoteJWKSet(
  new URL(`${ISSUER}/protocol/openid-connect/certs`)
);

const app = express();
app.disable('x-powered-by');
app.use(cors({
  origin: WEB_ORIGIN,
  methods: ['GET'],
  allowedHeaders: ['Authorization'],
  credentials: false
}));
app.use((req, res, next) => {
  res.set('Cache-Control', 'no-store');
  next();
});

async function authenticate(req, res, next) {
  const authorization = req.get('authorization') ?? '';
  const match = /^Bearer\s+(\S+)$/i.exec(authorization);

  if (!match) {
    res.set('WWW-Authenticate', 'Bearer realm="orders-api"');
    return res.status(401).json({ error: 'authentication_required' });
  }

  try {
    const { payload } = await jwtVerify(match[1], jwks, {
      issuer: ISSUER,
      audience: AUDIENCE,
      algorithms: ['RS256'],
      requiredClaims: ['sub', 'iat', 'exp'],
      clockTolerance: 5
    });

    // Lab-specific policy: only web-portal may call this API.
    // If adding another client, deliberately expand the allowlist.
    if (payload.azp !== WEB_CLIENT) {
      throw new Error('client_not_allowed');
    }

    const rawRoles = payload.resource_access?.[AUDIENCE]?.roles;
    const roles = Array.isArray(rawRoles)
      ? rawRoles.filter(role => typeof role === 'string')
      : [];

    req.identity = {
      subject: payload.sub,
      roles: new Set(roles)
    };
    return next();
  } catch {
    // Do not return the token or cryptographic error details to the caller.
    res.set('WWW-Authenticate', 'Bearer error="invalid_token"');
    return res.status(401).json({ error: 'invalid_token' });
  }
}

function requireRole(role) {
  return (req, res, next) => {
    if (!req.identity.roles.has(role)) {
      return res.status(403).json({ error: 'insufficient_permissions' });
    }
    return next();
  };
}

app.get('/orders', authenticate, requireRole('orders-read'), (req, res) => {
  res.json({
    subject: req.identity.subject,
    orders: [
      { id: 'ORD-001', status: 'ready' },
      { id: 'ORD-002', status: 'processing' }
    ]
  });
});

app.get('/admin/report', authenticate, requireRole('orders-admin'), (req, res) => {
  res.json({
    subject: req.identity.subject,
    report: { orderCount: 2 }
  });
});

app.listen(4000, '127.0.0.1', () => {
  console.log('Orders API: http://127.0.0.1:4000');
});
```

Start from the `api` directory:

```powershell
node server.mjs
```

Key points to observe in the code:

- Only `RS256` is allowed, matching the realm configuration; the algorithm is never selected based on token data.
- `issuer` and `audience` are checked during the verification step.
- `exp`, `iat`, and `sub` are required claims; the library handles expiration and `nbf` if present.
- `azp` is an additional check per the lab's contract, not a replacement for audience or signature verification.
- Roles are read from `resource_access.orders-api.roles`, never from a field sent by the browser.
- The JWKS comes from a fixed endpoint; the API does not fetch keys from arbitrary URLs embedded in the JWT.
- Access tokens and `Authorization` headers are never logged.

This is a minimal lab API. The error branch rejects uniformly with `401`, even if fetching JWKS fails. In a real system, distinguish token errors from infrastructure errors using redacted logs and metrics and choose appropriate operational responses, while always denying access when a token cannot be verified.

Order data in the example is synthetic shared data. When adding `/orders/:id`, checking `orders-read` alone is insufficient: you must also verify permission for the specific order or tenant.

## 8. Building the Web Application

Create the `web` directory, initialize it, and install the packages:

```powershell
npm init -y
npm install keycloak-js
npm install --save-dev vite
```

Create `index.html`:

```html
<!doctype html>
<html lang="en">
  <head>
    <meta charset="UTF-8" />
    <meta name="viewport" content="width=device-width, initial-scale=1.0" />
    <title>Keycloak Web and API Lab</title>
  </head>
  <body>
    <main>
      <h1>Orders</h1>
      <p id="identity">Initializing...</p>
      <button id="login" disabled>Log in</button>
      <button id="logout" disabled>Log out</button>
      <button id="orders" disabled>Read orders</button>
      <button id="report" disabled>View admin report</button>
      <pre id="result" aria-live="polite"></pre>
    </main>
    <script type="module" src="/main.js"></script>
  </body>
</html>
```

Create `main.js`:

```javascript
import Keycloak from 'keycloak-js';

const REDIRECT_URI = 'http://127.0.0.1:3000/';
const API_ORIGIN = 'http://127.0.0.1:4000';
const keycloak = new Keycloak({
  url: 'http://127.0.0.1:8080',
  realm: 'web-api-lab',
  clientId: 'web-portal'
});

const identity = document.querySelector('#identity');
const result = document.querySelector('#result');
const login = document.querySelector('#login');
const logout = document.querySelector('#logout');
const orders = document.querySelector('#orders');
const report = document.querySelector('#report');

function render() {
  const authenticated = Boolean(keycloak.authenticated);
  const name = keycloak.tokenParsed?.preferred_username ?? 'user';
  identity.textContent = authenticated
    ? `Signed in: ${name}`
    : 'Not signed in';
  login.disabled = authenticated;
  logout.disabled = !authenticated;
  orders.disabled = !authenticated;
  report.disabled = !authenticated;
}

async function callApi(path) {
  result.textContent = 'Calling API...';
  try {
    if (!keycloak.authenticated) {
      result.textContent = 'Please log in first.';
      return;
    }

    // Attempt refresh if token is about to expire; never handle password grant directly.
    await keycloak.updateToken(30);
    if (!keycloak.token) {
      throw new Error('missing_access_token');
    }

    const response = await fetch(`${API_ORIGIN}${path}`, {
      headers: { Authorization: `Bearer ${keycloak.token}` }
    });
    const body = await response.json();
    result.textContent = `HTTP ${response.status}\n${JSON.stringify(body, null, 2)}`;
  } catch {
    result.textContent = 'Could not complete request. Check session or connection.';
  } finally {
    render();
  }
}

login.addEventListener('click', () => {
  keycloak.login({ redirectUri: REDIRECT_URI }).catch(() => {
    result.textContent = 'Could not start login.';
  });
});
logout.addEventListener('click', () => {
  keycloak.logout({ redirectUri: REDIRECT_URI }).catch(() => {
    result.textContent = 'Could not complete logout.';
  });
});
orders.addEventListener('click', () => callApi('/orders'));
report.addEventListener('click', () => callApi('/admin/report'));

try {
  await keycloak.init({
    flow: 'standard',
    pkceMethod: 'S256',
    checkLoginIframe: false,
    redirectUri: REDIRECT_URI
  });
  render();
} catch {
  identity.textContent = 'Could not initialize login.';
}
```

Start from the `web` directory:

```powershell
npx vite --host 127.0.0.1 --port 3000 --strictPort
```

Open `http://127.0.0.1:3000/` exactly. The `--strictPort` flag prevents Vite from switching to another port and causing a redirect URI mismatch.

The application does not write tokens to `localStorage` or application-created cookies; tokens are held in memory by the adapter. However, running JavaScript code can still access the token, so this approach does not eliminate XSS risk. For applications requiring stronger isolation, a BFF architecture can hold tokens server-side and protect browser sessions differently.

`checkLoginIframe: false` keeps the lab from depending on cross-origin session-check iframes. It also means the app does not rely on that mechanism to immediately detect when the SSO session changes elsewhere. A failed refresh or a new authentication navigation will reflect session state per the corresponding flow.

The report button is intentionally not hidden for `alice` and `bob` so you can observe `403`. In a real product, you may adjust the UI based on permissions to help users, but the API must still enforce checks independently.

## 9. Running End-to-End Test Scenarios

### 9.1. Testing the API Unauthenticated

Call directly from the terminal:

```powershell
curl.exe -i http://127.0.0.1:4000/orders
```

The expected result is `401` with a `WWW-Authenticate` header and no order data. This proves the API does not depend on whether the UI is logged in.

### 9.2. Logging In Sequentially as the Three Users

For each user, log out before switching accounts. You may use independent private windows if needed to avoid SSO session confusion.

| Identity | `/orders` | `/admin/report` | Meaning |
|---|---:|---:|---|
| No token | 401 | 401 | Unauthenticated |
| `alice` | 200 | 403 | Has read permission, lacks admin permission |
| `bob` | 403 | 403 | Token valid for API, but no roles |
| `carol` | 200 | 200 | Has both business roles |

These are expected outcomes for you to compare against when running the lab, not a report that your environment has already been tested.

### 9.3. Observing the OIDC Flow in the Browser

In the browser's network tools, verify that the authorization request includes `response_type=code`, `code_challenge`, and `code_challenge_method=S256`. After authentication, the browser returns to the registered redirect URI and the adapter exchanges the code at the token endpoint.

Do not enable Implicit flow or Direct access grants to work around flow issues. If a PKCE error occurs, check the client configuration, adapter version, and consistent origin usage.

Do not publish raw HAR files: they may contain codes, tokens, cookies, or user information. If used as lab evidence, redact secrets beforehand.

### 9.4. Testing Unacceptable Tokens

Add the following test cases as your environment allows:

| Case | Expected Result |
|---|---|
| Bearer header containing a non-JWT string | 401 |
| Token modified by a single character | 401 |
| Expired access token, not replaced with a new token | 401 |
| Token issued from another realm | 401 |
| Validly signed token lacking the `orders-api` audience | 401 |
| `web-portal` ID token in this lab configuration | 401 because it is not intended for the API |

To test a wrong audience, you can create a separate test public client without the `orders-api` audience attached, then obtain a token via Authorization Code with PKCE. The lab API also checks `azp`, so a token from that client may be rejected by both client policy and audience checks; this is a combined check and does not isolate each condition individually. To test audience in isolation in a dedicated test suite, build a validly signed fixture and vary only that condition.

Do not disable signature verification or allow a self-crafted invalid token just to observe role checks. Do not enable password grant to obtain tokens for these test cases.

### 9.5. Changing Permissions and Issuing a New Token

Remove `alice` from `order-readers`, then log out and log back in before testing `/orders`. The expected result shifts to `403`. Then re-add the group and repeat with a fresh session; the result returns to `200`.

Already-issued JWTs may still carry old roles until expiration. Changing mappings does not mutate the contents of existing tokens. Whether the browser refreshes or re-authenticates to obtain a new token is distinct from editing roles in Keycloak.

## 10. Troubleshooting Common Errors

| Symptom | Primary Checks |
|---|---|
| Keycloak rejects redirect URI | Does the URL match scheme, host, port, and trailing `/` exactly; did Vite change ports? |
| Web opens but login fails PKCE | Standard flow, `S256` requirement, adapter, and page origin |
| API returns 401 for everyone | `iss`, `aud`, algorithm, system clock, and ability to fetch JWKS |
| Token has unexpected `aud` | Is the audience mapper in an effective scope and enabled for access tokens? |
| `alice` gets 403 at `/orders` | Group mapping, role scope mapping, roles mapper, and fresh token |
| `bob` can read orders | Extra roles from groups/composites/default roles, or API checks bypassed |
| Browser reports CORS | API and Keycloak configs are separate; check exact origins and preflight |
| Curl succeeds but browser fails | CORS policy or browser connectivity issue; insufficient to conclude token is invalid |
| Old token still works after logout | Local JWT verification model, token lifespan, and actual revocation mechanism |
| Changing only `localhost` causes issuer error | Web app and API are using different issuer names |

CORS is not an API authentication mechanism. Non-browser clients can still send requests directly, so the API must validate tokens and roles on every protected request.

An API using only JWKS and local verification does not query session state on each request. SSO logout does not guarantee that signed access tokens are immediately rejected prior to `exp`. If business requirements demand near-immediate revocation, you must design an appropriate status-check or session-control mechanism along with matching token lifespan policies.

## 11. Completion Criteria and Evidence

The lab is complete when you can demonstrate and verify the following outcomes:

- A dedicated application realm, without using `master` for business logins.
- A public client with no secret using only Authorization Code with PKCE.
- Exact restrictions on redirect URIs, post-logout redirect URIs, and web origins.
- Client roles properly scoped inside `orders-api`; groups distributing permissions to users.
- Access tokens containing the API audience and correct role claims; users cannot self-assert roles from the web side.
- The API verifies signature, issuer, audience, timestamps, and client policy before checking roles.
- The `401`, `403`, and `200` matrix behaves as expected.
- Tokens, passwords, and admin credentials are excluded from source code and shared evidence.

A concise evidence package may include the architecture diagram, versions and lockfiles, secret-redacted client configuration screenshots, per-row test matrix results, and an explanation of why `bob` receives `403`. If exporting the realm for reproducibility, review sensitive data and export scope before committing to a repository.

Once finished, stop the Node/Vite processes and tear down the lab environment:

```powershell
docker compose down
```

Stopping containers is not proof that every copy of passwords or tokens has been removed from history, logs, or local files. Handle remaining test data according to how you created and stored it.

Through this system, you have connected Keycloak identity configuration to actual resource protection behavior: the realm organizes the identity domain, clients define participating parties, the audience specifies where a token is used, and roles determine permitted actions at the API.