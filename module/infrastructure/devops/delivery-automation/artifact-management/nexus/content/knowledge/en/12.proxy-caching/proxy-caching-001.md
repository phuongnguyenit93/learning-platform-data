# Configuring Remote Repositories, Upstream Authentication, and HTTP Connections in Nexus Repository

## 1. Context: The Proxy Repository as a Bridge Between Clients and External Sources

In build and release pipelines, **Sonatype Nexus Repository** typically sits between Maven, Gradle, npm, Docker, and registries outside the organization. Instead of allowing every CI runner to access the Internet directly to download each dependency, the platform team configures a **proxy repository** pointing to an approved source and exposes a stable endpoint to internal clients.

For example, a Java service needs packages from Maven Central. The company uses a Nexus proxy named `maven-central-proxy` with the upstream `https://repo.maven.apache.org/maven2/`, then adds this proxy to the `maven-public` group. Developers or CI only know the group URL:

~~~text
https://nexus.example.internal/repository/maven-public/
~~~

When a package is not yet in the cache, Nexus must connect to the external source. If the **remote storage URL** is misconfigured, the certificate is untrusted, upstream credentials have expired, or a firewall blocks the connection, all clients may encounter resolution errors even though the internal Nexus URL is still reachable.

This lesson belongs to the **Proxy and Cache** chapter of the Sonatype Nexus Repository operations module. Its direct topic is **configuring remote repositories, upstream authentication, and HTTP connections**; the content connects with hosted/proxy/group repositories, Maven, npm, Docker Registry, access permissions, CI/CD, cache policies, monitoring, and troubleshooting.

### Learning Outcomes

After this lesson, you will be able to:

1. Distinguish between **Nexus public endpoint**, **remote storage URL**, **upstream credentials**, and **HTTP outbound proxy**.
2. Select valid upstreams for Maven, npm, and Docker, and create proxy repositories with the right format.
3. Configure Nexus → upstream authentication without confusing it with client → Nexus authentication.
4. Inspect DNS, TCP, TLS, HTTP status codes, timeouts, and connection policies to remote repositories.
5. Explain the path of a **cache miss** versus a **cache hit** and the impact of a failing upstream.
6. Design an end-to-end test from client to Nexus and upstream with evidence to isolate incidents.

> All hostnames, accounts, and repository names in this lesson are **illustrative only**. UI options and HTTP client settings—especially for Docker proxies, authentication, and truststores—may vary depending on the deployed Nexus Repository version/edition. When operating on a real system, verify your organization's operational documentation and security policies.

## 2. Four Addresses and Identities That Must Not Be Confused

A typical diagram:

~~~mermaid
flowchart LR
    C["Maven / Gradle / npm / Docker / CI"] -->|"HTTPS + client credentials"| E["Nexus public endpoint"]
    E --> G["Group repository (read)"]
    G --> H["Internal hosted"]
    G --> P["Proxy repository"]
    P -->|"HTTP(S) + upstream credentials"| U["Upstream registry"]
    P <-->|"Read/write cache"| B["Blob store + metadata"]
    A["Nexus admin"] -->|"Configure"| P
~~~

The diagram shows the logical flow. Metadata storage, blob store operations, and response streaming may interleave depending on format, cache policy, and version; not every request calls the upstream.

| Concept | Example | Used by / Tool |
| --- | --- | --- |
| **Public Nexus URL** | `https://nexus.example.internal/` | Browser, REST API, and internal clients depending on endpoint |
| **Repository URL** | `https://nexus.example.internal/repository/maven-public/` | Maven/Gradle consumers downloading artifacts |
| **Remote storage URL** | `https://repo.maven.apache.org/maven2/` | The **Nexus proxy** itself calling upstream when needed |
| **Outbound HTTP proxy** | `http://egress-proxy.internal:3128` | Host/Nexus HTTP client if the network requires routing through an intermediate proxy |
| **Client identity** | `ci-dependency-reader` | CI authenticating **with Nexus** to read packages |
| **Upstream identity** | `nexus-upstream-reader` | Nexus authenticating **with an upstream private registry** |

Both layers may use HTTPS, yet **do not share the same endpoint or the same account**.

### 2.1. Inbound Proxy Is Different from Outbound Proxy

The word “proxy” in this architecture can refer to at least three distinct entities:

- **Nexus repository type = proxy**: caches packages from an upstream per format.
- **Reverse proxy/ingress in front of Nexus**: terminates client HTTPS, typically on port 443, and forwards traffic to the Nexus application.
- **External forward HTTP proxy**: enables Nexus to reach external networks through a controlled egress gateway.

If clients report they cannot connect to `nexus.example.internal`, check the **inbound path**. If the Nexus UI opens fine but a proxy repository cannot download a package for the first time, check the **outbound path** from Nexus to upstream, including any forward proxy if present.

### 2.2. Why Is a Proxy Different from Hosted and Group?

| Repository Type | Function | Write/Read Path |
| --- | --- | --- |
| **Hosted** | Stores packages published by internal teams | CI uploads to hosted; consumers can read through a group |
| **Proxy** | Retrieves/caches packages from a remote upstream | Consumers read; Nexus fetches from remote when needed |
| **Group** | Aggregates same-format members into one read endpoint | Consumers resolve via group; not a direct publish target |

For Maven and npm, clients typically use `/repository/<name>/`. A Docker client uses the **Docker Registry API V2** over the configured registry hostname/port, not a Maven-style path as the image name in `docker pull`. In all three cases, selecting the upstream and configuring proxy authentication remain **Nexus-side** tasks.

## 3. Choose the Upstream Before Opening Configuration

A remote source is not just any URL that returns HTTP 200. Administrators must verify the **format, source owner, scope of use, access policy, and trustworthiness**.

### 3.1. Illustrative Source Table

