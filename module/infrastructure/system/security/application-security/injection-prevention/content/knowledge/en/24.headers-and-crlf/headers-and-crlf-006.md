# Set-Cookie Injection

## Learning Objectives

After this lesson, you can:

- Explain the role of the HTTP response header `Set-Cookie` and distinguish it from the request header `Cookie`; understand why **user-supplied values must never become header syntax or cookie attributes**.
- Identify the two bug classes commonly grouped under **Set-Cookie injection**: **CRLF/HTTP response splitting** and **cookie attribute/value injection** during manual header concatenation.
- Distinguish the parts of a cookie: `name=value`, `Domain`, `Path`, `Expires/Max-Age`, `Secure`, `HttpOnly`, `SameSite`, and prefix mechanisms like `__Host-`.
- Assess risks of **cookie tossing**, cookie name collisions, **session fixation**, broadening cookie scope to subdomains, overwriting preferences, or manipulating login state.
- Design cookie-setting APIs with **server-fixed names and attributes**, schema-bound values or server-generated tokens, using framework serializers instead of manually concatenating HTTP headers.
- Recognize the limitations of `HttpOnly`, `Secure`, `SameSite`, cookie prefixes, CSRF protection, and HTTP server hardening mechanisms.
- Write tests for `;`, `=`, CR/LF, percent-encoding, Unicode, multiple `Set-Cookie` headers, duplicate cookie names, domain/path, proxies, and browsers.

This lesson sits in the **Headers and CRLF** chapter of module **SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION**. The module examines injection when untrusted data is interpreted as commands, queries, or execution syntax (SQL/NoSQL, OS commands, LDAP, XPath, templates, XSS, and prompt injection). For this lesson, the boundaries to preserve are **application data → HTTP response header syntax → Set-Cookie syntax interpreted by the browser**. Protecting one parser does not mean the next parser is already safe.

## 1. How Do HTTP Cookies Travel Back and Forth?

Cookies are typically set via a **response**:

~~~http
HTTP/1.1 200 OK
Content-Type: text/html; charset=utf-8
Set-Cookie: __Host-session=opaqueRandomToken; Path=/; Secure; HttpOnly; SameSite=Lax

<html>...</html>
~~~

On a subsequent request, if the browser's cookie rules apply, it may send:

~~~http
GET /account HTTP/1.1
Host: app.example
Cookie: __Host-session=opaqueRandomToken
~~~

Two distinct headers:

| Header | Direction | Role |
| --- | --- | --- |
| **`Set-Cookie`** | Server → browser | Instructs the browser to create, update, or delete a cookie with attributes |
| **`Cookie`** | Browser → server | Sends matching cookie name/value pairs for the request; typically **does not** contain `Secure`, `HttpOnly`, `Domain`, `Path` |
| **`Authorization`** | Client → server | A different authentication mechanism; does not replace cookie/session policy |

Key reminder: the server must never trust the request `Cookie` header as proof of valid identity; clients can craft headers or edit cookies. Session tokens must be **verified server-side**, have expiration, and bind appropriate state/permissions.

## 2. Basic Syntax of `Set-Cookie`

A header typically has the structure:

~~~http
Set-Cookie: name=value; Path=/; Secure; HttpOnly; SameSite=Lax
~~~

Consisting of:

1. **Cookie name**: `name` — the cookie identifier, which must follow HTTP cookie token/grammar rules.
2. **Cookie value**: `value` — data or token, which must be serialized per cookie rules; not an arbitrary string glued directly into the header.
3. **Attributes** after `;`: `Path`, `Domain`, `Max-Age`, `Expires`, `Secure`, `HttpOnly`, `SameSite`, and newer attributes supported by browsers.
4. **Browser mechanics** deciding whether to accept, store, send, or reject the cookie based on origin/scheme, privacy policies, version, and attributes.

Example:

~~~http
Set-Cookie: theme=dark; Path=/; Secure; SameSite=Lax
~~~

`theme` is the **name**, `dark` is the **value**, and `Path=/` and `Secure` are **server-set policy**. If users are only allowed to choose the theme value, they **must not dictate attributes** or create a second cookie.

## 3. Definition of Set-Cookie Injection

**Set-Cookie injection** occurs when untrusted data is placed where an HTTP server, reverse proxy, or user agent **interprets it as unintended header/cookie syntax**.

Two primary groups must be distinguished:

| Group | Broken Boundary | Example Design Flaw |
| --- | --- | --- |
| **CRLF / HTTP response splitting** | Data becomes an **HTTP header boundary** | Letting raw CR/LF into a header string on a non-blocking stack |
| **Cookie attribute injection** | Data becomes **cookie delimiters/attributes** | Concatenating a raw cookie value containing `;` into `Set-Cookie` |
| Cookie name/selection abuse | User controls cookie name/type | Input decides to write `session` instead of `theme` |
| Cookie scope abuse | User controls `Domain`/`Path` | Expanding cookie scope to subdomains/routes |
| Cookie tossing/collision | Duplicate cookie names, multiple scopes | Server reads the wrong untrusted cookie |
| Session fixation | Client causes server to accept a pre-known session ID | Logging in without rotating the session ID |

These issues can occur separately or together. **Not every cookie containing a semicolon causes response splitting**, and **not every cookie tossing issue stems from CRLF**.

## 4. Trust Boundary from Input to Browser

~~~mermaid
flowchart TD
  U["HTTP/query/form/JSON/DB/CMS/AI"] --> V["Parse + validate schema"]
  V --> A["Authorize action and resource"]
  A --> C["Server-decided cookie name/value/policy"]
  C --> S["Framework cookie serializer"]
  S --> H["Response headers"]
  H --> B["Browser cookie parser/storage"]
  B --> R["Next request Cookie header"]
  R --> P["Server parses + verifies token/authorization"]
  U -. "Do not concatenate raw data" .-> X["Raw Set-Cookie string builder"]
  X -. "Can turn data into syntax" .-> H
~~~

Review questions:

