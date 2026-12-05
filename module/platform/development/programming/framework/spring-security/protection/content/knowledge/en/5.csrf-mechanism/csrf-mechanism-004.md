# The Double-Submit Cookie Pattern, Signed Variants, and Cookie Control Conditions

## Learning Objectives

After this lesson in the **CSRF Mechanism** chapter, learners can:

- Describe the **Double-Submit Cookie Pattern**: sending the same CSRF token via a **cookie** and a **form field or HTTP header**, then comparing them.
- Distinguish the **naive double-submit** variant from a **session-bound signed double-submit cookie**, and understand why comparing two strings alone is not secure enough.
- Analyze **cookie injection/cookie tossing** paths, `Domain` and `Path` scoping, `Secure`, `HttpOnly`, and `SameSite` attributes, and the `__Host-` prefix.
- Design a token using a **random nonce** and an **HMAC over a secret/trusted session identifier**, validating the token alongside authentication context.
- Decide when to use `CookieCsrfTokenRepository`, `CookieServerCsrfTokenRepository`, or a session-backed token approach in **Spring Security Servlet** and **Reactive**.
- Plan CSRF testing covering duplicate cookies, cross-session tokens, post-login lifecycles, and interactions with SPAs/CORS.

## 1. The Problem to Solve

Cookie-authenticated web applications often cannot inherently tell whether a request came from a user clicking a button on a legitimate page or from an external website triggering a submission. When the browser is permitted to send session cookies in a cross-site context, the server sees valid credentials even if the state-changing request is forged.

A **CSRF token** adds a value that a legitimate page or client code must **actively include in the request**. An external attacker can make the browser send cookies automatically, but ordinarily cannot read the token from the target application or attach a custom header carrying the valid token.

In this lesson, we examine how **double-submit cookies** leverage the difference between **cookies sent automatically by the browser** and **tokens actively sent by the client**. This belongs to the **SPRING_SECURITY_HTTP_PROTECTION** module, where CSRF defenses are implemented alongside CORS, security headers, CSP, HSTS, HTTP firewall, and session management for both Servlet and Reactive stacks.

## 2. How Does Double-Submit Cookie Work?

In the simple pattern, the application generates a random token, stores it in a dedicated cookie (for example `XSRF-TOKEN`), and makes it available so legitimate pages can place that value into a hidden field or header. Upon receiving a state-changing request, the server reads **two copies**:

1. The copy in the **CSRF cookie** sent by the browser to the endpoint.
2. The copy in the **header or form field** actively sent by the client.

If both values are present and match, the request **may** pass the comparison step of the simple pattern.

Example of a valid request:

~~~http
POST /settings/email HTTP/1.1
Host: app.example.com
Cookie: SESSION=opaque-session; XSRF-TOKEN=random-csrf-value
X-XSRF-TOKEN: random-csrf-value
Content-Type: application/json

{"email":"new@example.test"}
~~~

In this request, `SESSION` identifies the login session; `XSRF-TOKEN` is the dedicated CSRF cookie; `X-XSRF-TOKEN` is the copy actively sent by the client.

~~~mermaid
sequenceDiagram
    actor U as User
    participant B as Browser / Legitimate Client
    participant S as Server
    participant A as Attack Website

    U->>B: Open page on app.example.com
    B->>S: GET /settings
    S-->>B: Set-Cookie: XSRF-TOKEN=T, HTML or JS reads T
    U->>B: Submit form / call legitimate API
    B->>S: POST + Cookie XSRF-TOKEN=T + header/form token=T
    S->>S: Compare both copies (and verify signature if present)
    S-->>B: Continue authentication, authorization, and processing
    A-->>B: External page tricks browser into sending request
    B->>S: POST + auto-sent cookies, missing active token
    S-->>B: Reject if CSRF verification is properly enforced
~~~

**Critical condition:** An external website can build an HTML form targeting `app.example.com`, yet cannot thereby read `app.example.com`'s cookies or set arbitrary custom headers. Conversely, if an attacker **can control the CSRF cookie value the browser sends to the server**, merely comparing the two copies loses effectiveness. This is the central issue of this lesson.

### 2.1. How Does It Differ from Synchronizer Tokens?

| Criterion | Synchronizer Token | Double-Submit Cookie |
|---|---|---|
| Where is the **expected token** stored? | Server-side, usually bound to `HttpSession`/`WebSession` | In the cookie; in the signed variant, the server verifies the signature instead of looking up a canonical token in the session |
| How does the client send the token? | Hidden field or header | Cookie **and** hidden field/header |
| How does the server verify? | Compares request token against the token stored for the session | Compares both copies; **stronger variants** also verify a session-bound HMAC |
| Must each token be stored in the session? | Usually yes | Not required if HMAC is used properly |
| Key risks to watch | Session synchronization, token expiration, session store | **Cookie injection**, cookie scoping, unbound tokens, signing key management |

**Not storing the token in the session** does not mean **not binding the token to the session**. With signed double-submit, the token can be verified via an HMAC incorporating data tied to the current session, even without the server retaining a copy of the CSRF token per session.

