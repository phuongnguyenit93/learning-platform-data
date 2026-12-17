# Initializing a ZAP Session and Configuring the Proxy for a Test Application

Imagine a team that has just installed OWASP ZAP and wants to test the security of a Java/Spring Boot application in a staging environment. A developer opens a browser, logs in, accesses APIs, and sees screens working normally. In ZAP, however, the **History** panel is empty. A beginner might think "the application has no vulnerabilities," but in reality, no HTTP requests have passed through the proxy yet. If the team immediately moves on to running an active scan, they risk impacting the application while having no idea whether the scanner is targeting the right host, login session, and test data.

This lesson addresses that foundation: **initializing a ZAP session, configuring the browser/application → ZAP proxy → test application flow, verifying that requests pass through the proxy, and setting up scope before scanning**. In the **DAST with ZAP** chapter, this is the very first operation required to collect meaningful runtime evidence.

In the **DEVSECOPS_SAST_DAST** module, learners distinguish between **SAST** (source code analysis) and **DAST** (testing a running application), while practicing with Semgrep, CodeQL, OWASP ZAP, and integrating checks into CI/CD. Semgrep/CodeQL can point out a suspicious data path in source code; ZAP lets you observe the HTTP requests/responses of a running build, but only when the proxy, target, context, session, and testing authorization are configured properly. **ZAP does not replace SAST; a "0 alerts" ZAP scan does not prove an application has no vulnerabilities.**

**Context note from the requester:** the previously assigned lesson has been verified with status `WRITTEN` and non-empty Markdown on the filesystem. The current lesson is a new, independent lesson; the following guide does not modify or speculate on the content of the previous lesson.

> **Safety scope:** only use lab/staging applications you are authorized to test, dedicated test accounts, and synthetic data. Do not attach the proxy to real user traffic, do not capture someone else's cookies/tokens, and do not run active scans on production or out-of-scope hosts. Example addresses such as `*.example.test` are illustrative names only and do not have DNS automatically; loopback examples require running a real lab application on the stated port.

## 1. Learning Outcomes

Upon completing this lesson, you can:

1. Explain the roles of the **ZAP HTTP(S) proxy**, **ZAP session**, **Context**, and **HTTP authentication session** without confusing them.
2. Launch ZAP Desktop and choose between a **temporary session or a disk-persisted session** according to your needs.
3. Inspect the proxy listener address/port and avoid port conflicts with the test application.
4. Route a browser through ZAP using a **ZAP-launched browser** or manual proxy configuration.
5. Verify that HTTP and HTTPS are observed in **History/Sites**, and know how to handle lab certificate and proxy bypass issues.
6. Create a Context and restrict hosts/routes to the authorized scope; distinguish **in scope** from merely appearing incidentally in History.
7. Verify the login session, role/tenant, and positive control to avoid having the scanner only scan the login page.
8. Use a cURL command routed through the proxy to cross-check traffic, response status, and basic security data.
9. Save and protect ZAP sessions/reports without leaking cookies, tokens, personal data, or sensitive source details.
10. Identify common misconfigurations, stop appropriately when the application is unhealthy, and lay the groundwork for DAST in CI/CD.

## 2. Understanding the Request Path Before Configuring

### 2.1. The Intercepting Proxy Model

ZAP is an **intercepting HTTP(S) proxy** that can receive requests from a browser or HTTP client, forward them to the target application, and observe the responses. In a basic lab:

```mermaid
flowchart LR
    B["Lab browser / HTTP client"] -->|"HTTP(S) proxy 127.0.0.1:8080"| Z["OWASP ZAP"]
    Z -->|"Forwarded request"| A["Lab app 127.0.0.1:3000"]
    A -->|"HTTP response"| Z
    Z -->|"HTTP response to client"| B
    Z -.-> H["History / Sites / Passive alerts"]
```

The two ports 8080 and 3000 are **examples**. Port 8080 is commonly used for a local ZAP proxy, but you must check the actual listener in your session; port 3000 only works if the lab application has a server listening there.

ZAP only sees traffic that **actually passes through the proxy**. Opening ZAP alongside a browser does not automatically route all requests through ZAP. Conversely, when ZAP sees a request, that only indicates the request was observed—**it does not confirm that a feature has been thoroughly security-tested**.

### 2.2. Four Easily Confused Concepts

| Concept | Role | Should Not Be Confused With |
| --- | --- | --- |
| **ZAP session** | ZAP's working data: Sites, History, alerts, and some version-dependent configuration/state | User login session |
| **Proxy listener** | Host/port to which the browser/client sends HTTP(S) requests through ZAP | Target application host/port |
| **Context** | Set of URLs, technologies, authentication/users, and policies applied to an app's scope | The entire Sites tree or "every URL seen" |
| **HTTP auth/session** | Cookie/token/SSO state for a test user on the app | ZAP session file |

For example: saving a ZAP session file does not guarantee that a login cookie will still be valid the next day. Conversely, a browser still holding a valid cookie does not guarantee that ZAP's proxy is configured or that the Context recognizes the right role.

### 2.3. Passive Scanning and Active Scanning

- **Passive scanning** analyzes observed requests/responses and generally does not generate attack payloads against the application on its own. It is suitable for starting lab exploration, though it still captures sensitive data from traffic.
- **Active scanning** actively sends requests to test vulnerability hypotheses. This activity can modify data, increase load, or cause errors, so it must only be performed after obtaining approval, scope, fixtures, rate/time limits, and stop conditions.
- **Crawling/spider/AJAX spider** can automatically send new requests and may trigger state-changing routes in some applications. Do not treat it as equivalent to manual observation alone.

**In this proxy initialization lesson, an active scan is not needed yet.** The initial verification goal is to get the right traffic flowing and be able to verify the test conditions.

## 3. Preparing the Lab and Identifying the Topology

### 3.1. Two Mandatory Components and One Optional Component

At minimum:

- **ZAP Desktop** on the lab machine or an approved ZAP instance, with a local listener.
- **A test application** running at a URL you are authorized to access, for example `http://127.0.0.1:3000`.
- **A browser or HTTP client**: you can use a ZAP-launched browser, Firefox/Chromium with manual proxy settings, or cURL.

An application with authentication additionally requires test accounts, synthetic data, roles/tenants, and a way to reset fixtures; do not use real user credentials.

### 3.2. Sample Configuration Table

| Component | Illustrative Value | Purpose |
| --- | --- | --- |
| Lab application | `http://127.0.0.1:3000` | HTTP target |
| ZAP proxy listener | `127.0.0.1:8080` | Endpoint the browser/client sends traffic through |
| Health check API | `GET /health` | Verify the app is still ready |
| Test auth API | `GET /api/me` | Verify subject/role/tenant |
| Context name | `lab-orders-context` | Define the application's scope |
| Browser profile | Dedicated ZAP-managed test profile or temporary profile | Avoid carrying over real cookies/certs |
| ZAP session | `orders-lab-session` in a private location | Store practice evidence |

The `/health` and `/api/me` paths should only be used if the test application actually provides them. If the app differs, replace them with safe endpoints that have an equivalent **oracle**. Do not draw health conclusions from an endpoint that does not exist in the app.

### 3.3. Checking Permissions and Safety Before Opening ZAP

- Confirm that the **target host, network, methods, and data** are authorized by the owner.
- Verify that the application port is already running and the intended proxy port is not used by another app.
- Use a sandbox isolated from production, with synthetic data.
- Identify endpoints that must not be called: deleting real data, sending external emails/webhooks, creating payments, or modifying real permissions.
- Establish request limits, time limits, health checks, and cleanup procedures if planning to expand to automated scanning.
- Choose a storage location for sessions/reports with restricted access permissions.
- Do not expose the **ZAP control API** to a public network or leave it unauthenticated just for connection convenience.

### 3.4. Loopback in Docker and on the Host Machine Are Two Different Places

If ZAP runs inside a **container**, the address `127.0.0.1` inside the container points to **the container itself**, not automatically to an application running on the host. If the browser runs on the host and the proxy is in a container, you must publish a restricted listener and use an appropriate address/port mapping; if the application runs in another container, use the service name/network that the ZAP container can reach.

Do not open the listener indiscriminately to `0.0.0.0` or publish ports to a shared network just to work around a loopback issue. Firewalls, proper binding, network segmentation, and authorization are required. This lesson prioritizes **ZAP Desktop on the same lab machine as the browser** to reduce topology complexity.

## 4. Initializing ZAP Desktop and a Working Session

### 4.1. Opening ZAP and Checking the Environment

Launch OWASP ZAP using a build approved by your organization/lab. The Desktop interface and menu names may vary by version, OS, or add-ons. Common areas include:

1. **Sites**: tree of hosts/URLs ZAP has identified from traffic.
2. **History**: HTTP requests/responses observed by ZAP.
3. **Request/Response**: contents of the selected item.
4. **Alerts**: warnings generated by passive/active rules.
5. **Quick Start**: start discovery actions or launch a supported browser.
6. **Options**: configure proxy listeners, network, certificates, browsers, and other capabilities.

You do not need to use every tab right away. You only need to see **History**, identify the **proxy listener**, and have a **session** with a clear name/scope.

