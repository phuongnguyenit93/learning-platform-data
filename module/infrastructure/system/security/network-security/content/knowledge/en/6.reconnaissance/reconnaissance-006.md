# Banner leakage: service information disclosure in reconnaissance

When connecting to a service, a client may receive information about software, versions, operating systems, deployment structure, or intermediary components even before logging in. For instance, a public HTTP response containing `Server: nginx/1.24.0`, or a public error screen displaying a framework name and source code paths. Such clues help administrators inventory systems, yet can also help outsiders **identify technology stacks and narrow down the search for weaknesses**.

The phenomenon of **banner leakage** (information disclosure via service banners/identification signals) is a key topic in the **Reconnaissance** phase of the **SECURITY_NETWORK_SECURITY** module. Understanding how banners appear and how to verify them helps protect network infrastructure spanning firewalls, segmentation, VPNs, and IDS/IPS to DNS, web/APIs, wireless networks, and cloud services. This lesson focuses on inventorying, analyzing risk, and minimizing information disclosure on **authorized assets**.

## 1. What is a banner? When does it become leakage?

### 1.1. Banner and fingerprint concepts

A **banner** is a string or set of details a service provides during connection setup, protocol handshakes, request/response exchanges, or error displays. A banner may be an SSH/SMTP/FTP greeting line, HTTP headers, hostname, server version, or an error page containing deployment details.

**Service fingerprinting** is the process of inferring product type, version, or configuration from one or more signals: banners, protocol messages, headers, TLS certificates, error responses, and behavioral traits. Fingerprints **do not necessarily reflect the exact** running software: CDNs, reverse proxies, patched container images, custom configs, or compatibility layers can alter results from reality.

Comparison:

| Term | Meaning | Example |
|---|---|---|
| **Banner** | Message/metadata supplied by a service | `SSH-2.0-OpenSSH_9.x` |
| **Banner grabbing** | Reading protocol identification messages | Fetching HTTP response headers from a server you manage |
| **Fingerprinting** | Combining signals to identify technology | Inferring a reverse proxy sits in front of an application |
| **Information disclosure** | Unnecessary details exposed to entities that should not see them | Stack traces or internal paths shown on a public error page |
| **Vulnerability** | Exploitable weakness causing security impact | Component with an actual unpatched security flaw and a viable exploitation path |

**Seeing a product name or version does not prove a vulnerability exists.** Confirming risk requires knowing build numbers, patch status, configuration, exposure scope, and exploitation paths. A patch may be *backported* into an older version number, making conclusions from banners alone error-prone.

### 1.2. Necessary public info vs. excessive details

Not all identifying info is a flaw:

- SSH protocol identification lines carry protocol version and software identifiers; part of this data is a normal component of connection setup.
- TLS certificates must typically supply domain names and certificate fields so connecting clients can verify the server; this info is inherently public.
- HTTP headers such as `Content-Type`, `Cache-Control`, or certain proxy fields serve protocol functions.
- Conversely, **stack traces, server file paths, internal hostnames, unnecessary granular version numbers, image/container names, or configuration secrets** generally should not be returned to untrusted clients.

Distinguish **exposure surface** (what is visible) from **risk level** (what impact that info enables, and under what conditions). The goal is reducing unnecessary disclosure and fixing root flaws, not relying solely on hiding technology names.

## 2. Where do banners commonly leak from?

### 2.1. HTTP/HTTPS and API interfaces

Hypothetical response example:

~~~http
HTTP/1.1 200 OK
Server: nginx/1.24.0
X-Powered-By: Express
Content-Type: application/json
Via: 1.1 edge-gateway

{"status":"ok"}
~~~

Here:

- `Server` may indicate the web server or proxy returning the response.
- `X-Powered-By`, `X-AspNet-Version`, and `X-Generator` (when present) can reveal the platform, framework, or content generator.
- `Via`, cache headers, gateway headers, or CDN headers can hint at intermediaries; exact header semantics depend on the service.
- Cookie names, endpoint names, error messages, and HTML/JavaScript content can also help infer app structure even when `Server` is stripped.

A `Server: nginx` response header **does not confirm** the backend is nginx: it could be a reverse proxy fronting Java, Node.js, or another service. `X-Powered-By` may also be manually set, modified, or left behind by legacy systems.