1. **Who gets to set the cookie name?** Usually must be decided by the application.
2. **Who gets to set the value?** Preferences may accept an enum from users; session IDs must be server-generated and managed.
3. **Who chooses attributes?** `Domain`, `Path`, `Secure`, `HttpOnly`, `SameSite` are security policy—never accept them raw from requests.
4. **How is the header created?** Use a framework API with serializer/validation instead of string concatenation.
5. **How does the server read cookies?** Handle duplicate cookie names, verify tokens, and check authorization.
6. **Are there intermediary components?** Proxies/edges/caches can alter serialization or translate HTTP versions.

## 5. CRLF: Two Bytes with HTTP/1.x Delimiter Meaning

In HTTP/1.x, CR and LF typically appear as a pair:

~~~text
CR = carriage return = \r = byte 0x0D
LF = line feed       = \n = byte 0x0A
CRLF                  = \r\n
~~~

On the wire, a header line ends with CRLF. If an application on a flawed stack allows user-supplied raw CR/LF to be written into a header value, that data can be interpreted as a **new header line** or another boundary in the response.

Escaped illustration, **not claiming every framework will emit this response**:

~~~text
Expected:
  Set-Cookie: preference=blue; Path=/

Untrusted value:
  blue\r\nX-Demo: extra

If a weak stack allows raw CRLF in headers:
  Set-Cookie: preference=blue
  X-Demo: extra
  ...
~~~

This is a form of **HTTP response splitting/header injection**. Modern HTTP frameworks usually **reject CR/LF or invalid header values**; verify that behavior on your version and across the entire proxy/HTTP gateway chain.

## 6. CRLF Injection vs. Semicolons in Cookies

A raw input:

~~~text
blue; Path=/; SameSite=None
~~~

does not necessarily create a **new header line**. However, if concatenated into:

~~~text
Set-Cookie: preference=blue; Path=/; SameSite=None
~~~

the part after `;` may be parsed by browsers as **cookie attributes**. This is **cookie attribute injection** inside an improperly designed serializer.

Meanwhile:

~~~text
blue\r\nSet-Cookie: other=1
~~~

targets the **header line boundary** in HTTP/1.x. A system may block CRLF well yet still suffer from accepting unintended cookie attributes if it manually concatenates raw values.

**Separate testing:** Testing CR/LF is one category; testing `;`, quotes, `=`, and cookie delimiters is another. Never assume blocking CRLF solves all Set-Cookie injection.

## 7. Anti-Pattern: Manually Concatenating `Set-Cookie` from Raw Input

Node.js example **intentionally insecure by design**:

~~~js
app.post("/preferences", (req, res) => {
  const rawTheme = req.body.theme;

  // AVOID: rawTheme is concatenated into Set-Cookie syntax.
  const header = "theme=" + rawTheme +
    "; Path=/; Secure; SameSite=Lax";

  res.setHeader("Set-Cookie", header);
  res.sendStatus(204);
});
~~~

If `rawTheme` is not an enum, a sender can supply strings containing cookie delimiters; if it contains CR/LF, a modern runtime may throw before sending headers, while a weak stack may experience response splitting.

The core issue is not the single `setHeader` API name: the application constructed **Set-Cookie syntax by concatenating strings from untrusted data**.

Proper approach for a preference with only three choices:

~~~js
const THEMES = new Set(["light", "dark", "system"]);

app.post("/preferences", (req, res) => {
  const theme = req.body?.theme;
  if (typeof theme !== "string" || !THEMES.has(theme)) {
    return res.sendStatus(400);
  }

  res.cookie("theme", theme, {
    httpOnly: false,
    secure: true,
    sameSite: "lax",
    path: "/",
    maxAge: 30 * 24 * 60 * 60 * 1000
  });

  return res.sendStatus(204);
});
~~~

`res.cookie` is Express's cookie API, where the `maxAge` option is in **milliseconds** in this API. Production must also consider CSRF, authentication/authorization to modify preferences, and HTTPS operation. Cookie name and options are **server-fixed**; only the enum value comes from the client.

## 8. Why Does the Serializer Matter?

A proper cookie serializer can:

- Check cookie names against supported grammar.
- Encode or reject unsuitable cookie values.
- Express `Max-Age`, `Expires`, and flags structurally.
- Support safer header output than arbitrary concatenation.
- Combine with the HTTP response API rejecting CR/LF/control characters in header values.

However, **serializers do not verify business logic**:

- Was the session token server-generated and is it still valid?
- Is the client allowed to alter a cookie named `admin`?
- Does `Domain` match origin configuration?
- Is `SameSite=None` genuinely necessary?
- Does the cookie value contain PII/secrets that should not be stored in browsers?
- Could the server read the wrong duplicate-named cookie?

**Right design:** The serializer protects **grammar**, while validation, policy, and authorization protect **meaning**.

## 9. Cookie Names Must Come from an Allowlist

An API should not let clients send:

~~~json
{
  "cookieName": "__Host-session",
  "cookieValue": "user-chosen"
}
~~~

and emit a header for any arbitrary name/value.

A cookie name can determine **security role**. Letting users choose names turns a preference-saving feature into the ability to overwrite or create unwanted cookies.

Correct approach:

~~~js
const PREFERENCE_COOKIE = "theme";
const THEMES = new Set(["light", "dark", "system"]);

function acceptTheme(input) {
  if (typeof input !== "string" || !THEMES.has(input)) {
    throw new Error("Unsupported theme");
  }
  return input;
}
~~~

In this model, the client sends the **business value** `dark`, and the server decides the cookie `theme` and all attributes.

If the product has multiple cookies by feature, use a **constant mapping** from an authorized action to a code-managed cookie name; never use arbitrary cookie names from requests.

## 10. Cookie Values Need a Schema or Trusted Generator

Not all cookies carry the same type of value:

| Cookie Type | Value Source | Policy |
| --- | --- | --- |
| Session token | Cryptographically secure server-generated token | Opaque, never client-chosen |
| Theme | Enum from user | Allowlist `light/dark/system` |
| Locale | Approved enum/language code set | No raw control characters |
| A/B assignment | Computed server-side | Do not trust clients to edit experiment groups |
| CSRF-related state | Token/session context per design | Not a replacement for server-side verification |
| Analytics preference | Value per policy/consent | Respect consent, privacy, expiry |

A value like `"dark; Domain=example.com"` is not a valid theme. Using enum validation eliminates both injection risk and business invalidity.

