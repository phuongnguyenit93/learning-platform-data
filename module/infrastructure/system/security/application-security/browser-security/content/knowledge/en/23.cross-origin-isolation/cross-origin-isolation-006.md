# Cross-Origin Resource Policy

## 1. Why Do Browsers Need Cross-Origin Resource Policy?

A web page can request resources from another origin: images, fonts, scripts, stylesheets, videos, documents, or data. The Same-Origin Policy (SOP) restricts JavaScript from directly reading responses and DOM from another origin, yet browsers still permit many types of cross-origin resources to be embedded or loaded under certain modes.

This creates a distinct risk: a malicious page can attempt to load resources from another website using requests whose responses JavaScript is not permitted to read. In certain scenarios, loading the resource can still leak information through side channels or exploit browser behavior. **Cross-Origin Resource Policy (CORP)** enables the resource owner to explicitly specify which origins/sites are permitted to embed that resource in `no-cors` cross-origin requests.

CORP is a **response header** returned by the resource server. The browser reads the header and decides whether to allow a cross-origin document to use the response in the current request context.

For example, a server may return:

```http
Cross-Origin-Resource-Policy: same-origin
```

This indicates the resource may only be used by same-origin documents in situations where CORP applies. A page on another origin cannot simply embed that resource using a `no-cors` request.

CORP is part of the cross-origin isolation ecosystem, alongside CORS, COEP, and COOP. These mechanisms have different objectives and places of enforcement. Understanding the exact role of each header helps deploy policies that protect resources without breaking legitimate embedding flows.

### Learning Outcomes

After this lesson, learners will be able to:

1. Explain the purpose of Cross-Origin Resource Policy and its place in the browser.
2. Distinguish `same-origin`, `same-site`, and `cross-origin`.
3. Identify `no-cors` requests and CORP's role for embedded resources.
4. Distinguish CORP from CORS, COEP, and COOP.
5. Choose an appropriate policy for private resources, resources shared within a site, and public resources.
6. Understand how CORP works with COEP when enabling cross-origin isolation.
7. Inspect headers and diagnose resource loading errors in DevTools.

## 2. What Does CORP Protect?

### 2.1. SOP Does Not Mean Blocking All Cross-Origin Requests

Browsers usually allow pages to load certain cross-origin resources, even though JavaScript cannot arbitrarily read responses. For example, a page can display an image from another origin using an `img` element. A classic script can be loaded via `script src`, subject to server and browser policies.

This means:

- Cross-origin requests can be sent.
- The browser can use the response for a specific purpose, such as decoding and rendering an image.
- JavaScript generally cannot read the response content of a no-cors request.
- Not being able to read the response does not eliminate every cross-origin data leak risk.

CORP lets the resource server restrict the browser's use of the response in cross-origin no-cors requests. A key goal is reducing the ability of another site to embed sensitive resources and infer information through browser side effects.

### 2.2. Request Mode Is a Key Detail

The Fetch API has request modes such as same-origin, cors, and no-cors.

| Mode | General behavior | Relationship with CORP |
| --- | --- | --- |
| same-origin | Request may only be sent to the same origin; cross-origin is blocked | Not a cross-origin loading path for CORP to authorize |
| cors | Browser uses the CORS protocol; server must allow the origin via response headers | CORS decides whether JavaScript can read the response; CORP does not replace CORS |
| no-cors | Certain cross-origin requests are permitted, but the response is restricted/opaque to JavaScript | This is the primary context where CORP restricts cross-origin resource embedding |

Many HTML elements issue no-cors requests by default when CORS mode is not enabled, such as images or classic scripts in certain cases. Exact behavior depends on resource type, the crossorigin attribute, request destination, and browser.

### 2.3. CORP Is a Policy on the Response

The resource server sends the CORP header with the response:

```http
HTTP/1.1 200 OK
Content-Type: image/png
Cross-Origin-Resource-Policy: same-origin
```

The browser checks this policy when processing applicable requests. It is not a request header declared by the client to ask for permission, nor is it a CORS preflight.

CORP does not replace authentication or authorization. If an endpoint contains private data, the server must still authenticate users and check access permissions. CORP is an additional defense layer in the browser.

