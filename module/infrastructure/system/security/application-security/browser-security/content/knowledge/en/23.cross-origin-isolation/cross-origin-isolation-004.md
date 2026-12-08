# CORP: Controlling Resources Embedded from Other Origins

## 1. What Is CORP?

**Cross-Origin-Resource-Policy (CORP)** is an HTTP response header that allows the server owning a resource to specify which documents are permitted to embed that resource via `no-cors` requests. This header is commonly used to protect resources from unintended embedding and to support deploying **cross-origin isolation**.

A simple example: the website `https://app.example.com` serves a private image at `https://app.example.com/private/avatar.svg`. If another website embeds that image using an `img` tag, the browser can load the image in no-cors mode. The embedding website's JavaScript generally cannot read the response, yet the resource can still be used in certain contexts. The resource owner can return:

```http
Cross-Origin-Resource-Policy: same-origin
```

The browser will reject embedding the resource via a no-cors request if the requester is not same-origin with the resource.

CORP has three main values:

- `same-origin`: allows only same-origin documents to use the resource under the CORP mechanism.
- `same-site`: allows same-site documents, including cross-origin subdomains, according to the browser's schemeful same-site rules.
- `cross-origin`: allows documents from any origin to use the resource in CORP-controlled contexts.

If a response has no CORP header, CORP imposes no additional restrictions. Other mechanisms such as CORS, CSP, COEP, cookie policies, and browser resource-loading rules may still apply.

**Principle:** CORP is a policy published by the resource server to control cross-origin embedding via no-cors. It does not grant JavaScript permission to read the response, does not replace CORS, and does not replace server-side authentication/authorization.

This article belongs to the **Cross-origin isolation** chapter of the **SECURITY_APPLICATION_SECURITY_BROWSER_SECURITY** module. The topic connects CORP with SOP, CORS, COEP, COOP, CORB/ORB, XSS, and how browsers isolate resources across origins.

After this lesson, you will be able to:

- Explain the role and placement of the Cross-Origin-Resource-Policy header.
- Distinguish same-origin, same-site, and cross-origin.
- Distinguish CORP from CORS and understand the no-cors request mode.
- Understand the relationship between CORP, CORB/ORB, COEP, and COOP.
- Choose an appropriate policy for APIs, images, scripts, fonts, and CDN resources.
- Diagnose CORP errors in DevTools and response headers.
- Implement the header in Node/Express or Nginx.
- Practice verifying same-origin, same-site, and cross-origin using two local servers.

## 2. Origin and Site Are Two Different Concepts

CORP has the values `same-origin` and `same-site`. These two concepts are not synonymous.

### 2.1. Origin

An origin is typically defined by the tuple:

- Scheme: `https` or `http`.
- Host: hostname or IP address.
- Port: effective port.

For example, the following URLs are cross-origin:

```text
https://app.example.com
https://static.example.com
https://app.example.com:8443
http://app.example.com
```

Different paths do not change the origin. However, different subdomains, ports, or schemes create different origins.

### 2.2. Site and Schemeful Same-Site

The concept of site is typically based on scheme and registrable domain (eTLD+1), according to the Public Suffix List. Port does not participate in site comparison. Therefore:

| URL A | URL B | Common relationship |
|---|---|---|
| `https://app.example.com` | `https://static.example.com` | Cross-origin, same-site |
| `https://app.example.com` | `https://app.example.com:8443` | Cross-origin, same-site |
| `https://app.example.com` | `http://app.example.com` | Cross-origin and different schemeful site |
| `https://example.com` | `https://other.example.net` | Cross-origin, cross-site |

Modern browsers use the concept of **schemeful same-site** in related web policies: the scheme is also factored in. Therefore, do not assume HTTP and HTTPS on the same hostname are same-site.

IP addresses, localhost, and public suffixes have special rules when determining the registrable domain. When an exact result is needed, test with target browsers rather than inferring from hostname strings.

### 2.3. Why Is same-site Weaker Than same-origin?

Two subdomains of the same site may be operated by different teams or systems. For example:

- `app.example.com` holds account data.
- `uploads.example.com` accepts user-uploaded content.
- `marketing.example.com` runs a CMS system.
- `static.example.com` serves public assets.

If `Cross-Origin-Resource-Policy: same-site` is used, same-site subdomains may be allowed to embed the resource via no-cors. If a subdomain is compromised or hosts attacker-controlled content, the trust scope may be wider than expected.

Use `same-origin` for sensitive data requiring strict boundaries. Use `same-site` only when all origins within the same site are genuinely trusted and subdomain risks have been assessed.

## 3. Syntax and Meaning of the Three CORP Values

CORP is a **response header**. The server sends this header with the resource response:

```http
Cross-Origin-Resource-Policy: same-origin
```

### 3.1. same-origin

`same-origin` allows only requests from the same origin to use the response under CORP.

Example:

```http
HTTP/1.1 200 OK
Content-Type: image/svg+xml
Cross-Origin-Resource-Policy: same-origin
```

If `https://app.example.com` loads the image from the same origin, the request can proceed per other policies. If `https://other.example.net` embeds that image using a no-cors request, the browser blocks using the response.

This is a suitable choice for:

- Private profile avatars meant only for the main application.
- Internal documents or data not needing to be embedded from other origins.
- Resources the server wants restricted strictly to the issuing origin.

### 3.2. same-site

`same-site` allows documents on the same site, even when origins differ, to use the resource via CORP.

Example:

```text
https://app.example.com
https://cdn.example.com
```

These two addresses are cross-origin but usually share a schemeful site. If the response sets `Cross-Origin-Resource-Policy: same-site`, the browser may allow no-cors requests from same-site subdomains to use the resource.

Choose `same-site` when subdomains form a uniformly governed trust boundary. Do not use it merely because hostnames share a text suffix; browsers determine sites using schemeful site and public suffix rules, not simple string matching.

### 3.3. cross-origin

`cross-origin` allows any origin to embed the resource in contexts subject to CORP checks:

```http
Cross-Origin-Resource-Policy: cross-origin
```

This value suits public resources designed for broad embedding, such as public images or certain CDN assets.

However, `cross-origin` **does not grant CORS permission**. Another page can display the image in an `img` tag, yet JavaScript still cannot read the response body with the Fetch API unless the server permits CORS.

### 3.4. Comparison Table

| Value | Who may embed via no-cors? | Restriction level |
|---|---|---|
| `same-origin` | Same origin only | Strictest |
| `same-site` | Same schemeful site, potentially including other subdomains | Moderate |
| `cross-origin` | Any origin | Broadest |
| No header | CORP imposes no restriction | Depends on other policies |

Having no header does not mean cross-origin JavaScript can freely read the response. SOP, CORS, and other policies remain in effect.

## 4. Which Requests Does CORP Apply To?

CORP primarily protects resources when the browser processes requests with mode `no-cors`. Many resource-embedding mechanisms on the web use no-cors by default, depending on element type and attributes.

Examples:

```html
<img src="https://cdn.example.net/banner.webp" alt="Banner">
<script src="https://cdn.example.net/legacy.js"></script>
<audio src="https://cdn.example.net/audio.ogg"></audio>
```

Elements and the `crossorigin` attribute can change the request mode. Module scripts and certain other resource types use CORS mode per their own rules. Therefore, do not conclude solely from the element name; inspect the actual request mode in Network or per HTML Fetch behavior.

### 4.1. no-cors Does Not Mean No Request Is Sent

With no-cors requests, the browser may still send the request to the server. CORP is checked on the browser side when processing the response. If the policy disallows it, the browser blocks the response from being used in that context.

Therefore, CORP is not a firewall and does not guarantee the server will not receive requests. If a request can cause state changes, the server must still have CSRF protection, authentication, and proper authorization.

### 4.2. no-cors Responses Are Usually Opaque to JavaScript

Example:

```js
const response = await fetch("https://cdn.example.net/data.json", {
  mode: "no-cors"
});

console.log(response.type); // "opaque"
```

