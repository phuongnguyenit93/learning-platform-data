# Safe Configuration Reloading and Retaining Rollback Snapshots

## 1. Objectives and Context

In the **Configuration** chapter of the **NETWORK_PROXY_NGINX** module, we learn to operate Nginx as a **web server** and **reverse proxy**, from virtual hosts, `location`, `upstream`, load balancing, and TLS/HTTPS to caching, WebSocket, gRPC, access control, rate limiting, logging, and diagnosing issues between proxy and backend. These configurations often must change while users are active: adding backend servers, rotating certificates, shifting a route, or adjusting timeout policies.

A configuration mistake at the proxy layer can affect many applications simultaneously. Therefore, deployment is not just "edit a file and get a clean reload," but **having the ability to validate, observe, and roll back cleanly under control**.

After this lesson, you can:

1. Distinguish **syntax checking**, **reload**, **restart**, and **rollback** in Nginx.
2. Back up configurations by version before editing, accounting for `include`, symlinks, certificates, and external dependencies.
3. Execute the workflow: **capture baseline → modify → `nginx -t` → reload → verify → accept or roll back**.
4. Understand why passing `nginx -t` does not prove the application behaves properly.
5. Restore a saved configuration, validate it, and reload when post-deployment behavioral issues arise.
6. Establish habits for safe deployments across multiple Nginx hosts.

> **Practice assumptions:** Nginx runs on Linux, managed by systemd or the `nginx` binary; you have permission to manage configurations. Paths `/etc/nginx/nginx.conf` and `/var/log/nginx/error.log` are common though they vary across distributions and containers. Examples use `api.example.test`, internal IPs, and test ports rather than live production resources.

## 2. Understanding Clearly: Test, Reload, Restart, and Rollback

| Action | Example command | What happens | Notes |
| --- | --- | --- | --- |
| **Config test** | `sudo nginx -t` | Parses config, checks syntax/context, and tries opening certain referenced files | Does not prove backends are alive, routes match intent, or clients trust TLS |
| **Print loaded files** | `sudo nginx -T` | Tests and prints on-disk config plus `include` files | May contain secrets; not an in-memory snapshot of active workers |
| **Reload** | `sudo nginx -s reload` | Signals master to reload config and coordinate old/new workers | Must check logs and live requests afterward; never assume every change is 100% seamless |
| **Service manager reload** | `sudo systemctl reload nginx` | Runs reload action defined by the system unit | Depends on unit's `ExecReload`; still test syntax first |
| **Restart** | `sudo systemctl restart nginx` | Stops/starts the service via service manager | Can drop active connections; distinct from reload |
| **Rollback** | Restore files from verified backup, then test and reload | Returns system to prior configuration | Nginx has no built-in "undo" command for deployed configs |

### 2.1. What Happens When Nginx Reloads?

Nginx typically runs one **master process** and multiple **worker processes**. Upon receiving a reload signal (usually `HUP`), the master roughly executes:

1. Reads and validates the new configuration; attempts to open required resources such as logs and listening sockets.
2. If applying the new configuration is feasible, spawns workers using the new configuration.
3. Instructs old workers to stop accepting new connections and finish serving existing connections before exiting gracefully.
4. If the master cannot apply the new configuration, it normally continues serving with the old configuration.

Consequently, **reload is generally less disruptive than restart**, though it does not guarantee infinite connection survival: long-lived WebSocket/gRPC connections, worker shutdown timeouts, listener port/socket changes, TLS changes, and load-balancer behavior still require testing.

A failed `nginx -t` does not mean running Nginx has stopped serving traffic. Conversely, a reload command succeeding **does not prove** new routes or backends work properly. Separate technical config validation from behavioral verification.

### 2.2. How Can You Inspect Current Configuration?

Commands:

```bash
sudo nginx -t
sudo nginx -T
nginx -V
```

`nginx -V` shows version and build arguments such as default config path. `nginx -T` reads **files currently on disk when the command executes** and prints config with expanded includes. If someone previously edited files without reloading, `nginx -T` output may **differ** from what active workers are using. Thus, a freshly captured file copy is not automatically "known good"; trust requires tying it to a tested release confirmed to be running cleanly.

## 3. Identifying Backup Scope Before Editing

Nginx configurations can span multiple files:

```text
/etc/nginx/
├── nginx.conf
├── conf.d/
│   ├── api.conf
│   └── static.conf
├── sites-available/
│   └── api.example.test
├── sites-enabled/
│   └── api.example.test -> ../sites-available/api.example.test
└── snippets/
    └── proxy-common.conf
```

This is just **one layout**. Some distributions omit `sites-available` or `sites-enabled`; some use only `conf.d`.

Example:

```nginx
# In http context of nginx.conf
include /etc/nginx/conf.d/*.conf;
include /etc/nginx/sites-enabled/*;
```

An edit in `api.conf` may also depend on other `include` snippets. If you back up only `nginx.conf`, a rollback **will not restore** modified routes, upstreams, rate limits, or virtual hosts.

Beyond `/etc/nginx`, identify external dependencies:

- **TLS certificates and private keys:** may live in `/etc/letsencrypt`, secret stores, mounted volumes, or custom paths. Backups must handle them securely; never place private keys in Git or unencrypted public copies.
- **HTTP Basic Auth password files, maps, GeoIP databases, files referenced by directives:** often live outside the main config tree.
- **Dynamic modules** and Nginx version: if config uses a module absent from an older binary during recovery, restoration still fails.
- **Downstream infrastructure:** DNS, firewalls, upstream IPs/ports, Kubernetes Services, backends, and off-host certificates can all change independently.
- **Symbolic links (symlinks):** understand where they point; copying a symlink alone does not copy targets outside the archived directory.

A backup aims to hold **enough artifacts to restore behavior**, while recognizing external dependencies that require separate restoration procedures.

### 3.1. Recording Version and Change Ownership

Before each rollout, record:

| Field | Example value |
| --- | --- |
| Change name | `nginx-api-timeout-20261206` |
| Purpose | Increase `proxy_read_timeout` for reporting API |
| Affected hosts/instances | `edge-01`, `edge-02` |
| Currently serving version | Verified Git commit or release ID |
| Target deployment version | New commit or release ID |
| Related files | `conf.d/api.conf`, `snippets/proxy-common.conf` |
| Verification steps | `nginx -t`, health endpoint, live API, error log |
| Rollback trigger | Elevated 5xx, timeouts, routing errors, TLS/mTLS failure |
| Owner | Assigned operational role |

This log separates errors introduced by Nginx changes from pre-existing backend issues.

## 4. Backing Up Configuration Before Editing

### 4.1. Fast Approach: Snapshot the Entire `/etc/nginx` Tree

Linux example using GNU `tar`:

```bash
# Create storage accessible only by root.
sudo install -d -m 0700 /var/backups/nginx

# Name snapshot with UTC timestamp.
backup_file="/var/backups/nginx/nginx-$(date -u +%Y%m%dT%H%M%SZ).tar.gz"

# Preserve file tree, ownership, and symlinks under /etc/nginx.
sudo tar -czpf "$backup_file" -C /etc nginx

# Verify archive readability.
sudo tar -tzf "$backup_file" >/dev/null
```

This archives the **`/etc/nginx` tree**, including symlinks inside it; it does not follow symlinks pointing outside and does not automatically back up TLS files, secrets, or modules stored elsewhere.

Because config files occasionally contain secrets, store backups in restricted directories, apply organizational retention/deletion policies, and **never upload archives publicly**. If files sit outside `/etc/nginx`, back them up via proper secrets/volume management procedures.

`tar -tzf` verifies the archive is structurally readable and extractable; it **does not** prove the backup contains every dependency or can restore the system on its own.

### 4.2. Why Also Keep Versions in Git?

Git works well for tracking **non-secret text configurations**:

- Review diffs before rollout: added `upstream`, changed `server_name`, edited `location`, rewrites, or timeouts.
- Link changes to commits/reviews; revert to a prior commit to produce a new release.
- Know precisely which version was tested and deployed to each instance.

Git **does not replace operational backups**: TLS secrets do not belong in Git; files may be template-generated; production hosts carry symlinks, modules, and out-of-repo dependencies. A solid pattern uses **Git as the canonical config source**, automation to render real files, and snapshots for immediate recovery.

### 4.3. Avoid Labeling "Known Good" Too Early

If files on disk were previously altered without reloading, a newly captured snapshot may hold configuration that **has never successfully run**. In that case:

1. Identify the last release/commit actually applied to the running system.
2. Compare it against files currently on disk.
3. Label the fresh snapshot **pre-change disk backup**; label the tested and running release **known-good release**.

Rollback should favor the **known-good release** and verified dependencies rather than blindly picking the newest archive timestamp.

## 5. Step-by-Step Safe Rollout Workflow

```mermaid
flowchart TD
    A["Identify running version and change scope"] --> B["Save snapshot + release ID"]
    B --> C["Edit or deploy new version"]
    C --> D["Validate with nginx -t"]
    D -->|Fail| E["Do not reload; fix or restore files"]
    E --> D
    D -->|Pass| F["Trigger reload"]
    F --> G["Check master/workers, logs, health, and live traffic"]
    G -->|Stable| H["Record successful deployment version"]
    G -->|Error| I["Restore known-good config and dependencies"]
    I --> J["nginx -t + reload + re-verify"]
```

This workflow enforces **three verification gates**: before reload, after reload, and under live traffic.

### Step 1. Record Pre-Change State

```bash
# Confirm Nginx is running.
sudo systemctl status nginx --no-pager

# Inspect active workers.
ps -eo pid,ppid,cmd | grep '[n]ginx:'

# Identify which files on disk the config references.
sudo nginx -T
```

At this stage, **do not assume everything printed by `nginx -T` is actively serving** if un-reloaded edits occurred earlier. In containers without systemd, inspect processes and logs via container tooling.

### Step 2. Back Up Before Touching Files

Create a snapshot as in Section 4, recording the archive filename and release/commit in the rollout log. Across multiple instances, confirm each instance has a matching backup/release.

### Step 3. Apply a Narrowly Scoped Edit

Example `server` proxying an API:

```nginx
server {
    listen 8080;
    server_name api.example.test;

    location /api/ {
        proxy_pass http://127.0.0.1:9000;
        proxy_connect_timeout 3s;
        proxy_read_timeout 30s;
    }
}
```

A new requirement notes that a reporting backend takes longer and needs `proxy_read_timeout` raised from `30s` to `60s`. Desired diff:

```diff
 location /api/ {
     proxy_pass http://127.0.0.1:9000;
     proxy_connect_timeout 3s;
-    proxy_read_timeout 30s;
+    proxy_read_timeout 60s;
 }
```

Scope changes strictly to the requirement; simultaneously editing TLS, hosts, rewrites, retries, and timeouts makes root-cause analysis hard during incidents.

`proxy_read_timeout` bounds **intervals between consecutive reads from upstream**, not the total time budget for a request. Raising timeouts must be coordinated with upstream load balancers, gateways, service meshes, clients, and backends. If an API executes long-running jobs, consider asynchronous tasks instead of raising timeouts across every tier.

### Step 4. Validate Before Applying

```bash
sudo nginx -t
```

If specifying the main file explicitly:

```bash
sudo nginx -t -c /etc/nginx/nginx.conf
```

Success output typically includes:

```text
nginx: the configuration file /etc/nginx/nginx.conf syntax is ok
nginx: configuration file /etc/nginx/nginx.conf test is successful
```

If the command exits non-zero or prints errors, **do not reload**. Fix the errors or revert file changes until validation passes.

Errors `nginx -t` can catch:

- Missing `;`, mismatched `{ }`, invalid arguments, misplaced context directives.
- Nonexistent directives/modules or dynamic modules failing to load.
- Certain path errors, certificate/key errors, or resources opened during config load.
- Certain configuration conflicts reported during Nginx initialization.

Issues `nginx -t` **does not guarantee catching**:

- `proxy_pass` pointing to a valid host where the backend port is closed.
- Routing logic bugs: `/api/users` accidentally rewritten to `/users`.
- TLS certificate domain mismatch, untrusted CA, or upcoming expiration.
- Broken auth/authz, rate limit, CORS, or private-data caching policies.
- Timeouts or gRPC/WebSocket failures across multiple hops.
- Dropped connections if an old worker exits during graceful shutdown.

### Step 5. Reload and Monitor

On standard Nginx hosts:

```bash
sudo nginx -s reload
```

Or when managed by systemd:

```bash
sudo systemctl reload nginx
```

Pick **one** operational command consistent with your environment. `nginx -s reload` signals the master via PID config and runtime environment; `systemctl reload nginx` runs the unit file's reload hook. Know what the unit actually executes, especially in customized setups.

