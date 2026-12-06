# Checking Upstream Auto-Blocking and Connection Status in Sonatype Nexus Repository

## Lesson Objectives

A Maven build can download a previously used library yet fail when it needs a new version. An `npm install` command can fail even while the **Sonatype Nexus Repository** UI opens normally. A Docker proxy can return cached images yet fail to pull an image never requested before. These symptoms can occur when **a proxy repository remains online to clients, while Nexus has automatically temporarily blocked outbound connections to the upstream**.

This lesson in the **Proxy and Cache** chapter explains **auto-blocking**, how to read **remote statuses**, how to distinguish remote failures from caching/negative caching, and how to verify recovery without accidentally disrupting CI/CD.

After studying this lesson, you will be able to:

1. Explain why Nexus automatically blocks connections to an unresponsive upstream and what happens to already-cached artifacts.
2. Distinguish `Online - Remote Available`, `Online - Remote Auto Blocked and Unavailable`, `Online - Remote Manually Blocked`, `Online - Remote Unavailable`, and `Offline - Repository Offline`.
3. Distinguish **auto-blocking** from **manual Blocked configuration**, **404 negative caching**, and **metadata/component cache TTLs**.
4. Inspect from the admin UI, Nexus logs, and the **Nexus → upstream** network path instead of just testing Internet access from a developer laptop.
5. Design a safe test proving cache hits can still work during upstream failures while cache misses are affected.
6. Evaluate timeouts, retries, corporate HTTP proxies, DNS, TLS/truststores, and authentication before editing configuration.
7. Build a runbook to monitor, isolate root cause, recover, and retest Maven, npm, and Docker in CI/CD.

> **Version scope:** Content references the Nexus Repository 3 model and Sonatype documentation published at the time of writing. UI field names, status strings, timers, timeout defaults, and APIs may vary by version/edition. Always verify against the exact product version you operate, especially before changing production configurations.

## 1. How Does a Proxy Cache Work?

A **proxy repository** is a Nexus repository configured with a **Remote Storage URL** pointing to a format-compatible upstream, for example:

- A Maven proxy pointing to `https://repo.maven.apache.org/maven2/`.
- An npm proxy pointing to `https://registry.npmjs.org/`.
- A Docker proxy pointing to an organization-approved upstream registry with compatible configuration.

Clients download through Nexus, typically via a **group** containing the proxy or via the direct proxy endpoint. When an artifact is not yet cached and policies permit, Nexus contacts the upstream to fetch content/metadata. When valid local data already exists, Nexus can serve from cache without re-downloading bytes.

~~~mermaid
flowchart LR
    CI["Developer / Maven / npm / Docker / CI"]
    G["Nexus read group"]
    H["Internal hosted"]
    P["Nexus proxy"]
    C["Cache blob + metadata"]
    U["Upstream remote repository"]

    CI --> G
    G --> H
    G --> P
    P <--> C
    P -->|"Only when needed and remote permitted"| U
~~~

**Benefits:** reduces upstream hits, standardizes endpoints, shares caches across runners, and applies consistent permissions and operational controls. **Limitations:** a Nexus proxy does not automatically mirror the entire Internet or every upstream version. Uncached data still depends on the remote.

### 1.1. Three Cases of a Request

| Scenario | How Can Nexus Handle It? | Depends on Upstream? |
| --- | --- | --- |
| Asset is cached and still servable | Serves from local blob/metadata per policy | Not necessarily queried immediately |
| Asset is uncached | Must look up or fetch from upstream if remote is available | Typically yes |
| Stale metadata needs refresh | May need to check remote per TTL/format | Depends on content and configuration |

“Already cached” does not guarantee every client request succeeds while the remote is blocked. Fresh metadata, permissions, datastore/blob health, cache age, and format-specific behavior also affect the outcome.

### 1.2. Groups Do Not Eliminate the Need to Check Individual Proxies

A Maven group may contain `maven-releases` (hosted) and `maven-central` (proxy). If Maven Central upstream is slow, hosted can still serve internal libraries while new Central dependencies fail to download.

In a multi-member group, one slow upstream proxy can stall requests and strain Nexus resources. Auto-blocking helps contain this cascading impact.

## 2. What Is Auto-Blocking and Why Does It Exist?

When **Auto Blocking Enabled** is turned on for a proxy, Nexus can **temporarily halt sending content requests to the remote** after determining the remote is unresponsive or unreachable according to health-check/timeout logic. While blocked:

- Nexus **can still serve already-cached content** if data and policies allow.
- Nexus stops repeatedly trying to fetch missing packages from the remote on every client request.
- Nexus periodically rechecks remote health and **automatically unblocks once connectivity recovers**.
- Operators must investigate **why the remote is failing**, rather than merely seeing the word “Blocked.”

This is a resource-protection mechanism. If 100 runners simultaneously request a dependency and each waits tens of seconds on a dead upstream, queued requests pile up and degrade other repositories on Nexus.

~~~mermaid
flowchart TD
    REQ["Client request needing upstream"]
    OK{"Is remote permitted to connect?"}
    HIT{"Servable from cache?"}
    GET["Query upstream"]
    RET["Serve from cache"]
    RES["Process response/cache per format"]
    BLOCK["Auto-block: pause outbound"]
    HEALTH["Periodic remote health check"]
    END["Return appropriate result or error"]

    REQ --> HIT
    HIT -->|"Yes"| RET
    HIT -->|"No / needs refresh"| OK
    OK -->|"Yes"| GET
    OK -->|"Currently auto-blocked"| BLOCK
    GET -->|"Remote responds"| RES --> END
    GET -->|"Remote fails eligibility"| BLOCK
    BLOCK --> END
    BLOCK -. "Check after wait interval" .-> HEALTH
    HEALTH -. "Recovered" .-> OK
