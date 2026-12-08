# CSRF test

CSRF (Cross-Site Request Forgery) is an attack in which a browser is induced to send an authenticated request carrying a user's credentials to an application where they are logged in, without the user intending to perform that action. CSRF testing verifies that another website cannot abuse an active login session to modify data, execute transactions, or invoke sensitive actions on the user's behalf.

CSRF testing must evaluate both the browser and the server. The browser decides which cookies are sent depending on navigation, form, or `fetch()` context. The server must verify that the request originated from a legitimate flow and carries valid anti-CSRF proof. An error message or a single `403` response alone is not sufficient proof that the system is safe; you must confirm that business state actually did not change.

The examples in this lesson use two test websites under your control, synthetic accounts, and non-sensitive data. Perform testing only on applications you are authorized to assess.

## Objectives

After this lesson, you can:

- Identify endpoints vulnerable to CSRF and understand the conditions required for a successful attack.
- Set up cross-site and same-site test environments to observe browser cookie behavior.
- Test CSRF tokens, `Origin`, `Referer`, Fetch Metadata, and `SameSite` attributes.
- Distinguish CSRF from CORS, XSS, and authentication flaws.
- Write positive and negative test cases for forms, APIs, uploads, and side-effecting operations.
- Evaluate results based on server-side data state and logs.

## How does CSRF work?

Browsers normally automatically attach cookies matching the domain, path, security attributes, and request context. If a user is logged in to `app.example.test`, another page may attempt to cause the browser to send a request to that application. If the endpoint checks only the session cookie without verifying the request is legitimate, the server may mistake the forged request for the user's own action.

A typical scenario:

1. The user logs in to a test banking application. The browser stores the session cookie.
2. The user opens a page controlled by an attacker in the same browser.
3. That page constructs a form sending a request to a money-transfer or account-modification endpoint.
4. If the session cookie is sent and the server lacks anti-CSRF controls, the action can be executed with the user's privileges.

```mermaid
sequenceDiagram
    participant U as User
    participant B as Browser
    participant A as Other page
    participant S as Target application
    U->>B: Log in to target application
    B->>S: Login request
    S-->>B: Set-Cookie session
    U->>B: Open other page
    A->>B: Create form sending request to target application
    B->>S: Forged request (cookie may be sent)
    S->>S: Verify session and anti-CSRF controls
    alt Lacking appropriate controls
        S-->>B: Execute unintended change
    else Invalid token or origin
        S-->>B: Reject request
    end
```

CSRF typically requires several conditions: the user has an active authenticated session; the browser automatically attaches credentials to the request; the application has a state-changing action; and the server does not adequately verify the request's origin or anti-CSRF proof. Cookies are not the only authentication mechanism that can be abused, though session cookies are the most common case.

Operations to examine include changing email or password, modifying shipping addresses, adding payment recipients, changing permissions, creating or canceling transactions, updating security settings, and logging out. Also inspect auxiliary endpoints, legacy APIs, uploads, and routes supporting method overrides.

## Distinguishing CSRF from CORS and XSS

These three concepts relate to browser boundaries yet address different problems:

| Mechanism | Primary question | What to verify |
|---|---|---|
| CSRF | Can another website cause the browser to submit an authenticated action? | Cookies, tokens, origin, and endpoint side effects |
| CORS | Can JavaScript from another origin read the response? | Preflight, `Access-Control-Allow-Origin`, credentials, and origin allowlist |
| XSS | Can untrusted code run inside the application's origin? | Output context, DOM sinks, CSP, and Trusted Types |

CORS is not a general anti-CSRF mechanism. CORS mainly decides whether cross-origin JavaScript may read responses. An HTML form can still send certain cross-origin requests without needing to read the response. Therefore, the browser blocking the attacking page from reading the response does not mean the request never reached the server or did not alter state.

XSS can undermine many anti-CSRF controls because scripts running inside the trusted origin can read tokens provided by the page and send valid requests. Accordingly, CSRF tests should document assumptions regarding XSS and separately test anti-XSS defenses.