CORP's scope is also bounded: it primarily governs responses to cross-origin requests in no-cors mode. It is not a network filter for all request types, does not replace CORS for cors-mode requests, and is not a policy blocking top-level navigation. Non-browser HTTP clients may also ignore this header.

## 3. Three Values of Cross-Origin-Resource-Policy

CORP has three primary values:

- same-origin
- same-site
- cross-origin

### 3.1. same-origin

```http
Cross-Origin-Resource-Policy: same-origin
```

Allows using the response in CORP-applicable contexts only when the requester shares the same origin as the resource.

Origin is defined by scheme, host, and port. Therefore:

| Requesting page | Resource | Same origin? |
| --- | --- | --- |
| https://app.example.com | https://app.example.com/avatar.png | Yes |
| https://app.example.com | https://app.example.com:8443/avatar.png | No |
| https://app.example.com | http://app.example.com/avatar.png | No |
| https://app.example.com | https://cdn.example.com/avatar.png | No |

This is typically the right choice for internal resources that have no need to be embedded from other origins, such as responses containing personal data or resources intended solely for the application itself.

### 3.2. same-site

```http
Cross-Origin-Resource-Policy: same-site
```

Allows requesters belonging to the same site as the resource, even when their origins differ, to use the resource under CORP. This value is useful when an application uses multiple subdomains sharing the same trust boundary, such as:

- https://app.example.com
- https://static.example.com
- https://media.example.com

These origins differ, yet may share the same schemeful site.

The concept of site differs from origin. In schemeful site calculation, scheme and registrable domain are the determining components; port does not participate in site comparison. Thus, two origins with different ports can be same-site, whereas http://example.com and https://example.com are different schemeful sites.

**Warning:** same-site is broader than same-origin. If a subdomain lets users upload their own content, runs untrusted applications, or is controlled by a third party, resources set to same-site could be embedded from that subdomain. Use same-site only when every origin on the same site falls within an evaluated trust boundary.

### 3.3. cross-origin

```http
Cross-Origin-Resource-Policy: cross-origin
```

Allows browsers to use the response in cross-origin requests covered by CORP. This can be an option for public resources designed to be embedded from other websites, such as public images or certain CDN assets.

cross-origin does not mean JavaScript on any origin can read the response. If a request uses CORS mode, CORS must still be configured for JavaScript to read data. CORP cross-origin simply signals that the resource does not refuse usage in CORP-governed cross-origin contexts.

### 3.4. Comparison Table

| Policy | Who is permitted under CORP? | Example usage |
| --- | --- | --- |
| same-origin | Same scheme, host, and port | Private resources of a single application |
| same-site | Same schemeful site, potentially different subdomains/ports | Subdomains within the same organization and trust boundary |
| cross-origin | Other origins also permitted in CORP contexts | Public resources intended for cross-origin embedding |

Choose the policy based on each resource's owner and purpose. Do not set cross-origin across the entire website just to fix a single image or font loading error.

## 4. CORP and CORS Solve Two Different Problems

These two headers are often confused because both contain "cross-origin", yet they serve different roles.

### 4.1. CORS: Allowing JavaScript to Read Responses

CORS (Cross-Origin Resource Sharing) is the mechanism browsers use to decide whether JavaScript is allowed to read the response of a cross-origin request. The server expresses permission via headers such as:

```http
Access-Control-Allow-Origin: https://app.example.com
```

Example JavaScript call:

```js
const response = await fetch("https://api.example.com/profile", {
  mode: "cors"
});

const profile = await response.json();
```

For JavaScript to read the response, the server must return appropriate CORS headers. Otherwise, the browser blocks script access to the response.

### 4.2. CORP: Restricting Response Usage in no-cors Requests

CORP does not grant JavaScript permission to read responses. It allows the resource server to deny embedding responses in no-cors requests from other sites/origins.

For example, an image has:

```http
Cross-Origin-Resource-Policy: same-origin
```

A page on another origin can send the image request, but the browser blocks using the response under CORP. If the response lacks CORP or has a permitting policy, the image may be displayed; JavaScript still cannot automatically read image bytes or the response body.

### 4.3. Direct Comparison