Then observe:

```bash
sudo systemctl status nginx --no-pager
sudo journalctl -u nginx -n 100 --no-pager
sudo tail -n 100 /var/log/nginx/error.log
ps -eo pid,ppid,cmd | grep '[n]ginx:'
```

"Reload command submitted" is not proof that new workers are serving cleanly. Watch logs and run smoke requests before marking the rollout complete.

### Step 6. Smoke Test and Observe Post-Reload

Test the exact virtual host and route. With the port `8080` HTTP example:

```bash
# Use Host header to test the target virtual host locally.
curl -i -H 'Host: api.example.test' \
  http://127.0.0.1:8080/api/health
```

Verify at minimum:

1. **Edge:** ports, TLS (if used), virtual host, status codes, headers, and routes.
2. **Backend:** requests actually reach the app with expected URI and Host, returning valid content.
3. **Special behavior:** WebSocket upgrades, gRPC, caching, rate limiting, and auth if touched by the change.
4. **Observability:** 4xx/5xx rates, latency, timeouts, upstream connect/read errors, connection counts, and resource usage.
5. **Real path:** behind a CDN/LB or proxy chain, also test from the external path to avoid missing upstream-tier issues.

For HTTPS, use `curl --resolve` to test hostname, SNI, and target IP while preserving certificate validation:

```bash
curl -i \
  --resolve api.example.test:443:127.0.0.1 \
  https://api.example.test/api/health
```

This HTTPS command applies only when the virtual host listens on `443 ssl` with a valid certificate for `api.example.test`. Use `--resolve` to pin the test IP; never use `-k` as a "fix" for certificate errors in real operations.

If errors appear after reload, first distinguish **Nginx failing to load config**, **upstream connection failures**, or **behavioral regressions from the new config**. The latter two can occur even when both `nginx -t` and reload succeeded.

## 6. Rollback: Restoring a Known-Good Config and Reloading

Rollback means **restoring all relevant configuration to a verified version**, not merely running `nginx -s reload` a second time. Reloading re-reads files on disk; if those files still hold the broken config, reload attempts to apply the mistake again.

### 6.1. Case 1: Files Edited, Reload Not Yet Run

If `nginx -t` fails and you have not reloaded:

- Old workers are normally still serving with the previously loaded config.
- Restore the files from Git or snapshot.
- Re-run `nginx -t` to confirm on-disk config is valid.
- **Do not restart the service** just to fix a syntax error in un-applied files.

Still check external file changes like certificates/secrets so running workers do not mask an issue that breaks the next reload.

### 6.2. Case 2: Reload Succeeded, Yet the API Breaks

Suppose the new `proxy_read_timeout` is unsuitable or a new route altered URIs. Restore the prior configuration, test, and reload so the master spawns workers with the known-good config.

Example **for Linux systems using GNU tar and rsync**; pick the verified archive created in Section 4, run with admin privileges, and confirm no concurrent edits are occurring:

```bash
# Replace filename with the verified known-good archive.
backup_file="/var/backups/nginx/nginx-20261206T060000Z.tar.gz"

# Extract into a restricted staging directory without overwriting directly.
restore_dir="/var/backups/nginx/restore-$(date -u +%Y%m%dT%H%M%SZ)"
sudo install -d -m 0700 "$restore_dir"
sudo tar -xzpf "$backup_file" -C "$restore_dir"

# Preview changes before restoring the exact /etc/nginx tree.
sudo rsync -ani --delete "$restore_dir/nginx/" /etc/nginx/

# ONLY AFTER inspecting the file list, apply the chosen backup.
sudo rsync -a --delete "$restore_dir/nginx/" /etc/nginx/

# Validate restored configuration before reloading.
sudo nginx -t

# Reload only when the check above succeeds.
sudo nginx -s reload
```

**Limits and safety conditions of this example:**

