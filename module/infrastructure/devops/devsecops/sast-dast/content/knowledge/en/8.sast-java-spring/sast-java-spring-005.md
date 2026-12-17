# Detecting SSRF in HTTP Clients and Outbound Service Calls

A Spring API may operate normally when given valid URLs, yet turn into a pivot into internal networks if that URL is user-controlled. **Server-Side Request Forgery (SSRF)** occurs when a server-side application performs network requests to a destination controllable by the caller while lacking necessary constraints on destination and connection behavior. The risk is not limited to fetching a web page's content: the application could reach administrative services, cloud environment metadata, internal endpoints, or partner services outside intended scope.

This lesson belongs to the **SAST Java and Spring** chapter of the **DEVSECOPS_SAST_DAST** module. The overarching goal of the module is distinguishing **SAST** (static security analysis) from **DAST** (dynamic security testing), choosing detection methods, reading and verifying findings, handling false positives, and integrating checks into CI/CD with Semgrep, CodeQL, and OWASP ZAP. Here, we focus on **data paths from untrusted sources to HTTP clients and external service calls** in Java/Spring, recognizing SSRF indicators in code, designing defenses, and verifying safely in test environments.

After studying this lesson, you will be able to:

- Describe SSRF using the **source → propagation → sink** model and distinguish it from browser-initiated resource loading or open redirects.
- Locate user-influenced URL/host/path flows in Spring MVC, REST APIs, webhooks, image fetchers, partner integrations, and asynchronous processing.
- Recognize relevant HTTP clients such as **RestTemplate, RestClient, WebClient, java.net.http.HttpClient**, and **URLConnection**.
- Read **CodeQL java/ssrf** findings and write an initial Semgrep taint rule for a clearly scoped group of sinks.
- Distinguish checking **URL syntax**, **destination allowlists**, **post-DNS IP addresses**, **redirects**, and **outbound network guardrails**.
- Build test suites that never touch unauthorized systems, verify false positives/false negatives, and integrate checks into CI/CD.

> **Principle:** If the business logic only needs to call predefined services, keep **HTTP destinations in server-side configuration** and let users choose **business identifiers**. Do not accept arbitrary URLs and attempt to "sanitize" them with a few string checks.

## 1. What Is SSRF and Why Are Java/Spring Apps Susceptible?

**CWE-918 (Server-Side Request Forgery)** describes situations where a server-side application can be induced to send requests to unintended destinations. A classic example is a "link preview" API allowing callers to supply a URL, after which the backend fetches the URL's content and returns part of the data.

~~~mermaid
sequenceDiagram
    participant U as API Caller
    participant S as Spring Backend
    participant C as HTTP Client
    participant T as Target Service
    U->>S: GET /preview?url=...
    S->>C: Build request to URL from input
    C->>T: Connect from server's network
    T-->>C: Response
    C-->>S: Body / status / connection error
    S-->>U: Preview result
~~~

Critically, **the second request originates from the server**, carrying network reachability, identity, proxy paths, or credentials that differ from the client's. Consequently, destinations unreachable directly from the client may still be reachable by the backend if outbound policies are unrestricted.

### 1.1. Features That Commonly Create an SSRF Surface

| Feature | Controllable Input | Server-Side Action |
|---|---|---|
| URL/article preview | **url** parameter | Backend fetches content from the URL |
| Avatar import by link | Image URL | Server downloads and saves the image |
| Webhook / callback | **callbackUrl**, **webhookUrl** | Server sends notifications to the URL |
| Partner sync | Partner code, host, or base URL | HTTP client calls external API |
| HTML-to-PDF / thumbnail generation | HTML, image links, CSS | Renderer fetches assets from URLs inside the document |
| Link health checker | Supplied URL/host | Server attempts connection or HEAD request |
| File/XML processing | Referenced paths/resources | Parser or library automatically fetches URLs |
| Background jobs reading queues | URL stored in message or database | Worker performs outbound requests |

Not every URL-handling function has SSRF. If an application only stores a URL string or returns it to the browser **without connecting to it itself**, examine other risk classes such as open redirect, XSS, or client-side requests. The hallmark of SSRF is **destination access performed from the server or server-side processing components**.

### 1.2. SSRF Can Cross Protocols and Layers

Most examples use **HTTP/HTTPS**, though some libraries handle other URL schemes or network transports. Analysis tools must inspect both the **constructed URL** and the **API actually opening the connection**. Calling **URI.create(...)** only constructs a URI object; that operation alone does not dispatch a request. Conversely, building an **HttpRequest** and calling **client.send(...)** or **RestClient.retrieve()** represents concrete outbound activity.

## 2. Source → Propagation → Sink Thinking for SSRF Detection

In SAST, an SSRF rule should answer three questions: **where does the data come from**, **how is it transformed**, and **where is it used to choose a connection target**.

| Component | Java/Spring Example | Meaning |
|---|---|---|
| **Source** | **@RequestParam**, **@PathVariable**, **@RequestBody**, **HttpServletRequest.getParameter**, queue data | Input controllable from outside |
| **Propagation** | Variable assignment, concatenation, **URI.create**, **new URL**, DTOs, helpers, service layer | Data continues influencing host/path/URI |
| **Sink** | **RestTemplate.getForObject**, **RestClient.uri(...).retrieve**, **WebClient.uri(...).retrieve**, **HttpClient.send**, **URL.openConnection** | Location where an outbound connection is prepared or executed |
| **Barrier/validation** | Fixed target selection, exact host match, disallowed IP blocking, no redirect following | Cuts or constrains data influence over the target |
| **Finding** | Alert indicating a potential flow from request to outbound URL | Hypothesis requiring code inspection and verification |

**A value marked tainted does not mean it holds an attack payload.** Taint merely states the value may be controlled by an untrusted source.

~~~mermaid
flowchart LR
    A["HTTP / queue / DB source"] --> B["Variable/DTO/helper"]
    B --> C["URL string or URI"]
    C --> D{"Is destination governed by policy?"}
    D -- "No / insufficient" --> E["HTTP client → outbound sink"]
    D -- "Yes" --> F["Only authorized destinations"]
    E --> G["SSRF finding requiring verification"]
~~~

Having the **source far from the sink** is common: a controller takes input, a service builds a URL, and a repository or gateway makes the HTTP call. Therefore, a rule matching only **RestTemplate.getForObject(...)** cannot evaluate the data origin, while a rule matching only **@RequestParam** cannot tell if the data ever reaches a sink.

