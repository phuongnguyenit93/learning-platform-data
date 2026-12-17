# Upgrading Packages or Images and Checking Compatibility Changes

## 1. Why Does Upgrading Nginx Require Compatibility Checks?

In the **NETWORK_PROXY_NGINX** module, Nginx serves as a web server and reverse proxy with virtual hosts, locations, upstreams, load balancing, and TLS/HTTPS. Systems can extend to caching, WebSocket, gRPC, access control, rate limiting, logging, and troubleshooting errors in front of backends. Upgrading Nginx therefore impacts multiple components simultaneously: binary, dynamic modules, OS libraries, configuration, TLS certificates, container images, and upstream connection behavior.

An upgrade can install cleanly yet break an actively used feature. For example:

- Dynamic modules built for an older Nginx version are no longer compatible with the new binary.
- Deprecated directives are removed or change syntax.
- OpenSSL or OS library changes alter TLS handshakes.
- A new image changes the process user, filesystem layout, or entrypoint.
- Upstream keepalive, HTTP/2, WebSocket, or gRPC behaves differently after the change.
- The package manager replaces the binary on disk while the service keeps running the old process until restarted.

A sound upgrade process identifies exactly which artifacts change, verifies compatibility before sending traffic, deploys per node group, and keeps a rollback path.

```text
                 Change request
                       |
                       v
             Inventory current release
                       |
                       v
          Review release notes and support
                       |
                       v
          Build compatibility/test matrix
                       |
                       v
          Upgrade package or image in staging
                       |
                       v
            Config + module + traffic tests
                       |
                       v
              Canary / rolling rollout
                       |
                       v
             Observe and compare metrics
                  /            \
               PASS            FAIL
                |                |
                v                v
          Complete rollout    Rollback
```

This lesson focuses on upgrading packages on VMs/bare metal and upgrading container images. The verification steps also apply to Nginx in Kubernetes or other orchestrators.

After this lesson, learners will be able to:

1. Inventory the running Nginx version, package source, modules, OpenSSL, OS, and image.
2. Distinguish package upgrades from configuration changes and image changes.
3. Read release notes and identify directives, defaults, or modules that may change.
4. Check dynamic modules, ABI, architecture, and shared-library dependencies.
5. Test TLS, HTTP/2, WebSocket, gRPC, caching, auth, and rate limiting after upgrading.
6. Pin packages/images by reproducible versions and artifact digests.
7. Execute staging, canary, and rolling updates with health checks.
8. Distinguish config reloads from restarts to activate a new binary.
9. Plan rollbacks for packages, images, modules, and configuration.
10. Use metrics, logs, and traces to decide whether to proceed with rollout or abort.

## 2. Identifying Exactly What Is Running

### 2.1. Collect Nginx Version Details

Before upgrading, capture outputs of:

```bash
nginx -v
nginx -V 2>&1
nginx -t
nginx -T
```

Meaning:

- **nginx -v:** the Nginx version reported by the invoked binary.
- **nginx -V:** configure arguments, compiler, and OpenSSL build/runtime library info.
- **nginx -t:** validates configuration and module loading.
- **nginx -T:** prints the complete configuration after includes.

`nginx -T` output may contain hostnames, internal addresses, certificate paths, headers, or sensitive details. Store it only with appropriate access controls and redact before sharing.

### 2.2. Check Binaries and Service Processes

Upgrading a package does not necessarily switch running processes to the new binary immediately. The package manager may replace the executable on the filesystem while old master/workers keep running until the service restarts or undergoes a dedicated binary upgrade procedure.

Check:

```bash
command -v nginx
ps -eo pid,ppid,args | grep '[n]ginx'
systemctl status nginx
systemctl cat nginx
```

Record:

- Binary path used by the service.
- Master process PID.
- Worker process count.
- Unit file and `ExecStart`/`ExecReload`.
- User/group running Nginx.
- PID file and log paths.
- How the package manager handles the service during upgrades.

Do not conclude running processes use the new binary solely because `nginx -v` in a shell shows the new version. Confirm the service has activated the new binary per system procedures.

### 2.3. Identify the Package Source

Nginx builds may come from OS repositories, official NGINX repositories, NGINX Plus repositories, or internal builds. These sources can differ in patches, configure options, module packages, and support lifecycles.

On Debian/Ubuntu:

```bash
dpkg-query -W 'nginx*'
apt-cache policy nginx
apt-cache madison nginx
```

On RPM-based systems:

```bash
rpm -qa | grep '^nginx'
dnf info nginx
dnf list --showduplicates nginx
```

Exact package names may be `nginx`, `nginx-core`, `nginx-full`, `nginx-extras`, or separate module packages depending on the repository. Identify installed packages and release sources before upgrading.

### 2.4. Module Inventory

Record all active modules:

- Built-in/static modules.
- Package-provided dynamic modules.
- Third-party modules.
- WAF or security modules.
- Tracing/observability modules.
- Stream or mail modules if used.
- Custom internally built modules.

`nginx -V` displays binary configure arguments, yet does not always list every dynamically loaded module. Inspect `load_module` directives and package metadata:

```bash
nginx -T
dpkg-query -W 'nginx-module-*'
rpm -qa | grep -E 'nginx.*module'
```

Do not read configuration from another environment to infer active modules. The inventory must reflect the exact node or image being upgraded.

### 2.5. Library and OS Inventory

Record:

| Component | Details to Capture |
| --- | --- |
| Nginx | Version, edition, package source, configure arguments |
| OS | Distribution, release, kernel, and architecture |
| OpenSSL | Build/runtime version and package source |
| Dynamic modules | Name, version, source, and dependencies |
| Runtime libraries | Shared libraries required by binaries/modules |
| TLS | Protocols, cipher policies, certificate chains |
| Container | Image tag, digest, base image, entrypoint |
| Configuration | Commit/version, checksum, and include paths |
| Service | User, systemd unit, PID, file descriptor limits |

