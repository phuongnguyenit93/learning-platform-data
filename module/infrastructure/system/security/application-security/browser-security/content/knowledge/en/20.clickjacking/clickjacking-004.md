# `frame-ancestors`: Preventing Untrusted Websites from Embedding Your Page

## Learning Objectives

After this lesson, learners can:

1. Explain how clickjacking attacks exploit embedding a page in an iframe to trick users into taking actions.
2. Configure the CSP directive **frame-ancestors** to restrict which ancestors are allowed to embed a document.
3. Distinguish `frame-ancestors` from `frame-src`, `default-src`, `X-Frame-Options`, `iframe sandbox`, and CORS.
4. Understand why every ancestor in a nested frame chain must be allowed.
5. Choose allowlists by scheme, host, and port; avoid wildcards or allowing all websites.
6. Deploy via HTTP response headers, test in a staging environment, and read errors using Chrome DevTools.

> **Context:** The Browser Security module analyzes boundaries between the browser, origin, cookies, and web applications, and practices defending against XSS, CSRF, and clickjacking with CSP, Trusted Types, and security headers. `frame-ancestors` is the anti-clickjacking mechanism on the embedded document side: it specifies which websites are allowed to act as ancestors of the current page.

## 1. How Does Clickjacking Work?

Clickjacking (UI redressing) is an attack type that makes users believe they are clicking a UI component while the actual interaction is routed to another page overlaid or aligned beneath/above a fake UI.

A common scenario:

1. The victim logs in to **https://account.example.test**; the browser holds the session cookie.
2. The user opens a website controlled by the attacker, e.g. **https://promo.attacker.test**.
3. The attacker page embeds the account page in an iframe, then aligns or makes the iframe transparent so the sensitive button sits under the spot the user intends to click.
4. The user thinks they are clicking a prize-claim button, but actually clicks the button to change email, grant permissions, or confirm an action on the account page.

Structural illustration:

```text
Attacker-controlled page
┌──────────────────────────────────────────┐
│  "Click to claim prize"                  │
│                                          │
│  [bait content / UI overlay]             │
│       ┌──────────────────────────┐       │
│       │ account page iframe      │       │
│       │ [sensitive confirm btn]  │       │
│       └──────────────────────────┘       │
└──────────────────────────────────────────┘
```

The browser may send cookies of the embedded page if cookie and browser policies permit. The attacker does not necessarily need to read the iframe's DOM or response; the goal is to get the user to perform an action in the logged-in UI.

### Why Is the Same-Origin Policy Not Enough?

The Same-Origin Policy (SOP) restricts scripts in one origin from reading data/DOM of another origin. However, SOP does not by default prohibit a page from displaying a cross-origin document in an iframe. Thus, an attacker page may not be able to read the iframe's content, yet still place the iframe in the UI to trick the user into clicking.

This is why a dedicated mechanism is needed to control **who is allowed to embed the page**.

## 2. What Is `frame-ancestors`?

**`frame-ancestors`** is a CSP directive sent in the response of the **document you want to protect**. It declares which ancestor sources are permitted to embed that document via frame contexts.

This directive controls embedding of the document via elements such as `frame`, `iframe`, `object`, `embed`, and `applet`. Specific scope for each content type is also governed by other CSP directives, such as `object-src`.

For example, an account page that should not be embedded on any website:

```http
Content-Security-Policy: frame-ancestors 'none'
```

If a product only allows an internal portal to embed the page:

```http
Content-Security-Policy: frame-ancestors https://portal.example.test
```

If the page can be opened directly or embedded within the same origin:

```http
Content-Security-Policy: frame-ancestors 'self'
```

`frame-ancestors` checks the origin of the ancestors in the browsing context tree. If any ancestor does not match the source list, the browser blocks rendering the document in the frame.

### Set the Policy on the Child's Response

Suppose:

- Parent: **https://portal.example.test**
- Child: **https://account.example.test**
- Attacker: **https://attacker.test**

The response from **account.example.test** is where you declare who is allowed to embed the account page:

```http
# Response from https://account.example.test/profile
Content-Security-Policy: frame-ancestors https://portal.example.test
```

The portal is allowed to embed the account page. The attacker website is not allowed.

If you place `frame-ancestors` in the portal's response, that policy only controls who is allowed to embed the portal itself. It does not determine whether the portal can embed the account page.

## 3. Syntax and Source Expressions