| Question | CORS | CORP |
| --- | --- | --- |
| Where is the header located? | Resource server response | Resource server response |
| Goal | Allow other origins to read responses via CORS APIs | Restrict resource embedding/usage in cross-origin no-cors requests |
| Primary checks | Access-Control-Allow-Origin and CORS headers | Cross-Origin-Resource-Policy |
| Lets JavaScript read the response? | Yes, if CORS succeeds | No |
| Do they replace each other? | No | No |

### 4.4. The crossorigin Attribute Is Not CORP

Some HTML elements support the crossorigin attribute, for example:

```html
<img src="https://cdn.example.com/photo.png" crossorigin="anonymous" alt="Photo">
<script src="https://cdn.example.com/app.js" crossorigin="anonymous"></script>
```

This attribute instructs the browser to use the appropriate CORS mode for the element's request. The server must return corresponding CORS headers. It does not require the server to send Cross-Origin-Resource-Policy, and does not replace CORP in no-cors requests.

For module scripts, CORS mode is used per module loading rules; the server must configure appropriate CORS. Do not apply classic script rules to module scripts without checking the actual request mode.
## 5. How Does CORP Work Together with COEP?

### 5.1. COEP Is the Policy of the Embedding Document

Cross-Origin-Embedder-Policy (COEP) is a response header on a document or worker, controlling whether that document is allowed to embed cross-origin resources.

A common policy:

```http
Cross-Origin-Embedder-Policy: require-corp
```

When a document uses require-corp, cross-origin resources must express permission via the appropriate mechanism:

- Requests using CORS mode: the resource must satisfy CORS.
- Requests using no-cors: the resource needs a permitting CORP, such as cross-origin or a same-site policy matching the requester.

Thus:

- CORP is the choice of the **resource server**.
- COEP is the choice of the **embedding document**.
- CORS is the protocol allowing scripts to read cross-origin responses.

### 5.2. Example of a Document Using COEP require-corp

Application page response:

```http
Cross-Origin-Embedder-Policy: require-corp
Cross-Origin-Opener-Policy: same-origin
```

Response of a public image on a CDN embedded via no-cors:

```http
Cross-Origin-Resource-Policy: cross-origin
Content-Type: image/png
```

Response of an API read by JavaScript via CORS:

```http
Access-Control-Allow-Origin: https://app.example.com
Content-Type: application/json
```

In this design, the public image opts in via CORP; the API opts in via CORS. Cross-origin resources without an appropriate opt-in mechanism may be blocked by COEP.

### 5.3. credentialless

COEP has another option:

```http
Cross-Origin-Embedder-Policy: credentialless
```

For cross-origin no-cors requests, the browser can load resources without sending credentials, instead of requiring the resource to grant permission via CORP as in require-corp. Because cookies and HTTP authentication are not sent in the normal way on these requests, resources depending on login sessions may return different content. This is a mode with specific semantics; do not interpret it as "bypassing all cross-origin checks".

CORS requests still follow CORS. Applications must verify browser support and cache/credential behavior in their deployment environment before choosing credentialless.

### 5.4. Why Is Cross-Origin Isolation Needed?

Certain timing- or memory-sensitive APIs, notably SharedArrayBuffer in modern browsers, require the document to be in a cross-origin isolated state. A common configuration combines:

```http
Cross-Origin-Opener-Policy: same-origin
Cross-Origin-Embedder-Policy: require-corp
```

Or COEP credentialless if appropriate. Browsers expose the property:

```js
if (crossOriginIsolated) {
  console.log("Document is cross-origin isolated");
}
```

CORP alone does not enable cross-origin isolation. It is simply one way for resources to opt in when a document enforces COEP require-corp.

## 6. Distinguishing CORP, COEP, and COOP

| Mechanism | Set on response of | Primary role |
| --- | --- | --- |
| CORP | Loaded resource | Determines whether the resource allows usage in cross-origin no-cors requests |
| COEP | Embedding document or worker | Requires cross-origin resources to opt in via CORS or CORP, depending on request mode |
| COOP | Top-level browsing context document | Separates browsing context group/opener relationships per policy |
| CORS | Resource/API called by JavaScript | Allows JavaScript to read cross-origin responses when CORS checks pass |

COOP is not a header granting permission to embed images or scripts. It controls relationships between browsing contexts, such as windows opening popups. COEP is not a header on an image requesting permission to be embedded. CORP is not CORS and does not let JavaScript read responses.