Cases needing dedicated checks:

| Observation point | Information that may appear | Why it is easily missed |
|---|---|---|
| Main page returning `200` | `Server`, `X-Powered-By`, framework names | Dev teams test only normal functionality |
| `301`/`302` redirects | Gateway headers, target hostnames | Checking only the final URL |
| `400`/`404`/`405` errors | Default error pages, framework signatures, versions | Not testing invalid paths or methods |
| `500`/`502`/`503` errors | Stack traces, upstream hostnames, load balancer clues | Rare failures or errors generated at another layer |
| Internal APIs or admin UIs | Product names, build numbers, debug endpoints | Assessing only public domains |
| Static content and front-end assets | HTML generators, comments, sourcemaps, package names | Headers were hidden yet artifacts still disclose info |

Application errors should log details **to appropriate internal logs**, while client responses should provide concise messages and a correlation request ID for lookup.

### 2.2. SSH, SMTP, FTP, and other services

Several protocols emit greetings or identifiers by design:

~~~text
SSH-2.0-OpenSSH_9.x

220 mail.example.test ESMTP Service Ready

220 FTP service ready
~~~

These lines are illustrative only, not measurements from a live system.

| Protocol | Common signals | Points to evaluate |
|---|---|---|
| **SSH** | Identification string `SSH-2.0-...`, handshake capability list | Are product/build details exposed? Are key auth, MFA/bastion, and patches adequate? |
| **SMTP** | `220` line, hostname, `EHLO` capabilities | Are internal hostnames or product names exposed? Are SMTP, TLS, and relay configs secure? |
| **FTP** | `220` line, software name/version, status replies | Does the service actually need to be open? Can it be replaced with an encrypted protocol? |
| **HTTP proxy/load balancer** | `Server`, `Via`, proxy-generated error pages | Check both proxy-generated responses and backend responses |
| **Databases/network devices** | Greeting messages, connection/login metadata | Are admin ports exposed to unnecessary zones? Are sources and permissions restricted? |

Some banners are required by protocol standards or compatibility. **Do not blindly strip every identifying character** if doing so breaks handshakes, certificate checks, monitoring, or client compatibility. Disabling greetings does not replace authentication, patching, or blocking unauthorized access.

### 2.3. TLS, DNS, Wi-Fi, and cloud platforms

- **TLS:** certificates expose Subject, SANs, issuer, and validity dates; TLS policies and cipher suites reflect configuration. Domains appearing in publicly issued certificates and Certificate Transparency logs depending on context should not be treated as secrets.
- **DNS:** public records, server/service names, and certain TXT/SRV records can reveal infrastructure or vendor details. Control published content; DNS security is not achieved merely by hiding names.
- **Wi-Fi:** SSIDs and broadcast info can reveal organization names or network types. Hiding SSIDs does not replace strong Wi-Fi authentication, guest/employee segmentation, and access point hardening.
- **Cloud/CDN:** response headers, load balancer error pages, object storage endpoints, hostnames, or permission error messages can identify intermediary services. Ensuring secure public access settings, IAM, management paths, and data protection ranks higher than merely deleting headers.

In all four cases, evaluation must consider **who owns the information, who can view it, and why it is published**. A public domain serving HTTPS means something very different from an internal database hostname that belongs solely on a private network.

## 3. How does banner leakage support reconnaissance?

**Reconnaissance** is the process of building understanding of a system's surface before deciding subsequent analysis steps. From a defensive standpoint, assume publicly returned data can be aggregated into a technology profile.

~~~mermaid
flowchart TD
    A["Service surface visible to outsiders"] --> B["Metadata: headers, greetings, errors, certs"]
    B --> C["Hypotheses about tech, versions, and topology"]
    C --> D{"Verified against internal configs and inventory?"}
    D -->|"No"| E["Record as hypothesis, avoid false conclusions"]
    D -->|"Yes"| F["Cross-check patches, access rights, and defenses"]
    E --> F
    F --> G["Assess risk, remediate, and monitor"]
~~~

Outsiders can combine multiple clues to guess a component. For example, `Server` hints at a reverse proxy, cookie names hint at a framework, error text suggests an app type, and a public endpoint reveals supported tech. Yet **those remain hypotheses** until supported by proper evidence.