~~~

The diagram shows general logic, **not internal source code**. Cache evaluation order, block-triggering errors, remote check mechanics, and retries depend on version, format, and policy.

### 2.1. Why You Should Not Disable Auto-Block Hastily

If auto-block is disabled, proxy requests can repeatedly hammer a slow or dead remote. In busy groups, this builds long queues and exhausts Nexus threads/connections. Thus, the standard recommendation is to **keep auto-blocking enabled**, fix the underlying network/upstream/TLS issue, and verify recovery.

One rare exception noted by Sonatype: health-check behavior can conflict with an unusual remote—for instance, a remote that rejects HEAD requests to its root path even while valid package paths work. Such cases require **evidence, testing, and risk assessment**, rather than disabling auto-block across all proxies by default.

### 2.2. Auto-Block Does Not Mean Cache Was Deleted

Seeing `Remote Auto Blocked and Unavailable` does not imply cached assets were lost. If `commons-lang3` JAR was previously downloaded and remains valid in cache, reads can continue succeeding while the remote is temporarily blocked. However, a never-cached version may fail.

Therefore, **“old build works, new build fails”** is a cue to inspect proxy status and caches, not sole proof of a specific root cause.

## 3. Reading Repository and Remote Statuses Accurately

Nexus Repository has **two distinct concepts**:

- **Repository online/offline:** whether the repository accepts client requests at the Nexus layer.
- **Remote connection availability:** whether the proxy is able and permitted to send outbound requests to the upstream.

Reading “Online” by itself can mislead someone into assuming the upstream is healthy.

### 3.1. Common Proxy Statuses in Nexus Repository 3

| UI Status | Operational Meaning | What to Do? |
| --- | --- | --- |
| `Online - Uninitialized` | New proxy; remote state not yet established | Check config, try a valid request, and observe status |
| `Online - Ready to Connect` | Proxy is online and ready to contact remote | Test a valid resource if needed; do not assume remote is definitely healthy |
| `Online - Remote Available` | Remote request/check succeeded | Verify with actual workload if errors still occur |
| `Online - Remote Manually Blocked` | Manual **Blocked** setting is preventing outbound traffic | Check reason and change owner before unblocking |
| `Online - Remote Auto Blocked and Unavailable` | Nexus auto-blocked because remote is unreachable/unresponsive | Inspect logs, network, TLS, timeouts, outbound proxy; watch/verify auto-recovery |
| `Online - Remote Unavailable` | Remote unreachable, but auto-block is not applied | Check why auto-block is disabled/not triggered; investigate same remote causes |
| `Offline - Repository Offline` | The repository itself was placed offline | Check Online setting and change process; do not look only at upstream |

Exact display labels can change across upgrades; rely on the **status observed in your live version** and matching logs. Hosted and group repositories have Online/Offline states, yet **do not have an upstream remote** like a proxy.

### 3.2. Distinguishing Manual Block from Auto-Block

| Mechanism | Who/What Triggers It | When Should It Be Unblocked? |
| --- | --- | --- |
| Manual **Blocked** | Administrator configures proxy to halt outbound calls | Under an approved change/incident ticket after understanding why it was set |
| **Auto Blocking Enabled** | Nexus automatically detects an unhealthy remote per supported checks | Nexus can automatically reopen once health checks pass |
| **Repository Offline** | Online toggle disabled | Requires administrative decision to bring repository back online |
| **Negative cache** | Nexus caches a missing-asset result, typically 404 | Expires after TTL or via approved cache invalidation when appropriate |

A **manually blocked** repository can still remain online to serve cached items. It does not mean the remote is failing, and you must not blindly unblock it if it was set for maintenance or a security incident.

## 4. How Do Auto-Block, Cache TTL, and Negative Cache Differ?

These are the three mechanisms most commonly confused during operations shifts.

### 4.1. Component Cache and Metadata Cache

A Maven proxy may already cache JAR `1.0.0` while not yet knowing version `1.1.0` exists; an npm proxy may hold old package metadata; a Docker proxy may hold one manifest/layer while lacking a newer tag.

Nexus provides settings such as **Maximum Component Age** and **Maximum Metadata Age** (exact labels/units depend on version and format) controlling when to recheck cached content or metadata against the remote.

There is **no** rule where “increasing TTL fixes auto-block.” TTLs govern cache freshness policies; auto-block governs remote reachability. Too short a TTL makes Nexus hit upstream unnecessarily often, whereas too long a TTL delays metadata updates.

### 4.2. Negative Cache: Previously Not Found

An upstream can return **404 Not Found** when a GAV/package does not exist yet. A Nexus proxy can cache that “not found” result for **Not Found Cache TTL** to avoid re-querying the remote on every request.

Example:

~~~text
09:00  CI requests package version 2.0.0 before it is published
09:00  Upstream returns 404 -> Nexus stores negative cache per configuration
09:10  Vendor publishes version 2.0.0
09:12  CI retries -> may still receive 404 from negative cache
After TTL or approved refresh -> Nexus re-queries remote
~~~