A system may need multiple headers simultaneously, but each header must be placed on the right response type and target.

## 7. Choosing a CORP Policy by Resource Type

### 7.1. Internal Resources or Private Data

For private profile avatars, session-scoped downloads, responses containing user info, or resources only the main app may embed, consider:

```http
Cross-Origin-Resource-Policy: same-origin
```

This is not an authentication mechanism. If an image URL is publicly accessible without a session, CORP does not replace endpoint protection. The server must still decide whether the user is authorized to load the resource.

### 7.2. Resources Shared Across Subdomains

If app.example.com needs to embed images from media.example.com, consider:

```http
Cross-Origin-Resource-Policy: same-site
```

Choose this only when all subdomains able to send requests belong to the same trust boundary. If there are subdomains for user-generated content, test environments, or third-party-managed services, carefully assess risks before allowing the entire same-site.

If only one origin needs permission, same-origin may be too strict; in that case consider a CORS architecture or serving resources via a separately controlled origin rather than trusting the whole site by default.

### 7.3. Public Resources

For images or resources designed to be embedded publicly across many websites, you can return:

```http
Cross-Origin-Resource-Policy: cross-origin
```

If JavaScript on another website needs to read bytes or the response body, configure CORS separately. CORP cross-origin does not automatically grant read access to fetch() in CORS mode.

### 7.4. Reference Matrix

| Resource | Initial suggested policy | Questions to verify |
| --- | --- | --- |
| Private account JSON | same-origin | Does this endpoint truly need cross-origin embedding? |
| Private avatar | same-origin | Is permission to download the image checked on the server? |
| Images shared across trusted subdomains | same-site | Do all subdomains share the same trust boundary? |
| Public images on CDN | cross-origin | Are any websites allowed to embed them? |
| API for external frontend data reading | Appropriate CORS; evaluate CORP separately | Which origins may read and are credentials needed? |
| Public fonts | Depends on loading method and consumer page COEP | Does the request use CORS or no-cors? Does the server have matching CORS/CORP? |

There is no single default CORP value suitable for all resources. Classify by privacy, embedding needs, and trust boundaries.

## 8. Configuring the Header on the Server

CORP is a response header, so configure it at the application server, reverse proxy, CDN, or storage service that actually returns the resource. Ensure the header appears on the final response received by the browser.

### 8.1. Node.js HTTP Server

```js
const http = require("node:http");

http.createServer((req, res) => {
  if (req.url === "/private/avatar.png") {
    res.writeHead(200, {
      "Content-Type": "image/png",
      "Cross-Origin-Resource-Policy": "same-origin"
    });
    // Return image bytes from storage after server-side authorization check.
    res.end(imageBytes);
    return;
  }

  res.writeHead(404);
  res.end("Not found");
}).listen(8080);
```

This is a header illustration example. In a real application, imageBytes must be read from storage and authorization must be checked before returning data.

### 8.2. Express Middleware

```js
function setCorp(policy) {
  const allowed = new Set(["same-origin", "same-site", "cross-origin"]);
  if (!allowed.has(policy)) {
    throw new Error("Invalid CORP policy");
  }

  return (_req, res, next) => {
    res.setHeader("Cross-Origin-Resource-Policy", policy);
    next();
  };
}

// Apply separately per resource group.
app.use("/private-assets", authenticate, setCorp("same-origin"), privateAssetRouter);
app.use("/public-assets", setCorp("cross-origin"), publicAssetRouter);
```

Do not attach the same policy to every route if the application serves both private and public resources. Middleware must be ordered properly and routes must not finalize responses before headers are added.

### 8.3. Nginx

Header example for a location:

```nginx
location /private-assets/ {
    add_header Cross-Origin-Resource-Policy "same-origin" always;
}
```

The always keyword ensures the header is added across multiple response statuses per Nginx configuration. Verify actual headers behind reverse proxies/CDNs as another layer may strip or overwrite headers.

### 8.4. CDN and Object Storage

If resources are served from a CDN or object storage:

- Configure appropriate response metadata or edge response headers.
- Inspect headers on both cache hits and cache misses.
- Ensure all response variants carry the intended policy.
- Do not let the CDN merge responses with differing policies under the same cache key if content/policy depends on the request.
- When changing policies, purge or version caches if stale responses are still being distributed.

