# Incident response: Malicious service worker

A malicious service worker can continue affecting users even after the development team has fixed the source code or deployed a patch on the server. Browsers store service worker registrations by origin and can use that worker to handle requests for pages within its controlled scope. Therefore, incident response must simultaneously verify the worker code, block the distribution source, unregister the worker in the browser, remediate stored data, and inspect user sessions that may have been impacted.

This lesson outlines the response workflow when a service worker is found to have been modified without authorization, abused to serve spoofed content, or used to tamper with a web application's requests and responses.

## 1. Objectives and scope

Upon completing handling, the response team must be able to answer the following questions:

- Which service worker is suspected, from which script URL was it registered, and which paths does it control?
- Was malicious code introduced via XSS, compromised deployment credentials, a CDN, a static server, or a misconfigured legitimate change?
- Which pages did the worker control, and could it have modified responses, harvested application data, or sent requests on behalf of users?
- Have the distribution source been blocked, the registration removed, caches and related data handled, at-risk sessions revoked, and a clean build verified?

A service worker belongs to an origin and can control only clients within its granted scope. By default, maximum scope is tied to the directory containing the script file; the `Service-Worker-Allowed` header on the script response can permit a broader scope. If a worker is placed at `/sw.js` and registered with scope `/`, it can control many pages within that origin. A worker cannot cross origin boundaries to directly read memory from another website.

## 2. Understanding service worker capabilities and limitations

A service worker executes in a worker global scope, separate from the page DOM, and is woken by the browser on events. It is not a continuously running process. A registration can persist long-term even after the browser terminates the worker upon finishing an event. The `fetch`, `install`, `activate`, `message`, `push`, and `sync` events are key points to examine during investigation; support for certain events varies by browser.

| Component | Significance during investigation |
|---|---|
| `scriptURL` | The registered script path. Compare against approved URLs and artifacts. |
| `scope` | The URL range the registration can control. Broad scopes increase the number of potentially affected pages. |
| `installing`, `waiting`, `active` | Workers at different lifecycle stages. Inspect all three, not just the active worker. |
| `fetch` handler | Can intercept requests from controlled clients and return responses from network, cache, or custom-generated code. |
| Cache Storage | Can store HTML, JavaScript, API responses, or other data explicitly placed into the Cache API by the application. |
| IndexedDB | Can persist state and data per origin for reuse across worker wakeups. |
| Push and Background Sync | Can wake the worker on matching events, even when the user does not have the page open, depending on browser and granted permissions. |

A malicious worker can display a fake login page, alter returned content, serve tampered JavaScript, redirect users, or send requests containing information accessible to worker code. It can also send same-origin requests with the privileges of a signed-in user. This can trigger unauthorized actions even when session cookies are marked `HttpOnly` and JavaScript cannot read the cookie value. Workers cannot directly read `HttpOnly` cookies; browsers still enforce Same-Origin Policy, CORS, and Fetch API restrictions on cross-origin data.

Do not conclude a worker is malicious simply because the code uses `skipWaiting()` or `clients.claim()`. These are legitimate APIs for faster application updates. Evaluate the script source, scope, code contents, deployment timing, network behavior, and actual data. Conversely, a worker with a legitimate name and URL can still have its contents replaced on the server or CDN.

## 3. Indicators and evidence sources

Common indicators include:

- Users continue seeing stale content, spoofed pages, or unusual JavaScript after the server has deployed a fix.
- DevTools displays a registration whose `scriptURL` or `scope` is not on the application's approved list.
- Page responses vary across devices or browser profiles; opening a private window or clean profile yields different results.
- Cache Storage contains cache names, timestamps, or contents inconsistent with release conventions.
- A worker is in `waiting` or `active` state with a script hash differing from the released artifact.
- Network logs record unusual requests to the worker script, exfiltration endpoints, authentication endpoints, or domains outside the application.
- Users report unauthorized requests or actions even though current server code no longer contains that behavior.

Not every indicator suffices to conclude intrusion. An old cache, a `waiting` worker, or requests to a third-party endpoint may be legitimate behavior. Cross-reference against deployment history, CDN configuration, reviewed source code, and the incident timeframe.

Before deleting registrations or storage, preserve information that could be lost:

1. Origin, currently open page URL, observation timestamp, and browser version.
2. `scriptURL`, `scope`, state of `installing`, `waiting`, `active`, and the worker controlling the page.
3. Cache Storage list, related IndexedDB database names, timestamps, and suspicious URLs.
4. Necessary HAR or network logs, response headers, and copies of the worker script along with imported scripts.
5. SHA-256 of the collected script and clean released artifact hashes for comparison.
6. Deployment logs, CDN change history, build/deploy account access, and relevant authentication logs.