### 4.2. Choosing a Temporary or Persisted Session

When ZAP asks about persisting the session or how to save work, the choice depends on your goal:

| Session Type | Suitable For | Notes |
| --- | --- | --- |
| **Temporary / not persisted** | Quick trials where traffic does not need long-term storage | Session data may be lost when ZAP closes |
| **Persisted / saved on disk** | Labs requiring History/alerts comparison and evidence recording | Choose a protected path; file size may grow |
| **Reopened saved session** | Continuing analysis of an authorized run | Distinguish old evidence from new traffic |

A persisted session can contain internal URLs, cookie/session headers, and request/response bodies. **Do not commit session files to a repository** or attach them to broadly accessible tickets. A session filename does not guarantee the data is redacted.

### 4.3. Naming and Recording Metadata

Example of a tracking record, **not an actual file automatically generated by ZAP**:

```yaml
lab_run_id: "zap-proxy-intro-001"
session_label: "orders-lab-session"
operator: "test-engineer"
environment: "isolated-local-lab"
target_base_url: "http://127.0.0.1:3000"
proxy_listener: "127.0.0.1:8080"
source_revision: "<commit-if-known>"
deployed_build_ref: "<build-if-known>"
allowed_actions: ["manual-browsing", "passive-observation"]
active_scan_approved: false
created_at_utc: "<actual-time>"
```

Metadata helps distinguish today's trial from last week's History file. If no build digest is available, record **NOT_CAPTURED**; do not guess the build from a branch name.

### 4.4. Persisting and Reopening a Session Deliberately

When you want to save, use the save/persist session action provided by ZAP Desktop in the running version (typically in the session startup flow or the File menu). Before closing:

1. Ensure no scan operation is still running.
2. Confirm that History does not contain real user data.
3. Record the run ID and storage location in an authorized area.
4. Verify that saving succeeded using the mechanism supported by your ZAP version.
5. If reopening, clearly distinguish which part is old history and which part is new requests.

**Do not confuse saving a session with exporting a sanitized report**: the two serve different purposes with different access and retention requirements.

## 5. Setting Up ZAP's Proxy Listener

### 5.1. Finding Where to Configure the Listener

In ZAP Desktop, open **Tools → Options** and look for **Network → Local Servers/Proxies** in newer versions or **Local Proxies** in older interfaces. Names and layouts may differ; the goal is to find the actual HTTP proxy listener, not the upstream proxy or API key settings.

First, read the current configuration. A typical lab listener looks like:

```text
Listener address: 127.0.0.1
Listener port: 8080
Enabled: true
Purpose: local browser/client HTTP(S) interception
```

If another listener already exists, do not create a duplicate listener on the same port. You need **one proxy endpoint that is actually listening** and does not conflict with the app.

### 5.2. Distinguishing Three Important Addresses

| Address Type | Example | Used By |
| --- | --- | --- |
| **Proxy listener** | `127.0.0.1:8080` | Browser sends requests to ZAP |
| **Target app** | `127.0.0.1:3000` | ZAP connects to the application |
| **Upstream proxy (if any)** | Approved corporate proxy | ZAP uses it when outbound traffic must go through another layer |

If you configure the browser to use `127.0.0.1:3000` as its proxy, requests may fail because the application is not a proxy. If ZAP configures its listener on 3000 and the app also uses 3000, one of them will fail to bind properly.

### 5.3. Why Bind to Loopback in a Lab?

Binding to `127.0.0.1` only allows local clients to reach the listener under typical network configurations. Binding to an all-interfaces address can expose the proxy to other hosts, turning it into an **abusable relay point**, especially if the instance also exposes an administrative API.

In container/remote lab setups, you may sometimes need to allow connections from another host. In that case, you must have **isolated networks, firewalls, authentication/authorization on control endpoints where possible, access logs, and scope**; do not turn the listener into a public service.

### 5.4. Reasons a Listener Fails to Run

| Symptom | Possible Cause | Next Check |
| --- | --- | --- |
| ZAP reports port in use | Another app/proxy has already bound 8080 | Change the listener to an approved free port |
| Browser reports proxy connection refused | ZAP is not running, listener is disabled, or wrong host/port | Check the actual address in Options |
| Host browser cannot reach ZAP container | Loopback points to the wrong network namespace | Check container port publishing/network |
| ZAP has a listener but cannot reach target | App not running, DNS/firewall, wrong upstream proxy | Test target directly from where ZAP runs |
| ZAP sees out-of-scope traffic | Shared browser profile or system-wide forced proxy | Create a test profile, stop unrelated browsing |

Do not disable firewalls/anti-malware or expose the proxy to the Internet to "fix" connectivity errors. Confirm the topology and permissions properly.

## 6. Routing a Browser Through the Proxy

### 6.1. Preferred Method: ZAP-Launched Browser

With ZAP Desktop integrating supported browsers, a less error-prone approach is:

1. Open the **Quick Start** tab.
2. Select the **Manual Explore** flow (or equivalent name depending on version).
3. Enter the **authorized lab application** URL, for example `http://127.0.0.1:3000`.
4. Choose an installed browser supported by ZAP.
5. Launch it from ZAP—**not a regular browser profile currently used for personal accounts**.
6. Visit a read-only endpoint with an easily recognizable response.
7. Observe **History** to verify the corresponding request and response appear.

This approach usually lets ZAP configure the proxy and required certificate for the browser it manages, reducing proxy bypass/certificate errors compared to manual setup. However, **you must still verify via History**; do not assume that clicking Launch means all traffic took the right path.

Depending on version, OS, and add-ons, the browser launch feature may be unavailable or require webdriver/browser setup. In that case, use the manual approach below.

### 6.2. Manual Method: Browser Using ZAP's HTTP Proxy

In a dedicated browser/profile for the lab, locate **Network/Proxy Settings**. Set:

```text
HTTP proxy host: 127.0.0.1
HTTP proxy port: 8080
HTTPS/SSL proxy: same ZAP host and port, if browser asks separately
SOCKS proxy: not needed for this HTTP(S) lab
Bypass / No Proxy for: review carefully for the target
```

Firefox usually provides proxy settings under Network Settings; Chromium-based browsers may rely on OS proxy settings or policy/browser launch options. Interfaces change across versions; do not assume a fixed menu path is always accurate.

**Easily forgotten point:** many browsers and environments have a **proxy bypass list for localhost, 127.0.0.1, and intranet hosts**. If the lab app is on loopback and the browser bypasses the proxy automatically, ZAP will not see requests even though the browser loads the page successfully. Check the corresponding setting in the **lab profile** or use a ZAP-launched browser; do not arbitrarily alter system-wide proxy settings.

### 6.3. Avoiding Impact on Personal Browsing

Some OS-level proxy configurations apply to many applications, not just the lab browser. This can cause ZAP to accidentally capture email, corporate SSO, admin URLs, or personal traffic, creating data exposure risks.

Prefer:

- a **temporary, isolated** browser profile without password managers/real tokens;
- a ZAP-launched, auto-configured browser;
- opening only the lab target and resources within authorized observation scope;
- turning off the proxy after practice and verifying the browser reverted to its original configuration;
- not saving sessions containing real cookies unnecessarily.

If you must use system proxy settings, understand exactly which apps are affected, avoid non-lab usage, and have a restore procedure ready.

### 6.4. One HTTP Test Is Enough to Verify Connectivity

Suppose the lab app actually returns JSON for:

```http
GET /health HTTP/1.1
Host: 127.0.0.1:3000
Accept: application/json
```

When routed through the proxy, ZAP **History** should contain a corresponding entry showing the request and response. If the app returns `404` because the route does not exist, that is not evidence that the proxy failed; however, **you should not use 404 as a health oracle**. Choose a real endpoint with an expected status/schema.

A good verification result looks like:

```text
Browser URL: http://127.0.0.1:3000/health
ZAP History: GET /health, host 127.0.0.1:3000
HTTP response: 200
Content-Type: application/json
Body: expected synthetic health data
Timestamp: within current lab run
```

These hypothetical values only succeed if the app actually has that endpoint. **A 200 status from an HTML login page or an error page does not prove the API is working properly.**

### 6.5. Troubleshooting When the Browser Loads the App but ZAP Is Empty

Diagnose in order:

1. Is the ZAP listener actually `127.0.0.1:8080` and enabled?
2. Is the browser using the exact **profile** that was configured?
3. Is there a proxy bypass for localhost/internal hosts?
4. Is the browser using PAC/system settings or another proxy extension?
5. Does the request URL use a different hostname/port than you think?
6. Is a VPN/network policy altering routing?
7. Is a service worker/cache serving responses **without issuing a new network request**?
8. If calling from a Node/mobile/CLI application, is **that client** configured to use the proxy, or only the browser?

Use the cURL test in a later section to separate **browser proxy** issues from **ZAP listener** issues. Do not treat a browser tab displaying a page as evidence that ZAP observed it.

## 7. HTTPS: Proxy, CA Certificates, and Trust Boundaries

### 7.1. Why HTTPS Differs from HTTP