This baseline lets you compare post-upgrade state and reproduce the old version during rollback.

## 3. Reading Release Notes and Scoping Changes

### 3.1. Check the Target Version

Before choosing an upgrade target, determine:

- Current version and target version.
- Whether the version remains supported.
- Release notes of all intermediate versions if jumping multiple minor releases.
- Relevant security advisories and CVEs.
- Whether any module has its own support matrix.
- New OS, compiler, OpenSSL, or library requirements.
- Default changes, deprecated directives, or removed directives.

Do not read only the target release notes when spanning multiple releases. A change introduced in an intermediate minor release can still impact existing config.

### 3.2. Categorizing Changes

| Category | Questions to Answer |
| --- | --- |
| Breaking changes | Which configs or APIs are no longer compatible? |
| Deprecated directives | Which directives must be replaced before upgrading? |
| Default changes | Did timeout, TLS, HTTP/2, buffering, or logging defaults change? |
| Module changes | Were modules added/removed, renamed, or ABI-changed? |
| Security changes | Did TLS defaults, certificate validation, or request parsing change? |
| OS dependencies | Did OpenSSL, PCRE, zlib, or runtime libraries change? |
| Container changes | Did user, paths, entrypoint, signal handling, or base image change? |
| Performance | Did worker, connection handling, caching, or upstream behavior change? |

Build a test checklist for every change. Never assume a release is compatible solely because `nginx -t` passes.

### 3.3. Check Deprecated Directives and Defaults

Use `nginx -T` on the current environment to save the effective config. Cross-reference every directive against the target version's documentation.

For example, the syntax for enabling HTTP/2 on listeners evolved across Nginx releases. In newer versions, the `http2 on` directive is supported and the `http2` parameter in `listen` was deprecated starting in Nginx 1.25.1. Configuration should track the target version's documentation rather than keeping old syntax indefinitely.

Other areas that can change include:

- SSL/TLS protocol and cipher defaults.
- Proxy buffering and request body limits.
- Upstream keepalive and connection reuse.
- Resolver and DNS behavior.
- Cache locking, stale responses, and cache keys.
- Header forwarding and real IP handling.
- HTTP/3/QUIC support depending on build.
- Logging variables and module-specific variables.

### 3.4. Separate Binary Changes from Config Changes

A deployment might bundle multiple kinds of changes:

1. Upgrading the Nginx binary.
2. Upgrading dynamic modules.
3. Modifying `nginx.conf` or include files.
4. Upgrading OS/OpenSSL.
5. Changing the container base image.
6. Changing upstream applications.

Changing everything simultaneously makes root-cause analysis difficult when failures occur. Separate changes into groups that can be tested and rolled back independently, unless dependencies force upgrading together.

### 3.5. Build a Compatibility Matrix

Example template:

| Item | Current | Target | Verification Evidence |
| --- | --- | --- | --- |
| Nginx | Version A | Version B | `nginx -v`, release notes |
| OS | Distribution A | Distribution B | Vendor support matrix |
| OpenSSL | Version A | Version B | `nginx -V`, package metadata |
| WAF module | Connector A | Connector B | Module compatibility matrix |
| OTel module | Module A | Module B | NGINX module documentation |
| HTTP/2 | Config syntax A | Config syntax B | `nginx -t`, protocol tests |
| TLS | Cipher policy A | Cipher policy B | `openssl s_client` |
| Container | Image digest A | Image digest B | Registry metadata |
| Upstream | Protocol A | Protocol B | Synthetic request tests |

Mark any unverified cell as pending rather than assuming compatibility.

## 4. Checking Dynamic Modules and ABI

### 4.1. Why Do Dynamic Modules Easily Mismatch?

Dynamic modules load into Nginx processes and depend on the binary's module API/ABI as well as linked shared libraries. A module compiled for a different version or configure set may fail to load after Nginx upgrades.

Common errors:

- `module is not binary compatible`.
- `undefined symbol`.
- `cannot open shared object file`.
- `error while loading shared libraries`.
- `unknown directive` because the module did not load.

The existence of an `.so` file does not prove compatibility.

### 4.2. Inspect Module Files

Example:

```bash
file /usr/lib/nginx/modules/ngx_http_example_module.so
ldd /usr/lib/nginx/modules/ngx_http_example_module.so
```

Substitute the actual path. Verify:

- Module architecture matches the Nginx binary.
- All shared libraries resolve.
- The module was built for the exact Nginx target.
- The module package comes from a matching repository.
- No stale module files remain in included directories.

### 4.3. --with-compat Does Not Guarantee Compatibility Across All Versions

`--with-compat` helps support dynamic module compatibility across certain build configurations. It does not make a module compiled for any Nginx version compatible with an arbitrary binary.

Preferred order:

1. Install module packages distributed from the same repository as Nginx.
2. Use package versions matching the exact Nginx version.
3. If building from source, match source version and configure arguments to the target binary.
4. Verify compiler, architecture, and dependencies.
5. Load the module in staging and run tests.

### 4.4. Verify load_module

The `load_module` directive must sit in the `main` context:

```nginx
load_module modules/ngx_http_example_module.so;

events {
    worker_connections 1024;
}

http {
    # HTTP configuration
}
```

Never place `load_module` inside `http`, `server`, or `location`. Relative paths depend on Nginx's prefix; verify paths on the actual host or image.

### 4.5. Check Module Directives

A module may load cleanly while its directives or behaviors changed. Verify:

- Do the directives still exist?
- Did directive contexts change?
- Did defaults change?
- Does the module require new config files or dependencies?
- Were any log variables added or removed?
- Did performance or security behaviors change?

Run `nginx -t` on the target config and send live requests through the module. `nginx -t` does not verify every module policy or behavior.

## 5. Upgrading Nginx via Package Manager

### 5.1. Pre-Installation Preparation

Before upgrading:

- Record version and package source.
- Save redacted `nginx -V` and `nginx -T`.
- Back up configuration and include files.
- Save current package versions.
- Save the dynamic module list.
- Confirm certificates and private keys remain in place with proper permissions.
- Verify log, PID, and runtime directories.
- Ensure you can revert to old packages/artifacts.
- Have a staging node or canary node ready.

Never back up private keys to unprotected locations. Backups must preserve appropriate file permissions and ACLs.

### 5.2. Simulate Package Changes

On Debian/Ubuntu, check candidates and simulate:

```bash
apt-cache policy nginx
apt-get -s install --only-upgrade nginx
```

On RPM-based systems:

```bash
dnf info nginx
dnf upgrade --assumeno nginx
```

Package names in examples may vary by repository. If Nginx is split into multiple packages, simulate all related packages including dynamic modules.

Review the list of packages to upgrade, downgrade, or remove. Never confirm a transaction if the package manager intends to remove a module actively configured for loading.

### 5.3. Upgrade Packages

Once staging and compatibility tests pass, upgrade with the OS package manager.

Debian/Ubuntu:

```bash
sudo apt-get update
sudo apt-get install --only-upgrade nginx
```

RPM-based:

```bash
sudo dnf upgrade nginx
```

These examples assume a package named `nginx`. Use your system's actual packages/versions/repositories—especially with `nginx-core`, `nginx-full`, `nginx-module-*`, or NGINX Plus.

### 5.4. Inspect Package Scripts and Service Actions

Package maintainer scripts may reload or restart the service during upgrades. Behavior varies by distribution and package source.

After the transaction:

1. Check installed package version.
2. Check service status.
3. Inspect error logs.
4. Confirm the new process was activated.
5. Run `nginx -t`.
6. Send synthetic requests.
7. Confirm modules loaded.

If the new package replaced the binary while the service still runs old processes, activate the new binary per approved service procedures. Do not assume a config reload replaces the running executable.

### 5.5. Reload vs. Restart

- **Reload:** master rereads configuration and spawns new workers using the currently running binary; old workers finish in-flight requests gracefully.
- **Restart:** service manager stops/starts the service per unit policy, normally activating the newly installed executable.
- **Binary upgrade:** Nginx provides a dedicated signal-based live binary upgrade procedure to minimize disruption in some cases; use only when PID/old master mechanics and the runbook are thoroughly understood.

Config validation and reload commands:

```bash
sudo nginx -t
sudo systemctl reload nginx
```

This only reloads configuration for the running master. It is not a reliable way to switch to a newly installed binary. For package upgrades, use a restart or proper binary upgrade workflow, ideally within a rolling deployment to prevent outages.

### 5.6. Post-Upgrade Verification

```bash
nginx -v
nginx -V 2>&1
nginx -t
systemctl status nginx
journalctl -u nginx --since "10 minutes ago"
```

Verify both the package database and process/service state. Never rely solely on the version string of `nginx` on `PATH`.

## 6. Upgrading Container Images

### 6.1. Tags and Digests

Container images should be explicitly pinned:

- Fixed tags identify human-readable versions.
- Digests identify immutable image contents precisely.
- Tags like `latest` or `stable` can move to different contents over time.
- A new image can change base OS, OpenSSL, user, filesystem, or entrypoint.

Example image declaration with verified version and digest:

```yaml
services:
  nginx:
    image: nginx:1.28.0@sha256:<digest-da-xac-minh>
    ports:
      - "8080:80"
    volumes:
      - ./nginx.conf:/etc/nginx/nginx.conf:ro
```

The digest here is a placeholder. Obtain real digests from the registry and verify provenance/signatures per organizational policy.

### 6.2. Inspect the Image Before Deployment

Pull the target image into staging:

```bash
docker pull nginx:1.28.0
docker image inspect nginx:1.28.0
docker run --rm nginx:1.28.0 nginx -v
docker run --rm nginx:1.28.0 nginx -V
```

These commands use an illustrative tag. Production pipelines should reference digest-pinned images.

Inspect:

- Nginx version and configure arguments.
- OS/base image.
- CPU architecture.
- Default user.
- Entrypoint and command.
- Module directory.
- Shared libraries.
- Ports and filesystem layout.
- Healthcheck and signal handling.

### 6.3. Test Mounted Config Against the Image

If configs mount from host or ConfigMaps, test with the exact target image and required volumes:

```bash
docker run --rm \
  -v "$PWD/nginx.conf:/etc/nginx/nginx.conf:ro" \
  nginx:1.28.0 nginx -t
```

If configuration includes additional files, certificates, or dynamic modules, mount them matching production. Running `nginx -t` with only `nginx.conf` while omitting includes/modules is not a complete test.

### 6.4. Docker Compose Rollout

Before replacing the image:

```bash
docker compose config
docker compose pull
docker compose ps
```

After testing, update the image in Compose and deploy the service:

```bash
docker compose up -d --no-deps nginx
docker compose ps
docker compose logs --tail=100 nginx
```

Ensure the service has a healthcheck and load balancers only send traffic to healthy containers. With a single replica, recreating the container can cause downtime; production typically uses multiple replicas or an external traffic-switching strategy.

### 6.5. Never Store Critical State in the Container Writable Layer

