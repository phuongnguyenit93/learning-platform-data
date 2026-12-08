# CSRF on Cookie Authentication: When the Browser Automatically Sends Credentials

## 1. Why Is Cookie Authentication Vulnerable to CSRF?

Cookie authentication is a model in which the server issues a session cookie after a user logs in. On subsequent requests, the browser automatically attaches cookies that match the domain, path, scheme, and cookie policy. The application does not need JavaScript to read the cookie and manually add it to each request.

This convenience creates an important security property: **the browser can send authentication cookies to the application even when the request is initiated from another website**. If a user is logged into a bank at `https://bank.example` and then visits a malicious site, that site can try to make the browser send a request to the bank. If the endpoint performs an action based on the cookie without verifying the user's intent, an attacker can trigger unintended actions.

That is **Cross-Site Request Forgery (CSRF)**—forging requests across sites. The attacker typically does not need to read the bank's response; it is enough for the browser to send a request carrying credentials and for the server to execute the action.

In the browser security module, CSRF on cookie authentication must be understood alongside `SameSite`, origin vs. site, SOP, CORS, form submission, Fetch Metadata, cookie attributes, and backend authorization checks.

After this lesson, you will be able to:

- Describe the conditions that expose cookie authentication to CSRF risk.
- Distinguish CSRF from XSS, CORS, and authorization flaws.
- Choose appropriate mitigations: CSRF tokens, `SameSite`, `Origin`/`Referer` checks, and Fetch Metadata.
- Design secure form and API flows when the browser automatically sends cookies.
- Verify a CSRF request in a lab environment.

## 2. Attack Mechanism: The Browser Sends Cookies on Behalf of the Attacker

Suppose a user is logged into:

```text
https://bank.example
Cookie: session=opaque-session-id; Secure; HttpOnly; SameSite=None
```

The user opens another website controlled by an attacker. This page can construct a form targeting the bank:

```html
<form action="https://bank.example/transfer" method="POST">
  <input type="hidden" name="to" value="attacker-account">
  <input type="hidden" name="amount" value="500">
  <button type="submit">View document</button>
</form>
```

In a real attack, the form can be submitted automatically or disguised inside the UI. If the session cookie is sent according to browser policy and the server only checks the session cookie, the bank may interpret the request as initiated by the logged-in user.

Attack flow:

```text
User logs in to bank.example
          │
          ▼
Browser stores session cookie
          │
          ▼
User opens evil.example
          │
          │ Form POST to bank.example/transfer
          ▼
Browser sends request to bank.example
          │
          ├─ Session cookie attached if cookie policy allows
          │
          ▼
Server receives request with valid session
          │
          ├─ No CSRF validation
          ▼
Server executes unintended action
```

The attacker's page may not be able to read the response due to the Same-Origin Policy. That **does not prevent the server from executing the action**. CSRF is a problem of authenticating request intent, not merely reading responses.

## 3. Conditions for CSRF to Occur

A CSRF scenario typically involves the following conditions:

1. The user has an active, valid session with the target application.
2. The browser automatically sends credentials, usually a session cookie.
3. The attacker has a way to cause the browser to send a request to the target endpoint.
4. The endpoint changes state based on the credentials without additional verification of request intent or source.
5. The application lacks effective anti-CSRF controls or misconfigures them.

Not all endpoints carry the same risk. Read-only requests with no side effects are generally not typical CSRF targets; however, a `GET` endpoint with side effects is a dangerous design and can be triggered by links, images, iframes, or prefetching.

### 3.1 Why Do Session Cookies Not Prove Intent?

A cookie tells the server which session a request belongs to. It does not prove that the user intentionally clicked a button or consented to a specific action. When the browser automatically sends the cookie, the server only knows the session is valid—it does not know which page originated the request or whether the user intended it.

Therefore, for state-changing actions, the server needs an additional signal that an attacker's page cannot validly forge, such as a session-bound CSRF token combined with request source verification.

### 3.2 Actions That Typically Require Protection

- Money transfers, placing orders, payments, or refunds.
- Changing email addresses, passwords, phone numbers, or shipping addresses.
- Adding or deleting users and changing roles or permissions.
- Creating API keys, enabling integrations, or altering security settings.
- Logging out, linking accounts, or approving transactions.

Even lower-severity actions such as logout can be abused to disrupt workflows or break security flows.

## 4. How Does CSRF Differ from XSS, SOP, and CORS?

