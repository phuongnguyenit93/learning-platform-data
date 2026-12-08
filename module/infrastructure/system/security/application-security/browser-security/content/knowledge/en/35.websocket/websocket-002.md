# Origin header: verifying the source initiating a WebSocket connection

WebSocket starts with an HTTP Upgrade handshake and then switches to a bidirectional communication channel. When JavaScript in a web page opens a WebSocket to a server, the browser sends the `Origin` header to tell the server the origin of the page that initiated the connection.

The server can use this header to decide which websites are allowed to open a connection. This is a critical control against Cross-Site WebSocket Hijacking (CSWSH): a malicious website can attempt to open a WebSocket to a service where the user is already logged in, causing the browser to send session cookies according to cookie rules. If the server accepts the connection without checking the source, the malicious website can operate on the authenticated connection.

`Origin` is not user authentication information and does not replace authorization. Browsers protect this header from ordinary JavaScript, but programs outside a browser can craft or spoof its value. The server must verify the origin against an allowlist, authenticate the session independently, and check permissions for every operation.

## Learning objectives

After this lesson, you will be able to:

- Explain the role of `Origin` in the WebSocket opening handshake.
- Identify the origin of the initiating page and distinguish it from the target WebSocket server.
- Read the serialized origin format consisting of scheme, hostname, and port.
- Distinguish `Origin` from `Host`, `Referer`, and the CORS mechanism.
- Understand why browser clients send `Origin` automatically and JavaScript cannot set this header itself.
- Recognize `Origin: null`, missing headers, and invalid values.
- Build an exact origin allowlist and reject unauthorized handshakes.
- Explain how Origin validation prevents Cross-Site WebSocket Hijacking.
- Distinguish browser clients from native/non-browser clients that can spoof Origin.
- Combine Origin validation with SameSite cookies, authentication, CSRF protection, and WSS.
- Inspect the header via DevTools, reverse proxies, and security tests.

## 1. Where does the Origin header appear in WebSocket?

WebSocket uses an HTTP request to open a connection. The client sends an Upgrade request; if the server accepts, the server returns `101 Switching Protocols` and both parties begin exchanging WebSocket frames.

Abbreviated handshake example:

~~~http
GET /realtime HTTP/1.1
Host: socket.example.test
Upgrade: websocket
Connection: Upgrade
Sec-WebSocket-Key: BASE64_RANDOM_16_BYTE_NONCE
Sec-WebSocket-Version: 13
Origin: https://app.example.test
Cookie: session=...
~~~

In the example:

- `Host` is the server receiving the connection: `socket.example.test`.
- `Origin` is the origin of the page that created the connection: `https://app.example.test`.
- `Cookie` may carry session cookies if cookie rules permit sending them.
- `Sec-WebSocket-Key` participates in WebSocket's handshake confirmation mechanism.
- `Upgrade` and `Connection` request switching the protocol from HTTP to WebSocket.

`Sec-WebSocket-Key` is not an access token, does not authenticate the user, and does not prove the Origin is allowed. It only participates in computing `Sec-WebSocket-Accept` so the client confirms the server understands the WebSocket handshake.

`Origin` is a request header in the opening handshake. It is not a response header and is not echoed back by the server to confirm the origin.

Per RFC 6455, browser clients must send `Origin` in the handshake. Non-browser clients may send this header if semantically appropriate, but can also craft its value. Servers should use this header only as a signal about browser context, never treating it as proof of the client's identity.

## 2. Origin is the initiating source, not the destination address

A page's origin is defined by three components:

~~~text
scheme + hostname + port
~~~

For example, the page:

~~~text
https://app.example.test:8443/orders
~~~

has the origin:

~~~text
https://app.example.test:8443
~~~

The path `/orders` is not part of the origin.

If that page opens a WebSocket to:

~~~text
wss://socket.example.test/realtime
~~~

the handshake may contain:

~~~http
Host: socket.example.test
Origin: https://app.example.test:8443
~~~

The Origin remains the origin of the application page. It does not change to `wss://socket.example.test` simply because the target URL uses WebSocket Secure.

### 2.1 Scheme, hostname, and port all matter

