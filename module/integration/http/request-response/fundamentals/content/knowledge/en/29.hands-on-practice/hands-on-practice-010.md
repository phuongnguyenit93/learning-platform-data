# Observing Cookies, Login Sessions, and Cross-Origin Requests with Preflight

> **Hands-On Practice — HTTP Request–Response.** In this lesson, you run two HTTP servers on your machine, log in to receive a session cookie, inspect requests/responses in DevTools, and observe a JavaScript call passing through a CORS preflight. Through this, you distinguish **server-side login state**, **browser cookie-sending rules**, and **browser rules allowing JavaScript to read responses**.

## 1. Objectives and Deliverables

After this lesson, you will be able to:

1. Identify the URL, method, status code, headers, and body in a session-cookie login flow.
2. Distinguish `Set-Cookie` in the **response**, `Cookie` in the **request**, and the session record stored on the **server**.
3. Explain `HttpOnly`, `SameSite`, `Path`, `Max-Age`, the `credentials` option of `fetch`, and why two different origins are not necessarily two different sites.
4. Observe when a browser automatically sends an `OPTIONS` preflight before a `GET` request with a custom header.
5. Read `Origin`, `Access-Control-Request-Method`, `Access-Control-Request-Headers`, `Access-Control-Allow-Origin`, `Access-Control-Allow-Methods`, `Access-Control-Allow-Headers`, and `Access-Control-Allow-Credentials`.
6. Distinguish a `401 Unauthorized` error due to missing authentication from a CORS error preventing JavaScript from reading a response.
7. Identify risks when using cookies for authentication: HTTPS/Secure, CSRF, cookie scope, session lifetime, and CORS configuration.

**Deliverables:** a log table covering the `POST`, `GET`, and `OPTIONS` requests and their Network results; screenshots or notes showing cookie location in DevTools; and answers to the end-of-lesson scenarios. All login data in the lab is **simulated** and used strictly on loopback.

## 2. Model and HTTP Background Knowledge

### 2.1. Two Origins, One Site in the Lab

| Role | Root URL | Purpose |
| --- | --- | --- |
| Web page (frontend) | `http://127.0.0.1:8765` | Where JavaScript runs and initiates `fetch` |
| API (backend) | `http://127.0.0.1:8766` | Creates sessions, sets cookies, handles CORS and data API |

**Origin** consists of *scheme + host + port*. The two addresses above use different ports, so they are **cross-origin**: JavaScript on `:8765` calling API `:8766` is governed by CORS policy. However, both use `http` and the same host `127.0.0.1`, so they remain **same-site** under modern browsers' scheme-aware site definition.

This determines how to read the results:

- `SameSite=Lax` **does not block the cookie** in this lab because the request from the page to the API is same-site.
- `fetch` defaults to `credentials: "same-origin"`; because the API is a **different origin**, cookies are not sent by default, even though both sides are same-site.
- `credentials: "include"` allows the browser to consider sending/receiving cookies on cross-origin requests; it **does not bypass** `SameSite` rules, cookie security flags, or browser restrictions.
- Cookies are scoped by host and path, **not partitioned by port**. In the lab, `Path=/api` restricts the request path; do not treat `Path` as a security boundary between services on the same host.

> Use **exactly** `127.0.0.1` for both the page and the API. Switching one side to `localhost` changes the host/site and can prevent cookies from being sent under different rules, leading to wrong conclusions about CORS.

### 2.2. Path of a Session Cookie

Upon successful login, the server generates an unpredictable ID, stores a session record in memory, and sends a response with `Set-Cookie`:

```http
HTTP/1.1 200 OK
Content-Type: application/json; charset=utf-8
Set-Cookie: sid=<random-value>; Path=/api; HttpOnly; SameSite=Lax; Max-Age=600
Access-Control-Allow-Origin: http://127.0.0.1:8765
Access-Control-Allow-Credentials: true

{"login":"ok","user":"student"}
```

On the next policy-compliant request with `credentials: "include"`, the browser automatically attaches the header:

```http
GET /api/me HTTP/1.1
Host: 127.0.0.1:8766
Origin: http://127.0.0.1:8765
Cookie: sid=<random-value>
```