General syntax:

```http
Content-Security-Policy: frame-ancestors <source-list>
```

Commonly used source expressions:

| Source Expression | Meaning | Use Case |
| --- | --- | --- |
| `'none'` | Disallows any ancestor from embedding the document | Account, admin, or sensitive pages not needing embedding |
| `'self'` | Allows only same-origin ancestors | Applications that only embed pages within the same origin |
| `https://portal.example.test` | Allows the portal origin over HTTPS | A specific trusted parent |
| `https://*.partner.test` | Allows matching hosts under a wildcard domain | Only when all matching subdomains are inside the trust boundary |
| `https:` | Allows ancestors using HTTPS across many hosts | Very broad; usually unsuitable for sensitive pages |

The keywords `'self'` and `'none'` must have single quotes. Scheme/host sources are not placed in quotes.

### `'none'` Should Be Used Alone

If you do not want any website to embed the page, declare:

```http
Content-Security-Policy: frame-ancestors 'none'
```

Do not combine `'none'` with an allowlist expecting it to act like a deny rule:

```http
# Does not express "block everything except portal"
Content-Security-Policy: frame-ancestors 'none' https://portal.example.test
```

Declare the exact source list you want to allow:

```http
Content-Security-Policy: frame-ancestors https://portal.example.test
```

Do not use `'none'` as a deny-list alongside an allowlist.

### Exact Origin Matching

An origin consists of scheme, host, and effective port. The following sources are not equivalent:

| Declared Source | Actual Ancestor | Matches? |
| --- | --- | --- |
| `https://portal.example.test` | `https://portal.example.test` | Yes |
| `https://portal.example.test` | `http://portal.example.test` | No, different scheme |
| `https://portal.example.test` | `https://portal.example.test:8443` | No, different port |
| `https://portal.example.test` | `https://admin.example.test` | No, different host |
| `https://portal.example.test` | `https://portal.example.test.attacker.test` | No, different host |

Do not use scheme/host wildcards just to avoid configuration errors. Every allowed origin should have a clear owner and embedding purpose.

## 4. Every Ancestor in the Frame Chain Must Be Allowed

A page can be embedded across multiple nested layers:

```text
https://wrapper.example.test
        |
        v
https://portal.example.test
        |
        v
https://account.example.test
```

When `account.example.test` returns:

```http
Content-Security-Policy: frame-ancestors https://portal.example.test
```

the browser checks the entire ancestor chain of the account document. The portal matches, but the wrapper does not match. Therefore, embedding is still blocked.

If the application genuinely needs to support a multi-layer nested chain, every valid ancestor origin must be listed:

```http
Content-Security-Policy: frame-ancestors https://portal.example.test https://wrapper.example.test
```

Add the wrapper only if you have verified the product flow requires it and that website falls within the trust boundary. Do not add a broad origin merely because a current integration is failing.

### `frame-ancestors` Is Not Just a List of Immediate Parents

The directive name contains "ancestors" because browsers evaluate all ancestors, not only the immediate parent iframe. When debugging, inspect any wrapper, portal, shell, or host page generated by the integration platform.

## 5. Distinguishing `frame-ancestors` from `frame-src` and Related Mechanisms

Two commonly confused directives:

| Directive | Set in Response Of | Controls |
| --- | --- | --- |
| `frame-ancestors` | Child / embedded document | Who is allowed to embed the current document? |
| `frame-src` | Parent / embedding document | Which sources is the current document allowed to load frames from? |
| `default-src` | Current document | Fallback for many resource types when a specific directive is missing |
| `object-src` | Current document | Sources for content via `object`/`embed` |
| `form-action` | Current document | Targets to which forms are allowed to submit |

### `frame-ancestors` Does Not Fall Back to `default-src`

This is a very important point:

```http
# default-src does not replace frame-ancestors
Content-Security-Policy: default-src 'none'
```

The policy above **does not automatically forbid other websites from embedding the document**. If you want to forbid embedding, declare it explicitly:

```http
Content-Security-Policy: default-src 'none'; frame-ancestors 'none'
```

When `frame-ancestors` is absent, this directive imposes no ancestor restriction. Do not infer that `default-src 'none'` prevents clickjacking.

### CORS Does Not Replace `frame-ancestors`

CORS determines whether cross-origin JavaScript can read a response. `frame-ancestors` determines which websites are allowed to embed a document. A page may be prevented by SOP from having its DOM read by the parent while still being displayed in an iframe if the child permits it.