Opaque responses do not allow JavaScript to read status, headers, or body in the normal way. CORP adds a rule so the resource owner can deny embedding/consuming no-cors responses from unauthorized contexts.

Do not use `mode: "no-cors"` as a way to bypass CORS. It does not grant JavaScript permission to read the response.

### 4.3. Requests Using CORS Mode

If the application needs JavaScript to read a cross-origin response, use CORS mode and configure CORS on the server:

```js
const response = await fetch("https://api.example.net/profile", {
  mode: "cors",
  credentials: "include"
});

const profile = await response.json();
```

The server must return appropriate CORS headers. CORP does not replace that step. For a successful CORS request, the browser uses CORS rules to decide whether JavaScript may read the response; CORP focuses on no-cors requests.

## 5. How Does CORP Differ from CORS?

Both mechanisms have similar names but answer two different questions.

| Characteristic | CORP | CORS |
|---|---|---|
| Full name | Cross-Origin-Resource-Policy | Cross-Origin Resource Sharing |
| Primary header | `Cross-Origin-Resource-Policy` | `Access-Control-Allow-Origin` and related headers |
| Where published | Resource response | Resource server response |
| Goal | Restrict embedding/consuming resources via no-cors | Allow or deny JavaScript reading cross-origin responses in CORS mode |
| Typical values | same-origin, same-site, cross-origin | Specific origin or `*` in appropriate cases |
| Grants JS body read permission? | No | Yes, if CORS check succeeds |
| Do they replace each other? | No | No |

### 5.1. CORP cross-origin Is Not a CORS Wildcard

Suppose a response has:

```http
Cross-Origin-Resource-Policy: cross-origin
```

That allows any origin to use the resource via CORP-controlled no-cors requests. It does not automatically enable the following code to read the response:

```js
const response = await fetch("https://assets.example.net/private.json");
const data = await response.json();
```

If the request uses Fetch's default CORS mode and the server does not return an appropriate `Access-Control-Allow-Origin`, the browser still blocks JavaScript from reading the response.

### 5.2. CORS Read Permission Does Not Open All Embedding Types

For example, a response has:

```http
Access-Control-Allow-Origin: https://app.example.com
```

This header allows the specified origin to read the response when the request satisfies CORS. It does not automatically alter the CORP policy of a separate no-cors request.

Determine the request mode and goal:

- Need to embed a resource without JavaScript reading the body: evaluate CORP.
- Need JavaScript to read cross-origin data: configure CORS.
- Need both no-cors embedding and CORS data reading: design and test both flows.

### 5.3. Credentialed CORS

If credentials are needed, do not use `Access-Control-Allow-Origin: *`. The server must respond with a specific origin and allow credentials per CORS rules:

```http
Access-Control-Allow-Origin: https://app.example.com
Access-Control-Allow-Credentials: true
Vary: Origin
```

CORP does not replace credential controls, cookie SameSite, CSRF tokens, or server-side authorization.

## 6. CORP, CORB, and ORB

These names are often confused because all relate to restricting cross-origin resource reading.

- **CORP** is an explicit policy sent by the resource-owning server via a response header.
- **CORB (Cross-Origin Read Blocking)** is a browser mechanism, prominent in Chromium, designed to restrict certain sensitive cross-origin responses from entering no-cors contexts.
- **ORB (Opaque Response Blocking)** is a browser mechanism related to blocking suspicious opaque responses based on content type and response-analysis rules.

CORB/ORB rely on browser rules and content types to reduce data leakage risks. CORP lets the resource owner directly declare the intended embedding scope.

Do not rely on CORB/ORB as your sole security configuration. If a resource needs embedding restrictions, emit an appropriate CORP header and configure related layers.

## 7. CORP in the Cross-Origin Isolation Architecture

Cross-origin isolation allows a document to achieve a stronger isolated state in the browser, required for capabilities such as `SharedArrayBuffer` in modern browsers.

Headers typically paired together:

```http
Cross-Origin-Opener-Policy: same-origin
Cross-Origin-Embedder-Policy: require-corp
```