### 3.1. Two ways to gather signals

| Method | Examples in authorized operations | Limitations to understand |
|---|---|---|
| **Passive observation** | Reading existing responses in logs, browsers, inventory records, certificates, and public data | May be stale, incomplete, or describe a proxy rather than the backend |
| **Controlled active checking** | Sending normal HTTP/HTTPS requests to services you manage; checking error responses under approved test cases | Generates real traffic; needs scope, rate limits, and zero user impact |

Test only assets you manage or have authorization for. On production systems, use standard requests or staging environments first; never try to trigger disruptive faults or extract out-of-scope data.

### 3.2. Example assessment flow in an enterprise system

Suppose a system has:

~~~mermaid
sequenceDiagram
    participant C as Authorized client
    participant G as CDN / Reverse proxy
    participant A as API
    participant L as Internal logs

    C->>G: GET /health
    G->>A: Forward request
    A-->>G: HTTP 200 + backend metadata
    G-->>C: HTTP 200 + public headers
    C->>G: GET /nonexistent-path
    G->>A: Forward request
    A-->>G: HTTP 404 + application error
    G-->>C: HTTP 404 + necessary message
    A->>L: Log details for investigation
~~~

Examine **which component generates each header and error page**. If the CDN generates `502`, changing headers inside the application will not fix banners on CDN error pages. If the backend returns stack traces, merely configuring the proxy to hide `Server` will not fix data leakage in response bodies.

## 4. Safe testing practice in your own environment

### 4.1. Defining scope and test conditions

Suppose a test HTTP service runs on `127.0.0.1:8080`. Use that address only when you have **intentionally started a local service** on that port; if no service is running, a connection error is normal.

On Windows PowerShell, use `curl.exe` to avoid confusion with PowerShell's `curl` alias in some versions:

~~~powershell
# Fetch headers only for a resource you manage
curl.exe -I http://127.0.0.1:8080/

# View both headers and body for a nonexistent page
curl.exe -i http://127.0.0.1:8080/nonexistent
~~~

The `-I` flag uses HTTP `HEAD`. Some services handle HEAD differently from GET; thus HEAD output **does not fully represent** every handler path or error code. Use `-i` to inspect headers on normal responses, especially when checking error bodies.

For an HTTPS service **authorized for testing**, keep client certificate verification enabled in `curl.exe`; do not bypass TLS validation flags just to grab a banner.

Simulated output example:

~~~http
HTTP/1.1 404 Not Found
Server: nginx/1.24.0
X-Powered-By: Express
Content-Type: text/html; charset=utf-8

<h1>Page not found</h1>
~~~

Observation: `Server` and `X-Powered-By` disclose technology signals; the illustrative body does not expose a stack trace. One cannot conclude a security flaw solely from the displayed version numbers.

### 4.2. Using Java 11+ to read headers from a local service

With Java, you can build a small check that reads only specific known fields, avoiding logging every header since they may contain cookies or sensitive values:

~~~java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;

public class LocalBannerCheck {
    public static void main(String[] args) throws Exception {
        URI target = URI.create("http://127.0.0.1:8080/");
        HttpClient client = HttpClient.newHttpClient();
        HttpRequest request = HttpRequest.newBuilder(target)
                .method("HEAD", HttpRequest.BodyPublishers.noBody())
                .build();

        HttpResponse<Void> response = client.send(
                request, HttpResponse.BodyHandlers.discarding());
        System.out.println("HTTP status: " + response.statusCode());

        for (String name : new String[] {"server", "x-powered-by", "via"}) {
            response.headers().firstValue(name)
                    .ifPresent(value -> System.out.println(name + ": " + value));
        }
    }
}
~~~

This is an illustrative tool for **checking one local endpoint**, not a comprehensive security scanner. It does not probe error paths, test SSH/SMTP, or prove headers are hidden at other layers.

### 4.3. Recording findings as evidence

A concise inventory table:

| Field | Example entry | Purpose |
|---|---|---|
| Asset | Test web gateway | Identify owning system |
| Endpoint / status | `GET /` — `200`; `GET /nonexistent` — `404` | Distinguish different response branches |
| Response source | Gateway or application (confirmed) | Avoid fixing the wrong component |
| Exposed metadata | `Server: nginx/1.24.0` | Concrete evidence |
| Who can view it | Internet users / employees / admins | Determine exposure level |
| Expected impact | Discloses stack or version; no exploitation proven | Separate info disclosure from vulnerability |
| Existing controls | TLS, WAF, patching, segmentation, authentication | Assess residual risk |
| Owner, status | Platform team, pending verification | Establish accountability |

