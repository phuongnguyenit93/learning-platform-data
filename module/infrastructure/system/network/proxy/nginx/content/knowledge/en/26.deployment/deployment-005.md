# Versioned Configuration Releases and Change Audit Trails

Nginx configuration is part of a live running system: a minor change to `server_name`, `location`, `proxy_pass`, TLS, or caching can affect multiple websites and backends. Editing files directly on servers without versioning makes it difficult for operations teams to determine which configuration caused an error, who changed it, how it was approved, and which version to revert to when a release fails.

The controllable approach is managing configuration as source code: store it in Git, review diffs, package an immutable release, validate with the exact target Nginx binary, deploy under control, and keep evidence of each release. When errors happen, operations teams can correlate requests and logs to a specific release ID and restore a known-good version.

This lesson walks through configuration versioning, repository layout, release metadata, pre-release checks, atomic config switching, graceful reloads, post-deployment verification, and traceable rollbacks.

## 1. Why Version Nginx Configuration?

An Nginx configuration can contain many tightly coupled parts:

- Virtual hosts and served hostnames.
- `location` rules, rewrites, and file paths.
- Upstreams, load balancing, timeouts, and retries.
- TLS certificates, protocols, and security headers.
- Proxy caching, WebSocket, gRPC, and TCP/UDP streams.
- Access control, rate limiting, and protective policies.
- Access logs, error logs, and monitoring endpoints.
- Include paths, modules, and dependent files.

A change in a single include file can affect multiple server blocks. Thus, saving only a standalone copy of `nginx.conf` cannot reproduce the live configuration. You need to version the entire file set belonging to a release, document external dependencies, and know exactly which version is active on each environment.

Versioning helps answer key questions:

| Operational Question | Evidence to Retain |
|---|---|
| Where did the current config come from? | Git commit, release tag, or artifact digest |
| Which changes were introduced? | Diff, commit message, and change record |
| Who authored and who approved it? | Author, reviewer, and approval details |
| Which Nginx version validated it? | Nginx version, build flags, and `nginx -t` results |
| Which version is running in staging/production? | Environment, release ID, deploy run ID, and timestamp |
| Can we revert to the previous version? | Previous release ID and retained artifact |
| What proves the release succeeded? | Smoke tests, metrics, logs, and rollout outcomes |

Without these records, investigations often fall back on shell history, operator memory, or untracked backup files.

## 2. Managing Configuration as Source Code

### 2.1. Store Configuration in Git

A configuration repository can be structured like this:

~~~text
nginx-config/
├── nginx.conf
├── mime.types
├── conf.d/
│   ├── upstreams.conf
│   ├── logging.conf
│   └── monitoring.conf
├── sites/
│   ├── app.example.com.conf
│   └── files.example.com.conf
├── snippets/
│   ├── tls-params.conf
│   ├── proxy-headers.conf
│   └── security-headers.conf
├── environments/
│   ├── staging/
│   └── production/
├── tests/
│   └── smoke-checks.md
└── README.md
~~~

This is an illustrative layout; real repositories may vary depending on include conventions. What matters is identifying which files belong to a release and ensuring all included files reside inside the versioned artifact or are explicitly documented as external dependencies.

For example, `nginx.conf` can include files within the release:

~~~nginx
worker_processes auto;

events {
    worker_connections 2048;
}