| Mechanism/Vulnerability | Core Issue | Example |
| --- | --- | --- |
| **CSRF** | Server receives a request with a valid cookie that did not originate from the user's legitimate intent. | Another site submits a money transfer form. |
| **XSS** | Attacker executes script inside the application's origin. | Malicious code runs in the bank page and calls APIs with that page's privileges. |
| **SOP** | Restricts scripts from reading data from documents of another origin. | Attacker page cannot read the bank's DOM. |
| **CORS** | Server declares which origins' JavaScript may read cross-origin responses. | API allows the primary frontend to read JSON. |
| **Authentication** | Identifies which user/session a request belongs to. | Session cookie identifies the logged-in account. |
| **Authorization** | Determines whether the user has permission to perform the action. | Only the account owner may modify account details. |

SOP and CORS do not automatically stop CSRF requests. A cross-origin HTML form can send certain requests without preflight. CORS mainly governs whether JavaScript can read the response; the server may have already processed the request.

XSS can bypass many CSRF defenses if an attacker executes script inside the legitimate origin and reads the CSRF token from the DOM. Thus, CSRF protection and XSS protection must be deployed in parallel.

## 5. Request-Sending Vectors That Can Be Abused

### 5.1 HTML Forms

Forms are a common vector because the browser can send requests without cross-origin JavaScript:

```html
<form action="https://app.example.com/settings/email" method="POST">
  <input type="hidden" name="email" value="attacker@example.net">
  <button type="submit">Continue</button>
</form>
```

If the application accepts requests relying solely on cookies, an attacker can exploit this behavior.

### 5.2 GET Requests and Embedded Resources

A malicious page can cause the browser to navigate to or load a resource from an endpoint:

```html
<img src="https://app.example.com/account/delete?id=42" alt="">
```

This is why **GET must be semantically safe**: never delete, update, or create transactions. State-changing actions must use an appropriate method and include CSRF protection. Merely switching `GET` to `POST` is insufficient if the server does not verify a token or request source.

### 5.3 Cross-Origin Fetch/XHR

JavaScript on another origin can attempt to send requests:

```javascript
fetch("https://app.example.com/api/email", {
  method: "POST",
  credentials: "include",
  headers: {
    "Content-Type": "application/x-www-form-urlencoded"
  },
  body: "email=attacker%40example.net"
});
```

This request may qualify as CORS-safelisted and require no preflight. Even though JavaScript cannot read the response, the request can still reach the server. CORS is not a standalone CSRF defense.

If the request uses custom headers or a JSON `Content-Type`, a preflight may occur. However, preflight should only be treated as part of CORS policy; the server must still protect endpoints using tokens or appropriate anti-CSRF mechanisms.

## 6. SameSite Cookies: First Line of Defense

The `SameSite` attribute controls whether the browser sends cookies in same-site and cross-site contexts. Three common values exist:

| Value | General Behavior | Use Case |
| --- | --- | --- |
| `Strict` | Cookie is only sent in matching same-site contexts. | Sensitive sessions or functions that do not need cookies immediately when arriving from external links. |
| `Lax` | Allows cookies in same-site contexts and certain safe top-level cross-site navigations, usually GET. | Practical default choice for many session cookies. |
| `None` | Allows sending in cross-site contexts if other conditions are met; requires `Secure` in modern browsers. | Specific cross-site embedded/SSO flows requiring cookies. |

Example:

```http
Set-Cookie: __Host-session=opaque-id; Path=/; Secure; HttpOnly; SameSite=Lax
```

With `SameSite=Lax`, a typical cross-site form `POST` does not send a `Lax` cookie; however, a top-level navigation using a safe method like `GET` can send it. Therefore, if a `GET` endpoint modifies state, `SameSite` will not rescue that flawed design.

### 6.1 SameSite Checks Site, Not Origin

`https://evil.example.com` and `https://app.example.com` may share the same site while having different origins. A compromised subdomain can still issue same-site requests to the application. Consequently, `SameSite` does not replace tokens or `Origin` checks.

### 6.2 SameSite=None Does Not Mean the Cookie Is Always Sent

`SameSite=None; Secure` allows a cookie to be considered in cross-site contexts, but browsers may still block or partition third-party cookies under privacy policies. Cookies must also match domain/path and the request's `credentials` mode.

### 6.3 Do Not Rely Entirely on Browser Defaults

Modern browsers generally default to `Lax` for cookies without an explicit `SameSite` attribute, though implementation differences and historical compatibility behaviors exist. Set attributes explicitly according to application flows rather than relying on defaults. Some browsers previously provided temporary exceptions for newly created cookies over a short window; do not rely on such exceptions in your design.

## 7. CSRF Tokens: Verifying Request Intent

A standard defense is a **CSRF token**—a secret, unpredictable value linked by the server to the user's session that the client must return when performing state-changing actions.