For freer values, use the **framework's serializer**; never decide "escaping only semicolons is enough." When structured data must be stored, prefer server-side state or a clearly schema-bound serializer, ensuring cookie size stays within browser/proxy limits.

## 11. Semicolon Injection: Values Interpreted as Attributes

Suppose an application intentionally lets clients input raw values:

~~~js
// AVOID: users can inject cookie grammar into the value.
const header = "theme=" + req.query.theme +
  "; Path=/; Secure; SameSite=Lax";
~~~

Input:

~~~text
dark; Path=/; SameSite=None
~~~

can produce a header string containing **multiple attributes**, instead of a plain-text value. How browsers resolve repeated attributes, ordering, and versions can differ; **do not rely on a specific order** to "prove" exploitation succeeds.

The takeaway is that **raw data was mixed into `Set-Cookie` grammar**. Remediation:

1. Never let clients choose attributes.
2. For themes, accept only an enum.
3. Use `res.cookie`/`set_cookie` or an equivalent serializer.
4. Inspect actual response headers and browser behavior in tests.

## 12. `=`, Quotes, Spaces, and Unicode

Cookie values have a different permitted character set than JSON strings or HTML text. Data containing:

~~~text
a=b
dark mode
"dark"
Xin chào
blue; Path=/
~~~

must be handled according to the **cookie serializer and field contract**.

Things to avoid:

- Passing arbitrary Unicode directly into raw HTTP headers.
- Replacing a few characters with regex and manually concatenating headers.
- Decoding percent-encoded values yourself after validation.
- Storing raw JSON objects in cookies without a serializer and size limit.
- Using cookie values as SQL/HTML/JS sources elsewhere.

If a value must preserve Unicode, the serializer may use **percent-encoding or a supported representation**, which is distinct from URL-encoding an entire `Set-Cookie` string. Browser and backend must agree on **one encode/decode contract**.

## 13. Cookie Domain: Host-Only vs. Domain-Scoped

A cookie without `Domain` is generally a **host-only cookie**, sent only to the host that set it, per browser rules.

Example:

~~~http
Set-Cookie: session=token; Path=/; Secure; HttpOnly; SameSite=Lax
~~~

A cookie with `Domain=example.com` may apply to **the domain and matching subdomains**, per cookie acceptance rules:

~~~http
Set-Cookie: preference=dark; Domain=example.com; Path=/; Secure
~~~

| Configuration | General Scope | Risk |
| --- | --- | --- |
| No `Domain` | Host that set the cookie | Narrower scope, usually suitable for sessions |
| `Domain=example.com` | May include multiple subdomains | Increases exposure from sibling subdomains |
| Invalid `Domain` for setting host | Browser may reject | Cannot arbitrarily set cookies for unrelated domains |
| `Domain` from user query | No trusted scope policy | User alters cookie scope beyond intent |

A leading dot in `Domain=.example.com` essentially creates no special security boundary in modern browsers; do not rely on it as a protection mechanism.

**Configure `Domain` only when specifically required.** For single-host sessions, prefer host-only cookies and appropriate prefixes.

## 14. Path Is a Cookie-Sending Rule, Not an Access-Control Boundary

A cookie may have:

~~~http
Set-Cookie: theme=dark; Path=/settings; Secure
~~~

Browsers inspect the path to decide whether to attach the cookie to matching requests. However, **Path must never be treated as isolation between untrusted apps on the same host**.

Why?

- Scripts on the same origin can interact with multiple same-origin resources, depending on other protections.
- Cookies can share **the same name** across different paths.
- Servers receiving the request `Cookie` header are usually not given each pair's `Path`/`Domain` attributes.
- A single request can carry multiple cookies with the same name, causing confusion if parsers or apps assume ordering.

For critical session tokens, use minimal architectural scope and avoid name collisions; never grant special trust merely because a cookie had `Path=/admin`.

## 15. Cookie Tossing and Collision

**Cookie tossing** refers to scenarios where an attacker can set a cookie in a scope that the browser sends to the target application, leading to **duplicate cookie names or values misunderstood by the application**.

Architectural example:

~~~text
app.example            ← primary application
untrusted.example      ← untrusted sibling subdomain
                        (sharing parent example when under matching policy)
~~~

If a sibling subdomain is allowed to set `Domain=example.com`, that cookie can be sent to `app.example` per browser rules. If it uses the **same name** as the cookie read by the main app, the server may see multiple pairs with that name.

Illustrative request:

~~~http
Cookie: session=VALUE_A; session=VALUE_B
~~~

**Do not rely on whether A or B comes first.** Browsers and server cookie parsers may order or pick values differently; standards also advise servers not to depend on ordering when duplicate names occur.

Mitigations:

1. Sessions use **host-only cookies**; consider the `__Host-` prefix.
2. Do not share session cookie names across applications on the same domain unnecessarily.
3. Check how the server cookie parser handles **duplicate names**; fail closed or enforce an explicit policy.
4. Always verify session tokens; never treat client-supplied tokens as trusted identity.
5. Isolate untrusted applications onto separate origins/domains per threat model.
6. Use real browser tests for Domain/Path and cookie prefixes.

## 16. Session Fixation: When a User Is Bound to a Pre-Known Session ID

Session fixation differs from CRLF injection, yet becomes related if cookies are **overwritten or collide by name**.

Risk model:

~~~text
Attacker causes browser to hold a known session ID
    ↓
User logs in
    ↓
Server continues using the old session ID
    ↓
Attacker may use the pre-known ID if other conditions allow
~~~

Defenses:

- **Never** accept a free-form session ID from a request and write it into `Set-Cookie`.
- Server generates sufficiently random session IDs bound to server-side session state.
- **Rotate/regenerate the session ID upon login or privilege elevation**.
- Invalidate old sessions appropriately; logout clears browser cookies and destroys the server-side session.
- Use host-only/`__Host-`, `Secure`, and `HttpOnly` for session cookies.
- Prevent sibling subdomains from creating equivalent-scope session cookies.
- Verify duplicate cookie parser and session store behavior.

Cookie flags help reduce risk, yet **do not replace session lifecycle management and server-side validation**.

## 17. Secure, HttpOnly, SameSite: Three Distinct Purposes

