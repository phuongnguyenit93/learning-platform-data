# Credentialless iframe

A **credentialless iframe** is a mechanism that allows loading a document in an iframe using an **ephemeral context**, isolated from the normal cookies, network state, and storage of the embedded origin. The iframe does not reuse existing login state or stored data of that origin. The ephemeral context persists for the lifetime of the embedding top-level document; when the user navigates away or reloads the top-level page, the old context is no longer used.

This mechanism is especially useful when a page with **Cross-Origin Embedder Policy (COEP)** enabled needs to embed third-party cross-origin content that has not yet deployed COEP itself. Placing the **credentialless** attribute on the iframe lets the browser relax COEP rules for that specific iframe and load the document in a context without normal credentials/storage. In exchange, the iframe typically displays only the public or default version of the content.

A credentialless iframe does not make the document same-origin with the parent page, does not permit cross-origin DOM reading, and is not a general sandbox mechanism. Nor is it suitable for content requiring sign-in, personal data, OAuth popups, or state that must persist across page loads.

This lesson belongs to the **Iframe** chapter in the **Browser Security** module (SECURITY_APPLICATION_SECURITY_BROWSER_SECURITY). It analyzes browser boundaries, origins, cookies, and web applications; focusing on credentialless iframes, COOP/COEP, storage isolation, SOP, and verifying real-world behavior.

## 1. Learning Objectives

After this lesson, you can:

1. Explain credentialless iframes and why this mechanism creates an ephemeral context.
2. Distinguish an origin's normal cookies/storage from temporary state inside a credentialless context.
3. Describe how credentialless iframes help COEP-enabled pages embed cross-origin documents that have not opted into COEP.
4. Distinguish the iframe credentialless attribute from the Cross-Origin-Embedder-Policy: credentialless response header.
5. Explain what credentialless iframes do not change: origin, SOP, DOM read permissions, CSP, sandbox, and authorization.
6. Identify limitations such as popups, OAuth, autofill, password managers, and state loss upon leaving the page.
7. Use feature detection and check window.credentialless to determine browser behavior.
8. Practice comparing regular iframes and credentialless iframes using Node.js and DevTools.

## 2. Why are credentialless iframes needed?

Certain higher-privilege Web APIs, such as SharedArrayBuffer and high-resolution timers, can increase side-channel risks like Spectre, so browsers require pages to explicitly enable **cross-origin isolation** before using them in many scenarios.

A common configuration for a top-level page to achieve cross-origin isolation is:

~~~http
Cross-Origin-Opener-Policy: same-origin
Cross-Origin-Embedder-Policy: require-corp
~~~

COOP: same-origin separates the page's browsing context from cross-origin windows not sharing the same policy. COEP: require-corp requires embedded cross-origin resources to permit usage via CORS or Cross-Origin-Resource-Policy (CORP), depending on the request and resource type.

This can cause difficulties when a page needs to embed a third-party widget or document that does not send appropriate COEP/CORP headers. For example:

- A public guide page from another provider.
- A map or chart widget displaying only public data.
- A demo document that does not need to know whether the user is signed into the provider's website.

If that content does not require the third-party origin's existing cookies, account, or storage, it can be loaded inside a credentialless iframe. The browser creates an ephemeral context and relaxes COEP requirements for that iframe.

### 2.1. Workflow

~~~mermaid
flowchart TD
    A["Top-level page"] --> B["COOP: same-origin"]
    B --> C["COEP: require-corp"]
    C --> D{"Embed cross-origin document"}
    D -->|Document has matching COEP/CORP/CORS| E["Embed under standard COEP rules"]
    D -->|Third-party document has not opted into COEP| F{"Does content need real credentials/storage?"}
    F -->|Yes| G["Use another integration design<br/>or ask third party to opt in"]
    F -->|No| H["Set credentialless on iframe"]
    H --> I["Create ephemeral context"]
    I --> J["Do not reuse normal cookies/network state<br/>and storage of the origin"]
    J --> K["Document embedded in COEP page"]
~~~

Credentialless is an intentional choice for content that does not need personal state. Do not enable it on every iframe just to make COEP errors disappear.

## 3. What is a credentialless iframe?

A normal iframe loads a document in its browsing context and can use credentials/storage according to origin, cookie policy, and browser partitioning mechanisms. When an iframe has the credentialless attribute, the browser loads the document in a new, temporary context without accessing that origin's normal state.