## 3. Naive Double-Submit Cookie: Simple Design and Weaknesses

Minimalist model:

~~~text
Issue token:
  token = secureRandom()
  Set-Cookie: XSRF-TOKEN=token

Verify POST:
  cookieToken = request.cookies["XSRF-TOKEN"]
  submitted = request.header["X-XSRF-TOKEN"] or form["_csrf"]

  if both exist and cookieToken == submitted:
      pass CSRF comparison step
  else:
      reject
~~~

This check answers only: **do the two channels carry the same value?** It **does not prove** that the server issued the token for the authenticated user/session.

If an attacker controls only a completely independent website and cannot read/write the target application's cookies, guessing a sufficiently long random token is generally infeasible. However, the model becomes weak when an attacker gains the **ability to manipulate CSRF cookies** in the victim's browser.

### 3.1. Cookie Injection from a Subdomain

Suppose:

- The target application runs at `https://bank.example.com`.
- A subdomain `https://blog.example.com` is compromised or lets users deploy content.
- The application uses a CSRF cookie named `XSRF-TOKEN`, and the server only checks that the cookie and form/header hold identical values.

A server running at `blog.example.com` could attempt to set a parent-scoped cookie:

~~~http
Set-Cookie: XSRF-TOKEN=attacker-chosen; Domain=example.com; Path=/; Secure; SameSite=Lax
~~~

If the browser accepts that cookie, it can send the cookie to `bank.example.com` when other conditions permit. The attacker also knows `attacker-chosen` to embed into a forged form:

~~~html
<form method="post" action="https://bank.example.com/settings/email">
  <input type="hidden" name="email" value="attacker@example.test">
  <input type="hidden" name="_csrf" value="attacker-chosen">
</form>
<script>document.forms[0].submit();</script>
~~~

If **the request carries both a valid authentication cookie** and the server **selects the attacker-planted CSRF cookie**, the "cookie equals field" check passes even though the value never came from the banking application. Actual exploitability still depends on `SameSite`, existing cookies, duplicate cookie precedence/ordering, browser behavior, and how the server parses cookies; not every naive double-submit system is automatically exploitable via this example.

**Point of failure:** The server does not know whether **it issued that token for the victim's session**.

### 3.2. Duplicate Cookie Names, Path, and Domain

Browsers can send multiple cookies with the same **name** but different `Domain` or `Path` values. The `Cookie` header **does not include each cookie's `Domain`/`Path` attributes**, so the server can face ambiguity over "which copy is the real one":

~~~http
Cookie: XSRF-TOKEN=attacker-chosen; XSRF-TOKEN=legitimate-value; SESSION=...
~~~

Parsers may pick the first value, the last value, or handle them differently. Never rely on cookie ordering as a security boundary. Control **cookie scope**, cookie naming, and explicitly handle duplicate names—especially in applications with multiple subdomains or legacy apps.

### 3.3. Ways an Attacker Can Influence Cookies

| Attacker Capability | Implication for Naive Double-Submit |
|---|---|
| Controls a subdomain able to set `Domain=example.com` cookies | Can attempt to inject cookies sent to the main application host |
| HTTP response splitting/CRLF flaws or cookie tossing | Can cause the browser to store an attacker-chosen cookie |
| Application/hostname does not consistently use HTTPS | Can increase cookie injection/replacement risks under specific conditions |
| XSS within the application's origin | Can read/attach tokens to requests; CSRF tokens **do not replace XSS defense** |
| Controls only a different-site website with no cookie-writing path | Much harder to plant a CSRF cookie value for the target application |

A **more reliable** defense is creating a **server-side signature bound to the session**, preventing an attacker from turning an arbitrary cookie into a valid token even when they know the exact injected cookie value.

## 4. Signed Double-Submit: HMAC and Session Binding

The preferred variant when using double-submit relies on two properties:

1. The token carries an **HMAC signature** computed with a secret key known only to the server, so attackers cannot forge valid tokens.
2. The signature covers **data tied to the current login session**, so a token obtained from an attacker's own session **is invalid for the victim's session**.

An illustrative token format:

~~~text
nonce = 32 random bytes from CSPRNG
sessionBinding = secret/trusted identifier that changes per login session
message = frame(sessionBinding, nonce)
mac = HMAC-SHA256(serverSecret, message)
csrfToken = base64url(nonce) + "." + base64url(mac)
~~~

`frame` is an **unambiguous** encoding of the two components, such as concatenating **length + payload bytes**. Never concatenate two arbitrary strings without clear framing.

**The `serverSecret` key must remain strictly server-side**; do not place it in JavaScript, HTML, cookies, or public repositories. `sessionBinding` must come from a **server-authenticated or trusted session context**, never taken arbitrarily from a form field, client-chosen header, or solely from a guessable username. Depending on architecture, a server-side session ID or a dedicated per-session random secret can be used.

### 4.1. Issuance and Verification