This **differs from auto-blocking**: the remote can be completely healthy (`Remote Available`), yet a newly appeared asset is not re-fetched until negative cache expires.

### 4.3. Quick Diagnostic Table

| Symptom | Priority Suspect | How to Distinguish |
| --- | --- | --- |
| All uncached assets fail when upstream has an outage | Remote unavailable / auto-block | Proxy remote status, network/timeout logs |
| One new version returns 404, old versions work, remote available | Negative cache or metadata age | TTLs, POM/package metadata, real request |
| Many versions are slow due to upstream timeouts | Slow remote, auto-block not triggered/disabled | Latency, timeouts/retries, proxy status |
| Only one user gets 401/403 through Nexus | Nexus credentials/roles | Separate inbound auth from outbound upstream auth |
| A cached package downloads with unexpected checksum | Version/metadata/cache or changed origin | Compare hashes, member source, provenance |
| UI shows “Online” yet new packages fail | Remote may be auto-blocked even while repo is online | Detailed proxy status, cache-miss test |

Do not make “Invalidate Cache” your first reflex in every incident: if the remote is down, invalidating cache can increase failing requests and reduce the ability to serve warm data.

## 5. Inspecting Status from the Admin UI

A workflow in Nexus Repository 3 (UI labels may vary by version):

1. Log in with an account **authorized to view repository configuration/status**.
2. Open **Administration/Repository/Repositories** or the corresponding repository page.
3. Filter for **proxy** repositories matching the affected Maven/npm/Docker format.
4. Read the **Status** column or remote status detail of the proxy; record the exact status string and observation time.
5. Open proxy settings and verify **Online**, **Remote Storage**, **Blocked**, **Auto Blocking Enabled**, cache settings, and HTTP request settings.
6. Record the group members used by the client. Verify the client's actual endpoint (a Maven group can include multiple proxies).
7. Correlate `nexus.log` and related logs around the failure timestamp—**do not rely on a UI screenshot alone**.
8. If retesting is needed, test one known cached asset and one uncached asset in an **authorized environment with authorized permissions**, comparing client results with remote status.

### 5.1. Observation Form Template

~~~text
Timestamp (timezone):
Nexus version/edition:
Repository name:
Format/type: Maven/npm/Docker proxy
Remote Storage URL:
Online setting:
Blocked (manual) setting:
Auto Blocking Enabled:
Remote status text:
Cache policy / negative cache TTL:
HTTP proxy / request timeout / retries:
Client group endpoint:
Sample cache-hit artifact:
Sample cache-miss artifact:
Client error/HTTP status:
nexus.log: timestamp + exception type (secrets redacted)
Owner / ticket:
~~~

This record separates **static configuration** from **transient remote state**, and prevents the next on-call engineer from starting the investigation from scratch.

### 5.2. Do Not Confuse a Point-in-Time Status with an SLA

`Online - Remote Available` means a remote connection/check succeeded; it **does not guarantee** every path and package exists, tokens will stay valid forever, or the upstream won't fail five minutes later.

Conversely, `Online - Remote Auto Blocked and Unavailable` means the remote is currently blocked; it **does not mean all of Nexus is down**. Hosted repositories and cached content may continue serving depending on the case.

## 6. Reading Logs to Find Why Nexus Auto-Blocked

In many Nexus Repository 3 deployments, the main application log lives under the Nexus data directory, for example:

~~~text
<nexus-data-directory>/log/nexus.log
~~~

Exact paths vary across Docker, VMs, Kubernetes, and custom configurations. Read logs through centralized logging or authorized operational access; never paste logs containing URLs or sensitive tokens into public spaces.

Error classes to look for around the timestamp status flipped to auto-block:

| Indicator / Error | Root Cause Category | Investigation Direction |
| --- | --- | --- |
| `UnknownHostException` | DNS resolution failure | DNS from the **Nexus host/pod**, search domains, DNS policy |
| `ConnectException`, `Connection refused` | Cannot establish TCP to endpoint | Host/port, firewall, upstream listener, network policy |
| `SocketTimeoutException`, `Read timed out` | Connection or response exceeded timeout | Upstream latency, outbound proxy, retries, actual load |
| `NoRouteToHostException` | Routing/firewall or network infrastructure | Egress, NAT, routing, network ACLs |
| `SSLHandshakeException`, `PKIX path building failed` | Certificate/CA/truststore or TLS inspection proxy | Cert chain, hostname, Nexus/JDK truststore |
| HTTP `401/403` from remote | Upstream requires auth, wrong token/ACL, or restricted permissions | Separate outbound credentials from inbound Nexus credentials |
| HTTP `407 Proxy Authentication Required` | Corporate HTTP proxy needs authentication | Outbound proxy config and auth policy |
| HTTP `429` or `5xx` | Upstream rate limiting, service unavailable, or overloaded | Quotas, retry policy, upstream alerts, vendor status |
| Abnormal redirects / root path rejected | Wrong remote URL, incompatible auth/health check | Responses on root path vs. package paths, remote config |

**Do not** claim every error above always triggers immediate auto-block; block triggers and which HTTP statuses count as remote unavailable depend on version and format. Treat them as investigation signals, not a strict 1-to-1 lookup table.

### 6.1. Read-Only Log Filtering Without Modifying Files

On a managed Linux host/VM (replace the path with your actual data directory):

~~~bash
grep -Ei "auto.block|remote|timeout|SSLHandshake|PKIX|UnknownHost|ConnectException" \
  /path/to/nexus-data/log/nexus.log