Example:

~~~html
<iframe
  src="https://widget.example.com/public/embed"
  credentialless
  title="Public widget"
  width="640"
  height="360"></iframe>
~~~

In supported browsers, the document inside the iframe:

- Does not use normal cookies already stored for the document's origin.
- Does not access normal localStorage, IndexedDB, or storage of that origin.
- Uses a separate ephemeral storage/network context tied to the lifetime of the embedding top-level document.
- Can create temporary state inside this context; that state may be shared with other credentialless iframes of the same origin under the same top-level document according to the mechanism's rules.
- Loses the context when the top-level document reloads or the user navigates away.

This differs from clearing cookies or opening an incognito window. The browser creates a dedicated context for the iframe within the current page; it does not alter the user's normal profile data.

### 3.1. Credentialless does not mean stateless

The word credentialless can make learners assume the iframe has no cookies or storage at all. A more accurate understanding is that the iframe does not reuse **normal origin-bound state**. The ephemeral context can still hold its own storage for the lifetime of the top-level document.

For example, a credentialless iframe can write a value to temporary localStorage. If another same-origin credentialless iframe sits in the same top-level document tree, it can share that ephemeral context. When the top-level page reloads, a new context is created and the old value is gone.

If a credentialless document creates a child iframe, credentialless mode is inherited throughout that child iframe subtree, even if the nested iframe does not declare the attribute itself. Therefore, when integrating multi-layer widgets, evaluate nested iframes rather than checking only the first element.

### 3.2. Within what scope is state shared?

| Scenario | Origin's normal state | Ephemeral context |
| --- | --- | --- |
| Opening that origin's page directly | Accessible per cookie/storage policy | Not a credentialless context |
| Regular iframe of that origin | Can use credentials/storage if browser policy permits | No |
| Credentialless iframe | Does not reuse normal state | Has ephemeral context |
| Same-origin credentialless iframes, same top-level document | No access to normal storage | Can share ephemeral context |
| Credentialless iframe after top-level reload | Normal state remains per policy | New context; old temporary data is gone |
| Credentialless iframe after leaving page | Normal state remains per policy | Old context ends with the top-level document lifecycle |

Do not use ephemeral storage to save data that must persist long-term, sync across devices, or survive a reload.

## 4. Impact on cookies, network, and storage

### 4.1. Cookies

A credentialless iframe does not send normal cookies of the embedded origin like a signed-in iframe. Thus, third-party documents do not automatically receive the user's existing login session on that website.

Consequences:

- A widget may show a public version instead of a personal dashboard.
- A page requiring login may redirect to a login screen or return unauthenticated content.
- Cookies created in the ephemeral context do not become normal profile cookies.
- A credentialless iframe cannot be used as an anonymous way to log into an existing account.

Cookies created by the document in the ephemeral context belong only to that temporary context per browser mechanics. They do not modify the origin's normal cookie jar.

### 4.2. Network requests

Requests from a credentialless context do not reuse the origin's normal credential/network state. Third-party servers may receive requests without existing session cookies, so responses are typically public content.

Credentialless does not make network requests invisible. Servers can still receive:

- Requested URL and path.
- IP address and connection metadata provided by the browser/network.
- User-Agent or Client Hints per browser policy.
- Referer if Referrer-Policy permits sending it.
- Data explicitly passed in the URL, forms, messages, or request body.

Therefore, a credentialless iframe **is not an anonymity tool** and does not by itself eliminate tracking based on IP, URL, or fingerprinting.

### 4.3. Web Storage and IndexedDB

A credentialless iframe does not access the origin's normal storage:

- localStorage
- sessionStorage
- IndexedDB
- Other storage APIs per context and browser implementation

The browser creates separate temporary state for the context. Do not rely on ephemeral storage surviving a top-level reload or navigation to another page.

### 4.4. Cache and other stored data

Credentialless focuses on browsing context credential/network state and storage. Do not infer that every network trace or cache at every layer is cleared immediately. HTTP caches, service worker caches, DNS caches, and proxy/CDN caches follow their own rules. When evaluating privacy or sensitive data, inspect cache layers and response caching policies independently.

## 5. Relationship to COOP, COEP, and cross-origin isolation

Credentialless iframes were designed to address a COEP deployment scenario: a host page has opted into cross-origin isolation yet wants to embed cross-origin documents that have not yet sent COEP.