## Preparing the test environment

### Using two controlled test websites

Create two test hosts pointing to localhost or a test environment:

- `https://app.test`: target application with login and state-changing endpoints.
- `https://attacker.test`: page simulating an untrusted request source.

Internal test domain names and matching DNS/hosts configurations can be used. The two hosts must be different sites to test true cross-site behavior. Two different ports on the same hostname usually create only two different origins while remaining same-site; testing solely with two ports can miss `SameSite` behavior.

You should also add a same-site yet cross-origin host, such as `https://evil.app.test`, if the application uses multiple subdomains. This helps test whether a less-trusted subdomain can send requests to the main application. `SameSite` relies on the concept of site, which is not identical to origin; a cross-origin subdomain can still be same-site.

Set up a synthetic account with minimal privileges and easily recognizable data, such as email `before@example.test`. Create a test endpoint changing the email to another value. Record the initial value to compare after each test run.

If cookies have the `Secure` attribute, use HTTPS in the test environment. Never weaken production cookie settings just for testing. Use a separate browser profile or clear sessions afterward to avoid confusion over login state.

### Mapping the surface to test

List requests that can change state along with the credentials used:

| Category | Examples | Question to ask |
|---|---|---|
| HTML forms | Change email, address, account preferences | Does the endpoint accept cross-site forms? |
| APIs | `POST`, `PUT`, `PATCH`, `DELETE` | Does it require an anti-CSRF token or header? |
| Uploads | Upload avatar or attachment | Are multipart requests protected like other requests? |
| Method override | `_method=DELETE` or override headers | Does middleware check CSRF after resolving the effective method? |
| Actions via GET | Activation links, logout, state changes | Does GET produce side effects? |
| Login | Binding a session to an account chosen by someone else | Are login CSRF and session binding controlled? |

Inspect requests in DevTools Network during legitimate application actions. Record URL, method, content type, cookies, headers, tokens, status, and data changes. Never copy real cookies or tokens into documentation, tickets, or shared logs.

## Defense layers to test

### CSRF tokens

A CSRF token is an unpredictable value bound by the server to a valid session or context. The client submits the token back in a form field or custom header; the server verifies the token before executing the action.

With the synchronizer token pattern, the server stores the token in the session and renders it into protected pages or responses. For forms, the token may reside in a hidden field; for APIs, the frontend may send it in a header such as `X-CSRF-Token`. Tokens must be bound to the proper session, unpredictable, and compared safely.

Minimum tests should verify:

- Valid requests with the right token are accepted.
- Missing tokens are rejected.
- Incorrect or tampered tokens are rejected.
- Session A's token cannot be used in Session B.
- Tokens expire according to session or token lifecycle policy.
- Tokens do not appear in URLs, logs, error messages, or analytics data.

Do not assume simply having a field named `csrf` provides protection. The server must actually verify the value and bind it to the right session. A static, predictable, or globally shared token fails this purpose.

### Double-submit cookie

In the double-submit pattern, the client sends a value in a cookie while also submitting the matching value in the request body or a header. The server compares the two values. Naive implementations can be attacked if an attacker can plant or overwrite a cookie with the same name; robust implementations require tokens signed or cryptographically bound to the session alongside proper cookie domain controls.

When testing, confirm the cookie and submitted value match, mismatched values are rejected, and tokens cannot be transplanted from another session. Check domain, path, and the possibility of cookie overwriting from subdomains. Never conclude double-submit is secure merely because the server compares two matching strings.

### Origin and Referer validation

For state-changing requests, the server can inspect `Origin` and/or `Referer` headers to confirm the request source. Compare the structured origin consisting of scheme, hostname, and port against a list of trusted origins.

Checks to include:

- Exact valid origins are accepted.
- Origins from other sites are rejected.
- `null` origin is handled per explicit policy; never trusted automatically.
- Missing `Origin` is handled per fallback policy, such as checking `Referer` where possible.
- `Referer` is parsed into an origin and matched exactly; do not use substring checks such as `endsWith("example.test")`.
- Proxy and public origin configurations come from trusted sources; do not build allowlists directly from the client-controlled `Host` header.