When a user loads a legitimate page, the server determines `sessionBinding`, generates `nonce`, computes the HMAC, and issues the same token via both cookie and a channel for the client to actively return (e.g., rendered in a form, meta tag, or same-origin JSON API).

Upon receiving a POST, the server must check **all three** conditions:

- **Copies:** both the CSRF cookie token and the token sent in the header/form are present and equal.
- **Integrity:** the HMAC is valid under the server's secret key.
- **Correct session:** the HMAC is recomputed using the `sessionBinding` of **the current request**, not a binding declared by the client.

~~~mermaid
flowchart TD
    A[State-changing POST] --> B{Has CSRF cookie and form/header token?}
    B -- No --> X[Reject]
    B -- Yes --> C{Both copies match?}
    C -- No --> X
    C -- Yes --> D[Look up trusted sessionBinding]
    D --> E{Format and HMAC valid for this session?}
    E -- No --> X
    E -- Yes --> F[Proceed to authentication, authorization, and business logic]
~~~

Note: Authentication/session must be established from a trusted source before verifying a session-bound HMAC. In Spring Security execution, filter ordering and how session binding is obtained must be designed properly; the diagram shows **logical conditions**, not an implication to implement every step directly inside a controller.

### 4.2. Why Is Merely "Signing the Token" Still Not Enough?

Suppose the server computes `HMAC(serverSecret, nonce)` without **including session binding**. An attacker can log into their own account, obtain a validly signed token, and attempt to inject **that exact token** into the victim's CSRF cookie. If the server checks only the HMAC without session binding, the attacker's token is a **globally valid token** and can be reused.

Therefore:

| Design | Resists Token Guessing | Resists Reusing Valid Token from Another Session |
|---|---|---|
| Two random copies, unsigned | Yes, if attacker cannot inject/read cookies | **Not guaranteed** when attacker controls cookies |
| HMAC over nonce only | Yes | **Not guaranteed** if attacker holds their own valid token |
| HMAC over nonce **and per-session binding** | Yes | **Yes**, if binding/key are protected and verified properly |
| HMAC over static username | Yes | **Weaker than session binding**; mishandles multiple sessions and auth lifecycles |

### 4.3. Illustrative Java Code for Creating and Verifying Signed Tokens

The Java example below focuses on the **cryptographic core** and does not by itself replace HTTP filters, session management, or cookie protections in Spring Security. The application key must be provisioned from a secret management system with adequate strength (e.g., at least 32 random bytes) and kept consistent across all instances validating tokens.

~~~java
import java.nio.ByteBuffer;
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.MessageDigest;
import java.security.SecureRandom;
import java.util.Base64;

import javax.crypto.Mac;
import javax.crypto.spec.SecretKeySpec;

public final class SignedDoubleSubmitTokens {
    private static final int NONCE_BYTES = 32;
    private static final int MAC_BYTES = 32; // HMAC-SHA256
    private static final int MAX_TOKEN_CHARS = 256;
    private final SecureRandom random = new SecureRandom();
    private final SecretKeySpec signingKey;

    public SignedDoubleSubmitTokens(byte[] serverSecret) {
        if (serverSecret == null || serverSecret.length < 32) {
            throw new IllegalArgumentException("Signing key must be a sufficiently strong secret");
        }
        signingKey = new SecretKeySpec(serverSecret.clone(), "HmacSHA256");
    }

    public String issue(String trustedSessionBinding) {
        requireBinding(trustedSessionBinding);
        byte[] nonce = new byte[NONCE_BYTES];
        random.nextBytes(nonce);
        return encode(nonce) + "." + encode(sign(trustedSessionBinding, nonce));
    }

    public boolean verify(
            String trustedSessionBinding,
            String cookieToken,
            String submittedToken) {

        if (trustedSessionBinding == null || trustedSessionBinding.isEmpty()
                || cookieToken == null || submittedToken == null
                || cookieToken.length() > MAX_TOKEN_CHARS
                || submittedToken.length() > MAX_TOKEN_CHARS) {
            return false;
        }

        // Header/form MUST carry the exact token from the cookie.
        byte[] cookieBytes = cookieToken.getBytes(StandardCharsets.US_ASCII);
        byte[] submittedBytes = submittedToken.getBytes(StandardCharsets.US_ASCII);
        if (!MessageDigest.isEqual(cookieBytes, submittedBytes)) {
            return false;
        }

        String[] parts = cookieToken.split("\\.", -1);
        if (parts.length != 2) {
            return false;
        }

        try {
            byte[] nonce = Base64.getUrlDecoder().decode(parts[0]);
            byte[] mac = Base64.getUrlDecoder().decode(parts[1]);
            if (nonce.length != NONCE_BYTES || mac.length != MAC_BYTES) {
                return false;
            }
            byte[] expected = sign(trustedSessionBinding, nonce);
            return MessageDigest.isEqual(expected, mac);
        } catch (IllegalArgumentException badBase64) {
            return false;
        }
    }