HAR files and request copies may contain tokens, personal data, or session information. Store evidence in an access-controlled vault with restricted user access and appropriate retention limits. Never post raw HAR files to public channels or attach them to unprotected tickets.

## 4. Response procedure

### Step 1: Activate response and assess impact

Record detection timestamp, affected application and origin, reporting user group, browsers, paths, and observed behavior. Assign technical, security, and operations leads to align containment and recovery decisions.

Assess severity based on scope and the data processed by the application. A worker at scope `/` can impact many pages within the origin; a worker limited to `/portal/` has a narrower reach. If the worker controls authenticated pages, assess the risk of sending requests on behalf of users, reading displayed application content, and forging responses. If evidence shows exposed data or sessions, expand handling to authentication systems, APIs, and the corresponding incident notification workflow.

### Step 2: Collect registration details and inspect the script

Open browser DevTools on the affected origin. In the **Application** tab (naming may vary by browser), check **Service Workers** to record the script URL, scope, state, and controlled clients. Inspect **Cache Storage** and **IndexedDB** in the same storage panel. Use the **Network** tab with Preserve log enabled to observe worker script requests, responses, and unusual requests.

The following API helps enumerate registrations and caches for the current origin. Run it in the DevTools Console on the exact origin and save the output before performing any removal. Console output serves as supporting data; cross-reference it with the DevTools Service Workers panel and server-side evidence.

```js
async function inspectServiceWorkerState() {
  if (!('serviceWorker' in navigator)) {
    return { supported: false };
  }

  const registrations = await navigator.serviceWorker.getRegistrations();
  const workers = registrations.map((registration) => ({
    scope: registration.scope,
    updateViaCache: registration.updateViaCache,
    installing: registration.installing && {
      scriptURL: registration.installing.scriptURL,
      state: registration.installing.state,
    },
    waiting: registration.waiting && {
      scriptURL: registration.waiting.scriptURL,
      state: registration.waiting.state,
    },
    active: registration.active && {
      scriptURL: registration.active.scriptURL,
      state: registration.active.state,
    },
  }));

  return {
    origin: location.origin,
    controller: navigator.serviceWorker.controller && {
      scriptURL: navigator.serviceWorker.controller.scriptURL,
      state: navigator.serviceWorker.controller.state,
    },
    registrations: workers,
    cacheNames: await caches.keys(),
  };
}

inspectServiceWorkerState().then(console.log);
```

`getRegistrations()` and `caches.keys()` return data belonging only to the current origin. `navigator.serviceWorker.controller` describes the worker controlling the current page; `null` may appear when the page is not yet controlled or has no worker. Never infer that the entire browser is clean from a single run of this snippet.

Fetch the worker script and its dependencies from a trusted evidence source, then compare hashes against artifacts in the release pipeline. Inspect `fetch`, `message`, `push`, and `sync` handlers, Cache API operations, requests to unfamiliar endpoints, and response-modification logic. Check imported scripts as well; inspecting only the entry point file can miss malicious code loaded from same-origin dependencies.

### Step 3: Block the distribution source

Before cleaning browsers widely, ensure the server can deliver a clean build and attackers cannot overwrite the script again. Depending on the root cause, perform the following:

- Revoke or rotate compromised deployment credentials, CI/CD tokens, and CDN write permissions.
- Restore `sw.js` and dependencies from verified artifacts; verify hashes at the origin and CDN edge nodes.
- Purge the malicious script from the CDN or reverse proxy after preserving required evidence.
- Fix the XSS, dependency, pipeline, or access permissions that allowed script modification; if the page still contains malicious registration code, remove that registration path in a clean release.
- When time is needed for investigation, temporarily disable service worker registration in the application or serve a safe build that registers no worker.

Replacing the file on the server does not prove browsers have stopped using the old worker. Existing registrations and Cache Storage on devices still need separate remediation. Server logs may show script fetch requests, but generally do not directly prove whether a browser registered or activated a worker.

### Step 4: Remove suspicious registrations

After preserving evidence and confirming the distribution source is blocked, remove the registration in DevTools **Application → Service Workers → Unregister** (menu names may vary by browser). Only unregister items belonging to verified origins and scopes. If multiple legitimate apps share an origin, do not bulk-delete by guesswork.

An API can be used to unregister a specific identified scope. Replace `/app/` with the exact scope verified in DevTools:

```js
async function unregisterKnownScope() {
  const expectedScope = new URL('/app/', location.origin).href;
  const registrations = await navigator.serviceWorker.getRegistrations();
  const targets = registrations.filter(
    (registration) => registration.scope === expectedScope,
  );

  const results = await Promise.all(
    targets.map((registration) => registration.unregister()),
  );

  return targets.map((registration, index) => ({
    scope: registration.scope,
    unregistered: results[index],
  }));
}

unregisterKnownScope().then(console.table);
```

This snippet searches only registrations within the current page's origin. Run it only after verifying the origin and scope, inside a trusted DevTools context. `unregister()` returns the unregistration result; it does not guarantee the worker immediately stops controlling all open tabs. Already-controlled clients can keep using the old worker until no matching clients remain. Close all tabs, windows, and PWAs for the affected origin, then reopen the application from a clean browser session.

If the page still contains malicious code capable of re-registering the worker, the registration may reappear. Therefore, blocking the distribution source must be completed before asking users to reopen the application.

### Step 5: Remediate Cache Storage and related data

Unregistering does not automatically delete Cache Storage, IndexedDB, or other application data. After saving evidence, identify caches and databases managed by the application and delete affected entries. If clearing all data for an origin is necessary, use the browser's Clear site data feature per approved procedures; this action can log users out and delete local application data.

The example below deletes only caches matching a known prefix. Replace `app-shell-` with the actual verified cache naming convention; do not run with a broad prefix if the origin hosts multiple applications.

```js
async function deleteKnownApplicationCaches() {
  const approvedPrefix = 'app-shell-';
  const names = await caches.keys();
  const targets = names.filter((name) => name.startsWith(approvedPrefix));
  const deleted = await Promise.all(
    targets.map((name) => caches.delete(name)),
  );

  return targets.map((name, index) => ({
    cache: name,
    deleted: deleted[index],
  }));
}

deleteKnownApplicationCaches().then(console.table);
```

The Cache API is storage actively controlled by the application. The HTTP header `Cache-Control: no-store` does not replace inspecting code that calls `cache.put()` or `cache.addAll()`. For sensitive data, the application must explicitly avoid storing responses in Cache Storage. Deleting caches also does not delete IndexedDB data; delete only databases confirmed to belong to the application after preserving necessary evidence.

### Step 6: Recover sessions and service

If investigation indicates the worker may have sent unauthorized requests, harvested data, or tampered with authentication flows, coordinate with the identity team to revoke at-risk sessions and refresh tokens. Rotate secrets or API keys when evidence shows exposure; do not rotate system-wide signing keys solely because a worker was found without supporting basis. Audit API logs, transactions, and data modifications during the window when the worker could have been active.

Redeploy the application from verified clean artifacts. Check worker script responses, security headers, CDNs, and dependencies. If the application requires a service worker, re-register from a clean release with minimal scope. If confidence is not yet high, keep offline functionality or worker registration disabled until the root cause is resolved.

### Step 7: Verify and monitor

Verify on a cleaned browser profile and several representative devices:

1. The suspicious registration no longer appears in DevTools; if the application keeps a legitimate worker, its script URL, scope, and hash match the release manifest.
2. Old tabs are closed; new tabs are no longer controlled by the old worker. Check `navigator.serviceWorker.controller` after reloading the page.
3. Cache Storage and IndexedDB no longer contain identified malicious data; necessary valid data still functions.
4. The Network panel shows scripts and dependencies loading from the proper source, response hashes match artifacts, and no unfamiliar requests occur.
5. Login, logout, navigation, asset loading, API calls, and critical business flows work normally.
6. After an update cycle and a browser restart, the worker does not unexpectedly reappear.

Monitor requests to the worker script, hash changes, scope changes, CSP errors, unusual endpoints, and authentication activity post-recovery. For large systems, combine CDN/server logs, browser telemetry, and user reports; never treat a single log source as complete proof.

## 5. General workflow

```mermaid
flowchart TD
    A[Detect suspicious worker] --> B[Record scope, script, and evidence]
    B --> C[Assess potentially affected clients, requests, and data]
    C --> D[Block distribution source and restore clean artifact]
    D --> E[Remove suspicious registration]
    E --> F[Close old clients and clean cache, storage]
    F --> G[Revoke at-risk sessions and restore application]
    G --> H[Verify clean profile, network, and business flows]
    H --> I[Monitor for re-registration and re-intrusion signs]
```

## 6. Illustrative scenario

An administrative application released an XSS fix in the morning. By afternoon, some users still saw a strange login form and their browsers sent requests to an external endpoint. The current server returned clean HTML, yet DevTools on an affected machine showed a registration at scope `/` with script URL `/sw.js`. The hash of the script fetched from the origin did not match pipeline artifacts. Cache Storage held a cache containing a JavaScript bundle absent from the release.