| Format | Nexus Proxy | Reference Upstream | Notes |
| --- | --- | --- | --- |
| Maven 2 | `maven-central-proxy` | `https://repo.maven.apache.org/maven2/` | Proper Maven layout, POM/JAR/metadata |
| npm | `npm-npmjs-proxy` | `https://registry.npmjs.org/` | npm registry metadata, tarballs, and URLs in responses |
| Docker | `docker-dockerhub-proxy` | `https://registry-1.docker.io` | Docker Hub specifics, token challenges, pull rate limits, and index settings per Nexus version |
| Maven private | `maven-partner-proxy` | `https://packages.partner.example/maven/` | Usually requires upstream auth, TLS/CA trust, and clear ownership |
| npm private | `npm-partner-proxy` | `https://npm.partner.example/registry/` | Auth/token, scopes, permissions, and metadata depend on the provider |

**Specifically for Docker Hub:** a proper configuration may require a Docker Index field or Docker Hub-specific option in the Nexus UI, not just setting a remote URL. Use the template supported by your running Nexus version and test with a Docker client; do not copy a Maven example URL verbatim into a Docker proxy.

### 3.2. Verify That the Source Is Actually Suitable

Before creating a proxy:

1. Identify an **official or organization-approved** upstream; do not grab a URL from an unverified search page.
2. Ensure the right **format/protocol**. A Maven repository URL must serve Maven layout; npm uses the npm Registry API; Docker uses Registry V2.
3. Check whether the upstream permits **proxying/mirroring/caching** under its terms of service and internal policy.
4. Assess whether the source is public or private, and whether it requires credentials/tokens or IP allowlisting.
5. Identify who is responsible for handling upstream changes, credential expiration, and incidents.
6. Decide whether a **separate repository** is needed to isolate permissions, trust boundaries, cache policies, or lifecycles.

Do not merge an untrusted upstream into a group shared with internal packages simply because it makes temporary resolution easier. You need namespace rules, member ordering, permissions, and integrity verification.

## 4. Creating a Maven Proxy Repository Pointing to Maven Central

### 4.1. Configuration in Administration

Assume Nexus already has outbound Internet access and your account has repository administration permissions. A typical workflow in Nexus Repository 3:

1. Log in to Nexus with an authorized account.
2. Open **Administration → Repositories**.
3. Choose to create a new repository with format **maven2 (proxy)**.
4. Set **Name** to `maven-central-proxy`.
5. In **Remote storage**, enter `https://repo.maven.apache.org/maven2/`.
6. Select the **Blob store**, version/layout policy, and cache options appropriate for the source type in your actual UI.
7. Review the **HTTP client** and **Authentication** sections; public Maven Central normally **does not require upstream credentials**.
8. Save, verify the status is **Online**, and record the repository name and public Nexus URL.
9. Add the proxy to a Maven read group such as `maven-public` if needed; confirm members and order per design.

Field names such as `Remote storage`, `HTTP`, `Authentication`, `Connection`, and `Content max age` may be grouped differently across versions. Do not unnecessarily enter credentials for a public upstream when the source does not require them.

### 4.2. Distinguishing the Two Maven URLs

~~~text
Nexus proxy remote storage:
https://repo.maven.apache.org/maven2/

URL for Maven/Gradle consumers:
https://nexus.example.internal/repository/maven-public/
~~~

Clients do not need to know the Maven Central remote URL in their build configuration if the organization has standardized on a Nexus group. Illustrative Maven mirror configuration:

~~~xml
<settings xmlns="http://maven.apache.org/SETTINGS/1.2.0">
  <mirrors>
    <mirror>
      <id>nexus-maven-public</id>
      <mirrorOf>*</mirrorOf>
      <url>https://nexus.example.internal/repository/maven-public/</url>
    </mirror>
  </mirrors>
</settings>
~~~

`mirrorOf=*` is only appropriate if the group covers all repositories required by the project. You may need to adjust the mirror pattern when the enterprise has other dedicated package sources. A Maven client may need credentials **to authenticate to Nexus** if the group is private; these are **not** upstream credentials.

Gradle equivalent:

~~~kotlin
repositories {
    maven {
        url = uri("https://nexus.example.internal/repository/maven-public/")
    }
}
~~~

Whether the client is Maven or Gradle, a proxy repository helps Nexus reduce upstream dependency when content is properly cached. Metadata and content caching depend on Nexus freshness policies—it does not guarantee every subsequent request avoids calling remote.

### 4.3. Testing with an Existing Artifact

Use a known public Maven POM, for example:

~~~text
org.apache.commons:commons-lang3:3.14.0

POM path:
org/apache/commons/commons-lang3/3.14.0/commons-lang3-3.14.0.pom
~~~

Test command from an authorized client:

~~~bash
curl --fail --location --silent --show-error \
  --output /dev/null \
  --write-out 'HTTP=%{http_code} total=%{time_total}s size=%{size_download}B\n' \
  'https://nexus.example.internal/repository/maven-public/org/apache/commons/commons-lang3/3.14.0/commons-lang3-3.14.0.pom'
~~~

This command illustrates a **GET request to a specific asset**, rather than checking by opening the repository root and inferring a 404 failure. For a private Nexus, use a secure credential mechanism; `curl` without credentials may receive 401 even when the proxy works properly.

After the first read, check the proxy repo in **Browse** and correlate with access logs to confirm whether it was cached. If the package was already in the cache beforehand, the test does not prove a cache miss. To verify a cache miss, use an uncached package/version in an authorized lab environment instead of deleting production cache.

## 5. Configuring a Private Upstream: Who Logs In to Whom?

For a private upstream, Nexus may need to authenticate using a username/password, an access token, or a mechanism supported by **both the Nexus HTTP client and the upstream**. Clearly separate the two conversations:

~~~mermaid
sequenceDiagram
  participant C as CI consumer
  participant N as Nexus group/proxy
  participant U as Private upstream
  C->>N: GET package + Nexus read credential
  N->>N: Check RBAC and cache
  alt Valid cache hit
    N-->>C: Return package from cache
  else Must query upstream
    N->>U: GET package + upstream authentication
    U-->>N: Package / metadata or auth error
    N->>N: Update cache per supported mechanism
    N-->>C: Return appropriate result
  end
~~~

Client credentials and upstream credentials should be different. An upstream service account's permissions should also be **read-only scoped to the remote repository** being proxied, not an upstream administrator account.