- **COOP** controls relationships between a top-level browsing context and other windows, helping separate browsing context groups.
- **COEP** requires a document to load cross-origin resources only when they opt in via CORS or CORP, depending on request mode and policy.
- **CORP** is placed on the resource response to allow or restrict embedding via no-cors.

### 7.1. COEP require-corp

When a document sets:

```http
Cross-Origin-Embedder-Policy: require-corp
```

the browser requires cross-origin resources to opt in. A cross-origin no-cors request typically needs a permitting CORP response; a CORS request needs to pass the CORS check.

If a CDN resource does not send an appropriate CORP or CORS header, the document may fail to load the resource and fail to achieve the cross-origin isolated state.

### 7.2. COEP credentialless

Another option in supporting browsers is:

```http
Cross-Origin-Embedder-Policy: credentialless
```

This mode alters credential handling for certain cross-origin no-cors requests, allowing certain opaque resources to load without requiring CORP in the same manner as require-corp. Requests are sent without credentials where applicable.

Credentialless is not a way to bypass all security checks. CORS mode still requires valid CORS when JavaScript wants to read responses; cookies and other policies still require evaluation.

### 7.3. Checking Cross-Origin Isolated Status

In JavaScript:

```js
console.log(window.crossOriginIsolated);
```

A value of `true` indicates the document is in the cross-origin isolated state in supporting browsers. Merely seeing headers in DevTools is insufficient; inspect the actual result, console, and loading of required resources.

CORP alone does not enable cross-origin isolation. Appropriate COOP/COEP must be configured on the document, and embedded resources must satisfy COEP's requirements.

## 8. Choosing CORP by Resource Type

You should not apply a single value across the entire website when resources have varying sensitivity levels and embedding needs.

| Resource type | Suggested policy | Reason |
|---|---|---|
| API response containing account data | same-origin | Does not need embedding from other origins |
| Private profile avatar | same-origin | Restrict embedding outside the application |
| Public image on CDN | cross-origin | Allows other websites to display the image via no-cors |
| Public font | Check CORS first; CORP depends on request mode and architecture | Fonts typically use CORS mode |
| Module script on CDN | Appropriate CORS | Module scripts use CORS fetching |
| Internal classic script | same-origin if cross-origin not needed | Limits embedding from elsewhere |
| Resource shared across trusted subdomains | same-site | Allows same-site origins to use it |

This is a starting point. Verify request modes and browser requirements for each resource type.

### 8.1. Public Images

If an image is designed to be displayed on many websites, you can return:

```http
Cross-Origin-Resource-Policy: cross-origin
```

The image still does not automatically allow scripts to read pixels after drawing onto a canvas. Same-origin/canvas tainting and CORS rules still apply.

### 8.2. APIs and Sensitive Data

For responses containing account data, prioritize:

```http
Cross-Origin-Resource-Policy: same-origin
Cache-Control: private, no-store
```

CORP reduces the chance of a response being embedded via no-cors from another origin. However, APIs must still check authentication, authorization, CSRF, and cache policies. Do not rely on CORP to stop requests from reaching the server.

### 8.3. CDN Resources

If the application uses a cross-origin CDN:

- For public images needing display only, CORP `cross-origin` may be suitable.
- For JavaScript modules, fonts, or Fetch APIs needing data access, configure proper CORS.
- Under COEP `require-corp`, ensure each cross-origin resource opts in via corresponding CORP or CORS.
- Do not use CORP `cross-origin` on private data just to avoid resource loading errors.

## 9. Configuring CORP on the Server

### 9.1. Node.js / Express

You can set the header on routes:

```js
app.get("/private/avatar.svg", (req, res) => {
  res.setHeader("Cross-Origin-Resource-Policy", "same-origin");
  res.setHeader("Cache-Control", "private, no-store");
  res.type("image/svg+xml").send(svgContent);
});

app.get("/public/banner.webp", (req, res) => {
  res.setHeader("Cross-Origin-Resource-Policy", "cross-origin");
  res.sendFile(publicBannerPath);
});
```