| Attribute | Primary Purpose | Does Not Automatically Prevent |
| --- | --- | --- |
| **`Secure`** | Browser sends cookie only over channels meeting secure-transport requirements per supported rules | Backend authorization bugs, same-origin XSS, cookie name collisions |
| **`HttpOnly`** | Restricts JavaScript from accessing the cookie via `document.cookie` | XSS sending requests with user's privileges, CSRF, server-side session misuse |
| **`SameSite=Lax`** | Restricts cookie transmission in certain cross-site contexts, helping mitigate CSRF | All CSRF, same-site subdomain abuse, raw `Set-Cookie` injection |
| **`SameSite=Strict`** | More restrictive cross-site than Lax | All cross-origin/same-site risks, authorization flaws |
| **`SameSite=None`** | Permits sending in cross-site contexts per browser policy | Not a default choice; requires `Secure` in modern supporting browsers |

**SameSite is a site-level concept, not identical to origin.** Subdomains can be different origins yet belong to the same site under schemeful site rules. Thus SameSite does not replace origin isolation or CSRF tokens for sensitive operations.

A typical session cookie looks like:

~~~http
Set-Cookie: __Host-session=opaque; Path=/; Secure; HttpOnly; SameSite=Lax
~~~

This is a **reference** configuration, not a universal policy. Certain login/cross-site embed flows require adjusting SameSite alongside CSRF analysis and browser privacy restrictions.

## 18. Cookie Prefixes: `__Secure-` and `__Host-`

Browsers supporting cookie name prefixes enforce conditions on special names:

| Prefix | General Conditions | Significance |
| --- | --- | --- |
| **`__Secure-`** | Cookie set from a secure origin and has `Secure` | Reduces insecure cookie misconfiguration |
| **`__Host-`** | Secure origin, `Secure`, `Path=/`, **no `Domain`** | Binds cookie to the exact origin host and root path |
| Regular cookie name | No prefix constraints | Must manually enforce policy/avoid collisions |

Compliant example:

~~~http
Set-Cookie: __Host-session=opaque; Path=/; Secure; HttpOnly; SameSite=Lax
~~~

Example failing `__Host-` requirements:

~~~http
Set-Cookie: __Host-session=opaque; Domain=example.com; Path=/; Secure
~~~

Browsers enforcing prefix semantics may **reject non-compliant cookies**. Prefixes do not replace session verification, CSRF mitigation, XSS protection, or security boundaries if the trusted host itself is compromised.

## 19. Why Does `__Host-` Help Mitigate Cookie Tossing?

Suppose the main application at `app.example` uses:

~~~http
Set-Cookie: __Host-session=serverGenerated; Path=/; Secure; HttpOnly
~~~

Because the name starts with `__Host-`, prefix-supporting browsers require the cookie to have **no `Domain`**. A sibling subdomain cannot use `Domain=example.com` to create a `__Host-session` cookie scoped to the parent domain. Any cookie of the same name set host-only by the sibling applies solely to that sibling's host.

This **mitigates a Domain-based cookie tossing vector**.

However, note:

- Relies on browsers supporting and enforcing prefix rules.
- Does not stop the server itself from setting cookies with flawed business logic or XSS on the main host.
- Does not replace server handling of duplicate cookie names and session token checks.
- For services unable to use prefixes, design scopes/cookie names carefully and test in browsers.

## 20. Max-Age, Expires, and Deleting Cookies

Cookies can have a lifetime:

~~~http
Set-Cookie: theme=dark; Max-Age=2592000; Path=/; Secure; SameSite=Lax
~~~

Notable points:

- `Max-Age` is expressed in **seconds** in `Set-Cookie` syntax, yet **framework APIs may use different units**. For example, Express `res.cookie` uses `maxAge` in milliseconds.
- `Expires` uses HTTP date format; the date string may contain a comma.
- In supporting browsers, `Max-Age` generally takes precedence when both are supplied.
- Never accept arbitrary lifetimes from clients; session lifetime must be determined by server policy.
- Browser cookie expiration **does not replace** server-side session expiration checks.

When deleting a cookie, use the **exact same name and Domain/Path scope** as when it was set, with an appropriate expiration. Deleting a cookie in the browser alone does not destroy a server session; logout requires server-side invalidation by design.

## 21. Multiple Set-Cookie Headers: Never Merge with Commas

HTTP responses may set multiple cookies:

~~~http
Set-Cookie: theme=dark; Path=/; Secure
Set-Cookie: locale=vi; Path=/; Secure
~~~

**Never merge them into one header using standard comma-joining**:

~~~http
Set-Cookie: theme=dark; Path=/, locale=vi; Path=/
~~~

Because `Set-Cookie` has special syntax and handling; for instance, `Expires` contains a comma in the date:

~~~http
Set-Cookie: theme=dark; Expires=Wed, 21 Oct 2037 07:28:00 GMT; Path=/
~~~

Therefore, proxy layers, HTTP libraries, and middleware must **keep `Set-Cookie` field values separate**, never folding/joining them arbitrarily.

In Express, call `res.cookie` multiple times so the framework manages the output. In HTTP APIs using header arrays, use the proper **append/add** API when adding cookies to avoid overwriting earlier ones.

## 22. Do Not Accept `Domain` and `Path` from Clients

An API like the following is a risky design:

~~~json
{
  "cookieName": "session",
  "value": "xyz",
  "domain": "example.com",
  "path": "/"
}
~~~

If the server uses all these fields to construct `Set-Cookie`, callers are granted authority over cookie scope and even identity cookies.

Instead:

- `Domain` must be a **trusted configuration constant** or omitted to create a host-only cookie.
- `Path` must be selected by the application based on cookie type, never taken raw from queries.
- `Secure`/`HttpOnly`/`SameSite` must be determined by security policy.
- For multi-tenant/custom domains, validate the domain ↔ tenant mapping server-side with proper domain/certificate management; never accept free-form `Domain`.
- Accept only narrow business values like `theme` or `locale` and validate enums.

## 23. Express: Session Cookies with Fixed Name/Policy

Node.js/Express example:

~~~js
function issueSessionCookie(res, sessionId) {
  if (typeof sessionId !== "string" ||
      !/^[A-Za-z0-9_-]{32,128}$/.test(sessionId)) {
    throw new Error("Invalid server session token");
  }

  res.cookie("__Host-session", sessionId, {
    httpOnly: true,
    secure: true,
    sameSite: "lax",
    path: "/",
    maxAge: 2 * 60 * 60 * 1000
    // DO NOT pass domain.
  });
}
~~~

