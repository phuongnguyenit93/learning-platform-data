# Choosing a Version and Checking Compatibility Before Upgrading Nginx

## 1. Why Shouldn't You Choose a Version Simply by the Latest Number?

Nginx can act as a web server, reverse proxy, load balancer, and TLS/HTTPS termination point in front of multiple backends. An upgrade can alter how HTTP/2, HTTP/3, WebSocket, gRPC, caching, rate limiting, or module loading behaves. Therefore, the goal of an upgrade is not merely getting a higher version number, but **preserving required existing behaviors while gaining the benefits of the target version**.

Within the **NETWORK_PROXY_NGINX** module, this lesson provides a pre-upgrade decision workflow: identifying the current version and installation source, defining compatibility requirements, testing on a representative environment, choosing a rollout strategy, and preparing rollback.

After this lesson, learners will be able to:

- Distinguish release branches, packaged builds, and commercial Nginx editions.
- Compile an inventory of versions, build options, modules, libraries, and backends requiring compatibility.
- Spot risks when configuration syntax, TLS, protocols, and dynamic modules change.
- Design a pre-upgrade test suite for a user-facing reverse proxy.
- Explain why reloading configuration is not sufficient to guarantee the new binary is in use.

## 2. Choosing the Release Branch and Distribution Source

### 2.1. Mainline, Stable, NGINX Open Source, and NGINX Plus

For **NGINX Open Source**, the release history uses two primary branches:

| Option | Characteristics | Decision Criteria |
| --- | --- | --- |
| **Mainline** | Receives new features and improvements earlier; typically includes recent bug fixes as well. | Need new features, have testing capacity, and track changes. |
| **Stable** | Maintained with a focus on critical bug fixes; typically fewer feature changes. | Prioritize low rate of change and current needs are already met. |
| **Linux distribution packages** | Versions, compilation options, paths, and patches are managed by the distributor. | Need integration with OS package management, support, and lifecycle. |
| **NGINX Plus** | Commercial product with its own release lifecycle, features, modules, and support policies. | Using NGINX Plus features/support and must comply with that release's compatibility. |

The **mainline** and **stable** labels do not imply that mainline is experimental or that stable is always safer in every case. Version evaluation must be based on release notes, bug fixes, security patches, features, and test results. Latest version numbers, actively maintained branches, and support schedules all change over time; verify current information from the actual distribution source.

**Do not assess security solely by the displayed version number.** Linux distributors may *backport* security patches into a package carrying an older upstream version number. To determine whether a CVE has been addressed, cross-check security advisories, full package version identifiers, and distributor changelogs.

**Planning references:**

- NGINX downloads, documentation, and release announcements: https://nginx.org/
- Official NGINX documentation: https://nginx.org/en/docs/
- NGINX Plus site and product documentation: https://docs.nginx.com/
- Package repositories, security advisories, and changelogs of the Linux distribution or container image in use.

### 2.2. Installation Source Dictates the Upgrade Path

Before picking a target version, answer: does Nginx currently come from the **OS repository**, **official NGINX repository**, **self-compiled binary**, **container image**, or **NGINX Plus package**?

Do not mix package sources arbitrarily. Builds from different sources may use different configuration paths, service accounts, service names, modules, and build flags. For instance, under the same `nginx` command, a distro package binary and a self-compiled binary may differ in module directories and how they locate `nginx.conf`.

For containers, the version to evaluate is **image + digest + base OS + libraries + configuration**, not just the `nginx:...` tag. Tags can be re-published, whereas the digest identifies the exact image contents deployed.

## 3. Step 1: Inventory the Current System

Inventorying is the prerequisite for comparing **current → target**. Without knowing the running configuration, modules, and build, version selection becomes guesswork.

### 3.1. Identify Version and Binary Characteristics

On Linux, you can run:

~~~bash
# Version of the binary invoked via PATH.
nginx -v

# Version, compiler, SSL library, and compilation options.
nginx -V

# Executable path found by the shell.
command -v nginx

# Validate configuration and referenced files.
sudo nginx -t