An attacker's page can trigger the browser to send cookies automatically, but cannot read the token from a cross-origin page due to SOP. If the server requires a valid token and the token is not leaked through another channel, forged requests will be rejected.

### 7.1 Synchronizer Token Pattern

The server generates a session-bound token and provides it to legitimate pages, for example via HTML:

```html
<form action="/profile/email" method="POST">
  <input type="hidden" name="_csrf" value="random-session-bound-token">
  <input type="email" name="email">
  <button type="submit">Update email</button>
</form>
```

Upon receiving the POST, the server:

1. Identifies the session from the cookie.
2. Looks up the expected CSRF token bound to that session.
3. Compares the token in the request with the stored token.
4. Proceeds only if the token is valid, unexpired, and belongs to the session.

Tokens should be generated using a cryptographic random source, be unguessable, and be bound to the session. The server can rotate tokens when creating a new session or after relevant security events. Never place tokens in URLs, as URLs can appear in browser history, logs, and `Referer` headers.

### 7.2 CSRF Tokens for SPAs/APIs

For SPAs, the server can provide the token via HTML bootstrap data or a same-origin endpoint. The client sends the token in a custom header:

```javascript
const csrfToken = readCsrfTokenFromTrustedBootstrap();

await fetch("/api/profile/email", {
  method: "POST",
  credentials: "same-origin",
  headers: {
    "Content-Type": "application/json",
    "X-CSRF-Token": csrfToken
  },
  body: JSON.stringify({ email: "new@example.com" })
});
```

The server must validate the `X-CSRF-Token` header and bind the token to the session. Plain HTML forms cannot set arbitrary custom headers; JavaScript from another origin will encounter CORS preflight and cannot read the same-origin token. However, CORS must be strictly configured and the endpoint must not accept an insecure fallback.

Do not read tokens from `HttpOnly` cookies (JavaScript cannot read them) or assume that an unusual header name alone is sufficient in every design. Tokens must be verified on the server.

### 7.3 Tokens Are Not Authorization

A CSRF token proves that the request carries a valid signal issued within the application's context. It does not prove the user has permission to transfer funds or modify another account. The server must still perform authorization checks on each action.

## 8. Double-Submit Cookie Pattern

Another approach is the **double-submit cookie**: the server sets a CSRF token in a cookie and the client sends that same value again in the request body or a custom header. The server compares both values.

Basic model:

```text
Cookie:
  csrf_token = random-token

Request:
  Cookie: csrf_token=random-token
  X-CSRF-Token: random-token

Server:
  compare cookie token and request token
```

Example:

```http
Set-Cookie: csrf_token=random-value; Path=/; Secure; SameSite=Lax
```

```javascript
fetch("/api/transfer", {
  method: "POST",
  credentials: "same-origin",
  headers: {
    "Content-Type": "application/json",
    "X-CSRF-Token": readCsrfToken()
  },
  body: JSON.stringify({ amount: 100 })
});
```

### 8.1 Do Not Use Naive Double-Submit When Cookie Injection Is Possible

If an attacker can set a cookie with the same name via a subdomain or another injection channel, they can supply a token that passes simple equality comparison. Thus, naive double-submit cookies are insufficient in all environments.

Use a **signed double-submit token** or a session-bound token: the server signs the token with a server-side secret, binds it to the session ID/nonce, and verifies both the signature and session binding. Never trust a cookie value merely because it matches a request header.

The CSRF cookie does not need to be `HttpOnly` if the frontend must read and resend it, though XSS and cookie injection risks must be considered. With synchronizer tokens, you can keep tokens out of cookies and deliver them via same-origin HTML/APIs.

## 9. Origin and Referer Checks

The server can verify the source of state-changing requests using the `Origin` header, or use `Referer` as a fallback signal when `Origin` is absent depending on context.

Policy example:

```text
Allowed origin:
  https://app.example.com

Unsafe request:
  if Origin exists:
      require exact origin match
  else if Referer exists:
      parse and require exact origin match
  else:
      reject or require another explicit CSRF proof
```

Comparison must match scheme, host, and port exactly. Do not use `includes("example.com")` or naive suffix checks. An origin like `https://app.example.com.attacker.test` is not an allowed origin.

### 9.1 Origin Is Not User Identity

The `Origin` header is a signal sent by the browser in appropriate contexts. It helps the server check whether a request originated from an expected origin, but does not replace authentication or authorization. Non-browser clients can set this header arbitrarily; therefore, the server must still verify the session/token and permissions.

### 9.2 Referer May Be Truncated or Absent

