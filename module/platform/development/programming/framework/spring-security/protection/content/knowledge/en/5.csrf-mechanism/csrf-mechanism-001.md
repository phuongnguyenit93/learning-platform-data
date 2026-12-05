# Cross-Site Request Forgery (CSRF) and Its Preconditions

## Learning Objectives

After this lesson, learners can:

- Explain what **Cross-Site Request Forgery (CSRF)** is and why a browser can inadvertently perform actions on behalf of a user.
- Identify the **necessary conditions** for a forged request to lead to a state change.
- Distinguish CSRF from XSS and CORS, and accurately understand the roles of cookies, `SameSite`, and the Same-Origin Policy.
- Assess CSRF risk for Spring Security applications using sessions/cookies and APIs using header tokens, in both Servlet and Reactive stacks.
- Recognize signs of CSRF protection when analyzing an HTTP request or testing an application.

## 1. What Is CSRF?

**CSRF (Cross-Site Request Forgery)** is an attack type in which an attacker causes a victim's browser to send a request to a target application, and the target application processes that request with the victim's authentication privileges/context, even though the victim did not intend to perform the corresponding action.

For example: a user is logged into a banking application. When they open a page controlled by an attacker, that page triggers a money transfer request to the bank. If the browser attaches the session cookie and the bank only checks the login session without verifying the request's origin/intent, the operation may be executed as if the user submitted it themselves.

The key point is that **the attacker does not necessarily need to steal passwords, cookies, or read the response**. They exploit the fact that **the browser automatically sends credentials** to the target server under certain conditions.

> **Core Principle:** User authentication answers the question *"Which account is this request associated with?"*. CSRF protection additionally addresses the question *"Did this state-changing request originate from an interaction approved by the target application?"*.

## 2. How a CSRF Attack Happens

Suppose the target application has an endpoint:

~~~http
POST https://bank.example/transfer
Content-Type: application/x-www-form-urlencoded

to=recipient-123&amount=1000000
~~~

The user is logged in and the browser has a valid session cookie for `bank.example`. The attacker places the following HTML snippet on `https://gift.attacker.test`:

~~~html
<!doctype html>
<html lang="en">
  <body>
    <form id="attack" method="post" action="https://bank.example/transfer">
      <input type="hidden" name="to" value="attacker-account">
      <input type="hidden" name="amount" value="1000000">
    </form>
    <script>
      document.getElementById("attack").submit();
    </script>
  </body>
</html>
~~~

When the victim opens the malicious page, the browser can generate an HTTP request similar to:

~~~http
POST /transfer HTTP/1.1
Host: bank.example
Origin: https://gift.attacker.test
Content-Type: application/x-www-form-urlencoded
Cookie: SESSION=<valid-session-value>

to=attacker-account&amount=1000000
~~~

The `Cookie` header above **only appears if the cookie policy and browser allow sending the cookie in that request context**; for example, the cookie is configured with `SameSite=None; Secure` and is not blocked by the browser's cookie-blocking policy. This is an important condition: not every form submitted from another website carries a session cookie.

~~~mermaid
sequenceDiagram
    actor U as User
    participant B as Browser
    participant T as Attack Page
    participant S as Target Application

    U->>S: Valid login
    S-->>B: Set session cookie
    U->>B: Open attack page
    B->>T: Load HTML
    T-->>B: Form submitting to target application
    B->>S: State-changing POST + cookie (if sent)
    Note over S: If trusting session only and missing CSRF check
    S-->>B: Execute action under victim's identity
~~~

The diagram shows that **the malicious page only needs to trigger the request**. The Same-Origin Policy usually prevents the attack page's JavaScript from reading sensitive data in the *response* from another origin, but that policy itself **does not prevent all cross-site requests from being sent**. HTML forms have long been able to issue certain types of cross-site requests, even without CORS permissions.

## 3. Conditions for CSRF to Occur

A typical CSRF scenario succeeds when the conditions below are satisfied simultaneously.

| Condition | Explanation | How to Identify |
|---|---|---|
| **1. There is a sensitive or state-changing operation** | The endpoint allows transferring money, changing email, placing orders, granting permissions, deleting data, changing settings, etc. | Check what the endpoint actually does, even if it uses `GET`. |
| **2. The browser can automatically attach credentials** | A session cookie, authentication cookie, cached HTTP Basic credentials, or another automatic authentication mechanism is sent when the request reaches the target. | Inspect `Cookie`/authentication mechanisms and `SameSite`, `Secure`, and cookie-blocking policies. |
| **3. The attacker can cause the browser to send a suitable request** | Using a form, link, navigation, or other request-sending methods permitted by the browser. | Does the endpoint accept a request format that an external page can construct? |
| **4. The server does not effectively validate the request's legitimacy** | Relying solely on cookies/sessions, missing or bypassing CSRF tokens or equivalent verification measures. | Try sending a state-changing request with a **missing/invalid CSRF token**. |
| **5. Browser restrictions do not block the specific attack path** | For example: the cookie is still sent in that context; the request is not rejected by another protective mechanism. | Test directly using an actual browser and real cookie configuration. |