### `iframe sandbox` Does Not Replace `frame-ancestors`

The `sandbox` attribute on an iframe restricts certain capabilities of the inner content such as scripts, forms, popups, or top navigation depending on granted tokens. It does not decide which websites are allowed to embed your page. `frame-ancestors` is the policy on the child response to restrict ancestors.

## 6. `frame-ancestors` and `X-Frame-Options`

Before CSP, many applications used the header:

```http
X-Frame-Options: DENY
```

or:

```http
X-Frame-Options: SAMEORIGIN
```

| Header | Value | Meaning |
| --- | --- | --- |
| `X-Frame-Options` | `DENY` | Disallows rendering the page in a frame |
| `X-Frame-Options` | `SAMEORIGIN` | Allows same-origin embedding only per XFO mechanism |
| CSP `frame-ancestors` | `'none'` | Disallows any ancestor from embedding |
| CSP `frame-ancestors` | `'self'` | Allows only same-origin ancestors |
| CSP `frame-ancestors` | Origin list | Allows multiple specific origins |

`X-Frame-Options ALLOW-FROM` is deprecated and not consistently supported. When you need to allowlist multiple parents, use CSP `frame-ancestors`.

### Should Both Headers Be Sent?

CSP `frame-ancestors` is the modern mechanism and in supporting browsers will govern the framing policy; `X-Frame-Options` can be retained as a compatibility layer for older browsers. Avoid configuring two conflicting headers because behavior on older browsers may differ.

Example of an application that disallows embedding:

```http
Content-Security-Policy: frame-ancestors 'none'
X-Frame-Options: DENY
```

If an application allows an external portal to embed it, `XFO SAMEORIGIN` cannot express that portal allowlist. In that case, clearly define your target browsers and retain XFO only if its value does not break required compatibility flows.

## 7. Choosing a Policy Based on Application Needs

| Page Type | Typically Appropriate Policy | Reason |
| --- | --- | --- |
| Admin console | `frame-ancestors 'none'` | No embedding needed; reduces clickjacking |
| Account / banking page | `frame-ancestors 'none'` | Sensitive actions should not appear in external frames |
| Internal app with same-origin shell page | `frame-ancestors 'self'` | Allows only same-origin components to embed |
| Widget embedded by one portal | `frame-ancestors https://portal.example.test` | Grants permission only to the verified parent |
| Partner widget with multiple portals | List each specific HTTPS origin | Enables control and auditing per integration |

### Do Not Allow All HTTPS Ancestors

The policy:

```http
Content-Security-Policy: frame-ancestors https:
```

allows a vast number of HTTPS websites to embed the page. Attackers can also operate HTTPS websites. The HTTPS scheme only describes the transport protocol; it does not prove that a website is trustworthy.

### Be Careful with Wildcard Subdomains

The policy:

```http
Content-Security-Policy: frame-ancestors https://*.example.test
```

can cover many subdomains, including staging, preview, user-content, or legacy hosts. If a subdomain hosts user-controlled content or is taken over, allowing the entire wildcard can widen the trust boundary.

Prefer listing each exact origin:

```http
Content-Security-Policy: frame-ancestors https://portal.example.test https://embed.example.test
```

If a wildcard must be used, inventory every matching host, its owner, subdomain provisioning process, and revocation mechanism.

## 8. Deploying via HTTP Response Header

`frame-ancestors` must be sent via an HTTP response header. This directive has no effect when placed in `<meta http-equiv="Content-Security-Policy">`; it is also not supported in `Content-Security-Policy-Report-Only`.

### Nginx

Disallow embedding:

```nginx
add_header Content-Security-Policy "frame-ancestors 'none'; object-src 'none'; base-uri 'self'" always;
add_header X-Frame-Options "DENY" always;
```

Allow a specific portal:

```nginx
add_header Content-Security-Policy "frame-ancestors https://portal.example.test; object-src 'none'; base-uri 'self'" always;
```

Notes:

- `always` ensures the header appears across more response status codes.
- Check `add_header` inheritance rules between `server` and `location` blocks.
- Avoid the CDN, proxy, and application adding conflicting CSP headers.
- Verify the final response from the browser, not only by reading configuration files.

### Node.js / Express