### 5.1. Configuring Upstream Authentication in the UI

Suppose there is a Maven remote repository:

~~~text
Remote URL:
https://packages.partner.example/maven/

Nexus proxy:
maven-partner-proxy
~~~

A sound configuration procedure:

1. Create/verify a **maven2 proxy** with the exact remote URL, including the Maven path if the provider uses a context path.
2. Verify on the upstream side that **GET on artifacts and metadata** is permitted with the issued service account or token.
3. In the proxy's **HTTP Client / Authentication** section, choose an authentication method supported by both the upstream and your Nexus version (typically username/password for Basic auth; other methods must be verified).
4. Enter the secret through a secure administrative channel; never place usernames, passwords, or tokens in the **Remote storage URL**, repository name, or public documentation.
5. Save the configuration and try fetching **an asset known to exist but not yet cached**.
6. Confirm authentication succeeds, cached data is served, and consumers only receive appropriate read permissions.
7. Record the owner, expiration date, and rotation process for the credential in your secrets management system—do not record secret values in the repository catalog.

Some upstreams accept a token **in the password field of HTTP Basic auth**; this only works when the provider explicitly documents support for it. If the upstream requires OAuth, Bearer tokens, mTLS, or custom headers, do not assume a Nexus proxy supports all of them in the same field. Verify feature support in your installed version or consider a supported integration approach.

### 5.2. Why You Should Not Embed Secrets in the URL

Do not use configurations like:

~~~text
https://myuser:mysecret@packages.partner.example/maven/
~~~

This URL can appear in logs, screenshots, error messages, configuration exports, or shell history. Beyond the exposure risk, passwords containing special characters are easily misparsed and do not fit rotation workflows. Use Nexus's **dedicated authentication mechanism** instead.

If you suspect a secret was ever exposed in logs or source control, execute a revocation/rotation procedure rather than merely deleting the configuration line.

### 5.3. Distinguishing 401, 403, and 407

| HTTP Status | Typically Related To | What to Check |
| --- | --- | --- |
| **401 Unauthorized** from Nexus | Client did not authenticate properly to Nexus | Client credentials, realm, server ID, or token |
| **401 Unauthorized** from upstream | Nexus did not authenticate properly to remote | Upstream credentials, expired token, auth method |
| **403 Forbidden** | Identity may be valid but lacks read permission | Nexus RBAC or upstream ACL depending on which source returned the error |
| **407 Proxy Authentication Required** | Outbound forward proxy requires authentication | HTTP forward proxy credentials and egress config |
| **429 Too Many Requests** | Upstream is enforcing rate limits/quotas | Rate-limit headers, upstream plan, caching, and CI load |

Seeing a 401 or 403 returned to the client **does not by itself prove** whether Nexus or the upstream generated it. Correlate the **request path, Nexus logs, upstream logs if available, cache state, and timestamps**. A proxy repository may translate or wrap errors before returning them to the client.

### 5.4. Rotating Credentials Without Disrupting CI

A basic rotation procedure:

1. Identify all proxy repositories using the old upstream credential.
2. Create and test the new credential with **least privilege**, allowing overlap during the transition window if the upstream supports it.
3. Update the secret store / Nexus configuration following security procedures.
4. Use an uncached asset to verify authentication actually reaches the remote; a cache hit does not validate the new credential.
5. Monitor HTTP status codes, latency, errors, and CI build schedules during the change window.
6. Revoke the old credential once no dependencies remain.
7. Document the result and the owner of the next rotation deadline.

Do not use `curl -u user:password` with a real password in documentation or commands that may persist in process lists or shell history; when verification is needed, use a secret file/credential store or interactive prompt complying with environment policy.

## 6. HTTP Connections: DNS, TCP, TLS, and the HTTP Client

A remote URL that is **syntactically valid** may still be unreachable from where Nexus runs.

### 6.1. Connection Path

~~~mermaid
flowchart LR
  N["Nexus HTTP client"] --> D["DNS resolver"]
  D --> F["Firewall / NAT / egress policy"]
  F --> Q{"Forward proxy present?"}
  Q -->|"No"| T["TLS to upstream"]
  Q -->|"Yes"| FP["Corporate forward proxy"]
  FP --> T
  T --> H["HTTP request / redirects / response"]
  H --> U["Upstream registry"]
~~~

This diagram is a logical model. DNS lookup, NAT, HTTP CONNECT tunneling, and TLS may happen in different sequences depending on deployment. Always test from the **same network zone, container, or node** where Nexus runs—not just from a developer laptop.

### 6.2. DNS and TCP

On initial access, Nexus needs to resolve the hostname and establish a TCP path to the upstream port (typically HTTPS 443). In Kubernetes or containers, DNS resolution and outbound network policies can differ from the host machine.

Questions to answer:

- Does DNS from Nexus return valid IPs rather than pointing to a wrong internal endpoint?
- Do firewalls/NAT allow connections to the upstream or egress proxy?
- Does the upstream require allowlisting Nexus's source IP address?
- Is there split-horizon DNS causing a private hostname to resolve differently on the Nexus host?
- If the upstream rotates DNS/IPs, does egress configuration adapt or is it pinned to a static IP?

Do not conclude HTTPS is blocked just because `ping` fails: many upstreams block ICMP while still serving TCP 443.

### 6.3. TLS and Truststore

Over HTTPS, Nexus must trust the upstream's certificate chain. Common errors:

| Error | Hypothesis |
| --- | --- |
| `PKIX path building failed` or trust anchor missing | CA certificate is not trusted by the Nexus/JVM truststore |
| Hostname verification failed | Certificate does not cover the target hostname |
| Certificate expired/not yet valid | Certificate or system clock issue |
| Handshake failure | Protocol/cipher mismatch, mTLS requirement, or TLS middlebox |
| Remote server redirects to another hostname | Check certificate and redirect policy at the new destination |

Nexus may provide an **in-application managed truststore** and settings to use that truststore for proxy HTTP clients depending on version. In Java environments, the JVM truststore and CA chain can also be involved. Confirm the configuration mechanism supported by your Nexus version; do not simply install a CA in the OS and assume the JVM/Nexus will trust it.