These conditions explain why **"having cookies" is not enough to conclude there is a CSRF vulnerability**, and **"having CORS" is not enough to conclude it is safe**. You must examine the entire chain: how the request is created, how credentials are sent, and how the server decides whether to accept the action.

### 3.1. Why Are Cookies Often a Critical Link?

In a session-based web application, the server issues a cookie such as `JSESSIONID` or a custom-configured session cookie. The browser manages the cookie and can automatically attach it to requests sent to the matching server. Therefore, **authentication authority tied to the session can travel with a request that the user did not actively initiate on the target application's page**.

A cookie with the `HttpOnly` attribute cannot be read by ordinary JavaScript via `document.cookie`; this helps mitigate cookie theft in certain XSS scenarios, **but does not by itself prevent CSRF**, because the browser can still send that cookie. The `Secure` attribute requires sending the cookie over HTTPS; it likewise **does not replace a CSRF token**.

For HTTP Basic or client-certificate mechanisms that the browser automatically applies, the same evaluation mindset holds: if the browser automatically attaches credentials to cross-site requests, CSRF risk must be assessed.

### 3.2. When Can an External Page Construct a Request?

An HTML form can send a `POST` with standard encoding types such as `application/x-www-form-urlencoded`, `multipart/form-data`, or `text/plain`. A simple form request typically **does not require a CORS preflight** to be sent. JavaScript on the external page does not need to read the response to cause an impact.

Conversely, when an endpoint requires a custom header and only accepts request formats that trigger a preflight, the browser adds a barrier against JavaScript running on another origin. However, **relying solely on CORS or the fact that an "API uses JSON" is not a comprehensive substitute for CSRF checks**, especially if another processing path accepts simple requests or if CORS is misconfigured.

### 3.3. Must the Victim Already Be Logged In?

**Not in every variant.** The common scenario is that the victim has an authenticated session. However, **login CSRF** can cause the victim's browser to log into an *account controlled by the attacker*. The victim then enters data into that account without realizing it. Certain account-linking flows or pre-login actions also require CSRF evaluation under their own threat models.

## 4. Distinguishing Cross-Site, Cross-Origin, CORS, and SameSite

### 4.1. "Origin" and "Site" Are Different Concepts

- **Origin** consists of the triplet *scheme + hostname + port*. For example, `https://shop.example.com` and `https://admin.example.com` have different origins.
- **Site** in the modern sense (schemeful same-site) is based primarily on the *scheme* and **registrable domain**. Two subdomains sharing the same registrable domain and scheme are generally considered same-site, even though they are cross-origin.
- **CORS** is a browser mechanism governing JavaScript's permission to read cross-origin responses and preflighting certain requests; it is not a CSRF token mechanism.
- **`SameSite`** is a cookie attribute that affects whether a cookie is sent in cross-site contexts.

This is particularly important when applications span multiple subdomains: a request can be **cross-origin yet same-site**. `SameSite=Strict`/`Lax` cookies do not guarantee prevention of all actions across subdomains within the same site.

### 4.2. Impact of Each SameSite Mode

| Cookie Attribute | Typical Effect on Cross-Site Requests |
|---|---|
| `SameSite=Strict` | Does not send the cookie in cross-site contexts; capable of blocking many cookie-dependent CSRF paths. |
| `SameSite=Lax` | Typically does not send the cookie for **cross-site form POSTs**, but can send it on **top-level navigations using safe methods like GET**. |
| `SameSite=None; Secure` | Allows the cookie in cross-site contexts according to cookie policy, though browsers may still apply their own restrictions on third-party cookies. |

Many modern browsers apply behavior close to `Lax` when a cookie does not declare `SameSite`, yet **you must not assume all browsers/versions behave identically**; there can be compatibility exceptions for newly set cookies. You should inspect the `Set-Cookie` value and test in the intended browsers.

**A common pitfall:** if `GET /account/delete?id=123` actually deletes an account, a link from an attack page can trigger a top-level navigation and a `SameSite=Lax` cookie will still be sent. Therefore, state-changing operations must not be designed under safe methods (`GET`, `HEAD`, `OPTIONS`, `TRACE`).

### 4.3. Why Doesn't CORS Solve CSRF?

Separate these two questions:

1. **Can the request be sent?** Certain cross-site requests, especially via HTML forms, are still sent by the browser.
2. **Can JavaScript on the external page read the response?** The Same-Origin Policy/CORS primarily governs this point and cases requiring preflight.