Never store or share raw headers containing `Authorization`, `Set-Cookie`, session tokens, or secret keys in reports. If evidence is needed, use redacted data and describe the exact location.

## 5. Assessing risk realistically

A verbose banner is typically an **informational finding**. Priority depends on actual potential impact:

| Situation | Interpretation | Reasonable action |
|---|---|---|
| `Server: nginx` on a public website | Generic component hint, usually low sensitivity | Record; maintain patches and security config |
| Public banner with exact version number | May help narrow technology scope | Minimize unnecessary metadata; verify actual patch state |
| Header revealing internal app name or hostname | May disclose topology or environments | Find header source; remove unnecessary details |
| Public error containing stack trace, file paths, SQL queries | Discloses far more implementation info than normal banners | Prioritize fixing error handling; keep secrets out of logs; assess impact |
| Admin console with product banner reachable from Internet | Combines exposure with privileged surface | Restrict admin paths, enforce strong auth, audit patches and logging |
| Service actually has an exploitable flaw | Risk lies in the flaw and exploit path, not just the banner | Patch/mitigate the flaw and shrink attack surface |

When evaluating, ask:

1. **Is the info public?** Reachable from the Internet, guest Wi-Fi, or only admin accounts?
2. **Is the data current or stale?** Does the gateway header accurately describe the backend version?
3. **Is the info sensitive?** A generic product name differs from usernames, internal hostnames, security configs, or auth secrets.
4. **Does it map to a verified vulnerability?** Check patches and configs in a trusted inventory, not just by looking up a version string.
5. **What compensating controls exist?** Segmentation, firewalls, VPN/ZTNA, IAM, MFA, rate limits, logging/IDS/IPS, and egress policies.
6. **What is the combined impact?** For example, a disclosed version alongside a public admin UI lacking access control.

**Hiding a version externally does not eliminate vulnerabilities.** A service still requires patching, hardening, authentication, and authorization even when returning no banner.

## 6. Reducing banner leakage layer by layer

### 6.1. HTTP servers and reverse proxies

In Nginx, common configuration to reduce version display in headers and default error pages:

~~~nginx
http {
    server_tokens off;
    # Other HTTP/server/location configurations...
}
~~~

**Limitation:** `server_tokens off` generally **strips the version**, yet does not guarantee removing the `nginx` name from headers; other reverse proxy/CDN layers may generate their own banners. Check the entire path before concluding remediation is complete.

In Apache HTTP Server:

~~~apache
ServerTokens Prod
ServerSignature Off
~~~

`ServerTokens Prod` typically trims the `Server` field to product info, while `ServerSignature Off` avoids signatures in Apache-generated error pages/footers. These do not handle framework versions exposed by the application itself.

In Node.js Express applications, disable the default header:

~~~javascript
app.disable('x-powered-by');
~~~

In Spring Boot, check error display settings so stack traces or internal details are never sent in public responses; for example:

~~~properties
server.error.include-message=never
server.error.include-stacktrace=never
server.error.include-binding-errors=never
~~~

These keys control error behavior only for the Spring Boot mechanism in use; they **do not guarantee** eliminating error pages generated by gateways, libraries, servlet containers, or other components. Verify framework versions and actual error handling paths before applying.

### 6.2. Consistent error handling

For APIs, error responses should return an **appropriate status code**, a simple message, and a correlation ID:

~~~http
HTTP/1.1 500 Internal Server Error
Content-Type: application/json
Cache-Control: no-store

{"error":"internal_error","requestId":"req-demo-123"}
~~~

Internal logs may keep stack traces for investigation, provided access is restricted and tokens, passwords, keys, and unnecessary PII are filtered out. `requestId` links public responses to internal events without disclosing implementation details.

Also test error cases not directly generated by the app: gateway timeouts, upstream unavailable, auth failures before reaching the backend, proxy errors, internal DNS failures, and static page errors.

### 6.3. Network services, devices, and management channels