| Initiating page | Sent Origin | Relationship |
|---|---|---|
| `https://app.example.test` | `https://app.example.test` | Default HTTPS origin |
| `https://app.example.test:8443` | `https://app.example.test:8443` | Different port is a different origin |
| `http://app.example.test` | `http://app.example.test` | Different scheme from HTTPS |
| `https://admin.example.test` | `https://admin.example.test` | Different subdomain |
| `https://app.example.test:443` | Usually serialized as `https://app.example.test` | 443 is the default port for HTTPS |

Two pages are same-origin only when their corresponding scheme, hostname, and port match under origin rules. A different subdomain, different scheme, or different port creates a different origin.

### 2.2 Origin does not contain path, query, or fragment

The following URLs have the same origin:

~~~text
https://app.example.test/home
https://app.example.test/account?tab=profile
https://app.example.test/orders#recent
~~~

The header only carries:

~~~http
Origin: https://app.example.test
~~~

This allows the server to make decisions based on origin boundaries without receiving the full source page URL.

### 2.3 Serialization and default ports

Origin is serialized in ASCII format. Scheme and hostname are normalized according to URL/origin rules; default ports are typically omitted.

Examples:

| Logical origin | Common serialized origin |
|---|---|
| HTTPS on port 443 | `https://app.example.test` |
| HTTPS on port 8443 | `https://app.example.test:8443` |
| HTTP on port 80 | `http://app.example.test` |
| HTTP on port 8080 | `http://app.example.test:8080` |

Therefore, the allowlist should contain normalized origin strings without trailing slashes or paths. A correct example is `https://app.example.test`, not `https://app.example.test/`.

## 3. How does the browser create the Origin header?

When code in a page invokes the WebSocket API:

~~~js
const socket = new WebSocket("wss://socket.example.test/realtime");
~~~

the browser automatically builds the opening handshake and adds `Origin` based on the origin of the execution context calling the API.

JavaScript in the page cannot override this header by passing a headers object to the constructor. The WebSocket constructor accepts a URL and optional subprotocols; it does not provide an interface for setting arbitrary handshake request headers.

`Origin` is also a forbidden request header in web APIs. This mechanism prevents ordinary scripts from spoofing the origin of the running page.

### 3.1 Why can't Origin be set with JavaScript?

The following snippet is not a valid API:

~~~js
// The WebSocket constructor does not accept a headers option.
const socket = new WebSocket("wss://socket.example.test/realtime", {
  headers: {
    Origin: "https://trusted.example.test"
  }
});
~~~

The correct snippet to open a connection in a browser:

~~~js
const socket = new WebSocket(
  "wss://socket.example.test/realtime",
  ["chat.v1"]
);
~~~

The browser automatically adds the page's Origin. The second parameter is a list of subprotocols, not arbitrary headers.

### 3.2 Native clients differ from browser clients

A Node.js program, desktop application, testing tool, or non-browser WebSocket library can craft the header itself:

~~~http
Origin: https://trusted.example.test
~~~

It can also send a non-existent origin or spoof an allowlisted origin.

Therefore:

- Origin validation protects well against JavaScript running in a browser context.
- Origin does not prove the client is a real browser.
- Origin does not authenticate a user or service account.
- Native clients must still use appropriate authentication such as sessions, tokens, mTLS, or application credentials.

If a service supports both browser and native clients, define separate policies for each client type. Never skip authentication simply because a native client sends an apparently valid Origin.

## 4. Distinguishing Origin, Host, Referer, and CORS

These concepts often appear alongside the handshake but answer different questions.

| Component | What does it indicate? | Used as WebSocket Origin control? |
|---|---|---|
| `Host` | Authority of the server receiving the request | No; this is the connection destination |
| `Origin` | Origin that initiated the request | Yes; the server uses it to verify browser source |
| `Referer` | Source URL, may contain path and query | Should not be used instead of Origin |
| CORS | Permission to read responses of certain cross-origin requests in the browser | Does not replace WebSocket Origin validation |

### 4.1 Host identifies the target server

Example:

~~~http
Host: socket.example.test
Origin: https://app.example.test
~~~

The target server is `socket.example.test`, while the source page is `app.example.test`.

