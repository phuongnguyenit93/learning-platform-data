# Organizing Configuration by Environment and Managing It with Git

## 1. Why Does Nginx Configuration Need to Be Managed as Source Code?

Nginx configuration determines how requests flow through the system: which virtual host receives a request, which location handles a URI, which upstream is selected, which headers are forwarded, where TLS is terminated, whether caching is used, and how failed requests are recorded. A small change in configuration can make a website inaccessible, route traffic to the wrong backend, or expose an internal endpoint.

When there are multiple environments—development, staging, and production—editing files directly on each machine easily introduces hard-to-control discrepancies:
- Staging updated a timeout, but production does not have the change.
- One production machine has a manual ACL added that is not recorded in the repository.
- Two people edit the same virtual host and overwrite each other's changes.
- A new deployment accidentally introduces the hostname or upstream of another environment.
- Nobody knows which configuration version is currently running when a rollback is needed.
- Private keys, tokens, or passwords are committed to Git.

The sustainable approach is to treat Nginx configuration as source code: store it in Git, review changes, validate syntax and behavior, release a deterministic revision, deploy in a controlled manner, and maintain the ability to roll back to a previous revision.

This lesson focuses on **organizing configuration by environment and managing it with Git** in the **NETWORK_PROXY_NGINX** module. The module covers practical use of Nginx as a web server and reverse proxy with virtual hosts, locations, upstreams, load balancing, and TLS/HTTPS; the content also extends to caching, WebSocket, gRPC, access control, rate limiting, logging, and troubleshooting errors in front of backends.

**Learning objectives:**

- Design a repository structure for shared and per-environment Nginx configurations.
- Distinguish between common configuration, environment-specific configuration, and secret values.
- Organize virtual hosts, upstreams, snippets, and includes with clear scopes.
- Manage changes through branches, pull requests, reviews, and tags/releases.
- Validate configuration with the exact Nginx version before deployment.
- Render templates safely without accidentally substituting Nginx variables.
- Deploy immutable releases, perform graceful reloads, and verify after deployment.
- Roll back quickly, detect configuration drift, and keep secrets out of Git.

## 2. Principles for Organizing Configuration

### 2.1. Separate Shared Parts from Environment-Specific Parts

Shared configuration should contain behavior that remains consistent across environments:
- Worker/process structure and event loop.
- Common log formats.
- Security header snippets.
- Standard proxy rules.
- Gzip/Brotli configuration if modules and policies are identical.
- Default timeout rules.
- Shared maps for WebSocket or connection handling.

Environment-specific configuration typically contains:
- Domains and `server_name`.
- Upstream addresses or backend DNS names.
- TLS certificate/key paths.
- CIDRs allowed to access admin/health endpoints.
- Different resolvers, proxy timeouts, or rate limits when justified.
- Cache paths/sizes and logging destinations.
- External integration endpoints.

Do not create three completely independent copies of the same virtual host just because there are three environments. When the logic is the same, use a shared template or snippet and pass in different values. If behavior genuinely differs, place the differences into an overlay file with an easily identifiable name and scope.

### 2.2. Keep Behavior Consistent Across Environments

Development, staging, and production may use different hostnames, backends, and resources, but they should maintain the same routing structure and semantics:
- Same URI routes and trailing slash handling.
- Same rules for forwarding `Host`, `X-Real-IP`, and `X-Forwarded-For`.
- Same HTTP-to-HTTPS redirect policy if required by the topology.
- Same upstream selection and error handling.
- Same authentication/authorization rules.
- Same health endpoint response semantics.

If staging has a different configuration from production, clearly document the reason and test the difference. A staging environment that cannot simulate production behavior may cause bugs to appear only after release.

### 2.3. A Single Source of Truth for Each Value

Each configuration value should have one clear source of management:
- Hostname: environment config or deployment inventory.
- Backend endpoint: service discovery or environment overlay.
- Certificate path: secret/certificate manager or mounted secret.
- Rate limit: reviewed policy file.
- Feature flag: application configuration system or controlled rendered variable.

Avoid declaring the same upstream in multiple files or placing the same `server_name` in unrelated includes. Duplicate values make reviewing and investigating the effective configuration harder.

### 2.4. Configuration Must Be Reproducible

A release needs to be reproducible from:
- A specific Git commit.
- The corresponding Nginx version and modules.
- A versioned set of environment values.
- A referenced secret/certificate version.
- A deterministic rendering and deployment process.
- Pre-release validation results.

Do not rely on a file manually edited on a server without knowing which commit it originated from.

## 3. Designing the Repository Structure

### 3.1. A Reference Structure

The repository can be organized as follows:

~~~text
nginx-config/
├── README.md
├── nginx/
│   ├── nginx.conf
│   ├── conf.d/
│   │   ├── 00-global.conf
│   │   ├── 10-logging.conf
│   │   └── 20-http-defaults.conf
│   ├── snippets/
│   │   ├── proxy-common-headers.conf
│   │   ├── proxy-timeouts.conf
│   │   ├── tls-modern.conf
│   │   └── security-headers.conf
│   ├── sites/
│   │   ├── app.conf
│   │   └── admin.conf
│   └── environments/
│       ├── dev/
│       │   ├── environment.conf
│       │   └── upstreams.conf
│       ├── staging/
│       │   ├── environment.conf
│       │   └── upstreams.conf
│       └── production/
│           ├── environment.conf
│           └── upstreams.conf
├── templates/
│   └── app.conf.template
├── tests/
│   ├── config-contracts.md
│   └── smoke/
└── deploy/
    ├── validate.sh
    └── release.sh