# Print configuration with includes expanded for inventory (may contain secrets).
sudo nginx -T
~~~

**`nginx -v`** shows only the version string. **`nginx -V`** additionally shows how Nginx was compiled, `--with-...`, `--add-module`, `--add-dynamic-module` flags, config/module paths, and OpenSSL details where applicable. This data is vital if using HTTP/2, HTTP/3, TLS, or external modules.

**Note:** `nginx -V` inspects **the binary the command invokes**. If the system replaced the binary on disk while an older master process is still running, that output may not match the serving process. Cross-check PID, executable path, and service lifecycle; on Linux, `/proc/<PID>/exe` can assist inspection when permissions allow.

### 3.2. Identify Packages and Release Repositories

On Debian/Ubuntu:

~~~bash
dpkg-query -W nginx
apt-cache policy nginx
apt list -a nginx
~~~

On RPM/DNF-based systems, such as many Fedora/RHEL-compatible distros:

~~~bash
rpm -qa 'nginx*'
dnf info nginx
dnf --showduplicates list nginx
~~~

These commands are primarily for **observation**; which packages are available still depends on configured repositories and current metadata. If using containers, record the image name, digest, Nginx version inside the image, and configurations baked in or mounted.

### 3.3. Build an Operational Inventory

| Item | Questions to Answer | Example Evidence |
| --- | --- | --- |
| Nginx version | Which version is installed and which is actually running? | `nginx -V`, master PID, package list / image digest |
| Release source | Distro, nginx.org, Plus, manual build, or custom image? | Repository and package/image metadata |
| Operating system | Distribution, CPU architecture, VM/container environment? | OS and architecture details |
| Libraries | What constraints exist for OpenSSL/TLS, PCRE/PCRE2, zlib? | Build options, package dependencies, library versions |
| Modules | Are there dynamic modules or third-party modules? | `load_module`, module package list, `nginx -V` |
| HTTP/TLS | Are HTTP/2, HTTP/3, ALPN, TLS 1.3, client certificates used? | Configuration and actual connection results |
| Reverse proxy | Upstream, health checks, timeouts, keepalive, WebSocket, gRPC? | `upstream`, `proxy_pass`, `grpc_pass`, tests |
| Data/state | Where are disk caches, shared memory zones, logs, and certificates? | Paths, file permissions, mounts/volumes, config directives |
| Operations | Are systemd, container orchestrator, or external load balancers used? | Service manifest, deployment, and restart policy |

**Inventory security:** `nginx -T` can expose paths to TLS keys, tokens, or internal details in the configuration. Store and share only sanitized outputs with secrets removed; never post raw production configs on public tickets.

## 4. Step 2: Identify Compatibility Requirements of the Target Version

### 4.1. Configuration Syntax and Semantic Compatibility

A configuration may be **syntactically valid** yet **change behavior** after an upgrade. Read the release notes for every change between the current and target versions, paying attention to:

- **Removed or deprecated directives.** For example, how HTTP/2 is enabled has changed in newer versions; do not copy config snippets from another Nginx generation without verifying directive support.
- **Changed default values.** Check timeouts, TLS, algorithms, or log levels if the system relies on defaults.
- **Matching behavior for `server_name`, `location`, rewrites, and `proxy_pass`.** Test real URIs, trailing slashes, and forwarded headers.
- **`http`, `stream`, and `mail` blocks.** Do not assume a module or directive exists across all builds.

Inspect the configuration using `nginx -T` on the current machine and use the **target binary** to run `nginx -t` against a test copy of the configuration. `nginx -t` is a necessary check, but it does not prove backends, TLS handshakes, or real HTTP flows actually work.

### 4.2. Dynamic Modules and ABI

Nginx modules can be **compiled statically at build time** or **loaded dynamically** via `load_module`. Many third-party modules are tightly coupled to the exact version, compiler flags, or ABI they were built against.

~~~nginx
# Syntax example only: path and module must match the system.
load_module modules/ngx_http_example_module.so;
~~~

For dynamic modules, you need to:

1. List the exact modules being loaded and each module's provider.
2. Match compatible module builds with the target Nginx version, CPU architecture, and build flags.
3. Ensure module packages are upgraded to **matching compatible versions** alongside the binary.
4. Run `nginx -t` on the target build to catch errors such as *module is not binary compatible*.

The `--with-compat` option can assist dynamic compatibility in scenarios designed for it, but **it does not guarantee every arbitrary module is compatible across all versions or build styles**. Never assume "a `.so` file loaded on the old version will definitely load on the new version."

### 4.3. TLS/HTTPS and Related Libraries

TLS capability depends simultaneously on Nginx, how it was compiled, cryptographic library versions, and OS security policies. For an HTTPS reverse proxy, verify:

| Topic | Points to Verify |
| --- | --- |
| TLS 1.2/TLS 1.3 | Do the Nginx build and SSL library support the required protocols? |
| Certificate/key | Complete certificate chain, key algorithm, key read permissions, and expiration date. |
| SNI | Virtual host serves the right certificate when multiple domains share an IP. |
| ALPN/HTTP/2 | Client and server negotiate HTTP/2 or HTTP/1.1 as expected. |
| HTTP/3/QUIC | Build includes the feature, suitable TLS library, UDP, and required deployment config. |
| mTLS | Whether the application requires client certificate verification. |
| Upstream HTTPS | Verify SNI, certificate hostname, and trust chain for the Nginx → backend connection. |

For instance, changing SSL libraries can surface previously ignored issues in certificate chains or cipher suites. Clients connecting over HTTPS does not prove **Nginx connects securely over HTTPS to upstreams**: both directions have separate policies and configurations.

### 4.4. Features Related to Proxying, Caching, and Access Limits

Do not treat passing `nginx -t` as sufficient for these features:

| Feature | Cases to Re-Test After Upgrading |
| --- | --- |
| Virtual host / location | `Host` header, paths with special characters, rewrites, redirects, location selection order. |
| Load balancing / upstream | Backend returning errors, keepalive connections, failover, timeouts, and load balancing algorithms. |
| WebSocket | `Upgrade`/`Connection` headers, 101 upgrade, long-lived connections, reconnect after restart. |
| gRPC | End-to-end HTTP/2 as needed, `grpc_pass`, timeouts, and streaming. |
| Cache | Cache keys, cache zones, volume paths, permissions, and cache invalidation policies. |
| Rate limiting / access | `limit_req`, `limit_conn`, allow/deny rules, real client IP behind reverse proxy. |
| Logging / metrics | `access_log`, `error_log`, log format, log rotation, metrics collector, and dashboards. |

An easily missed bug: after changing Nginx, the app still returns HTTP 200 for simple requests, yet WebSocket upgrades fail or gRPC streaming times out. Therefore, **compatibility tests must exercise the protocols in use**, rather than checking only the homepage.

## 5. Step 3: Choose the Target Version Using a Decision Matrix

There is no rule to "always upgrade to the absolute latest." Score each candidate on evidence:

| Criterion | Approval Question | Priority |
| --- | --- | --- |
| Security and support | Does the version/package include needed patches and remain supported? | Mandatory |
| Features | Does it support the HTTP/2, HTTP/3, TLS, stream, gRPC, caching, etc. in use? | Mandatory if used |
| Modules | Do all modules have compatible builds? | Mandatory |
| OS and libraries | Do runtime, libc, SSL, and CPU architecture match? | Mandatory |
| Configuration | Does the current config load and is behavior verified? | Mandatory |
| Degree of change | Does the version jump introduce many changes or deprecated features? | Risk reduction |
| Operations | Are there clear canary, monitoring, rollback, and package/image management plans? | Mandatory |

**Scenario example:** a system uses a third-party WAF module and many long-lived WebSockets. There are two target candidates:

- **Candidate A:** contains needed bug fixes, the WAF module has a compatible package, and all WebSocket and TLS tests pass.
- **Candidate B:** adds HTTP/3, but the WAF module does not yet have a compatible build.