Do not compare Origin with Host as if they must be identical. WebSocket is frequently used to connect a frontend and a realtime server on two different hostnames.

### 4.2 Referer contains more information

`Referer` can contain the full URL of the source page, depending on Referrer-Policy and request context. It can be truncated or omitted.

`Origin` only contains scheme, hostname, and port, without path. Therefore, it is better suited for origin-based allowlist decisions.

Do not use the Referer string to replace Origin validation. Referer is not always present and can be restricted by privacy policies.

### 4.3 CORS is not the WebSocket authorization mechanism

WebSocket can open cross-origin connections. The opening handshake does not use the CORS preflight flow like certain Fetch/XHR requests.

The `Access-Control-Allow-Origin` header is not the mechanism that determines whether the server accepts a WebSocket handshake. The server must inspect `Origin` itself and reject unauthorized requests before returning `101 Switching Protocols`.

For example, adding:

~~~http
Access-Control-Allow-Origin: https://app.example.test
~~~

does not replace Origin validation logic in the Upgrade handler.

CORS and WebSocket Origin validation serve different purposes. Do not configure CORS and assume WebSocket is protected.

## 5. Origin: null and opaque origins

The header can carry the value:

~~~http
Origin: null
~~~

`null` is the serialization of an opaque origin or certain contexts where the browser does not expose a normal origin.

Some cases that can produce an opaque origin:

- An iframe with the `sandbox` attribute without `allow-same-origin`.
- A document created from a `data:` URL.
- Certain documents created without a browsing context.
- Special contexts where the browser needs to hide the true origin.

Example of a sandboxed iframe:

~~~html
<iframe
  sandbox="allow-scripts"
  src="https://untrusted.example.test/embed.html">
</iframe>
~~~

Scripts inside the iframe can run, but the document has an opaque origin. When it initiates eligible requests, Origin can be serialized as `null`.

### 5.1 Do not broadly allow null

Do not add `null` to the allowlist just to make an iframe or embedded tool work. Many unrelated contexts serialize to the exact same string `null`.

If a use case genuinely requires an opaque-origin client, design a dedicated authentication mechanism and restrict the connection's capabilities. Do not treat `Origin: null` as a trusted origin.

### 5.2 Distinguish null from a missing header

These two cases are different:

~~~http
Origin: null
~~~

and a request without an `Origin` header.

- `null` is an explicitly sent value.
- A missing header may indicate a native client, a hand-crafted tool, a proxy stripping headers, or a request not following a normal browser handshake.

For browser-only endpoints, reject both `null` values and missing headers, unless there is a specifically designed and reviewed product requirement.

## 6. Why must Origin be validated on the server?

Browsers allow pages to open WebSockets to another origin. Being able to initiate a connection does not mean the server should grant access to every page.

Suppose a user is logged into:

~~~text
https://bank.example.test
~~~

The browser holds the session cookie for this website. Then the user opens an untrusted page:

~~~text
https://attacker.example
~~~

The malicious page can run:

~~~js
const socket = new WebSocket(
  "wss://bank.example.test/realtime"
);
~~~

If the browser sends the session cookie to the WebSocket server and the server accepts the connection without checking the source, the connection can carry the logged-in user's identity.

This is the basis of Cross-Site WebSocket Hijacking.

## 7. Cross-Site WebSocket Hijacking (CSWSH)

CSWSH is a situation where a malicious website opens a WebSocket to an application where the victim is logged in. The browser may send session cookies per cookie rules; the server receives an authenticated connection without recognizing that the initiating JavaScript came from an untrusted origin.

Conceptual attack flow:

~~~text
User logs into app.example.test
             |
             v
Browser holds session cookie
             |
             v
User opens evil.example.test
             |
             v
Malicious JavaScript opens WebSocket
to wss://app.example.test/realtime
             |
             v
Browser creates handshake and sends Origin:
https://evil.example.test
             |
             v
Session cookie may be sent per cookie policy
             |
             v
Server does not check Origin
             |
             v
Connection accepted with victim's session
~~~

If the server accepts the connection, the malicious page can send and receive messages over the socket opened by its own script. Same-Origin Policy does not automatically block initiating cross-origin WebSockets; the server must decide which origins are permitted.