## 9. Common Configuration Mistakes

### 9.1. Treating same-site as if It Were same-origin

Two subdomains on the same site can still be controlled by different teams. If one subdomain accepts untrusted content, same-site can allow internal resources to be embedded from unwanted places.

Inventory subdomains, owners, deployment pipelines, uploads, and content-hosting capabilities before choosing same-site.

### 9.2. Using cross-origin for Everything

The cross-origin header opts a resource in for cross-origin usage in CORP contexts. Setting it on responses containing private data or resources that do not need sharing removes a layer of protection.

Classify routes by purpose and choose policies individually.

### 9.3. Thinking CORP Allows JavaScript to Read Responses

CORP cross-origin does not replace CORS. A fetch() in cors mode still requires an appropriate Access-Control-Allow-Origin. A fetch() in no-cors mode still returns an opaque response to JavaScript, even if the resource is allowed to load.

### 9.4. Adding CORP Only to the Embedding Page

CORP must be returned by the **resource server**. Adding the header to the embedding HTML document does not determine the policy of images or scripts from another server.

Conversely, COEP is placed on the embedding document. Distinguish between the resource provider's headers and the consumer's headers.

### 9.5. Thinking CORP Is Authentication

CORP is a browser-enforced policy, not access control for all clients. curl, mobile apps, server-to-server requests, or custom HTTP clients may not enforce CORP. Sensitive endpoints still require server-side authentication and authorization.

### 9.6. Forgetting the Resource's Request Mode

If an element switches from no-cors to CORS mode via the crossorigin attribute, requirements change: CORS headers are needed for the browser to accept the response. Do not diagnose every cross-origin error by blindly adding CORP.

Inspect request mode, destination, and response headers in DevTools before changing configurations.
## 10. Hands-On: Testing CORP Across Two Local Origins

The lab sets up two local servers:

- Application at http://127.0.0.1:8000.
- Resource server at http://127.0.0.1:8001.

Different ports create two distinct origins. The application page loads an SVG image from the resource server. We change the CORP header on the image response to observe the browser.

### 10.1. Creating the Resource Server on Port 8001

Create resource-server.js:

```js
const http = require("node:http");
const { URL } = require("node:url");

http.createServer((req, res) => {
  const url = new URL(req.url, "http://127.0.0.1:8001");

  if (url.pathname !== "/pixel.svg") {
    res.writeHead(404);
    res.end("Not found");
    return;
  }

  const allowedPolicies = new Set([
    "same-origin",
    "same-site",
    "cross-origin"
  ]);
  const corp = url.searchParams.get("corp") || "same-origin";

  if (!allowedPolicies.has(corp)) {
    res.writeHead(400);
    res.end("Invalid CORP value");
    return;
  }

  const headers = {
    "Content-Type": "image/svg+xml; charset=utf-8",
    "Cross-Origin-Resource-Policy": corp,
    "Cache-Control": "no-store"
  };

  if (url.searchParams.get("cors") === "1") {
    headers["Access-Control-Allow-Origin"] = "http://127.0.0.1:8000";
  }

  res.writeHead(200, headers);
  res.end(
    '<svg xmlns="http://www.w3.org/2000/svg" width="160" height="80">' +
    '<rect width="160" height="80" fill="#2878c8"/>' +
    '<text x="12" y="46" fill="white" font-size="16">CORP test</text>' +
    '</svg>'
  );
}).listen(8001, "127.0.0.1", () => {
  console.log("Resource server: http://127.0.0.1:8001");
});
```

### 10.2. Creating the Application Page on Port 8000

Create app-server.js:

```js
const http = require("node:http");

const html = `<!doctype html>
<meta charset="utf-8">
<title>CORP local lab</title>
<h1>Cross-Origin Resource Policy lab</h1>
<p>This page runs at 127.0.0.1:8000; resources at 127.0.0.1:8001.</p>
<img
  id="corp-image"
  src="http://127.0.0.1:8001/pixel.svg?corp=same-origin"
  alt="CORP test">
<p>
  <button id="same-origin">CORP same-origin</button>
  <button id="same-site">CORP same-site</button>
  <button id="cross-origin">CORP cross-origin</button>