With HTTPS, a browser typically establishes a connection through an HTTP proxy using the **CONNECT** method to the target host. To inspect HTTP-layer requests/responses over a TLS connection, ZAP can perform **TLS interception** in the lab by presenting a certificate to the browser. The browser must trust the corresponding **ZAP-specific CA** so traffic can be observed without trust warnings.

If the browser does not trust the CA, you may see a certificate error instead of the running page. This **does not mean the HTTPS application has a vulnerability**; it may be a proxy/test-trust configuration issue.

### 7.2. Lower-Risk Option: ZAP-Managed Browser

Whenever possible, use a ZAP-launched browser in a **dedicated test profile** so ZAP sets up the proxy and appropriate certificate according to version capabilities. Verify that HTTPS requests appear in History and responses match the target. There is no need to import ZAP's CA into the OS-wide trusted certificate store just for practice.

### 7.3. When Manual CA Configuration Is Needed

For a dedicated lab browser:

1. Locate the **Server Certificates / Dynamic SSL Certificates** section (or version-equivalent certificate settings) under **Tools → Options** in ZAP.
2. Export the **CA certificate** of the ZAP instance you are using.
3. Import it into the **lab browser profile's trust store** following the browser's instructions; only trust the test CA certificate in an isolated environment.
4. Access an **authorized** HTTPS target through the proxy.
5. Verify the actual target/response in ZAP History and the browser.
6. After practice, remove the CA from the test profile or delete the test profile; do not share private key/CA materials with others.

Do not resolve certificate errors by **disabling all TLS verification** in the application or importing an uncontrolled CA onto a shared work device. Trusting an interception CA enables decryption of that profile's HTTPS traffic; trust scope must be strictly limited.

### 7.4. HTTPS Limitations to Know

| Scenario | Symptom | Safe Handling |
| --- | --- | --- |
| ZAP CA not yet trusted | Browser reports TLS/certificate error | Use ZAP-launched browser or import CA into test profile |
| Stale certificate after ZAP CA changes | HTTPS used to work, now reports error | Verify the current instance's CA; do not skip verification |
| Client certificate pinning | Client rejects interception | Use an authorized configurable test build or another method |
| Mutual TLS (mTLS) | Special client/server auth, CONNECT fails | Check client certificate policy and supported capabilities |
| HSTS and browser policy | Browser disallows bypassing warning | Fix trust setup; do not attempt to force-bypass security |
| Proxy TLS to target fails | ZAP sees CONNECT but no inner HTTP | Check TLS support, DNS, trust, and policy |
| Browser/SPA uses WebSocket | HTTP handshake seen, messages lack full evidence | Use corresponding tool/tab if supported, verify flow |

**Do not assume every TLS/mTLS/client-pinning setup can be decrypted by ZAP.** If legitimate interception is not possible, record the coverage limitation and choose another authorized testing method.

### 7.5. Distinguishing the Target Certificate from the ZAP Certificate

When a browser uses HTTPS interception, the certificate the browser directly sees may be **presented by ZAP in the lab**, while ZAP establishes a separate TLS connection to the target. Therefore, when evaluating **the real server's certificate configuration**, you should not infer all properties from the proxy certificate shown in the browser. You need a direct TLS check or evidence from the ZAP→server connection/specialized inspection.

Similarly, a browser trusting the ZAP CA does not make that CA a public CA for the application. Properly separating the two TLS legs avoids false conclusions about server configuration.

## 8. Testing Traffic with cURL Before Complex Browser Debugging

### 8.1. Sample Command Through the HTTP Proxy

Suppose the lab app is running at `127.0.0.1:3000` and the ZAP listener is at `127.0.0.1:8080`. In an environment with cURL:

```bash
curl --proxy http://127.0.0.1:8080 \
  --noproxy "" \
  --max-time 10 \
  --header "X-Lab-Trace: zap-intro-001" \
  --header "Accept: application/json" \
  --include \
  http://127.0.0.1:3000/health
```

In PowerShell, you can use **curl.exe** to avoid confusion with an alias or cmdlet in some Windows configurations:

```powershell
curl.exe --proxy http://127.0.0.1:8080 --noproxy "" --max-time 10 --include http://127.0.0.1:3000/health
```

Meaning:

- `--proxy` specifies the ZAP endpoint.
- `--noproxy ""` tells cURL not to bypass the proxy due to bypass configuration (especially for loopback; behavior depends on cURL version).
- `--max-time` prevents hanging indefinitely if the target/proxy fails.
- `X-Lab-Trace` is a synthetic lab header to help locate the request in History, containing no secrets.
- `--include` displays response headers to inspect status and Content-Type.

Do not include session tokens, passwords, or customer data in sample commands. Command-line data can appear in shell history or logs.

### 8.2. Comparing Direct and Proxied Requests

Compare both paths:

```bash
# Direct: check whether the app is reachable from the client machine.
curl --noproxy "*" --max-time 10 --include http://127.0.0.1:3000/health

# Proxied: check that both the ZAP listener and the application work together.
curl --proxy http://127.0.0.1:8080 --noproxy "" \
  --max-time 10 --include http://127.0.0.1:3000/health
```

Result interpretation:

| Direct | Proxied | Preliminary Conclusion |
| --- | --- | --- |
| Succeeds | Succeeds, ZAP History has request | Basic proxy flow passes |
| Succeeds | Connection refused at proxy | Listener wrong host/port or not running |
| Succeeds | ZAP receives request but upstream fails | Check ZAP→target/DNS/network |
| Fails | Fails | Check the application first; do not blame ZAP |
| Succeeds | Succeeds, but History is empty | Check correct instance, bypass, and timestamp/run |

This is a **routing capability** diagnostic, not a vulnerability test. If you see 200 but the body is login HTML, check auth/fixtures in the following section.

### 8.3. Testing HTTPS Without Weakening Security

If testing HTTPS, use a lab browser with a properly trusted ZAP CA or cURL with an authorized CA mechanism. **Do not use TLS verification bypass flags (insecure/skip verify) as a default solution**; it can hide misconfigured certificates and invalidate test value.

Also do not infer from a successful HTTP response that ZAP decrypted HTTPS application traffic: inspect the History entry and verify the request/response were observed properly.

### 8.4. Separating Client Errors from Application Errors

If cURL reports proxy refused, the request never reached the application; check the listener. If ZAP History shows the request with a 503 response, the application or upstream may be unhealthy. If the browser succeeds while cURL fails, the difference may be due to **cookies, certificate trust, DNS, proxy bypass, or headers**.

To debug, compare **client, target URL, proxy host/port, timestamp, network namespace, and auth state**. Do not change multiple variables at once and attribute the fix to a single cause.

## 9. Inspecting Sites and History Across an Application Journey

### 9.1. Do Not Just Open the Homepage

A modern web application may consist of an HTML shell, JavaScript bundles, APIs, authentication redirects, background polling, GraphQL/WebSockets, and state-changing routes. Visiting only the homepage may cause ZAP to see only a few public assets while sensitive APIs sit behind login.

A **read-only** lab journey might include:

1. Open the lab app root, confirming the right host and build.
2. Call an authorized health/status endpoint.
3. Log in using a test account if the lab has auth.
4. Call a safe API with expected JSON/schema and a test fixture.
5. Open a screen requiring specific read permissions.
6. Inspect both successful requests and **intentionally** denied requests.
7. Check History, Site tree, and processed passive alerts.

Only perform steps supported by the lab and within scope. Do not try "clicking every button" if a screen contains delete, permission-change, or out-of-fixture transaction actions.

### 9.2. Fields to Read from a History Entry

| Field | Question to Answer |
| --- | --- |
| Time / request ID | Does this request belong to the current run or an old session? |
| Method, scheme, host, port | Correct target host/protocol/method? |
| Path + query | Correct endpoint and API version to test? |
| Request headers | Appropriate Accept, Content-Type, and auth context? |
| Request body | Valid synthetic fixture matching schema, no real data leaked? |
| Response status | Is 200/302/401/403/404/429/5xx as expected? |
| Response Content-Type | API JSON or redirected to HTML login? |
| Response body/schema | Valid business response rather than an error page? |
| Redirect chain | Did it redirect to another IdP/host? |
| Passive alerts | Which rule detected what, and at what confidence? |

A `200` response with a login page body can mislead a scanner into **thinking it reached the API**, especially when redirects are followed automatically by the client. For protected APIs, check subject/role/tenant and content type/schema, not status alone.

### 9.3. The Sites Tree Is Not the "Number of Tested Routes"

The Sites tree can display hosts and paths ZAP has identified; it does not guarantee coverage of:

- all HTTP methods;
- all request bodies and Content-Types;
- all user roles/tenants;
- each API version;
- each workflow state;
- genuinely authenticated responses;
- business authorization invariants.

An entry in the Sites tree is only **structural observation/discovery**, not proof of security test coverage.

### 9.4. Waiting for Passive Scan Completion Before Reporting

Passive scanning may process HTTP messages asynchronously. Therefore, immediately after a request appears in History, you should not conclude "no passive alerts" if analysis tasks are still running.

Before saving a report, check the **progress/status of passive scanning tasks** supported by your ZAP version and record the timestamp. Even when the queue is finished with no alerts, the accurate conclusion is **no alerts matching the observed rules/traffic**, not no vulnerabilities.