### 7.1 Origin validation blocks at handshake time

The server should validate Origin before completing the Upgrade:

- Origin is in the allowlist: proceed to authentication and authorization steps.
- Origin is not permitted: return HTTP 403 and close the connection.
- Origin is missing or invalid: reject per endpoint policy.
- Origin is null: reject unless there is an approved opaque-origin use case.

RFC 6455 recommends that servers intended only for expected websites must verify Origin and reject unaccepted origins with HTTP 403.

### 7.2 SameSite cookies are a supplementary defense

Cookies can be configured as:

~~~http
Set-Cookie: session=...; Path=/; Secure; HttpOnly; SameSite=Lax
~~~

Or use `SameSite=Strict` if compatible with the login and navigation flows.

SameSite helps restrict browsers from sending cookies in cross-site contexts. However, site and origin are different concepts. Two subdomains can be different origins while still belonging to the same site. Therefore, SameSite cookies do not replace an exact Origin allowlist.

With `SameSite=None` cookies, browsers can send cookies in cross-site contexts if other conditions allow. Do not rely on browser cookie defaults to protect WebSocket.

### 7.3 Origin does not replace authentication

An allowlisted Origin only indicates that the browser context is permitted to open a connection. The server must still authenticate the session or token.

After a successful handshake, the server still needs to:

- Verify the session remains valid.
- Identify the user and tenant.
- Check permissions for each message or action.
- Limit message sizes and sending rates.
- Close the connection upon logout or session expiration.

Never treat an open connection as proof that the user has permission to perform every action.

## 8. Building an Origin allowlist

The allowlist should contain the exact origins permitted to open a WebSocket.

Example:

~~~js
const allowedOrigins = new Set([
  "https://app.example.test",
  "https://admin.example.test",
  "https://app.example.test:8443"
]);

function isAllowedOrigin(origin) {
  return typeof origin === "string" &&
    allowedOrigins.has(origin);
}
~~~

Exact comparison prevents mistakes such as:

- Allowing all subdomains with overly broad wildcards.
- Checking hostnames by string suffix and accidentally allowing lookalike domains.
- Using substring containment and accepting spoofed hostnames.
- Accepting an origin merely because the path or query contains a trusted domain.
- Allowing all ports when only one port is managed.

### 8.1 Do not use arbitrary substrings or wildcards

Examples of dangerous checks:

~~~js
// Unsafe: substring containment can match spoofed hostnames.
if (origin.includes("example.test")) {
  allowConnection();
}

// Unsafe: suffix check can match evil-example.test.
if (origin.slice(-12) === "example.test") {
  allowConnection();
}
~~~

The proper approach is comparing against a configured set of origins:

~~~js
if (!allowedOrigins.has(origin)) {
  rejectHandshake();
}
~~~

Never build the allowlist from client-supplied data. Allowlist configuration must remain under server control.

### 8.2 Origins have no trailing slash or path

A standard origin contains no path:

~~~text
https://app.example.test
~~~

Do not configure:

~~~text
https://app.example.test/
https://app.example.test/dashboard
https://app.example.test?mode=web
~~~

Those strings are not standard serialized origins in the header.

### 8.3 Checking ports and environments

Local development might use:

~~~text
http://localhost:3000
http://localhost:5173
~~~

Two different ports are two different origins. Do not put the entire localhost port range into a production allowlist.

Separate development, staging, and production configurations. When deploying a frontend to a new domain, update the allowlist in a controlled manner and test that old origins have been removed.

## 9. Rejecting the handshake before Upgrade

Origin must be checked before the server returns `101 Switching Protocols`. While the handshake has not succeeded, the server can still return HTTP statuses like 403 or 401.

Example rejection response:

~~~http
HTTP/1.1 403 Forbidden
Connection: close
Content-Length: 0
~~~

Do not return `101` and then check Origin in the first message if the goal is to block CSWSH at handshake time. Once Upgrade succeeds, the protocol switches to WebSocket and HTTP 403 can no longer be used on that connection.

### 9.1 Node.js with the ws library

The example below illustrates checking Origin in the HTTP server Upgrade handler before calling `handleUpgrade()`. Session authentication is an application component you must implement.