Some contexts may omit `Origin` or `Referer`, so fallback behavior must be clearly defined. For sensitive cookie-authenticated endpoints, rejecting requests whose source cannot be verified may be appropriate, provided legitimate flow compatibility is tested.

### SameSite cookies

The `SameSite` attribute restricts when browsers send cookies on cross-site requests:

| Value | General behavior | What to test |
|---|---|---|
| `Strict` | Restricts sending cookies in cross-site contexts | Does navigating from another site unexpectedly drop login state? |
| `Lax` | Allows cookies on certain safe top-level navigations, usually GET; restricts many other cross-site requests | Is the cookie withheld on cross-site form POSTs? Does GET change state? |
| `None` | Allows sending in cross-site contexts when other conditions and browser policies permit; requires `Secure` | Is cross-site usage truly needed and does the endpoint have token/origin validation? |

`SameSite` is a useful defense layer, yet it does not replace CSRF tokens or origin checks for sensitive actions. Same-site subdomains may still send cookies in some contexts; if a subdomain is compromised, relying solely on `SameSite` may be insufficient. Browsers or privacy policies may also block third-party cookies even with `SameSite=None; Secure`; therefore, observe cookies actually being sent in the test environment. Session cookies should be configured at minimum with `Secure`, `HttpOnly`, and an appropriate `SameSite`. `HttpOnly` prevents JavaScript from reading cookies, not the browser from automatically sending them on requests.

### Fetch Metadata

Supporting browsers can send Fetch Metadata headers such as `Sec-Fetch-Site`, `Sec-Fetch-Mode`, and `Sec-Fetch-Dest`. Servers can use them as an extra signal to reject `cross-site` requests to state-changing endpoints.

`Sec-Fetch-Site` values typically include `same-origin`, `same-site`, `cross-site`, or `none`. Test every case, especially `same-site`: an untrusted subdomain may be same-site with the application. Fetch Metadata is a supplemental defense; define fallback behavior for clients that omit these headers, and do not treat headers spoofed by non-browser clients as authentication proof.

## Running CSRF tests in the browser

### Step 1: Confirm the legitimate action

Log in to the test account on `app.test`, change the email through the official UI, and confirm the new value is saved. In Network, record the valid request: method, endpoint, content type, tokens/headers, and response. Restore the initial data before running negative cases.

This is the positive test case. If the legitimate request fails, fix the fixture or understand the application contract before drawing CSRF conclusions.

### Step 2: Create a cross-site form locally

On `attacker.test`, create a test page submitting a form to `app.test`'s state-changing endpoint. The example below uses only lab hostnames and synthetic data:

```html
<!doctype html>
<html lang="vi">
  <meta charset="utf-8">
  <title>CSRF test page</title>
  <body>
    <p>Page simulating a cross-site request in a test environment.</p>
    <form action="https://app.test/account/email" method="POST">
      <input type="hidden" name="email" value="after-csrf@example.test">
      <button type="submit">Send test request</button>
    </form>
  </body>
</html>
```

Log in on `app.test` first, then open the lab page on `attacker.test` and submit the form. Watch Network to see whether the cookie is sent, what status the server returns, and whether the data changes. If the app uses tokens, the form intentionally omits the token to verify whether the server rejects tokenless requests.

If the response is blocked by browser policy, still inspect server logs and data state. Never treat the attacking page's inability to read the response as sole proof the request was blocked.

### Step 3: Test tokens and request sources

Re-run the form with variants in the test environment:

1. No token.
2. Invalid random token.
3. Token taken from another session.
4. Valid token yet `Origin` outside allowlist.
5. Valid token and valid `Origin`, sent from the official UI.