```js
app.use((req, res, next) => {
  res.setHeader(
    "Content-Security-Policy",
    [
      "default-src 'self'",
      "frame-ancestors 'none'",
      "object-src 'none'",
      "base-uri 'self'"
    ].join("; ")
  );
  res.setHeader("X-Frame-Options", "DENY");
  next();
});
```

If certain routes need to be embedded by a portal, configure route-specific policies and a server-managed allowlist. Do not take allowed origins from query parameters or self-reported request headers.

### Java / Spring Security

Modern Spring Security configuration example:

```java
http.headers(headers -> headers
    .contentSecurityPolicy(csp -> csp
        .policyDirectives(
            "default-src 'self'; " +
            "frame-ancestors 'none'; " +
            "object-src 'none'; " +
            "base-uri 'self'"
        )
    )
);
```

If portal embedding is needed:

```java
http.headers(headers -> headers
    .contentSecurityPolicy(csp -> csp
        .policyDirectives(
            "default-src 'self'; " +
            "frame-ancestors https://portal.example.test; " +
            "object-src 'none'; base-uri 'self'"
        )
    )
);
```

Configuration APIs may vary slightly by Spring Security version. Ensure the header applies to the child page's actual response and is not overwritten by another filter/proxy.

### Why Can a `<meta>` Tag Not Be Used?

The following example does not protect the page from being embedded:

```html
<meta
  http-equiv="Content-Security-Policy"
  content="frame-ancestors 'none'">
```

Browsers only enforce `frame-ancestors` from HTTP response headers. Placing the directive in a `<meta>` tag provides no clickjacking protection.

### Why Can Report-Only Not Be Used for `frame-ancestors`?

You cannot rely on:

```http
Content-Security-Policy-Report-Only: frame-ancestors 'none'
```

to observe before enforcing. `frame-ancestors` is not supported in `Content-Security-Policy-Report-Only`, so there is no equivalent report-only mode for this directive.

Instead:

1. Inventory valid parents from integration documentation and product configuration.
2. Deploy to staging or a canary route with automated browser tests.
3. Verify real embedding flows from all allowed portals.
4. Enable the enforcing policy in production following a rollout plan and monitor application errors.

## 9. Testing with Chrome DevTools Using Two Local Origins

The lab uses two different ports to create two origins:

- Parent: **http://localhost:8080**
- Child: **http://localhost:8081**

These two URLs have different origins because their ports differ. The child will allow the specific parent to embed it.

### Create the Lab File

Create **frame-ancestors-lab.mjs**:

```js
import http from "node:http";

const parentHtml = [
  "<!doctype html>",
  '<html lang="vi">',
  '<meta charset="utf-8">',
  "<title>Parent frame lab</title>",
  "<h1>Parent: localhost:8080</h1>",
  '<iframe title="Child" src="http://localhost:8081/child" width="640" height="220"></iframe>',
  "</html>"
].join("\n");

const childHtml = [
  "<!doctype html>",
  '<html lang="vi">',
  '<meta charset="utf-8">',
  "<title>Child frame lab</title>",
  "<h2>Child: localhost:8081</h2>",
  "<p>Nếu bạn thấy dòng này, ancestor policy đã cho phép parent.</p>",
  "</html>"
].join("\n");

const parentServer = http.createServer((request, response) => {
  response.setHeader("Content-Type", "text/html; charset=utf-8");
  response.setHeader("Cache-Control", "no-store");
  response.setHeader(
    "Content-Security-Policy",
    "default-src 'self'; frame-src http://localhost:8081; object-src 'none'"
  );
  response.end(parentHtml);
});

const childServer = http.createServer((request, response) => {
  const path = new URL(request.url, "http://localhost:8081").pathname;
  response.setHeader("Content-Type", "text/html; charset=utf-8");
  response.setHeader("Cache-Control", "no-store");

  if (path !== "/child") {
    response.writeHead(404);
    response.end("Not found");
    return;
  }

  // Allow the exact parent origin on port 8080.
  response.setHeader(
    "Content-Security-Policy",
    "frame-ancestors http://localhost:8080"
  );
  response.end(childHtml);
});

parentServer.listen(8080, "127.0.0.1", () => {
  console.log("Parent: http://localhost:8080/");
});

childServer.listen(8081, "127.0.0.1", () => {
  console.log("Child:  http://localhost:8081/child");
});
```