~~~

Depending on log formatting and version, exact strings can vary, so adjust your filter; never conclude “no errors” merely because `grep` returned nothing.

For a lab Docker container you are authorized to inspect:

~~~bash
docker logs --since 30m --tail 300 nexus-lab
~~~

**Note:** `docker logs` only shows stdout/stderr emitted by the container; it does not guarantee all contents of `nexus.log` appear there. If details are missing, read the application log from the data directory or supported centralized logging.

### 6.2. Protecting Secrets During Diagnosis

Record the repository, remote URL **stripped of credentials/query secrets**, timestamps, status codes, and exceptions; avoid printing usernames, Bearer tokens, `Authorization` headers, cookies, or private certificates. If logs contain sensitive strings, redact them before sharing or posting in controlled incident channels.

## 7. Testing Connectivity from the Right Network Position

**Common mistake:** a developer opens Maven Central on their laptop and concludes the Nexus proxy must be reachable. Those two machines may use different DNS, firewalls, CA trust, HTTP proxies, NAT, or network zones.

A realistic check flow:

~~~mermaid
flowchart LR
    PC["Developer laptop"]
    CI["CI runner"]
    NX["Nexus host / pod"]
    FW["Egress / HTTP proxy / firewall"]
    DNS["DNS + TLS / certificate trust"]
    UP["Remote upstream"]

    PC --> NX
    CI --> NX
    NX --> FW --> DNS --> UP
~~~

**The path to investigate during proxy auto-block is `Nexus → upstream`**, including any outbound HTTP/HTTPS proxy used by the organization. The `CI → Nexus` path still needs checking to rule out client issues, but cannot replace outbound checks.

### 7.1. Scoped DNS and HTTPS Testing

On a diagnostic machine or container sharing **the same network path as Nexus** and permitted to reach upstream:

~~~bash
nslookup repo.maven.apache.org
curl --verbose --head --connect-timeout 5 --max-time 20 \
  https://repo.maven.apache.org/maven2/
~~~

`HEAD` gives a basic view of DNS/TLS/HTTP, though some upstreams **do not support or explicitly reject HEAD at the root path**; `403/405` at root does not prove package paths are broken. Test an **authorized valid artifact path** with `GET` when needed, limiting download size and never placing tokens on the command line.

Nexus runs on Java and may use a **different truststore and outbound proxy configuration** than `curl` in a shell. Therefore, `curl` succeeding does not automatically prove HTTPS from Nexus will succeed. Compare Java/Nexus settings with application logs.

### 7.2. Network and TLS Questions

1. Does the remote URL use the exact upstream hostname and path for that **format**?
2. Does DNS from Nexus resolve to permitted IPs? Were there recent CDN, load balancer, or IP range changes?
3. Do network policies/firewalls/security groups allow Nexus outbound access on the required port?
4. If routing through a corporate HTTP proxy, does Nexus configure HTTP/HTTPS proxy host, credentials, and non-proxy hosts properly?
5. Is the upstream certificate chain valid? If the enterprise uses TLS inspection, is the internal CA trusted by Nexus/JDK?
6. Does the remote require Basic/Bearer/API credentials, and is the token still valid?
7. Do timeouts/retries fit real upstream latency or are they piling up hanging requests?
8. Are there redirects to hostnames or paths blocked by firewalls, TLS, or proxies?

**Never** fix errors by disabling TLS verification, switching HTTPS to HTTP, or opening unrestricted Internet egress without security review.

## 8. HTTP Timeouts and Retries: Do Not Tune by Guesswork

Nexus provides outbound HTTP settings with key concepts:

| Setting | Meaning | Risk If Misconfigured |
| --- | --- | --- |
| Connection timeout | Wait time for initial TCP/TLS handshake | Too low fails on high-latency links; too high stalls threads |
| Request/read timeout | Wait time for response after connecting | Too low fails on slow upstreams; too high hangs requests |
| Retry attempts | Retries on eligible failed requests | Too many amplifies load and stretches latency |
| HTTP/HTTPS outbound proxy | Routes Nexus through a corporate proxy | Wrong host/auth/non-proxy hosts breaks connectivity |
| Per-repository HTTP overrides | Custom tuning for one remote | Drift across proxies makes diagnosis harder |

Sonatype documents common defaults such as 20 seconds in certain versions, yet **do not hardcode those defaults as universal facts across all Nexus releases**. Documentation also distinguishes connection/socket timeouts from request timeouts and system-level retries.

### 8.1. Why “Crank Timeout Very High” Is Not a Default Fix

Suppose an upstream has 60-second latency under overload and 40 runners simultaneously pull new dependencies. If each request can hang for minutes, Nexus threads and connections stay tied up. Raising timeouts can help a **slow yet steadily responding upstream**, or widen an outage across Nexus.

To adjust safely:

1. Gather response-time and error-type evidence from logs/metrics.
2. Confirm timeouts stem from a legitimate slow remote rather than broken DNS/TLS/credentials.
3. Estimate concurrent requests and worst-case wait time including retries.
4. Test timeout/retry levels on staging with representative load.
5. Watch p95 latency, error rates, queues/backlogs, and auto-block events.
6. Record the decision and rollback plan.

**Do not try to force Nexus to mark a remote “Available” by tweaking timeouts when the root cause is that the upstream is down.**

## 9. Checking Each Format: Maven, npm, and Docker

Each ecosystem issues different request patterns and caches different metadata. Thus, `curl` against an upstream homepage never validates the whole proxy.