</p>
<p>
  <button id="no-cors">Fetch no-cors</button>
  <button id="cors">Fetch CORS</button>
</p>
<pre id="result">Not tested yet</pre>
<script>
  const image = document.querySelector("#corp-image");
  const result = document.querySelector("#result");
  const resource = "http://127.0.0.1:8001/pixel.svg";

  document.querySelector("#same-origin").onclick = () => {
    image.src = resource + "?corp=same-origin";
  };
  document.querySelector("#same-site").onclick = () => {
    image.src = resource + "?corp=same-site";
  };
  document.querySelector("#cross-origin").onclick = () => {
    image.src = resource + "?corp=cross-origin";
  };

  document.querySelector("#no-cors").addEventListener("click", async () => {
    try {
      const response = await fetch(resource + "?corp=cross-origin", {
        mode: "no-cors"
      });
      result.textContent =
        "type=" + response.type + ", status=" + response.status;
    } catch (error) {
      result.textContent = String(error);
    }
  });

  document.querySelector("#cors").addEventListener("click", async () => {
    try {
      const response = await fetch(resource + "?corp=same-origin&cors=1", {
        mode: "cors"
      });
      result.textContent =
        "type=" + response.type + ", status=" + response.status;
    } catch (error) {
      result.textContent = String(error);
    }
  });
</script>`;

http.createServer((_req, res) => {
  res.writeHead(200, {
    "Content-Type": "text/html; charset=utf-8",
    "Cache-Control": "no-store"
  });
  res.end(html);
}).listen(8000, "127.0.0.1", () => {
  console.log("App server: http://127.0.0.1:8000");
});
```

Both files perform harmless local operations to observe browser policies. Run each file in a separate terminal:

```powershell
node resource-server.js
node app-server.js
```

Open http://127.0.0.1:8000 in a browser.

### 10.3. Observing Results

- Initially the image uses same-origin, so the browser blocks 127.0.0.1:8000 from using the response from 127.0.0.1:8001.
- Select same-site: both URLs share the same scheme and host 127.0.0.1 with different ports; they are cross-origin and same schemeful site, so the same-site policy permits the image.
- Select cross-origin: the image is allowed to be embedded cross-origin.
- Select Fetch no-cors: the response has type opaque; JavaScript cannot read the actual status/body as in a CORS response.
- Select Fetch CORS: the server sends an appropriate Access-Control-Allow-Origin so JavaScript can read the response; CORP does not replace CORS.

In DevTools → Network, select the pixel.svg request and inspect:

1. Request URL and Initiator.
2. Response header Cross-Origin-Resource-Policy.
3. Response header Access-Control-Allow-Origin when selecting CORS fetch.
4. Console message when CORP blocks the response.
5. Request mode and response type when testing fetch.

If a browser or local configuration has special site calculation rules, prioritize observing headers and same-origin/cross-origin behavior; do not infer same-site solely because two URLs look similar.

## 11. CORP and COEP Testing Matrix

| Code | Request/response | Expected outcome |
| --- | --- | --- |
| CORP-01 | no-cors cross-origin + same-origin | Browser blocks response usage |
| CORP-02 | no-cors same-origin + same-origin | Resource is used |
| CORP-03 | no-cors same-site + same-site | Resource is used |
| CORP-04 | no-cors cross-site + same-site | Browser blocks response usage |
| CORP-05 | no-cors cross-origin + cross-origin | Resource is used |
| CORP-06 | CORS mode + valid CORS headers | JavaScript reads response if other CORS checks pass |
| CORP-07 | CORS mode missing CORS headers | JavaScript cannot read response |
| CORP-08 | no-cors opaque response | JavaScript cannot read body/status like a CORS response |
| CORP-09 | COEP require-corp + no-cors resource missing opt-in | Document blocks resource |
| CORP-10 | COEP require-corp + no-cors resource with permitting CORP | Resource can be embedded |
| CORP-11 | COEP require-corp + permitted CORS resource | Resource can be loaded via CORS |
| CORP-12 | Header stripped behind CDN | Behavior differs from origin config; fix delivery layer |
| CORP-13 | Public resource with cross-origin | External websites can embed in CORP contexts |
| CORP-14 | Private endpoint relying solely on CORP | Must still have server-side authentication/authorization |

## 12. Production Deployment Process