### 9.5. Traffic Cached by Browser Cache / Service Workers

An SPA can serve content from cache or a service worker; clicking a screen does not guarantee a new HTTP request passes through the proxy. To verify, inspect the test browser's network panel and ZAP's History, and use a safe endpoint with changing responses/trace IDs if supported by the app.

Do not indiscriminately wipe real app data or disable all browser security mechanisms to "force requests." Use a lab profile and verify against expected app behavior.

## 10. Creating a Context and Restricting the Tested Scope

### 10.1. Why Context Matters

A browser visiting an app may load CDNs, identity providers, analytics endpoints, or favicons from external hosts. ZAP can see that traffic while the proxy is active, but **observing traffic does not mean active testing is authorized**.

A Context helps the team describe **which URLs belong to the application under evaluation**, exclude out-of-scope URLs, and in appropriate configurations manage authentication, users, technologies, or session handling. Setting in-scope is mandatory before considering an active scan.

### 10.2. How to Create a Context in Practice

In ZAP Desktop, once a lab URL appears in **Sites**, some versions support right-clicking the host/URL and choosing **Include in Context → New Context** (or editing Context Properties in the UI). Then:

1. Give it an identifiable name, such as `lab-orders-context`.
2. Review the added URL patterns; do not blindly trust auto-generated patterns.
3. Edit **include** to contain only authorized hosts/paths.
4. Add **exclude** rules for out-of-scope paths and actions that must not be tested.
5. Verify that the context captures the right API and app routes without spanning unauthorized SSO/CDNs.
6. Set **in-scope** using your ZAP version's feature and confirm the actual URLs are marked properly.
7. Record the scope in the run metadata.

If the menu differs across ZAP versions, you still must achieve the **same invariant**: the right URLs belong to the context; unauthorized URLs are outside active scan scope.

### 10.3. Host and Path Scope Patterns

Suppose a hypothetical staging app has host `app.staging.example.test`, using the standard HTTPS port. An illustrative regex for the **target host**:

```regex
https://app\.staging\.example\.test(?::443)?(?:/|$).*
```

And some paths to consider excluding from **active testing**, depending on contract/application:

```text
POST /api/orders/{id}/capture-payment
DELETE /api/accounts/{id}
POST /admin/send-external-notification
GET  /logout
```

The second block is a **behavioral catalog**, not regex to copy straight into ZAP. If putting exclusions into include/exclude rules, write syntax matching ZAP's matching semantics, test path/method variants, and exclude disruptive scan types appropriately. **URL regex cannot necessarily restrict HTTP methods**, so you also need a scan plan, permissions, and test fixtures. Do not rely on a single regex to guarantee active scanning will not accidentally invoke state-changing operations.

### 10.4. Why You Should Not Include the Entire Internet

An overly broad configuration, such as matching every host/URL, can pull redirects to an out-of-scope IdP or third-party CDN into the test list. When running spider/active scan, this can exceed authorization, cause unexpected load, or capture sensitive data.

**Scope must be enforced in layers:** context/include-exclude, approved target list, network allowlist, test identities, and scan profile. Time/rate limits do not replace testing authorization.

### 10.5. SSO and Out-of-Scope Hosts

SSO login may require the browser to redirect to an identity provider. You may be **authorized to pass through the IdP to authenticate a test account**, without being authorized to actively scan that IdP.

Separate clearly:

- **Traffic observed:** requests allowed through the proxy to complete login.
- **Traffic allowed to test:** hosts/paths with permission for respective passive/active tests.
- **Active scan target:** specific list approved by the owner.
- **Sensitive data:** auth codes/tokens/cookies that must be protected regardless of host.

Do not add a third-party IdP to scan scope simply because it appears in the Sites tree.

### 10.6. ZAP Safety Modes

ZAP Desktop has **Modes** such as Safe, Protected, Standard, or Attack depending on version/UI. Conceptually:

- **Safe** restricts potentially dangerous actions in ZAP; suitable when the goal is observation.
- **Protected** restricts potentially impactful actions to URLs marked in scope; authorization and job type still matter.
- **Standard/Attack** is neither legal nor operational permission to test.

Choose a conservative mode when starting, and **do not run an active scan unprompted**. Even when the UI shows Safe/Protected, the owner must still verify config, scope, job triggers, and network boundaries before active scanning. An application mode does not replace testing authorization.

## 11. Login, Sessions, and Positive Control Verification

### 11.1. An Authenticated Browser Does Not Equal an Authenticated Scanner

You may log in within a browser while another ZAP job fails to reuse the right cookie/token or loses its session after a timeout. ZAP might even receive many requests while all protected endpoints return 302, 401, or 200 login HTML.

Before evaluating auth-required routes, set up an **auth canary**:

```text
Target deployment: orders-staging, digest D_lab
Test identity: alice-lab (role=customer, tenant=A)
Expected canary: GET /api/me
Expected: 200, application/json, subject=alice-lab, tenant=A
Negative control: bob-lab (tenant=B) cannot read ORDER-A
Fixture: ORDER-A belongs to tenant A and exists
```

This is a test pattern, not a default API in every application. You must have real test users/fixtures in the lab and pick an endpoint with clear semantics.

### 11.2. Four Steps to Verify Auth

1. Use the test browser/profile through ZAP and log in via the authorized workflow.
2. In History, confirm that requests to the **target API** passed through the proxy.
3. Call the canary returning identity/role/tenant information and verify JSON/schema.
4. Test one **authorized** test resource and one negative authorization control, then verify the outcomes.

Do not use real emails/passwords, do not copy bearer tokens into documentation, and do not screenshot cookie values into broadly shared tickets. You can record **token present: true** and a request ID instead of the token itself.

### 11.3. Reasons an Auth Canary Fails

| Symptom | Possibility | Action |
| --- | --- | --- |
| GET API → 302 login | Session expired / not logged in | Inspect redirect chain, auth workflow |
| 200 HTML login instead of JSON | Client auto-followed redirect | Inspect Content-Type/body; do not mark PASS |
| 401 | Missing/wrong token, cookie, audience | Check test identity configuration |
| 403 | Role/tenant unauthorized or CSRF policy | Verify expected behavior; do not bypass |
| 404 | Wrong fixture/route/version or existence hiding | Check synthetic resource and route plan |
| 429 | Rate limit or WAF | Stop/tune within scope; do not speed up blindly |
| 5xx | App/downstream unhealthy | Stop per policy, postflight check |
| 200 JSON but wrong subject | Logged in as wrong user/tenant, session contamination | INVALID_AUTH_CONTEXT; do not scan protected paths |

A 403 status may actually be the **correct security test result** in a negative control, yet a **positive control failure** if an authorized user is blocked. Record the oracle per case rather than lumping all non-200 responses as errors.

### 11.4. ZAP Context Authentication and Users

ZAP provides capabilities for configuring authentication, session management, users, and forced user mode depending on version/add-ons. Merely adding users to a Context does not guarantee the scanner can log in; you must verify login mechanisms, logout, CSRF state, SSO redirects, token refresh, and test account permissions.

In this lesson, **prioritize manual explore with a test browser and a clear canary**. Moving to authenticated spidering/automation requires a dedicated test design with job profiles, fixtures, positive/negative controls, and status logs, rather than assuming everything works from a single tab's cookie.

### 11.5. Measuring Coverage by Target Rather Than Request Count

For example, suppose an application has a plan:

```text
12 planned targets:
  (method + normalized route + version + role + tenant + fixture)

9 targets:
  valid auth + positive baseline + intended check

3 targets:
  redirected to login or fixture missing
```

Conclusion: **9/12 targets had valid test conditions** in the specific plan; the remaining three targets are COVERAGE_INCOMPLETE/NOT_TESTED. Do not say the application is "75% secure." And certainly do not claim "100% coverage" because ZAP sent 1,000 requests to the homepage.

### 11.6. WebSockets, SPAs, and Non-Pure-HTTP Platforms

ZAP can observe some WebSocket flows or traffic via add-ons, but not all messages, service workers, or GraphQL operations are automatically analyzed by default. For systems using message queues or background jobs without HTTP ingress, you must supplement with SAST/integration tests and record **HTTP DAST NOT_APPLICABLE** when justified. Do not force ZAP HTTP tests onto non-existent paths.

## 12. Preparing Safe Scans and Understanding Limitations from the First Session

### 12.1. Why Not Click Active Scan Immediately Upon Seeing Sites?

Active testing can send unusual inputs, modify state, generate load, or invoke unintended endpoints. A **GET** function can also have side effects if the app is poorly designed. Simply having a host in the Sites tree is insufficient to assert permission to attack it.

Before any active scan, you need:

1. **Written/process approval** for host/route/method/environment.
2. Verified build/deployment identity.
3. Scope and exclusions tested against URL patterns.
4. Health/readiness baseline and stop conditions.
5. Test accounts, roles, fixtures, and cleanup/rollback.
6. Appropriate rate/concurrency/time limits.
7. API/browser positive controls and auth canary.
8. On-call monitoring, a scan kill channel, and incident logging.
9. No real payment/email/webhook flows triggered.
10. Postflight health, queue/DB state, and test data integrity verified.