### 9.1. Maven Proxy

Requests typically involve POMs, JARs, and `maven-metadata.xml`. For example, a build using:

~~~text
org.apache.commons:commons-lang3:3.14.0
~~~

Test through an authorized Maven group or proxy endpoint:

~~~bash
curl --fail --location --output commons-lang3-3.14.0.pom \
  "https://nexus.example.internal/repository/maven-public/org/apache/commons/commons-lang3/3.14.0/commons-lang3-3.14.0.pom"
~~~

This URL is illustrative; supply appropriate read credentials if required. `curl` checks one asset, yet does not prove Maven can resolve all transitive dependencies and plugins. Run a project/Maven client with an isolated local cache when investigating.

If a remote is auto-blocked, an already-cached POM may still download while a never-requested version fails. If only a new version returns 404 while the remote is Available, check **negative cache** and metadata age first.

### 9.2. npm Proxy

The npm client fetches package metadata and tarballs separately. Test from an authorized CI host:

~~~bash
npm view lodash@4.17.21 version \
  --registry=https://nexus.example.internal/repository/npm-read/

npm pack lodash@4.17.21 \
  --registry=https://nexus.example.internal/repository/npm-read/
~~~

`npm view` succeeding does not guarantee tarballs download; `npm pack` verifies actual package bytes. To test uncached package behavior when the remote is unavailable, use **lab/staging**. In production CI, avoid wiping caches or flooding upstream with test traffic just to simulate failures.

For scoped internal packages, verify scoped entries in `.npmrc` and registry endpoints so client misconfiguration is not mistaken for auto-block.

### 9.3. Docker Proxy

Docker clients call the Registry API via a dedicated endpoint involving tokens/challenges, manifests, and layers. Example configured read registry endpoint:

~~~bash
docker pull registry-read.example.internal/library/alpine:3.20
~~~

Image and tag above are illustrative; pick an organization-approved image that actually exists in the configured upstream. One pull transfers multiple blobs, so a failure may affect only one manifest or layer.

**Note:** hitting `https://registry.example/v2/` with `curl` and seeing `401 Unauthorized` with `WWW-Authenticate` can be a **normal Docker Registry API auth challenge**, not proof the registry is down. Test with an actual Docker/OCI client and supported login mechanism.

A Docker proxy to an upstream can also rely on separate index/auth endpoints. Consequently, Docker proxy failures can originate from token services, rate limits, networking, or registry routing—not solely layer blob status.

## 10. Safely Testing Auto-Blocking in Lab/Staging

You do not need to break production to learn remote states. The safest approach is creating a **test proxy** pointing to an internal upstream you control, using disposable test artifacts.

### 10.1. Preparation

- Use a Nexus lab/staging instance with comparable version and settings for the tested scope.
- Set up a controllable upstream serving valid Maven/npm/registry content for the chosen format (e.g., another test Maven repository).
- Create a test proxy and enable **Auto Blocking Enabled**.
- Record remote URL, request timeouts/retries, and cache TTLs; preserve initial values as baseline.
- Pick **artifact A** (to be cached) and **artifact B** (never requested). Record their hashes and logical paths.
- Ensure you control only the test upstream without affecting shared services or public upstreams.

### 10.2. Experiment Sequence

~~~mermaid
sequenceDiagram
    participant C as Lab client
    participant N as Nexus proxy
    participant U as Lab upstream
    C->>N: GET artifact A
    N->>U: Query A (cache miss)
    U-->>N: 200 + content A
    N-->>C: 200 + content A
    Note over U: Lab admin simulates unresponsive upstream
    C->>N: GET artifact B (uncached)
    N->>U: Attempt query / remote check
    Note over N: Nexus may auto-block when conditions met
    N-->>C: Appropriate error for B
    C->>N: GET artifact A (cached)
    N-->>C: May return A from cache
    Note over U: Restore upstream
    N->>U: Periodic health check
    U-->>N: Remote reachable again
    Note over N: Unblock once remote is healthy
    C->>N: GET artifact B
    N->>U: Query B
    U-->>N: 200 + content B
    N-->>C: 200 + content B
~~~

Arrows are illustrative; exact request counts, unblock timing, and HTTP status codes vary by version.

### 10.3. Recording Evidence

| Step | What to Observe | Expected Result |
| --- | --- | --- |
| Upstream healthy, download A | Proxy status and checksum | A downloads; integrity check passes |
| Disconnect test upstream | Nexus logs and remote status | Connection errors appear; when auto-block triggers, status updates accordingly |
| Request uncached B | Client error, any outbound requests? | B may fail while remote is unavailable |
| Request cached A | Client result and hash | A can still be served from cache |
| Restore upstream | Remote health check, status | Nexus can auto-unblock after detecting remote is healthy |
| Download B after recovery | GET/metadata and hash | B downloads; if not, check negative cache/TTL/auth |

**Never** simulate failures by blocking real Maven Central, npmjs, or Docker Hub, running network attacks, or editing production firewalls. Failure testing belongs strictly on an authorized test upstream.

## 11. Self-Recovery Timing and Re-Checking

Sonatype documents that when a remote is auto-blocked, Nexus **periodically checks health and automatically re-enables** once the remote recovers. A Sonatype support article published in late October 2026 describes an incremental backoff sequence in relevant implementations; **exact intervals and algorithms should not be assumed fixed across all versions**.