    private byte[] sign(String binding, byte[] nonce) {
        byte[] sessionBytes = binding.getBytes(StandardCharsets.UTF_8);
        // Frame the message with each field's length to avoid ambiguity.
        ByteBuffer framed = ByteBuffer.allocate(
                4 + sessionBytes.length + 4 + nonce.length);
        framed.putInt(sessionBytes.length);
        framed.put(sessionBytes);
        framed.putInt(nonce.length);
        framed.put(nonce);

        try {
            Mac mac = Mac.getInstance("HmacSHA256");
            mac.init(signingKey);
            return mac.doFinal(framed.array());
        } catch (GeneralSecurityException ex) {
            throw new IllegalStateException("Failed to initialize HMAC", ex);
        }
    }

    private static String encode(byte[] value) {
        return Base64.getUrlEncoder().withoutPadding().encodeToString(value);
    }

    private static void requireBinding(String binding) {
        if (binding == null || binding.isEmpty()) {
            throw new IllegalArgumentException("Missing session binding");
        }
    }
}
~~~

The code above accepts only `trustedSessionBinding` already resolved by the authentication/session layer; **never take this value directly from user input**. Real HTTP integration must also address duplicate cookies, parse errors, encoding, request size limits, expiration, and session lifecycles. Verification is ineffective if `verify` is ever called with any client-supplied binding.

Ensure as well that no code path **accepts an old token after session binding changes**. If an application uses stateless authentication tokens, it can include a sufficiently random authentication-session identifier that stays stable for one login and changes upon events requiring invalidation; signing only with a username or role is insufficient.

### 4.4. Lifecycle of Signatures, Nonces, and Secret Keys

- **Nonces** should come from a cryptographic random source; a token may be issued per session or refreshed per application policy. HMAC does not require the server to store individual nonces.
- **Session binding** should change when an authenticated session rotates, re-authenticates, or is invalidated. Never place a raw session ID directly into a public token value.
- **HMAC keys** must be protected and managed/rotated in a controlled manner. When rotating keys, tokens signed with the previous key may expire; design graceful transition and token refresh support.
- **Multiple nodes** must share consistent signing keys and session policies to avoid CSRF failures when requests hit different nodes.
- **Token exposure** via XSS or improper logging remains dangerous despite signatures; never place tokens in URLs or uncontrolled telemetry.

## 5. Cookie Control Conditions and Protection Strength

A well-designed HMAC reduces the impact of cookie injection, yet **cookie scope remains a boundary that must be protected**. Cryptographic measures should be combined with proper cookie and hostname configurations.

### 5.1. Key Attributes Table

| Attribute | Configuration/Role | Meaning in Double-Submit |
|---|---|---|
| **`Domain`** | When omitted, the cookie is normally **host-only** | Narrows the cookie reception scope and reduces subdomain shared-cookie injection risk |
| **`Path`** | For example, `Path=/` | Selects which requests receive the cookie; **not** a strong security boundary |
| **`Secure`** | Cookie sent only over an appropriate secure channel, typically HTTPS | Reduces leakage/tampering risk over unencrypted transport; required for `SameSite=None` and `__Host-` |
| **`HttpOnly`** | JavaScript cannot read the cookie via `document.cookie` | Appropriate for **authentication** cookies; for **CSRF** cookies that an SPA must read, it may need to be disabled |
| **`SameSite=Strict`** | Blocks cookies in cross-site contexts | Reduces cookie-dependent CSRF paths but can affect legitimate login/navigation flows |
| **`SameSite=Lax`** | Generally blocks cross-site POSTs while allowing certain safe top-level navigations | Supplementary layer; does not cover same-site cross-origin situations or state-changing GET endpoints |
| **`SameSite=None; Secure`** | Allows cookies in many cross-site contexts if browser policies permit | Used when valid cross-site integration is required; **increases the need** for proper token verification |
| **`__Host-` prefix** | Cookie name starting with `__Host-`, requiring `Secure`, `Path=/`, and **no `Domain`** in supporting browsers | Prevents subdomains from planting that prefixed cookie for a parent host using `Domain` |

**Example CSRF cookie** for a frontend running on the same host that needs JavaScript to read the token:

~~~http
Set-Cookie: __Host-XSRF-TOKEN=<signed-token>; Path=/; Secure; SameSite=Lax
~~~

The example cookie **omits `HttpOnly`**, because the SPA will read its value to put into `X-XSRF-TOKEN`. This is **not an authentication cookie**; the authentication session cookie should keep `HttpOnly` if the architecture allows:

~~~http
Set-Cookie: __Host-SESSION=<opaque-session-id>; Path=/; Secure; HttpOnly; SameSite=Lax
~~~

Do not assume `HttpOnly=false` on the CSRF cookie negates all CSRF protection: this token is intentionally readable by the legitimate page. However, it underscores the need for **XSS prevention**, because malicious scripts running in the target origin can read the token and send valid requests.

If the token is rendered directly in HTML/meta tags or returned by a same-origin endpoint, **the CSRF cookie may still carry `HttpOnly`** depending on the design; what is mandatory is that the legitimate client has a way to actively supply the value in a field/header. Never rely on the browser automatically sending two cookies as constituting double-submit.