## 3. HTTP Clients and Code Patterns to Watch

Java/Spring provides several ways to make requests. Spring Framework offers **RestClient** (synchronous, fluent), **WebClient** (reactive), **RestTemplate** (traditional synchronous API, now guided toward RestClient in newer Spring), and HTTP service proxies; each client can rely on different request factories/connectors. During review, inspect the **actual client configuration** rather than assuming every client shares the same redirect or DNS behavior.

| API | Location Carrying Target | What to Check |
|---|---|---|
| **RestTemplate.getForObject(url, ...)** | **url** in first argument | Where URL originates, String vs. URI, redirects enabled? |
| **RestTemplate.exchange(url, ...)** | **url** in first argument | Caller input, method, credentials, response handling |
| **RestClient.get().uri(uri).retrieve()** | **uri(...)** on request spec | User-supplied absolute URI? Does request factory follow redirects? |
| **WebClient.get().uri(uri).retrieve()** | **uri(...)** or **WebClient.create(baseUrl)** | Base URL, URI builder, Reactor Netty/other connector, redirects |
| **HttpRequest.newBuilder(uri) + HttpClient.send(...)** | URI of HttpRequest | Data origin; HttpClient **followRedirects** policy |
| **new URL(...).openConnection()** | URL in constructor; connects when connection used | Scheme, host, redirects, protocol handlers |
| **HttpURLConnection / Apache HttpClient** | URI/HttpHost or constructed request | Redirect strategy, proxy, target validation |
| **Feign / HTTP interfaces** | Configured URL, dynamic target, or method argument | Which client backend sends requests, can host/path be overridden? |
| **Indirect integrations** | Image loaders, PDF renderers, XML parsers | Do they fetch secondary assets or switch protocols? |

**A call to an HTTP client is not automatically a vulnerability.** For instance, a server-configured destination where a request only sets an encoded query parameter and redirects/egress are blocked differs sharply from accepting a full user-supplied URL.

### 3.1. Severity Varies by Which Part of the URL Is Influenced

| Caller-Controlled Data | Primary Risk | Checks to Perform |
|---|---|---|
| Entire URL | Can alter scheme, host, port, path | Prefer removing this design; if unavoidable, enforce strict constraints |
| Host/subdomain | Can redirect to another system | Exact host allowlist match; verify DNS and socket connection |
| Port | Can reach services on other ports | Allow only approved ports |
| Path | Can reach sensitive endpoints on a valid host | Path allowlist, business authorization, canonicalization |
| Query parameter | Affects input sent to target service | Encode/bind properly, check permissions and content limits |
| Redirect target | New target after 30x response | Re-validate every hop or disable auto-follow |
| DNS resolution | Hostname looks valid yet resolves to unauthorized IP | Verify IPs and bind connection to the checked address |
| Outbound headers/credentials | Token leakage upon redirect or host change | Block sending credentials outside verified destinations |

## 4. Risky Example: User URL Flowing Directly into RestTemplate

The code below intentionally lacks destination controls:

~~~java
import jakarta.servlet.http.HttpServletRequest;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.client.RestTemplate;

@RestController
class PreviewController {
    private final RestTemplate restTemplate = new RestTemplate();

    @GetMapping("/preview")
    String preview(HttpServletRequest request) {
        String target = request.getParameter("url"); // SOURCE
        return restTemplate.getForObject(target, String.class); // SINK
    }
}
~~~

**Taint path:** **request.getParameter("url") → target → RestTemplate.getForObject(target, ...)**.

Whenever a backend uses a **url** parameter to pick a network destination without constraints, investigate SSRF. You do not need a specific malicious URL to recognize the risky design.

**Items to verify during triage:**

1. Can external callers or low-privilege accounts call **/preview**?
2. Is **target** replaced by a fixed URL or validated at another layer?
3. Does the client follow redirects, route through a proxy, or connect to resolved DNS hosts?
4. Does the backend have outbound paths to internal networks, cloud metadata, or other systems?
5. Do the response, status, latency, or error messages leak connection details?
6. Are response size limits, timeouts, and rate limits enforced? These mitigate impact, **they do not replace destination validation**.

### 4.1. Variant Using WebClient

~~~java
import org.springframework.web.reactive.function.client.WebClient;

class LinkPreviewService {
    private final WebClient webClient = WebClient.create();

    String load(String urlFromRequest) {
        return webClient.get()
                .uri(urlFromRequest) // Dynamic URL from caller
                .retrieve()
                .bodyToMono(String.class)
                .block();
    }
}
~~~

**bodyToMono(...).block()** illustrates where the request executes and reads the result, not a recommendation to block throughout a reactive application. When the URL comes from outside, check caller flows and client/connector configuration. In particular, a **fixed baseUrl does not guarantee safety** if code still lets a user-supplied absolute URI override the destination.

### 4.2. Variant Using Java HttpClient

~~~java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;

class DownloadService {
    private final HttpClient client = HttpClient.newHttpClient();

    String download(String rawUrl) throws Exception {
        HttpRequest outgoing = HttpRequest.newBuilder()
                .uri(URI.create(rawUrl))
                .GET()
                .build();
        return client.send(outgoing, HttpResponse.BodyHandlers.ofString()).body();
    }
}
~~~

**URI.create(...)** merely parses/builds a URI. The target is actually connected to when **client.send(...)** runs. A SAST engine may treat the request-building step as a representative sink when it knows that request gets sent; during review, read the full execution flow.

### 4.3. Why Simple Regex or Substring Checks Are Usually Insufficient

This validation pattern is **inadequate**:

~~~java
if (rawUrl.contains("partner.test")) {
    return restTemplate.getForObject(rawUrl, String.class);
}
~~~

This condition does not constrain the **actual hostname**, since another string can contain **partner.test** in the path, query, userinfo, or a lookalike domain. Likewise, **startsWith("https://partner.test")** can accept unintended longer hostnames.

Parse URLs using **URI**, inspect **getScheme/getHost/getPort/getUserInfo**, perform exact host matching, and enforce constraints at connection time. Moreover, **a valid host at parse time does not prove a valid network destination after DNS or redirects**.

## 5. Preferred Remediation: Select Destinations from Server-Side Data