Run **`node frame-ancestors-lab.mjs`**, then open **http://localhost:8080/**. The parent has `frame-src` allowing port 8081, and the child has `frame-ancestors` allowing port 8080. Both sides permit it, so the iframe renders.

### Experiment A — Allow the Exact Parent

1. Open DevTools → Network and enable Preserve log.
2. Load **http://localhost:8080/**.
3. Select the `/child` request on port 8081.
4. In Response Headers, confirm **`Content-Security-Policy: frame-ancestors http://localhost:8080`**.
5. Confirm the iframe renders.

### Experiment B — Block the Parent

Change the child response header to:

```js
response.setHeader(
  "Content-Security-Policy",
  "frame-ancestors 'self'"
);
```

Reload the parent. The child on port 8081 only accepts ancestors of its own origin; the parent on port 8080 has a different origin, so the browser blocks embedding. The Console displays a `frame-ancestors` violation.

### Experiment C — Test Multi-Layer Nested Ancestors

Create an additional wrapper on another origin/port, place the portal inside the wrapper's iframe, and place the account page inside the portal's iframe. Allow only the portal in the child policy; confirm that the unauthorized wrapper causes the entire embedding to fail. Then add the wrapper to the allowlist just to observe the difference, and remove the test configuration afterward.

### Experiment D — Test `<meta>` and Report-Only

1. Remove the `frame-ancestors` header on the child.
2. Try adding a meta tag `frame-ancestors 'none'`; confirm it does not block the parent.
3. Try putting the directive in `Content-Security-Policy-Report-Only`; confirm this is not a valid report-only testing approach for `frame-ancestors`.
4. Restore the enforcing HTTP response header after the lab.

### Test Matrix

| Test Case | Child Response Policy | Ancestor | Expected Result |
| --- | --- | --- | --- |
| Allowed parent | `frame-ancestors http://localhost:8080` | `http://localhost:8080` | Allowed |
| Wrong parent port | `frame-ancestors http://localhost:8080` | `http://localhost:8082` | Blocked |
| Same-origin only | `frame-ancestors 'self'` | Different origin | Blocked |
| Forbid all | `frame-ancestors 'none'` | Any origin | Blocked |
| Unauthorized nested wrapper | Allows portal only | Wrapper + portal | Blocked due to non-matching ancestor |
| Only `default-src` | `default-src 'none'` | Different origin | `frame-ancestors` imposes no restriction; check other directives separately |
| Only meta `frame-ancestors` | No header | Different origin | Meta does not protect against framing |

## 10. Reading Errors and Troubleshooting

When the browser blocks an embed, inspect the response of the **child document**:

1. Open Network and select the document request inside the iframe.
2. Inspect Response Headers and locate all `Content-Security-Policy` headers.
3. Check the source list of `frame-ancestors`.
4. Identify the origin of every ancestor in the frame chain, including wrappers and portals.
5. Compare scheme, host, and port; do not look at hostname alone.
6. Check `X-Frame-Options`, redirects, final responses, and headers added by CDN/proxies.

If a response contains multiple `Content-Security-Policy` headers, the browser enforces all policies simultaneously; an additional policy may continue to block an ancestor that another policy permits. Therefore, inspect all headers rather than stopping at the first directive you find.

| Symptom | Possible Cause | How to Verify |
| --- | --- | --- |
| Console reports `frame-ancestors` | Parent or ancestor is not in the allowlist | Check the entire ancestor chain |
| Immediate parent is allowed but still blocked | An unauthorized wrapper ancestor exists | Inspect nested frame structure |
| CSP looks right but still blocked | A second, stricter CSP header exists | View all response headers |
| Fails only in production | CDN/proxy adds CSP or production origin differs | Compare final responses across environments |
| Added meta tag with no effect | `frame-ancestors` has no effect in meta tags | Move directive into HTTP response header |
| Report-Only does not report | `frame-ancestors` does not support Report-Only | Use staging/canary and browser testing |
| Older browsers behave differently | Differences in CSP/XFO support | Test browser matrix, consider XFO compatibility |

## 11. Limitations of `frame-ancestors`

`frame-ancestors` is an essential defense layer, but it does not replace overall UI security:

- Does not prevent the page from being opened directly at the top level.
- Does not prevent phishing or social engineering occurring outside an iframe.
- Does not prevent XSS within an origin permitted to embed.
- Does not replace CSRF tokens, SameSite cookies, authentication, or authorization.
- Does not protect if the allowlist contains a compromised parent or untrusted content.
- Does not replace `iframe sandbox` when child content privileges must be restricted.