**Do not disable TLS verification** or switch the remote URL to unencrypted HTTP just to bypass certificate errors. If the upstream uses an internal CA, import the trusted CA into the truststore following change control, then retest.

### 6.4. Redirects, Host Headers, and Reverse Proxies

Upstreams may return redirects when fetching metadata or tarballs. Check:

- Which hostname does the redirect point to; is the new hostname in the egress allowlist?
- Does the HTTP client support that redirect pattern for the format?
- Do certificates, proxy credentials, and policies allow reaching the redirect target?
- Is there an unintended downgrade redirect from HTTPS to HTTP?
- Are there absolute tarball/metadata URLs pointing to a different host, especially with npm?

Do not try to fix this by rewriting every `Host` header or blindly forwarding credentials across all redirects. Automatically sending credentials to another host can leak secrets; follow only secure mechanisms supported by Nexus and the upstream.

## 7. Corporate Outbound HTTP Proxy: A Different Intermediate Layer from Nexus Proxy Repository

Some enterprises block direct Internet access. Nexus must route through a **forward proxy**:

~~~text
Nexus -> egress-proxy.internal:3128 -> repo.maven.apache.org:443
~~~

In this scenario there are two independent configurations:

1. **Nexus remote storage URL** points to the target repository, e.g., `https://repo.maven.apache.org/maven2/`.
2. **HTTP outbound proxy settings** point to the forward proxy host, e.g., `egress-proxy.internal:3128`, with authentication if required by the network.

Usually Nexus's **System / HTTP** administration section provides HTTP/HTTPS proxy settings or equivalent connection settings depending on version. In some setups, per-proxy-repository HTTP client options also exist. Distinguish **system-wide egress configuration** from **per-repository upstream authentication**; do not enter the forward proxy username into the Maven Central upstream credential fields.

### 7.1. Responsibility Matrix

| Configuration | What Information It Holds | Who Manages It |
| --- | --- | --- |
| Remote storage URL | HTTPS endpoint of Maven/npm/Docker upstream | Repository owner and Nexus operator |
| Upstream authentication | Service credential for reading a private registry | Upstream owner and Nexus operator |
| Corporate forward proxy | Egress host/port/credential | Network/security team and Nexus operator |
| Nexus public reverse proxy | Hostname, TLS, client ingress path | Ingress/platform operator |
| Nexus RBAC | Developer/CI permissions on hosted/proxy/group | IAM/Nexus operator upon approval |
| Group members | Set of repositories used for resolution | Repository owner and Nexus operator |

### 7.2. Testing from the Same Network Does Not Bypass Nexus Mechanisms

If permitted, you can use a diagnostic host in the **same egress zone** to test DNS and HTTPS. However, a successful `curl` on the host does not guarantee the Nexus process is using the **same JVM truststore, proxy settings, or upstream identity**. Final proof is still the Nexus proxy successfully executing a cache-miss request.

With an authenticating forward proxy, `407` is a signal to check the egress proxy—do not change upstream credentials before distinguishing the layer.

## 8. npm Proxy Example: Registry Metadata and Tarballs

An npm proxy repository referencing an approved npm upstream:

~~~text
Nexus repository:  npm-npmjs-proxy
Format/type:       npm / proxy
Remote URL:        https://registry.npmjs.org/
Public read group: https://nexus.example.internal/repository/npm-group/
~~~

In the client's `.npmrc`:

~~~ini
registry=https://nexus.example.internal/repository/npm-group/
~~~

Inspect a known package with npm:

~~~bash
npm view lodash@4.17.21 version \
  --registry=https://nexus.example.internal/repository/npm-group/
~~~

This example only illustrates looking up a public version; verify that the package/version is still served by upstream and that actual read permissions exist. If the upstream is a partner's **private npm registry**, the Nexus proxy may need an authentication mechanism compatible with that provider. npm metadata and tarball URLs can involve multiple requests; verifying that the root URL returns HTTP 200 is not enough.

### 8.1. npm Scope Is Not Equal to Nexus Repository Name

The package `@company/ui-kit` has an **npm scope** as part of the package identity. One scope may come from an internal hosted repo, while another comes from an upstream proxy. A Nexus repository name like `npm-group` is only the source name inside Nexus and does not replace scope syntax.

If an npm client configures multiple registries per scope, check `.npmrc` and company policy to prevent an internal package from accidentally being fetched from an external source. The npm client token used to read from Nexus is **different** from the upstream token Nexus uses when proxying a private registry.

### 8.2. Common Pitfalls

- **`npm ping` succeeds but `npm install` fails:** ping does not guarantee tarballs can be downloaded; check metadata, tarballs, permissions, and redirects.
- **Metadata exists but tarball returns 404:** check cache, upstream object URL, format path, and provider policies.
- **First install is slow, subsequent ones are fast:** could be Nexus proxy cache or npm client cache; check both.
- **Private scope returns 401:** determine whether the failed request is client→Nexus or Nexus→private registry before rotating tokens.

## 9. Docker Proxy: Registry V2 and Differences from Maven/npm

A Docker client typically uses an image reference like:

~~~text
docker-read.example.internal/library/nginx:1.27
~~~

and communicates with the Docker Registry HTTP API V2 at:

~~~text
https://docker-read.example.internal/v2/
~~~

Do not use a Maven-style URL `https://nexus.example.internal/repository/docker-dockerhub-proxy/` as the registry name in `docker pull`. Nexus must have a **Docker repository connector/endpoint** exposed on an appropriate host/port or via a reverse proxy supported by your deployment.

### 9.1. Two Independent Docker Authentication Flows

1. **Docker client → Nexus Docker repository:** the client may need `docker login`, and Nexus must have the appropriate Docker authentication mechanism enabled, such as the Docker Bearer Token Realm when required by configuration.
2. **Nexus Docker proxy → upstream registry:** Nexus must speak Registry V2 to the upstream and handle upstream credentials/registry token challenges according to the format and Nexus version.

A **401 response with `WWW-Authenticate` from `GET /v2/`** can be a **normal auth challenge**, not proof that the registry is broken. Only `docker login` and `docker pull` of an image known to exist truly test the full authentication, authorization, and layer download flow.