### 5.1. COOP

Cross-Origin-Opener-Policy controls whether a document shares a browsing context group and opener relationships with cross-origin windows. A common value used to achieve cross-origin isolation is:

~~~http
Cross-Origin-Opener-Policy: same-origin
~~~

COOP does not create ephemeral storage for iframes. It governs boundaries between browsing contexts/windows.

### 5.2. COEP

Cross-Origin-Embedder-Policy specifies conditions for a document to load and embed cross-origin resources. Two common values:

| Value | General meaning |
| --- | --- |
| require-corp | Cross-origin resources must be permitted via CORS or CORP depending on request type |
| credentialless | For certain cross-origin requests in no-CORS mode, the browser omits credentials and does not require CORP in the same way; credentialed requests still require explicit permission |

COEP can be paired with COOP to achieve cross-origin isolation. Depending on the application, other cross-origin resources still need to be inspected and configured properly.

### 5.3. What part does credentialless iframe solve?

When a top-level page has COEP, the credentialless attribute on an iframe allows the browser to load the cross-origin document in an ephemeral context and relax COEP conditions for that iframe. The child document does not need to deploy COEP just to be embedded in this flow.

That does **not** mean:

- The entire top-level page bypasses COEP.
- Other cross-origin scripts, images, workers, or fetches are automatically allowed.
- The child document gains permission to read the parent page's DOM.
- All external iframes become automatically safe.

### 5.4. crossOriginIsolated

The top-level page can check:

~~~js
console.log(window.crossOriginIsolated);
~~~

A value of true indicates the document is running in a cross-origin isolated environment under browser-supported conditions. Setting the credentialless attribute on an iframe **does not by itself make** the top-level page cross-origin isolated. The page still needs COOP/COEP configuration and must meet the associated conditions.

## 6. Distinguishing the iframe attribute from the COEP: credentialless response header

The two share a similar name yet operate at two different levels:

| Criterion | iframe credentialless | Cross-Origin-Embedder-Policy: credentialless |
| --- | --- | --- |
| Location | Boolean attribute on an iframe element | HTTP response header of a document |
| Scope | Context of the iframe and related child document tree | Document's embedder policy rules |
| Goal | Embed a cross-origin document in an ephemeral context | Allow certain cross-origin no-CORS requests without CORP by omitting credentials |
| Storage | Does not reuse the origin's normal storage inside the iframe context | Does not create an ephemeral iframe context merely because the header has this value |
| Cookies/credentials | Iframe does not reuse the origin's normal credentials | For cross-origin no-CORS requests covered by COEP credentialless, the browser omits credentials; credentialed requests require explicit permission |
| Use case | Embedding a third-party iframe that has not opted into COEP | Configuring document-level COEP for appropriate cross-origin resources |

Do not treat them as interchangeable. If the goal is embedding a third-party document not sending COEP into a COEP page, evaluate the credentialless attribute on the iframe. If the goal is the document's request policy, inspect the COEP header and the types of requests being made.

## 7. Credentialless does not replace SOP, CSP, or sandbox

### 7.1. Same-Origin Policy still applies

A credentialless iframe does not turn the child document's origin into the parent page's origin. If the parent page is https://app.example.com and the iframe loads https://widget.example.net, the two documents remain cross-origin.

SOP still restricts the parent page from reading the DOM or accessing internal data of a cross-origin iframe. Credentialless alters the credential/storage context and certain embedding conditions; it does not grant extra permissions to read cross-origin data.

### 7.2. CSP is still necessary

The parent page's CSP can still restrict which iframes load via frame-src. CSP frame-ancestors on the child document still controls who is permitted to embed that document. Credentialless does not bypass CSP directives.

Example:

~~~http
Content-Security-Policy: default-src 'self'; frame-src https://widget.example.net; object-src 'none'; base-uri 'self'
~~~

frame-src determines whether the parent page may load an iframe from that source. The credentialless attribute controls the iframe's context; the two mechanisms serve different roles.

### 7.3. iframe sandbox remains a separate mechanism

sandbox restricts capabilities of content inside the iframe, such as scripts, forms, popups, or top-level navigation depending on granted tokens. credentialless focuses on the credential/storage context and COEP embedding.

Both can be combined when appropriate:

~~~html
<iframe
  src="https://widget.example.net/embed"
  credentialless
  sandbox="allow-scripts"
  title="Public widget"></iframe>
~~~

However, verify whether the widget works when restricted by sandbox. Do not add allow-same-origin, allow-popups, or other tokens without an assessed need. Credentialless does not restrict scripts or navigation on its own like sandbox.

## 8. Product and user experience limitations

Because the iframe does not reuse normal credentials/storage, several product flows will not behave like a stateful iframe:

| Feature | Common impact |
| --- | --- |
| Public content | Suitable; the iframe can show the default version |
| Personal dashboard | Cannot use normal session cookies to customize by account |
| Cookie-based login | May prompt to sign in, yet existing normal sessions are not reused |
| OAuth popup | Unsuitable; popups opened from a credentialless iframe are handled as having noopener and do not share an opener with the iframe |
| Browser autofill | Unavailable per the documented behavior of credentialless iframes |
| Password manager | May not work inside a credentialless iframe |
| Shopping cart or persistent state | Temporary data should not be expected to survive reloads/leaving the page |
| Public/stateless widget | Generally suitable if no personal state is required |

Popups opened from a credentialless iframe are handled as having noopener: the popup does not retain a normal opener relationship with the iframe. This breaks popup/OAuth flows that rely on exchanging state via window.opener. Design a different integration flow if authentication is required.

Browser autofill and password managers are also unavailable inside credentialless iframes per the feature's documented behavior. Avoid embedding login forms or forms needing autofill inside this context.

## 9. When should it be used and when should it be avoided?

### When to consider

- Embedding public documents or widgets from third parties that do not yet support COEP.
- The top-level page requires cross-origin isolation to use APIs like SharedArrayBuffer.
- Third-party content does not need the user's existing account, cookies, history, or storage.
- Having iframe state exist only for the top-level page's lifetime is acceptable.
- Browser support and fallback behavior have been tested.

### When not to use

- Account, payment, banking, or dashboard pages requiring a user session.
- Widgets needing the provider's normal login cookies or localStorage.
- OAuth popup flows or sign-in via a new window.
- Forms requiring browser autofill/password managers.
- Content that must persist state across reloads or share state across independent visits.
- Third-party documents that could receive sensitive data via URLs or postMessage without protective design.

Credentialless does not make an untrusted third party trustworthy. Embed only content whose source and functionality have been evaluated; limit data passed to the iframe.

## 10. How to declare and check support

### 10.1. Declaring directly in HTML

~~~html
<iframe
  src="https://public-widget.example/embed"
  credentialless
  title="Public widget"
  loading="lazy"
  referrerpolicy="strict-origin"
  width="800"
  height="450"></iframe>
~~~

credentialless is a boolean attribute: presence enables it. loading and referrerpolicy are separate attributes, not part of credentialless.

### 10.2. Creating an iframe via JavaScript

Set the property before assigning src so the context applies from the initial navigation:

~~~js
function createCredentiallessFrame(container, url) {
  if (!('credentialless' in HTMLIFrameElement.prototype)) {
    throw new Error('Browser does not support credentialless iframe');
  }

  const frame = document.createElement('iframe');
  frame.credentialless = true;
  frame.title = 'Public embedded content';
  frame.loading = 'lazy';
  frame.referrerPolicy = 'strict-origin';
  frame.src = url;

  container.append(frame);
  return frame;
}
~~~

Do not set src first and then enable credentialless, because the initial navigation may have already started in an unintended context. If you need to change the attribute after a frame has loaded, recreate/re-navigate in a browser-supported way and test the result.

### 10.3. Feature detection

In the parent page:

~~~js
const supported = 'credentialless' in HTMLIFrameElement.prototype;

if (!supported) {
  console.warn('Credentialless iframe is unavailable in this browser.');
}
~~~

In the child document:

~~~js
if (window.credentialless === true) {
  console.log('Document is running in a credentialless iframe context.');
} else {
  console.log('Document is not in a credentialless iframe context.');
}
~~~

window.credentialless may be undefined in browsers that have not implemented the API. Do not treat undefined as proof that the browser applied credentialless mode.

### 10.4. Fallbacks must match product requirements

MDN documentation currently marks credentialless iframes as an experimental feature with limited availability, not yet Baseline across all mainstream browsers. Check the compatibility matrix for browsers/versions your product supports; do not infer support merely because regular iframes work.