Containers should be replaceable. Store configs, certificates, logs, or retained state in appropriate volumes/secret stores. Never rely on files manually created in the writable layer because they vanish on recreate.

Never bake private keys into images. Use secret mounts or proper secret management.

### 6.6. Compare the New Image Against the Old Image

Run the identical test suite against both images:

- `nginx -t` with the same config.
- Module loading and dependencies.
- TLS handshakes.
- HTTP/2, WebSocket, gRPC if used.
- Upstream connects and timeouts.
- Cache behavior.
- Auth and rate limiting.
- Access/error log formats.
- User permissions and read-only filesystem.
- Healthchecks and graceful termination.

Compare outputs, statuses, and latencies; do not simply confirm the container entered the `running` state.

## 7. Upgrading in Kubernetes or Multi-Replica Environments

### 7.1. Rolling Update

In multi-replica Deployments, rolling updates replace Pods in controlled batches. Example strategy configuration:

```yaml
spec:
  replicas: 3
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxUnavailable: 0
      maxSurge: 1
```

Values are examples. `maxUnavailable: 0` requires enough capacity to launch a new Pod before terminating an old one. Check quotas, node capacity, and `PodDisruptionBudget`.

### 7.2. Readiness and Liveness

Readiness probes indicate whether a Pod can accept traffic. Liveness probes indicate whether the process needs restarting.

For Nginx:

- Readiness should check that Nginx started and required endpoints respond.
- Liveness should detect hung processes without turning transient dependency issues into endless restart loops.
- Startup probes may be needed if images start slowly.
- Avoid endpoints tied to external backends when aiming to test only the Nginx process itself.

A Pod should receive traffic only after config loads, listeners bind, and readiness conditions pass.

### 7.3. Drain Connections Before Replacing Pods

Nginx can hold long-lived connections like WebSocket, gRPC streaming, or keepalive. During rollouts:

- Remove old Pods from endpoints/services before terminating.
- Use a `preStop` hook or platform drain mechanism.
- Allow time for active connections to complete.
- Set `terminationGracePeriodSeconds` long enough for the workload.
- Verify signal handling in the image/entrypoint.
- Watch 499s, resets, and client reconnects.

Force-killing immediately cuts WebSockets and gRPC streams. Clients need proper retry/reconnect logic.

### 7.4. Deployment Rollback

Monitor the rollout:

```bash
kubectl rollout status deployment/nginx-gateway
kubectl get pods -l app=nginx-gateway
kubectl describe deployment nginx-gateway
```

If rollout fails health/readiness or degrades metrics, halt rollout and revert to a known-good revision/image:

```bash
kubectl rollout undo deployment/nginx-gateway
kubectl rollout status deployment/nginx-gateway
```

`undo` only restores Deployment history revisions. If image tags were mutable or ConfigMaps/Secrets changed independently, restore matching digests and configs too.

## 8. Testing Nginx Feature Compatibility

### 8.1. TLS and OpenSSL

After upgrading, check:

- OpenSSL build/runtime versions.
- TLS 1.2 and TLS 1.3 per policy.
- Cipher suites.
- Certificate chains and private key permissions.
- SNI and virtual hosts.
- OCSP stapling if enabled.
- Upstream TLS if `proxy_pass` uses HTTPS.
- Certificate verification and trusted CAs.

Example handshake check:

```bash
openssl s_client -connect 127.0.0.1:443 -servername app.example.test
```

Address and hostname are examples. Check both client-to-Nginx and Nginx-to-upstream TLS. A new TLS policy can reject older clients or upstreams even when Nginx starts cleanly.

### 8.2. HTTP/2 and HTTP/3

If using HTTP/2 or HTTP/3, confirm:

- Build/module support.
- Compatible listener syntax.
- ALPN negotiation.
- TLS versions/ciphers.
- UDP listeners and firewalls if using HTTP/3.
- Client compatibility.
- Upstream protocols and buffering.

Do not infer HTTP/2 works merely because port 443 returns 200 over HTTP/1.1. Test with protocol-aware clients and inspect the negotiated protocol.

### 8.3. WebSocket

WebSocket requires HTTP Upgrade/Connection forwarding and adequate connection timeouts:

```nginx
location /ws/ {
    proxy_http_version 1.1;
    proxy_set_header Upgrade $http_upgrade;
    proxy_set_header Connection "upgrade";
    proxy_read_timeout 3600s;

    proxy_pass http://websocket_backend;
}
```

This is a sample configuration; match timeouts to heartbeats and policy. After upgrading, verify 101 handshakes, idle timeouts, reconnects, and connection draining. Do not test only with standard HTTP requests.

### 8.4. gRPC

If using gRPC, verify:

- gRPC module built/supported.
- `grpc_pass` directive.
- HTTP/2 between client/proxy or proxy/upstream per architecture.
- TLS/mTLS and certificate validation.
- gRPC statuses and deadlines.
- Streaming and long-lived connections.
- Retry semantics.

Example route:

```nginx
location / {
    grpc_pass grpc://grpc_backend;
}
```

For TLS to upstreams, configure schemes and certificate verification per the grpc module docs. Test both unary RPCs and streaming RPCs if the system uses both.

### 8.5. Upstreams and Load Balancing

Check:

- Upstream names and DNS resolvers.
- Round-robin, `least_conn`, `hash`, or active policies.
- Keepalive and `proxy_http_version`.
- Health checks if using NGINX Plus or custom setups.
- `proxy_next_upstream` and retries.
- Connect/send/read timeouts.
- Behavior when a backend goes down.
- Per-upstream status and latency.

After upgrading, keepalive or resolver changes can increase backend connection counts. Monitor both Nginx and backends.

### 8.6. Cache

Check:

- Cache paths and permissions.
- Cache keys.
- Inactive/valid times.
- Cache locking and background updates.
- Bypass/no-cache rules.
- Stale response behavior.
- Disk capacity and inodes.
- Cache HIT/MISS/BYPASS ratios.

Never purge production caches just to validate an upgrade. Use staging or a separate cache namespace for testing.

### 8.7. Auth, Rate Limiting, and WAF

Check:

- `auth_request` subrequests and 2xx/401/403 statuses.
- Identity headers overwritten from trusted sources.
- `limit_req`/`limit_conn` zones loaded.
- Keys and bursts retain intended behavior.
- Dynamic WAF modules and rulesets remain compatible.
- `DetectionOnly`/blocking mode matches expectations.
- No locations accidentally bypass policy.

A single 200 response does not prove security policies still work. Test both allow and deny cases.

### 8.8. Logging and Observability

Check:

- Access log formats and JSON validity.
- Error log paths/levels.
- Request ID or trace context propagation.
- OpenTelemetry modules and exporters.
- Metrics exporters/`stub_status`/Plus API.
- Log rotation and permissions.
- No tokens, cookies, or sensitive queries logged.
- Dashboards/alerts keep time series without label/schema drops.

If a tracing module fails to load, log formats referencing module variables can cause `nginx -t` to fail.

## 9. Post-Upgrade Testing Matrix

### 9.1. Functional Smoke Tests

| Feature | Test | Expected Result |
| --- | --- | --- |
| Static web | GET asset | 200, correct content type |
| Virtual host | Send varying `Host` headers | Selects right server block |
| Location | Call exact/prefix/regex routes | Selects right handler |
| Reverse proxy | Call backend API | Accurate response from upstream |
| Load balancing | Send multiple requests | Distributes per policy |
| TLS | Handshake with hostname | Valid chain, right protocol |
| HTTP/2 | Client negotiates h2 | ALPN picks h2 |
| WebSocket | Upgrade handshake | 101 and sustained connection |
| gRPC | Unary/streaming RPC | Expected RPC status |
| Cache | Re-fetch cacheable resource | HIT/MISS per policy |
| Auth | Valid/invalid tokens | Correct Allow/401/403 |
| Rate limit | Send burst | 429/delay per policy |
| WAF | Benign and test payloads | Allow/block per mode |
| Logging | Send request with ID | Fields present, no leaked secrets |
| Observability | Send traceable request | Trace/metric/log emitted |
| Health | Query readiness endpoint | Receives traffic only when ready |

### 9.2. Performance Tests

Measure before and after upgrading under equivalent workloads:

- Requests per second.
- p50/p95/p99 latency.
- 4xx/5xx/429 rates.
- Upstream connect/header/response times.
- Active connections.
- CPU and memory.
- File descriptor usage.
- TLS handshake latency.
- Cache hit ratio.
- Worker restarts/crashes.
- Dropped logs/spans.

Never compare two test runs with different traffic mixes or concurrency and blame the Nginx version.

### 9.3. Failure Tests

In staging, test:

- One upstream unavailable.
- Upstream DNS changing addresses.
- Invalid upstream TLS certificate.
- Collector/metrics endpoint unreachable.
- Slow WAF/rate-limit service.
- Backend returning 500 or timing out.
- Nginx reload with invalid config.
- Container receiving `SIGTERM` mid-request.
- Node drained from load balancer.

Verify failure behaviors, alerts, and rollback before rolling out to production.

### 9.4. Go/No-Go Criteria

Predefine thresholds:

- `nginx -t` must pass.
- All required dynamic modules must load.
- No new startup errors or worker crashes.
- Smoke tests on core routes must pass.
- TLS/protocol negotiation meets policy.
- 5xx/latency stay within allowed limits.
- Upstream pools stay healthy.
- Logs/metrics/traces arrive at destinations.
- Rollback artifacts and configs are ready.

If a critical criterion fails, halt rollout and investigate.

## 10. Rollout Strategies

### 10.1. Staging Before Production

Staging should mirror production as closely as possible:

- Same target Nginx edition/version.
- Same module packages.
- Same configs and include files.
- Same TLS policies and upstream protocols.
- Representative traffic/test data.
- Similar metrics/logging/tracing pipelines.

A staging environment missing WAF or OTel modules cannot prove those modules are compatible.

### 10.2. Single-Node Canary

With multiple Nginx nodes:

1. Pick one node that can be separated from main traffic.
2. Drain the node from the load balancer.
3. Upgrade packages/images and modules.
4. Run config and smoke tests.
5. Admit small canary traffic.
6. Monitor latency, errors, connections, and backend health.
7. Gradually raise traffic if thresholds hold.
8. Keep old nodes as fallback until completion.

Do not canary a single node if it is a single point of failure or remaining capacity cannot absorb the drain.

### 10.3. Rolling Upgrade

With $N$ nodes, replace small batches:

- Drain nodes before upgrading.
- Upgrade and confirm readiness.
- Re-admit nodes to the pool.
- Wait an adequate observation window.
- Proceed to the next batch.

Ensure remaining capacity handles traffic. If NGINX Plus zone sync, session affinity, or local rate limits are used, assess effects when nodes leave/join the cluster.

### 10.4. Single-Node Systems

If a system has only one Nginx instance, schedule a maintenance window or temporary blue/green setup. Check whether two versions can run concurrently on separate ports/IPs and shift traffic controllably via load balancer/DNS.

Do not promise zero downtime merely by using `systemctl restart`. Interruption depends on service units, connection draining, and topology.

### 10.5. Monitor After Each Batch

Track at least:

- Nginx process/worker health.
- 4xx/5xx/429.
- 499, 502, 503, 504.
- Request latency and upstream latency.
- TLS handshake failures.
- Connection resets.
- Cache behavior.
- WAF/rate-limit decisions.
- Logs, metrics, and trace ingestion.
- CPU/memory/disk.
- Backend saturation.

Size observation windows to match traffic patterns and load cycles; never upgrade the entire fleet simply because a few smoke requests succeeded.

## 11. Rolling Back Packages, Images, and Configuration

### 11.1. Prepare Rollback Before Upgrading

Store a release record:

- Nginx package name/version/source.
- Image tag and digest.
- Module packages/versions or artifact checksums.
- OpenSSL/OS dependency versions.
- Nginx config commit/checksum.
- Certificate references and secret versions.
- Unit files/container commands.
- Test results and metric baselines.
- Recovery instructions.

Do not back up only `nginx.conf`. An older binary may need matching old modules and old shared libraries.

### 11.2. Package Rollback

If the new package fails:

1. Halt rollout.
2. Drain the node from traffic.
3. Restore the known-good package version from a trusted repository/artifact cache.
4. Restore compatible dynamic modules.
5. Restore config and dependencies if modified.
6. Run `nginx -t`.
7. Restart the service to activate the restored binary.
8. Inspect processes, logs, TLS, and upstreams.
9. Run smoke tests.
10. Return the node to traffic once healthy.

Package downgrades may fail if dependencies changed. Test package manager transactions beforehand.

### 11.3. Image Rollback

For containers, restore the old image digest and matching config. Never use mutable tags like `latest` for rollbacks because tags can move to different images.

Example:

```yaml
services:
  nginx:
    image: nginx:1.27.5@sha256:<digest-cu-da-xac-minh>
```

The digest is a placeholder. Use the exact digest captured in the release record. After swapping the image, verify the new container starts and passes healthchecks.

### 11.4. Config-Only Rollback

If the new binary is healthy yet a config change caused the error:

- Revert the config commit.
- Run `nginx -t` using the deployed binary.
- Reload configuration.
- Confirm routes, upstreams, and policies.
- Monitor metrics.

Do not downgrade the binary when the fault lies solely in a directive/config change that the current binary supports.

### 11.5. Database or Application Contract Rollback

Nginx rarely owns database schemas, yet may proxy to backends that just changed API contracts. If a backend rollback is incompatible with new routes/headers, coordinate rolling back the app contract or preserving backward compatibility.

Do not assume reverting the Nginx image suffices when upstream APIs also changed.

### 11.6. When Rollback Also Fails

If old packages fail to install or old images fail to start:

- Keep the node drained.
- Restore from verified artifacts.
- Shift to standby nodes or a blue/green pool if available.
- Preserve logs and failure evidence.
- Do not purge package caches/old images until the incident closes.
- Re-admit traffic only after readiness and smoke tests pass.

## 12. Lab: Upgrading an Nginx Image Across Two Versions

This lab uses Docker Compose to compare two Nginx images against the same configuration and verify behavior after swapping images. Run in local or staging environments.

### 12.1. Create the Lab Directory

```bash
mkdir -p nginx-upgrade-lab
cd nginx-upgrade-lab
```

Create `compose.yaml` and `nginx.conf` inside this directory.

### 12.2. Create Nginx Configuration

```nginx
worker_processes auto;

events {
    worker_connections 256;
}

http {
    log_format upgrade
        '$time_iso8601 request_id=$request_id '
        'status=$status request_time=$request_time '
        'upstream=$upstream_addr upstream_status=$upstream_status';

    access_log /var/log/nginx/access.log upgrade;

    server {
        listen 80;
        server_name upgrade.lab.test;

        location = /healthz {
            default_type text/plain;
            return 200 "ok\n";
        }

        location / {
            default_type text/plain;
            add_header X-Request-ID $request_id always;
            return 200 "nginx upgrade lab\n";
        }
    }
}
```

### 12.3. Pin Current Image

In `compose.yaml`, declare the selected current image version:

```yaml
services:
  nginx:
    image: nginx:1.27.5
    ports:
      - "18091:80"
    volumes:
      - ./nginx.conf:/etc/nginx/nginx.conf:ro
```

Tags here are illustrative; production environments should pin verified digests.

### 12.4. Validate Config and Start

```bash
docker compose config
docker compose pull
docker compose run --rm nginx nginx -t
docker compose up -d
docker compose ps
```

Send baseline requests:

```bash
curl --noproxy '*' -i http://127.0.0.1:18091/healthz
curl --noproxy '*' -i http://127.0.0.1:18091/
```

Record statuses, response headers, image ID, and logs.

### 12.5. Upgrade Image

Update the image in `compose.yaml` to the selected target version, e.g.:

```yaml
services:
  nginx:
    image: nginx:1.28.0
    ports:
      - "18091:80"
    volumes:
      - ./nginx.conf:/etc/nginx/nginx.conf:ro
```

Before recreating, review release notes and validate config with the target image:

```bash
docker compose pull
docker compose run --rm nginx nginx -v
docker compose run --rm nginx nginx -V
docker compose run --rm nginx nginx -t
```

If additional include files, modules, or certificates must be mounted, include them in test runs matching production.

### 12.6. Recreate Container and Verify

```bash
docker compose up -d --no-deps nginx
docker compose ps
docker compose logs --tail=100 nginx
```

Re-send baseline requests and compare:

- Statuses and response bodies.
- `X-Request-ID`.
- Access logs.
- Container image ID.
- Nginx version.
- Health status.
- Error logs.

### 12.7. Simulate Image Rollback

If the new image fails tests, revert to the old version in `compose.yaml`, then:

```bash
docker compose pull
docker compose up -d --no-deps nginx
docker compose ps
```