Call after the server generates a session token using a **cryptographically secure RNG** or appropriate session store:

~~~js
app.post("/login", async (req, res, next) => {
  try {
    const user = await authenticateCredentials(req.body);
    const sessionId = await sessions.createAndRotate(user.id);

    issueSessionCookie(res, sessionId);
    return res.sendStatus(204);
  } catch (error) {
    next(error);
  }
});
~~~

`authenticateCredentials` and `sessions.createAndRotate` are **business pseudocode** and must not be assumed to implement full authentication/MFA/rate limiting. Cookies set with `Secure` require running over proper HTTPS.

**Never put input passwords, usernames, or user-supplied session IDs into session cookies.** The server decides the token, lifetime, and scope.

## 24. Flask: Using `Response.set_cookie`

In Flask:

~~~python
from flask import make_response, jsonify

def make_login_response(session_token: str):
    # session_token comes from a server-side session manager;
    # never use a client-chosen string.
    response = make_response(jsonify({"ok": True}), 200)

    response.set_cookie(
        key="__Host-session",
        value=session_token,
        max_age=2 * 60 * 60,   # seconds
        secure=True,
        httponly=True,
        samesite="Lax",
        path="/"
        # Do not pass domain.
    )

    return response
~~~

Control points:

- Fixed cookie name; not taken from form/query.
- `domain` omitted to keep it host-only.
- `secure`, `httponly`, `samesite` are policy.
- `max_age` in this API uses seconds or framework-supported values; do not copy Express's millisecond unit.
- Token value is server-generated and must be verified/rotated/invalidated properly.

If the cookie is a preference rather than a session, choose `HttpOnly` based on JavaScript needs and threat model; **never change flags by accepting raw options from clients**.

## 25. Java/Spring: Using Cookie Builders

Spring Framework example with `ResponseCookie`:

~~~java
import java.time.Duration;
import org.springframework.http.HttpHeaders;
import org.springframework.http.ResponseCookie;
import org.springframework.http.ResponseEntity;

public ResponseEntity<Void> loginResponse(String serverSessionToken) {
    // serverSessionToken is generated and format-verified by the session manager.
    ResponseCookie cookie = ResponseCookie
        .from("__Host-session", serverSessionToken)
        .httpOnly(true)
        .secure(true)
        .sameSite("Lax")
        .path("/")
        .maxAge(Duration.ofHours(2))
        .build();

    return ResponseEntity.noContent()
        .header(HttpHeaders.SET_COOKIE, cookie.toString())
        .build();
}
~~~

The purpose is **using a structured builder/serializer to produce `Set-Cookie`**. The snippet emits one cookie and takes no raw input for name/domain/path. When returning **multiple** cookies, use an API that adds multiple header values rather than joining with commas.

Verify the behavior of your running Spring dependency and servlet container; do not assume all versions share identical flag validation or cookie prefix support.

## 26. Why Not Use `encodeURIComponent` on the Entire `Set-Cookie`?

Some attempt to fix it like this:

~~~js
// WRONG TARGET: encoding the entire header breaks header structure.
const encodedHeader = encodeURIComponent(
  "theme=dark; Path=/; Secure"
);
~~~

This encodes `=`, `;`, and spaces belonging to **cookie grammar**, leaving the string no longer a valid structured header.

The actual objective is:

1. Server chooses cookie name and attributes.
2. Input serves only as the **cookie value** with a clear schema.
3. Serializer encodes/validates the **value** per cookie grammar.
4. HTTP response API writes the header properly.
5. Browser stores the cookie if policy permits.

If a library encodes values using percent-encoding, that differs from URL-percent-encoding an entire header string. Never decode values multiple times when reading them back.

## 27. Reading Cookies Back: Request `Cookie` Headers Are Also Untrusted

On the next request:

~~~http
Cookie: theme=dark; __Host-session=opaque
~~~

The server must distinguish:

- Preference `theme`: parse and validate the enum when used; never assume the browser always holds the exact value the server once set.
- Session `__Host-session`: verify token/server-side record, expiry, revocation, user/account status.
- Unknown cookies: ignore or log minimally, never treat as configuration.
- Duplicate cookie names: need clear parser behavior/policy, especially for sessions.
- Never infer `Secure/HttpOnly/SameSite/Domain/Path` from the request `Cookie` header because **these attributes are not sent back alongside values**.

**Never write admin logic like `if (cookies.admin === "true")`** unless the value is signed/verified and bound to server authorization.

## 28. Signed and Encrypted Cookies Do Not Replace Schemas/Permissions

Some frameworks support signing cookies or encrypting cookie data.

- **Signatures** can help detect client tampering if secret/algorithm and implementation are sound; they do not keep the value secret.
- **Authenticated encryption** can protect contents depending on design; key management, expiry, and replay still need handling.
- Neither **prevents raw header injection** if code concatenates input into `Set-Cookie` before the serializer.
- Signed cookies can still be sent by browsers to the wrong scope if `Domain`/`Path` are misconfigured.
- Users still must not receive privileges simply from a `"role=admin"` field if the backend does not verify current policy.

When only server-side state is needed, an opaque session token generally reduces client-side data tampering and exposure risk.

## 29. Cookie Injection and XSS/CSRF Are Related Yet Distinct

| Issue | Parser / Boundary | Priority Defense |
| --- | --- | --- |
| **Set-Cookie attribute injection** | Data becomes cookie attributes | Structured cookie API, fixed policy, value schema |
| **CRLF header injection** | Data becomes new HTTP header line | Reject CR/LF, framework headers, proxy normalization |
| **Session fixation/cookie tossing** | Browser/server picks wrong cookie and session | Host-only/`__Host-`, token rotation, duplicate policy |
| **XSS** | Data becomes HTML/JS in browser | Output encoding/safe DOM, supplemental CSP |
| **CSRF** | Browser sends credentials in cross-site requests | SameSite + CSRF tokens + Origin checks per flow |
| **Authorization failure** | Caller accesses out-of-scope data/actions | Server-side permissions |
| **Open redirect** | Destination URL controlled by input | URL scheme/origin/route allowlist |