If a browser lacks support, do not silently drop the attribute and load the iframe normally inside a COEP page. Depending on the product:

- Skip embedding the content and show a compatibility notice.
- Use an application-controlled intermediary page.
- Ask the provider to support appropriate COEP/CORP/CORS headers.
- Use another security-reviewed integration option.

If the content is only safe without credentials, falling back to a regular iframe can alter the threat model. Fail closed or require an explicit choice.

## 11. Hands-on: comparing a regular iframe and a credentialless iframe

This lab uses **Node.js 18 or later**, with no external packages. It runs two servers on the same localhost hostname on different ports:

- http://localhost:3000: parent page.
- http://localhost:3001: embedded document.

The two URLs use different ports and are thus cross-origin, yet remain same-site under the schemeful site concept. Cookies are not partitioned by port, so the lab can observe differences between a regular iframe and a credentialless iframe without relying on cross-site cookies.

The lab sets a demo cookie and a localStorage value when opening the child page directly. Then compare:

- A regular iframe can reuse the child origin's cookies/storage per browser policy.
- A credentialless iframe does not reuse that normal state and runs in an ephemeral context.
- The parent page has COOP/COEP to demonstrate embedding a child document that does not deploy COEP itself.

Cookies in the lab are dummy data and contain no real login credentials.

### 11.1. Create file credentialless-lab.mjs

~~~js
import { createServer } from 'node:http';

const seedPage =
  '<!doctype html><html lang="en"><meta charset="utf-8">' +
  '<title>Seed regular child context</title>' +
  '<h1>Child origin seed</h1>' +
  '<p id="status">Initializing demo data...</p>' +
  '<script>' +
  "localStorage.setItem('regular-context-value', 'stored-in-normal-origin');" +
  "document.querySelector('#status').textContent =" +
  "'Normal localStorage created. Demo cookie was set by the server in the response.';" +
  '</script></html>';

function childPage(requestHadCookie) {
  const cookieText = requestHadCookie ? 'Yes' : 'No';
  return '<!doctype html><html lang="en"><head><meta charset="utf-8">' +
    '<title>Child context probe</title>' +
    '<style>body{font:14px sans-serif;padding:12px;overflow-wrap:anywhere}' +
    'dt{font-weight:bold;margin-top:8px}dd{margin-left:0}</style></head><body>' +
    '<h2>Child origin probe</h2><dl>' +
    '<dt>window.credentialless</dt><dd id="credentialless"></dd>' +
    '<dt>Demo cookie present in request to server?</dt><dd>' + cookieText + '</dd>' +
    '<dt>document.cookie (demo cookie is HttpOnly)</dt><dd id="cookie"></dd>' +
    '<dt>Seeded normal localStorage?</dt><dd id="regular-storage"></dd>' +
    '<dt>Ephemeral visit counter</dt><dd id="counter"></dd></dl>' +
    '<script>' +
    "const isCredentialless = window.credentialless;" +
    "const previous = Number(localStorage.getItem('ephemeral-visit-counter') || '0');" +
    'const next = previous + 1;' +
    "localStorage.setItem('ephemeral-visit-counter', String(next));" +
    "document.querySelector('#credentialless').textContent = String(isCredentialless);" +
    "document.querySelector('#cookie').textContent = document.cookie || '(no readable cookie)';" +
    "document.querySelector('#regular-storage').textContent =" +
    "localStorage.getItem('regular-context-value') || '(not found)';" +
    "document.querySelector('#counter').textContent = String(next);" +
    '</script></body></html>';
}

const childServer = createServer((req, res) => {
  const path = new URL(req.url, 'http://localhost:3001').pathname;

  if (path === '/seed') {
    res.writeHead(200, {
      'Content-Type': 'text/html; charset=utf-8',
      'Set-Cookie': 'demo_regular=present; Path=/; HttpOnly; SameSite=Lax',
      'Cache-Control': 'no-store',
    });
    res.end(seedPage);
    return;
  }

  if (path === '/probe') {
    const cookieHeader = req.headers.cookie || '';
    const requestHadCookie =
      /(?:^|;\s*)demo_regular=present(?:;|$)/.test(cookieHeader);
    console.log('[child /probe] demo cookie sent:', requestHadCookie);

    res.writeHead(200, {
      'Content-Type': 'text/html; charset=utf-8',
      'Cache-Control': 'no-store',
    });
    res.end(childPage(requestHadCookie));
    return;
  }

  res.writeHead(404);
  res.end('Not found');
});