If the request is sent successfully and the server has already changed the email, even if the browser prevents the attack page from reading the response, **the CSRF impact can still occur**. On the other hand, a strict CORS configuration remains useful for restricting data reading and certain scripted requests; it is an additional layer of defense, not a reason to skip CSRF checks when cookies are sent automatically.

## 5. Identifying Risks in Spring Security Applications

In the **SPRING_SECURITY_HTTP_PROTECTION** module, CSRF is an HTTP/browser defense layer alongside topics such as CORS, security headers, CSP, HSTS, HTTP firewall, and session protection. Understanding the conditions under which CSRF occurs helps you select and test appropriate protections when building **Servlet** or **Reactive** applications.

### 5.1. Session-Based Applications vs. Bearer-Token APIs

| Application Type | CSRF Assessment | Reason |
|---|---|---|
| Web MVC/Servlet with form login, session cookie, data-modifying POST endpoints | **CSRF protection required** | The browser can automatically send the session cookie if cookie conditions permit. |
| WebFlux/Reactive using sessions/cookies in the browser | **CSRF protection required** | The threat model is the same as Servlet even though the pipeline and configuration APIs differ. |
| SPA calling an API using session cookies with `credentials: "include"` | **CSRF protection required** | Cookies are still browser-managed credentials; `SameSite` must also be considered. |
| API accepting only a bearer token in the `Authorization` header added explicitly by application code per request | **Generally less susceptible to traditional CSRF** | An external page cannot make the browser automatically attach the token to a request using just a form or link. |
| "Stateless" API that still authenticates via automatically sent cookies | **Must still evaluate CSRF** | Not storing server-side sessions does not mean the browser stops automatically sending cookies. |

**Note:** `Authorization: Bearer ...` in the table only holds when the token is **not** automatically added by the browser to requests from another site. Merely calling an API "REST", "JWT", or "stateless" is not enough to conclude that disabling CSRF is safe.

### 5.2. Spring Security Defaults

In a typical web configuration, Spring Security has CSRF protection **enabled by default** for both stacks:

- **Servlet:** the security filter chain uses `CsrfFilter`; related configuration lives in `HttpSecurity`.
- **Reactive/WebFlux:** the security filter chain uses `CsrfWebFilter`; related configuration lives in `ServerHttpSecurity`.

By default, methods considered read-only (`GET`, `HEAD`, `TRACE`, `OPTIONS`) do not require a CSRF token; the remaining methods, such as `POST`, `PUT`, `PATCH`, and `DELETE`, typically must pass token validation. This relies on the critical assumption that **read-only endpoints do not change state**.

For example, a validly authenticated POST request with a **missing or invalid CSRF token** can be rejected with HTTP `403 Forbidden` before reaching business logic. Conversely, having a valid CSRF token **does not itself grant access**; the application must still perform authentication and authorization.

Specific configurations can customize where CSRF applies, where tokens are stored, and how tokens are resolved. You should not decide to disable CSRF checks application-wide before clearly identifying **how the browser sends credentials** in each flow.

### 5.3. Example of Analyzing an Endpoint

Consider `POST /profile/email` to change an account's email. Ask the following questions in sequence:

1. Does the user authenticate via a **session cookie** or a **bearer token in a header explicitly attached by the client**?
2. Can a page on another origin/site construct a request to the endpoint using an **HTML form**? Does the endpoint accept such a request?
3. For that same request, **is the cookie actually sent by the browser** under `SameSite` and current cookie policies?
4. Does the server reject requests with a **missing/invalid CSRF token**, or have an equivalent validation mechanism?
5. If calling the endpoint with `GET` or going through a fallback handler path, is there any way to **modify data** while bypassing protection?

Only after verifying the complete chain of behavior can you conclude that a viable CSRF exploit path exists.

## 6. Related Defense Layers and Their Limitations

In this lesson, the goal is to identify root causes and attack conditions. The following mechanisms form the foundation for studying detailed configuration and testing:

| Mechanism | Primary Function | Key Takeaways |
|---|---|---|
| **CSRF token** bound to the session or equivalent verification mechanism | Forces state-changing requests to carry a value difficult for a cross-origin attacker to know or forge. | Must be generated, stored, attached to forms/headers, and validated properly; **must not** accept arbitrary tokens. |
| **SameSite cookie** | Restricts sending cookies in cross-site situations. | There are differences among `Lax`, `Strict`, and `None`; it is a supplementary layer and should not be the sole measure. |
| **`Origin`/`Referer` checking** | Verifies the source from which the request originated. | Must properly handle missing/valid headers, proxies, and allowed origins. |
| **Fetch Metadata** (`Sec-Fetch-Site`, etc.) | Provides request origin context for the server to enforce blocking policies. | Has support limitations and exceptions; use as a complement to core checks. |
| **Proper HTTP method design** | Avoid changing state via methods considered safe. | Especially necessary because default CSRF protection typically does not apply to `GET`. |
| **XSS prevention and session protection** | Prevents malicious scripts from running inside a trusted origin or hijacking sessions. | XSS can weaken or bypass CSRF tokens; defensive layers must work together. |