### 9.2. Docker Hub Has Rate Limits and Specific Settings

Docker Hub may enforce pull rate limits by account/IP and require dedicated index/remote storage selections when configuring a proxy in Nexus. Option names and endpoints can vary by version. Therefore:

- Choose the Docker Hub configuration pattern supported by your Nexus version.
- Confirm the remote URL and **Docker Index**/rules for Docker Hub if required by the UI.
- Use upstream credentials aligned with service policies and quotas.
- Watch for 429 responses, rate-limit headers, and quota metrics instead of treating them as blob store errors.
- Test a specific image through the Docker group/proxy with real manifests and layers.

Do not assume pulling an already-cached image proves upstream credentials are still valid. Test with an uncached image/tag in a test environment when verifying credential rotation.

### 9.3. Testing a Docker Endpoint

In an environment with DNS/TLS and a Docker group configured:

~~~bash
docker login docker-read.example.internal
docker pull docker-read.example.internal/library/nginx:1.27
~~~

This image/tag is illustrative; before using it in a lab, confirm the tag exists, upstream access is permitted, and the image namespace matches your Docker proxy configuration. If the Docker connector serves the registry on `hostname:port` rather than HTTPS 443, use that exact endpoint in commands and secure TLS per the actual architecture.

When errors occur, compare three points: **client registry endpoint**, **Nexus Docker proxy configuration**, and **remote registry response**. A working Nexus UI does not prove the Docker connector or outbound Docker Hub connectivity is healthy.

## 10. HTTP Cache: Cache Hit, Cache Miss, and Error States

The upstream is only called when required by proxy/cache rules, not on every request. A practical view:

~~~mermaid
flowchart TD
    A["Client requests asset"] --> B["Nexus checks permissions, repository, and metadata"]
    B --> C{"Usable cached content?"}
    C -->|"Yes"| D["Read cache, return to client"]
    C -->|"No / needs check"| E["Connect to upstream"]
    E --> F{"Upstream returns valid content?"}
    F -->|"Yes"| G["Update cache per policy"]
    G --> H["Return to client"]
    F -->|"No"| I["Apply error handling and negative cache if applicable"]
    I --> J["Return error or result per supported mechanism"]
~~~

Do not treat this diagram as a rigid algorithm for every single request: metadata revalidation, partial content, Docker layer streaming, and cache update behavior depend on format, version, TTL, and upstream state.

### 10.1. Content Max Age, Metadata Max Age, and Negative Cache

Common settings on a proxy repository:

| Concept | Purpose | Risk If Misconfigured |
| --- | --- | --- |
| **Content max age** | Controls how long Nexus considers cached content fresh enough before rechecking per supported mechanism | Too short increases upstream traffic; too long delays noticing modified content |
| **Metadata max age** | Governs metadata cache/revalidation duration per format | Stale metadata prevents discovering new snapshots/versions |
| **Negative cache / Not-found TTL** | Remembers “not found” responses for a period to avoid repeated queries | Newly published upstream artifacts may keep returning 404 until cache expires or is handled properly |
| **Auto blocking / remote health** | Reduces repeated requests to a persistently failing upstream per Nexus mechanism | Once the source recovers, status inspection, retries, or supported intervention may be needed |

Exact field names, defaults, and behavior can differ by Nexus version and format. **Do not set TTL values based on speed alone**; consider update freshness needs, artifact lifecycle, upstream stability, and CI load.

Example: CI just published a package to a private upstream registry. Nexus previously queried it and received `404`, creating a **negative cache** entry. A request immediately after publishing may still return `404` until the not-found cache window is addressed. This is different from an upstream credential error or missing permissions.

### 10.2. A Cache Hit Does Not Confirm the Remote Connection Is Healthy

If a POM/JAR is already cached, clients can download it even while the upstream has DNS failures or expired tokens. This benefits availability for existing dependencies, but can mask an outage until a new version is needed.

Monitoring should therefore treat **ability to serve cached artifacts** and **ability to fetch new artifacts from upstream** as two separate scenarios.

### 10.3. Do Not Wipe Production Cache to Troubleshoot Errors

Clearing or invalidating cache (including negative cache) can be a valid troubleshooting action **using supported Nexus features and approved procedures**, but it should not be the first reflex whenever a build reports 404. Clearing large caches:

- Increases outbound traffic to the upstream.
- Can hit quotas or rate limits.
- Slows down builds due to mass cache misses.
- Erases evidence needed to investigate the root cause.

Prefer testing an uncached artifact in a **lab** or using targeted maintenance functions scoped to the specific repository/case under approved procedures.

## 11. HTTP Performance: Timeouts, Retries, and Connection Latency

A proxy repository's speed is influenced by both the upstream and the Nexus backend:

~~~text
Client → TLS/reverse proxy → Nexus metadata/cache
                                |
                                +→ TCP/TLS upstream on cache miss
                                +→ Blob store read/write
                                +→ Retry/timeout/queue on error
~~~

When a request is slow, distinguish among:

- **DNS/connect timeout:** unable to establish a connection to the upstream or forward proxy.
- **TLS handshake timeout/error:** certificate, protocol, or middlebox issue.
- **Upstream response timeout:** connection succeeded, but the server did not respond fast enough.
- **Read/stream timeout:** data transfer stalled, low throughput, or throttled backend.
- **Nexus local bottleneck:** slow metadata/blob store or CPU/GC pressure, even when the upstream is healthy.

### 11.1. Why You Should Not Set Timeouts/Retries “As High As Possible”

Too short a timeout can cause Nexus to treat a slow upstream as failed. However, too long a timeout holds request threads and connection resources open, building up queues when an upstream is genuinely unavailable.

Retries can help with transient glitches, yet they also **amplify traffic** during an outage or when the upstream is already returning `429`. Understand the endpoint, HTTP method, backend limits, and Nexus's retry behavior before tuning.

A sound rule: measure a baseline, determine whether failures happen during connect or read, make controlled changes, and observe p95/p99 latency, 5xx/429 rates, connection counts, and I/O load over a representative period.