function parentPage(credentialless) {
  const heading = credentialless ? 'Credentialless iframe' : 'Regular iframe';
  const isolatedFrame = credentialless
    ? 'true'
    : 'false';
  const source = credentialless
    ? 'http://localhost:3001/probe'
    : 'http://localhost:3001/probe';

  return '<!doctype html><html lang="en"><head><meta charset="utf-8">' +
    '<title>' + heading + '</title>' +
    '<style>body{font:16px sans-serif;margin:24px}' +
    'iframe{width:100%;height:340px;border:2px solid #777}</style></head><body>' +
    '<h1>' + heading + '</h1>' +
    '<p>Parent crossOriginIsolated: <strong id="isolated"></strong></p>' +
    '<p id="support"></p><div id="frame-container"></div>' +
    '<p><a href="http://localhost:3000/normal">Regular iframe</a> | ' +
    '<a href="http://localhost:3000/isolated">Credentialless iframe</a> | ' +
    '<a href="http://localhost:3001/seed">Re-seed child origin data</a></p>' +
    '<script>' +
    "document.querySelector('#isolated').textContent = String(window.crossOriginIsolated);" +
    "const container = document.querySelector('#frame-container');" +
    "const support = document.querySelector('#support');" +
    'if (' + isolatedFrame + ') {' +
    "  if (!('credentialless' in HTMLIFrameElement.prototype)) {" +
    "    support.textContent = 'Browser does not support credentialless iframe; lab does not fall back to loading a regular iframe.';" +
    '  } else {' +
    "    support.textContent = 'Browser supports credentialless. Child loaded in ephemeral context.';" +
    "    const frame = document.createElement('iframe');" +
    '    frame.credentialless = true;' +
    "    frame.title = 'Credentialless child probe';" +
    '    frame.src = ' + JSON.stringify(source) + ';' +
    '    container.append(frame);' +
    '  }' +
    '} else {' +
    "  support.textContent = 'Regular iframe uses normal child origin context per browser policy.';" +
    "  const frame = document.createElement('iframe');" +
    "  frame.title = 'Normal child probe';" +
    '  frame.src = ' + JSON.stringify(source) + ';' +
    '  container.append(frame);' +
    '}' +
    '</script></body></html>';
}

createServer((req, res) => {
  const path = new URL(req.url, 'http://localhost:3000').pathname;

  if (path === '/normal') {
    res.writeHead(200, {
      'Content-Type': 'text/html; charset=utf-8',
      'Cache-Control': 'no-store',
    });
    res.end(parentPage(false));
    return;
  }

  if (path === '/isolated') {
    res.writeHead(200, {
      'Content-Type': 'text/html; charset=utf-8',
      'Cache-Control': 'no-store',
      'Cross-Origin-Opener-Policy': 'same-origin',
      'Cross-Origin-Embedder-Policy': 'require-corp',
    });
    res.end(parentPage(true));
    return;
  }

  res.writeHead(200, {
    'Content-Type': 'text/html; charset=utf-8',
    'Cache-Control': 'no-store',
  });
  res.end(
    '<!doctype html><html lang="en"><meta charset="utf-8">' +
    '<h1>Credentialless iframe lab</h1><ol>' +
    '<li>Open <a href="http://localhost:3001/seed">child /seed</a> first.</li>' +
    '<li>Then open <a href="/normal">regular iframe</a>.</li>' +
    '<li>Finally open <a href="/isolated">credentialless iframe</a>.</li>' +
    '</ol></html>'
  );
}).listen(3000, () => {
  console.log('Parent origin: http://localhost:3000');
});

childServer.listen(3001, () => {
  console.log('Child origin: http://localhost:3001');
});
~~~

### 11.2. Run and seed child origin state

Run:

~~~bash
node credentialless-lab.mjs
~~~

Open http://localhost:3001/seed directly in a tab. This page:

1. Sets the demo cookie demo_regular=present with HttpOnly and SameSite=Lax.
2. Writes regular-context-value to localStorage of the origin http://localhost:3001.

The cookie is only for observing requests; do not use passwords, session IDs, or personal data. The cookie does not set Secure because the lab runs over HTTP localhost; production must use HTTPS and Secure.