1. **Inventory resources:** classify images, fonts, scripts, stylesheets, APIs, downloads, and personal data.
2. **Identify owners and embedding needs:** internal-only, shared within site, or public.
3. **Evaluate site boundaries:** inventory subdomains, third-party-managed hosts, user-generated content, and staging environments.
4. **Choose least-privilege policy:** prefer same-origin for internal resources; open same-site or cross-origin only when a verified need exists.
5. **Deploy on the right responses:** set CORP at the application, storage, or CDN serving the resources.
6. **Check COEP:** if the document uses require-corp, confirm all cross-origin resources opt in via CORS or CORP matching their request mode.
7. **Verify in real browsers:** confirm request modes, response headers, and Console/Network.
8. **Monitor post-release errors:** especially images, fonts, scripts, and widgets loaded from CDNs or subdomains.
9. **Review when adding subdomains/providers:** changing site boundaries can make a same-site policy broader than intended.

CORP has no Report-Only mode equivalent to CSP. To test safely, deploy on a single route or staging resource first, inspect real behavior, and monitor errors before rolling out broadly.

## 13. Common Misconceptions

| Misconception | Correct understanding |
| --- | --- |
| CORP and CORS are the same | CORP controls no-cors embedding; CORS controls JavaScript reading cross-origin responses |
| same-site is identical to same-origin | Same-site can include multiple different subdomains and ports |
| cross-origin lets all JavaScript read the response | No; CORS still governs response read access in CORS mode |
| CORP is only needed on the HTML page | CORP must be returned by the resource server |
| COEP and CORP are the same header | COEP is set on documents/workers; CORP is set on resources |
| CORP protects endpoints from all clients | Browsers enforce it; non-browser clients can ignore it |
| CORP replaces authentication | Server must still authenticate and authorize |
| Adding crossorigin enables CORP | crossorigin switches the request to CORS mode; it is not a CORP response header |
| CORP alone enables cross-origin isolation | Appropriate COOP and COEP along with other conditions are required |
| All cross-origin resources use no-cors | Request mode depends on resource type and loading attributes |

## 14. Review Questions

1. What is CORP, and is it sent on the request or response side?
2. How do the three values same-origin, same-site, and cross-origin differ?
3. Why can two subdomains be same-site yet cross-origin?
4. Which components does schemeful same-site evaluate?
5. Which request mode does CORP primarily control?
6. Why can a no-cors request still reach the server even when the browser blocks the response?
7. Does CORP cross-origin allow JavaScript to read the response body?
8. How does CORS differ from CORP in purpose?
9. Why does CORS not replace CSRF protection?
10. How does CORP work alongside COEP require-corp?
11. What role does COOP play in cross-origin isolation?
12. Why can same-site be too broad for sensitive resources?
13. Why is CORP alone insufficient to enable cross-origin isolation?
14. How can you determine whether a resource was blocked due to CORP or CORS?

**Guiding answers:** (1) A response header sent by the resource owner. (2) Same origin; same schemeful site; or any origin. (3) Origin considers scheme/host/port, whereas site is based on scheme and registrable domain. (4) Scheme and registrable domain; port is excluded. (5) no-cors. (6) CORP checks response usage in the browser, not a firewall blocking requests. (7) No. (8) CORS permits JavaScript to read responses when checks pass; CORP restricts no-cors embedding. (9) State-changing requests can still be transmitted. (10) COEP requires cross-origin resources to opt in via CORP or CORS depending on request mode. (11) COOP isolates top-level browsing contexts from cross-origin openers. (12) Different subdomains may not share the same trust level. (13) CORP is only a resource response policy; the document needs appropriate COOP/COEP and embedded resources must satisfy COEP requirements. (14) Check request mode, response headers, Console, and Network; CORS errors typically involve ACAO, while CORP involves Cross-Origin-Resource-Policy.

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

**Connection to the web security model:** CORP allows the response owner to specify whether same-origin, same-site, or any origin documents may embed a resource via no-cors. CORS remains responsible for JavaScript's permission to read responses; COEP uses CORP/CORS to control resources when building cross-origin isolation, while COOP isolates browsing contexts. Choose CORP according to each resource's actual trust boundary, set the header on the proper resource server, and continue protecting endpoints with authentication, authorization, and other security layers.