If HTTP/3 is not yet a business requirement, **Candidate A is the more sound choice at deployment time**. Candidate B can be re-evaluated once the module vendor releases a matching build and tests pass. This is an evidence-based decision, not a decision based on branch names.

## 6. Step 4: Build an Equivalent Staging Environment

A good staging environment must reproduce differences that can affect Nginx:

- Target Nginx version, build/modules, and OS/base image.
- Virtual hosts, upstreams, test certificates, timeouts, rate limits, and cache configuration.
- Proxy architecture in front of/behind Nginx, including `X-Forwarded-For`, `Host`, and TLS termination.
- Backends or mocks with representative behavior: success, slow responses, dropped connections, 5xx errors.
- Realistic traffic patterns: short requests, large uploads, keep-alive, WebSocket, and streaming.

Do not copy private keys, passwords, or personal data from production to staging just to simulate compatibility. Replace them with test certificates, separate secrets, and appropriate dummy data.

### 6.1. Minimum Verification Sequence

With the **target binary and configuration**:

~~~bash
# 1. Check build and modules.
nginx -V

# 2. Check syntax, referenced files, and access permissions.
sudo nginx -t

# 3. Inspect warnings and check logs after starting staging.
sudo tail -n 100 /var/log/nginx/error.log
~~~

Log paths may vary by OS or image; in containers you typically read stdout/stderr. Confirm that commands act on the **staging instance**, rather than mistakenly hitting a production instance on the same machine.

When staging listens on HTTPS with a valid certificate for `app.example.test`, test the path from client to Nginx:

~~~bash
# Preserve Host + SNI by domain name, send to staging IP.
curl -v --resolve app.example.test:443:192.0.2.10 \
  https://app.example.test/health

# Request HTTP/2 if your curl build supports this feature.
curl -v --http2 --resolve app.example.test:443:192.0.2.10 \
  https://app.example.test/api/

# Inspect handshake and server-side certificate details.
openssl s_client -connect 192.0.2.10:443 \
  -servername app.example.test
~~~

The address **192.0.2.10** belongs to a documentation example range; replace it with the actual staging IP. If an endpoint uses HTTPS, do not add `-k` to skip TLS verification just "to let tests pass"; doing so can hide certificate or trust-chain errors. If HTTP/3 needs testing, the client must support QUIC/HTTP/3 and the network path must permit the necessary UDP traffic.

### 6.2. Functional Test Suite

| Group | Specific Test | Passing Indicator |
| --- | --- | --- |
| Configuration | `nginx -t`, check warnings and loaded modules. | No errors, no unassessed warnings. |
| Virtual hosts | Call valid/invalid Host, test HTTPS SNI and key `location` blocks. | Routing, redirects, headers, and status codes match design. |
| Proxy / upstream | GET/POST, large request bodies, backend drops or slowness. | Proper forwarding, timeouts, and 502/504 per desired policy. |
| Load balancing | Send multiple requests, disable one backend in staging. | Distribution and error handling follow policy. |
| TLS | Connect with representative clients, inspect chain, protocol, and ALPN. | No certificate errors; does not break required clients. |
| WebSocket | Handshake, bidirectional messaging, persistent connection, and close/reconnect. | 101 Upgrade and stable session. |
| gRPC | Unary + server/client streaming if used by the app. | No abnormal HTTP/2, proxy, or timeout errors. |
| Cache | Miss → hit, TTL, purge/invalidation per design. | Does not serve wrong or sensitive data from cache. |
| Access / rate limit | Allowed clients, blocked clients, traffic exceeding threshold. | 403/429/503 (per config) and corresponding logs. |
| Observability | Check error/access logs, metrics, and alerts. | Able to trace requests and detect regressions. |
| Performance | Compare p50/p95/p99, RPS, CPU, RSS, connection counts, 5xx against baseline. | Does not exceed agreed degradation thresholds. |

HTTP status codes are determined by **specific configuration**: for example, `limit_req` has a default status code that can be reconfigured via `limit_req_status`. Test scenarios must compare against the **expected behavior** of the service rather than assuming every system returns 429 when rate-limited.