Re-send `/healthz` and `/` requests. Confirm the container runs the old image and service recovers.

### 12.8. Clean Up the Lab

```bash
docker compose down
cd ..
```

Only remove `nginx-upgrade-lab` if logs/test files are no longer needed. Never run `docker system prune` on shared machines as it can delete images/caches belonging to other workloads.

## 13. Troubleshooting Common Post-Upgrade Failures

| Symptom | Possible Cause | Investigation Steps |
| --- | --- | --- |
| Nginx fails to start | Incompatible config or module failure | `nginx -t`, error log, systemd journal |
| `unknown directive` | Dynamic module unloaded or directive changed | `load_module`, release notes, package list |
| `module is not binary compatible` | Module built for different binary | `nginx -V`, package source, module metadata |
| `undefined symbol` | Shared library or ABI mismatch | `ldd`, `file`, package versions |
| Service still uses old binary | Package updated file on disk without restarting process | PID/process, `systemctl status`, service unit |
| `nginx -t` passes yet requests fail | Runtime behavior, upstream, or TLS changed | Smoke tests, access/error logs |
| TLS handshake fails | OpenSSL/defaults/certificate/protocol changed | `openssl s_client`, error log |
| HTTP/2 fails to negotiate | Listener syntax, ALPN, or build support | `curl --http2`, `openssl`, `nginx -V` |
| WebSocket disconnects | Upgrade headers, timeouts, or termination | 101 handshake, connection logs, drain |
| gRPC unavailable | grpc module, HTTP/2, TLS, or deadlines | gRPC client test, upstream logs |
| Upstream 502/504 spikes | DNS, keepalive, timeout, or backend compatibility | Upstream timings/statuses, resolver |
| Cache HIT/MISS shifts | Cache path/key/defaults or permissions | `upstream_cache_status`, cache logs |
| WAF inactive | Module/ruleset mismatch or wrong context | Module load, audit logs, test payloads |
| Rate limits behave differently | Zone/key/defaults or module behavior | 429 rates, limit status, config diff |
| JSON log parsing fails | Schema/escaping or missing module variable | Log parser, `nginx -t`, sample lines |
| Metrics missing data | Exporter/module/API endpoint changed | Scrape targets, agent logs, endpoints |
| Container crash loop | Entrypoint, user, permissions, or config | `docker logs`, `inspect`, healthcheck |
| Container fails to bind port | Port mapping, listen address, or privileges | `docker inspect`, `ss`, container logs |
| Readiness fails | Probe path or service unready | Pod events, probe logs, endpoints |
| Latency rises post-rollout | TLS, worker, buffering, module, or upstream change | p95/p99, CPU, upstream times |

### 13.1. Investigation Workflow

1. Identify which node/image/package just changed.
2. Record live version and image digest.
3. Confirm service processes run the new binary.
4. Run `nginx -t` with the exact binary/config.
5. Check dynamic modules and dependencies.
6. Read error logs and systemd/container events.
7. Send smoke requests to each virtual host.
8. Verify TLS and protocol negotiation.
9. Compare upstream statuses/times and backend health.
10. Verify caching, auth, rate limiting, and WAF.
11. Compare metrics/logs/traces against baseline.
12. If go/no-go thresholds fail, halt rollout and roll back.

### 13.2. Common Verification Commands

```bash
nginx -v
nginx -V 2>&1
nginx -t
nginx -T
systemctl status nginx
journalctl -u nginx --since "10 minutes ago"
docker compose ps
docker compose logs --tail=100 nginx
```

Run commands appropriate for your environment. `nginx -T`, logs, and `container inspect` can reveal internal details; redact before sharing.

## 14. Production Upgrade Checklist

### Pre-Upgrade

- [ ] Confirm current version, target version, and package/image source.
- [ ] Read release notes, security advisories, and compatibility matrices.
- [ ] Save Nginx configure arguments and module inventory.
- [ ] Check OS, architecture, OpenSSL, and shared libraries.
- [ ] Check deprecated/removed directives and default changes.
- [ ] Back up config, package/image references, and module artifacts.
- [ ] Prepare staging and test matrix.
- [ ] Define canary, health checks, and rollback thresholds.
- [ ] Ensure capacity covers draining nodes.

### During Upgrade

- [ ] Upgrade one node or staging environment first.
- [ ] Install compatible dynamic modules.
- [ ] Run `nginx -t` with the target binary/image.
- [ ] Confirm the service actually runs the new binary.
- [ ] Run smoke tests for virtual hosts, locations, and upstreams.
- [ ] Check TLS, HTTP/2, WebSocket, and gRPC if used.
- [ ] Check caching, WAF, auth, and rate limiting.
- [ ] Check logs, metrics, and traces.
- [ ] Monitor 4xx/5xx, latency, connections, and resource usage.

### Post-Upgrade

- [ ] Confirm all nodes/images run the target version/digest.
- [ ] Compare metrics against baseline.
- [ ] Check error logs and worker restarts.
- [ ] Check backend health and retry rates.
- [ ] Check certificates/TLS and protocol negotiation.
- [ ] Confirm observability pipelines drop no data.
- [ ] Save release record and test evidence.
- [ ] Keep old packages/images/modules throughout the rollback window.
- [ ] Mark rollout complete only when go/no-go criteria pass.

## 15. Common Misconceptions