In many workflows, users only need to select a record, image, or partner, **not decide the entire URL**.

Instead of accepting:

~~~text
GET /preview?url=https://some-server.example.test/path
~~~

design:

~~~text
GET /catalog/items/ITEM_42
~~~

The backend manages the service host and endpoint structure. An example using **Spring RestClient** with a JDK HttpClient configured **not to follow redirects**:

~~~java
import java.net.http.HttpClient;
import java.time.Duration;
import java.util.regex.Pattern;

import org.springframework.http.HttpStatus;
import org.springframework.http.client.JdkClientHttpRequestFactory;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.client.RestClient;
import org.springframework.web.server.ResponseStatusException;

@RestController
class CatalogController {
    private static final Pattern ITEM_ID =
            Pattern.compile("[A-Za-z0-9_-]{1,40}");

    private final RestClient catalog;

    CatalogController() {
        HttpClient httpClient = HttpClient.newBuilder()
                .connectTimeout(Duration.ofSeconds(3))
                .followRedirects(HttpClient.Redirect.NEVER)
                .build();

        catalog = RestClient.builder()
                .baseUrl("https://catalog.staging.example.test")
                .requestFactory(new JdkClientHttpRequestFactory(httpClient))
                .build();
    }

    @GetMapping("/catalog/items/{id}")
    String item(@PathVariable String id) {
        if (!ITEM_ID.matcher(id).matches()) {
            throw new ResponseStatusException(
                    HttpStatus.BAD_REQUEST, "Invalid item id");
        }

        return catalog.get()
                .uri(b -> b.pathSegment("v1", "items", id).build())
                .retrieve()
                .body(String.class);
    }
}
~~~

**Why is this structure better than the previous example?**

- The upstream destination **catalog.staging.example.test** is server-defined; users pass no scheme/hostname/port.
- Users only pass an **id identifier** matching an allowed character set and length.
- **pathSegment(...)** builds paths segment by segment; it does not arbitrarily prepend a user-supplied URL.
- The JDK HttpClient in this example uses **Redirect.NEVER**, preventing automatic redirects to other hosts via Location headers.
- Production deployments should also add read timeouts/response-size caps, status handling, egress policies, TLS trust checks, and business authorization as needed.

**Important limitation:** This example reduces SSRF surface via a **fixed destination**. It does not replace DNS/destination verification and egress policies; a misconfigured hostname or compromised DNS could still point outside authorized targets. **Never pass an absolute URI from the request** into this RestClient, as doing so breaks the design boundary.

### 5.1. When a System Integrates with Multiple Partners

Instead of taking a URL, let the caller pick a **partnerId**, then map server-side:

~~~java
import java.net.URI;
import java.util.Map;

class PartnerRegistry {
    private static final Map<String, URI> ENDPOINTS = Map.of(
            "alpha", URI.create("https://alpha.partner.test/v1"),
            "beta", URI.create("https://beta.partner.test/v1")
    );

    static URI endpointOf(String partnerId) {
        URI endpoint = ENDPOINTS.get(partnerId);
        if (endpoint == null) {
            throw new IllegalArgumentException("Unknown partner");
        }
        return endpoint;
    }
}
~~~

The list here uses illustrative **.test** hosts. In real applications, endpoints must be governed and approved, with TLS/DNS/egress verified and permission to select partners checked. If a partner has multiple endpoints, maintain purpose-specific configuration rather than assembling arbitrary hosts from strings.

## 6. When Accepting a URL Is Unavoidable: Multi-Layer Validation

Some products genuinely need to fetch user-supplied URLs, such as an image importer or webhook service. This case is more complex and requires an explicit **outbound policy model**. No single regex guarantees safety.

### 6.1. URL Syntax Validation and Origin Allowlist

For systems permitting only a few hosts, start with a pure URI validator:

~~~java
import java.net.URI;
import java.util.Locale;
import java.util.Set;

final class UrlPolicy {
    private static final Set<String> APPROVED_HOSTS = Set.of(
            "images.partner.test",
            "media.partner.test"
    );

    static URI precheck(String input) {
        final URI uri;
        try {
            uri = URI.create(input);
        } catch (IllegalArgumentException ex) {
            throw new IllegalArgumentException("Invalid URL");
        }

        if (uri.isOpaque()
                || !"https".equalsIgnoreCase(uri.getScheme())
                || uri.getRawUserInfo() != null
                || uri.getHost() == null
                || uri.getRawFragment() != null) {
            throw new IllegalArgumentException("URL not allowed");
        }

        String host = uri.getHost().toLowerCase(Locale.ROOT);
        if (!APPROVED_HOSTS.contains(host)) {
            throw new IllegalArgumentException("Host not allowed");
        }

        if (uri.getPort() != -1 && uri.getPort() != 443) {
            throw new IllegalArgumentException("Port not allowed");
        }

        return uri;
    }
}
~~~

This validator:

- Accepts only **HTTPS** with an exact host from the allowlist.
- Rejects URLs containing **userinfo** (such as `@`), hostless opaque URIs, and unnecessary fragments.
- Restricts ports to default/443; path constraints can be added per business logic.
- Uses a parser to isolate the real host rather than calling **contains**.

**This is only a precheck, not a complete SSRF blocker.** For systems supporting Unicode/IDNA URLs, trailing dots in hostnames, or alternate representations, normalize with an appropriate library before exact matching. If such forms are unneeded, reject them instead of attempting custom transformations. Crucially, this function **does not check resolved IPs after DNS, does not pin connections, does not handle redirects, and does not block requests bypassing a proxy**.

### 6.2. DNS Is Not Proof of a Trusted Destination

A hostname **on the allowlist** can still resolve to a forbidden IP, such as loopback, link-local, unauthorized private networks, or cloud metadata IPs. Those IPs are not automatically wrong in every application: calling an **approved internal service** may legitimately use a private range, whereas fetching external Internet URLs usually requires rejecting them.

A policy should:

1. Confirm the hostname belongs to the list of **application-trusted destinations**.
2. Inspect **A and AAAA** records and classify IPs against permitted networks; reject special/unspecified IPs unless explicitly approved.
3. Ensure **the actual connection goes to the verified address**, avoiding "check DNS once, then let the HTTP client re-resolve on connect" (**DNS rebinding / TOCTOU**).
4. When connecting to a verified IP, preserve the **original host** so TLS SNI, certificate verification, and the HTTP Host header work properly; never disable TLS validation for "easier connecting."
5. Re-apply policy across retries, DNS fallbacks, proxies, and redirects.
6. Combine with **outbound firewall/egress policies** so the client cannot reach out-of-scope networks even if an application check fails.