### 11.3. Observing a regular iframe

Open http://localhost:3000/normal.

In browsers that do not block the lab's same-site state:

- The child may display window.credentialless as false or a corresponding falsy value.
- The child server may log that the demo cookie was sent.
- The child can read regular-context-value from localStorage.

The two pages are cross-origin due to different ports, so the parent cannot read the iframe's DOM under SOP. However, the iframe still runs in the child origin's normal context.

### 11.4. Observing a credentialless iframe

Open http://localhost:3000/isolated.

The parent page returns:

~~~http
Cross-Origin-Opener-Policy: same-origin
Cross-Origin-Embedder-Policy: require-corp
~~~

If the browser supports credentialless iframes:

- window.crossOriginIsolated in the parent is typically true if other cross-origin isolation conditions are met.
- The child displays window.credentialless as true.
- The child server logs a request without the normal demo cookie.
- The child does not find the seeded regular-context-value in normal storage.
- The child creates ephemeral-visit-counter inside the temporary context.

Reload /isolated. The temporary counter resets to its initial value because the new top-level document creates a new context. The normal cookie/localStorage state at the child origin still persists.

### 11.5. Observing with DevTools

- Open Network and select the /probe request to inspect request headers.
- Check the child server logs to see whether the demo cookie was sent.
- Select the iframe in DevTools → Elements to inspect attributes and URL.
- In the parent's Console, check crossOriginIsolated.
- In the child frame's Console, check window.credentialless and localStorage.

The parent cannot read contentDocument of a cross-origin child just because the iframe is credentialless. Select the frame's execution context in DevTools to inspect directly.

### 11.6. Limitations and interpreting results

- Browser privacy settings, cookie policies, and storage partitioning can affect regular iframe results. If normal cookies/localStorage are not shared in the baseline, check logs and browser configuration before drawing conclusions.
- Cookies are not partitioned by port; two localhost origins on different ports share host cookies. This is leveraged intentionally in the lab.
- Browsers without support may ignore credentialless; the lab feature-detects and does not fall back to loading a regular iframe on the isolated route.
- The lab uses HTTP localhost and a demo cookie without Secure; production requires HTTPS and appropriate cookie configuration.
- The lab does not implement authentication or sensitive data; do not use it for real systems.

## 12. Common implementation mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Using credentialless for dashboards requiring login | Iframe does not receive normal session cookies | Use an authenticated integration or ask the third party to support COEP |
| Thinking credentialless means opaque origin | Misdesigns DOM access and postMessage rules | SOP/origin must still be analyzed separately |
| Setting src before enabling credentialless | Initial navigation may run in an unintended context | Set the attribute before assigning src |
| Skipping feature detection | Unsupported browsers may load normally or be blocked by COEP | Check the property and pick an explicit fallback |
| Putting tokens or PII in URLs | Data is still sent to the server despite credentialless iframe | Do not embed secrets in URLs; restrict Referrer-Policy and payloads |
| Expecting cookies/storage to survive reloads | Temporary state disappears | Do not store persistent state in an ephemeral context |
| Assuming all child iframes are independent | Child iframes inside a credentialless subtree inherit credentialless | Evaluate the entire nested iframe tree |
| Using OAuth popups | Popups do not retain a normal opener relationship | Design an alternative authentication flow |
| Confusing the COEP header with the iframe attribute | Applies policy at the wrong layer | Distinguish document request policy from iframe context |
| Enabling credentialless to fix all COEP errors | Other resources can still be blocked or mis-integrated | Classify each request/resource and fix the appropriate policy |

## 13. Pre-deployment review checklist

1. **Define iframe purpose:** public content or user-personalized content?
2. **Identify needed credentials:** does the widget need normal cookies, login, localStorage, or IndexedDB?
3. **Check parent's COEP:** does the page genuinely require cross-origin isolation and are COOP/COEP headers correct?
4. **Pick the right mechanism:** iframe credentialless attribute or COEP credentialless response header?
5. **Feature detection:** do target browsers support HTMLIFrameElement.credentialless?
6. **Set before navigation:** enable the attribute before assigning src.
7. **Control passed data:** do not place tokens, session IDs, PII, or sensitive data into URLs/query strings/postMessage unnecessarily.
8. **Check nested iframes:** do child iframes inherit credentialless and function correctly?
9. **Check popups:** are OAuth flows, login popups, or opener communication affected?
10. **Check storage lifecycle:** is losing temporary data upon reload/navigation acceptable?
11. **Keep SOP/CSP/sandbox:** verify DOM read permissions, frame-src, frame-ancestors, and sandbox separately.
12. **Design fallback:** if unsupported by the browser, stop embedding or use a reviewed alternative; do not fall back silently to a credentialed iframe.
13. **Real-world testing:** check request cookies, localStorage, window.credentialless, crossOriginIsolated, Network, and Console across each supported browser.