### 11.1. Why Hasn't Nexus Recovered Immediately After Upstream Came Back?

Possible reasons:

1. Nexus has not yet reached the next scheduled health check for the auto-blocked remote.
2. The Nexus host/pod still fails DNS, firewall, outbound proxy, or TLS even though other users reach the upstream normally.
3. The URL/path used for health checks still returns an unexpected response even though specific package paths work.
4. Metadata age or negative cache still holds stale results.
5. Group/format/client local caches are resolving from another source or have not re-requested the asset.
6. Remote permissions/credentials changed or expired.
7. The Nexus repository itself remains offline or **manually blocked**.

Thus, “the remote is back up” does not guarantee auto-block clears instantaneously. Record **upstream recovery time**, **remote status change time**, and **GET/pull verification results**.

### 11.2. Should You Clear Cache to “Remove Blocked”?

Usually **no**. Cache invalidation and remote connection health are separate layers. Clearing/invalidating cache can force many clients to re-query an unhealthy remote, increasing errors. Only touch caches when **stale metadata/negative cache** is confirmed and impact has been assessed, using version-supported actions/APIs.

### 11.3. When Should You Consider Tuning or Disabling Auto-Block?

Only when evidence shows the remote works properly for valid requests while Nexus health detection misclassifies it, after comparing logs/HEAD/GET, confirming upstream constraints, and testing safely. If disabling is considered, weigh the risk of Nexus overloading on a slow remote and define a rollback plan; consult Sonatype docs/support first.

## 12. Monitoring and Alerting

When Nexus serves as the shared dependency hub for CI/CD, proxy outages impact multiple teams. Checking the UI only after someone files a bug is insufficient.

| Signal | Interpretation | Appropriate Action |
| --- | --- | --- |
| Proxy status flips to auto-blocked | Remote evaluated as unavailable | Raise alert, check logs and upstream from Nexus network |
| Multiple proxies report remote unavailable | Likely shared DNS/HTTP proxy/TLS/egress network issue | Check egress infra changes, CAs, and upstream |
| Build failure rate rises on new dependencies | Likely cache misses hitting remote failures | Correlate failing packages/CI logs with proxy status |
| Download p95 latency increases | Slow upstream, overloaded backend, or retries | Break down timing by format and cache hit/miss |
| 401/403 spikes | Inbound user permissions or outbound auth | Separate request direction and identity |
| 404 on one new version while remote Available | Negative cache, metadata age, or package genuinely missing | Check timestamps, TTLs, and exact upstream path |
| TLS/PKIX errors | CA/truststore/TLS inspection changes | Inspect certificates, Java/Nexus truststore |
| Disk/blob errors or near-full storage | Cache cannot read/write reliably | Inspect storage; never delete blobs manually |
| Frequent recurring auto-blocks | Flaky upstream or ill-suited timeout settings | Analyze trends, latency, retries, and vendor status |

### 12.1. Alert Thresholds Should Reflect Application Impact

Illustrative organization-defined operational policy:

- **Warning:** a critical proxy enters auto-block for the first time; open a ticket naming the remote.
- **Critical:** multiple core proxies become unavailable simultaneously or production CI cannot resolve essential dependencies during a release window.
- **Recovery:** remote reports Available **and a runner smoke test fetches a new artifact**, not merely a UI status change.

These are workflow examples, **not built-in Nexus alert thresholds**. Metric export via API/logs/monitoring depends on your deployed tools and version; never invent metric names or REST endpoints.

## 13. Designing Reasonably Fault-Tolerant CI/CD for Upstream Issues

Centralizing artifacts in Nexus brings caching and governance benefits while introducing a shared dependency. Plans should address:

1. **Dependency locking/versioning:** pin Maven dependency/plugin versions and parent/BOMs; use npm lockfiles/`npm ci` where appropriate; pin Docker digests for reproducible deployments.
2. **Trusted sources:** proxy only approved upstreams; never fall back automatically to unvetted public registries during a Nexus incident.
3. **Bounded caching:** leverage valid caches without treating them as a backup of the entire upstream.
4. **Client retries/backoff:** bound retry counts to avoid retry storms overloading Nexus or upstreams.
5. **SLO-aligned timeouts:** pipelines should fail cleanly with clear diagnostics rather than hanging indefinitely.
6. **Phase separation:** routine builds can rely on cached dependencies; critical releases must verify exact artifact provenance.
7. **Recovery:** back up Nexus blobs + metadata/config via supported procedures; establish RPO/RTO and test restores.

### 13.1. Do Not Turn Cache into an Absolute Offline Promise

Air-gapped environments or strict offline builds require **inventorying and controlled pre-population/import** of all required dependencies and plugins, often using policy-managed hosted repositories. A Nexus proxy cache holds only assets that were previously requested and remain retained.

During an outage, local Maven caches or Nexus proxy caches helping some builds succeed is valuable—yet does not prove **every build on a fresh runner** will pass.

## 14. Real-World Scenarios

### Scenario A — Maven Central Blocked, Old Libraries Still Download

**Context:** 30 pipelines pull dependencies via `maven-public`. Proxy `maven-central` shows `Online - Remote Auto Blocked and Unavailable`. Projects using `commons-lang3:3.14.0` still build, whereas newer `commons-lang3` versions fail.

**Explanation:** the old version is cached, while the new version requires upstream. Check Nexus logs, outbound DNS/TLS/network, error timestamps, and remote status. Do not wipe proxy cache or immediately disable auto-block; fix remote connectivity first, then retest from a clean runner.