- `rsync --delete` removes files in `/etc/nginx` absent from the snapshot. While restoring an exact state, it can delete someone else's newer legitimate changes; use it only when you own the scope and have reviewed `--dry-run`. Release management or Git-based rollbacks may be preferable to manual copying.
- If certificates, secrets, or include files sit **outside** `/etc/nginx`, restore them via their own procedures. Never blindly restore old private keys or overwrite auto-renewed certificates.
- If `nginx -t` fails after applying a rollback, **do not reload**; resolve missing dependencies until valid. Never assume an old archive is guaranteed to run on the current Nginx version/modules.
- `sudo nginx -s reload` works for standard services; in systemd environments with custom reload hooks, use the team's standardized reload command.
- If configs are generated by Kubernetes/operators/automation, **roll back the declarative source or release**; manual local edits may be overwritten immediately by the controller.

### 6.3. Post-Rollback Verification

Same as deployment verification:

```bash
sudo nginx -t
sudo tail -n 100 /var/log/nginx/error.log
curl -i -H 'Host: api.example.test' \
  http://127.0.0.1:8080/api/health
```

Confirm routes, backends, response codes, error rates, and latency returned to acceptable levels. Mark the incident/rollout as rolled back and document the root cause to fix cleanly in a future release.

### 6.4. What If Nginx Rejects the New Reload?

When the master rejects a new config, Nginx **normally keeps serving the old config**. However, broken files may still sit on disk. Therefore:

1. Check master logs to verify the reload was rejected rather than assuming.
2. Restore files on disk or fix the error.
3. Run `nginx -t` and reload once valid.
4. Test live requests.

If concurrent changes happened elsewhere, "blindly rolling back everything" can wipe another valid rollout. Always match release IDs and change scope.

## 7. Retaining Rollback-Ready Configurations Long Term

Ad-hoc snapshots are only the first step. A safe release process typically organizes:

```text
repository/
├── nginx/
│   ├── nginx.conf
│   ├── conf.d/
│   │   └── api.conf
│   └── snippets/
│       └── proxy-common.conf
└── deployment/
    └── metadata/        # release ID, changes, validation results
```

When using directory-based releases:

```text
/opt/nginx-config/
├── releases/
│   ├── release-101/
│   └── release-102/
└── current -> releases/release-102
```

Deployments can run from `current` or copy the release into `/etc/nginx`. **Switching a symlink does not automatically reload Nginx**; `include`s and referenced file paths must also stay accurate. To switch symlinks safely, deployment tooling must coordinate target switching, validation, reloading, version confirmation, and rollback; never flip `current` by hand and assume traffic updated automatically.

Reasonable retention practices:

- Keep **at least one known-good release** and the most recently deployed one; keep deeper history based on risk.
- Record release ID, checksum/manifest, operator/pipeline, timestamp, test results, and snapshot path.
- Back up secrets separately with strict permissions and encryption.
- Practice **test restores** in staging; an archive never tested for recovery does not prove rollback readiness.
- Set retention periods and secure deletion to avoid accumulating copies containing sensitive data.

Never commit TLS private keys to Git. If config files hold inline tokens/passwords or sensitive URLs, sanitize diffs/logs before sharing.

## 8. Multiple Instances: Rolling Out Gradually to Limit Blast Radius

A reverse-proxy tier may run `edge-01` and `edge-02` behind a load balancer. Updating both simultaneously means a single `location` bug breaks 100% of traffic. **Rolling** or **canary** rollouts limit impact:

```mermaid
flowchart LR
    LB["Load balancer"] --> A["edge-01: new version"]
    LB --> B["edge-02: old version"]
    A --> BA["API backends"]
    B --> BA
```

Suggested sequence:

1. Ensure all instances share a baseline known-good version and equivalent test suites.
2. Drain or reduce traffic on one instance if your load balancer/workflow supports it; snapshot and deploy to that instance.
3. Run `nginx -t`, reload, smoke-test the instance directly, and observe a slice of live traffic.
4. Once criteria pass, roll out to the next instance.
5. On errors, halt rollout and roll back the modified instance while remaining instances keep serving the known-good version.

For long-lived TCP, WebSocket, or gRPC connections, account for load-balancer connection draining and worker graceful shutdown timers. Draining new traffic does not immediately close existing connections.

When configuration is distributed by automation, verify every instance lands on the exact same release; avoid "same filename, different contents" drift. Kubernetes Ingress Controllers, API Gateways, and Service Meshes may generate or manage Nginx config dynamically; in those systems, **roll back via the controller's declarative source**.

## 9. Key Warnings by Change Category

### 9.1. TLS/HTTPS and Certificates