Missing tokens, invalid tokens, and tokens from another session must be rejected if the app uses tokens. Requests with a valid token yet untrusted `Origin` must be rejected if the app applies origin validation. Cases with valid token and origin must succeed. If the app uses only one of these mechanisms, design test cases per actual policy and note the missing defense layer in the results. Do not send real tokens in URLs or include tokens in shared screenshots.

### Step 4: Inspect cookies in DevTools

Open **Application/Storage → Cookies** to view session cookie attributes: `Domain`, `Path`, `Secure`, `HttpOnly`, `SameSite`, expiration, and host scope. In **Network**, select a request and see which cookies were actually sent; a cookie appearing in storage does not mean it is sent in every context.

Repeat tests with `Strict`, `Lax`, and `None` configurations in the lab environment. Record differences between cross-site form POSTs, top-level GET navigations, and same-site requests from subdomains. Never modify production cookies to create these variants.

### Step 5: Test alternative request paths

Beyond form POSTs, test other paths capable of modifying state:

- `application/x-www-form-urlencoded` and `multipart/form-data` forms.
- API endpoints using `PUT`, `PATCH`, or `DELETE`.
- Requests with `Content-Type: text/plain` if the server uses custom parsers.
- Method override headers or `_method` parameters.
- Endpoints for uploads, email changes, password changes, adding addresses, or account actions.
- GET links, redirects, and logout routes.

A state-changing endpoint accepting GET is a design flaw requiring remediation. Data-modifying operations must use appropriate methods and remain protected by anti-CSRF controls. Do not test only the main route; test any aliases or legacy APIs leading to the same action.

## Testing APIs and the role of CORS

APIs may require custom headers such as `X-CSRF-Token`. A cross-origin request using a custom header typically requires a CORS preflight before the browser sends the main request. This is a useful layer when the server accepts only requests containing that header and configures CORS strictly.

However, do not treat preflight as the sole defense. Endpoints may still accept simple forms, alternative content types, or legacy routes. Check:

- The CORS allowlist includes only necessary origins, matching scheme, host, and port exactly.
- `Origin` is not arbitrarily reflected into `Access-Control-Allow-Origin`.
- If credentials are used, responses specify an exact origin and `Access-Control-Allow-Credentials: true`; wildcard `*` cannot be used for credentialed responses.
- Preflight permits only required methods and headers.
- Endpoints still validate tokens or request sources per policy.
- Form requests lacking custom headers are checked as well.

When using `fetch()` to test APIs, remember that `credentials: "include"` tells the browser to apply corresponding cookie and CORS rules. A JSON request may stop at preflight, unlike simple form requests that can be sent without JavaScript reading the response.

## CSRF test suite matrix

The matrix below serves as a checklist for each state-changing endpoint:

| ID | Request | Expected result |
|---|---|---|
| CSRF-01 | Valid request from official UI with valid token | Accepted; state changes exactly once |
| CSRF-02 | Missing token | Rejected; data unchanged |
| CSRF-03 | Invalid or tampered token | Rejected; data unchanged |
| CSRF-04 | Token belonging to another session | Rejected; data unchanged |
| CSRF-05 | Cross-site form POST | Rejected or lacks cookie per policy; data unchanged |
| CSRF-06 | Request from same-site cross-origin subdomain | Controlled by token/origin policy; not relying solely on `SameSite` |
| CSRF-07 | Untrusted or `null` `Origin` | Handled per policy; action not performed |
| CSRF-08 | Missing `Origin`, untrusted `Referer` | Rejected per fallback policy |
| CSRF-09 | GET to side-effecting route | Does not alter state; route must be redesigned |
| CSRF-10 | Multipart upload or method override | Anti-CSRF controls still enforced |
| CSRF-11 | Cookie `SameSite=None; Secure` | Token/origin still blocks forged requests |
| CSRF-12 | Repeated valid request | Outcome follows business rules with no unintended side effects |

For each case, record request, response, before/after state, and filtered server logs. Also evaluate false positives: legitimate requests blocked by proxies, mobile apps, or integrations with different origins. Any exception must have an explicit design and controls.