`Referrer-Policy` can strip information from `Referer`; some contexts may omit the header entirely. If using `Referer` as a fallback, parse the URL and compare the exact origin rather than substring matching. For sensitive requests lacking both `Origin` and `Referer`, enforce a fail-closed rule or require an explicit CSRF token.

## 10. Fetch Metadata: Sec-Fetch-Site and Related Headers

Modern browsers can send **Fetch Metadata request headers** describing the context of the request initiator. A useful header for CSRF is `Sec-Fetch-Site`:

| Value | General Meaning |
| --- | --- |
| `same-origin` | Request shares the same origin as the initiating document. |
| `same-site` | Different origin, same site. |
| `cross-site` | Initiated from a different site. |
| `none` | Request has no conventional initiating site, such as direct user-initiated navigations in certain contexts. |

The server can enforce a rule for state-changing endpoints:

```javascript
function rejectCrossSiteUnsafeRequest(req, res, next) {
  const safeMethods = new Set(["GET", "HEAD", "OPTIONS"]);
  const fetchSite = req.get("Sec-Fetch-Site");

  if (!safeMethods.has(req.method) && fetchSite === "cross-site") {
    return res.sendStatus(403);
  }

  next();
}
```

This is a simple example. Applications may need to permit valid cross-site flows such as login callbacks or payments. Define per-route exceptions and verify additional tokens or business state rather than creating broad API-wide exceptions.

### 10.1 Same-Site Is Not Always Trusted

`Sec-Fetch-Site: same-site` can originate from a different-origin subdomain. If a subdomain could be compromised or host untrusted content, do not automatically treat all same-site requests as safe. Combine exact `Origin` checks with CSRF tokens.

### 10.2 Not All Clients Send Fetch Metadata

Older clients, certain embedded environments, or non-browser tools may not send these headers. Do not treat the absence of `Sec-Fetch-Site` as proof that a request is legitimate. Use CSRF tokens and `Origin`/`Referer` checks as appropriate layers alongside a clear fallback policy.

## 11. CORS Is Not a CSRF Mitigation

A common misconception is that if an API has CORS disabled, other websites cannot send requests to it. That is false:

- HTML forms can submit certain cross-origin requests without a CORS preflight.
- Certain `GET` requests or safelisted requests can be sent before the browser checks the response.
- CORS primarily controls whether JavaScript can read the response.
- The server may execute the action before the browser decides not to expose the response to script.

Form-encoded request example:

```html
<form action="https://app.example.com/api/settings" method="POST">
  <input name="timezone" value="UTC">
  <button type="submit">Submit</button>
</form>
```

Even when the response lacks `Access-Control-Allow-Origin`, the request can still reach the server. Therefore, **never use "disabling CORS" as a CSRF solution**.

An API that accepts only JSON and custom headers may shrink the simple-form attack surface, but it does not replace token/Origin validation. Allowing CORS from an attacker's origin with credentials can increase data-reading or request-sending risks depending on configuration.

## 12. Secure Endpoint and Cookie Design

A practical defense model should combine multiple layers:

| Layer | Application | Purpose |
| --- | --- | --- |
| Cookie | Appropriate `Secure`, `HttpOnly`, `SameSite=Lax/Strict`; host-only where possible. | Reduces cookie exposure and transmission in unnecessary contexts. |
| CSRF token | Synchronizer token or signed/session-bound double-submit. | Verifies the request came from a valid application flow. |
| Origin/Referer | Exact origin comparison on unsafe requests. | Detects requests initiated from unauthorized sites. |
| Fetch Metadata | Block cross-site unsafe requests per route. | Adds signals about request initiation context. |
| HTTP semantics | `GET`/`HEAD` do not modify state. | Reduces state-changing requests triggerable via navigation/resources. |
| Authorization | Check permissions per resource/action. | Prevents legitimate users from performing unauthorized actions. |
| XSS prevention | Output encoding, safe DOM APIs, CSP, Trusted Types. | Prevents attackers from executing script inside a trusted origin and stealing tokens. |

### 12.1 Example Server Processing Flow

For an email-change endpoint:

```text
POST /account/email
   │
   ├─ Authenticate session cookie
   ├─ Check user permission to edit account
   ├─ Check Origin/Referer against allowlist
   ├─ Check Fetch Metadata if sent
   ├─ Verify session-bound CSRF token
   ├─ Validate email and business rules
   └─ Update data
```

Exact ordering may vary by framework, but the server must never execute side effects before completing required checks. For high-risk actions, consider re-authentication with password, MFA, or transaction confirmation.

## 13. Hands-On Exercise: Simulating and Blocking CSRF

Run this in two local applications you control:

- Target application: `http://localhost:3000`.
- Simulated attacker page: `http://localhost:4000`.