Do not solve this by calling **InetAddress.getByName(host)** and handing the raw URL back to **RestTemplate/WebClient** with an independent resolver. Two resolutions can differ; transport, service mesh, or gateway support is needed to bind validation decisions to the actual connection.

### 6.3. Special Address Ranges to Include in Negative Testing

A reference list for **external URL fetching environments**:

| Target Group | Examples / Characteristics | Handling |
|---|---|---|
| Loopback | 127.0.0.0/8, ::1 | Disallow reaching local host unless explicitly approved |
| Link-local | 169.254.0.0/16, fe80::/10 | Block unauthorized link-local/metadata access |
| Private IPv4 | 10/8, 172.16/12, 192.168/16 | Block if external URLs must not reach internal networks |
| IPv6 ULA | fc00::/7 | Similar to private IPv4, per policy |
| Unspecified/multicast | 0.0.0.0, ::, multicast ranges | Never treat as valid external target IPs |
| IPv4-mapped IPv6 and alternate encodings | Representations mapping back to IPv4 | Normalize and apply the same IP policy |
| Cloud instance metadata | Internal cloud metadata endpoints | Network-isolate, protect credentials; block access from external URLs |
| Approved partner service IPs | May be public or private | Allow only per specific approved list |

**An IP denylist alone is insufficient:** numerous address representations exist across IPv4 and IPv6, alongside DNS rebinding. Prefer **allowlists of permitted targets** enforced at connection time, augmented by blocks on sensitive ranges.

### 6.4. Redirects Must Be Validated Like New Requests

Suppose the initial URL uses a valid host, but the response returns:

~~~http
HTTP/1.1 302 Found
Location: https://other.example.test/internal
~~~

If the client auto-follows without validating the new destination, the initial URL allowlist loses effect. HTTP statuses **301, 302, 303, 307, 308** can trigger new requests; **307/308** can preserve request method/body.

The preferred handling for workflows not needing redirects is **disable auto-follow**. If following redirects is required:

- Re-check **scheme, host, port, path, and destination IP** on every hop.
- Cap maximum hops; reject loops and out-of-policy destinations.
- Never forward tokens, cookies, or Authorization headers to a different host without clear rationale and permission.
- Disallow switching to out-of-policy schemes or network transports.
- Log blocked redirects for investigation, but **never proactively access unauthorized destinations**.

In Java, example policy on **JDK HttpClient**:

~~~java
HttpClient client = HttpClient.newBuilder()
        .followRedirects(HttpClient.Redirect.NEVER)
        .build();
~~~

In Spring, redirect behavior depends on the actual **request factory/connector**. Supported Spring Boot versions configuring HTTP clients may provide options such as **redirects: dont-follow**; verify the exact version, client type, and where policy applies. Do not infer from the name **RestClient** or **WebClient** that default redirect behavior is identical everywhere.

## 7. Designing Semgrep Rules to Detect SSRF Flows

A SAST rule is valuable when it connects an **untrusted source** to an HTTP client's **destination argument**, rather than flagging every outbound call.

### 7.1. Narrowly Scoped Rule Specification

In the first iteration, focus on:

- **Language:** Java.
- **Source:** return value of servlet **getParameter(...)**.
- **Sink:** **URL** argument passed to **RestTemplate.getForObject**, **getForEntity**, **exchange**.
- **Propagation:** assignments, string concatenation, and steps supported by the engine.
- **Sanitizer:** none declared, since no universal "URL sanitizer" exists.
- **Out of scope:** **@RequestParam** not flowing through getParameter, DTO request bodies, **RestClient/WebClient** and custom clients, queue/DB data, and cross-file flows depending on engine.

### 7.2. Illustrative Taint Rule

~~~yaml
rules:
  - id: java-servlet-input-to-resttemplate-ssrf
    languages: [java]
    severity: ERROR
    message: >
      Request-controlled data may reach a RestTemplate URL.
      Restrict outbound destinations before making the call.
    mode: taint
    pattern-sources:
      - pattern: $REQ.getParameter(...)
        exact: true
    pattern-sinks:
      - patterns:
          - pattern: $REST.getForObject($URL, ...)
          - focus-metavariable: $URL
      - patterns:
          - pattern: $REST.getForEntity($URL, ...)
          - focus-metavariable: $URL
      - patterns:
          - pattern: $REST.exchange($URL, ...)
          - focus-metavariable: $URL
~~~

**How to read this:**

- **$REQ.getParameter(...)** is treated as an input source. The sample may match similarly named methods on other objects; narrow by type/framework for higher precision.
- **$URL** is the argument affecting RestTemplate's target; **focus-metavariable** avoids treating every method argument as a sink.
- **mode: taint** requests data-flow analysis from source to sink as supported by the engine.
- Do not add **pattern-sanitizers** merely upon encountering helpers named **validateUrl** or **sanitizeUrl**; prove the helper enforces destination, redirects, and socket policy.
- The rule only catches modeled patterns; **it does not guarantee finding all SSRFs in Java/Spring**.

**Note:** This is an illustrative rule for learning rule design and must be tested with your team's Semgrep version. APIs, parameter ordering, overloads, and interprocedural/cross-file tracking depend on language and engine. To cover **RestClient/WebClient**, add rules or models for **uri(...)**, **baseUrl(...)**, URI builder callbacks, and request-sending context, then test non-executed request builders to curb false positives.

### 7.3. Positive/Negative Test Suite for the Rule

Assume two files **java-servlet-input-to-resttemplate-ssrf.yml** and **java-servlet-input-to-resttemplate-ssrf.java** share a base name. Illustrative test content:

~~~java
import jakarta.servlet.http.HttpServletRequest;
import org.springframework.web.client.RestTemplate;

class SsrfRuleExamples {
    void vulnerable(HttpServletRequest request, RestTemplate rest) {
        String url = request.getParameter("url");
        // ruleid: java-servlet-input-to-resttemplate-ssrf
        rest.getForObject(url, String.class);
    }