If a portal is allowed to embed a page, treat that portal as part of the trust boundary. Control XSS, user-generated content, and admin privileges on that portal. An authorized parent with XSS can still construct a UI that deceives users.

## 12. Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Setting `frame-ancestors` on the parent | Does not protect child from being embedded by other websites | Set the header on the response of the document to protect |
| Using `frame-src` to forbid others from embedding your page | Only restricts child sources the page itself loads | Use `frame-ancestors` |
| Thinking `default-src 'none'` already blocks framing | `default-src` is not a fallback for `frame-ancestors` | Declare `frame-ancestors` explicitly |
| Allowing only the immediate parent | A wrapper ancestor can still be unauthorized | Check the entire ancestor chain |
| Allowing `https:` | Any HTTPS website can embed | Allowlist specific origins |
| Allowing broad wildcard subdomains | Unintentionally trusts staging/user-content hosts | List each required origin |
| Putting directive in `<meta>` tag | Browsers ignore `frame-ancestors` in meta | Use an HTTP response header |
| Using `Content-Security-Policy-Report-Only` | Directive is not supported in Report-Only | Test enforcement on staging/canary |
| Relying solely on `X-Frame-Options ALLOW-FROM` | Deprecated value, inconsistent support | Use CSP `frame-ancestors` |
| Assuming CORS prevents clickjacking | CORS controls reading responses, not embedding rights | Combine `frame-ancestors` with other layers |
| Assuming `frame-ancestors` prevents XSS | An allowed parent can still suffer from XSS | Prevent XSS across all trusted origins |

## 13. Reinforcement Questions

**Question 1.** The account page returns `frame-ancestors 'none'`. Can an attacker website embed the account page in an iframe?

**Answer:** No. The browser blocks the account document from being embedded by any ancestor, including same-origin websites.

**Question 2.** Why must `frame-ancestors` be sent from the child page's response?

**Answer:** The embedded document itself determines which ancestors are permitted to display it. Headers on the parent control the parent itself when it is embedded, not which children are loaded.

**Question 3.** What happens if the portal is allowed, but the portal's wrapper is not allowed?

**Answer:** The browser still blocks it. Every ancestor in the frame chain must match the source list.

**Question 4.** Does `default-src 'none'` replace `frame-ancestors 'none'`?

**Answer:** No. `frame-ancestors` does not fall back to `default-src`; it must be declared separately.

**Question 5.** Can `frame-ancestors` be placed in a `<meta>` tag or Report-Only header?

**Answer:** No. This directive requires an HTTP response header and is not supported in `Content-Security-Policy-Report-Only`.

**Question 6.** Does `frame-ancestors` replace CORS?

**Answer:** No. `frame-ancestors` controls document embedding permissions; CORS controls cross-origin response reading permissions for scripts.

## 14. Summary

**`frame-ancestors`** protects documents from clickjacking by restricting which websites are allowed to embed them. Place the directive on the child's HTTP response, starting with `'none'` if embedding is unnecessary or `'self'` if only same-origin is needed. When partner portals are required, list exact origins and remember that browsers check the entire ancestor chain.

`frame-ancestors` does not fall back to `default-src`, has no effect in `<meta>` or Report-Only, and does not replace `frame-src`, CORS, `X-Frame-Options`, `sandbox`, CSRF, or XSS defenses. Test in staging with real frame chains, verify final response headers, and grant embedding permissions only to parents within your trust boundary.

## References

1. [W3C — Content Security Policy Level 3: frame-ancestors](https://www.w3.org/TR/CSP3/#directive-frame-ancestors): definition, source lists, and ancestor checks.
2. [MDN — CSP frame-ancestors](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Content-Security-Policy/frame-ancestors): syntax, examples, and deployment limitations.
3. [MDN — X-Frame-Options](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/X-Frame-Options): legacy compatibility mechanism for restricting framing.
4. [OWASP — Clickjacking Defense Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Clickjacking_Defense_Cheat_Sheet.html): threat model and clickjacking defense layers.
5. [OWASP — Content Security Policy Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Content_Security_Policy_Cheat_Sheet.html): CSP implementation and response header checks.
6. [MDN — Content-Security-Policy](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Content-Security-Policy): sending CSP via HTTP response headers.