Changing `ssl_certificate` or `ssl_certificate_key` requires verifying key/cert pairing, read permissions, domains, trust chain, and expiration. `nginx -t` catches certain file/cert errors but does not replace client TLS verification. After reload:

```bash
curl -I --resolve api.example.test:443:127.0.0.1 \
  https://api.example.test/
```

With automated certificate renewal, coordinate with the renewal tool; config rollback should not blindly restore an expired certificate.

### 9.2. Reverse Proxy and Rewrites

Adding or removing a trailing `/` on `proxy_pass` alters the URI received by the backend. Example:

```nginx
location /api/ {
    # Backend receives /api/orders:
    proxy_pass http://127.0.0.1:9000;
}
```

If changed to `proxy_pass http://127.0.0.1:9000/;`, in standard prefix `location`s Nginx replaces `/api/` with `/`, sending `/orders` to the backend. `nginx -t` still passes despite broken routing. Always verify live endpoints.

### 9.3. WebSocket and gRPC

WebSocket typically needs `Upgrade`/`Connection` headers, proper HTTP/1.1 support, and timeouts that do not drop idle valid sockets. gRPC requires compatible protocol config (`grpc_pass`, HTTP/2, or system-appropriate protocol settings). Testing only with `curl /health` will not cover long-lived WebSocket/gRPC streams.

### 9.4. Caching, Rate Limiting, and Security

Changes to `proxy_cache`, `proxy_cache_key`, `limit_req`, `allow`/`deny`, or authentication policies can be syntactically valid yet leak personal data, lock out valid users, or rate-limit the wrong IPs. When rolling back, cached objects, limiter counters, and external state stores **do not automatically revert to their prior state**. Evaluate cached responses and already-processed requests separately.

### 9.5. Logging and Observability

Modifying `access_log`, `error_log`, or `log_format` can drop critical diagnostic fields like upstream status or request ID. During rollouts, watch 502/503/504 rates, `$upstream_response_time`, `$request_time`, upstream address, and connection errors. Never casually enable full logging of cookies, authorization tokens, or sensitive bodies for debugging.

## 10. Incident Scenarios and Responses

| Post-change symptom | Possible explanation | First action |
| --- | --- | --- |
| `nginx -t` reports missing `;` or `}` | Syntax error | Fix file and re-test; do not reload |
| `nginx -t` reports `directive is not allowed here` | Wrong context | Move into appropriate `http`/`server`/`location` |
| `nginx -t` passes, reload fails | Master cannot open resources/sockets at reload; wrong PID or environment | Check error/master log, verify command targets right instance |
| Reload succeeds, all `/api/` returns 404 | Wrong host/path/rewrite/backend route | Trace routing hop by hop; roll back if user-impacting |
| 502 or 504 spikes | Upstream down, wrong port/protocol, timeout, backend TLS error | Inspect upstream logs, health, timeouts; roll back per threshold |
| HTTPS fails after cert swap | Wrong chain/SNI/cert-key pair, permissions/path, hostname | Test TLS with real hostname, restore appropriate config |
| Errors only on one edge host | Instances on different releases or differing external dependencies | Pull faulty host from LB, diff releases/snapshots |
| Errors persist after rollback | External dependency not restored; cache/state/backend changed | Audit all dependencies and live runtime behavior |
| Old workers linger long after reload | Serving long-lived connections or custom graceful shutdown settings | Check active connections, `worker_shutdown_timeout` (if used), and logs |

**Do not confuse three failure modes:**

- **Unparseable config:** normally blocked before reload by `nginx -t`.
- **Failed config load:** inspect master logs and environment/permissions/sockets.
- **Loaded config with wrong behavior:** caught by smoke tests, telemetry, and functional tests; requires a real rollback when impacting users.

## 11. Hands-On Lab Exercise

The exercise below walks through a full edit–verify–rollback cycle. Use a **lab host/container** where you have config permissions; never experiment directly on production without a deployment workflow.

### Preparation

Create a test virtual host in the HTTP context supported by your Nginx installation (for example, a file in `conf.d` if `nginx.conf` includes that directory):

```nginx
server {
    listen 8080;
    server_name localhost;

    location = /health {
        default_type text/plain;
        return 200 "version=1\n";
    }
}
```

Verify:

```bash
sudo nginx -t
sudo nginx -s reload
curl -i http://127.0.0.1:8080/health
```