### 11.2. Many CI Runners and Upstream Limits

Suppose 80 runners start builds simultaneously, each needing hundreds of Maven POMs/JARs. With a cold proxy cache, Nexus may have to contact the upstream many times; overall throughput can depend on:

- Cache hit ratio and metadata state.
- Number of small requests and concurrency level.
- Upstream rate limits and concurrency quotas.
- Egress network path and corporate forward proxy.
- Blob store latency when writing to cache and reading back.
- CI job volume and dependency caching on runners.

Do not assume increasing bandwidth is the fix if the upstream returns 429 or the proxy HTTP connection pool is saturated. Analyze each layer and optimize using metrics.

## 12. Layered Upstream Verification: A Practical Workflow

### Step 1 — Record the Failing Request and Cache Type

Record at minimum: timestamp, format, Nexus repository, client URL, package name/version, HTTP status, cache hit/miss state, CI job name, and which layer reported the error. Never record passwords, tokens, or `Authorization` header values.

Example:

~~~text
Client: Maven CI runner
Read URL: https://nexus.example.internal/repository/maven-public/
Asset: org/apache/commons/commons-lang3/3.14.0/commons-lang3-3.14.0.pom
Nexus member: maven-central-proxy
Remote storage: https://repo.maven.apache.org/maven2/
Observed: cache-miss request failed
~~~

### Step 2 — Check the Nexus Public Endpoint from the Client

Test a specific asset, not just the UI homepage. For HTTPS:

~~~bash
curl --fail --location --silent --show-error \
  --output /dev/null \
  --write-out 'status=%{http_code} dns=%{time_namelookup}s connect=%{time_connect}s tls=%{time_appconnect}s ttfb=%{time_starttransfer}s total=%{time_total}s\n' \
  'https://nexus.example.internal/repository/maven-public/org/apache/commons/commons-lang3/3.14.0/commons-lang3-3.14.0.pom'
~~~

The metrics `time_namelookup`, `time_connect`, `time_appconnect`, and `time_starttransfer` are **cumulative** timestamps from the start of the request, not independent durations to add together. High TTFB can stem from network, proxy, Nexus, cache, or upstream; **do not blame a single backend automatically**.

### Step 3 — Inspect Repository Configuration

In Administration, verify:

- Whether the proxy repository is actually **Online** or marked as failing/blocked.
- That the remote storage URL is accurate for the exact format.
- Whether the upstream credential currently has permission to read the repository.
- HTTP client proxy settings, timeouts, retries, and truststore.
- Whether negative cache or metadata cache could be hiding newly published content.
- That the group contains the expected proxy member rather than pointing to the wrong hosted or remote repo.

If Nexus is serving a cache hit, pick a controlled cache-miss scenario to test outbound connectivity.

### Step 4 — Observe Outbound Connectivity

In an authorized environment, use network tools from the **same execution environment where Nexus runs** to check DNS, routing, and TLS. Examples of common read-only Linux commands:

~~~bash
# Check DNS.
getent hosts repo.maven.apache.org

# Check HTTPS at request level.
curl -I --connect-timeout 5 https://repo.maven.apache.org/maven2/
~~~

`curl -I` sends a HEAD request to the root URL; an upstream may return a redirect, 403, or 404 on the root endpoint, so this output **only checks connectivity**—it does not prove Maven assets can be downloaded. To test content retrieval, send a **GET request to a specific asset** matching the format and authentication.

If Nexus runs in Kubernetes, inspect from the appropriate environment/pod/network namespace per granted permissions, rather than running commands only on a laptop or a random node. If outbound traffic goes through a corporate proxy, the test tool must use that same proxy; otherwise the result is not representative.

### Step 5 — Correlate Logs and Client Results

Inspect logs from the same time window:

| Log / Metric Source | Signals to Look For |
| --- | --- |
| Maven/npm/Docker client | Request, coordinates, URL, HTTP status, timeout |
| Reverse proxy in front of Nexus | Inbound connection errors, response times, 502/504 |
| Nexus repository/request logs | Proxy member, upstream request, credential/remote errors |
| Forward HTTP proxy/egress | CONNECT, 407, blocked host, resets/timeouts |
| Upstream (if under your control) | 401/403/404/429/5xx, quotas, and IP allowlists |
| DNS/TLS/storage/host metrics | Resolution failures, handshakes, backlog, CPU, I/O |

Different Nexus versions may expose different logging/monitoring features; do not assume a single log file with a fixed name always contains everything. Do not leave debug logging enabled long-term in production if it risks logging sensitive data or causing excessive load.

### Step 6 — Make Minimal Changes and Retest

Once the root cause is identified, change only one justified variable:

- Fix a wrong remote storage URL path.
- Update expired upstream credentials.
- Add a trusted CA through the supported mechanism.
- Fix forward proxy host/port or egress policy.
- Adjust cache/timeout settings with evidence and change control.
- Fix group members if clients are reading from the wrong source.

Retest a known asset, record the timestamp, HTTP status, checksum if needed, and actual client output. Avoid making multiple changes at once because it becomes hard to tell which change fixed the issue.

## 13. Detailed Troubleshooting Matrix