In real systems, set policies based on resource type and access permissions. Never let clients pass a query parameter to choose the CORP policy for a sensitive response.

Middleware can be used:

```js
function setCorp(policy) {
  const allowed = new Set(["same-origin", "same-site", "cross-origin"]);

  if (!allowed.has(policy)) {
    throw new TypeError("Invalid CORP policy");
  }

  return (req, res, next) => {
    res.setHeader("Cross-Origin-Resource-Policy", policy);
    next();
  };
}

app.use("/private-assets", setCorp("same-origin"));
app.use("/public-assets", setCorp("cross-origin"));
```

### 9.2. Nginx

Configuration example for two path groups:

```nginx
location /private-assets/ {
    add_header Cross-Origin-Resource-Policy "same-origin" always;
    add_header Cache-Control "private, no-store" always;
}

location /public-assets/ {
    add_header Cross-Origin-Resource-Policy "cross-origin" always;
}
```

The `always` keyword causes Nginx to add the header for many response statuses, not only standard success responses. Inspect the actual configuration when a proxy/CDN sits in front, as headers may be overwritten or stripped.

### 9.3. Checking Responses

Using curl:

```bash
curl -I https://app.example.com/private/avatar.svg
```

Check:

- Does the header appear on the final response?
- Are there multiple conflicting CORP values added by proxies?
- Do redirects lead to a final response with the intended policy?
- Does the CDN cache preserve the right header for the right asset?
- Do error responses accidentally leak information or lack protective headers?

CORP is a response policy; inspect the header on the exact resource response loaded by the browser.

## 10. Diagnosing CORP Errors in DevTools

When a resource fails to load:

1. Open the **Network** tab and filter by resource type.
2. Select the failed request and inspect Request URL, Initiator, Status, and Response Headers.
3. Identify the request mode if shown by DevTools; match it against the element/attribute that triggered the request.
4. Read Console for messages related to CORP or COEP.
5. Check whether the response contains `Cross-Origin-Resource-Policy` and what its value is.
6. Determine whether the requester is same-origin, same-site, or cross-site with the resource.
7. Check whether the request uses CORS mode or no-cors mode.
8. If the document has COEP `require-corp`, verify whether the resource has opted in via CORP/CORS.
9. Check redirects, cache, and the final response.
10. After fixing, re-verify across target browsers.

### 10.1. Common Scenarios

| Symptom | Possible cause | Resolution |
|---|---|---|
| Cross-origin image does not display | Resource returns inappropriate CORP `same-origin` or `same-site` | Adjust policy to match actual needs |
| Resource worked before enabling COEP but broke afterward | Cross-origin resource has not opted in | Add appropriate CORP or CORS |
| Fetch still gets CORS error despite CORP `cross-origin` | CORP does not grant JavaScript response read access | Configure `Access-Control-Allow-Origin` |
| Image loads but canvas cannot read pixels | Canvas tainted by cross-origin resource without proper CORS opt-in | Use a CORS-enabled image and configure ACAO |
| One subdomain loads, another is blocked | Cross-site or different schemeful site | Determine exact scheme/site and choose policy |
| Header exists at origin but missing via CDN | Proxy/cache overwrites or strips headers | Inspect responses at edge and origin |

## 11. Local Lab: Verifying same-origin, same-site, and cross-origin

The lab creates a parent server and an asset server on the same machine. The two servers use different ports to form two origins. We change the target hostname to compare same-site and cross-site:

- Parent: `http://127.0.0.1:8080`.
- Same-site, cross-origin asset: `http://127.0.0.1:8081`.
- Cross-site asset: `http://localhost:8081`.

Both hostnames point to loopback on the local machine. Different ports create different origins; different hostnames help create different sites for testing.

### 11.1. Creating the Server File

Create `corp-lab.mjs`:

```js
import http from "node:http";

const parentOrigin = "http://127.0.0.1:8080";

const parentHtml = [
  "<!doctype html>",
  "<html lang=\"en\">",
  "<head>",
  "  <meta charset=\"utf-8\">",
  "  <title>CORP lab</title>",
  "</head>",
  "<body>",
  "  <h1>Cross-Origin-Resource-Policy lab</h1>",
  "  <label for=\"asset-host\">Asset host:</label>",
  "  <select id=\"asset-host\">",
  "    <option value=\"127.0.0.1\">Same site, different origin</option>",
  "    <option value=\"localhost\">Different site, different origin</option>",
  "  </select>",
  "  <label for=\"corp-policy\">CORP:</label>",
  "  <select id=\"corp-policy\">",
  "    <option value=\"none\">No header</option>",
  "    <option value=\"same-origin\">same-origin</option>",
  "    <option value=\"same-site\">same-site</option>",
  "    <option value=\"cross-origin\">cross-origin</option>",
  "  </select>",
  "  <button id=\"load-image\">Load no-cors image</button>",
  "  <img id=\"preview\" alt=\"CORP result\" width=\"320\" height=\"100\">",
  "  <p id=\"status\" aria-live=\"polite\"></p>",
  "  <button id=\"test-cors\">Test CORS fetch</button>",
  "  <pre id=\"cors-result\"></pre>",
  "  <script>",
  "    const host = document.getElementById(\"asset-host\");",
  "    const policy = document.getElementById(\"corp-policy\");",
  "    const image = document.getElementById(\"preview\");",
  "    const status = document.getElementById(\"status\");",
  "    const assetUrl = () => \"http://\" + host.value + \":8081\";",
  "    document.getElementById(\"load-image\").addEventListener(\"click\", () => {",
  "      image.onload = () => { status.textContent = \"Image loaded.\"; };",
  "      image.onerror = () => { status.textContent = \"Image blocked or failed to load. Check Console/Network.\"; };",
  "      image.src = assetUrl() + \"/image.svg?corp=\" + encodeURIComponent(policy.value) + \"&t=\" + Date.now();",
  "    });",
  "    document.getElementById(\"test-cors\").addEventListener(\"click\", async () => {",
  "      const output = document.getElementById(\"cors-result\");",
  "      try {",
  "        const response = await fetch(assetUrl() + \"/data?corp=same-origin\", { mode: \"cors\" });",
  "        output.textContent = JSON.stringify(await response.json(), null, 2);",
  "      } catch (error) {",
  "        output.textContent = error.name + \": \" + error.message;",
  "      }",
  "    });",
  "  </script>",
  "</body>",
  "</html>"
].join("\n");

const parentServer = http.createServer((req, res) => {
  if (req.url !== "/" && req.url !== "/index.html") {
    res.writeHead(404).end("Not found");
    return;
  }

  res.writeHead(200, {
    "Content-Type": "text/html; charset=utf-8",
    "Cache-Control": "no-store"
  });
  res.end(parentHtml);
});

const assetServer = http.createServer((req, res) => {
  const url = new URL(req.url, "http://127.0.0.1:8081");
  const corp = url.searchParams.get("corp");
  const allowedPolicies = new Set(["same-origin", "same-site", "cross-origin"]);

  if (allowedPolicies.has(corp)) {
    res.setHeader("Cross-Origin-Resource-Policy", corp);
  }

  res.setHeader("Cache-Control", "no-store");

  if (url.pathname === "/image.svg") {
    res.writeHead(200, { "Content-Type": "image/svg+xml" });
    res.end(
      "<svg xmlns=\"http://www.w3.org/2000/svg\" width=\"320\" height=\"100\">" +
      "<rect width=\"320\" height=\"100\" fill=\"#d1fae5\"/>" +
      "<text x=\"16\" y=\"56\" font-size=\"20\">CORP image</text></svg>"
    );
    return;
  }

  if (url.pathname === "/data") {
    res.setHeader("Access-Control-Allow-Origin", parentOrigin);
    res.writeHead(200, { "Content-Type": "application/json" });
    res.end(JSON.stringify({
      ok: true,
      message: "CORS mode can read the response",
      corp: "same-origin"
    }));
    return;
  }

  res.writeHead(404).end("Not found");
});

parentServer.listen(8080, "127.0.0.1", () => {
  console.log("Parent: http://127.0.0.1:8080");
});

assetServer.listen(8081, () => {
  console.log("Assets: http://127.0.0.1:8081 or http://localhost:8081");
});
```