    void stillVulnerable(HttpServletRequest request, RestTemplate rest) {
        String name = request.getParameter("host");
        String url = "https://" + name + "/v1/data";
        // ruleid: java-servlet-input-to-resttemplate-ssrf
        rest.getForEntity(url, String.class);
    }

    void fixedHost(RestTemplate rest) {
        // ok: java-servlet-input-to-resttemplate-ssrf
        rest.getForObject(
                "https://catalog.staging.example.test/v1/items",
                String.class);
    }

    void valueAsPathData(HttpServletRequest req, RestTemplate rest) {
        String itemId = req.getParameter("id");
        // ok: java-servlet-input-to-resttemplate-ssrf
        rest.getForObject(
                "https://catalog.staging.example.test/v1/items/{id}",
                String.class, itemId);
    }
}
~~~

**Annotations in tests**:

- **ruleid:** line where the rule is expected to alert.
- **ok:** line where the rule should not alert.

In **valueAsPathData**, the URL host is constant; we still need to validate **itemId** per business rules, restrict paths, disable redirects, and enforce egress. This test only states that the **first-argument destination-URL SSRF** rule should not alert on a source used solely as a template variable in this specific case. If user input shifts the path to an unauthorized endpoint, that may be a separate authorization or path-injection flaw.

**Rule validation commands** in a prepared Semgrep CLI environment:

~~~bash
semgrep --validate --config rules/java-servlet-input-to-resttemplate-ssrf.yml
semgrep --test rules/
semgrep scan --config rules/java-servlet-input-to-resttemplate-ssrf.yml \
  --json --output ssrf-semgrep.json src/
~~~

The test suite must confirm **exact alert positions** with the active engine. If a rule fails to follow data flow through a helper or misfires on an overload, do not "edit expected outcomes to go green"—determine the root cause and rule limitations. Zero findings means **no match for the executed model**, never that the entire service is safe.

### 7.4. Planned Source/Sink Expansion

| Expansion | Sources/Sinks to Consider | New Tests to Add |
|---|---|---|
| Spring MVC **@RequestParam** | Parameter values passed directly to services | Annotated controllers, same-file and cross-file services |
| **@RequestBody** DTO | url, host, callbackUrl from JSON | Fields/Lombok getters, validation, aliases |
| Persisted webhook | URLs from DB or message queues | Second-order SSRF after background job runs |
| **RestClient** | .uri(...), .baseUrl(...), dynamic targets | Absolute vs. relative URIs, server-side baseUrl |
| **WebClient** | .uri(...), .baseUrl(...), Reactor Netty | Dynamic requests, client connectors, redirects |
| **java.net.http.HttpClient** | HttpRequest.uri/newBuilder then client.send | Builder without send vs. actual send |
| **URLConnection/Apache HttpClient** | new URL, openConnection, or execute | Schemes, redirect following, proxies |
| PDF/HTML rendering content | URLs in img/src, CSS, parsers | Secondary assets auto-fetched by renderer |

A rule "covering more APIs" is only truly useful when tested against both new **true positives** and new **false positives**. Measure cross-file analysis overhead as well to keep CI runtimes practical.

## 8. Reading CodeQL java/ssrf and Understanding Data Paths

**CodeQL** includes a Java security query ID **java/ssrf**, categorized as a **path-problem** mapped to **CWE-918**. This query finds paths where externally sourced data can influence network requests. In code scanning, reports can display sources, intermediate steps, and sinks.

### 8.1. Reading Findings via Six Questions

1. **What is the actual source?** Controller parameter, HttpServletRequest, DTO body, previously stored data, or message queue?
2. **Where does the data flow?** Assignments, string concatenation, URI builders, method calls, fields, or wrappers.
3. **Which client owns the sink?** RestTemplate, RestClient, WebClient, java.net.http, URLConnection, or another library?
4. **Which part of the URL does the user control?** Full URL, hostname, port, path, query, or only an ID?
5. **What boundaries are enforced?** Exact host allowlist, redirects disabled/validated, DNS+connection enforcement, egress?
6. **Can this path run in the target environment?** Conditional branches, permissions, feature flags, login state, and prerequisite data.

**Paths in CodeQL reflect the query's model**, and do not prove every runtime condition holds or that the endpoint is exploitable. When the source sits in a controller file and the sink in another HTTP gateway file, inspect the call chain and corresponding library models.

### 8.2. Common Points of Confusion During Triage

| Observation | Possible Explanation | What to Verify |
|---|---|---|
| Input reaches **URI.create(...)** | Creating a URI does not dispatch a request | Check whether the URI flows to client.send/retrieve/execute |
| Source only substitutes a **path ID** on a fixed host | May not alter host | Check URI builder, encoding, redirects, and endpoints on that host |
| Host compared against an allowlist | A validation mechanism exists | Check exact match post-parse, DNS checks, and every hop |
| URL generated from server-side partnerId mapping | Usually sharply reduces SSRF | Check whether callers can inject another absolute URI |
| 30x responses occur | Target may change after a valid URL | Check if client follows redirects and validates hops |
| Data comes from database | Could be a user-saved URL | Trace origin at write time; never assume DB is trusted |
| CodeQL reports no SSRF | Code may be safe or model/scope has gaps | Check version, sources/sinks, language build, ruleset |

**Example of engine evolution:** release notes for CodeQL Java/Kotlin version **2.26.1 (2026-07-15)** state that the **java/ssrf** query added sink modeling for the first argument of **WebClient.UriSpec.uri**. This illustrates that **detection coverage depends on query version and library models**; upgrading versions can surface new alerts without any application code change.

### 8.3. When Are Custom CodeQL Queries Needed?

Use custom queries/models when the organization relies on an HTTP wrapper outside standard libraries, for example:

~~~java
class PartnerGateway {
    String fetch(String remoteUrl) {
        return transportClient.callRemote(remoteUrl);
    }
}
~~~

If **callRemote** constructs an HTTP request internally, the engine needs to understand the **remoteUrl → outbound target** relationship. You can add source/sink models or flow steps depending on language and CodeQL version. Before writing new queries, test whether **java/ssrf** already catches a minimal test case; prefer filling actual model gaps instead of rewriting taint analysis for APIs already supported by standard libraries.

## 9. Java/Spring Patterns Easily Missed by SAST

### 9.1. Access Across Helpers or Multi-Layer Services

~~~java
class Controller {
    private final ReportService service;