| Symptom | Cause Category | Priority Checks |
| --- | --- | --- |
| Nexus UI works, but uncached packages fail to download | Outbound connection or upstream | Remote URL, DNS/TLS, egress, upstream logs |
| Cached artifacts download, new versions fail | Upstream error/credentials or negative cache | Test cache miss, remote auth, TTL |
| Remote URL returns HTML instead of Maven POM | Wrong path/format or login/SSO page | GET specific asset, Content-Type, and upstream endpoint |
| HTTP 401 on client side | Client credentials to Nexus | Nexus realm, group read role, client settings |
| HTTP 401 from upstream | Remote credentials | Upstream account, token expiry, auth method |
| HTTP 407 | Corporate forward proxy | Egress proxy auth and HTTP proxy config |
| HTTP 403 | RBAC or upstream allowlist | Identify which tier generated the response, account, and IP |
| HTTP 404 only for newly published packages | Negative cache, metadata TTL, wrong path/version | Cache policy and actual package source |
| HTTP 404 even for known packages | Wrong repo/group member, wrong upstream URL | Nexus Browse, configuration, direct upstream GET |
| HTTP 429 when many runners execute | Upstream rate limit/quota | Rate headers, credentials, CI concurrency, and caching |
| HTTP 502/504 from gateway | Proxy/backend/upstream unresponsive | Proxy logs, Nexus connections, and timeouts |
| `PKIX path building failed` | Certificate trust | Nexus/JVM truststore, CA chain |
| Docker `/v2/` returns HTML | Host/connector misrouted to UI | Docker registry routing, connector, and proxy |
| Docker `GET /v2/` returns 401 challenge | May be standard authentication | `WWW-Authenticate`, `docker login/pull` |
| npm metadata works but tarball fails | Asset URL, redirect/auth, upstream | Inspect actual tarball request |
| Build only slow on first run | Cache miss or network/upstream | Client cache vs. Nexus cache, TTFB |
| Build slow even on cache hits | Local Nexus metadata/blob/network | p95 latency and backend metrics |

**Key rule:** no single HTTP status code is enough to deduce the fault source when requests traverse multiple proxies and authentication systems. Always answer “at which hop did the error occur?” before changing configuration.

## 14. Supply Chain Security When Proxying Upstreams

A proxy repository provides source control and caching, but it **does not automatically certify that an artifact is safe**. Malicious content in an approved upstream can still be proxied internally.

### 14.1. Controlling Sources by Trust Level

One pattern:

~~~text
maven-internal (group):
  - maven-releases
  - maven-snapshots (if permitted)

maven-external (group):
  - maven-central-proxy

maven-public (group for general consumers, if policy allows):
  - approved members in specific order with specific permissions
~~~

Not every organization has to split groups exactly like this. However, where **dependency confusion** is a risk, do not combine sources that share namespaces without controls. Beyond member ordering, use namespace policies, Gradle source filtering, upload permissions, release immutability, and checksum/signature verification or dependency verification where appropriate.

### 14.2. Safe Practices for Upstream Credentials

- Use a **dedicated service account** for each authenticated upstream with minimal read permissions.
- Never use an upstream admin account or a developer's personal credentials.
- Store secrets using system-supported tools/fields; never put them in URLs or documentation.
- Define an owner, expiration date, rotation procedure, and revocation capability.
- Restrict permissions to modify remote URLs, upstream authentication, forward proxies, and group members.
- Audit logs and configuration changes if an upstream unexpectedly changes hosts or returns unusual content.
- Encrypt transport with HTTPS and verify hostnames/certificates.

### 14.3. Recording Provenance and Integrity

When a package is used in a CI release:

- Record Maven/npm **coordinates and version** or Docker **image digest**.
- Record the Nexus repository and, if required for audit, the proxied upstream per configuration at download time.
- Apply checksums, signatures, SBOMs, vulnerability scanning, and risk-based approval workflows.
- Avoid floating versions or drifting snapshots in production when reproducible builds are required.
- Protect hosted releases from unauthorized redeployments; proxy caching is only a distribution layer.

Do not equate “came through Nexus” with “security approved”; source and artifact quality is a shared responsibility across security, platform, and application teams.

## 15. Reliability Governance: Ownership, Capacity, Backup, and Upstream Changes

### 15.1. Proxy Repository Registry Profile

Every critical proxy should have a documented record:

| Attribute | Example |
| --- | --- |
| Nexus repository | `maven-central-proxy` |
| Format/type | `maven2/proxy` |
| Remote storage URL | `https://repo.maven.apache.org/maven2/` |
| Parent group | `maven-public` |
| Owner | Platform Infrastructure |
| Upstream owner | Maven Central / actual provider |
| Authentication | None / private read-only (never record secret value) |
| Network route | Direct or corporate egress proxy |
| TLS trust | Public CA chain or managed internal CA |
| Cache policy | Configured metadata/content/negative cache settings |
| Capacity | Blob store, current usage, and growth rate |
| Criticality | CI impact if upstream or Nexus fails |
| Last verified | Date of cache-miss test and operator |
| Incident contact | On-call, escalation, and upstream support |

The registry record must not contain passwords or tokens. For private upstreams, store only a secret reference and the owner responsible for rotation under company policy.

### 15.2. Retention Policy and Performance

As Nexus serves more runners, proxy cache storage grows and may need cleanup policies. Overly aggressive cleanup forces dependencies to be re-fetched from upstream, increasing cache misses and rate-limit risk. Keeping everything forever increases storage costs, backup size, and operational complexity.

Monitor:

- Blob store usage and asset count growth over time.
- P95/p99 latency for cache hits and cache misses.
- Upstream request count, 4xx/5xx/429 error rates, and timeouts.
- Concurrent CI load and cleanup/backup tasks competing for I/O.
- Versions serving production that still need rollback or build reproducibility.

Cleanup rules must never delete internal releases that must be retained; hosted and proxy repositories typically have different retention policies. Removing assets from a repository and physically reclaiming blob store space may require separate tasks depending on your Nexus version.

### 15.3. Backup and Recovery

Proxy caches can be re-downloaded from upstream in some situations, but **cannot always be reproduced identically**: upstreams can delete versions, revoke access, change content, or go out of service.

In disaster recovery (DR), distinguish mandatory-to-preserve hosted data from proxy caches according to business requirements. A Nexus recovery plan must cover the **metadata/database, blob stores, and repository/auth configuration**, preserving consistency per deployment architecture. After restoring, verify Maven/npm/Docker clients can download representative artifacts; if needed for audit or build reproducibility, verify checksums/digests.

### 15.4. Changing a Remote URL Is Not a Harmless Rename

Switching a proxy upstream from provider A to provider B can cause the same package name/version to resolve from a different source. Before making the change:

1. Verify format, trust boundaries, content existence, and permission to copy/cache.
2. Identify dependencies and CI consumers relying on the old source.
3. Compare checksums/digests for critical artifacts.
4. Check whether existing cached items might mask differences between the two sources.
5. Test the new upstream with a separate lab repository and proper read permissions.
6. Switch over in a controlled manner, monitoring 404/429/5xx rates and resolution times.
7. Prepare a rollback plan and notify owners and consumers.