### 11.2. Running the Lab

In the directory containing the file:

```bash
node corp-lab.mjs
```

Open `http://127.0.0.1:8080`. Select an asset hostname and policy, then click **Load no-cors image**.

### 11.3. Expected Results

| Asset host | CORP | Expected result |
|---|---|---|
| 127.0.0.1:8081 | No header | Not blocked by CORP |
| 127.0.0.1:8081 | same-origin | Blocked because different port means different origin |
| 127.0.0.1:8081 | same-site | Permitted because same site, different origin |
| 127.0.0.1:8081 | cross-origin | Permitted |
| localhost:8081 | same-origin | Blocked |
| localhost:8081 | same-site | Blocked because cross-site in the lab |
| localhost:8081 | cross-origin | Permitted |

Results also depend on the browser, privacy policies, and how the browser determines sites for local addresses. If discrepancies occur, inspect Console and Network rather than concluding solely from the image rendering.

### 11.4. Comparing with CORS Mode

Click **Test CORS fetch**. The asset server returns:

```http
Access-Control-Allow-Origin: http://127.0.0.1:8080
Cross-Origin-Resource-Policy: same-origin
```

Fetch uses `cors` mode and the server allows the parent origin to read the response. The response has CORP `same-origin`, but the request is not `no-cors`; thus the test demonstrates that CORS and CORP address two different scenarios.

### 11.5. DevTools Observations

1. Open the **Network** tab and reload the parent.
2. Select the `image.svg` request; inspect Request URL and Response Headers.
3. Change CORP from `same-origin` to `cross-origin` and reload to observe the difference.
4. Change the asset hostname from `127.0.0.1` to `localhost` to test same-site.
5. Observe CORP errors in Console when the response is blocked.
6. Run CORS fetch and verify the JSON response is readable.
7. Try removing `Access-Control-Allow-Origin` in the asset server and confirm CORS fetch fails even when CORP is `cross-origin`.

The lab uses only local resources that you start yourself. Do not test on websites or resources outside your authorization.

## 12. CORP Deployment Checklist

Before releasing the header:

1. **Classify resources:** Public asset, private asset, API response, font, script, or media?
2. **Determine request mode:** Is the resource loaded via no-cors or CORS mode?
3. **Choose boundary:** Is `same-origin`, `same-site`, or `cross-origin` needed?
4. **Assess subdomains:** If using `same-site`, do all subdomains of the same site share the same trust boundary?
5. **Check CORS:** If JavaScript needs to read the response, are ACAO and credential policies correct?
6. **COEP:** If the document uses `require-corp`, have all cross-origin resources opted in via appropriate CORP or CORS?
7. **COOP:** If cross-origin isolation is needed, does the top-level document have an appropriate COOP?
8. **Cache/CDN:** Are headers preserved through reverse proxies, CDNs, and caches?
9. **Redirects:** Does the final response after redirects carry the right policy?
10. **Error responses:** Do error responses leak data or lack critical headers?
11. **Cookie/CSRF:** Do endpoints still have independent authentication, authorization, and CSRF protection?
12. **Regression:** Have embedded pages, canvases, fonts, module scripts, and target browsers been tested?
13. **Monitoring:** Are CORP/COEP errors monitored after deployment?

## 13. Common Misconceptions

| Misconception | Correct understanding |
|---|---|
| "CORP and CORS are the same." | CORP controls no-cors embedding; CORS controls JavaScript reading cross-origin responses. |
| "CORP cross-origin allows fetch to read data." | It does not grant CORS permission or body read access to JavaScript. |
| "same-site means same-origin." | Different subdomains or ports can be same-site yet cross-origin. |
| "No CORP means anyone can read the response." | SOP/CORS and other policies still apply. |
| "CORP stops requests from reaching the server." | The request may still be sent; the browser checks the response before letting the context use it. |
| "CORS stops all cross-origin requests." | CORS primarily controls response read permission; some requests are still sent. |
| "CORP alone enables cross-origin isolation." | COOP/COEP and policy-compliant resources are required. |
| "same-site is always safe for private resources." | Subdomains on the same site can have different trust levels. |
| "Fonts or module scripts only need CORP cross-origin." | These resource types generally require CORS mode and appropriate CORS headers. |
| "CORB/ORB replace CORP." | They are browser mechanisms distinct from explicit server-published policies. |
| "Setting CORP on the HTML page is enough for all assets." | CORP must be set on the response of each resource requiring the policy. |