For SSH/SMTP/FTP or management interfaces on firewalls, VPNs, and wireless gear, prioritize:

- **Expose only genuinely needed services**; block out-of-scope access via firewalls/ACLs, segmentation, or protected management channels.
- **Keep software and firmware patched** per inventory, audit config changes, and disable unused legacy protocols/capabilities.
- **Enforce strong authentication and least privilege**; use keys/bastions/MFA where appropriate, and control admin configuration and audit trails.
- **Configure sensible greetings** aligned with products and protocol standards; avoid internal hostnames, overly detailed build numbers, or unnecessary support info.
- **Monitor and rate-limit traffic** at ingress/egress; combine IDS/IPS with authentication, configuration, and telemetry logs.

Do not modify banners to **impersonate other products/versions** in ways that mislead internal inventory tools. If intentionally reducing disclosure, maintain reliable operational inventory internally.

### 6.4. Deployment pipelines, frontends, and cloud

Inspect sources beyond headers as well:

- Do not publish debug files, config backups, stack traces, build directory names, sourcemaps containing sensitive data, or internal manifests without necessity.
- Never place secrets in JavaScript bundles, HTML, error responses, or logs. Exposed secrets must be **revoked/rotated** and assessed for impact; deleting a file or header alone is insufficient.
- Review CDN, load balancer, API gateway, and object storage configs; each layer can emit its own headers and error pages.
- Manage DNS, TLS certificates, cloud IAM, public permissions, private endpoints, and management infrastructure according to real access needs.
- Maintain software, patch, and configuration inventories **internally** so operational visibility never relies on public banners.

## 7. Defensive architecture and relevant trust boundaries

~~~mermaid
flowchart LR
    subgraph NET["External / untrusted network"]
        C["Client"]
    end
    subgraph EDGE["Boundary 1: Public edge"]
        W["WAF / CDN / Gateway"]
    end
    subgraph APP["Boundary 2: Application service"]
        A["Web / API"]
    end
    subgraph OPS["Boundary 3: Management zone"]
        M["Inventory / Logs / Patch management"]
    end
    C -->|"HTTPS / client requests"| W
    W -->|"HTTPS / public responses and metadata"| C
    W -->|"Authorized / authenticated backend flow"| A
    A -->|"Controlled logs / inventory data"| M
~~~

A service can leak banners from **three places**: gateway-generated, backend passed through gateway, and deployment error pages/assets. Sitting behind a WAF or network segmentation restricts connectivity paths, yet does not automatically sanitize application error messages.

Connection to threat modeling:

| Asset or flow | Trust boundary | Concern | Control |
|---|---|---|---|
| Client → gateway | Internet → edge | Public headers disclose product or admin endpoints | Response config, path restrictions, WAF/rate limiting |
| Gateway → API | Edge → app | Backend headers/stack traces proxied publicly | Error handling, header sanitization, upstream auth, 4xx/5xx tests |
| API → logs | App → observability | Tokens, internal paths, or user data appear in logs | Log filtering, IAM, retention, correlation IDs |
| Staff → control plane | User → admin privilege | Admin UI reveals product name and control paths | MFA, VPN/ZTNA where appropriate, least privilege, audit |
| Service → DNS/IdP/cloud | App → third party | Infrastructure metadata spreads across domains | Endpoint management, egress, trust contracts, data controls |

Sound defensive design requires **sending across each boundary only the data the receiver truly needs**, while preserving sufficient diagnostic data inside secure observability systems.

## 8. Post-change verification

After changing configuration, verify via **behavioral testing** from the proper access vantage point:

| Test case | Before change (example) | Post-change criteria |
|---|---|---|
| `GET /` returns `200` | `Server: nginx/1.24.0` | No specific version emitted unnecessarily |
| `GET /nonexistent` returns `404` | Error page names framework | No internal paths or granular versions |
| Backend fails and gateway returns `502` | Error page leaks upstream hostname | Client sees only essential info; internal logs keep correlation ID |
| Access admin UI from Internet | Shows login or device banner | Unreachable outside approved admin paths |
| Multiple edges/regions/instances | One node hides headers, another does not | Policy and configuration applied consistently |
| Internal inventory tools | Relied on public header data | Still accurately tracks builds and patch levels via trusted internal sources |