| Misconception | Reality |
| --- | --- |
| `nginx -v` reliably shows which binary running processes use | It prints the invoked executable's version; old processes may still be running |
| Passing `nginx -t` means the upgrade is completely safe | It checks syntax/config loading, not runtime behavior |
| Reloading config activates the new binary | Reload reuses the running master process; restart or binary upgrade is needed |
| Old dynamic modules always work with newer Nginx | Check ABI, build options, architecture, and dependencies |
| `--with-compat` guarantees module compatibility everywhere | It does not guarantee compatibility across arbitrary versions/builds |
| Fixed image tags are always immutable | Registry tags can be moved; digests pin exact contents |
| Container running means the app is healthy | Health/readiness and request tests are required |
| Rollback only requires restoring `nginx.conf` | You may need synchronized rollbacks of packages, modules, libraries, images, and configs |
| TLS working before upgrade guarantees it works after | OpenSSL/defaults/certificate handling may change |
| HTTP 200 proves every Nginx feature works | WebSocket, gRPC, caching, auth, WAF, and rate limits need dedicated tests |
| One successful canary request suffices to roll out | Observe live traffic, latencies, errors, and diverse request types |
| Restarting Nginx is always zero-downtime | Disruption depends on topology, service units, and connection draining |
| NGINX Open Source and Plus share identical module packages | Packages, features, and support matrices differ |
| Package downgrades are always straightforward | New dependencies or data/configs may break older versions |
| `docker compose down` is a rollback | It stops the stack; rollback requires old images/configs and traffic strategy |

## 16. Practice Exercises

### Exercise 1 — Build an Inventory

Collect Nginx version, configure arguments, package source, OS, OpenSSL, module list, service unit, and image digest. Establish a pre-upgrade baseline.

### Exercise 2 — Read Release Notes

Pick a target Nginx version. List breaking changes, deprecated directives, default changes, security fixes, and module compatibility items to test.

### Exercise 3 — Dynamic Modules

A node reports `module is not binary compatible` after upgrading. Write the check sequence for package source, Nginx version, configure args, ABI, architecture, `ldd`, and module packages.

### Exercise 4 — Package Upgrade

Design an upgrade procedure on Debian/Ubuntu or RPM-based systems covering transaction simulation, backups, staging, `nginx -t`, activating the new binary, and verifying the service.

### Exercise 5 — Image Upgrade

Pin an image by tag and digest. Write a Docker Compose deployment, validate config with the target image, add healthcheck, recreate, and roll back to the old digest.

### Exercise 6 — Verify TLS and HTTP/2

Design tests for handshakes, SNI, certificate chains, TLS versions, and ALPN after upgrading. Explain why an HTTP 200 response over HTTP/1.1 does not prove HTTP/2 works.

### Exercise 7 — WebSocket and gRPC

Design smoke tests for WebSocket handshakes/long-lived connections and gRPC unary/streaming RPCs. List timeouts and protocols to verify.

### Exercise 8 — Canary and Rolling Upgrade

A cluster has four Nginx nodes. Plan draining, upgrading, readiness, canary traffic, metric thresholds, and rollout ordering.

### Exercise 9 — Regression Analysis

After upgrading, p99 increases 30%, 502s spike, and the WAF module fails to load. Explain how to determine relationships between module failure, upstream latency, and statuses.

### Exercise 10 — Rollback

Design complete rollbacks for both package upgrades and image upgrades. List artifacts to retain and criteria to return nodes to traffic.

### Exercise 11 — Observability

Select metrics/logs/traces to compare pre- and post-upgrade. Design dashboards distinguishing edge, upstream, TLS, and application errors.

### Exercise 12 — Go/No-Go Review

Create a mandatory pre-fleet-rollout criteria table covering config, modules, TLS, HTTP/2, WebSocket, gRPC, cache, security policy, performance, logs, and rollback readiness.

### Acceptance Criteria

- Accurate inventory of packages/images and Nginx processes compiled.
- Release notes read and breaking/default changes identified.
- Module compatibility, ABI, and dependencies verified.
- Config reload distinguished from restart/binary upgrade.
- Packages or images upgraded with version/digest pinning.
- Actively used features and runtime behavior tested.
- Canary/rolling updates executed with health checks.
- Metrics/logs/traces read to detect regressions.
- Packages, images, modules, and configs rolled back cleanly.
- Release records sufficient to reproduce before and after states.

## 17. Official References

- [NGINX — Changes](https://nginx.org/en/CHANGES): Nginx changelog and release notes.
- [NGINX — Installing NGINX Open Source](https://docs.nginx.com/nginx/admin-guide/installing-nginx/installing-nginx-open-source/): package repositories and Nginx installation.
- [NGINX — Building dynamic modules](https://nginx.org/en/docs/dev/development_guide.html#modules): building and module compatibility.
- [NGINX Core Module](https://nginx.org/en/docs/ngx_core_module.html): `load_module`, processes, and core config.
- [NGINX HTTP/2 Module](https://nginx.org/en/docs/http/ngx_http_v2_module.html): HTTP/2 configuration.
- [NGINX WebSocket proxying](https://nginx.org/en/docs/http/websocket.html): Upgrade/Connection and WebSocket proxying.
- [NGINX gRPC Module](https://nginx.org/en/docs/http/ngx_http_grpc_module.html): `grpc_pass` and gRPC upstreams.
- [NGINX SSL Module](https://nginx.org/en/docs/http/ngx_http_ssl_module.html): TLS and certificate configuration.
- [Docker — Image digests](https://docs.docker.com/dhi/core-concepts/digests/): pinning images by digest.
- [Docker Compose — Updating containers](https://docs.docker.com/compose/how-tos/production/): deploying Compose in production.
- [Kubernetes — Deployments](https://kubernetes.io/docs/concepts/workloads/controllers/deployment/): rolling updates and Deployment rollbacks.
- [Kubernetes — Probes](https://kubernetes.io/docs/concepts/configuration/liveness-readiness-startup-probes/): readiness, liveness, and startup probes.