`HttpOnly` restricts JavaScript from reading cookies, yet if a site has XSS, scripts can still make requests with the browser's session privileges. `SameSite` reduces certain cross-site requests, yet does not fully replace **CSRF protection** or server-side permission checks.

## 30. HTTP/1.1, HTTP/2, HTTP/3, and Reverse Proxies

CRLF acts as a line boundary in **HTTP/1.x text serialization**. HTTP/2 and HTTP/3 use different header representations, so one should not state "adding CRLF will always create a new header" as a universal conclusion.

However, a real system may traverse:

~~~text
Browser HTTP/2
  → CDN/edge
  → HTTP/1.1 reverse proxy
  → application framework
  → servlet/HTTP adapter
~~~

Points to test:

- Does the framework reject CR/LF/control characters in header values?
- Does the proxy automatically rewrite, merge, or reserialize `Set-Cookie`?
- How does the HTTP/2 → HTTP/1.x gateway handle malformed values?
- Are headers **folded/comma-joined**?
- Does the caching layer cache `Set-Cookie` or responses containing private state unintentionally?
- Do custom middlewares alter response headers after the serializer?

**Do not conclude "with HTTP/2, no CRLF review is needed."** Examine the actual infrastructure and dependencies, while avoiding claiming a single payload works across every server.

## 31. Caches, CDNs, and Cookie Scope

Cookie injection can become more severe if response/caching policies are flawed:

- Personalized responses or `Set-Cookie` stored in a shared cache.
- CDN fails to exclude cookie/session responses from caching per policy.
- Multiple tenants share the same cache key or lack user/session differentiation.
- Reverse proxy modifies or retains unwanted `Set-Cookie` headers.
- Browsers receive another account/tenant's cookie via a cached response.

Controls:

1. Identify which responses are private and configure `Cache-Control` appropriately.
2. Never cache content containing session-specific `Set-Cookie` in a shared cache without a verified design.
3. Verify CDN behavior regarding `Set-Cookie`, cache keys, cookies, and header forwarding.
4. Do not place tokens in queries or logs unnecessarily.
5. Test with two accounts/tenants and varied cache warming.

This is a **cache/authorization boundary**, not solved simply by escaping cookie values.

## 32. Do Not Arbitrarily Send `Set-Cookie` to Logs or Error Responses

Cookie headers can contain session IDs or preferences. Use appropriate logging:

- **Never log raw session tokens, `Set-Cookie`, or `Cookie` headers** in default telemetry.
- Redact tokens and limit input size before logging.
- Never return stack traces containing header values to the browser.
- To debug cookies, log **cookie name and policy state** (`Secure`/`HttpOnly`/`SameSite`) without logging the value.
- Never echo raw cookie values from requests into error responses or debug pages.
- For proxy observability, check that header redaction applies to both upstream and downstream logs.

Even a strong session token can be exposed if logs or tracing retain its raw value.

## 33. Unit Tests: Enum Values and Fixed Security Policy

One way to test defenses at the business layer:

~~~js
const test = require("node:test");
const assert = require("node:assert/strict");

const THEMES = new Set(["light", "dark", "system"]);

function validateTheme(input) {
  if (typeof input !== "string" || !THEMES.has(input)) {
    throw new Error("Unsupported theme");
  }
  return input;
}

test("accepts valid theme enum", () => {
  assert.equal(validateTheme("dark"), "dark");
});

test("rejects strings resembling cookie syntax", () => {
  for (const value of [
    "dark; Path=/",
    "dark; SameSite=None",
    "dark; Domain=example.com",
    "dark\r\nX-Demo: extra",
    "dark\nmore",
    "dark=light",
    "dark,other=1",
    "dark mode",
    "%0d%0aSet-Cookie:%20other=1"
  ]) {
    assert.throws(() => validateTheme(value));
  }
});

test("rejects non-string types", () => {
  for (const value of [null, 123, {}, [], true]) {
    assert.throws(() => validateTheme(value));
  }
});
~~~

This test proves the **input enum is locked down**, though it does not verify that the response serializer built the header properly. For user input that may contain raw text, cookie value encoding/size tests against the real serializer are needed.

## 34. Integration Tests: Checking `Set-Cookie` in Responses

An API-level HTTP test should verify:

1. Cookie name is exact literal `theme` or `__Host-session`.
2. `Path`, `Secure`, `HttpOnly`, `SameSite` match each cookie type's policy.
3. Session cookies have **no `Domain`** when applying host-only/`__Host-`.
4. User-supplied semicolons cannot create extra attributes.
5. User-supplied CR/LF cannot emit an `X-Demo` header or a second cookie.
6. Multiple `Set-Cookie` values are not comma-joined.
7. No unintended duplicate session cookies exist.
8. No cookies are set in the response when validation fails.
9. `Max-Age`/`Expires` use the right units/lifetimes.
10. Logout clears cookies with matching name/scope and destroys the server-side session.

Test pseudocode with Express/Supertest:

~~~js
const request = require("supertest");