Expected output: HTTP 200 with body `version=1`.

### Exercise A: Create a Backup

1. Create a snapshot archive per Section 4 and note its filename.
2. Verify readability with `tar -tzf`.
3. Note any `include` files, symlinks, and TLS/secret paths outside the snapshot (if any).

**Question:** Why might backing up only `nginx.conf` be insufficient for a rollback?

**Answer:** `nginx.conf` commonly includes other virtual host, upstream, and snippet files. If those changed, restoring only the main file leaves the new configuration active.

### Exercise B: Apply a Valid Change

Replace `return 200 "version=1\n";` with `return 200 "version=2\n";`, then run:

```bash
sudo nginx -t
sudo nginx -s reload
curl -i http://127.0.0.1:8080/health
```

Expected output: HTTP 200 with body `version=2`. You now have an example of **valid config, successful reload, and changed live behavior**.

### Exercise C: Introduce a Syntax Error Before Reload

In the lab, temporarily remove the trailing `;` on `return`, then run:

```bash
sudo nginx -t
```

Expected result: validation fails. **Do not reload while broken**. Restore the `;` and run `nginx -t` to confirm it is fixed.

**Question:** If a user still receives `version=2` while the file on disk has a syntax error, is that a contradiction?

**Answer:** No. Active workers can still be serving the last successfully loaded configuration. On-disk contents and running configuration can diverge.

### Exercise D: Roll Back the Change

After fixing the syntax error from Exercise C, restore the file from the snapshot created in Exercise A (or redeploy the verified release), then run:

```bash
sudo nginx -t
sudo nginx -s reload
curl -i http://127.0.0.1:8080/health
```

If the snapshot came from the right point in time, output returns to `version=1`. Record the snapshot, commands, check results, and response as **rollback evidence**.

### Exercise E: Self-Check Questions

1. How does reload differ from restart regarding workers and active connections?
2. Can a snapshot be labeled "known good" merely because `tar` created it cleanly?
3. Why are smoke tests needed after `nginx -t` and reload?
4. An Nginx config is generated by an Ingress Controller; at which layer should rollback happen?
5. If rolling back config files still returns stale data due to caching, is the rollback a total failure? Which component needs checking?

**Suggested answers:** (1) reload replaces workers gracefully while old workers finish existing connections, whereas restart stops/starts the service; (2) no, confirm a version that actually ran cleanly along with external dependencies; (3) the parser cannot verify backends, routing semantics, TLS trust, or real traffic; (4) the declarative source/controller or matching release pipeline; (5) separate restored config from cached/persisted state stored separately.

## 12. Deployment and Rollback Checklist

Before changing configuration:

- [ ] Verify exact instance, config path, `include` map, and currently serving release.
- [ ] Back up the chosen version, keeping safe permissions for certificates and secrets.
- [ ] Have a concrete diff/change, baseline check results, and rollback criteria.
- [ ] Identify dependencies outside the configuration directory.

Before reloading:

- [ ] Run `nginx -t` successfully in the target deployment environment.
- [ ] Verify related paths, parameters, and modules.
- [ ] Across multiple instances, roll out via canary/rolling stages per traffic strategy.

After reloading:

- [ ] Inspect master/worker logs and confirm the service is accepting requests.
- [ ] Test virtual hosts, host/path routing, upstreams, and affected features.
- [ ] Monitor 4xx/5xx rates, timeouts, and latency over an appropriate observation window.
- [ ] Record successful deployment release or trigger rollback criteria.

When rolling back:

- [ ] Select the **known-good release/snapshot** matching scope and point in time.
- [ ] Preview file changes first, especially commands using `--delete`.
- [ ] Restore required files/dependencies, run `nginx -t`, and only then reload.
- [ ] Re-run smoke tests, confirm recovery, and update the incident log.

---

### Remember

**Reloading Nginx applies configuration; it is neither versioning nor rollback.** A safe workflow preserves a known-good configuration, tracks every changed file and dependency, uses `nginx -t` as a pre-reload gate, and verifies live requests and logs afterward. When behavioral issues appear, **restore the right files/release, validate, and reload**, while verifying actual backend outcomes. Doing so keeps virtual hosts, reverse proxies, upstreams, TLS, and other Nginx features controllable, traceable, and recoverable.