    Controller(ReportService service) {
        this.service = service;
    }

    String preview(String reportUrl) {
        return service.load(reportUrl);
    }
}

class ReportService {
    private final RestTemplate restTemplate = new RestTemplate();

    String load(String target) {
        return restTemplate.getForObject(target, String.class);
    }
}
~~~

Here the source might come from **@RequestParam** in the real controller, while the service only receives String. **Intraprocedural** analysis will miss the source, whereas **interprocedural** analysis with proper models will connect it. Inspect call sites rather than concluding every **target** variable is untrusted.

### 9.2. Fixed Base URL That Can Be Overridden

Even when a client is created with a fixed base URL, **uri(...)** may still accept a caller-supplied **absolute URI**. During review, verify how URIs are built and which API honors baseUrl versus absolute URI precedence. **Having baseUrl configured does not prove SSRF is blocked.**

### 9.3. Host Concatenated into a String

~~~java
String host = request.getParameter("host");
String target = "https://" + host + "/v1/lookup";
~~~

The **https://** prefix does not restrict the host. SAST must propagate taint from **host** into the URL, even though the request did not pass an entire URL directly.

### 9.4. Data from Database, Cache, or Queue

A user may store **webhookUrl** in the database, and a background worker later uses that value to send requests. The sending endpoint may not appear within the original HTTP transaction, yet SSRF still applies. If source models include only HTTP controllers, alerts can be missed.

### 9.5. Renderers, Auxiliary Libraries, and Side Effects

A PDF generation service may fetch images/CSS/iframes from URLs inside HTML. Callers may never touch **RestTemplate** directly; the sink sits inside the rendering library. Tests must verify renderer sandboxing, blocking unauthorized networks, and secondary asset handling.

## 10. Classifying False Positives, False Negatives, and Test Gaps

### 10.1. Technically Grounded False Positives

A finding may be a **false positive** if you prove the flow from input to outbound host is **infeasible** or the destination is properly restricted. For instance, the user only picks a **partnerId** from an enum, the server maps it to a fixed URI, the client disables redirects, and outbound networking is restricted. Even then, document **layer-by-layer evidence**; never close an alert solely because a helper is named **isSafeUrl**.

Other causes include:

- The engine conflates inputs from two independent call sites.
- Merging **userSelectedId** with **serverConfiguredBaseUrl** fields on the same DTO.
- Ignoring a validation branch or early return guaranteeing only approved URLs proceed.
- Flagging **URI.create(...)** as a "sink" even though the URI is never used for a network connection.
- Missing a helper that maps enums → constant URLs.

### 10.2. False Negatives and Missing Models

A real SSRF vulnerability can go unreported when:

- The **source** is **@RequestBody.callbackUrl**, a queue, or a DB unrecognized by the rule.
- The **sink** is **RestClient/WebClient** or an unmodeled internal HTTP wrapper.
- Paths across helper files exceed **interprocedural** analysis limits.
- A rule treats **validateUrl** as a sanitizer even though it only runs string checks.
- The engine fails to track field mutations or async callbacks.
- Files are excluded from scan scope, builds fail, or scans time out.
- Redirects/DNS change targets **only at runtime**, outside string-to-sink models.

**Distinction:**

| Status | Meaning | Action |
|---|---|---|
| **Confirmed** | Feasible dangerous flow with real impact | Fix design, add regression tests |
| **False positive** | Technical evidence proves finding does not apply | Document rationale, add negative test case |
| **Needs investigation** | Missing facts on caller, client, or network | Gather more code, config, or test evidence |
| **False negative** | Confirmed real flaw missed by rules | Add positive test case, update model/rule |
| **Coverage gap** | Endpoint, library, or environment not scanned/tested | Document uncovered scope |
| **Accepted risk** | Real risk with time-bound approved exception | Follow approval workflow; never disguise as false positive |

Never treat **"ZAP did not find SSRF"** as proof dismissing a SAST alert; DAST may not reach the endpoint, lack the right account, or fail to observe outbound traffic.

## 11. Verifying SSRF Safely with Tests and DAST

Because SSRF involves internal networks, the preferred verification setup is an **isolated environment with mocked services**, never actively probing live networks, real metadata, or unauthorized systems.

### 11.1. Setting Up the Test Model

- Spring app running in an authorized **staging or test container**.
- An **HTTP stub** representing an allowed host, logging received requests.
- Another **HTTP stub** representing a forbidden host, used strictly as a connection counter within the test network.
- A valid-host stub returning HTTP **302** to the forbidden stub to test redirects.
- Network egress policy allowing the app to reach only required targets; all others blocked.
- Dummy accounts and data; credentials redacted from requests/responses in logs.

~~~mermaid
flowchart LR
    T["Test client / ZAP"] --> A["Spring test app"]
    A --> P{"Check URL policy"}
    P -- "Allow" --> H["Allowed HTTP stub"]
    P -- "Block" --> X["No outbound request"]
    H -. "HTTP 302" .-> R["Redirect guard"]
    R -- "Forbidden target" --> X
    N["Egress policy"] -. "Restrict outbound path" .-> A
~~~

The crux is checking **actual outbound requests**, not just API status codes: returning 400 does not prove no connection occurred if the app attempted the connection first and handled the error afterward.

### 11.2. Minimum Test Matrix

| Input or Scenario | Expectation | Evidence to Collect |
|---|---|---|
| Valid ID, server-configured host | Allowed | Allowed stub receives one request at exact path |
| Arbitrary URL outside allowlist | Rejected | Forbidden stub receives **0 requests** |
| Lookalike host with matching suffix | Rejected | No outbound connection |
| Disallowed URL scheme | Rejected | No outbound connection |
| Unapproved port | Rejected | No outbound connection |
| Ambiguous userinfo/host | Rejected | Host parsed accurately and blocked |
| Allowed host redirects to forbidden host | Do not follow | Redirect target stub receives **0 requests** |
| Redirect chain exceeding limit | Halted | Hop count logged, no out-of-scope requests |
| Allowed host resolves to forbidden IP | Blocked at connect | Egress/transport log confirms no connection |
| Specially authorized internal network host | Allowed only in specific scope | Policy permits exact target and privilege |
| Large payload or slow response | Stopped by timeout/quota | Does not exhaust service resources |