If any mandatory condition is unmet, mark **NO-GO/INCOMPLETE** and do not perform active testing.

### 12.2. Passive Observation Also Requires Data Management

ZAP History can store:

- URLs with query strings containing personal information;
- Authorization headers, cookies, and CSRF tokens;
- JSON/Form request bodies and file uploads;
- response bodies containing personal data;
- redirect/SSO authorization codes;
- application errors exposing stack traces/config.

Even without active attacks, **traffic capture can still create data exposure risks**. Use synthetic users/fixtures, restrict raw retention, redact data in shared reports, and never send raw sessions to public channels.

### 12.3. Using Passive Scan as the First Verification Step

Once the browser proxy works, in an authorized environment:

- walk through several approved routes manually;
- inspect response headers/cookies/content types in History;
- wait for passive scan tasks to finish;
- review Alerts along with rules and evidence;
- cross-check observations against security policy and confirm the app is running the expected build.

For instance, a missing security header might be an ingress-layer finding; verify the **proxy, deployment, and actual application** before assigning responsibility. A tool alert is a hypothesis, not an unverified verdict.

### 12.4. Do Not Confuse "No Alerts" with "Not Tested"

| Situation | How to Report |
| --- | --- |
| Proxy unconfigured, History empty | NOT_OBSERVED / SETUP_INCOMPLETE |
| HTTP present, but only login page | AUTH_COVERAGE_INCOMPLETE |
| Right API present, passive queue unfinished | PROCESSING / REPORT_PENDING |
| API with right role, but only one method | PARTIAL_COVERAGE |
| Verified passive alert | FINDING_NEEDS_TRIAGE or CONFIRMED |
| Valid traffic, passive checks produced no alerts | NO_MATCHING_ALERTS_IN_TESTED_TRAFFIC |

The final status **is not a certification that "the application is completely secure."** DAST does not observe unexecuted source code, uninvoked code paths, or vulnerability classes outside the checks that ran.

## 13. Debugging Mismatches Between Proxy, Browser, and ZAP

### 13.1. Minimal-Change Diagnostic Workflow

A common lab mistake is changing **proxy port, browser, CA, DNS, auth, and target all at once**. When the flow finally works, you do not know which change fixed it and cannot write a runbook. Instead:

```mermaid
flowchart TD
    A["No valid request observed"] --> B{"Does direct target work?"}
    B -->|"No"| C["Fix app/host/network/health"]
    B -->|"Yes"| D{"Does cURL through ZAP listener work?"}
    D -->|"No"| E["Check host/port/listener/Docker namespace"]
    D -->|"Yes"| F{"Does History show cURL request?"}
    F -->|"No"| G["Wrong instance/bypass/config/history filter"]
    F -->|"Yes"| H{"Do browser requests also appear?"}
    H -->|"No"| I["Browser proxy/profile/bypass/cache"]
    H -->|"Yes"| J{"Are HTTPS/auth/route oracles valid?"}
    J -->|"No"| K["CA/TLS, login, fixture, schema"]
    J -->|"Yes"| L["Proxy preflight PASS; ready for passive exploration"]
```

Each step uses a **positive control with a known expected result**. You do not need an attack payload to prove the proxy is configured.

### 13.2. Troubleshooting Table by Symptom

| Symptom | Causes to Consider | Check / Fix |
| --- | --- | --- |
| Browser reports proxy refused | ZAP not running or wrong listener | Check Options, port, and instance status |
| Browser loads lab, History empty | Browser bypasses proxy or loopback | Launch browser from ZAP; check proxy/no-proxy list |
| Proxied cURL works, browser does not | Profile, system proxy, extension, cache, or CA | Use clean lab profile and inspect network panel |
| ZAP sees CONNECT, no HTTPS HTTP | CA/trust/TLS/mTLS or upstream proxy | Check lab trust and TLS state; do not disable verification |
| HTTPS fails only on one hostname | Cert/SNI/HSTS/pinning or target DNS | Verify hostname/cert and authorized conditions |
| Requests hang in browser | Breakpoint/intercept waiting for action or app timeout | Check Break/Continue status in ZAP and logs |
| ZAP sees CDN/IdP | Browser loaded external hosts | Mark out of scope; do not active test |
| Sites tree lacks APIs | Browser has not issued real API requests | Open a fixture journey and check network |
| API returns 200 HTML | Redirected to login in browser | Check Location, body, Content-Type, auth canary |
| API returns 401/403 | Missing auth or expected permission policy | Compare positive/negative oracles, role, and session |
| All APIs return 404 | Wrong route/version/host/fixture or gateway | Verify path and deployed artifact |
| Response 429 | Rate limiting/WAF | Slow/stop per policy; do not increase load |
| 5xx spikes during browsing | App/downstream unhealthy | Stop; log incident and run postflight |
| History mixes old traffic | Reopened persisted session or missing run marker | Distinguish timestamp/run ID; do not delete evidence arbitrarily |
| Passive alerts not yet shown | Queue still processing or rule unmatched | Check scan progress/rule coverage |
| Cannot save session | File permissions/disk space/large session data | Choose restricted path and check filesystem/permissions |

### 13.3. Breakpoints Making the Browser "Freeze"

ZAP can **intercept/break** requests or responses so the tester can inspect/modify traffic. If Break is accidentally enabled, the browser may hang because the request is paused at the proxy. Check the Break/Continue toolbar icon or corresponding status tab and only continue requests that are **safe and within scope**.

Do not try to solve this by restarting the app or clearing cookies when the cause is a request held at the proxy. Also do not modify requests that could alter real data without authorization.

### 13.4. Errors That Are Not Proxy Errors

An HTTP 404 from the lab app may reflect a non-existent route, not a proxy failure. A 403 in a negative authorization test may be the expected result. A certificate warning in a browser doing MITM through ZAP may be a trust setup error. A CORS error in JavaScript can occur in the browser even though the network request already appeared in History.

Therefore, record **expected vs actual response** and separate layers:

```text
Network/proxy: did the request pass through ZAP?
TLS: did the browser and ZAP establish a valid connection?
HTTP: what are the status/headers/body?
Authentication: correct subject/role/session?
Application: did the route/fixture meet the oracle?
Security test: which hypothesis was tested?
```

An issue in an earlier layer can **invalidate all conclusions in later layers**. Avoid analyzing SQL injection from a login page response.

### 13.5. Comparing Local Environments with Containers

| Client | ZAP | App | Addresses Requiring Special Attention |
| --- | --- | --- | --- |
| Host browser | Host ZAP Desktop | Host app | `127.0.0.1` can serve both listener/app if ports differ |
| Host browser | ZAP container | Host app | Browser uses published listener; container reaches app via suitable network |
| Browser container | Another ZAP container | App container | Use service DNS/network; do not assume shared loopback |
| CI runner | Remote ZAP service | Remote staging | Proxy and target must be allowed through firewall/DNS |

Before changing ZAP config for a container error, answer **which machine/container's process `127.0.0.1` points to**. This is the most effective debugging step for many "proxy is open but not capturing traffic" cases.

## 14. Saving, Classifying, and Protecting ZAP Session Data

### 14.1. Why Can a Session File Be Sensitive?

ZAP can store HTTP messages and configuration data used during discovery. Depending on version, session type, and enabled features, working data can include:

- internal URLs/paths, query parameters, and API versions;
- cookies, bearer/session tokens, and CSRF values;
- request bodies containing fixtures/PII;
- response bodies or stack traces;
- login history, redirects, and test-user identities;
- alerts along with request/response evidence.

A session file should not be treated as a "harmless" log. Do not attach the raw file to emails/PR comments or post it on a company-wide open wiki.

### 14.2. Separating Raw Sessions from Processed Reports

| Evidence Type | Purpose | Access Control |
| --- | --- | --- |
| **ZAP session/raw history** | Detailed analysis, request/response cross-checking | Restricted, by project/role |
| **Raw alerts/report** | Tracing rules, evidence, and tool version | Restricted or classified accordingly |
| **Sanitized summary** | Sharing findings, remediation guidance, coverage | Developers/release owners per permissions |
| **Run manifest** | Linking run ID, build, scan mode, status, file digest | Per audit policy |
| **Decision/triage event** | Recording reviewer, false positive, fix/exception | Authenticated workflow |

When redacting raw data into a summary, keep a **derived_from** link to the raw reference. Do not edit the raw file to delete a finding after a reviewer marks it false positive. A sanitized report can still contain sensitive URLs or code snippets; review against policy.

### 14.3. Redaction Is More Than Replacing the Authorization Value

Example of a sanitized log entry:

```text
GET /api/orders/{id}
Authorization: Bearer [REDACTED]
Cookie: SESSION=[REDACTED]
X-CSRF-TOKEN: [REDACTED]
role=customer-test, tenant=tenant-a-test
response_status=403
request_id=zap-lab-001-req-04
```

Tokens do not only live in headers; they can appear in queries, bodies, redirect Locations, cookies, nested JSON, multipart forms, or responses. Simple regex redaction is often insufficient; real data requires **schema-aware redaction, secret scanning, and risk-based review**.

### 14.4. Storing a Per-Run Manifest