The response team saved registration details, the script, cache names, HARs, and deployment logs before modifying the browser. Investigation revealed a compromised CDN account where `/sw.js` had been replaced. Operations revoked CDN credentials, restored the clean artifact, purged the malicious copy, and checked distribution points. The application team confirmed XSS had been patched so pages could not unexpectedly re-register workers.

Next, support unregistered the worker on affected devices, closed old tabs and PWAs, deleted identified caches, and asked users to reopen the application. The identity team revoked sessions showing suspicious activity; the API team audited requests and modified data during the exposure window. Verification on a clean profile confirmed the new worker had the right hash, proper scope, no strange caches, and working login flows.

This scenario illustrates that server-side fixes only resolve the distribution source. Stored state in individual browsers must be cleaned, and actions potentially taken while the malicious worker was active must be verified.

## 7. Preventing recurrence

**Restrict scope and registration points.** Place worker scripts at paths matching the required control scope. Use `Service-Worker-Allowed` only with clear justification; broad scopes like `/` increase the number of pages that can be impacted. Maintain a single auditable registration point in application code and review all changes to it.

**Apply appropriate CSP.** Use `worker-src` to restrict worker sources a document may instantiate, such as `worker-src 'self'` when the application needs only same-origin workers. If stricter limits are required, build an allowlist of sources and paths matching the deployment. `worker-src 'self'` still permits multiple paths on the same origin, so it does not replace source code controls, write permissions, and release governance. Test CSP before broad rollout to avoid breaking legitimate workers.

**Protect pipelines and distribution sources.** Secure CI/CD accounts, CDNs, and static file write permissions with MFA, least privilege, change approvals, and immutable logs. Store artifacts alongside release hashes; verify live files at the origin and CDN post-deployment. Avoid manually editing worker contents outside the pipeline.

**Design caching deliberately.** Cache only public, versioned, offline-appropriate resources. Never store authenticated pages, personal responses, or sensitive data in Cache Storage. Test both offline fallback branches and update logic so stale workers do not serve revoked bundles. Remember the Cache API can store responses on application command even when HTTP cache headers forbid HTTP caching.

**Monitor changes and behavior.** Monitor hashes of worker scripts and dependencies, `Service-Worker-Allowed` changes, anomalous script requests, CSP reports, and unfamiliar endpoints. Maintain a support workflow allowing users to share DevTools details without exposing tokens or personal data.

**Prepare runbooks.** Document origin owners, valid scopes, cache prefixes, clean artifact locations, CDN purge steps, per-browser unregistration instructions, and session revocation criteria. Practice periodically in test environments so support teams know how to preserve evidence before clearing site data.

## 8. Common mistakes

| Mistake | Consequence | Proper handling |
|---|---|---|
| Only redeploying `sw.js` | Browsers may keep using old registrations and caches. | Block distribution source, unregister, close old clients, and re-verify. |
| Only calling `unregister()` | Cache Storage and IndexedDB remain; open tabs may stay controlled by the old worker. | Handle clients and storage step-by-step after preserving evidence. |
| Clearing all site data immediately on detection | Loses evidence and may erase legitimate data needed for investigation. | Collect first, scope impact, then clean data under control. |
| Treating `skipWaiting()` as proof of malware | May falsely flag a legitimate update mechanism. | Correlate script, hash, scope, timing, and behavior. |
| Relying on `Cache-Control: no-store` to block Cache API | Applications can still explicitly store responses via Cache API. | Inspect and fix caching logic inside the worker. |
| Letting users reopen pages before blocking distribution source | Pages can re-register the malicious worker. | Fix the distribution source and registration code before restoring clients. |

## 9. Incident closure checklist

- [ ] Recorded origin, scope, script URL, worker state, and affected clients.
- [ ] Saved script, dependencies, cache metadata, network logs, and required deployment info.
- [ ] Identified and blocked distribution source; clean artifact verified at origin/CDN.
- [ ] Removed suspicious registrations and closed old clients in the affected origin.
- [ ] Remediated Cache Storage, IndexedDB, and related data within determined scope.
- [ ] Audited requests, business actions, and authenticated sessions during the exposure window.
- [ ] Restored application and verified on a clean profile, including across browser restarts.
- [ ] Added monitoring and updated runbooks, deployment permissions, or CSP configs as needed.

Close the incident only when the responsible team can prove the served worker matches the approved release, malicious registrations and data have been cleaned, at-risk sessions have been evaluated, and the application operates normally after browsers instantiate fresh clients.