### 5.2. Why Does `__Host-` Matter?

Suppose the main service is at `app.example.com` and an attacker controls `blog.example.com`.

- With a cookie named `XSRF-TOKEN` plus `Domain=example.com`, a subdomain may have a path to attempt injecting a cookie of the same name into the parent scope.
- With a cookie named `__Host-XSRF-TOKEN` in supporting browsers, the cookie must be **host-only** and must not declare `Domain`; a server at `blog.example.com` cannot use `Domain=example.com` to overwrite `app.example.com`'s `__Host-XSRF-TOKEN` cookie.
- `__Secure-` only requires `Secure` and **does not forbid `Domain`**; it does not provide `__Host-`'s full host-locking properties.

However, `__Host-` **does not fix XSS on the application host itself**, does not automatically bind tokens to sessions, and does not replace HMAC verification. Confirm browser support for this prefix in your deployment environment and ensure legacy handlers do not still accept unprefixed CSRF cookies.

### 5.3. When an Application Spans Multiple Subdomains

Architectures with frontend `https://ui.example.com` and API `https://api.example.com` have **different origins** while potentially being **same-site**. Points to verify:

1. A host-only cookie belonging to `api.example.com` **is not automatically visible to JavaScript on `ui.example.com`**.
2. Widening `Domain=example.com` so frontend JavaScript can read the token expands cookie scope and increases cookie-injection exposure.
3. You can design a CSRF-token endpoint or same-origin BFF/proxy flow so the client receives the token without sharing cookies across all subdomains.
4. If cross-origin `fetch` calls are required, configure `credentials`, CORS, cookies, and request handlers to match the architecture. **CORS does not replace CSRF tokens.**

Not all same-site applications **share the same trust level by default**. Avoid overly broad `Domain` attributes merely to work around frontend cookie-reading errors.

### 5.4. Additional Rules

- **Cookie name:** choose a distinct name; do not share a CSRF cookie name with authentication cookies or cookies managed by another app on the same host.
- **Duplicate cookies:** explicitly handle multiple CSRF cookies sharing the same name. Never rely on the first or last cookie as a security guarantee.
- **HTTPS/HSTS:** always use HTTPS in production; deploy HSTS appropriately to reduce plain HTTP paths. Pay attention to proxies/reverse proxies when issuing `Secure` cookies.
- **Origin controls:** `Origin`/`Referer`/Fetch Metadata can supplement defenses; if used, intentionally handle missing headers, proxies, and allowed origin lists.
- **Do not use GET to change state:** by default, CSRF filters do not require tokens for `GET`, `HEAD`, `OPTIONS`, and `TRACE`. Safe endpoints must genuinely refrain from modifying state.

## 6. Spring Security Servlet Applications: Cookie Repository and Limits

Spring Security Servlet provides `CookieCsrfTokenRepository`. This repository uses a cookie (by default usually `XSRF-TOKEN`), while clients can submit the token in the `X-XSRF-TOKEN` header or `_csrf` form parameter as configured. This is a common **cookie-based CSRF token** implementation for SPAs.

**Distinguish clearly:** `CookieCsrfTokenRepository` **does not by itself implement the session-bound HMAC model from Section 4**. If the server simply loads the expected value from the cookie and compares it with the client-submitted token, you must evaluate cookie injection risks and subdomain trust. To achieve **session-bound signed double-submit**, you must add corresponding signing/verification logic via a component properly integrated into the filter chain—not merely rename the repository.

### 6.1. Servlet Configuration for Cookie Tokens

Example with Spring Security 6.1+ deployed over HTTPS:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;
import org.springframework.security.web.csrf.CookieCsrfTokenRepository;

@Configuration
class CookieCsrfSecurityConfig {