Never replace a private upstream with a public registry just to temporarily bypass an authentication error; doing so can break security boundaries and lead to dependency confusion.

## 16. Capstone Lab: Setting Up and Investigating a Nexus Proxy

### 16.1. Lab Context

You have Nexus Repository 3 on an internal network, a Maven group `maven-public`, a proxy `maven-central-proxy`, and a hosted release repository `maven-releases`. Application teams can only reach Nexus; Nexus is allowed to connect to Maven Central through an approved egress policy.

Goal: configure the upstream, verify cache miss/hit behavior, distinguish auth vs. connectivity issues, and produce an operational checklist.

### 16.2. Part A — Setup

1. Verify `maven-central-proxy` is **maven2/proxy** with remote URL `https://repo.maven.apache.org/maven2/`.
2. Document whether the egress path is direct or via a corporate forward proxy, along with the responsible owner.
3. Confirm the upstream TLS certificate is trusted by Nexus and the proxy does not hold unnecessary credentials.
4. Add `maven-central-proxy` to `maven-public` per group policy.
5. From a Maven/Gradle client, download a specific public POM/JAR through `maven-public` without calling Maven Central directly.
6. Record the timing and Nexus logs on the first download, then download again from an appropriately cached client environment to distinguish the two cache layers.

### 16.3. Part B — Private Upstream

Assume an instructor-managed **lab upstream**:

~~~text
Remote: https://packages.lab.example/maven/
Repo:   maven-lab-private-proxy
Auth:   read-only service account
~~~

Steps:

1. Create a dedicated Maven proxy for the lab upstream; do not modify production proxies.
2. Register the remote owner, hostname, and supported auth method.
3. Configure credentials through Nexus's secure channel (never embed in the URL).
4. Use an uncached artifact known to exist to confirm Nexus authenticates to the upstream.
5. Test a rejected-credential case **in the lab** to observe HTTP 401/403 and identify which source logged it.
6. Restore valid credentials and prove a fresh cache-miss request succeeds; do not test only an existing cache hit.
7. Document the rotation procedure and secret non-disclosure rules.

### 16.4. Part C — Simulated Failure Scenarios

| Scenario | Lab Symptom | Question to Answer |
| --- | --- | --- |
| Broken outbound DNS | Nexus cannot resolve remote host | Is the DNS failure in the Nexus runtime environment or on the client? |
| Untrusted internal TLS CA | Handshake/PKIX failure | Which truststore is the Nexus HTTP client using? |
| Forward proxy requires auth | HTTP 407 | Are forward proxy credentials being confused with upstream credentials? |
| Wrong remote username/token | HTTP 401 on cache miss | Could a cache hit be masking a credential error? |
| Not-found cache | New version keeps returning 404 for a period | What are the negative TTL and metadata freshness settings? |
| Upstream pull throttling | HTTP 429 | How many requests are Nexus/CI sending, and are rate-limit headers present? |
| Docker pointing to wrong endpoint | `/v2/` returns HTML | Is the client hitting the UI instead of the Docker connector? |

**Do not simulate failures by breaking DNS, truststores, or credentials on production Nexus.** An isolated lab and reversible changes are prerequisites for this exercise.

### 16.5. Evidence Form Template

~~~text
Repository format/type:
Nexus repository:
Public client URL:
Remote storage URL:
Upstream owner:
Upstream auth type (DO NOT write secret):
Outbound route / forward proxy:
TLS trust configuration:
Known existing artifact:
Cache state before test:
Client HTTP status:
Nexus/upstream status evidence:
Elapsed time / TTFB:
Root cause:
Change applied:
Retest result:
Rollback plan:
Operator / review date:
~~~

### 16.6. Acceptance Checklist

| Item | Passing Evidence |
| --- | --- |
| Distinguish three proxy types | Nexus proxy repo, reverse proxy, forward HTTP proxy |
| Remote URL matches format | Maven/npm/Docker upstream matches client protocol |
| Correct public endpoint | Consumers use organization-published group/registry hostname |
| Upstream auth separated | Nexus→remote credentials differ from client→Nexus |
| Secrets protected | Absent from URLs, Git, logs, or documentation |
| TLS and network functional | DNS, TCP, HTTPS, and trust chain valid from Nexus |
| Genuine cache miss tested | New external asset retrieved with matching outbound logs |
| Cache hit distinguished | Gradle/npm/Docker client cache not confused with Nexus cache |
| HTTP errors classified | 401/403/407/404/429/502/504 correlated by layer |
| Proxy/group properly configured | Repository members, upstream, version/scope/trust boundaries |
| Ownership/rotation defined | Clear owner for source, credentials, and outage handling |
| Retention/backup controlled | No deletion of rollback-critical data or loss of build reproducibility |

### Self-Assessment Questions

1. Why does a Maven client usually only need the `maven-public` URL while Nexus must know the Maven Central URL?
2. Does a successful download from the proxy cache prove the upstream is healthy?
3. What is the difference between upstream credentials and Nexus consumer credentials?
4. Why does HTTP 407 usually prompt you to inspect the forward HTTP proxy first?
5. If a private upstream just published a package but clients still get 404, besides a wrong URL, what caching mechanism should you check?
6. Why can changing a proxy's remote URL become a supply chain security event?
7. What configuration might a Docker Hub proxy require that differs from a standard Maven proxy?
8. Is a `401 + WWW-Authenticate` response on Docker `/v2/` always an error?
9. If an upstream CA is not trusted by Nexus, what is the safer alternative to disabling HTTPS?
10. Which layers do you need to measure to distinguish a 504 caused by an inbound reverse proxy, the Nexus HTTP client, or a slow upstream?

**Completion criteria:** the learner can configure a Nexus proxy with the right remote storage URL and format, apply secure upstream authentication, explain HTTP/TLS/egress connectivity paths, test both cache misses and cache hits from clients, and isolate faults with layer-by-layer evidence without breaking access controls or shared artifact repository reliability.