URLs containing loopback, link-local, or metadata addresses serve as **test inputs against the policy layer or isolated stubs**; never turn them into real requests against live cloud/host infrastructure. To verify DNS rebinding scenarios, use a **controlled DNS/HTTP stub** serving scripted A/AAAA answers, never third-party Internet domains.

### 11.3. What Do DAST and Manual Testing Add?

**OWASP ZAP** helps inspect HTTP endpoints, collect requests/responses, and test authentication and role flows on staging. However, ZAP only sees **inbound traffic to the app and its responses** unless paired with outbound monitoring. To verify SSRF, combine ZAP evidence with **HTTP stub/egress logs** showing where the server attempted to connect.

If ZAP spots a request carrying a **url** parameter, that is only a starting point. Never run active scans spilling over to unauthorized hosts; control **scope, redirects, test accounts, and rate limits** on both scanner and application sides.

### 11.4. SSRF Finding Report Template

A report may include:

| Field | Content |
|---|---|
| Finding ID | CodeQL/Semgrep rule, CWE-918 |
| Code | Commit, file, method, source, sink, and call chain |
| Environment | Build/staging, application and HTTP client versions |
| Evidence | Authorized input request, sanitized stub/egress logs |
| Violated Policy | Unapproved host/port/path, redirect, or IP |
| Impact | Data read, state change, unintended network connection — state only what is verified |
| Status | Confirmed, false positive, needs investigation... |
| Remediation | Server-side target, URL guard, DNS/redirect controls, egress |
| Regression | Positive/negative tests, SAST/DAST re-run status |

Never store session tokens, Authorization headers, personal data, or sensitive service responses in public artifacts.

## 12. Integrating SSRF Checks into CI/CD with Semgrep, CodeQL, and ZAP

A pipeline should detect early on PRs and verify under control after staging deployment:

~~~mermaid
flowchart TD
    A["Java/Spring pull request"] --> B["Build + unit tests"]
    B --> C["Semgrep rule tests + scan"]
    C --> D["CodeQL java/ssrf"]
    D --> E{"New findings exceed threshold?"}
    E -- "Yes" --> F["Triage source→sink, fix, add tests"]
    F --> A
    E -- "No" --> G["Deploy isolated staging"]
    G --> H["Verify URL policy and egress"]
    H --> I["ZAP / integration tests with HTTP stubs"]
    I --> J{"Any policy-violating outbound?"}
    J -- "Yes" --> F
    J -- "No" --> K["Store reports, coverage, exceptions"]
    K --> L["Release gate"]
~~~

### 12.1. Stage-by-Stage Checks

| Stage | Action | Reliability Criteria |
|---|---|---|
| Rule PR | Validate YAML, test **ruleid/ok** | Rule catches positive cases and avoids false positives on reasonable negative cases |
| Java PR | Semgrep/CodeQL scan on commit | Scans right modules/languages; build/extraction succeeds |
| Unit tests | Pure URL policy checks | Rejects lookalike hosts, wrong schemes, odd ports, bad paths |
| Integration tests | HTTP client with mocks/stubs + redirects | Proves real requests reach only allowed targets |
| Staging DAST | Scoped ZAP/manual tests, egress logs | Right accounts, endpoints, never touches outside services |
| Release gate | Triaged findings and coverage gaps | Failed or incomplete scans never treated as PASS |

### 12.2. Illustrative Semgrep Commands

Assuming rules and fixtures live in a dedicated directory with Semgrep CLI available:

~~~bash
semgrep --validate --config rules/java-servlet-input-to-resttemplate-ssrf.yml
semgrep --test rules/
semgrep scan --config rules/ --json \
  --output semgrep-ssrf.json src/
~~~

Configure **exit status**, severity thresholds, and finding handling per team CI policy. Generating a JSON report alone does not prove the job succeeded; store execution status, scanner version, and count of files actually analyzed.

### 12.3. Running CodeQL Java Intentionally

When configuring CodeQL code scanning for Java/Kotlin:

1. Select the modules/languages where the backend creates outbound requests.
2. Ensure build/extraction covers the code under review in the CodeQL database.
3. Verify the **java/ssrf** query is in the active query suite; record CodeQL and suite versions.
4. Review source–sink paths alongside request factory/connector settings and allowlist/redirect rules.
5. Never treat empty results as PASS if builds failed, files were skipped, or models were missing.
6. Upon version upgrades, check regressions because source/sink models may change, notably for WebClient/RestClient.

### 12.4. Setting Evidence-Based Quality Gates

- Block PRs on **new SSRF findings exceeding confidence and impact thresholds** per policy.
- For hard-to-verify findings, require code review and flow-specific tests rather than turning rules off.
- Separate **scanner failed/incomplete** from "scanner succeeded with zero findings."
- Record rationale, owner, and review conditions for time-bound exceptions.
- Track **true positives, false positives, false negatives**, and **coverage gaps** when upgrading libraries or changing HTTP clients.
- Add tests whenever changing request factories, service meshes, DNS resolvers, or redirect policies; those changes alter behavior even when input-handling code is untouched.

## 13. Practical Exercises and Solutions

### Exercise A — Identifying Source and Sink

~~~java
@GetMapping("/health/remote")
String check(@RequestParam String url) {
    return restTemplate.getForEntity(url, String.class).getBody();
}
~~~

**Question:** source, sink, and risk?

**Solution:** **@RequestParam url** is caller-controlled data, and **getForEntity(url, ...)** is the HTTP sink. Without destination boundaries at another layer, SSRF risk exists. Inspect callers, redirects, DNS/egress, and endpoint authorization.

### Exercise B — Distinguishing Server-Determined URLs

~~~java
@GetMapping("/catalog/{sku}")
String item(@PathVariable String sku) {
    return restTemplate.getForObject(
        "https://catalog.staging.example.test/items/{sku}",
        String.class,
        sku
    );
}
~~~

**Question:** Can we conclude SSRF solely because sku is user-supplied?

**Solution:** No. The host is hardcoded in the URL template and sku populates a path variable, so **outbound host** control risk is much lower than with free-form URLs. Still check path encoding, endpoint policy, redirects, and actual connections. Never confuse "no host-based SSRF found" with "every behavior of this endpoint is safe."

### Exercise C — Insufficient Allowlist

~~~java
URI uri = UrlPolicy.precheck(userSuppliedUrl);
return restTemplate.getForObject(uri, String.class);
~~~