## 14. Review Questions

1. What is CORP and is it sent on the request or the response side?
2. How do the three values `same-origin`, `same-site`, and `cross-origin` differ?
3. Why can two subdomains be same-site yet cross-origin?
4. Which components does schemeful same-site take into account?
5. Which request mode does CORP primarily control?
6. Why can a no-cors request still reach the server even when the browser blocks the response?
7. Does CORP `cross-origin` allow JavaScript to read the response body?
8. How does CORS differ from CORP in objective?
9. Why does CORS not replace CSRF protection?
10. How does CORP work together with COEP `require-corp`?
11. What role does COOP play in cross-origin isolation?
12. Why can `same-site` be too broad for sensitive resources?
13. Why is CORP alone insufficient to enable cross-origin isolation?
14. How do you determine whether a resource was blocked due to CORP or CORS?

**Guiding answers:** (1) A response header sent by the resource owner. (2) Same origin; same schemeful site; or any origin. (3) Origin considers scheme/host/port, whereas site is based on scheme and registrable domain. (4) Scheme and registrable domain; port is not included. (5) `no-cors`. (6) CORP checks response usage in the browser, rather than acting as a firewall blocking requests. (7) No. (8) CORS permits JavaScript to read responses when checks succeed; CORP restricts no-cors embedding. (9) State-changing requests can still be sent. (10) COEP requires cross-origin resources to opt in via CORP or CORS depending on request mode. (11) COOP isolates top-level browsing contexts from cross-origin openers. (12) Different subdomains may not share the same trust level. (13) CORP is only a policy on resource responses; the document needs appropriate COOP/COEP and embedded resources must satisfy COEP requirements. (14) Inspect request mode, response headers, Console, and Network; CORS errors generally involve ACAO, whereas CORP involves Cross-Origin-Resource-Policy.

## 15. References

- [W3C — Fetch Standard: Cross-Origin-Resource-Policy](https://fetch.spec.whatwg.org/#cross-origin-resource-policy-header): CORP definition and processing.
- [W3C — Cross-Origin Resource Policy (CORP)](https://resourcepolicy.fyi/): Overview of the policy and CORP values.
- [MDN — Cross-Origin-Resource-Policy](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Cross-Origin-Resource-Policy): Syntax, values, and browser compatibility.
- [MDN — Cross-Origin Resource Sharing (CORS)](https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/CORS): CORS requests and response headers.
- [MDN — Cross-Origin Embedder Policy (COEP)](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Cross-Origin-Embedder-Policy): require-corp, credentialless, and cross-origin isolation.
- [MDN — Cross-Origin Opener Policy (COOP)](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Cross-Origin-Opener-Policy): Isolating browsing contexts.
- [W3C — Content Security Policy Level 3](https://www.w3.org/TR/CSP3/): Resource policies and embedding relationships.
- [Chromium — CORB](https://www.chromium.org/Home/chromium-security/corb-for-developers/): Cross-Origin Read Blocking mechanism.
- [OWASP — HTML5 Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/HTML5_Security_Cheat_Sheet.html): Notes on origin boundaries and client-side data.

**Connection to the web security model:** CORP allows the response owner to specify whether same-origin, same-site, or any origin documents may embed a resource via no-cors. CORS remains responsible for JavaScript permission to read responses; COEP uses CORP/CORS to control resources when establishing cross-origin isolation, while COOP isolates browsing contexts. Choose policies according to each resource's actual trust boundary and inspect request modes rather than relying solely on hostnames.