~~~js
const { WebSocketServer } = require("ws");

const wss = new WebSocketServer({
  noServer: true
});

const allowedOrigins = new Set([
  "https://app.example.test",
  "https://admin.example.test"
]);

function getSingleOrigin(req) {
  const values = [];

  for (let i = 0; i < req.rawHeaders.length; i += 2) {
    if (req.rawHeaders[i].toLowerCase() === "origin") {
      values.push(req.rawHeaders[i + 1]);
    }
  }

  return values.length === 1 ? values[0] : null;
}

function rejectUpgrade(socket, status, reason) {
  if (socket.destroyed) return;

  socket.end(
    "HTTP/1.1 " + status + " " + reason +
    "\r\nConnection: close\r\n\r\n"
  );
}

server.on("upgrade", (req, socket, head) => {
  const origin = getSingleOrigin(req);

  if (!origin || !allowedOrigins.has(origin)) {
    rejectUpgrade(socket, 403, "Forbidden");
    return;
  }

  authenticateSession(req)
    .then(session => {
      if (socket.destroyed) return;

      if (!session) {
        rejectUpgrade(socket, 401, "Unauthorized");
        return;
      }

      wss.handleUpgrade(req, socket, head, ws => {
        wss.emit("connection", ws, req, session);
      });
    })
    .catch(() => {
      rejectUpgrade(socket, 500, "Internal Server Error");
    });
});
~~~

In the example:

- `getSingleOrigin()` requires exactly one Origin header.
- Missing, duplicate, or non-allowlisted headers are rejected.
- `authenticateSession()` authenticates the session independently of Origin.
- `handleUpgrade()` is called only after both Origin and session are accepted.
- `noServer: true` lets the application control the Upgrade step directly.

This is an integration skeleton. In production, you must handle authentication timeouts, sockets closing while waiting, safe logging, connection limits, and message authorization.

### 9.2 Authenticate before emitting data

Even after the handshake is accepted, the server should send private data only after authenticating and binding a user identity to the connection.

Do not send account data immediately upon socket open while waiting for the client to send a token. If using first-message authentication, the server must keep the connection in an unauthenticated state and accept only authentication messages during that phase.

### 9.3 Tokens and CSRF tokens

The WebSocket constructor in browsers does not allow JavaScript to arbitrarily add Authorization or CSRF headers. If the design requires an additional token, you must choose a mechanism compatible with the browser API and application protocol.

The first authentication message can be required to contain a short-lived token or nonce issued by the application over a trusted channel. The server must not send protected data or perform actions before the token is validated.

Do not put long-lived access tokens or refresh tokens in the WebSocket URL query string. URLs can appear in access logs, proxy logs, or monitoring tools.

## 10. Origin header is not anti-spoofing proof for all clients

A browser client cannot set Origin using ordinary JavaScript. However, a native client or HTTP tool can send any value.

For example, an out-of-browser program can send:

~~~http
Origin: https://app.example.test
~~~

even though it is not running inside that page.

Therefore:

- Use Origin to defend against cross-origin scripts in browsers.
- Use sessions/tokens/mTLS to authenticate clients.
- Never grant permissions merely because Origin is in the allowlist.
- If native clients are allowed to omit Origin, authenticate them through a separate flow.
- Never allow a missing Origin header to become a bypass around authentication.

If an endpoint is strictly for browsers, rejecting missing or null headers is a clear policy. If an endpoint serves both native clients and browsers, separate rules and authentication methods by client type.

## 11. WSS and Origin address two different risks

Production should use WebSocket Secure:

~~~js
const socket = new WebSocket(
  "wss://socket.example.test/realtime"
);
~~~

`wss://` protects the transport channel with TLS, guarding against eavesdropping and data tampering in transit.

Origin validation decides which pages are allowed to initiate connections per server policy.

| Control | What does it protect? |
|---|---|
| WSS/TLS | Confidentiality and integrity of data in transit |
| Origin allowlist | Prevents browser scripts from unauthorized websites from opening connections |
| Authentication | Identifies the user or client |
| Authorization | Determines what the user is permitted to do |
| SameSite cookies | Reduces cookie transmission in cross-site contexts |
| CSRF token | Verifies operations carry anti-CSRF proof per application design |