    @Bean
    SecurityFilterChain securityFilterChain(HttpSecurity http) throws Exception {
        CookieCsrfTokenRepository repository =
                CookieCsrfTokenRepository.withHttpOnlyFalse();

        repository.setCookieName("__Host-XSRF-TOKEN");
        repository.setCookiePath("/");
        repository.setCookieCustomizer(cookie ->
                cookie.secure(true).sameSite("Lax"));

        http
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/public/**").permitAll()
                .anyRequest().authenticated())
            .formLogin(Customizer.withDefaults())
            .csrf(csrf -> csrf.csrfTokenRepository(repository));

        return http.build();
    }
}
~~~

This example **does not yet implement HMAC signing**. `withHttpOnlyFalse()` lets same-origin JavaScript read the token cookie; the `__Host-XSRF-TOKEN` name and cookie customizer restrict cookie scope to the host in supporting browsers. Use this only when the application genuinely runs over HTTPS and verify `Set-Cookie` contains `Secure`, `Path=/`, and **no `Domain`**.

In Spring Security 6+, **deferred tokens** and **BREACH protection** may cause HTML-rendered tokens to be XOR/masked while an SPA reads the **raw** token from the cookie. If the SPA submits the raw value via a header, configure an appropriate `CsrfTokenRequestHandler` to handle raw headers while keeping masking for forms. Also ensure the token cookie is **reissued** after login/logout, when old tokens may be cleared.

### 6.2. Illustrative Handler for SPAs Sending Raw Tokens via Headers

One integration approach in Spring Security Servlet 6 uses two handlers: XOR for forms and a plain handler for headers. The snippet below is an **application-defined custom class**, not a built-in `SpaCsrfTokenRequestHandler` class shipped with the library:

~~~java
import java.util.function.Supplier;

import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import org.springframework.security.web.csrf.CsrfToken;
import org.springframework.security.web.csrf.CsrfTokenRequestAttributeHandler;
import org.springframework.security.web.csrf.CsrfTokenRequestHandler;
import org.springframework.security.web.csrf.XorCsrfTokenRequestAttributeHandler;
import org.springframework.util.StringUtils;

public final class SpaCsrfTokenRequestHandler implements CsrfTokenRequestHandler {
    private final CsrfTokenRequestHandler plain =
            new CsrfTokenRequestAttributeHandler();
    private final CsrfTokenRequestHandler xor =
            new XorCsrfTokenRequestAttributeHandler();

    @Override
    public void handle(
            HttpServletRequest request,
            HttpServletResponse response,
            Supplier<CsrfToken> csrfToken) {
        xor.handle(request, response, csrfToken);
        csrfToken.get(); // Load/generate the token so the repository can issue the cookie.
    }

    @Override
    public String resolveCsrfTokenValue(
            HttpServletRequest request, CsrfToken csrfToken) {
        boolean viaHeader = StringUtils.hasText(
                request.getHeader(csrfToken.getHeaderName()));
        return (viaHeader ? plain : xor)
                .resolveCsrfTokenValue(request, csrfToken);
    }
}
~~~

Configure this handler in the chain alongside the repository:

~~~java
.csrf(csrf -> csrf
    .csrfTokenRepository(repository)
    .csrfTokenRequestHandler(new SpaCsrfTokenRequestHandler()))
~~~

This second `.csrf(...)` block **replaces** the `.csrf(...)` block in the previous configuration—do not call both. In real applications, verify the Spring Security version and CSRF token reissuance policy after authentication. Never use the handler above as an excuse to "skip HMAC": it only addresses **how raw/masked tokens are resolved**.

Example frontend reading the cookie and sending the token:

~~~javascript
function readCookie(name) {
  const part = document.cookie.split("; ").find(v =>
    v.startsWith(encodeURIComponent(name) + "="));
  return part ? decodeURIComponent(part.split("=").slice(1).join("=")) : null;
}

const token = readCookie("__Host-XSRF-TOKEN");
if (!token) {
  throw new Error("CSRF token missing; reload or refresh the token");
}

await fetch("/api/preferences", {
  method: "POST",
  credentials: "same-origin",
  headers: {
    "Content-Type": "application/json",
    "X-XSRF-TOKEN": token
  },
  body: JSON.stringify({ theme: "dark" })
});
~~~

The server must expose an endpoint accepting JSON as shown; `readCookie` is illustrative only, and production code should handle cookie value encoding and token lifecycles. Even when the CSRF token cookie is readable by JS, the **authentication** cookie should remain `HttpOnly`.

### 6.3. When Real Signed Double-Submit Is Required

An HMAC signing and verification layer like `SignedDoubleSubmitTokens` from Section 4 must be integrated before business logic, using a trusted authentication/session context. Two common design options:

- **Custom CSRF repository/filter integration:** issue signed tokens, populate cookies, and verify signatures and session binding for every request in CSRF scope; ensure Spring Security filters still enforce token checks properly.
- **Thoroughly verified custom CSRF protection mechanism:** use only when genuinely necessary and backed by complete filter-chain design, error handling, login/logout endpoints, and testing.

Do not merely add an HMAC check inside a few controller methods, as you might miss other POSTs, login/logout, or methods like `PATCH` and `DELETE`. Likewise, putting a signed token into a cookie and using the default repository **does not mean** the server automatically verifies that signature. There must be **actual HMAC verification logic executed at runtime**.

If the application already uses server-side sessions, `HttpSessionCsrfTokenRepository` (synchronizer token) is often simpler and easier to verify than building signed double-submit yourself.

## 7. Reactive/WebFlux Applications: Same Model, Different API

In Spring Security Reactive, the counterpart to `CookieCsrfTokenRepository` is `CookieServerCsrfTokenRepository`. It supports cookie-stored CSRF tokens, while `CsrfWebFilter` protects requests according to `ServerHttpSecurity` configuration.

Basic illustrative configuration:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.web.server.SecurityWebFilterChain;
import org.springframework.security.web.server.csrf.CookieServerCsrfTokenRepository;

@Configuration
class ReactiveCsrfConfig {

    @Bean
    SecurityWebFilterChain securityWebFilterChain(ServerHttpSecurity http) {
        CookieServerCsrfTokenRepository repository =
                CookieServerCsrfTokenRepository.withHttpOnlyFalse();

        return http
            .authorizeExchange(exchange -> exchange
                .pathMatchers("/public/**").permitAll()
                .anyExchange().authenticated())
            .csrf(csrf -> csrf.csrfTokenRepository(repository))
            .build();
    }
}
~~~

This is also a **plain cookie repository**, **not a session-bound signed double-submit** as defined in Section 4. If you need a `__Host-`-prefixed cookie name, `SameSite`, and specific cookie scoping, check the configuration API of your `CookieServerCsrfTokenRepository` version and inspect the actual `Set-Cookie` header. Never assume Servlet and Reactive share identical setter methods.

In WebFlux, tokens may be managed as reactive `Mono<CsrfToken>` instances and request handlers may process token representations differently by version. When a frontend reads a token from a cookie and sends it in a header, verify **the request handler is configured to accept that exact representation**. Never disable CSRF simply because the SPA's token has not been generated/loaded or headers mismatch.

If a Reactive application already uses `WebSession` and does not need JavaScript-readable cookie tokens, a synchronizer token via `WebSessionServerCsrfTokenRepository` may fit better. **Choose the architecture based on browser credential mechanics**, not on whether the backend uses Servlet or WebFlux.

## 8. Security Testing Against the Threat Model

Testing must verify **security invariants**, rather than merely proving a POST with a token returns HTTP 200. Tests should run in an authorized environment through the real security filter chain.

### 8.1. Scenario Matrix

| Scenario | Naive Double-Submit | Signed + Session-Bound Double-Submit |
|---|---|---|
| No CSRF cookie, header/form token present | Rejected | Rejected |
| CSRF cookie present, no header/form token | Rejected | Rejected |
| Cookie and header differ | Rejected | Rejected |
| Both cookie and header are an attacker-chosen string | **May pass comparison** if cookie is injected and chosen by server | Rejected because HMAC is invalid |
| Valid HMAC token from attacker's session used in victim's session | Naive pattern does not check session | Rejected because HMAC does not match victim's session binding |
| Valid token with one byte altered | May pass if attacker can alter both copies | Rejected due to invalid HMAC |
| Session expires/binding rotates, old token sent | Depends on app logic; not inherently session-bound | Rejected if binding comes from current session |
| Valid token but user lacks authorization | Must still be rejected at authorization layer | Must still be rejected at authorization layer |
| Attacker has XSS inside target origin | Can read/use token | HMAC also cannot prevent same-origin scripts from sending valid requests |

For Servlet, `MockMvc` + `spring-security-test` offers helpers `csrf()` and `csrf().useInvalidToken()` to test standard filter behavior. However, **the `csrf()` helper does not prove a custom signed double-submit verifies HMAC/session binding**: dedicated integration tests with real tokens/cookies and the verification layer are required.

On WebFlux, `WebTestClient` with `springSecurity()` and `csrf()` serves a similar purpose: verify filter behavior, then add signature/session-binding tests for custom implementations.

### 8.2. Minimal Test Cases for the Illustrative HMAC Class

~~~java
byte[] key = loadSecretFromTrustedConfiguration();
SignedDoubleSubmitTokens tokens = new SignedDoubleSubmitTokens(key);

String tokenA = tokens.issue("trusted-session-A");

// Valid: both copies match and belong to session A.
assert tokens.verify("trusted-session-A", tokenA, tokenA);

// Missing or mismatched copy.
assert !tokens.verify("trusted-session-A", tokenA, null);
assert !tokens.verify("trusted-session-A", tokenA, "attacker-value");

// Token A is invalid for session B.
assert !tokens.verify("trusted-session-B", tokenA, tokenA);

// Token with tampered HMAC must not be accepted.
String forged = tokenA.substring(0, tokenA.length() - 1) + "!";
assert !tokens.verify("trusted-session-A", forged, forged);
~~~

This is an **assertion illustration**, not a standalone test file, since `loadSecretFromTrustedConfiguration()` depends on a secret management system. In actual JUnit tests, use `assertTrue`/`assertFalse` instead of Java `assert` to ensure assertions always run. More importantly, test the HTTP flow through real browser/cookie behavior and security filters.

### 8.3. Testing Cookie Injection in the Browser

To evaluate real-world exploitability:

1. Observe `Set-Cookie` headers from the application: name, `Domain`, `Path`, `Secure`, `HttpOnly`, `SameSite`.
2. Check whether the actual request sends **the authentication cookie** in a cross-site scenario; never assume cookies are always sent.
3. Test duplicate cookie names: how many copies the browser sends and which one the server selects.
4. Confirm `__Host-` cookies are accepted by the browser under required conditions and that subdomains cannot set a same-named cookie for the parent host.
5. Take a validly signed token from **session A** and issue a request with that token alongside **session B's credentials**; the server must reject it.
6. Test operations after logout/re-login, session expiration, HMAC key rotation, and switching server nodes; verify no fallback path bypasses verification.

HTTP clients such as cURL/Postman can set arbitrary `Cookie` values, making them useful for testing server logic, yet they **do not prove** a victim's browser will send those cookies from an external website.

## 9. Diagnosing Common Implementation Conflicts

| Symptom | Possible Causes | Resolution |
|---|---|---|
| SPA reading `document.cookie` sees no CSRF token | Cookie is `HttpOnly`, not yet issued, wrong host/path, or blocked cookie | Check token issuance channel, token-triggering request, and `Set-Cookie` |
| SPA sends `X-XSRF-TOKEN` yet gets `403` | Raw token incompatible with XOR handler; stale token post-login; wrong header name | Check request handler, token state, and authentication lifecycle |
| Token works on node A but fails on node B | Different HMAC keys or out-of-sync session binding | Synchronize secret keys and session management |
| Changing to `SameSite=Strict` breaks integration flow | Cookie restricted during cross-site navigation | Review flow requirements, authentication cookies, and safe integration strategies |
| `__Host-` cookie is not stored | Missing `Secure`, missing `Path=/`, `Domain` present, or not using HTTPS | Inspect exact `Set-Cookie` and browser requirements |
| Two CSRF cookies with the same name | Multiple apps/subdomains/paths setting cookies, or cookie injection | Separate names, host-scope cookies, clean up old cookies, and parse safely |
| Account A's token works for account B | Signature lacks session binding or wrong binding selected | Sign using authenticated session binding; test token swapping |
| Disabling CSRF makes POST work | CSRF token not sent/mismatched, or filter chain misconfigured | Fix token issuance and verification flow; exempt only scopes genuinely free of auto-sent credentials |

When an endpoint does not rely on automatically sent browser credentials (for example, a webhook verified by its own signature or an API accepting only client-attached bearer headers), separate CSRF scoping may be considered. Decisions must be grounded in **every authentication method the endpoint accepts**, not because an endpoint is labeled REST/JWT/stateless.

## 10. Self-Assessment Exercises

**Scenario 1.** The server receives `Cookie: XSRF-TOKEN=abc` and `X-XSRF-TOKEN: abc`, then allows a password change. Can we conclude this is a secure CSRF implementation?

**Answer:** Not yet. Two identical copies prove equality only. You must know whether cookies can be injected, whether the server verifies origin and a session-bound HMAC, alongside authentication/authorization and business checks.

**Scenario 2.** Every user receives an HMAC-signed random token, but the signature omits session information. An attacker takes their own signed token and plants it in both the victim's cookie and hidden field. What is the risk?

**Answer:** The attacker's token has a valid signature in every session if the server checks only an HMAC over the nonce. You must also include a server-determined session binding so tokens from an attacker's session cannot work in a victim's session.

**Scenario 3.** JavaScript needs to read the CSRF token from `__Host-XSRF-TOKEN`, while the authentication cookie `__Host-SESSION` must be shielded from JS access. How should `HttpOnly` be applied?

**Answer:** Authentication cookies generally require `HttpOnly`; a CSRF cookie read by an SPA cannot set `HttpOnly` and still be read via `document.cookie`. A CSRF token is not a login credential; security rests on the server comparing both copies and verifying the signature/binding.

**Scenario 4.** Frontend is on `ui.example.com`, API on `api.example.com`. The team wants to change the CSRF cookie to `Domain=example.com` so the frontend can read it. What are the consequences?

**Answer:** Widening the cookie domain increases cookie reception scope, potentially opening cookie-injection paths from less-trusted subdomains and losing host-only/`__Host-` benefits. Consider a same-origin token-issuing endpoint/BFF flow or tighter cookie modeling alongside appropriate CSRF protections.

**Scenario 5.** Using `CookieCsrfTokenRepository.withHttpOnlyFalse()` in Spring Security and calling it "signed double-submit". Is that accurate?

**Answer:** No. The standard cookie repository **does not automatically add a session-bound HMAC**. Distinguish clearly between a cookie-backed token repository and a signed session-bound solution with dedicated signature verification.

## Summary

**Double-submit cookie** requires the client to send a token over **two channels**: a browser-carried cookie and a value actively sent by a legitimate page in a header or form. A naive version that only compares two strings can be weak against **cookie injection** and cross-session token reuse. **Session-bound signed double-submit cookies** additionally verify an HMAC signed by the server with a secret key over a trusted binding of the current session, ensuring attacker-chosen or cross-session tokens are rejected.

To implement this in **Spring Security Servlet** or **Reactive**, select the right repository/handler, ensure tokens are validly issued and submitted, and control `Domain`, `Path`, `Secure`, `SameSite`, `HttpOnly`, the `__Host-` prefix, and duplicate cookies. `CookieCsrfTokenRepository`/`CookieServerCsrfTokenRepository` provide cookie-based token tooling; when **session-bound HMAC** is required, explicitly implement and test that verification step. Additional layers such as CORS, CSP, HSTS, security headers, HTTP firewall, session management, and XSS prevention reinforce overall defense without replacing CSRF verification on state-changing requests.