~~~

This is a suggested structure, not a mandatory Nginx directory tree. Files can be merged or split according to scale, provided the boundary between common and environment-specific configuration is clear.

### 3.2. Entry Point and Includes

An `nginx.conf` file can include common configuration, virtual hosts, and environment overlays:

~~~nginx
worker_processes auto;

events {
    worker_connections 4096;
}

http {
    include       mime.types;
    default_type  application/octet-stream;

    include conf.d/00-global.conf;
    include conf.d/10-logging.conf;
    include conf.d/20-http-defaults.conf;

    include environments/ENVIRONMENT/environment.conf;
    include environments/ENVIRONMENT/upstreams.conf;

    include snippets/*.conf;
    include sites/*.conf;
}
~~~

In a real file, `ENVIRONMENT` must be rendered to `dev`, `staging`, or `production`, or a separate entry point must be used for each environment. Nginx does not automatically understand environment names and does not automatically pick an overlay directory from an arbitrary shell variable.

If using a glob like `include sites/*.conf`, ensure each file is included exactly once and does not create duplicate server blocks. For critical configurations, explicit includes can help reviewers clearly see the loading order.

### 3.3. Example of Per-Environment Overlays

File `environments/staging/upstreams.conf`:

~~~nginx
upstream app_backend {
    zone app_backend 64k;
    server app-staging-01.internal:8080 max_fails=2 fail_timeout=10s;
    server app-staging-02.internal:8080 max_fails=2 fail_timeout=10s;
}
~~~

File `environments/production/upstreams.conf`:

~~~nginx
upstream app_backend {
    zone app_backend 128k;
    server app-prod-01.internal:8080 max_fails=3 fail_timeout=15s;
    server app-prod-02.internal:8080 max_fails=3 fail_timeout=15s;
    server app-prod-03.internal:8080 max_fails=3 fail_timeout=15s;
}
~~~

The upstream name `app_backend` is identical so that virtual hosts share the same reference. Endpoints, server counts, and zone sizes differ based on environment capacity. Do not place production addresses into dev/staging files just for copy-paste convenience.

### 3.4. Virtual Hosts Sharing Snippets

File `sites/app.conf` can contain server blocks with hostnames/certificates rendered or included from the environment:

~~~nginx
server {
    listen 80;
    server_name $APP_HOST_PLACEHOLDER;

    return 301 https://$host$request_uri;
}

server {
    listen 443 ssl;
    http2 on;
    server_name $APP_HOST_PLACEHOLDER;

    ssl_certificate     $TLS_CERT_PATH_PLACEHOLDER;
    ssl_certificate_key $TLS_KEY_PATH_PLACEHOLDER;

    include snippets/tls-modern.conf;
    include snippets/security-headers.conf;

    location / {
        include snippets/proxy-common-headers.conf;
        include snippets/proxy-timeouts.conf;
        proxy_pass http://app_backend;
    }
}
~~~

The tokens `$APP_HOST_PLACEHOLDER`, `$TLS_CERT_PATH_PLACEHOLDER`, and `$TLS_KEY_PATH_PLACEHOLDER` are template placeholders. They must be substituted before Nginx reads the file. Do not commit an unrendered template file as active configuration.

The syntax for enabling HTTP/2 may vary across Nginx versions. This example uses `http2 on` on versions that support that directive; if deploying on an older version, check the `listen 443 ssl http2` syntax according to the running version.

### 3.5. Snippets Should Have a Clear Scope

A snippet should do one thing:
- `proxy-common-headers.conf`: forward Host and client information.
- `proxy-timeouts.conf`: connect/read/write timeouts.
- `tls-modern.conf`: TLS protocol/cipher/session policy.
- `security-headers.conf`: shared response headers.

Example `proxy-common-headers.conf`:

~~~nginx
proxy_set_header Host              $host;
proxy_set_header X-Real-IP         $remote_addr;
proxy_set_header X-Forwarded-For   $proxy_add_x_forwarded_for;
proxy_set_header X-Forwarded-Proto $scheme;
~~~

A snippet should not implicitly depend on variables that only exist in a specific location. When including a snippet in multiple contexts, verify that the directives are valid in all of those contexts.

### 3.6. Avoid Hard-to-Trace Includes

Structural signs that need fixing:
- Multiple layers of circular or back-and-forth includes.
- One file containing global, server, and location directives together.
- Files with generic names such as `misc.conf`, `other.conf`, `new.conf`.
- Two overlays defining the same upstream.
- One server block containing hostnames from multiple environments.
- Include order determining policy without being documented in README.

Keep the number of include layers moderate. A reviewer should be able to trace from `nginx.conf` to server blocks and upstreams without searching the entire repository.

## 4. Per-Environment Configuration Without Leaking Nginx Variables

### 4.1. Nginx Is Not a Shell Template Engine

Nginx has the `env` directive to preserve certain environment variables for worker processes or modules that need to read them. That does not mean you can arbitrarily write `$UPSTREAM_HOST` in any directive and Nginx will replace it with an environment variable.

Variables such as `$host`, `$scheme`, `$request_uri`, `$remote_addr`, and `$proxy_add_x_forwarded_for` are Nginx runtime variables. If you run an unrestricted `envsubst` over a configuration file, these variables may be replaced with empty strings or unrelated environment values.

Therefore, separate:
- Template placeholders managed by the pipeline.
- Nginx `$` runtime variables.
- Secrets/certificates mounted or fetched from a secret manager.

### 4.2. Render Templates with an Allowlist

Example template with placeholders `$APP_HOST_PLACEHOLDER`, `$UPSTREAM_HOST_PLACEHOLDER`, `$TLS_CERT_PATH_PLACEHOLDER`, and `$TLS_KEY_PATH_PLACEHOLDER`:

~~~nginx
upstream app_backend {
    server $UPSTREAM_HOST_PLACEHOLDER:8080;
}

server {
    listen 443 ssl;
    server_name $APP_HOST_PLACEHOLDER;

    ssl_certificate     $TLS_CERT_PATH_PLACEHOLDER;
    ssl_certificate_key $TLS_KEY_PATH_PLACEHOLDER;

    location / {
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_pass http://app_backend;
    }
}
~~~

In the pipeline, you can use `envsubst` with an explicit list of variables allowed to be substituted:

~~~bash
mkdir -p build/sites
envsubst '$APP_HOST_PLACEHOLDER $UPSTREAM_HOST_PLACEHOLDER $TLS_CERT_PATH_PLACEHOLDER $TLS_KEY_PATH_PLACEHOLDER' \
  < templates/app.conf.template \
  > build/sites/app.conf
~~~

The allowlist preserves Nginx variables such as `$host` and `$remote_addr`. After rendering, verify that the output file has no unsubstituted placeholders left and has not lost runtime variables.

### 4.3. Validate Inputs Before Rendering

The pipeline should validate:
- Hostname matches the expected format and belongs to the environment's domain.
- Upstream host/port belongs to a valid inventory/service discovery entry.
- Certificate path and key path are within an allowed mount directory.
- Values do not contain newlines or characters that could inject additional directives.
- All required variables have values.
- No dev/staging values are used in production.

Do not pass untrusted input directly into an Nginx template. A placeholder is a configuration injection point; validate values before rendering.

### 4.4. Rendering Must Be Deterministic

Given the same commit, the same set of environment variables, and the same renderer version, the output should be identical. Record:
- Commit SHA.
- Environment name.
- Renderer version.
- Hash of the rendered config.
- Certificate/secret reference version, without storing the secret value.
- Render timestamp and the person/automation that performed it.

There is no need to commit outputs containing secrets or sensitive data to the repository. Redacted artifacts or checksums can be stored in the deployment system.

## 5. Managing Differences Between Dev, Staging, and Production

### 5.1. Example Configuration Matrix

| Attribute | Dev | Staging | Production |
|---|---|---|---|
| Hostname | `app.dev.example.test` | `app.staging.example.com` | `app.example.com` |
| Upstream | Local/container service | Staging cluster | Production service pool |
| TLS | Dev certificate | Staging certificate | Production certificate |
| Log level | Controlled debug | Info | Info/warn per policy |
| Admin access | Developer/VPN | QA/VPN | Bastion/VPN/zero-trust |
| Rate limit | Easy to observe, avoid blocking dev | Close to production | Based on SLO/capacity |
| Cache | Can be disabled or small | Close to production | Based on actual load |
| Error page | Internal | Staging branding | Public-safe response |

Values in the table are examples. `debug` should not be broadly enabled in production because it can generate large logs or leak information. Staging should be close enough to production for testing, while using separate domains, data, and credentials.

### 5.2. Differences to Minimize

Avoid letting production have a completely different routing path from staging without additional testing. If production enables caching, TLS termination, WebSocket, gRPC, or ACLs that staging lacks, bugs may only surface after deployment.

Maintain feature/behavior parity for reproducible parts. If differences are needed due to scale or security, express them through explicit variables/overlays and have corresponding tests.

### 5.3. Do Not Use Production Backends in Dev/Staging

Dev/staging need separate backends, databases, caches, and message brokers. Connecting to production by mistake can:
- Write test data into real data.
- Send real notifications or webhooks.
- Put load onto production.
- Bypass migration and compatibility testing.
- Expose production data to staging users.

Validate hostnames and service inventory in the pipeline. For domains, use distinct environment suffixes and check that no production hostnames appear in staging artifacts.

### 5.4. Do Not Relax Security Policies Just for Test Environments

Using test certificates or mock data is reasonable, but you should not disable authentication, ACLs, or TLS verification just to "make tests pass." If there is a dev exception, place it in the dev overlay, document it clearly, and have the pipeline prevent that artifact from being released to production.

## 6. Managing Configuration with Git

### 6.1. The Repository Is the Source of Truth

Store configuration in a repository with restricted access and clear commit history. A change should include:
- Purpose and ticket/change reference.
- Affected files and environments.
- Easy-to-review before/after or diff.
- Automated checks that ran.
- Appropriate reviewers.
- Deployment and rollback plan for risky changes.

Do not edit active configuration directly on production and forget to commit. If an urgent hotfix is needed, bring the change back into the repository immediately after stabilizing and record the actual commit/release.

### 6.2. Branches, Pull Requests, and Reviews

A simple workflow:

~~~text
main
  |
  +-- feature/nginx-rate-limit
  |          |
  |          +-- edit + local validation
  |          +-- pull request
  |          +-- review + CI
  |          +-- merge
  |
  +-- release/nginx-2026-12
             |
             +-- staging deploy
             +-- smoke test
             +-- production approval
             +-- production deploy
~~~

The branching model may vary by organization. What matters is that each release points to a specific commit and the artifact is not modified after testing.

Reviews should focus on:
- Changes to `listen`, `server_name`, `location`, and match order.
- Whether `proxy_pass` alters URI semantics.
- Upstream, DNS resolver, and retry policies.
- TLS version/certificate/key paths.
- ACLs, trusted proxies, and forwarded headers.
- Cache key/bypass, rate limits, and connection limits.
- Whether logs contain sensitive data.
- Include paths and directive scopes.

### 6.3. Small Commits with Specific Descriptions

Example commit messages:
- `nginx: add staging upstream pool`
- `nginx: tighten admin location allowlist`
- `nginx: update TLS certificate reference`
- `nginx: add request timing fields to access log`

Avoid generic commit messages like `fix`, `update config`, or `changes`. Small commits make it easy to roll back a single change without reverting unrelated features.

### 6.4. Review the Diff, Not Just the Final File

Critical changes can hide in a single line:
- Changing `proxy_pass http://backend;` to `proxy_pass http://backend/;` can alter how URIs are forwarded.
- Changing `location /api/` to `location ^~ /api/` alters matching priority.
- Adding `allow` without `deny all` can produce an unintended policy.
- Replacing `X-Forwarded-For` with a raw client header can open up spoofing.
- Changing a certificate path can cause reload failure if the file does not exist or permissions are wrong.

Reviewers should inspect both the diff and the final rendered configuration, because templates/overlays can produce unexpected output.

### 6.5. Tags and Release Artifacts

Once configuration is validated, create a tag or release tied to the commit SHA. Production artifacts must be built from that commit, not from `latest` or a moving branch.

Record:
- Git commit/tag.
- Nginx binary/version and modules.
- Environment.
- Rendered config hash.
- Secret/certificate version reference.
- `nginx -t` results.
- Smoke test results.
- Deployment time and status.

Immutable releases allow precise tracking of which machine is running which revision.

## 7. Secrets, Certificates, and Repository Access Control

### 7.1. Do Not Commit Private Keys or Credentials

A configuration repository often needs to reference TLS private keys, API tokens, Basic Authentication password files, external service credentials, and secrets used in health checks or webhooks.

These values must not be committed to Git, even in private repositories. Git history retains committed content; deleting a file in a newer commit does not remove the secret from old history.

Store secrets in a secret manager, certificate management system, or deployment platform secret mount. The repository should only store paths/references and secret version names if needed.

### 7.2. Certificates and Private Keys on Nginx Machines

Example configuration:

~~~nginx
ssl_certificate     /etc/nginx/secrets/app/fullchain.pem;
ssl_certificate_key /etc/nginx/secrets/app/private.key;
~~~

Ensure:
- Certificate and private key files are provisioned before testing/reloading.
- The master process has permission to read the private key.
- The secret directory is not accessible to unnecessary users.
- Private keys are not inside public images or artifacts.
- Rotation processes keep the old certificate/key until reload succeeds.
- Certificate expiry and hostname/SAN are verified.

Certificate paths may be stored in environment configuration, but private key contents must come from a secret/certificate manager. Never print private keys to CI logs or outputs.

### 7.3. .gitignore Files and Secret Scanning

Example:

~~~gitignore
.env
.env.*
!.env.example
*.key
*.pem
secrets/
rendered/
build/
~~~

Ignore rules must suit the repository. Some public certificates may be versioned if organization policy allows; private keys never should. Do not rely solely on `.gitignore`: already-tracked files will continue appearing in commits.

Enable secret scanning and pre-merge checks. If a secret has been committed, revoke/rotate the secret first, then clean Git history according to security procedures. Removing the line in a new commit does not invalidate the exposed credential.

### 7.4. Repository and Production Deploy Permissions

Not everyone with read access to configuration needs production deploy permissions. Separate permissions for reading the repository, approving pull requests, creating releases/tags, retrieving production secrets, running deployments, and accessing shells on production machines.

Use automation identities with least-privilege scope. Do not store SSH private keys, deploy tokens, or cloud credentials in config files or variables printed in CI logs.

## 8. Validating Configuration Before Release

### 8.1. Test with the Exact Nginx Version

Directive syntax and modules can differ by version or package build. CI should use the binary/container image corresponding to the target production version.

Example of testing a candidate configuration:

~~~bash
nginx -t -c /workspace/build/nginx.conf
~~~

If the configuration uses relative include paths or a custom prefix, provide the corresponding prefix with `-p`:

~~~bash
nginx -t -p /workspace/build/ -c nginx.conf
~~~

With relative paths such as `include mime.types;`, the prefix must contain the referenced file or the configuration must use absolute paths matching the package. `-p` changes how Nginx resolves relative paths; therefore, the candidate must have all dependent files inside the chosen prefix.

`nginx -t` checks syntax and attempts to open referenced files such as certificates/keys, log paths, or includes. It does not prove that upstream DNS resolves in production, that firewalls allow connections, that backends return the right responses, or that all routes work.

### 8.2. Inspect the Full Configuration After Includes

Use:

~~~bash
nginx -T -c /workspace/build/nginx.conf
~~~

This command prints the loaded configuration, including included files. It helps detect duplicate server blocks or wrong hostnames, missing or double-loaded includes, directives in the wrong context, unintended upstreams/locations, and environment overlays mistakenly bundled into an artifact.

Output may contain sensitive information or internal topology. Store it only in protected artifacts/logs and redact before sharing.

### 8.3. Static Checks and Configuration Contracts

In addition to `nginx -t`, CI can check:
- No unrendered template placeholders remain.
- Production artifacts contain no dev/staging hostnames.
- Certificate/key paths are on an allowlist.
- No unexpected duplicate `server_name` entries exist.
- Admin/health routes have access policies.
- Every referenced upstream is defined.
- Critical locations have proper `proxy_pass`, timeouts, and header policies.
- No debug or test-only directives exist in production.

String checks assist reviewers; they do not replace the Nginx parser. Simple regexes can misinterpret complex syntax; use `nginx -t` for syntax and behavioral tests for routing.

### 8.4. Verify Behavior with Smoke Tests

After building a staging artifact, send requests to key routes: HTTP-to-HTTPS redirect, correct virtual host with Host/SNI, static assets, API/upstream, WebSocket Upgrade, gRPC, health endpoints, admin ACLs, cache HIT/MISS/BYPASS, and controlled within/over-limit rate limiting.

Example:

~~~bash
curl --resolve app.staging.example.com:443:10.20.0.15 \
  --connect-timeout 2 --max-time 5 -sS -D - \
  https://app.staging.example.com/health/app
~~~

Smoke tests must verify the appropriate response status and body, not merely curl's exit code. For APIs, use test data and safe/idempotent operations.

### 8.5. Recommended CI Matrix

| Stage | Check | Purpose |
|---|---|---|
| Pull request | Diff review, secret scan, placeholder scan | Catch risky changes before merge |
| Build | Render config per environment | Produce artifacts with accurate inputs |
| Syntax | `nginx -t` on compatible binary | Detect syntax/context/file errors |
| Inspection | Controlled `nginx -T` | Verify includes and final config |
| Integration | HTTP/TLS/upstream smoke tests | Verify actual behavior |
| Staging | Probes and logs/metrics | Test close to production |
| Release | Commit SHA, artifact hash, approval | Lock the revision to be deployed |

If multiple Nginx versions are running, test against each corresponding version. A config test passing on a newer binary does not guarantee an older binary on some nodes understands the same directives.

## 9. Releasing Configuration Safely

### 9.1. Prepare Immutable Releases

One deployment approach is creating a separate directory for each release:

~~~text
/etc/nginx/
├── nginx.conf -> /etc/nginx/releases/COMMIT_SHA/nginx.conf
└── releases/
    ├── 9f3a1c2/
    │   ├── nginx.conf
    │   ├── conf.d/
    │   ├── sites/
    │   └── snippets/
    └── b72d4e8/
        ├── nginx.conf
        ├── conf.d/
        ├── sites/
        └── snippets/
~~~

The release name can be a commit SHA or release ID. Do not modify the contents of an already-deployed release; create a new directory for the next revision.

Configuration should use absolute include paths pointing to the release directory or a consistent, tested prefix convention. Paths to certificates, logs, and runtime files usually live outside the release directory so secrets and operational data are managed separately.

### 9.2. Deployment Procedure

A safe sequence:

1. Fetch the artifact from the approved commit.
2. Render the overlay for the target environment.
3. Copy into the new release directory.
4. Set appropriate ownership/permissions.
5. Verify all includes, certificates, and dependent files exist.
6. Run `nginx -t` on the candidate config.
7. Run smoke tests on staging/canary.
8. Switch the active symlink to the new release.
9. Re-run `nginx -t` via the active path.
10. Reload Nginx using the active service unit.
11. Check health endpoints, status, error logs, and upstream metrics.
12. Record the commit SHA and release ID in the deployment record.

Do not replace running files piecemeal while Nginx might be reading them. Immutable release directories prevent half-old, half-new states during multi-file deployments.

### 9.3. Atomic Symlink Switching on Linux

If using an `nginx.conf` symlink pointing to the release, you can create a temporary symlink on the same filesystem and rename it:

~~~bash
ln -s /etc/nginx/releases/NEW_RELEASE/nginx.conf /etc/nginx/nginx.conf.next
mv -Tf /etc/nginx/nginx.conf.next /etc/nginx/nginx.conf
~~~

`mv -T` is a GNU coreutils option on Linux. The temporary symlink and target must be on the same filesystem for the rename to be atomic. Check your platform and symlink management method before using this in automation; do not replace the active symlink with a sequence of delete-and-copy-files-one-by-one operations.

This example assumes includes in the candidate config point to the proper release path. If includes use relative paths, check Nginx's prefix and test the candidate using the same convention as the running service.

### 9.4. Graceful Reload

After the new configuration passes checks, reload Nginx:

~~~bash
nginx -t
systemctl reload nginx
~~~

A graceful reload typically causes the master process to read the new configuration and start new workers; old workers stop accepting new connections and finish in-flight requests/connections according to graceful shutdown mechanics.

This differs from a hard restart. However, a reload does not guarantee that long-lived connections like WebSocket or streams terminate immediately; old workers may continue running until connections finish or the graceful shutdown timeout expires.

`systemctl reload nginx` depends on the unit's `ExecReload`. Verify that the actual unit invokes the right binary and config path, especially if deployed with `-c` or a custom prefix. Do not assume every package/service unit reloads the same way.

### 9.5. Canary and Batched Rollouts

With multiple Nginx nodes:
- Deploy a canary node first.
- Put that node into isolated testing or limited traffic.
- Run smoke tests and monitor 4xx/5xx, latency, upstream errors, TLS, and logs.
- Expand to a small group.
- Continue rolling out in batches.
- Halt the rollout if the canary or new batch shows degradation.

Do not update all nodes simultaneously without verifying that the new config is compatible with backends, certificates, DNS, and live traffic. A batched rollout limits blast radius.

## 10. Rollback and Handling Deployment Incidents

### 10.1. Keep Previous Releases

Do not delete the most recently used release immediately after deploying. Keep at least a few verified revisions for fast rollback, while having a retention policy to prevent filling disk.

Deployment records need to track the current release, previous release, corresponding commit SHA, config hash, deployment time, and health/smoke test results.

### 10.2. Roll Back by Switching Back Revisions

If the new release causes errors, switch the symlink back to the previous release, test, and reload:

~~~bash
ln -s /etc/nginx/releases/PREVIOUS_RELEASE/nginx.conf /etc/nginx/nginx.conf.rollback
mv -Tf /etc/nginx/nginx.conf.rollback /etc/nginx/nginx.conf

nginx -t
systemctl reload nginx
~~~

After rolling back:
- Check the service and listeners.
- Re-run HTTP/TLS health checks.
- Check upstream status and error logs.
- Confirm traffic returns to a stable state.
- Record the root cause and the rolled-back release.

Do not delete the faulty release immediately upon rollback. Keep the artifact and logs for investigation, while ensuring it is no longer the active config.

### 10.3. When nginx -t Fails

If candidate `nginx -t` fails:
- Do not switch the active symlink.
- Read the error and locate the file/line.
- Check include paths, directive contexts, modules, and certificate files.
- Fix in Git, create a new commit/release, and re-run CI.

If `nginx -t` fails after switching the active path, do not reload. Switch the symlink back to the previous revision and verify the old config is still valid.

### 10.4. When Reload Succeeds but Requests Fail

A successful reload only indicates Nginx accepted the configuration and began applying it. You still need to verify:
- Upstream DNS and backend connectivity.
- TLS certificate/SNI.
- `server_name` and location matching.
- `proxy_pass` URI semantics.
- ACLs, forwarded headers, and trusted proxies.
- Cache/rate-limit policies.
- WebSocket/gRPC protocol handling.
- Error logs, access logs, and upstream timing.

Some issues only appear under real requests or when traffic hits a specific route.

### 10.5. Database/Schema and Backend Compatibility

Rolling back Nginx config does not automatically roll back backend releases or database migrations. If the new config depends on a new API/backend schema, coordinate deployment order and compatibility windows. Keep APIs backward-compatible during rollout or maintain a synchronized rollback plan with service owners.

## 11. Detecting Configuration Drift

### 11.1. What Is Drift?

Configuration drift occurs when the running configuration differs from what Git/the deployment system expects. Causes can include:
- Operators editing files directly on the server.
- Another automation overwriting files.
- Uncommitted hotfixes.
- Nodes skipped during a rollout.
- Inconsistent secret/certificate mounts or environment overlays.
- A node retaining an old release after a failed deployment.

Drift causes the same request to behave differently depending on which node the load balancer picks.

### 11.2. Compare Desired State with Active State

Track:
- Release ID/commit SHA on each node.
- Hash of rendered config files.
- Nginx version and build modules.
- Environment overlay version.
- Certificate reference/version.
- Deployment time and reload result.
- Active symlink target.

Revisions can be checked via a deployment-generated metadata file, such as `release-info.txt`. Metadata files must not contain secrets and should be created alongside the artifact.

### 11.3. Using nginx -T to Investigate Effective Config

`nginx -T` prints configuration after includes and can help compare against the expected artifact. However, output may contain internal paths, sensitive headers, or improperly embedded credentials. Store it only with appropriate access controls and redact before sharing externally.

Hashes of files on disk detect byte-level changes. Comparing `nginx -T` detects differences in included configurations. Neither proves that runtime state—such as DNS results, peer membership, or external secret values—is identical.

### 11.4. Drift Detection and Remediation

When drift is detected:
1. Identify the differing node and file/setting.
2. Compare against deployment records and Git commits.
3. Check whether the change was an approved hotfix.
4. If valid, bring the change into Git and cut a new release.
5. If invalid, restore the node to the approved artifact.
6. Run `nginx -t`, reload if necessary, and smoke test.
7. Document the cause to prevent recurrence.

Do not blindly overwrite all drift immediately before understanding the source of the change. An active incident hotfix could be lost if automation enforces desired state without coordination.

## 12. GitOps Workflow and Daily Operations

### 12.1. Workflow from Change to Production

~~~text
Developer
   |
   v
Git branch + commit
   |
   v
Pull request / review
   |
   v
CI: render + secret scan + nginx -t
   |
   v
Staging deploy
   |
   v
HTTP/TLS/upstream smoke tests
   |
   v
Release tag + immutable artifact
   |
   v
Production canary
   |
   v
Batch rollout + health monitoring
   |
   v
Deployment record + drift check
~~~

GitOps does not merely mean "putting files in Git." It requires a controller/automation synchronizing desired state, review/approval, drift checking, and procedures for handling discrepancies between live environments and the repository.

### 12.2. What Should the Repository README Answer?

The README should describe:
- Directory structure and entry points.
- How environments are selected.
- How templates are rendered and inputs validated.
- Supported Nginx/module versions.
- Commands to run `nginx -t` and smoke tests.
- How certificates/secrets are provisioned.
- Pull request, release, and deployment procedures.
- How to roll back.
- Owners and incident escalation channels.

A new operator should be able to rebuild staging configuration from a commit and documentation without having to ask a single person about hidden steps.

### 12.3. Review Cadence

Review configuration:
- Before and after major backend/topology changes.
- When upgrading Nginx or modules.
- When rotating certificates.
- When adding virtual hosts, routes, caches, or rate policies.
- After production incidents/hotfixes.
- On a defined drift-check schedule.

Do not review only during incidents. Unused configurations should be removed via pull requests to avoid confusion about active server blocks and upstreams.

## 13. Lab: Releasing Staging Configuration and Promoting to Production

### 13.1. Objectives and Assumptions

This lab simulates a repository managing an Nginx reverse proxy for two environments, staging and production. Objectives:
- Use the same virtual host structure across both environments.
- Give each environment its own hostname and upstream.
- Have a pipeline render configuration from a specific commit.
- Validate candidate config before activation.
- Smoke test staging before promotion.
- Deploy production using release directories with rollback capability.

Use a Linux host or a separate staging container. Hostnames and addresses below are examples; substitute your lab infrastructure. Do not run deploy commands on real production without a change window and accountable operators.

### 13.2. Prepare the Repository

Create a repository with minimal components:
- `nginx.conf` as the entry point.
- `sites/app.conf` as the virtual host.
- `snippets/proxy-common-headers.conf`.
- `nginx/environments/staging/upstreams.conf`.
- `nginx/environments/production/upstreams.conf`.
- A secret-free metadata file recording environment and release ID.

Initialize Git and commit the base configuration:

~~~bash
git init
git add nginx templates tests deploy README.md
git diff --cached --check
git commit -m "nginx: add base reverse proxy configuration"
~~~

Directory names can match your chosen structure. Ensure every file is included once and there are no unintended duplicate `server_name` or `upstream` definitions.

### 13.3. Render Staging Configuration

Select the staging hostname, staging upstream, and staging certificate. Render templates using an allowlist, then verify:
- No placeholders remain.
- No production hostnames are present.
- Nginx variables such as `$host` and `$remote_addr` remain intact.
- Certificate paths exist and worker/master have read permission.
- Upstreams point only to staging backends.

Store rendered output in a build directory outside the template source. Do not commit private keys or output files containing secrets.

### 13.4. Validate and Test Staging

Run syntax validation with the exact Nginx version:

~~~bash
nginx -t -p /workspace/build/staging/ -c nginx.conf
~~~

Then run smoke tests with staging Host/SNI, checking redirects, API routes, health endpoints, response headers, and upstream timing. If using containers, mount the candidate config into an image matching the production version for testing.

Save the commit SHA, artifact hash, Nginx version, and test results. If errors occur, fix the source in Git, create a new commit, and re-run the pipeline; do not edit rendered output directly and treat it as a release.

### 13.5. Create an Immutable Release

After staging passes, create an artifact tied to the commit SHA. On the staging node, copy the artifact into a separate release directory, check file permissions, and run `nginx -t` via the release path.

If using symlinks, verify both current and new targets before switching. Switch the symlink on the same filesystem with an atomic rename, then gracefully reload.

### 13.6. Promote to Production

Promotion uses the same commit verified on staging, but re-rendered with the production overlay and production secrets/certificates. Do not copy the staging artifact and manually edit hostnames.

Before deploying:
- Verify the commit SHA is approved.
- Verify production upstreams and certificate references.
- Run CI/`nginx -t` with the production version.
- Check that no staging hostnames or endpoints are present.
- Ensure a previous release exists for rollback.

Deploy one canary node, check health and traffic, then roll out in batches. Record commit, release ID, config hash, timestamp, and outcome.

### 13.7. Simulate Rollback

Create an intentional staging change that fails smoke testing, such as a wrong test hostname or nonexistent test upstream. Do not promote this change to production.

If an active release causes errors:
1. Halt the rollout.
2. Record status, logs, and affected nodes.
3. Switch the symlink back to the previous release.
4. Run `nginx -t`.
5. Gracefully reload.
6. Re-run smoke tests.
7. Cross-check running commit/hash against deployment records.

The lab is complete when you can pinpoint which commit produced the release, which revision staging tested, which revision production is running, and how to revert to the previous revision.

## 14. Practice Exercises with Suggested Answers

### Exercise 1 — Staging and Production Routing Divergence

Staging uses `/api/` pointing to `app_backend`, while production has an extra location pointing to `legacy_backend` without tests.

**Hint:** Determine whether the difference is intentional or drift. If it is a business requirement, express it as a named overlay with review and dedicated smoke tests. Otherwise, synchronize routing from the shared source.

### Exercise 2 — envsubst Strips Nginx Variables

After rendering, `$host` and `$remote_addr` are missing from the configuration.

**Hint:** `envsubst` substituted too broadly. Specify an allowlist of template variables to replace; verify the output preserves Nginx runtime variables.

### Exercise 3 — nginx -t Passes but Requests Return 502

**Hint:** `nginx -t` validates syntax and referenced files, not backends. Check DNS, upstream connectivity, firewalls, timeouts, and error logs using smoke tests from the actual network path.

### Exercise 4 — Secret Committed

A private key was committed to a private repository and deleted in a subsequent commit.

**Hint:** Treat the key as exposed. Revoke/rotate the certificate/key, audit access controls and secret scanning, and handle Git history per security procedures. Deleting the file in a newer commit does not invalidate the old key.

### Exercise 5 — Reviewing a proxy_pass Change

A diff changes `proxy_pass http://app_backend;` to `proxy_pass http://app_backend/;`.

**Hint:** Check URI mapping because the trailing slash can alter the URI portion forwarded upstream. Add tests for prefixed paths, query strings, and trailing slashes.

### Exercise 6 — Nginx Reload Succeeds but WebSockets Disconnect

**Hint:** Graceful reload spawns new workers, while old workers must handle long-lived connections. Check `worker_shutdown_timeout`, client reconnect behavior, and rollout strategy; do not assume all WebSockets survive reloads indefinitely.

### Exercise 7 — One Node Runs an Old Release

The load balancer distributes traffic across new and old nodes, causing inconsistent behavior.

**Hint:** Compare release IDs/commit SHAs and config hashes across nodes. Halt the rollout, finish or roll back the drifted node, then verify health and drift.

### Exercise 8 — CI Tests Pass but Production Reload Fails

**Hint:** Compare Nginx versions/modules, certificate paths, permissions, include paths, prefixes, and service units. Test with binaries/configs/runtime dependencies matching production.

### Exercise 9 — Operator Edited Files Directly on Server

A hotfix edited the active config but was never committed.

**Hint:** Record the diff and reason for the hotfix, commit the change to Git, review it, and cut a new release. Check other nodes for drift.

### Exercise 10 — Need to Roll Back Nginx While Backend Was Also Deployed

**Hint:** Check compatibility between the old config and the new API/backend. Rolling back Nginx does not automatically roll back the backend or database. Coordinate release dependencies and maintain compatibility windows.

## 15. Pre-Release Checklist

- **Source:** Does every change have a commit SHA and reviewed pull request?
- **Scope:** Are affected files and environments identified?
- **Parity:** Does staging simulate critical production behaviors?
- **Template:** Are placeholders rendered with an allowlist and validated?
- **Secrets:** Are there no private keys, tokens, or credentials in Git/artifacts/logs?
- **Version:** Does CI use the exact Nginx version and modules?
- **Syntax:** Does `nginx -t` pass on the candidate config?
- **Effective config:** Has `nginx -T` been inspected and stored securely?
- **Routing:** Are `server_name`, `location`, `proxy_pass`, and upstreams correct?
- **TLS:** Are certificate/key paths, permissions, hostnames, and expiry valid?
- **Security:** Have ACLs, trusted proxies, headers, and admin routes been reviewed?
- **Observability:** Are access/error logs, upstream timing, and health endpoints working?
- **Smoke test:** Are HTTP redirects, HTTPS/SNI, APIs, WebSocket/gRPC, and health routes tested per actual feature?
- **Artifact:** Does the immutable release have a commit ID and hash?
- **Canary:** Is there a small-node/batch step and rollout abort criteria?
- **Reload:** Does the service unit use the right config path and perform graceful reload?
- **Rollback:** Does the previous release still exist, remain testable, and stay backend-compatible?
- **Drift:** Does every node report the expected release ID/config hash after deployment?
- **Record:** Does the deployment record include commit, environment, timestamp, outcome, and owner?

## 16. Summary

1. **Nginx configuration is operational source code.** Store it in Git for review, traceability, and reproducibility.
2. **Separate common config from environment overlays.** Keep routing/security behavior consistent; only change hostnames, upstreams, certificates, and truly distinct values.
3. **Organize includes by responsibility.** Virtual hosts, upstreams, and snippets must have clear scopes, avoiding duplicates and circular includes.
4. **Render templates with an allowlist.** Nginx runtime variables like `$host` and `$remote_addr` must be preserved.
5. **Keep secrets out of Git.** Repositories only hold references/paths; private keys and credentials come from a secret manager or secure mount.
6. **CI must use the exact Nginx version/modules.** `nginx -t` checks syntax, while smoke tests check real routing/TLS/upstream behavior.
7. **Release immutable artifacts.** Each artifact is tied to a commit SHA and rendered environment.
8. **Gracefully reload and roll out in batches.** Canaries limit blast radius; long-lived connections must be accounted for.
9. **Rollbacks must verify dependencies.** An Nginx config rollback does not automatically revert backend releases or database migrations.
10. **Detect drift continuously.** Compare release IDs, config hashes, and effective configs across every node.

Managing Nginx configuration with Git allows every environment to be reproduced from a reviewed revision. Combined with controlled rendering, version-matched CI, immutable releases, graceful reloads, canaries, and rollbacks, changes to virtual hosts, upstreams, TLS, caches, or policies can be released through an auditable and traceable process.

**Official references:**

- [Nginx Beginner's Guide — configuration and reload](https://nginx.org/en/docs/beginners_guide.html)
- [Nginx command-line parameters — -c, -p, -t and -T](https://nginx.org/en/docs/switches.html)
- [Nginx Core module — include, env and worker process directives](https://nginx.org/en/docs/ngx_core_module.html)
- [Nginx SSL module — certificate and private key directives](https://nginx.org/en/docs/http/ngx_http_ssl_module.html)
- [Git documentation — Branching and workflows](https://git-scm.com/book/en/v2/Git-Branching-Branching-Workflows)
- [GNU gettext — envsubst manual](https://www.gnu.org/software/gettext/manual/html_node/envsubst-Invocation.html)
- [Kubernetes — Declarative configuration and GitOps concepts](https://kubernetes.io/docs/concepts/cluster-administration/manage-deployment/)