Using WSS does not automatically prevent CSWSH. An encrypted connection can still be initiated by a malicious website if the server accepts that Origin.

## 12. Reverse proxies and load balancers

WebSockets often traverse a reverse proxy, ingress, or load balancer before reaching the application.

Example:

~~~text
Browser
  |
  | Upgrade request + Origin
  v
Reverse proxy / ingress
  |
  | Forward Upgrade and request headers
  v
WebSocket application
  |
  | Origin validation + authentication
  v
101 Switching Protocols
~~~

Ensure the proxy:

- Forwards the `Origin` header intact.
- Does not replace Origin with the backend's hostname.
- Does not strip headers when forwarding Upgrade.
- Does not trust Origin values added by an uncontrolled proxy.
- Applies consistent policies if Origin is checked at both edge and application.
- Logs verification outcomes without storing cookies or tokens.

### 12.1 Forwarded and X-Forwarded-* do not replace Origin

`Host`, `Forwarded`, `X-Forwarded-Host`, and `X-Forwarded-Proto` describe the target request and the proxy traversal path.

They do not replace the Origin of the initiating page.

Do not construct Origin from `X-Forwarded-Host`. If a proxy needs this metadata, preserve the original Origin header and trust proxies only within configured infrastructure networks.

### 12.2 Avoid mismatched configs between edge and backend

If the edge allows origin A while the backend allows origin B, behavior becomes unpredictable. Define a single source of truth for allowlist configuration and ensure every validation layer uses the same list.

If TLS terminates at the proxy, the upstream leg may use internal HTTP, but public connections must still be WSS. The Origin header still reflects the source page, not the internal upstream scheme.

## 13. Logging and monitoring Origin validation

Record the necessary fields for investigation:

- Handshake timestamp.
- WebSocket endpoint.
- Received Origin, after removing unnecessary data.
- Allow/deny outcome.
- Rejection reason such as missing, null, duplicate, or not-allowlisted.
- Internal user/session identifier if authenticated.
- IP address per logging policy.
- Request ID to correlate logs between proxy and backend.

Do not log session cookies, bearer tokens, CSRF tokens, or private content.

If an Origin is unacceptable, reject before Upgrade and log an appropriate security event. Monitor the rate of unknown origins, requests lacking Origin, and anomalous handshake attempts.

## 14. Testing the Origin header

Testing should cover valid origins, unknown origins, null, missing headers, and non-browser clients.

### 14.1 Checking from browser DevTools

1. Open the application from an allowlisted origin.
2. Create a WebSocket using the browser API.
3. Open DevTools → Network → WS.
4. Select the handshake request.
5. Inspect Request Headers and find `Origin`.
6. Confirm the value is the current page's origin.
7. Verify the `101 Switching Protocols` response if the server accepts.

Retry from an unauthorized domain. The server must return 403 before the Upgrade succeeds.

### 14.2 Testing origins with different ports

Run a lab frontend on two ports:

~~~text
http://localhost:3000
http://localhost:5173
~~~

Register only one origin in the allowlist. Confirm the other port is rejected even though the hostname is identical.

This is an important test because hostname-only matching misses port differences.

### 14.3 Testing null origin

Create a sandboxed iframe without `allow-same-origin` and try opening a WebSocket from the iframe. Observe the `Origin: null` header if the browser and test context generate that value.

The server should not accept null unless a use case requires it.

### 14.4 Testing missing headers and spoofed clients

Use a native WebSocket client or testing tool capable of customizing the handshake:

- Send a request without Origin.
- Send an Origin not in the allowlist.
- Send a spoofed Origin that is in the allowlist.
- Send duplicate Origin headers if the tool supports it.

Results should prove two things:

- Browser-only endpoints reject missing, null, or unauthorized headers.
- A valid Origin spoofed by a native client still cannot bypass authentication.

### 14.5 Example handshake test with curl

You can use curl to send an HTTP Upgrade request with a custom Origin. Replace the placeholder with valid Base64 of 16 random bytes:

~~~bash
curl --http1.1 -i "https://socket.example.test/realtime" \
  -H "Connection: Upgrade" \
  -H "Upgrade: websocket" \
  -H "Sec-WebSocket-Version: 13" \
  -H "Sec-WebSocket-Key: BASE64_RANDOM_16_BYTE_NONCE" \
  -H "Origin: https://evil.example.test"
~~~

The expected result is HTTP 403 before the server returns `101 Switching Protocols`. If the server returns 101, re-check where Origin validation is executed.

Curl does not simulate browser header protections. It is useful for demonstrating that non-browser clients can set Origin themselves.

## 15. Common implementation mistakes

### 15.1 Accepting every Origin

Skipping Origin checks or allowing wildcards opens the door for any website to attempt connecting with the user's session.

Use a specific allowlist and deny by default.

### 15.2 Comparing hostnames while ignoring scheme and port

`http://app.example.test`, `https://app.example.test`, and `https://app.example.test:8443` are different origins.

Compare the entire serialized origin.

### 15.3 Using Referer instead of Origin

Referer can be truncated or absent. Use Origin as the source signal for the WebSocket handshake.

### 15.4 Using CORS headers instead of Origin validation

`Access-Control-Allow-Origin` is not the mechanism that authorizes WebSocket Upgrades. Validate Origin on the server before returning 101.

### 15.5 Accepting Origin: null

Null can originate from many different opaque origins. Do not place null into a general allowlist.

### 15.6 Trusting Origin from native clients

Native clients can spoof the header. Authenticate clients independently.

### 15.7 Skipping Origin check when the header is missing

If an endpoint is for browsers, a missing header is anomalous. Fail closed rather than allowing by default.

### 15.8 Checking Origin only after Upgrade

Once 101 has been returned, the HTTP handshake is complete. Reject with 403 before upgrading.

### 15.9 Assuming SameSite is enough protection

SameSite reduces cross-site cookie transmission but does not replace an Origin allowlist. Site and origin are two different concepts.

### 15.10 Assuming WSS prevents CSWSH

TLS protects the transport channel. It does not prove the initiating website is trusted.

### 15.11 Allowing connection before authenticating messages

Do not send protected data or perform actions before authentication and CSRF checks complete.

### 15.12 Proxy stripping or altering Origin

Check headers at both the edge and backend. Do not reconstruct Origin from X-Forwarded-Host.

## 16. Deployment workflow

Before putting a WebSocket endpoint into production:

1. List the frontend origins allowed to connect.
2. Normalize the scheme, hostname, and port of each origin.
3. Configure the allowlist on the server.
4. Validate Origin on every handshake before Upgrade.
5. Reject missing, null, duplicate, and disallowed origins per policy.
6. Authenticate the session or token independently of Origin.
7. Use WSS on public connections.
8. Configure cookies with Secure, HttpOnly, and appropriate SameSite.
9. Protect cookie-authenticated endpoints against CSRF.
10. Authenticate and authorize every message.
11. Close connections upon logout or session expiration.
12. Verify reverse proxies preserve Origin intact.
13. Test browser, native client, null origin, and different ports.
14. Monitor rejected handshakes and adjust the allowlist via a review process.

## 17. Lab exercises

Perform on a lab WebSocket server you control. Do not test by sending requests to third-party services.

### Exercise 1: Observe Origin in the handshake

Create a page at `https://app.example.test` and open a connection to `wss://socket.example.test/realtime`. Use DevTools to inspect Host and Origin. Explain why the two values differ.

### Exercise 2: Build an allowlist

Allow `https://app.example.test` and reject `https://evil.example.test`. Verify the server returns 101 for the valid origin and 403 for the invalid origin.

### Exercise 3: Test scheme and port

Test HTTP, HTTPS, and different port origins. Confirm the allowlist compares the full origin rather than only the hostname.

### Exercise 4: Test null Origin

Create a sandboxed iframe without allow-same-origin. Open a WebSocket and observe Origin. Confirm the server rejects null.

### Exercise 5: Simulate CSWSH

Create a lab page on an unauthorized origin and try opening a WebSocket to the lab server that holds a session cookie. Confirm Origin validation rejects before Upgrade.

### Exercise 6: Spoof Origin with a native client

Use a non-browser tool to send a valid Origin without providing a valid session. Confirm authentication still rejects the connection.