## 7. Step 5: Plan Deployment and Rollback

### 7.1. Before Upgrading

1. Record the running Nginx version, package/image version, module list, and libraries.
2. Save the configuration with access control, including `include` files, and know where certificates, secrets, and cache volumes reside.
3. Retain a **verified** package/image of the old version and verify the ability to reinstall/relaunch it.
4. Complete staging tests and establish rollback thresholds: 5xx rate, latency, TLS failures, WebSocket disconnects, or upstream errors.
5. Prepare blast-radius controls: canary, rolling deployment, shifting traffic to another node, or a maintenance window depending on architecture.

**Rollback must be a testable plan.** A configuration updated for a newer Nginx version might not load on the older version; you must keep the **compatible binary + modules + configuration bundle**. For disk caches or shared state, assess the impact on paths, formats, memory zones, and shared data when switching versions.

### 7.2. Reloading Configuration Differs from Upgrading the Binary

This is the most easily confused point during deployment:

| Operation | Effect | Limitation |
| --- | --- | --- |
| `nginx -s reload` or HUP | Running master re-reads configuration and spawns a new generation of workers on success. | **Does not automatically replace the master binary** with a newly installed executable on disk. |
| Restart service/process | Stops the old Nginx process and starts the binary per the current unit or entrypoint. | May drop connections, especially open WebSockets/streams; depends on service manager and readiness. |
| Live binary upgrade via Nginx's Unix signal mechanism | Specialized signal procedure to run a new master alongside the old master during transition. | Complex, depends on platform/packaging; requires a dedicated runbook and testing. |
| Replace container/pod with a new image | Launches new instances containing the new binary and dependencies, gradually shifting traffic. | Must configure readiness, graceful termination, drain time, and image rollback. |

For example, after `apt upgrade nginx`, running `nginx -s reload` is not proof that the master is running the new version. You must inspect the live process and how the service is started. In a `systemd` environment, use the distribution's package update and service management workflow. In Kubernetes, typically update the image via a Deployment with readiness probes; do not manually upgrade binaries inside a running pod.

### 7.3. Decision Flowchart

~~~mermaid
flowchart TD
    A["Identify current version, install source, and requirements"] --> B["Select candidate meeting patch / support needs"]
    B --> C{"Binary + libraries + modules compatible?"}
    C -->|No| D["Change candidate or upgrade modules/OS in controlled way"]
    D --> B
    C -->|Yes| E["Test config and functionality on staging"]
    E --> F{"Functional + performance tests pass?"}
    F -->|No| G["Analyze differences, fix, and re-test"]
    G --> E
    F -->|Yes| H["Prepare rollout, monitoring, and rollback"]
    H --> I["Roll out incrementally and verify running binary"]
    I --> J{"Metrics and real requests pass?"}
    J -->|No| K["Roll back to verified binary, modules, config"]
    J -->|Yes| L["Complete rollout and record new baseline"]
~~~

## 8. Applied Example: Upgrading Nginx in Front of Two API Backends

Suppose the running architecture has:

- One Nginx instance in front of two API backends in an upstream, terminating HTTPS on the client side.
- One virtual host for `api.example.test` with `/api/` and `/ws/` locations.
- WebSocket on `/ws/`, caching for certain GET requests, and per-IP request rate limiting.
- One additional dynamic module and logs collected by a monitoring system.

**Step A – Current state:** record `nginx -V`, `nginx -T`, relevant packages, and the master PID. Identify dynamic modules, TLS policies, and how the reverse proxy sets headers for backends. Back up a secret-free copy of the configuration in shared documentation.

**Step B – Target version:** review release notes and security advisories; confirm the dynamic module has a compatible build. Check whether the HTTP/2, TLS, and cache directives in use remain valid in the new version. If syntax changes exist, update the staging configuration before testing.

**Step C – Testing:** build a staging environment with two test backends. Test HTTPS/SNI, standard API requests, long-lived WebSockets, stopping one backend, rate limiting, and caching. Compare p95 latency, HTTP 5xx, connection counts, and logs against the old version's baseline.