```yaml
schema_version: "zap-session-evidence-demo-v1"
run_id: "zap-proxy-intro-001"
tool: "OWASP ZAP"
tool_version: "<captured-version>"
target_environment: "isolated-local-lab"
target_build_digest: "<captured-if-available>"
proxy_listener: "127.0.0.1:8080"
session_ref: "<restricted-session-reference>"
raw_report_ref: "<restricted-raw-report-reference>"
summary_ref: "<internal-redacted-summary-reference>"
session_sha256: "<actual-file-sha256>"
session_size_bytes: "<actual-size>"
http_history_validated: true
authentication_validation: "NOT_APPLICABLE_OR_VERIFIED"
active_scan_performed: false
end_at_utc: "<actual-time>"
```

This is an **internal template**, not a structure ZAP always exports automatically. In real files, size should be numeric and SHA-256 must be computed from actual bytes. Hashing verifies the file against a **trusted reference**; it does not prove producer or release origin if an actor can alter both the file and the hash.

### 14.5. Do Not Keep Sessions Forever

Choose retention based on sensitivity, audit purpose, organizational policy, and legal obligations. When retention expires, purge copies across CI artifact stores, caches, backups, drives, and shared locations per policy.

After the lab session:

1. Stop all proxy/scan operations that are no longer needed.
2. Exit the test browser profile and delete/revoke test tokens where appropriate.
3. Reset fixtures and check app health/state.
4. Store necessary reports in a restricted location, with a separate redacted summary.
5. Close ZAP cleanly; if using a temporary session, understand that History is not retained long-term.
6. Remove the ZAP CA trust from the test browser profile if no longer needed.
7. Restore browser/system proxy settings.

You cannot promise to erase every log in real environments once data has been shared; therefore, **minimizing capture at the source** is still better than trying to redact afterward.

## 15. From Manual ZAP Proxy to Evidence-Backed CI/CD

### 15.1. Manual Explore Establishes Discovery and Oracles

In the learning stage, you observe requests with a browser and verify:

- the right host/URL actually passes through ZAP;
- sessions/certificates work;
- the deployed build is the intended one;
- auth canaries/fixtures work;
- the Context restricts hosts/routes;
- responses/schemas are verified;
- scan mode is appropriate and the passive queue finishes;
- raw/status/evidence and untested boundaries are recorded.

This is the **input for building an automation plan**. Do not copy an unverified ZAP automation command and assume job completion equals safe testing.

### 15.2. Recommended Pipeline Model

```mermaid
flowchart TD
    A["Build approved artifact"] --> B["Deploy isolated staging"]
    B --> C["Verify digest + health + fixtures"]
    C --> D["Verify allowed target and proxy reachability"]
    D --> E["Authentication/role canary"]
    E --> F{"Preflight valid?"}
    F -->|"No"| X["NO-GO / INCOMPLETE + diagnostics"]
    F -->|"Yes"| G["Replay approved journey via ZAP"]
    G --> H["Passive analysis + optionally approved active checks"]
    H --> I["Wait / capture outputs and coverage"]
    I --> J["Postflight health and cleanup"]
    J --> K["Validate evidence + policy gate"]
```

Do not wire all out-of-scope routes into an active plan by default. Each workflow needs appropriate test fixtures, roles, scan types, time/rate limits, stop policies, and approvals.

### 15.3. Automation Launch Commands Are Directional Only

Some ZAP deployments support the **Automation Framework** and a command-line runner that accepts a plan. A common invocation pattern:

```bash
# Run only when a compatible ZAP and reviewed plan are in place.
# Paths/launchers are illustrative; no default file is included.
zap.sh -cmd -autorun /zap/wrk/lab-approved-plan.yaml
```

**Do not copy this command as a complete production pipeline.** Depending on version/image/OS, launchers, options, report jobs, and plan schemas may differ. Check documentation for the pinned version, inspect the actual plan file, and test in a lab.

The plan must describe the **Context, approved URLs, auth setup, job types, report exports, timeouts/stops, and scope** using structures supported by that version. If the app is only a local HTTP lab, verify where the ZAP instance runs before using localhost.

### 15.4. Essential CI Status Table

| Item | Required Status | Reason |
| --- | --- | --- |
| Scanner execution | COMPLETED/FAILED/TIMEOUT/CANCELLED | Distinguish run execution from findings |
| Target identity | MATCH/MISMATCH/UNKNOWN | Right build or wrong staging |
| Proxy/traffic | OBSERVED/NOT_OBSERVED | Did requests pass through ZAP? |
| Auth canary | PASS/FAIL/N/A | Right user/role/tenant? |
| Planned coverage | Target units and valid ratio | Do not count requests instead of security checks |
| Analysis status | VALID/PARTIAL/INVALID | Is the report eligible for evaluation? |
| Alerts/findings | Raw alerts + triage status | Are there hypotheses needing action? |
| Evidence status | STORED/FAILED/REDACTED | Traceable and safely shareable? |
| Final policy decision | PASS/WARN/BLOCK/INCOMPLETE | Release action per policy |

For example, if ZAP finishes and reports 0 alerts while the auth canary failed: **Execution=COMPLETED, Validity=PARTIAL/INVALID for protected routes, Gate=INCOMPLETE**—do not call it "DAST PASS."

### 15.5. Combining SAST and DAST in Their Proper Roles

Suppose Semgrep or CodeQL flags a potential missing object-level authorization check in a controller. ZAP/browser tests can verify this using two test users in the lab:

```text
User A, tenant A:
  GET /api/orders/ORDER-A
  Expected: own fixture data

User B, tenant B:
  GET /api/orders/ORDER-A
  Expected: access denied; no tenant A data
```

This is a valuable **runtime oracle** when the build, roles, and fixtures are right. ZAP does not automatically prove full authorization coverage just because a request is in History; assertions must be verified. Conversely, DAST not reaching a route does not refute a SAST finding.

### 15.6. Do Not Hide Scanner Failures with "continue-on-error"

In CI, you may allow diagnostic collection/upload steps to run when the ZAP process fails. However, you must preserve the **original scanner exit, missing/partial output, and auth/coverage status** and ensure the final gate evaluates accurately. Do not generate an empty report file to fake "0 alerts," and do not assume exit code 0 means no findings.

If a runner dies unexpectedly, late in-process cleanup steps may not run. Use observer/control-plane status and TTLs for fixtures/test credentials; do not promise shell cleanup always executes after a forced cancellation.

## 16. Hands-On Lab: Routing a Simulated HTTP App Through ZAP

This section provides an **end-to-end test path** requiring no real vulnerabilities and no active scan. Perform it only on a machine or lab environment you are authorized to manage.

### 16.1. Expected Outcomes

After the lab, you can simultaneously demonstrate:

1. The HTTP lab app is running on a defined port.
2. The ZAP listener is running on a **different** port.
3. A browser/cURL request is recorded in ZAP History.
4. Target host/path, response status, Content-Type, and test marker match expectations.
5. The Context includes only the lab host.
6. The ZAP session is protected or intentionally temporary.
7. No unapproved active scan ran.

### 16.2. Creating a Read-Only Lab App with Node.js (Optional)

If you **already have a real lab app running**, skip this mock creation step. If Node.js is available on the lab machine, the example below is a simple HTTP server returning only synthetic data. This is educational code, **has no authentication, and must not be exposed on a public network**.

```javascript
// Place in lab-app.mjs inside a dedicated lab workspace.
import http from "node:http";

const server = http.createServer((req, res) => {
  const url = new URL(req.url, "http://127.0.0.1:3000");
  res.setHeader("Content-Type", "application/json; charset=utf-8");
  res.setHeader("Cache-Control", "no-store");

  if (req.method === "GET" && url.pathname === "/health") {
    res.writeHead(200);
    res.end(JSON.stringify({ status: "ok", fixture: "zap-lab-only" }));
    return;
  }

  if (req.method === "GET" && url.pathname === "/api/demo") {
    res.writeHead(200);
    res.end(JSON.stringify({ id: "TEST-001", owner: "synthetic" }));
    return;
  }

  res.writeHead(404);
  res.end(JSON.stringify({ error: "not found" }));
});

server.listen(3000, "127.0.0.1", () => {
  process.stdout.write("Lab app listening on 127.0.0.1:3000\n");
});
```

Run in the lab environment:

```bash
node lab-app.mjs
```

The sample app uses port 3000; if it is already occupied, change both the server port and target URL in subsequent steps. Keep the server on loopback. Do not add real login endpoints or data-mutating APIs to the example just to generate traffic.

### 16.3. Step 1 — Test the Application Directly

Before opening ZAP, verify:

```bash
curl --noproxy "*" --max-time 10 --include http://127.0.0.1:3000/health
```

Expected from the **Node.js mock above**:

```http
HTTP/1.1 200 OK
Content-Type: application/json; charset=utf-8

{"status":"ok","fixture":"zap-lab-only"}
```

Actual headers may contain additional fields; what must be proven is **HTTP 200, JSON matching the fixture, and the right URL**. If the command fails, fix the app before configuring the proxy. Any later conclusions based on an unrunning app are unreliable.

### 16.4. Step 2 — Open ZAP and Select a Session

Launch ZAP Desktop; use a **temporary session** for quick practice or persist the session in a private area if practicing report review. Record session label `zap-proxy-intro-001` and scope manual/passive only.