### Scenario B — New Package Appears Upstream, Yet Nexus Returns 404

**Context:** Vendor just published `org.example:library:2.0.0`; Maven queries directly against upstream see it. Nexus proxy still shows `Remote Available`, yet CI through the proxy receives 404.

**Explanation:** likely negative cache from a request prior to publication, or metadata has not refreshed. Check GAV/path, TTLs, request logs, and publish timestamps. Do not blame auto-block when remote status is Available and no connection errors exist.

### Scenario C — npm Proxy Fails After Corporate Proxy Change

**Context:** Network team changed the mandatory HTTP proxy, and Nexus lacks the updated outbound proxy configuration. Developers open npmjs.com normally on laptops using the corporate proxy, while Nexus cannot reach out.

**Remediation:** inspect the Nexus → upstream path, HTTP/HTTPS proxy settings, authentication, DNS, and TLS inspection; test `npm view` and tarball download afterward. Never tell all developers to bypass Nexus and point directly to public registries.

### Scenario D — Docker Registry Returns 401 and Is Declared Down

**Context:** An operator runs `curl https://registry.example/v2/`, sees `401`, declares the registry down, and prepares to disable auto-block.

**Assessment:** `401` on `/v2/` can be a valid auth challenge. Inspect headers, test authorized `docker login` and `docker pull`, check token service/registry endpoints and proxy logs. Never alter configuration based on a single status code out of context.

### Scenario E — Upstream Recovered, Yet Status Does Not Flip Instantly

**Context:** Vendor reports recovery after 10 minutes, yet Nexus still shows auto-blocked when the on-call checks.

**Assessment:** health checks run on their own cadence; moreover, Nexus network/TLS may still have faults. Record timestamps, watch health status, and test network connectivity from Nexus. Do not repeatedly wipe cache or restart Nexus to force a status flip without evidence.

### Scenario F — Confusing Manual Block with Remote Failure

**Context:** A proxy was placed under maintenance and an admin manually checked `Blocked`. The next shift sees new dependencies failing and assumes auto-block.

**Assessment:** check exact status text and change history. Manual block is an administrative action and does not auto-unblock when upstream responds. Confirm maintenance goals and change approval before altering settings.

## 15. Production Auto-Block Incident Runbook

### Step 1 — Confirm Scope of Impact

Capture proxy name, format, group, redacted remote URL, timestamp, package/version, failing CI jobs, and asset type (cached vs. uncached). Check whether another hosted/repository can still serve needed items.

### Step 2 — Read True Status

Verify **Repository Online**, manual **Blocked**, **Auto Blocking Enabled**, and **Remote connection status**. Capture evidence before touching configuration; never disable blocking without understanding the cause.

### Step 3 — Classify Client Errors

- `401/403`: separate Nexus read credentials from outbound upstream auth.
- `404`: check package existence, exact path, negative cache/metadata TTL.
- Timeouts/`5xx`: check remote responses, reverse proxy, network, backend.
- Docker `401` on `/v2/`: check auth challenge before treating as failure.

### Step 4 — Inspect Nexus Logs

Search by timestamp and proxy name for DNS, connection, timeout, TLS/truststore, HTTP proxy, upstream status, and storage events. Never substitute laptop logs for Nexus outbound diagnostics.

### Step 5 — Test from the Nexus Network Path

Check DNS, TLS, HTTP proxy, authentication, firewall, routing, and upstream health from an equivalent host/pod. Use small legitimate requests; avoid triggering retry storms.

### Step 6 — Fix the Root Cause

For example: fix DNS/outbound proxy, rotate upstream credentials, update verified CA trust, fix firewall rules, or wait for vendor recovery. If measured latency demands it, tune timeouts/retries in staging; keep auto-block enabled barring a proven exception.

### Step 7 — Verify Recovery

Once the remote is reachable and Nexus clears auto-block per supported mechanics, verify:

- **Already-cached** items still read with matching hashes.
- **Uncached** items download from upstream.
- Real Maven/npm/Docker clients pass representative smoke tests.
- Groups resolve from intended members; permissions and TLS were not weakened.
- CI jobs recover with error rates and latency within targets.

### Step 8 — Post-Incident Review

Document root cause, downtime duration, auto-block/unblock timestamps, cache-miss impact, timeout/proxy/TLS changes, recovery steps, tests, and alerting improvements. For recurring issues, review upstream reliability, dependency inventories, and artifact distribution architecture.

## 16. Quick Verification Matrix

| Question | How to Verify | Sufficient Evidence |
| --- | --- | --- |
| Is the Nexus repository online? | UI/repository config | Do not infer solely from UI HTTP 200 |
| Is the remote auto-blocked? | Remote status, auto-block setting, logs | Matching status text and timestamps |
| Is it manually blocked? | Blocked setting and change history | Know who set it and why |
| Is the upstream genuinely failing? | Nexus network, DNS/TLS/HTTP response, vendor status | Distinguish network, auth, and server faults |
| Are cache hits still served? | GET/PULL cached artifact, compare hash | Exact bytes and valid permissions |
| Are cache misses working? | GET/PULL uncached artifact in lab/staging | Proof remote was queried |
| Is 404 caused by negative cache? | TTL, first-request timestamp, upstream existence | Do not confuse with auto-block |
| Can Maven fetch all POMs/JARs/plugins? | Maven client with clean cache | Project resolves/builds |
| Can npm fetch metadata/tarballs? | `npm view` + `npm pack`/consumer install | Exact version and package |
| Can Docker pull all layers? | Real Docker/OCI client | Manifest and layers accessible |
| Has recovery completed safely? | Status + client smoke test + logs | Not just UI status change |
| Is there a change rollback plan? | Change record/runbook | Can revert to prior valid config |