A CSRF token is typically embedded into forms by the application as a hidden field or sent by legitimate clients via a header. An attacker controlling another website can create a form submitting to the target, but ordinarily **cannot read the token issued only within the legitimate page**. This is the fundamental difference between a request carrying **automatic cookies** and a request carrying a **token actively issued and verified by the application**.

## 7. Testing and Diagnosing CSRF Scenarios

In an authorized testing environment, you can execute three variants of **the same data-modifying operation**:

| Variant | Expected Result When CSRF Protection Is Properly Enabled |
|---|---|
| Authenticated, **missing CSRF token** | Rejected (usually `403`) for protected methods. |
| Authenticated, **wrong token or session mismatch** | Rejected (usually `403`). |
| Authenticated, **valid token** | Passes the CSRF check; may still be rejected due to authorization, validation, or other business rules. |

When using Spring Security Test, you can write Servlet tests with `MockMvc` posting requests with/without `csrf()`; on Reactive, use `WebTestClient` and appropriate security test support. What matters is **ensuring requests pass through the actual security filter chain**, rather than invoking the controller directly.

To evaluate the feasibility of **exploitation from another website**, in addition to testing requests missing a token, you must test in a browser: whether the request is sent, which cookies accompany it, and how `SameSite` behaves. An HTTP client manually sending a cookie can prove the server lacks CSRF checks, but **cannot prove that a modern browser will automatically send that exact cookie in a cross-site scenario**.

When encountering HTTP `403`:

- Check whether the request uses a method requiring a CSRF token and whether the token was sent in the right place for the right session.
- Distinguish rejections caused by **CSRF**, **unauthenticated requests**, **insufficient privileges**, or other protective mechanisms. A `403` status code alone is insufficient for diagnosis.
- In Servlet, you can trace exceptions such as `MissingCsrfTokenException` or `InvalidCsrfTokenException` and related security configuration; do not infer solely from a generic error page.

## 8. Common Misconceptions

**"I enabled CORS so CSRF is no longer possible."** Incorrect. CORS does not guarantee blocking cross-site form submissions and does not replace verifying state-changing requests.

**"Cookies have HttpOnly/Secure so CSRF is impossible."** Incorrect. Those two attributes serve different roles, while the browser can still automatically attach the cookie when sending conditions are met.

**"SameSite=Lax always blocks CSRF."** Incorrect. Top-level navigations with safe methods can carry the cookie. An endpoint using GET to modify data remains dangerous; exceptions, compatibility behaviors, and same-site cross-origin requests must also be considered.

**"My app uses JWT/SPA so it doesn't need CSRF."** Depends on **how the token is transmitted**. A token explicitly attached by JavaScript in `Authorization` differs from a token stored in an automatically sent cookie.

**"Having a valid session means the user clicked the button."** Incorrect. A cookie identifies a session; it does not prove the user actively initiated the request on the target page.

**"You only need XSS protection or only need CSRF tokens."** Each mechanism addresses a different attack vector. XSS occurring within a trusted origin can allow an attacker to obtain or use CSRF tokens; therefore, defensive layers must complement one another.

## 9. Self-Check

**Scenario A.** A web app uses a session cookie, `POST /settings` accepts a simple form, and performs no CSRF token check. The cookie is sent in a cross-site POST under current browser policies. An external page can auto-submit the form. **Conclusion:** the essential conditions for CSRF are met, provided the endpoint changes state using the session's privileges.

**Scenario B.** An API only accepts `Authorization: Bearer <token>` added explicitly by same-origin application JavaScript; the browser does not automatically attach that token from external websites. **Conclusion:** traditional CSRF relying on automatically sent credentials is generally not viable. You still need to guard against XSS, token leakage, CORS misconfiguration, and other risks.

**Scenario C.** A `GET /unsubscribe` endpoint modifies data, and a `SameSite=Lax` cookie is sent when a user navigates to a link from another site. **Conclusion:** a CSRF path still exists. Move the operation to an appropriate state-changing method and apply CSRF protection checks.

## Summary

CSRF occurs when an attacker **can trigger a request**, the browser **attaches credentials in that context**, the application **performs a sensitive action**, and **there is no sufficiently strong check to reject the forged request**. In Spring Security, enabling CSRF protection by default in both Servlet and Reactive stacks provides an important defense layer for cookie/session-based applications. To implement it properly, you must clearly understand endpoint design, authentication models, cookie policies, and the differences among **cross-site**, **cross-origin**, and **CORS**.