Use test accounts and dummy data. The goal is to observe the browser sending cookies and the server rejecting requests missing a token.

### 13.1 Create a Lab Endpoint Without CSRF Protection

In the target application, create a test state-changing form and a POST endpoint that checks only the session cookie. Log in with the lab account, then open the attacker page and submit the form to the target endpoint. Inspect Network to determine whether the cookie is sent based on `SameSite` and browser behavior.

Simulated form example:

```html
<form action="http://localhost:3000/lab/change-setting" method="POST">
  <input type="hidden" name="value" value="attacker-controlled">
  <button type="submit">Test sending request</button>
</form>
```

Because `localhost:3000` and `localhost:4000` are different origins yet usually same-site, cookie behavior may differ from real-world cross-site attacks. Record both origin and site; you may use two distinct lab hostnames to test cross-site behavior, provided appropriate loopback/HTTPS setup is configured.

### 13.2 Enable CSRF Tokens

The server generates a session-bound token and renders it into the form:

```html
<form action="/lab/change-setting" method="POST">
  <input type="hidden" name="_csrf" value="session-bound-random-token">
  <input type="hidden" name="value" value="new-value">
  <button type="submit">Update</button>
</form>
```

Upon receiving the request, the server requires `_csrf` to match the session's token. Resubmit the forged form from the attacker page without a valid token; the server must reject it and not update data.

### 13.3 Add Origin and Fetch Metadata Checks

For POSTs from the attacker page, verify:

- Is `Origin` equal to `http://localhost:3000`?
- Is `Sec-Fetch-Site` equal to `same-site` or `cross-site`?
- Does the server reject invalid requests before performing changes?

Do not rely solely on `same-site` to trust a request, because two localhost ports can be same-site while being different origins.

### 13.4 Experiment with SameSite Changes

Test the session cookie with `SameSite=Lax` and `SameSite=None; Secure` in an appropriate HTTPS environment. Observe cookie transmission in cross-site POST requests and top-level GET navigations. Results depend on browser, secure context, third-party cookie policies, and lab setup.

Never use `GET` to update state in any test variant. When finished, restore secure configurations and clear lab session data.

## 14. CSRF Implementation Checklist for Cookie Authentication

- [ ] Session cookie has `Secure`, `HttpOnly`, and appropriate `SameSite`.
- [ ] Host-only cookies are preferred if subdomain sharing is unnecessary.
- [ ] `GET`/`HEAD` do not create or modify state.
- [ ] All unsafe methods (`POST`/`PUT`/`PATCH`/`DELETE` and equivalent actions) are protected.
- [ ] CSRF tokens are unpredictable and session-bound or signed/session-bound.
- [ ] Tokens are verified server-side before any side effects.
- [ ] `Origin`/`Referer` are compared exactly, without substring matching.
- [ ] Fetch Metadata is used as an additional layer with clear fallbacks.
- [ ] CORS allowlists do not grant credentials to untrusted origins.
- [ ] Same-site subdomains and external callback flows have been evaluated.
- [ ] XSS is mitigated because XSS can steal tokens or act inside the legitimate origin.
- [ ] Sensitive actions enforce authorization and step-up confirmation when required.

## 15. Self-Check Questions

1. Why can a browser send a session cookie when a request is initiated from another site?
2. Does an attacker need to read the response to exploit CSRF?
3. Why do SOP and CORS not automatically stop HTML forms from sending requests?
4. Which request types does `SameSite=Lax` restrict, and why must `GET` still have no side effects?
5. Why can a same-site yet cross-origin subdomain still be a source of CSRF?
6. How does a synchronizer token differ from a double-submit cookie in storage and verification?
7. Why can a naive double-submit cookie suffer from cookie injection?
8. When should a server check `Origin`, `Referer`, and `Sec-Fetch-Site`?
9. Why do CSRF tokens not replace authorization?
10. How does XSS affect the effectiveness of CSRF tokens?

## 16. Summary

CSRF on cookie authentication occurs because browsers automatically send matching session cookies with requests, even when initiated from another site. An attacker can cause the browser to send forms, navigations, or cross-origin requests; the server may execute the action even though SOP/CORS prevents the attacker from reading the response.

Defense requires multiple layers: appropriate `Secure`/`HttpOnly`/`SameSite` cookies, session-bound CSRF tokens or signed double-submit, exact `Origin`/`Referer` checks, Fetch Metadata, safe `GET` semantics, and backend authorization. CORS is not CSRF protection; XSS can undermine token defenses and must be addressed alongside them. Test real requests in the browser and confirm that the server rejects forged requests before any side effect occurs.