**Question:** Is a precheck like section 6.1 enough on its own?

**Solution:** No. You must check DNS A/AAAA records and connect to the verified IP, validate every redirect hop or disable following, enforce egress limits, and configure the client. If RestTemplate re-resolves DNS after precheck, TOCTOU/DNS rebinding risks remain.

### Exercise D — CodeQL Alerts, Yet ZAP Finds No Issue

**Question:** Should the finding be closed?

**Solution:** Not hastily. Check whether ZAP reached the right endpoint, role, and conditional branches; verify whether the sink sends actual requests and check egress logs. If connection attempts are demonstrably blocked by evidenced policy, consider false positive/mitigated per workflow; if coverage is lacking, keep **needs investigation**.

### Exercise E — Writing Two Extra Semgrep Test Cases

**Prompt:** Create one case with **source from a request body through a service** to WebClient.uri(...) and one case with a **URL chosen via a server-side enum**, then evaluate the current rule.

**Hint:** The current rule only models **getParameter** and three RestTemplate sinks, so the WebClient case will likely go unreported: this is a **coverage gap**, requiring new rules/models. The server-side enum case should not alert if no taint reaches the host. Write separate regression tests to avoid over-broadening into false positives.

## 14. Common Misconceptions

| Claim | Accurate Understanding |
|---|---|
| "Having an HTTP client in code means there is SSRF." | Requires an untrusted source able to influence the outbound target. |
| "Checking that URL starts with https:// is enough." | HTTPS protects transport, not whether host/port/path are permitted. |
| "contains("trusted.test") is sufficient for an allowlist." | Parse and match exact hostnames, not substring searches. |
| "Once the host is checked, SSRF is impossible." | Redirects, DNS rebinding, IP connections, and egress can still shift targets. |
| "Blocking all private IPs solves every use case." | Authorized internal services may use private IPs; tailor policy to goals and enforcement. |
| "With a fixed baseUrl, another URI cannot change the host." | Absolute URIs or client configurations can override destinations; verify actual behavior. |
| "URI.create(...) makes a network request." | It only builds a URI object; trace onward to send/retrieve/openConnection. |
| "CodeQL java/ssrf always detects every WebClient call." | Depends on version, source/sink models, query suite, and request construction. |
| "Zero Semgrep findings means zero SSRF." | May miss sources, sinks, propagation, or cross-function analysis. |
| "ZAP failing to reproduce means SAST is a false positive." | ZAP may lack roles, endpoints, state, or outbound logs. |
| "Disabling redirects is enough for safety." | That is only one layer; host allowlists, DNS, ports, transport, and egress remain. |
| "Scan slightly out of scope to prove the flaw." | Inappropriate; use isolated stubs and authorized staging for evidence. |

## 15. Self-Assessment Questions

**Question 1.** Data flows from **@RequestParam url** through a service to **RestClient.get().uri(url)**. Is that a finding requiring investigation?

**Answer:** Yes. The flow shows external input influencing an HTTP client destination. Inspect target policy, actual requests, redirects, and network egress to verify.

**Question 2.** Why are **new URL(raw)** or **URI.create(raw)** insufficient as sinks confirming a request was made?

**Answer:** They may merely instantiate URL/URI representation objects. You must trace to the connection-opening/request-sending step or the client API consuming them.

**Question 3.** A host is on the allowlist, yet DNS returns an unauthorized internal address. Should the connection proceed?

**Answer:** No. Enforce IP policy on resolved addresses, ensure the transport connects to the verified address, and pair with egress enforcement.

**Question 4.** An external URL can redirect to an internal host in a single hop. Is setting max redirects to 2 safe?

**Answer:** No. Either validate every hop or disable auto-follow. Limiting hop count does not restrict destination.

**Question 5.** Can a Semgrep rule checking only **getParameter → getForObject** catch a webhook URL fetched from the database and called by WebClient?

**Answer:** Cannot be assumed; those sources and sinks fall outside the sample rule's scope. Dedicated models and regression checks are required.

**Question 6.** When should you use SAST, DAST, or both for SSRF?

**Answer:** Use SAST early to find source→HTTP client flows in code. Use DAST/integration tests on isolated staging to verify outbound requests, redirects, DNS/egress, and runtime behavior. Combine both when source code and authorized test environments are available.

**Question 7.** What is the preferred fix if the business only needs to fetch products by SKU?

**Answer:** Keep the upstream host in server configuration, accept a constrained SKU, build structured URI paths/queries, disable auto-redirects, and block outbound networking outside approved targets.

## References

- [OWASP — Server-Side Request Forgery Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Server_Side_Request_Forgery_Prevention_Cheat_Sheet.html) — allowlists, DNS pinning/TOCTOU, redirects, and defense in depth.
- [MITRE CWE-918](https://cwe.mitre.org/data/definitions/918.html) — SSRF definition and security consequences.
- [CodeQL — Server-side request forgery (Java, java/ssrf)](https://codeql.github.com/codeql-query-help/java/java-ssrf/) — query ID, finding model, and defenses.
- [CodeQL CLI 2.26.1 changelog](https://codeql.github.com/docs/codeql-overview/codeql-changelog/codeql-cli-2.26.1/) — SSRF sink model update for WebClient.
- [Spring Framework — REST Clients](https://docs.spring.io/spring-framework/reference/integration/rest-clients.html) — RestClient, WebClient, RestTemplate, and Client Request Factories.
- [Spring Boot — Calling REST Services](https://docs.spring.io/spring-boot/reference/io/rest-client.html) — configuring HTTP clients and redirects across supported versions.
- [Semgrep — Taint Analysis](https://semgrep.dev/docs/writing-rules/data-flow/taint-mode/) — sources, sinks, sanitizers, and taint rules.
- [OWASP ZAP Documentation](https://www.zaproxy.org/docs/) — DAST, scope configuration, and HTTP verification on authorized targets.

**Key takeaway:** Detecting SSRF requires examining **data sources influencing destinations**, **connection execution steps**, and **runtime policy layers**. A syntactically valid URL or an allowlisted hostname can still reach unauthorized targets via redirects/DNS. In Java/Spring, prefer **server-configured destinations**, use Semgrep/CodeQL to locate suspicious data paths, use stub tests and ZAP on staging to verify, and maintain those checks in CI/CD.