## 17. Practice Exercises

### Exercise 1 — Distinguishing Online from Auto-Blocked

A Maven proxy displays `Online - Remote Auto Blocked and Unavailable`. An operator remarks: “If the repository is online, it cannot be an upstream error.”

**Question:** Where is this reasoning wrong?

**Suggested answer:** Online describes the serving state of the repository inside Nexus; remote status describes outbound connectivity to the upstream. A proxy can be online while its remote is auto-blocked, meaning cached packages still work while cache misses fail.

### Exercise 2 — Negative Cache or Auto-Block?

On day one, `com.example:lib:1.0.0` was unpublished and the Nexus proxy returned 404. An hour later the package appeared upstream, yet Nexus still returns 404 while remote status is Available.

**Question:** What should be checked first?

**Suggested answer:** Coordinates/path, negative cache TTL, metadata age, and publish timestamp. Do not assume remote auto-block. If cache refresh is needed, follow version-supported procedures, understand the impact, and avoid arbitrary deletion.

### Exercise 3 — Will Raising Timeouts Fix Everything?

An upstream consistently throws `SSLHandshakeException` because Nexus does not trust an internal CA. The team proposes raising request timeout from 20 to 120 seconds.

**Question:** Does this target the root cause?

**Suggested answer:** No. That is a TLS trust/CA error, not a slow remote response. Inspect the certificate chain/hostname and Nexus/JDK truststore safely. Increasing timeouts never makes an untrusted certificate trusted.

### Exercise 4 — Testing Cache Hit and Cache Miss

In a lab, before disconnecting the upstream, you downloaded artifact A through the proxy while never requesting artifact B. After disconnecting the upstream, A still downloads while B fails.

**Question:** What does this prove, and what does it not yet prove?

**Suggested answer:** It aligns with cached serving for A and remote dependency for B, yet does not prove auto-block triggered. Inspect remote status, logs, timestamps, TTLs, and request paths; also verify A's checksum.

### Exercise 5 — Docker 401 on `/v2/`

An unauthenticated `curl` to `https://registry.example/v2/` returns HTTP 401 with `WWW-Authenticate`.

**Question:** Can you declare the remote down?

**Suggested answer:** No. That can be a standard registry auth challenge. Inspect challenge/token services, run pull with a valid client/credentials, and check Nexus logs if the proxy still fails.

### Exercise 6 — Upstream Just Recovered

A vendor remote recovered after an outage, yet the proxy still shows auto-blocked on the first check afterward.

**Question:** What should you do?

**Suggested answer:** Watch the health-check mechanism and unblock timing, check the Nexus → remote path, DNS/TLS/proxy auth, then test an uncached asset once status allows. Do not repeatedly restart Nexus, wipe caches, or blindly disable auto-block.

### Exercise 7 — Permissions and Safety During Incident Response

A production pipeline fails, and someone proposes putting an admin token in CI, disabling TLS, turning off auto-block, and giving every runner direct Internet access.

**Question:** What are the risks and better alternatives?

**Suggested answer:** Those changes break source governance, secret hygiene, and network controls while amplifying load on failing upstreams. Isolate the true root cause (inbound auth, outbound remote, TLS, or cache) and apply targeted fixes using least-privilege accounts and approved recovery procedures.

## 18. Summary

**Auto-blocking in a Nexus Repository proxy is a protective mechanism when an upstream becomes unavailable**, preventing client requests from piling up behind a slow or failing remote. Seeing `Online - Remote Auto Blocked and Unavailable` **does not mean Nexus or all cached data is offline**: cached artifacts can often still be served while new metadata or cache misses depend on remote connectivity.

To handle incidents accurately, distinguish **repository online/offline**, **manual block**, **auto-block**, **404 negative cache**, and **component/metadata TTLs**. Start from UI status and `nexus.log`, inspect the **Nexus → upstream** network path, check DNS/TLS/auth/timeouts/retries, and wait for or verify recovery using real clients. Never toggle cache, permissions, TLS, or protective controls reflexively.

A reliable operational workflow combines **status evidence + logs + cache hit/miss checks + Maven/npm/Docker smoke tests + alerting and runbooks**, keeping CI/CD pipelines connected to governed artifact sources even during upstream disruptions.

## Official References

- [Sonatype — Repository Management: Repository States](https://help.sonatype.com/en/repository-management.html) — distinguishing proxy, hosted/group, and online/offline states.
- [Sonatype — Configurable Repository Fields](https://help.sonatype.com/en/configurable-repository-fields.html) — `Blocked`, `Auto Blocking Enabled`, cache ages, and negative cache fields.
- [Sonatype Support — Online - Remote Auto Blocked and Unavailable](https://support.sonatype.com/hc/en-us/articles/23276928301971-Repository-A-proxy-repository-is-not-working-status-says-Online-Remote-Auto-Blocked-and-Unavailable) — status meaning, self-recovery checks, and troubleshooting notes.
- [Sonatype — HTTP Request and Proxy Settings](https://help.sonatype.com/en/http-request-and-proxy-settings.html) — Nexus outbound HTTP proxy, timeouts, and retries.