Verify the listener at `127.0.0.1:8080`. If there is a port conflict, pick another port and update cURL/browser settings consistently.

### 16.5. Step 3 — Test cURL Through the Proxy

```bash
curl --proxy http://127.0.0.1:8080 \
  --noproxy "" \
  --max-time 10 \
  --header "X-Lab-Trace: zap-proxy-intro-001" \
  --include \
  http://127.0.0.1:3000/api/demo
```

In ZAP History, select the request with path `/api/demo` and verify:

- method GET and lab host/port;
- `X-Lab-Trace` header containing the synthetic marker;
- response 200, `application/json`;
- body containing `TEST-001`;
- timestamp belonging to the current session.

You do not need to enable Break or Active Scan to perform this step.

### 16.6. Step 4 — Launch the Browser Through ZAP

Choose **Quick Start → Manual Explore → Launch Browser** according to your supported UI, and enter `http://127.0.0.1:3000/health`. Verify that History shows the new request and the app returns JSON. If Launch Browser is unavailable, manually configure the proxy on a lab profile per Section 6 and verify.

If the browser displays the response properly but ZAP has no new request, check localhost/cache bypass, the active profile, and the ZAP instance. Do not mark proxy PASS from a browser screenshot alone.

### 16.7. Step 5 — Create a Context Restricted to the Host

Once the Sites tree shows host `127.0.0.1:3000`, add that host to Context `zap-lab-context` according to your version's UI. Inspect the URL patterns and ensure **no non-lab hosts** are included; do not bring unfamiliar CDNs/IdPs into scope.

For a read-only exercise, no active scanning is needed. If you want extra regex practice, use the URL `http://127.0.0.1:3000` with its explicit port in the pattern; test against a few in-scope and out-of-scope URLs. Note that **Context is a URL scope and does not authorize calling every HTTP method**.

### 16.8. Step 6 — Inspect History, Passive Alerts, and Save Evidence

Once requests are processed:

1. Check that passive tasks have completed if planning to export an alert summary.
2. Select requests/responses in History; record method, path, status, and schema.
3. Review Alerts without concluding vulnerabilities solely from tool labels; require evidence.
4. Record scanner version, timestamp, listener, target, Context, and count of validly verified requests.
5. If saving the session, choose a restricted location; if doing a temporary lab, avoid retaining unnecessary cookies or data.
6. Stop the Node app and lab browser after recording results.

**Do not interpret "0 alerts" on a mock JSON app as comprehensive security**: the mock lacks login routes, roles, databases, business workflows, or real vulnerability paths.

### 16.9. Lab Acceptance Report Template

```markdown
# ZAP proxy setup validation — lab

Run ID: zap-proxy-intro-001
Operator/team: <authorized-test-operator>
ZAP version: <captured-version>
Target: http://127.0.0.1:3000
Proxy listener: 127.0.0.1:8080
Session type: temporary / persisted-in-restricted-store
Context: zap-lab-context
Scope: local lab host only
Browser launch/proxy: <actual-method>

Health direct: PASS / FAIL
cURL through proxy: PASS / FAIL
History contains X-Lab-Trace request: YES / NO
HTTP status and Content-Type: <observed>
HTTPS inspection attempted: NO (HTTP-only lab)
Authentication: NOT_APPLICABLE (mock has no login)
Active scan: NOT_PERFORMED
Passive analysis state: <observed>

Evidence: <restricted-run-reference>
Known limitations: no auth/roles/real business routes tested
Cleanup: app stopped, proxy/profile restored
Final setup decision: PASS / INCOMPLETE
```

Placeholders must be replaced with **actual run** data before using this as a sign-off record. Do not write "HTTP proxy PASS" if only direct cURL succeeded with no request in History.

### 16.10. Controlled Expansion to HTTPS/Auth

Once the basic HTTP lab passes, you can choose an **authorized staging application** with HTTPS and dedicated test accounts:

- use a ZAP-launched browser or trust the ZAP CA **only in the lab profile**;
- verify requests are decrypted by ZAP and the target certificate/hostname is correct;
- set up an in-scope Context for the staging host;
- log in with a test user, call `/api/me` or an equivalent canary;
- verify role/tenant, positive fixture, and negative authorization control;
- save coverage results per route/role;
- stop if session drops, health degrades, or active test authorization is lacking.

This is an optional extension, not a requirement to use real accounts or scan unauthorized hosts.

## 17. Scenario Exercises with Answers

For each scenario, state the **layer where the issue occurred, evidence to collect, and next action**. All scenarios apply only to authorized lab/staging environments; do not test against production.

### Exercise 1 — Browser Works but ZAP History Is Empty

You start ZAP, open `http://127.0.0.1:3000/health` in your everyday browser, and see JSON. ZAP has no entries.

**Answer:** you cannot yet claim the proxy works. Check whether the browser uses the ZAP listener, loopback proxy bypass, profile, and cache. Use cURL with `--proxy`/`--noproxy ""` to verify the listener; try the ZAP-launched browser. Setup gate is **NOT_OBSERVED/INCOMPLETE** until History contains real requests.

### Exercise 2 — Misconfiguring the App Port as the Proxy

The lab app is on 3000, and the ZAP listener is on 8080. The browser is given HTTP proxy `127.0.0.1:3000` and reports a proxy error.

**Answer:** wrong address type. The browser must point its proxy to the **ZAP listener 8080**, while the target URL remains app port 3000. Update the setting in the test profile; do not change the app port unnecessarily.

### Exercise 3 — ZAP-Managed Browser Works, Regular Firefox Does Not

Quick Start → Manual Explore opens the app and History shows requests. A personal Firefox profile loads the app, but History does not change.

**Answer:** the ZAP instance works. The difference lies in **proxy settings/profile/bypass/cache** in regular Firefox. Do not modify a personal profile containing real cookies; use a test profile or ZAP-managed browser.

### Exercise 4 — HTTPS Reports a Certificate Error

The browser proxies through ZAP, but opening staging HTTPS hits a trust error while HTTP lab works fine.

**Answer:** inspect the **lab ZAP CA certificate**, browser profile trust store, and correct instance. Prefer a ZAP-managed browser or import the CA into an authorized test profile. Do not disable TLS verification system-wide or treat this error as a server vulnerability.

### Exercise 5 — ZAP Sees CONNECT but Cannot Read HTTPS Requests

History/logs show CONNECT to the target, but no decrypted GET/API responses.

**Answer:** the proxy may have seen the **TLS tunnel** without proving successful interception. Check trust, TLS/mTLS/pinning, proxy chain, and version. Record HTTPS coverage as **INCOMPLETE** for inspection goals until valid requests/responses appear.

### Exercise 6 — Both ZAP and the App Try to Use Port 8080

ZAP fails to start its listener because a Java app already occupies 8080.

**Answer:** choose another free proxy port or change the app port as authorized, and update the browser/cURL to match. Do not run two listeners on the same address/port; do not expose the proxy on a public network to avoid conflicts.

### Exercise 7 — Browser Hangs Even Though the App Is Healthy

Direct cURL to the app succeeds, while proxied cURL or the browser hangs. The Break icon is active in ZAP.

**Answer:** ZAP may be **holding the request for interception**. Check the Break/Continue tab, continue only safe authorized requests, and verify History. Do not restart the app when the cause is a breakpoint.

### Exercise 8 — 200 HTML Treated as API PASS

The scanner calls a protected API and gets 200. However, History shows a redirect to login, HTML Content-Type, and a login form in the body.

**Answer:** **AUTH_COVERAGE_INCOMPLETE**. You need a subject/role/tenant canary and expected JSON/schema. HTTP 200 after a redirect does not prove the API was tested.

### Exercise 9 — ZAP Accidentally Scans an Old Staging Build

A developer pushes a fix in a new commit, yet the staging gateway still routes to an old image digest. ZAP sees 200 JSON and 0 alerts.

**Answer:** target identity **MISMATCH**—the new fix cannot be verified. Cross-check build/replicas/deployment digest, deploy the right artifact, and rerun. A successful request does not confirm the version.

### Exercise 10 — Context Automatically Includes an External IdP

During login, the browser redirects to a vendor IdP. A learner plans to include that entire host in active scan because it appeared in the Sites tree.

**Answer:** observing traffic does not grant permission for active testing. Use the IdP only as an authorized part of the login flow; keep active scope on approved lab hosts/paths and protect auth codes/tokens. Check URL patterns and network allowlists.

### Exercise 11 — Context Regex Does Not Block DELETE

The Context includes all `/api/*` paths. A DELETE endpoint that removes fixtures receives requests from ZAP during testing.

**Answer:** URL regex **does not guarantee method or side-effect restrictions**. You need an approved method/action matrix, scan plan, stop policy, and fixtures; investigate side effects, clean up, and adjust scope. Do not treat Context URLs as sufficient safety.

### Exercise 12 — 1,000 Requests on a Single Public Route

ZAP History has 1,000 requests to homepage/CDN. Ten authenticated routes were never touched. The team reports 100% coverage.

**Answer:** wrong denominator. Coverage requires **method+route+version+role+fixture+check**. Protected routes are **NOT_TESTED**; do not use request count to substitute for security test coverage.