**Step D – Rollout:** run one new Nginx instance as a canary and shift a controlled portion of traffic. Check the version number of the **serving process**, monitor TLS errors, 502/504s, dropped WebSocket connections, CPU, and memory. Only expand rollout once defined criteria pass.

**Step E – Rollback when needed:** shift traffic back to the old instance or restore the tested old package/image, modules, and configuration. Do not assume reinstalling the old package alone is enough if the configuration was already altered for newer syntax.

## 9. Common Decision Mistakes

| Misconception | Why It Is Dangerous | Fix |
| --- | --- | --- |
| "Higher version is definitely more compatible." | Can change defaults, remove directives, or break module compatibility. | Compare release notes and test thoroughly. |
| "`nginx -t` PASS means the upgrade is safe." | Only checks config and some file conditions; does not simulate backends, TLS clients, or real load. | Add protocol, performance, and failover tests. |
| "After replacing the package and reloading, the running process is the new binary." | The old master may still be using the previous executable. | Verify the process binary and follow the proper service/binary upgrade workflow. |
| "With `--with-compat`, every module works." | External modules still depend on ABI, build, and vendor. | Use verified compatible modules and test loading in staging. |
| "A low distro version number means missing patches." | Distributors may backport patches. | Read security advisories and changelogs for the specific package. |
| "Testing GET /health returning 200 is enough." | Fails to catch SNI, WebSocket, gRPC, caching, or rate limiting errors. | Write tests covering the flows actually in use. |
| "Rollback only requires reinstalling the old binary." | New configurations, modules, and dependencies may not be backward-compatible. | Save and test the full binary + modules + config + image set. |

## 10. Suggested Practice Exercise

On a **test machine** or **lab container** running Nginx, complete the following upgrade decision sheet:

1. Run `nginx -v` and `nginx -V`. Record the version, key `--with-...` flags, SSL version (if present), and config/module directories.
2. Identify the installation source via package or image details. Record the source of the current version and the target candidate.
3. Choose three critical service features, such as HTTPS, reverse proxying, and WebSocket. State the corresponding acceptance tests.
4. Check dynamic modules and potential configuration changes between the two versions using appropriate release documentation.
5. Set up staging with the target version; run `nginx -t`, issue HTTPS requests, and test backend failures. Record results and root causes if any fail.
6. Specify the traffic shifting method, rollback criteria, how to verify the new binary is running, and where the old deployment artifacts are stored.

Recording template:

| Field | Value to Fill In |
| --- | --- |
| Current Nginx / package source | … |
| Target Nginx / reason for choice | … |
| OS, SSL, modules requiring compatibility | … |
| Directives or defaults at risk of changing | … |
| Mandatory functional tests | … |
| `nginx -t` and staging test results | … |
| Acceptable 5xx/latency/TLS/WebSocket thresholds | … |
| Deployment and rollback plan | … |

### Self-Check Questions

1. Why can a Linux distribution's Nginx package be secure even if the upstream version number looks old?
2. What factors can cause two binaries of the same Nginx version to have different HTTP/2 or TLS capabilities?
3. What risk arises when keeping an existing dynamic module after replacing the binary?
4. Why does `nginx -s reload` not prove Nginx is running the new version?
5. When `GET /health` succeeds after an upgrade but WebSockets fail, which components will you check?
6. Why must configurations edited to fit a newer version be included in the rollback plan?

## 11. Takeaways

- **Choose a version based on requirements and verified compatibility**, not solely on version numbers or stable/mainline labels.
- **Packaging source, SSL libraries, build flags, and modules** are all part of the effective version the system runs.
- **`nginx -V` + package/module inventory + release notes** tell you what to test; **`nginx -t` + protocol testing + operational monitoring** provide acceptance evidence.
- **Reloading configuration and replacing the binary are two distinct operations.** Always verify the version of the process actually serving requests.
- Every production upgrade plan requires **recoverable old deployment artifacts**, clear rollback criteria, and before/after deployment measurements.