test("theme cookie accepts only enum and preserves flags", async () => {
  const response = await request(app)
    .post("/preferences")
    .send({ theme: "dark" })
    .expect(204);

  const cookies = response.headers["set-cookie"] || [];
  assert.equal(cookies.length, 1);
  assert.match(cookies[0], /^theme=dark;/);
  assert.match(cookies[0], /;\s*Path=\//i);
  assert.match(cookies[0], /;\s*Secure/i);
  assert.match(cookies[0], /;\s*SameSite=Lax/i);
});

test("cookie attribute syntax in input is rejected", async () => {
  const response = await request(app)
    .post("/preferences")
    .send({ theme: "dark; Domain=example.com" })
    .expect(400);

  assert.equal(
    (response.headers["set-cookie"] || []).length,
    0
  );
});
~~~

The example assumes `app` is configured and tested in an HTTPS-compatible environment; test clients can still observe headers even when browsers would not store `Secure` cookies over an HTTP test environment.

## 35. Browser Tests: Domain, Path, Prefixes, and Duplicate Names

Unit tests do not fully simulate browser cookie stores. A browser-level test can use **team-controlled test hosts**, HTTPS, and isolated profiles:

~~~text
Main host:        app.test.example
Sibling test:     sibling.test.example
Session cookie:   __Host-session
Preference cookie: theme
~~~

Scenario:

1. Main app sets `__Host-session` with `Secure`, `Path=/`, no `Domain`.
2. Sibling tries to set a cookie with the same name and `Domain=test.example` — prefix-supporting browsers must reject the prefix-violating variant.
3. Sibling sets an ordinary cookie with `Domain=test.example`; observe requests to the app host and duplicate-name handling.
4. Check `HttpOnly`: scripts in the document cannot read the session token via `document.cookie`.
5. Check `Secure` and `SameSite` across relevant navigations/requests.
6. Check Path variants and cookie order handled by the server parser.
7. After login, session ID is rotated; the old session is no longer valid.
8. After logout, both browser cookie and server session are properly invalidated.

**Never test cookie tossing on domains outside your management authority**. Use authorized environments and synthetic tokens.

## 36. Set-Cookie Injection Test Matrix

| Category | Case | Expectation |
| --- | --- | --- |
| Header CRLF | Value contains `\r\n` | Does not create new response header |
| Header newline | Lone `\n` or `\r` | Rejected/serialized properly, no splitting |
| Percent-encoded CRLF | `%0D%0A` in input | Not decoded and injected raw into headers |
| Attribute delimiter | `dark; Domain=...` | Does not alter `Domain` attribute |
| Attribute delimiter | `dark; SameSite=None` | Does not alter `SameSite` policy |
| Cookie name | User requests `session` | That cookie is not written |
| Value type | Object/array/null | Rejected per schema |
| Unicode value | `Bình` | Validated/serialized per contract |
| Equals | `a=b` | Does not break syntax |
| Quotes | `"value"` | Does not break value/attribute boundary |
| Cookie size | Oversized value | Rejected per limit |
| Domain | Session has no `Domain` | Host-only |
| Path | Session `Path=/` | Matches prefix policy |
| Prefix | `__Host-` missing `Secure`/`Path` | Browser rejects misconfigured cookie |
| Secure | Production HTTPS | Not sent over insecure connections per policy |
| HttpOnly | Session | Unreadable via `document.cookie` |
| SameSite | Strict/Lax/None | Fits flow and CSRF policy |
| Multiple headers | Two cookies in one response | Two separate `Set-Cookie` field values |
| Duplicate names | Cookies with differing Path/Domain | Parser has consistent policy |
| Session fixation | Login from unauthenticated session | Regenerate ID |
| Logout | Clear cookie + revoke token | Old session no longer accepted |
| Proxy | HTTP/2 ↔ HTTP/1.x gateway | No unintended header emitted |
| Cache | Private response with `Set-Cookie` | Not leaked via shared cache |
| Multi-tenant | User A receives B's cookie/token | Must never occur |
| Malformed input | Control chars, encoded delimiters | Fail closed |

Tests must check **behavior**, not just "does not return HTTP 500."

## 37. Code Review: Tracing Source → Header Sink

Patterns to look for:

| Code Pattern | Review Question |
| --- | --- |
| `setHeader("Set-Cookie", "name=" + value)` | Does raw input enter cookie grammar? |
| `headers.append("Set-Cookie", rawString)` | Where does the string come from, and is it serialized properly? |
| `res.cookie(req.query.name, ...)` | Does the client have authority to pick cookie names? |
| `res.cookie("session", req.body.sessionId)` | Is the session ID server-generated? |
| `domain: req.body.domain` | Is the client expanding cookie scope? |
| `sameSite: req.body.sameSite` | Is CSRF protection chosen by input? |
| `path: req.query.path` | Can scope be altered arbitrarily? |
| `Max-Age: userValue` | Is lifetime type/range-validated? |
| Multiple `Set-Cookie` joined with `join(",")` | Does that corrupt syntax with `Expires`? |
| Cookie parser reading `session` | What happens if two cookies share the name? |
| Login without rotating ID | Could session fixation happen? |
| Client checks admin state from unsigned cookie | Is server-side authorization missing? |
| Custom proxy rewrite of `Set-Cookie` | Are header separation/flags preserved? |
| Logging all response headers | Could session tokens leak? |

The starting point is **untrusted data**, yet you must trace through to the **header serializer/browser cookie store** and the **server cookie parser on the next request**. A flaw can manifest on a later round-trip once cookies are stored or names collide.

## 38. Common Mistakes

1. **"We blocked CRLF so Set-Cookie injection is impossible."** `;` can still alter attributes when manually concatenating values into headers.
2. **"Node/Flask already reject CRLF so skip validation."** Frameworks do not replace schemas, names, scope, and session policy.
3. **"Cookies come from the server, so request `Cookie` headers are trustworthy."** Clients can craft or modify `Cookie` headers.
4. **"Adding `HttpOnly` prevents XSS."** `HttpOnly` reduces JS reading cookies, but does not stop malicious scripts from sending same-origin requests.
5. **"`SameSite=Lax` blocks all CSRF."** SameSite is site-scoped with browser exceptions; CSRF/Origin checks are still needed per flow.
6. **"`Path=/admin` isolates the admin area."** Path is not an access-control boundary.
7. **"`Domain=.example.com` is safer than `Domain=example.com`."** The leading dot provides no security protection.
8. **"With `Secure`, subdomains can't affect cookies."** `Secure` does not prevent cookie name collisions or Domain scope sharing.
9. **"Browsers always pick the first cookie."** Duplicate-name ordering is not a security contract.
10. **"A session ID from a cookie can be reused after login."** Must regenerate/rotate and invalidate on privilege change.
11. **"All `Set-Cookie` headers can be merged with commas."** `Set-Cookie` is special; `Expires` dates even contain commas.
12. **"Percent-encoding the whole header is safe."** That encodes the header syntax itself, missing the goal.
13. **"Signed cookie values eliminate header injection."** Signatures protect value integrity per design, not header serialization.
14. **"Cookie prefixes replace authorization."** Prefixes restrict browser scope, not business permissions.
15. **"HTTP/2 has no CRLF so infrastructure can't have header injection."** Protocol-translating gateways/proxies still need testing.
16. **"Test only header strings, no need for browsers."** Domain, Path, HttpOnly, SameSite, prefixes, and duplicate behavior need browser tests.
17. **"Deleting the cookie is enough for logout."** Still-valid server sessions/tokens could be reused.
18. **"All internal subdomains have equal trust."** A compromised sibling subdomain can affect shared scope.

## 39. Self-Practice Scenarios

**Scenario A — Theme concatenated into `Set-Cookie`.** Backend accepts raw `theme` and concatenates `Set-Cookie: theme=<input>; Path=/`.

*Analysis:* Data is concatenated into cookie grammar. Use enum validation and the framework's cookie API.

**Scenario B — CRLF in value.** Test sends a value containing `\r\nX-Demo: extra`.

*Analysis:* On weak stacks this can cause response header splitting. Modern frameworks typically reject; test the entire stack and never let raw values enter headers.

**Scenario C — No CRLF, but contains a semicolon.** Input `dark; SameSite=None` is manually concatenated.

*Analysis:* Potential cookie attribute injection; blocking CRLF does not fix the root cause.

**Scenario D — Admin chooses Domain.** Internal endpoint accepts `domain` from a request to create a session cookie.

*Analysis:* User/admin content does not imply permission to configure cookie scope. Domain must come from trusted config and server-side mapping.

**Scenario E — Sibling subdomain sets a session cookie.** An app and a widget share a parent domain; the app server reads duplicate-named cookies.

*Analysis:* Risk of cookie tossing/collision. Use host-only/`__Host-`, token validation, duplicate policy, and origin separation where needed.

**Scenario F — Login without changing session ID.** User transitions from anonymous to authenticated while keeping the same ID.

*Analysis:* Session fixation risk. Regenerate ID on login or privilege escalation, and revoke the old session.

**Scenario G — `HttpOnly` is enabled.** Team concludes the page is immune to XSS.

*Analysis:* No. `HttpOnly` partially protects cookie reading from JS, but does not replace output encoding or CSP/CSRF policies.

**Scenario H — `SameSite=None`.** A cross-site widget requires cookies and the developer disables all CSRF checks.

*Analysis:* `SameSite=None` is not a permission model; `Secure`, browser privacy constraints, and flow-appropriate CSRF/authorization checks are required.

**Scenario I — Proxy merges two `Set-Cookie` headers.** Response contains `Expires=Wed, ...` and middleware runs `join(",")`.

*Analysis:* Can break header semantics. Keep multiple `Set-Cookie` values separate.

**Scenario J — Logout only deletes browser cookies.** Session token remains valid on the server.

*Analysis:* Anyone holding the old token can reuse it without proper revocation/expiry. Logout must manage server session lifecycle.

**Scenario K — Client sends `Cookie: admin=true`.** Backend trusts this as admin permission.

*Analysis:* Request cookies are client-controlled data. Permissions must be verified from session and backend policy.

**Scenario L — Response with `Set-Cookie` is stored in a shared cache.** One user receives another user's session cookie after a cache hit.

*Analysis:* Serious cache isolation and session disclosure bug. Requires cache policy, variance, and multi-user tests.

## 40. Final Checklist

- [ ] Distinguished `Set-Cookie` response from `Cookie` request.
- [ ] Cookie name is a **server-side literal/allowlist**, never taken raw from clients.
- [ ] Cookie value has a schema/enum or server-generated token, not client-defined syntax.
- [ ] Never manually concatenated raw input into `Set-Cookie` header strings.
- [ ] Used maintained cookie serializers/framework APIs and HTTP header validation.
- [ ] Checked CR, LF, CRLF, control chars, `;`, `=`, quotes, and Unicode.
- [ ] Never decoded percent-encoded user input and placed it straight into raw headers.
- [ ] Cookie attributes `Domain/Path/Secure/HttpOnly/SameSite/Max-Age/Expires` are decided by server policy.
- [ ] Session cookies are host-only where appropriate; considered `__Host-` with `Secure`, `Path=/`, no `Domain`.
- [ ] Did not use `Path` as an isolation permission between same-origin apps.
- [ ] Evaluated `Domain` scope and trust level of sibling subdomains.
- [ ] Prevented cookie tossing/duplicate-name ambiguity from making the server read the wrong token.
- [ ] Server-generated session IDs have sufficient entropy, rotate on login/escalation, and revoke on logout.
- [ ] Server verifies session tokens and authorization rather than trusting raw `Cookie` headers.
- [ ] `HttpOnly`, `Secure`, and `SameSite` chosen per flow and tested in browsers.
- [ ] `SameSite` does not replace CSRF protections/Origin checks for sensitive actions.
- [ ] Multiple `Set-Cookie` headers remain separate rather than joined into a comma-separated string.
- [ ] `Max-Age`/`Expires` and framework-specific time units verified accurately.
- [ ] Cookie deletion uses matching name/Domain/Path and server-side invalidation.
- [ ] HTTP/1.x, HTTP/2/3, and proxy/gateway header behavior tested against real infrastructure.
- [ ] Responses containing session cookies are not improperly cached by CDNs/shared caches.
- [ ] Logs/tracing/error responses do not leak session values or raw cookie headers.
- [ ] Schema unit tests and real-header integration tests exist.
- [ ] Browser tests cover `__Host-`, Domain/Path, SameSite, duplicate names, and login sessions.
- [ ] Cross-tenant/cross-user permission tests run independently of cookie serialization.

## 41. Key Takeaways

- **Set-Cookie injection** happens when untrusted data is interpreted as **HTTP response header syntax or cookie attributes** instead of remaining strictly a value.
- **CRLF response splitting** and **semicolon/attribute injection** are distinct boundaries: blocking one does not automatically block the other.
- The primary solution is **fixed cookie names/policies, value schemas or server-generated tokens, framework serializers, and header validation**; never concatenate raw `Set-Cookie` strings.
- **Domain, Path, and duplicate cookie names** can enable cookie tossing; host-only/`__Host-` reduces some risks, yet **does not replace session validation and authorization**.
- **Secure, HttpOnly, and SameSite** address distinct threats; no single flag replaces XSS prevention, CSRF controls, or server-side access control.
- **Session fixation** requires lifecycle management: rotate IDs on login/privilege change, invalidate on logout, and never trust client-chosen session IDs.
- Tests must cover the **header serializer, HTTP/proxy stack, browser cookie store, server cookie parser, and session lifecycle**, not just one input string.