### Exercise 13 — API Returns 403 in a Negative Test

User B/tenant B attempts to read tenant A's ORDER-A and receives 403. A developer reports ZAP setup failed because there was no 200.

**Answer:** if this is a **negative authorization control** with clear fixtures and oracle, 403 may be the expected result. You must have a positive control proving user A can read ORDER-A; the same 403 on the positive control would indicate an auth/fixture error.

### Exercise 14 — Session Lost Mid-Scan

At the start of the session the authenticated canary PASSes, then the session expires. 6/12 protected targets redirect to login; ZAP reports 0 alerts.

**Answer:** only observations under valid conditions apply within that scope; the overall run is **PARTIAL/COVERAGE_INCOMPLETE**. Fix session refresh/auth setup and rerun the missing portion. Do not call "0 alerts = PASS."

### Exercise 15 — ZAP Session Committed to Repository

A teammate saves a ZAP session in the project folder and commits it alongside source code, containing test account cookies and internal HTTP responses.

**Answer:** this is a **data handling** incident. Restrict access, revoke/rotate test tokens per policy, assess sharing exposure, and handle copies/commit history per procedure. Move raw sessions to a restricted store and share only sanitized summaries. Session files are not ordinary source code.

### Exercise 16 — No Passive Alerts Immediately When Request Appears

You trigger one request, see the History entry, and immediately write "Passive 0 alerts."

**Answer:** check whether **passive scan processing** has finished for that traffic; even after completion, you can only conclude within the scope of observed rules/traffic. Do not use a single request as certification of zero vulnerabilities.

### Exercise 17 — ZAP Container Cannot Reach App on Host

A host browser opens `127.0.0.1:3000`. ZAP runs in a Docker container and reports it cannot connect to that URL.

**Answer:** loopback inside a container is not host loopback. Configure authorized Docker networking/service addresses or run ZAP Desktop on the host for learning. Do not expose `0.0.0.0` publicly without a firewall just to work around it.

### Exercise 18 — 429 Appears During Automated Scanning

A ZAP profile sends requests too fast, the app returns 429, and queues lag. The team wants to increase concurrency to finish the scan.

**Answer:** execute the approved **stop/slowdown policy**, record health/errors/partial coverage, and verify fixtures postflight. Increasing concurrency while the app degrades can cause greater impact. Only rerun within safe windows/limits.

### Exercise 19 — Batch Worker Has No HTTP Endpoint

A job that reads queues and writes files is told "the ZAP proxy must see at least 100 requests" before release.

**Answer:** HTTP DAST may be **NOT_APPLICABLE** for a job without HTTP ingress. Use SAST and integration/contract tests for source/sink and queue/file permissions; document the rationale. Do not fabricate fake requests to hit a KPI.

### Exercise 20 — Designing Your First ZAP Session for Your Lab

Fill in the following items and produce evidence within authorized scope:

```text
Run ID / operator / permission reference:
Target URL, owner and deployed build:
ZAP engine version and browser client:
Proxy listener host/port and topology:
Session type and restricted storage path:
Manual Explore or manual proxy configuration:
HTTP direct positive control:
HTTP proxied positive control and History request ID:
HTTPS CA trust setup (if HTTPS is in scope):
Context name / include / exclude / authorized methods:
Authentication/role canary if applicable:
Expected status, Content-Type and fixture:
Passive processing state:
Active scan approval: NO unless separately documented
Error/coverage gaps:
Evidence classification and retention:
Postflight health, cleanup and proxy/CA restoration:
Final setup decision: PASS / INCOMPLETE with reason:
```

**Passing criteria:** another appropriately authorized person can reproduce **browser/client → ZAP listener → right app/build**, confirm History holds the right request, and explain scope and security limitations without needing to view real cookies/tokens.

## 18. ZAP Session Initialization and Proxy Configuration Checklist

### Permissions, Environment, and Safety

- [ ] Only testing authorized hosts/environments with documented owner/scope?
- [ ] Separated lab/staging from production and avoided real user accounts?
- [ ] Synthetic test fixtures, reset path, and operational limits in place?
- [ ] Delete/permission-change/payment/external-notification endpoints identified?
- [ ] Active scan, spider, or state-changing replay not run unless approved?
- [ ] Stop and postflight procedure ready if app becomes unhealthy, 429/5xx appears, or side effects occur?
- [ ] Access permissions for ZAP sessions/raw History and retention policy clear?

### Starting ZAP and Session

- [ ] ZAP Desktop/instance running and actual version recorded?
- [ ] Identified Sites, History, Request/Response, Alerts, and Quick Start?
- [ ] Chose temporary or persisted session according to purpose?
- [ ] If persisted, storage location has restricted permissions and is not in a public repo?
- [ ] Run/session name and timestamp distinguish old data from new traffic?
- [ ] Not confusing ZAP session with HTTP login session?

### Proxy Listener and Topology

- [ ] Proxy listener enabled and actual host/port verified?
- [ ] Browser/client points to **ZAP listener**, not the app port?
- [ ] Target app runs at actual URL and direct health/control passes?
- [ ] No proxy/app port conflict?
- [ ] Listener not overly exposed to the Internet or unauthorized networks?
- [ ] Distinguished host loopback, container, and remote CI runner?
- [ ] If using an upstream proxy, permissions and network paths checked?

### Browser and HTTPS

- [ ] Tried ZAP-launched browser or manually configured lab profile?
- [ ] Checked proxy bypass for localhost/intranet/DNS?
- [ ] History recorded browser requests **from the current run**?
- [ ] If HTTPS, ZAP CA trusted only in the **test profile** and verified?
- [ ] Did not disable TLS verification globally or import CA system-wide unnecessarily?
- [ ] Distinguished the certificate the browser receives from ZAP vs the target's real certificate?
- [ ] For mTLS/pinning or browser policy, limitation documented clearly?
- [ ] Breakpoint/intercept not accidentally holding requests and stalling the browser?

### Requests/Responses and Evidence

- [ ] Direct cURL and proxied cURL produced expected results?
- [ ] For loopback cURL, no-proxy/bypass configuration checked?
- [ ] ZAP History has right method, scheme, host, port, and path?
- [ ] Request ID/trace marker, timestamp, and response status match?
- [ ] Content-Type/body/schema match business oracle, not just HTTP 200?
- [ ] Passive processing completed if drawing conclusions on passive alerts?
- [ ] Raw report has run ID/version/scope and is classified appropriately for sensitivity?
- [ ] Did not equate "0 alerts" with "0 vulnerabilities" or "all routes tested"?

### Context, Authentication, and Coverage

- [ ] Context include contains only authorized hosts/URLs?
- [ ] Context exclude and active scan plan do not target unauthorized IdPs/CDNs?
- [ ] Scope tested with positive/negative URLs instead of trusting an untested regex?
- [ ] Distinguished method/action permissions from URL patterns?
- [ ] Selected appropriate Safe/Protected mode without relying on mode instead of testing permission?
- [ ] If app has auth, canary returns expected identity, role, tenant, and schema?
- [ ] Positive fixtures and negative authorization controls exist for critical routes?
- [ ] Untested route/method/role/fixture marked NOT_TESTED or INCOMPLETE?
- [ ] Distinguished a logged-in browser from an actual authenticated scan job?

### Lab Wrap-Up and CI/CD Readiness

- [ ] Execution status, analysis validity, coverage, and policy decision recorded separately?
- [ ] Sessions/raw traffic not attached to public tickets/PRs?
- [ ] Sanitized report stripped tokens, cookies, PII, and sensitive URLs/queries per policy?
- [ ] Checked scan mode, approved plan, and time/rate limits before automating?
- [ ] If scanner/collector fails, final gate does not automatically turn into PASS?
- [ ] Postflight health, fixture cleanup, and test token revocation performed?
- [ ] Closed lab browser, restored proxy settings, and handled test CA after session?
- [ ] Signed off PASS/INCOMPLETE record with clear evidence and limitations?

## 19. Conclusion

**Initializing a ZAP session and configuring the proxy for a test application** is the essential step enabling a DAST run to observe the right running application. Before reading alerts, practitioners must distinguish **ZAP session**, **proxy listener**, **Context**, and **application login session**; route a browser or cURL through the listener; verify HTTPS/CA within lab scope; and confirm actual requests and responses appear in **History**.

A successful setup does not stop at the browser loading a page. It requires **direct and proxied positive controls**, the right target build/route/method, expected status and Content-Type, a Context restricted to authorized hosts, and auth/role/fixture canaries when the application is protected. If ZAP only sees login, traffic bypasses the proxy, or the scanner targets the wrong environment, the conclusion must be **NOT_OBSERVED/INCOMPLETE**, never "0 alerts = secure."

Only after the proxy flow is verified should the team collect passive evidence, protect sessions/reports, and prepare scoped checks for CI/CD. Active scanning is only appropriate with **approval, synthetic data, health/stop policies, limits, and cleanup**. Combining this DAST evidence with SAST analysis from Semgrep/CodeQL lets reviewers validate hypotheses against **the right source code and the right running application build**, avoiding both false alerts and testing gaps.