### Exercise 7: Test reverse proxy

Place the server behind a proxy. Send requests from allowed and disallowed frontends. Confirm Origin reaches the backend unchanged and allow/deny decisions remain consistent.

### Exercise 8: Test logout and session expiry

Open a WebSocket after logging in, then log out or expire the session. Confirm the server closes the connection and blocks further operations.

## 18. Origin header review checklist

- [ ] Understand Origin is the origin of the script context creating the connection.
- [ ] Distinguish Origin from the WebSocket server's Host.
- [ ] Do not use Referer or CORS to replace Origin validation.
- [ ] Use only WSS in production.
- [ ] Have an exact scheme, hostname, and port allowlist.
- [ ] Do not use substrings, suffixes, or broad wildcards.
- [ ] Do not add paths or trailing slashes to origin strings.
- [ ] Reject Origin null unless an approved use case exists.
- [ ] Reject missing or duplicate Origin on browser-only endpoints.
- [ ] Validate Origin before returning 101.
- [ ] Return 403 for unaccepted origins.
- [ ] Do not treat Origin as authentication.
- [ ] Authenticate sessions/tokens independently.
- [ ] Enforce message-level authorization checks.
- [ ] Session cookies have Secure, HttpOnly, and appropriate SameSite.
- [ ] CSRF protection is in place for cookie-authenticated flows.
- [ ] Do not store long-lived tokens in URL queries.
- [ ] Native clients have a dedicated authentication mechanism.
- [ ] Reverse proxies preserve Origin and do not build it from forwarded host.
- [ ] Have safe logging for rejected handshakes.
- [ ] Test valid, unknown, null, missing, different-port, and spoofed origins.
- [ ] Close connections upon logout or session expiration.

## 19. Self-check questions

**1. What does the Origin header in WebSocket indicate?**

It indicates the origin of the context that initiated the connection, typically the web page containing the JavaScript calling the WebSocket API.

**2. How does Origin differ from Host?**

Host identifies the server receiving the handshake; Origin identifies the source page that initiated the request.

**3. Does Origin contain a path or query?**

No. A serialized origin only contains scheme, hostname, and port when different from the default port.

**4. Does the browser send Origin automatically?**

Yes. Browser clients must send Origin in the WebSocket handshake per RFC 6455; ordinary JavaScript cannot set or override this header itself.

**5. Can a native client spoof Origin?**

Yes. Programs outside the browser can craft the header themselves, so Origin is not authentication.

**6. Does CORS protect the WebSocket handshake?**

Not via the standard CORS response/preflight mechanism. The server must inspect Origin itself before Upgrade.

**7. What does Origin: null mean?**

It is a serialized opaque origin or a special context without a scheme/host/port origin. Null should not be broadly permitted.

**8. How does CSWSH happen?**

A malicious website opens a WebSocket to a server where the user is logged in; if the browser sends cookies and the server does not check Origin, that website can operate on the authenticated connection.

**9. Does Origin validation replace authentication?**

No. It controls which browser sources are allowed to initiate connections; the server must still authenticate users and authorize each action.

**10. When Origin is not permitted, how should the server respond?**

Reject the handshake with HTTP 403 before returning 101 Switching Protocols.

## Key takeaways

The Origin header indicates the origin of the page that initiated the WebSocket, not the target server address. Browsers send this header automatically and ordinary JavaScript cannot spoof it, whereas native clients can set any value. Validate Origin with an exact allowlist before Upgrade, reject null or missing per policy, combine with independent authentication and authorization, use WSS, and protect sessions to prevent CSWSH.

## References

- [RFC 6455: The WebSocket Protocol, Sections 4.1, 4.2.2 and 10.1–10.2](https://www.rfc-editor.org/rfc/rfc6455.html)
- [RFC 6454: The Web Origin Concept](https://www.rfc-editor.org/rfc/rfc6454.html)
- [MDN: Origin header](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Origin)
- [MDN: Writing WebSocket servers](https://developer.mozilla.org/en-US/docs/Web/API/WebSockets_API/Writing_WebSocket_servers)
- [OWASP: WebSocket Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/WebSocket_Security_Cheat_Sheet.html)