## 14. Misconceptions to avoid

| Misconception | Correct understanding |
| --- | --- |
| “A credentialless iframe has no storage at all.” | It has its own ephemeral context; temporary data can be used for the top-level document's lifetime. |
| “A credentialless iframe deletes the user's real cookies.” | Normal cookies remain intact; the iframe simply does not reuse them in the credentialless context. |
| “Credentialless makes an iframe same-origin with its parent.” | Origin and SOP remain unchanged; cross-origin DOM access remains restricted. |
| “Credentialless is an iframe sandbox.” | It does not restrict scripts, forms, popups, or navigation like sandbox. |
| “A credentialless iframe makes requests anonymous.” | Servers can still see IP, URL, and metadata; explicitly passed data can still leak. |
| “Enabling credentialless makes the parent cross-origin isolated.” | The parent still needs COOP/COEP and must satisfy other cross-origin isolation conditions. |
| “COEP: credentialless and iframe credentialless are the same.” | One is a document response policy; the other is an attribute creating an ephemeral context for an iframe. |
| “A credentialless iframe works for OAuth popups.” | Popups opened from a credentialless iframe are treated as having noopener, so flows relying on opener may break. |
| “If a browser lacks support, dropping the attribute is fine.” | Dropping the attribute can load the iframe with normal credentials; fallback must match the threat model. |
| “All COEP errors are fixed with credentialless.” | The mechanism applies only to marked iframes; other resources/requests still follow COEP rules. |

## 15. Self-assessment questions

**Question 1.** What primary change does a credentialless iframe introduce compared to a regular iframe?

**Suggested answer:** It loads the document in an ephemeral context without reusing the embedded origin's normal cookies, network state, and storage.

**Question 2.** Why is a credentialless iframe useful for a page with COEP require-corp?

**Suggested answer:** It allows a COEP page to embed certain cross-origin documents that have not opted into COEP by loading them in a credentialless context.

**Question 3.** Does data in ephemeral storage persist after reloading the top-level page?

**Suggested answer:** That should not be expected. A top-level reload creates a new context; prior temporary state is no longer accessible.

**Question 4.** Does a credentialless iframe stop SOP from applying?

**Suggested answer:** No. Origins remain distinct and the parent does not automatically gain cross-origin DOM read permissions.

**Question 5.** What is window.credentialless used for?

**Suggested answer:** A child document can use this property to detect whether it is running in a credentialless iframe context; unsupported browsers may return undefined.

**Question 6.** Why should a credentialless iframe not be used for OAuth popups?

**Suggested answer:** Popups opened from a credentialless iframe are handled as having noopener, so there is no normal opener relationship to exchange OAuth state.

**Question 7.** What is the difference between the iframe credentialless attribute and the COEP credentialless header?

**Suggested answer:** The attribute creates an ephemeral context for the iframe; the COEP header sets the embedder policy at the document level and affects how certain cross-origin no-CORS requests are handled.

## References

- MDN — [IFrame credentialless](https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/IFrame_credentialless).
- MDN — [HTMLIFrameElement.credentialless](https://developer.mozilla.org/en-US/docs/Web/API/HTMLIFrameElement/credentialless), [Window.credentialless](https://developer.mozilla.org/en-US/docs/Web/API/Window/credentialless).
- Chrome for Developers — [Iframe credentialless: Easily embed iframes in COEP environments](https://developer.chrome.com/blog/iframe-credentialless).
- MDN — [Cross-Origin-Embedder-Policy (COEP)](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Cross-Origin-Embedder-Policy), [Cross-Origin-Opener-Policy (COOP)](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Cross-Origin-Opener-Policy).
- WHATWG — [HTML Standard: embedder policy](https://html.spec.whatwg.org/multipage/browsers.html#embedder-policy).