## Automating tests with a browser

Automated tests should run in a real browser or browser automation to preserve cookie, form submission, origin, and `SameSite` behavior. Unit tests for token verification functions remain useful yet do not replace cross-site integration tests.

The example below is an illustrative Playwright skeleton; substitute routes, accounts, and selectors for your test application:

```js
import { test, expect } from "@playwright/test";

test("cross-site form cannot change email of logged-in session", async ({ page }) => {
  await page.goto("https://app.test/login");
  await page.getByLabel("Email").fill("tester@example.test");
  await page.getByLabel("Password").fill("test-only-password");
  await page.getByRole("button", { name: "Sign in" }).click();

  await page.goto("https://app.test/account");
  await expect(page.getByTestId("account-email")).toHaveText("before@example.test");

  await page.goto("https://attacker.test/csrf.html");
  await page.getByRole("button", { name: "Send test request" }).click();

  await page.goto("https://app.test/account");
  await expect(page.getByTestId("account-email")).toHaveText("before@example.test");
});
```

This test focuses on the business outcome: the email keeps its original value. In a real suite, also confirm the response was rejected by observing the corresponding request or verifying state via a test-only fixture/admin API. Never expose test admin endpoints or real data in public test runs.

Add positive tests ensuring legitimate forms with tokens still work. With only negative tests, an application rejecting all requests would turn tests green while breaking functionality.

## Interpreting results and handling findings

A CSRF test passes only when forged requests cause no state changes and legitimate requests still work. Investigate root causes when results differ from expectations:

- **Form rejected for missing token:** check whether the server genuinely verifies tokens across all corresponding routes and methods.
- **Cookie not sent:** determine whether it is due to `SameSite`, domain/path, or browser policy. Continue testing token and origin validation; cookies withheld in one case do not prove all cases are safe.
- **Response blocked by CORS:** inspect server logs and data state to determine whether the request was processed.
- **Subdomain sends cookies:** check same-site boundaries, cookie `Domain`, and subdomain trustworthiness.
- **GET modifies data:** switch the operation to a state-changing method and add CSRF controls.
- **Valid token still rejected:** inspect session lifecycle, caching of pages containing tokens, proxies, session synchronization, and origin rules.
- **Error messages contain tokens or sensitive data:** fix responses/logging and re-check observation channels.

When reporting findings, state the endpoint and method, session conditions, request source, existing controls, lab reproduction steps, before/after state, and potential impact. Mask cookies, tokens, passwords, and personal data in evidence.

## Practice

In a test application under your control, select an email-change or account-address endpoint. Perform the following steps:

1. Record the initial state and submit one legitimate request via the official UI.
2. Open an `attacker.test` page with a cross-site form and send a request without a token.
3. Repeat with a wrong token, another session's token, and an untrusted origin.
4. Test requests from a same-site cross-origin subdomain.
5. Observe cookies with `SameSite=Lax`, `Strict`, and `None; Secure` in the lab environment.
6. Confirm GET endpoints do not alter state and uploads/method overrides remain protected.
7. Run automated tests for both legitimate and forged cases.

Complete a results table listing request, whether the cookie was sent, whether token/origin were valid, HTTP status, and data state after the request. Base your conclusions on actual server state rather than solely on response page content.

## Key takeaways

- CSRF abuses credentials that browsers automatically attach to requests.
- Test all state-changing operations, including forms, APIs, uploads, method overrides, and legacy GET routes.
- Combine CSRF tokens with `Origin`/`Referer` checks and supplemental layers such as `SameSite` or Fetch Metadata.
- CORS governs reading responses; it does not automatically block all cross-site requests.
- `SameSite` is based on site, not origin; cross-origin subdomains can still be same-site.
- `HttpOnly` prevents JavaScript from reading cookies, not browsers from sending them automatically.
- Run both positive and negative tests, and confirm data remains unchanged after forged requests.
- Use synthetic accounts and data; mask tokens, cookies, and credentials in evidence.