http {
    include       mime.types;
    default_type  application/octet-stream;

    include conf.d/*.conf;
    include sites/*.conf;
}
~~~

Relative paths resolve against Nginx's prefix. When testing a release inside a dedicated directory, specify the right prefix so includes are read from that release directory. The example above includes `mime.types`, so that file must also be present in the artifact or declared as an external dependency. If configuration uses absolute paths, record and verify external files such as certificates, secrets, log paths, or sockets.

Never create a new config file in production and forget to bring it back to the repository. When an emergency hotfix occurs, capture the diff, commit it to Git right after stabilization, and clearly identify which commit reflects the live state.

### 2.2. One Logical Change Should Be One Clear Commit

Each commit should describe one reviewable intent, such as:

~~~text
nginx: route /api/v2 to api backend pool
nginx: enable TLS policy for public virtual host
nginx: reduce cache TTL for mutable catalog responses
nginx: add request ID to upstream headers
~~~

Commit messages should indicate:

- Which issue or requirement motivated the change.
- Which Nginx component is affected.
- Ticket/change request ID if your organization uses change management.
- Key deployment risks or prerequisites if needed.

Avoid bundling unrelated changes into a massive commit. Small commits make impact analysis faster during reviews and rollbacks.

Basic Git commands:

~~~bash
git status --short
git diff --check
git diff -- conf.d/ sites/ snippets/
git log --oneline --decorate -10
git rev-parse HEAD
~~~

`git diff --check` detects certain whitespace errors; it does not check Nginx syntax. Always run `nginx -t` with the appropriate binary and environment.

### 2.3. Review Before Merging

A review workflow might follow:

1. The author creates a branch and commits config changes.
2. A pull request shows diffs across all affected files.
3. Reviewers inspect virtual hosts, location matching, upstreams, TLS, caching, access controls, and relevant logs.
4. The pipeline checks formatting, include paths, secret scanning, and Nginx syntax.
5. An authorized approver confirms scope, timing, and rollback plan.
6. The commit merges into the release branch per repository policy.

Reviews must cover both modified files and related includes. A single `proxy_pass` line can change the URI path sent to a backend; a cache key change can alter shared responses; an `allow`/`deny` tweak can lock out legitimate users.

Never put private keys, passwords, bearer tokens, or credentials into Git. Use a secret manager, mounted secret files, or a controlled provisioning mechanism. Repositories should keep only path references and necessary non-sensitive metadata.

## 3. Distinguishing Config Version, Nginx Version, and Release ID

Three concepts are frequently conflated:

| Concept | Example | Meaning |
|---|---|---|
| Nginx binary version | `nginx/1.x.y` | Running Nginx executable version |
| Configuration version | Git commit SHA or tag | Versioned configuration content |
| Deployment release ID | `nginx-config-2026.12.06.1` | A specific config deployment to an environment |

Nginx can keep the same binary across many configuration releases. Conversely, a binary upgrade may require verifying compatibility with directives and modules in the configuration.

Do not use the Nginx version number alone to identify configuration. Two machines running the exact same binary version can still have completely different virtual hosts, upstreams, and security policies.

### 3.1. Verify Directive and Module Compatibility

Some directives exist only in specific versions or require separately compiled modules. Before releasing:

- Record `nginx -v` and `nginx -V` output.
- Confirm required static or dynamic modules are present.
- Check whether new directives are supported by the target environment's Nginx version.
- Check that dynamic modules match the running binary.
- Check whether Plus-only features are restricted to NGINX Plus.
- Do not assume config valid on staging loads on production if versions or build flags differ.

If staging and production run different versions, the pipeline must validate against each environment's exact binary or maintain a verified compatibility matrix.

### 3.2. Tie Releases to Immutable Artifacts

A release should point to a specific commit or artifact. For example:

~~~text
release_id: nginx-config-2026.12.06.1
git_commit: 8a41c2d...
artifact_sha256: 9f7b...
nginx_version: nginx/1.x.y
environment: staging
~~~

These values are examples. Once an artifact is released, never edit its contents while reusing the same release ID. If changes are needed, create a new commit or artifact with a new ID.

You can use Git tags to mark releases:

~~~bash
git tag -a nginx-config-2026.12.06.1 \
  -m "Nginx configuration release 2026-12-06.1"

git show --stat nginx-config-2026.12.06.1
~~~

Organizations requiring identity verification can use signed commits or signed tags. Signing does not replace code review or validation, yet helps verify release provenance per organizational key policy.

## 4. Creating Change Records and Audit Trails

Git history records content changes, yet commits alone do not fully describe a deployment to an environment. Store a change record or deployment manifest linking commits to rollouts.

### 4.1. Essential Fields

| Field | Purpose |
|---|---|
| `release_id` | Unique identifier for the release |
| `environment` | Target environment receiving the config |
| `git_commit` | Commit containing released content |
| `artifact_digest` | Hash verifying artifact integrity |
| `nginx_version` | Binary version used for testing and running |
| `build_flags` | Relevant module/build options |
| `change_id` | Ticket or change request ID |
| `author` | Person who prepared the change |
| `reviewer` / `approved_by` | Reviewer or approver |
| `created_at` | Release creation timestamp |
| `deployed_at` | Rollout start or completion timestamp |
| `previous_release` | Previous release for rollback |
| `validation_result` | Config test and smoke test outcomes |
| `deployment_run_id` | Pipeline or deployment job ID |
| `result` | Succeeded, failed, rolled back, or partial |

Example manifest:

~~~yaml
release_id: nginx-config-2026.12.06.1
environment: staging
git_commit: 8a41c2d
artifact_sha256: 9f7b-example-digest
nginx:
  version: nginx/1.x.y
  build_profile: nginx-oss-with-http_ssl_module
change:
  id: CHG-2048
  summary: Route the v2 API to the new upstream pool
  author: dev-team
  reviewer: platform-ops
created_at: "2026-12-06T09:00:00Z"
deployment:
  run_id: deploy-8472
  previous_release: nginx-config-2026.12.01.2
  validation: passed
  smoke_test: passed
  result: succeeded
~~~

This manifest illustrates an internal schema, not a required Nginx file. Use your organization's standardized format and storage system. Never put secrets or private keys inside change records.

### 4.2. Retaining Validation Evidence

A release should preserve evidence of:

- Git commit and reviewed diff.
- Hash of the deployed artifact.
- Nginx version and build flags.
- `nginx -t` results.
- Smoke test results per hostname and endpoint.
- TLS verification results if TLS changed.
- Metrics and error logs during the post-rollout observation window.
- Approver, executor, and timestamps.
- Previous release and rollback results if triggered.

If validation logs contain full configurations, certificates, or sensitive details, restrict read permissions and store only redacted versions. `nginx -T` prints the entire loaded config; never attach unreviewed output to public tickets or pipeline logs.

### 4.3. Protecting Audit Trail Integrity

An audit trail must answer who did what and when. Reliability improves with:

- Protected branches and mandatory reviews.
- Separation of merge and deploy permissions where appropriate.
- Signed commits/tags per policy.
- Pipeline logs that deployers cannot alter retroactively.
- Artifact registries with versioning and digests.
- Storing deployment manifests in systems with retention and access auditing.
- Clock synchronization across Git hosts, CI/CD, Nginx hosts, and log systems.

Do not rely solely on shell history or manually named backup files. They fail to guarantee provenance, review, or linkage to the running release.

## 5. Preparing Release Artifacts

### 5.1. Package All Configuration Dependencies

A configuration artifact needs to include:

- Main `nginx.conf`.
- Included files.
- Shared snippets.
- Virtual host and upstream configs.
- Map, MIME, or supplementary config files if part of the release.
- Manifest containing release ID and commit SHA.

Dependencies outside the artifact must be explicitly declared, such as:

- Certificates and private keys provisioned from a secret manager.
- DNS records and backend addresses managed by infrastructure.
- Dynamic modules installed from pinned packages.
- Cache, log, PID, and runtime socket directories.
- Configuration files managed by other agents or platforms.

An artifact is not self-reproducible if it references external files that changed without corresponding versioning or records.

### 5.2. Separate Configuration by Environment

Staging and production typically differ in hostnames, upstream addresses, certificate paths, or resource limits. Explicit per-environment overlays work well, provided config assembly is controlled.

Key principles:

- Never edit files manually on servers after building the artifact.
- Environment values must come from versioned overlays or templates.
- Every rendered value must trace back to a commit and deployment inputs.
- Never place plaintext secrets in templates or manifests.
- Validate the final rendered artifact, not just the initial template.

If the same artifact is promoted from staging to production, environment values must be passed via a controlled, logged mechanism. If each environment builds a separate artifact, each needs its own digest and release ID.

### 5.3. Never Modify Artifacts After Testing

The right sequence is:

1. Build the artifact from a reviewed commit.
2. Compute and store its hash digest.
3. Validate that exact artifact using the appropriate Nginx binary.
4. Release that exact validated artifact.
5. Verify the hash on the target machine before activating.

If a pipeline re-renders templates after validation, the final artifact may differ from what was tested. In that case, re-run validation on the final output.

## 6. Pre-Release Configuration Validation

### 6.1. Inspect Git State and Diff Content

Before invoking Nginx:

~~~bash
git status --short
git diff --check
git diff --stat
git diff
~~~

Inspect diffs for:

- Unintended changes to `server_name` or `listen`.
- Locations that might shadow other locations.
- `proxy_pass` altering URIs sent to backends.
- Changed upstream peers, DNS resolvers, timeouts, and retries.
- Changed cache keys or cache bypasses.
- Relaxed access controls, rate limits, and TLS policies.
- Log formats accidentally capturing tokens, cookies, or sensitive query strings.
- Missing includes or file paths inside the artifact.

Review the diff in its final state, after all templates and overlays are rendered.

### 6.2. Run nginx -t with the Exact Binary and Config

Basic validation command:

~~~bash
sudo nginx -t
~~~

This checks syntax and certain load conditions such as opening referenced files. It does not prove all backends are reachable, TLS handshakes succeed, or applications return expected responses.

When testing a release inside its own directory, specify the prefix and config file explicitly:

~~~bash
RELEASE_DIR="/etc/nginx/releases/nginx-config-2026.12.06.1"

sudo nginx -t -p "$RELEASE_DIR/" -c nginx.conf
~~~

This example assumes configuration uses include paths relative to the prefix and the artifact contains all required includes. If config uses absolute paths, external certificates, or modules, verify those dependencies in the exact environment. Use the same Nginx binary and build profile as the target machine.

Before running `systemctl reload`, verify the running service uses the exact same config path and prefix. Running `nginx -t` on a different file than the master process loads does not prove the release can be reloaded.

### 6.3. Inspect Effective Configuration

Print the full configuration after includes:

~~~bash
sudo nginx -T
~~~

This helps verify included files and directive ordering. Output may reveal internal hostnames, certificate paths, auth details, or sensitive values. Control access, extract only needed sections, and redact secrets before attaching to change records.

Do not substitute a passing `nginx -t` for logic review. Nginx can accept syntactically valid config that still routes requests to the wrong virtual host, location, or backend.

### 6.4. Functional Testing in Staging

Build smoke tests matching the change:

| Changed Component | Required Verification |
|---|---|
| Virtual host | Send requests with exact Host/SNI and verify server block |
| Location/rewrite | Verify URI, query, and method forwarding |
| Reverse proxy/upstream | Check status, headers, body, and selected backend |
| TLS | Verify certificate chain, hostname, protocol, and handshake |
| WebSocket | Confirm upgrade handshake and persistent connection |
| gRPC | Make a test RPC call and inspect gRPC trailer status |
| Cache | Verify initial MISS, subsequent HIT, and no cross-user leakage |
| Rate limit/access control | Verify both allowed and denied requests |
| Logging/monitoring | Confirm request IDs, access logs, and metrics still work |

Pick tests matching affected features. A single HTTP GET returning 200 is insufficient for WebSocket, gRPC, large uploads, or TLS policies.

## 7. Releasing via Release Directories and Symlink Switching

A standard Linux deployment approach keeps each configuration version in its own directory and points a `current` symlink to the active release.

Example host layout:

~~~text
/etc/nginx/
├── releases/
│   ├── nginx-config-2026.12.01.2/
│   │   ├── nginx.conf
│   │   ├── conf.d/
│   │   └── sites/
│   └── nginx-config-2026.12.06.1/
│       ├── nginx.conf
│       ├── conf.d/
│       └── sites/
└── current -> releases/nginx-config-2026.12.01.2
~~~

Nginx is configured to use prefix `/etc/nginx/current/` and `nginx.conf` inside it. Relative includes resolve from that active prefix. Verify that service launch flags align with this structure.

### 7.1. Validate the Release Before Switching

Suppose the new artifact was extracted to:

~~~bash
RELEASE_ID="nginx-config-2026.12.06.1"
RELEASE_DIR="/etc/nginx/releases/$RELEASE_ID"

sudo nginx -t -p "$RELEASE_DIR/" -c nginx.conf
~~~

Proceed only if validation passes. Also verify worker read permissions, certificate paths, dynamic modules, and external files.

Record the current release before switching:

~~~bash
readlink -f /etc/nginx/current
~~~

Log this value in the deployment manifest so you know the exact rollback target.

### 7.2. Atomic Symlink Switching

On Linux with GNU coreutils, create a new symlink and rename it to replace `current`:

~~~bash
RELEASE_ID="nginx-config-2026.12.06.1"
RELEASE_DIR="/etc/nginx/releases/$RELEASE_ID"

sudo ln -s "$RELEASE_DIR" /etc/nginx/current.next
sudo mv -Tf /etc/nginx/current.next /etc/nginx/current
~~~

Renaming within the same filesystem ensures readers of `current` always see a complete symlink target. Never overwrite config files piecemeal while Nginx or automation may be reading them.

`mv -T` is a GNU coreutils option; other operating systems may need an equivalent rename approach. Ensure the temporary link and target symlink reside on the same filesystem if relying on atomic rename.

After switching, re-verify the path:

~~~bash
readlink -f /etc/nginx/current
sudo nginx -t -p /etc/nginx/current/ -c nginx.conf
~~~

If your live setup launches with a different prefix or config path, use the exact service parameters instead of copying the example verbatim.

### 7.3. Graceful Reload

Once configuration is valid, reload Nginx:

~~~bash
sudo systemctl reload nginx
~~~

Or use Nginx's reload command if not using `systemd`:

~~~bash
sudo nginx -s reload
~~~

Reloading signals the master process to load the new config and start new workers. Old workers stop accepting new connections and finish in-flight connections before exiting. This minimizes disruption compared to a full service restart.

Reload does not replace post-release checks. If the new configuration causes functional errors, roll back even though reload succeeded.

## 8. Controlled Rollout and Post-Release Verification

### 8.1. Canary or Batched Deployment

With multiple Nginx instances, avoid updating all at once. You can:

1. Deploy one instance or a small group.
2. Verify health checks, live requests, and upstreams.
3. Monitor error rates, latency, connection counts, and cache statuses.
4. Advance to the next batch once metrics stabilize.
5. Abort the rollout if errors exceed thresholds.

Canaries limit blast radius. However, ensure traffic actually routes to the canary instance and observability distinguishes it from remaining instances.

### 8.2. Post-Reload Smoke Tests

Basic verification commands:

~~~bash
curl -sS -D - -o /dev/null \
  -H 'Host: app.example.com' \
  http://127.0.0.1/
~~~

For HTTPS with test hostnames, verify TLS and Host/SNI via:

~~~bash
curl -sS -D - -o /dev/null \
  --resolve app.example.com:443:127.0.0.1 \
  https://app.example.com/
~~~

`--resolve` instructs `curl` to connect to the specified IP while using the hostname for TLS and HTTP checks. Substitute real test hostnames, ports, and addresses.

If upstreams changed, hit the affected endpoints and confirm backends receive requests. If TLS changed, verify certificate chain, hostname, and protocol. If WebSocket or gRPC changed, test with appropriate clients rather than a simple HTTP request.

### 8.3. Post-Deployment Observation

Monitor across at least one representative traffic window:

- 4xx/5xx rates, especially 502, 503, and 504.
- Request rate and request time.
- Upstream connect/header/response times.
- Active, reading, writing, and waiting connection counts.
- Cache HIT/MISS/BYPASS if caching changed.
- TLS handshake errors if TLS was touched.
- Error logs and restart/reload events.
- Host CPU, memory, network, and file descriptors.

Compare against pre-release baselines and between canaries and non-upgraded instances. Single metrics fluctuate naturally; evaluate trends and real impact.

### 8.4. Record Release Outcomes

After rollout, update the change record:

- Release ID, commit SHA, and artifact digest.
- Environment, instance group, and deployment timestamp.
- Nginx binary version/build profile.
- Executor and approver.
- `nginx -t`, smoke test, and health check results.
- Metrics/logs during the observation window.
- Final status: succeeded, failed, rolled back, or partial rollout.

For partial rollouts, record which instances received the new release and which remain on the old release. Never mark the entire system succeeded while un-updated nodes remain.

## 9. Rolling Back to a Known-Good Configuration

Rollback must use a retained old artifact, not manually rebuilt config copied off another machine.

### 9.1. Rollback Triggers

Rollback may be required when:

- Nginx fails to load the new configuration.
- Requests hit the wrong virtual host or location.
- Upstream error rates or latency spike noticeably.
- TLS handshakes or certificate validation fail.
- Caching serves wrong content or overloads origins.
- Access controls or rate limits block legitimate traffic.
- Lost logs/metrics blind monitoring.

Define rollout abort thresholds beforehand—such as 5xx ratios, p95 latency, or failed health checks over an agreed window.

### 9.2. Restoring the Symlink

Assuming the manifest recorded the previous release:

~~~bash
PREVIOUS_RELEASE="/etc/nginx/releases/nginx-config-2026.12.01.2"

sudo ln -s "$PREVIOUS_RELEASE" /etc/nginx/current.rollback
sudo mv -Tf /etc/nginx/current.rollback /etc/nginx/current

sudo nginx -t -p /etc/nginx/current/ -c nginx.conf
sudo systemctl reload nginx
~~~

After rolling back, re-run smoke tests and watch metrics/logs to verify stability returns. If the service uses a different prefix or config path, use those standardized flags.

Do not delete the failed release immediately. Preserve its artifact, diff, and logs for root-cause investigation. Create a rollback change record linking the failed release to the restored release.

### 9.3. Config Rollback Does Not Always Revert Everything

A configuration change can depend on backends, DNS, certificates, or altered data. For example:

- New config routed traffic to an API version whose backend changed schemas.
- An old certificate expired or was revoked.
- DNS already shifted to a new address.
- A new backend dropped support for an older protocol.
- Caches stored responses from an incompatible content version.

Therefore, rollback plans must account for dependencies and change ordering. You may need to keep old backends running during rollout, preserve backward compatibility, or coordinate multi-component rollbacks.

## 10. Common Mistakes in Configuration Releases

| Mistake | Consequence | Prevention |
|---|---|---|
| Editing directly in production | Missing review history and hard to reproduce | Manage via Git and backport hotfixes |
| Versioning only `nginx.conf` | Missing includes or snippets | Package all release dependencies |
| Testing with different binary than production | Incompatible directives or modules | Validate using exact binary/build profile |
| Testing templates instead of rendered artifacts | Deployed output differs from tested config | Validate final artifact and verify digest |
| Reloading before `nginx -t` | Broken config can break rollouts | Enforce validation before activation |
| Overwriting active files piecemeal | Nginx/automation can read partial files | Use release directories and atomic symlinks |
| Checking only HTTP 200 | Misses TLS, WebSocket, gRPC, or backend bugs | Smoke test per affected feature |
| Not recording previous release | Slows down rollback | Record `previous_release` in manifest |
| Reusing release ID after modifying content | Audit trail loses trustworthiness | Every new artifact gets a new ID and digest |
| Storing secrets in Git or diffs | Leaks credentials/private keys | Use secret managers and sanitize logs |
| Rolling out to all instances at once | Large blast radius | Use canary or rolling deployments |
| Not recording post-deploy state | Unclear which node runs which version | Update manifests and live release inventory |

## 11. Practice Lab: Releasing a Virtual Host Change with Rollback

**Scenario:** An Nginx reverse proxy serves multiple virtual hosts. Operations needs to add route `/api/v2/` pointing to a new upstream pool. The change must be reviewed, verified in staging, released by version, and reverted to the previous configuration if smoke tests fail.

**Steps:**

1. Create a branch in the config repository and edit the managed virtual host file.
2. Add the new upstream pool and `location /api/v2/`; check location rules, URI forwarding, and required headers.
3. Run `git diff --check`, inspect full diffs, and confirm no secrets exist.
4. Open a pull request documenting purpose, blast radius, test plan, and rollback plan.
5. After review, merge the commit and create a release tag or checksummed artifact.
6. Deploy the artifact into a new release directory on staging.
7. Run `nginx -t` with the exact binary and artifact prefix.
8. Switch the `current` symlink to the new release, revalidate active config, and gracefully reload.
9. Send requests with the proper `Host` to `/api/v2/`; verify status, response body, upstream address, and access log.
10. Monitor 5xx errors, upstream latency, and backend health over the test window.
11. If criteria pass, record release ID, commit, digest, environment, approver, and smoke test results.
12. If criteria fail, switch symlink back to previous release, validate config, and reload; record rollback reason and evidence.
13. Once staging stabilizes, promote the exact validated artifact to production via canary or rolling rollout.
14. Verify each instance batch and update the running release inventory.

Example release metadata:

~~~yaml
release_id: nginx-config-2026.12.06.2
environment: staging
git_commit: 8a41c2d
artifact_sha256: 9f7b-example-digest
change_id: CHG-2048
previous_release: nginx-config-2026.12.01.2
nginx_version: nginx/1.x.y
validation:
  nginx_test: passed
  smoke_test: passed
deployment:
  strategy: canary
  result: succeeded
~~~

**Completion criteria:**

- Every configuration change has a commit and reviewable diff.
- The release ID points to an immutable artifact with a digest.
- Nginx version, build profile, and target environment are recorded.
- Final artifact is validated with the exact Nginx binary.
- Configuration is activated in a controlled manner and gracefully reloaded.
- Smoke tests confirm virtual host, location, and upstream behavior.
- Metrics/logs are checked post-release.
- Previous release can be identified and rolled back using retained artifacts.
- Change record reflects true per-instance or rollout outcomes.

## 12. Self-Check Questions

1. Why is saving only `nginx.conf` insufficient to reproduce a release?
2. What is the difference between Nginx binary version, configuration version, and deployment release ID?
3. What details should a deployment manifest capture for incident investigation?
4. Why must artifacts be validated after rendering templates?
5. What does `nginx -t` verify, and what does it fail to prove?
6. Why must you use the exact binary and build flags of the target environment?
7. What failure class does atomic symlink switching prevent during release?
8. How does graceful reload differ from restarting Nginx completely?
9. Which metrics and smoke tests should be checked after changing an upstream?
10. Why might a configuration rollback require coordination with backends or DNS?
11. How do you determine exactly which release each Nginx instance is currently running?
12. Why must you never modify a validated artifact while keeping the same release ID?

Configuration releases are controllable when every change has clear provenance, every release is an immutable artifact, and every rollout produces verified results. Keep Git history, diff reviews, Nginx version, artifact digests, deployment manifests, and previous releases linked together. When deploying, validate the exact artifact, gracefully reload, observe live traffic, and record results; when errors arise, roll back to a known-good version and preserve an audit trail of the decision.