The backend looks up the ID in the session table and returns user info. **The cookie carries only a reference key**, not the entire login state. If the session record is deleted or lost (e.g., server restart), the old cookie can no longer authenticate.

| Attribute | Meaning in Lab | What Must Not Be Inferred |
| --- | --- | --- |
| `HttpOnly` | Page JavaScript cannot read the cookie via `document.cookie` | Does not stop the browser from auto-sending the cookie on valid requests |
| `SameSite=Lax` | Restricts certain cross-site contexts; does not block same-site cross-port | Does not replace full CSRF protection |
| `Path=/api` | Cookie is attached only to requests matching path `/api` | Does not isolate cookies by port |
| `Max-Age=600` | Cookie lives up to 600 seconds in the browser | Server can revoke the session before the cookie expires |
| No `Domain` | Creates a host-only cookie for `127.0.0.1` | Cookie does not attach to any alternate hostname |
| No `Secure` | Lets the lab run over HTTP loopback | Real applications need HTTPS and `Secure` for session cookies |

The `Set-Cookie` header is a **forbidden response-header name** for JavaScript: calling `response.headers.get("set-cookie")` will not expose the cookie value, even when the request allows credentials. Use DevTools **Network/Storage** to inspect it.

### 2.3. CORS and Preflight Solve a Different Problem from Sessions

CORS is a **browser** mechanism controlling whether JavaScript at origin A may read responses from origin B. CORS does not create login sessions or grant API authorization; the server must still authenticate and authorize each request.

A plain `GET` can go straight to the server, whereas a `GET` carrying a custom header `X-Lab-Trace` outside the CORS-safelisted request headers makes the browser send a **preflight `OPTIONS` first**:

```http
OPTIONS /api/data HTTP/1.1
Host: 127.0.0.1:8766
Origin: http://127.0.0.1:8765
Access-Control-Request-Method: GET
Access-Control-Request-Headers: x-lab-trace
```

If permitted, the API replies:

```http
HTTP/1.1 204 No Content
Access-Control-Allow-Origin: http://127.0.0.1:8765
Access-Control-Allow-Credentials: true
Access-Control-Allow-Methods: GET, OPTIONS
Access-Control-Allow-Headers: X-Lab-Trace
Access-Control-Max-Age: 30
Vary: Origin, Access-Control-Request-Method, Access-Control-Request-Headers
```

Only then does the browser send the actual `GET /api/data` with `X-Lab-Trace` and the appropriate cookie. **Preflight does not carry session cookies**, even when the actual request sets `credentials: "include"`. The server must not require a session cookie to answer preflight; authentication happens on the actual request.

```mermaid
sequenceDiagram
    participant P as Web page :8765
    participant A as API :8766
    P->>A: POST /api/login (credentials: include)
    A-->>P: 200 + Set-Cookie sid; HttpOnly
    Note over P: Browser stores cookie
    P->>A: OPTIONS /api/data (preflight; no Cookie)
    A-->>P: 204 + Access-Control-Allow-*
    P->>A: GET /api/data + Cookie sid + X-Lab-Trace
    A-->>P: 200 JSON + CORS headers
    Note over P: JS may read body if CORS succeeds
```

## 3. Building the Two-Server Node.js Lab

**Requirements:** A supported Node.js release (with `node:http`, `node:crypto`), a modern browser with Developer Tools; `curl` is only needed if testing HTTP from the terminal. The lab works offline with no npm packages. On Windows, `curl.exe` avoids the legacy Windows PowerShell `curl` alias.

Create a separate folder `cookie-preflight-lab`, then create `session-cors-lab.js` with **the entire** code below:

```javascript
const http = require("node:http");
const { randomBytes } = require("node:crypto");

const WEB_ORIGIN = "http://127.0.0.1:8765";
const API_ORIGIN = "http://127.0.0.1:8766";
const sessions = new Map();

const page = `<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <title>Cookie + CORS Preflight Lab</title>
  <style>
    body { font: 16px system-ui, sans-serif; max-width: 900px; margin: 32px auto; }
    button { margin: 4px; padding: 10px; cursor: pointer; }
    pre { background: #f3f4f6; padding: 16px; white-space: pre-wrap; }
  </style>
</head>
<body>
  <h1>Cookies, Sessions, and CORS Preflight</h1>
  <p>Open DevTools → Network, enable Preserve log, then click buttons in order.</p>
  <div>
    <button data-task="before">1. GET before login</button>
    <button data-task="login">2. POST login</button>
    <button data-task="without">3. GET without credentials</button>
    <button data-task="with">4. GET with credentials</button>
    <button data-task="preflight">5. GET with preflight</button>
    <button data-task="denySimple">6. Block CORS on GET</button>
    <button data-task="denyPreflight">7. Deny preflight</button>
    <button data-task="logout">8. POST logout</button>
    <button data-task="after">9. GET after logout</button>
  </div>
  <pre id="output">Click a button to see the status and body readable by JS.</pre>
  <script>
    const API = "http://127.0.0.1:8766";
    const tasks = {
      before: () => fetch(API + "/api/me", { credentials: "include" }),
      login: () => fetch(API + "/api/login", {
        method: "POST",
        credentials: "include",
        headers: { "Content-Type": "application/x-www-form-urlencoded" },
        body: new URLSearchParams({ user: "student", password: "lab-pass" })
      }),
      without: () => fetch(API + "/api/me"),
      with: () => fetch(API + "/api/me", { credentials: "include" }),
      preflight: () => fetch(API + "/api/data", {
        credentials: "include",
        headers: { "X-Lab-Trace": "request-001" }
      }),
      denySimple: () => fetch(API + "/api/me?cors=deny", {
        credentials: "include"
      }),
      denyPreflight: () => fetch(API + "/api/data?cors=deny", {
        credentials: "include",
        headers: { "X-Lab-Trace": "request-denied" }
      }),
      logout: () => fetch(API + "/api/logout", {
        method: "POST",
        credentials: "include"
      }),
      after: () => fetch(API + "/api/me", { credentials: "include" })
    };

    async function run(task) {
      const output = document.getElementById("output");
      try {
        const response = await tasks[task]();
        const body = await response.text();
        const result = task + ": HTTP " + response.status + "\\n" + body;
        output.textContent = result;
        console.log(result);
      } catch (error) {
        const result = task + ": JS cannot read response: " + error;
        output.textContent = result;
        console.error(result);
      }
    }

    document.querySelectorAll("button[data-task]").forEach((button) => {
      button.addEventListener("click", () => run(button.dataset.task));
    });
  </script>
</body>
</html>`;

http.createServer((req, res) => {
  if (req.method !== "GET" || req.url !== "/") {
    res.writeHead(404);
    res.end("Not found");
    return;
  }
  res.writeHead(200, {
    "Content-Type": "text/html; charset=utf-8",
    "Cache-Control": "no-store"
  });
  res.end(page);
}).listen(8765, "127.0.0.1", () => {
  console.log("Web:", WEB_ORIGIN);
});

http.createServer((req, res) => {
  const url = new URL(req.url, API_ORIGIN);
  const origin = req.headers.origin;
  const denyCors = url.searchParams.get("cors") === "deny";
  const allowedOrigin = origin === WEB_ORIGIN && !denyCors;

  const corsHeaders = {
    "Cache-Control": "no-store",
    Vary: "Origin"
  };
  if (allowedOrigin) {
    corsHeaders["Access-Control-Allow-Origin"] = WEB_ORIGIN;
    corsHeaders["Access-Control-Allow-Credentials"] = "true";
  }

  // Log only cookie presence/absence, never print secret values.
  console.log("[API]", req.method, req.url,
    "Origin:", origin || "-",
    "Cookie:", req.headers.cookie ? "present" : "absent");

  function send(status, data, extra = {}) {
    const body = Buffer.from(JSON.stringify(data), "utf8");
    res.writeHead(status, {
      ...corsHeaders,
      "Content-Type": "application/json; charset=utf-8",
      "Content-Length": body.length,
      ...extra
    });
    res.end(body);
  }

  // Automatic CORS preflight sent by browsers when using X-Lab-Trace.
  if (req.method === "OPTIONS") {
    const askedMethod = req.headers["access-control-request-method"];
    const askedHeaders = String(
      req.headers["access-control-request-headers"] || ""
    ).split(",").map((s) => s.trim().toLowerCase()).filter(Boolean);

    if (
      url.pathname === "/api/data" &&
      allowedOrigin &&
      askedMethod === "GET" &&
      askedHeaders.length === 1 &&
      askedHeaders[0] === "x-lab-trace"
    ) {
      res.writeHead(204, {
        ...corsHeaders,
        Vary: "Origin, Access-Control-Request-Method, Access-Control-Request-Headers",
        "Access-Control-Allow-Methods": "GET, OPTIONS",
        "Access-Control-Allow-Headers": "X-Lab-Trace",
        "Access-Control-Max-Age": "30"
      });
      res.end();
    } else {
      send(403, { error: "preflight_denied" });
    }
    return;
  }

  // Hardcoded password ONLY for the lab, never reuse in real apps.
  if (url.pathname === "/api/login" && req.method === "POST") {
    let body = "";
    req.setEncoding("utf8");
    req.on("data", (chunk) => { body += chunk; });
    req.on("end", () => {
      if (body.length > 2048) {
        send(413, { error: "request_too_large" });
        return;
      }
      const form = new URLSearchParams(body);
      if (form.get("user") !== "student" || form.get("password") !== "lab-pass") {
        send(401, { error: "bad_credentials" });
        return;
      }
      const id = randomBytes(16).toString("hex");
      sessions.set(id, { user: "student" });
      send(200, { login: "ok", user: "student" }, {
        "Set-Cookie":
          "sid=" + id + "; Path=/api; HttpOnly; SameSite=Lax; Max-Age=600"
      });
    });
    return;
  }

  const pairs = String(req.headers.cookie || "")
    .split(";").map((part) => part.trim());
  const sidPair = pairs.find((part) => part.startsWith("sid="));
  const sid = sidPair ? sidPair.slice(4) : null;
  const session = sid ? sessions.get(sid) : null;

  if (url.pathname === "/api/logout" && req.method === "POST") {
    if (sid) sessions.delete(sid);
    send(200, { logout: "ok" }, {
      "Set-Cookie": "sid=; Path=/api; HttpOnly; SameSite=Lax; Max-Age=0"
    });
    return;
  }

  if (url.pathname === "/api/me" && req.method === "GET") {
    if (!session) return send(401, { error: "not_authenticated" });
    return send(200, { user: session.user });
  }

  if (url.pathname === "/api/data" && req.method === "GET") {
    if (!session) return send(401, { error: "not_authenticated" });
    return send(200, {
      user: session.user,
      trace: req.headers["x-lab-trace"] || null,
      items: ["alpha", "beta"]
    });
  }

  send(404, { error: "not_found" });
}).listen(8766, "127.0.0.1", () => {
  console.log("API:", API_ORIGIN);
});
```

> This is an **observation model**, not a production authentication system: sessions live only in RAM; username/password are hardcoded; cookies omit `Secure` because the lab uses HTTP loopback; and there is no CSRF protection, brute-force protection, server-side session expiration management, resource limits, or production-grade error handling.

**Start the servers** in a terminal inside the lab folder:

```powershell
node session-cors-lab.js
```

Expect the terminal to print:

```text
Web: http://127.0.0.1:8765
API: http://127.0.0.1:8766
```

If either port is occupied by another application, update the port consistently in **both** the server creation calls and the URL strings in the code, then visit the new port. Do not mix `127.0.0.1` and `localhost` while running the cookie experiments.

## 4. Setting Up Observation in DevTools

Open `http://127.0.0.1:8765/` in your browser. Before clicking any buttons:

1. Open Developer Tools (usually `F12`) and go to the **Network** tab.
2. Enable **Preserve log** to keep requests across navigations and **Disable cache** if needed to observe fresh responses. When looking for `OPTIONS`, check the **All** filter; in some DevTools versions, enable **Show CORS preflight requests** so they appear clearly.
3. Click a request row to inspect **Headers** → Request URL, Request Method, Status Code, Request Headers, Response Headers; check the **Payload** tab for POST and **Response** for the JSON body.
4. Open **Application/Storage → Cookies → http://127.0.0.1:8766** or the corresponding host-grouped cookie section; inspect the `sid` row. How browsers group by host/origin may vary; verify name, Path, HttpOnly, SameSite, and expiration.
5. Simultaneously watch the **server terminal**: every API request logs method, path, Origin, and **Cookie: present/absent**, without printing the session ID.

**Resetting state:** if you ran tests earlier, click **8. POST logout**, reload, and start from button 1. If you just restarted Node, RAM sessions are empty even though the browser may still hold an old cookie; logging out clears that cookie.

## 5. Practice A — Creating a Session and Observing Set-Cookie / Cookie

### A1. GET Before Login

Click **1. GET before login**.

- Network shows `GET http://127.0.0.1:8766/api/me` with `Origin: http://127.0.0.1:8765`.
- Expected status: `401 Unauthorized`; JSON response `{"error":"not_authenticated"}`.
- No valid session exists, so the server logs `Cookie: absent` (if an old cookie lingers, it logs `present` yet still returns `401` because the RAM session is gone).
- The response still carries `Access-Control-Allow-Origin` and `Access-Control-Allow-Credentials`: JavaScript **can read the 401 error**, because this is an authentication failure rather than a CORS failure.

### A2. POST Login

Click **2. POST login**. This is a cross-origin request using `Content-Type: application/x-www-form-urlencoded`, one of the CORS-safelisted content types under appropriate conditions, so it normally **requires no preflight**.

Open the `POST /api/login` entry and record:

| Component | Expected Observed Value |
| --- | --- |
| Request method / body | `POST` / `user=student&password=lab-pass` |
| Request `Origin` | `http://127.0.0.1:8765` |
| Status | `200 OK` |
| Response `Content-Type` | `application/json; charset=utf-8` |
| Response `Set-Cookie` | `sid=<ID>; Path=/api; HttpOnly; SameSite=Lax; Max-Age=600` |
| Response CORS | `Access-Control-Allow-Origin: http://127.0.0.1:8765` and `Access-Control-Allow-Credentials: true` |
| JSON body | `{"login":"ok","user":"student"}` |

Inspect the `sid` cookie in Storage/Application. Do not copy or submit the actual session ID value in your report; record only **cookie present**, name `sid`, attributes, and expiration.

**Question A:** Why does `document.cookie` not show `sid`, even though the API still works? Because `HttpOnly` blocks JavaScript from reading the cookie while the browser still attaches `Cookie` to matching requests. Also, a response carrying `Set-Cookie` does not allow `fetch().headers` to read it.

### A3. Same Session, Changing fetch Credentials

Click **3. GET without credentials**, then **4. GET with credentials**.

- Button 3 calls `fetch(API + "/api/me")`. Default `credentials: "same-origin"` stops the browser from **sending cookies** to a different-port origin → expects `401`.
- Button 4 calls the same endpoint with `credentials: "include"` → `Cookie: sid=...` appears in the request, server finds the session → expects `200` and `{"user":"student"}`.

In Network, compare *Request Headers* across the two GETs. Browser JavaScript has no reliable way to set the `Cookie` header manually; it is a browser-controlled header. When authentication fails, also verify whether the server restarted, `sid` expired, and you visited the exact `127.0.0.1` host.

## 6. Practice B — Capturing the OPTIONS Preflight Request

Confirm you are logged in and button 4 returns `200`, then click **5. GET with preflight**.

The code executes:

```javascript
fetch("http://127.0.0.1:8766/api/data", {
  credentials: "include",
  headers: { "X-Lab-Trace": "request-001" }
});
```

**Expected observation:** Network shows two steps **in sequence**:

**Step 1 — OPTIONS preflight.**

```http
OPTIONS /api/data HTTP/1.1
Origin: http://127.0.0.1:8765
Access-Control-Request-Method: GET
Access-Control-Request-Headers: x-lab-trace
```

The `204 No Content` response carries `Access-Control-Allow-Origin` matching the page origin, `Access-Control-Allow-Methods: GET, OPTIONS`, `Access-Control-Allow-Headers: X-Lab-Trace`, `Access-Control-Allow-Credentials: true`, and `Access-Control-Max-Age: 30`. Status `204` means success with **no body**.

**Step 2 — Actual GET.**

```http
GET /api/data HTTP/1.1
Origin: http://127.0.0.1:8765
X-Lab-Trace: request-001
Cookie: sid=<random-value>
```

The API validates the session, returning `200 OK` and response:

```json
{"user":"student","trace":"request-001","items":["alpha","beta"]}
```

Comparison table:

| Property | OPTIONS Preflight | Actual GET |
| --- | --- | --- |
| Who initiates it? | Browser automatically | Requested by `fetch` call |
| Method | `OPTIONS` | `GET` |
| Has `Access-Control-Request-Method`? | Yes, value `GET` | No |
| Has `Access-Control-Request-Headers`? | Yes, value `x-lab-trace` | No |
| Has `X-Lab-Trace`? | No | Yes |
| Has `Cookie`? | **No** | Yes if cookie valid and `credentials: "include"` |
| Expected status | `204` | `200` |
| Response body | None | JSON data |

If OPTIONS does not appear on a second click, check the **preflight cache**: `Access-Control-Max-Age: 30` lets the browser remember permission briefly, subject to each browser's cap. To observe it again, wait for expiry, test an uncached endpoint/combination, or start a fresh test session. **Disable cache** in DevTools does not guarantee the preflight cache is cleared.

**Question B:** Why does OPTIONS omit the session cookie? Because preflight is a CORS permission check, not an application request. The browser intentionally omits credentials on preflight; the server evaluates policy from `Origin`, requested method, and requested headers, and authenticates the session on the actual GET.

## 7. Practice C — CORS Errors Differ from Login Errors

Buttons 6 and 7 intentionally append `?cors=deny` so the server **omits the required CORS response headers**. They exist solely for experimentation.

### C1. Simple GET Reaches the Server, Yet JavaScript Cannot Read It

While the session is still valid, click **6. Block CORS on GET**.

- The browser sends `GET /api/me?cors=deny` with `Origin` and valid cookie; the request **has no custom header so no preflight is sent**.
- The server still authenticates and generates an HTTP `200` response with a JSON body.
- However, the response lacks `Access-Control-Allow-Origin`. JavaScript sees the `fetch` call **rejected (typically `TypeError: Failed to fetch`)**; in Network you can still inspect the server status/response and CORS policy error.

This is crucial: **the server may have already processed the request and returned `200`, yet JavaScript is barred from accessing the content**. CORS is not a mechanism guaranteeing requests never reach the server. Do not assume `500` or a dropped connection when seeing `TypeError`.

### C2. Denied Preflight Prevents the Actual GET from Being Sent

Click **7. Deny preflight**.

- The browser intends to send `GET /api/data?cors=deny` with `X-Lab-Trace`.
- First, the browser sends `OPTIONS /api/data?cors=deny`. The server returns `403` without CORS headers allowing the origin.
- Preflight fails, so **the browser never sends the actual GET**. Button 7 displays a `fetch` error in JavaScript.

Check the terminal: `[API] OPTIONS /api/data?cors=deny ... Cookie: absent` appears, with **no** `GET /api/data?cors=deny` following (unless sent by another tool or flow).

> `403` on OPTIONS belongs to the lab's policy check; `401` on `/api/me` belongs to session authentication on the actual request. Both are server-side HTTP statuses, yet the browser reports a **CORS error** to JavaScript rather than exposing status/body on CORS-blocked branches.

### C3. Comparing All Three Failure Modes

| Scenario | Did HTTP Request Reach Server? | Server-Side Status | Can JavaScript Read Response? |
| --- | --- | --- | --- |
| Not logged in, valid CORS | `GET /api/me` | `401` | Yes; reads error JSON |
| Logged in, GET blocked by CORS | `GET /api/me?cors=deny` | `200` | No; `fetch` rejects |
| Preflight denied | Only `OPTIONS /api/data?cors=deny` | `403` on OPTIONS; **no GET** | No; `fetch` rejects |

## 8. Practice D — Logout and Session State

Click **8. POST logout**, then **9. GET after logout**.

- `POST /api/logout` sends the valid cookie and deletes the session from the server's `Map`.
- The response returns `Set-Cookie: sid=; Path=/api; HttpOnly; SameSite=Lax; Max-Age=0`, causing the browser to delete the scoped `sid` cookie.
- The subsequent `GET /api/me` returns `401` because the session was deleted.

You can also restart Node while logged in and click button 4: the cookie persists briefly in the browser, yet the server no longer has a session table → `401`. This proves **having a cookie ≠ having a valid login session**.

## 9. Testing Preflight Directly with an HTTP Client (Optional)

Open **another terminal** while Node keeps running. The command below sends an `OPTIONS` request shaped like a preflight so you can read the headers directly:

```powershell
curl.exe -i -X OPTIONS "http://127.0.0.1:8766/api/data" -H "Origin: http://127.0.0.1:8765" -H "Access-Control-Request-Method: GET" -H "Access-Control-Request-Headers: X-Lab-Trace"
```

Expect `204` with the same `Access-Control-Allow-*` headers as in Practice B. Try changing `Access-Control-Request-Headers` to `X-Not-Allowed` to see the fixture return `403`.

**Remember:** `curl.exe` does not enforce browser CORS policy. It can send cross-origin requests directly, read statuses/bodies even when `Access-Control-Allow-Origin` is missing, and **does not automatically perform browser preflight** before arbitrary requests. Therefore, use a browser to draw conclusions about JavaScript CORS behavior.

## 10. Connecting the HTTP Request–Response Layers

| Component | Trace in Lab | Meaning |
| --- | --- | --- |
| URL and origin | `127.0.0.1:8765` vs. `:8766` | Different port creates cross-origin |
| Method | `POST /api/login`, `OPTIONS /api/data`, `GET /api/data` | Different actions and preflight rules |
| Status | `200`, `204`, `401`, `403` | Distinguish request success, bodyless response, auth failure, and preflight failure |
| Request headers | `Origin`, `Cookie`, `X-Lab-Trace` | Source origin, login session, custom metadata |
| Response headers | `Set-Cookie`, `Access-Control-Allow-*`, `Vary` | Session storage and cross-origin JavaScript policy |
| Body | Login form; user/data JSON | Transferred payload distinct from headers |
| Cache | `Cache-Control: no-store`, `Access-Control-Max-Age: 30` | Prevents caching data responses; browser may still cache preflight results separately |
| Connection/version | HTTP/1.1 in illustrative messages | HTTP/2/3 change wire transport without changing cookie, CORS, or HTTP status semantics |

Additional distinctions to keep in mind:

- Request **`Content-Type`** can trigger preflight: `POST` with `application/json` is not CORS-safelisted; `application/x-www-form-urlencoded` in the lab usually avoids preflight. **Response** `Content-Type: application/json` does not trigger preflight.
- `Accept`, `Accept-Language`, and other content negotiation headers can cause one URL to serve different representations. When responses depend on `Origin`, use `Vary: Origin` if intermediate caches might store variants; the lab also sets `Cache-Control: no-store` for simplicity.
- `Access-Control-Allow-Headers` declares permitted request headers, unlike `Access-Control-Expose-Headers` which lets JavaScript read extra **response headers**. `Set-Cookie` remains unreadable by JavaScript either way.
- `Access-Control-Allow-Origin: *` is invalid when JavaScript needs to read responses for credentialed requests; with `credentials: "include"`, the server must return the **specific matching origin** and `Access-Control-Allow-Credentials: true`.
- `Origin` identifies the origin of the script issuing the request, unlike `Host` (the target address in HTTP/1.1). `Referer` is navigation metadata that may be truncated/omitted by privacy policies; do not use it in place of `Origin` for CORS checks.
- Preflight is not a comprehensive CSRF defense: some cross-site requests can still fire without preflight, and CORS primarily protects JavaScript's **ability to read responses**. State-changing APIs must defend against CSRF using proper cookie policies, tokens, or `Origin` checks plus server-side authorization.
- If redirects (`3xx`) occur, inspect the final request, target origin, and CORS response headers. Connection/TLS errors can reject `fetch` differently from CORS errors; cross-check Network, console, and server logs rather than guessing from a generic message.

## 11. Applied Questions and Answers

**1.** Page `http://127.0.0.1:8765` calls `http://127.0.0.1:8766/api/me`. Is this cross-site or cross-origin?

**Answer:** Cross-origin because of different ports; same-site because scheme and host match. Thus `SameSite=Lax` does not block cookies, yet `fetch` still needs `credentials: "include"` to send cookies to the other origin.

**2.** When `Set-Cookie` is visible in the login response, why does `response.headers.get("set-cookie")` fail to read it?

**Answer:** Browsers deliberately hide `Set-Cookie` from JavaScript. Inspect it in Network/Storage and let the browser manage cookies; `HttpOnly` adds another barrier blocking JS access via `document.cookie`.

**3.** When sending `GET /api/data` with `X-Lab-Trace`, must JavaScript explicitly call `OPTIONS` first?

**Answer:** No. The browser sends preflight automatically when conditions require it, based on method/headers/content type and preflight cache state. Application code calls `fetch` GET normally.

**4.** The browser sends `OPTIONS` without a `Cookie`. Should the backend return `401` for missing cookie?

**Answer:** Do not require session cookies on preflight. CORS preflight omits credentials; the backend checks origin, requested method, and requested headers, responds with policy, and authenticates the actual request.

**5.** The server logs `GET /api/me?cors=deny` and completes `200`, yet JavaScript receives `TypeError`. Is that a contradiction?

**Answer:** No. The network request was processed by the server, yet the response lacked CORS headers so the browser blocked JavaScript from reading the result. Distinguish response-reading restrictions from server status.

**6.** If `credentials: "include"` is enabled and the server returns `Access-Control-Allow-Origin: *` alongside `Access-Control-Allow-Credentials: true`, can JavaScript read the response?

**Answer:** No. Responses to credentialed requests must allow a specific origin, never the wildcard `*`.

**7.** After logging in, you restart Node while the browser still holds `sid`. Why does `GET /api/me` return `401`?

**Answer:** The session stored in the process's `Map` was lost. Holding an old cookie does not prove the server still has a matching session.

**8.** You change the frontend to `http://localhost:8765` while keeping the API at `http://127.0.0.1:8766`. Do all conclusions stay unchanged?

**Answer:** No. Host and site changed, affecting host-only cookies and `SameSite` differently; the fixture server also only allows origin `http://127.0.0.1:8765`. Re-evaluate both cookies and CORS for the actual origins/sites.

## 12. Experiment Log and Completion Criteria

After running the buttons in order, compare against this table. The `Cookie` column refers to the **request**, not the response's `Set-Cookie` header.

| Button | Observed Request | Cookie in Request | Server HTTP Status | JavaScript Outcome |
| --- | --- | --- | --- | --- |
| 1 | `GET /api/me` | Absent / invalid | `401` | Reads error JSON |
| 2 | `POST /api/login` | Possibly absent | `200`, response has `Set-Cookie` | Reads login JSON |
| 3 | `GET /api/me` without credentials | Absent | `401` | Reads error JSON |
| 4 | `GET /api/me` with credentials | Present | `200` | Reads user JSON |
| 5a | `OPTIONS /api/data` | **Absent** | `204` | Intermediate step |
| 5b | `GET /api/data` | Present | `200` | Reads data JSON |
| 6 | `GET /api/me?cors=deny` | Present | `200` | `fetch` rejected by CORS |
| 7 | `OPTIONS /api/data?cors=deny`, no follow-up GET | **Absent** | `403` on OPTIONS | `fetch` rejected by CORS |
| 8 | `POST /api/logout` | Present | `200` + expired cookie | Reads logout JSON |
| 9 | `GET /api/me` | Absent | `401` | Reads error JSON |

**Lab complete** when you (a) verify at least one `Set-Cookie` response / `Cookie` request pair, (b) prove buttons 3 and 4 differ because of `credentials`, (c) capture both `OPTIONS` preflight and actual `GET` on button 5, (d) distinguish the two CORS error modes on buttons 6 and 7, and (e) explain `401` after logout or lost server session.

**Cleanup:** click button 8 to clear the cookie, then press `Ctrl+C` in the terminal running Node. To wipe state before handing off a shared machine, confirm the `sid` cookie disappeared in DevTools. Never include real personal passwords, live session cookies, or session ID values in screenshots.