When running verification:

1. Record endpoint, network zone, timestamp, response status, **sanitized** headers, and which component generated the reply.
2. Compare GET/HEAD, redirects, invalid paths, and gateway/application errors within authorized scope.
3. Check responses across multiple instances/regions for distributed services; avoid testing only one node.
4. Confirm banner changes do not break functionality, authentication, caching, CORS, or required protocol handshakes.
5. Run independent patch and secure-configuration checks. Close findings only after technical criteria and exposure levels are verified.

Do not run heavy load tests or force production faults. For hard-to-reproduce error branches, use staging, integration tests, or existing logs.

## 9. Real-world scenario: incomplete multi-layer remediation

An organization runs a web app behind a CDN, reverse proxy, and Java backend. Operations discovers external Internet headers reveal the reverse proxy's name and version. They strip `Server` on the proxy and confirm the homepage no longer displays version numbers.

However, when the upstream is temporarily unavailable, the CDN generates its own `502` page carrying its product signature. An application endpoint also returns an error message containing Java package names and container paths. Thus **two remaining disclosure sources sit at other layers**, so proxy changes alone do not resolve the overall risk.

Remediation steps:

1. **Locate each signal's source:** CDN, reverse proxy, or application; correlate logs and request IDs.
2. **Remove unnecessary metadata:** configure banners and error pages at every customizable layer.
3. **Fix application error handling:** return concise messages to clients, write details to protected logs, and strip secrets from logs.
4. **Verify foundational protections:** patch components, restrict admin paths, verify inter-layer authorization and internal flows.
5. **Re-verify:** check 200/301/404/500/502 branches, multiple instances, and external user perspectives.

**The verification conclusion** should state: "Restricted published version details on components A/B/C, verified across response branches X/Y/Z; patching and access protections tracked independently." This is far more accurate than claiming "all vulnerabilities fixed" simply because a banner disappeared.

## 10. Self-assessment exercise

**Context:** A retail system has a public gateway, a Spring Boot app in a private subnet, a database, and monitoring tools. During testing in a staging environment, the administrator sees:

~~~http
HTTP/1.1 404 Not Found
Server: gateway/2.3
Content-Type: application/json

{"error":"No handler found","trace":"at com.demo.order.OrderController..."}
~~~

From this response, answer:

1. Which identification signals are present? Which are in headers and which are in the body?
2. Can you conclude the backend runs gateway version 2.3 or that Spring Boot has a specific CVE? Why or why not?
3. At which layers must changes be made to prevent leakage across `200`, `404`, and `502`?
4. Why does hiding headers not replace patching, admin access restrictions, and API authorization?
5. How can you retain sufficient incident diagnostic detail without exposing stack traces publicly?

**Reference hint:** `Server` only reflects a signal from the observed response path, not proof of which backend emitted it. The body contains package/stack trace paths and should be replaced with a neutral error message plus a request ID. Both the gateway, application, and upstream error handlers must be checked; patching and access controls must be performed separately.

## 11. Banner leakage audit checklist

- [ ] Maintain an inventory of services, ports, endpoints, and owners per network zone or cloud account.
- [ ] Identify who can observe banners: Internet, guest Wi-Fi, employee network, other apps, or management zones.
- [ ] Check HTTP `Server`, `X-Powered-By`, proxy details, and 4xx/5xx error responses.
- [ ] Review greetings and protocol capabilities for SSH/SMTP/FTP when present and in scope.
- [ ] Distinguish protocol-required metadata (TLS, HTTP, SSH) from unnecessary deployment details.
- [ ] Cross-check identification signals against inventory and patch status; never infer vulnerabilities from version strings alone.
- [ ] Test CDN/gateway/load balancer/backend layers, multiple environments, and distinct response branches.
- [ ] Remove stack traces, internal paths, and sensitive data from public responses; keep internal logs properly access-controlled.
- [ ] Protect management interfaces with segmentation, firewalls, strong authentication, and least privilege.
- [ ] Record before/after evidence and confirm the system continues functioning properly.

**Key takeaway:** Banner leakage increases how much untrusted parties can observe about a service. Effective defense means **minimizing unnecessary metadata disclosure, maintaining accurate asset and patch management, restricting access surfaces, and controlling data at every network boundary**.
