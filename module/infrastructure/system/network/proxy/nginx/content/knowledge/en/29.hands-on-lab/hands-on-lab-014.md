# Deploying Configurations via CI, Safe Reloading, and Rollback

An Nginx change can pass a syntax check yet still break routes, return wrong headers, lose upstream connectivity, or cause redirect loops. Therefore, configuration deployment requires a verification chain from CI to the live environment: verify the exact Nginx version and modules, test configuration in an equivalent environment, run representative requests, publish a versioned artifact, revalidate on the target host, perform a graceful reload, execute smoke tests, and roll back if checks fail.

This lab builds the workflow from configuration commit to deployment. You run an Nginx proxy in Docker Compose, iterate configuration across versions, validate with **nginx -t**, send the **HUP** signal to reload, verify responses, and simulate a syntactically valid configuration that fails at runtime to practice rollback.

The goal is making changes reviewable, reproducible, and recoverable. The lesson does not require deploying to real production; production steps are explained so you understand how to turn the lab workflow into a controlled pipeline.

## 1. Objectives and Prerequisites

After this lesson, you will be able to:

- Build a CI pipeline to validate Nginx configurations.
- Match the exact binary version, build options, and modules of the target environment.
- Distinguish syntax checks from functional testing.
- Package configurations into versioned artifacts.
- Deploy configurations in a rollback-ready layout.
- Understand how Nginx reloads via the HUP signal and gracefully shuts down old workers.
- Verify new configs using health checks, smoke tests, logs, and metrics.
- Distinguish pre-reload errors, reload-time errors, and post-reload errors.
- Execute a rollback when a new config fails acceptance criteria.
- Produce reproducible checklists and release reports.

Prerequisites: Docker Engine or Docker Desktop with the Docker Compose plugin, terminal, curl, and basic knowledge of server blocks, locations, upstreams, and reverse proxying. Practice on a local machine or a dedicated staging environment.

## 2. Configuration Deployment Lifecycle

A standard workflow breaks down into these stages:

~~~mermaid
flowchart TD
    A[Commit config] --> B[Review and inspect diff]
    B --> C[CI: nginx -t in matching image]
    C --> D[Integration and smoke tests]
    D --> E[Package versioned artifact]
    E --> F[Stage artifact on target host]
    F --> G[nginx -t on target host]
    G --> H[Activate config]
    H --> I[Graceful reload]
    I --> J[Smoke test and observe]
    J -->|Pass| K[Keep new release]
    J -->|Fail| L[Rollback to prior release]
    L --> M[Reload and re-verify]
~~~

Each step answers a specific question:

| Step | Question to Answer | Evidence |
|---|---|---|
| Review | Is the change scoped properly and peer-reviewed? | Pull request, diff, reviewer |
| CI syntax | Can Nginx parse the config in the expected environment? | `nginx -t` output |
| Integration | Do routes, headers, TLS, and upstreams work? | Request tests, response assertions |
| Artifact | Does the deployed config match what was tested? | Release ID, checksum, image digest |
| Target validation | Does the target host have required files, modules, certs, and permissions? | `nginx -t` on target host |
| Reload | Did the master accept the config reload request? | Reload command, error log |
| Smoke test | Do real requests behave as intended? | Status, body/headers, latency |
| Rollback | Can we revert cleanly to the previous good config? | Prior artifact, symlink/file pointer, post-rollback test |

Never treat **nginx -t** as the sole proof for deployment. It validates syntax and file accessibility during the check, yet does not prove backends are reachable, DNS will always resolve, apps return right content, or security policies are sound.

## 3. Managing Configurations in Git

### 3.1. Every Change Must Be Reviewable

Store Nginx configs in a version-controlled repository. A simple layout:

~~~text
nginx/
  nginx.conf
  conf.d/
    app.conf
  snippets/
    proxy-headers.conf
    tls.conf
  tests/
    smoke-test.sh
  releases/
    README.md
~~~

Never store real private keys, passwords, API tokens, or credentials in Git. Use a secret manager, mounted files, or your deployment platform's secrets mechanism. The repository holds only reference paths and config structure.

A pull request should state clearly:

- Which virtual hosts, routes, or upstreams change.
- Which requests will behave differently.
- Whether TLS, redirects, caching, rate limits, or access controls change.
- Whether backend or DNS changes are required simultaneously.
- Testing approach and rollback criteria.
- Impact on long-lived connections like WebSockets or streaming.

### 3.2. Version Releases

Use commit SHAs or release IDs as identifiers:

~~~text
nginx-config-20261206-a1b2c3d
~~~

A release should remain immutable once tested. If fixes are needed, cut a new release. Never edit config files inside an already-approved artifact, because its checksum and CI evidence would no longer match deployed contents.

Record:

- Git commit SHA.
- Nginx image digest or package version.
- Required modules list.
- Artifact checksum.
- CI and smoke test outcomes.
- Deployment timestamp and target hosts/replicas.
- Prior release ID for rollback.

### 3.3. Inspect Diffs Before Merging

Even tiny edits can alter location selection or directive inheritance. Review:

- `listen`, `server_name`, and default server.
- `location`, `rewrite`, and `return`.
- `proxy_pass` and URIs forwarded upstream.
- `proxy_set_header` and inheritance rules.
- `upstream`, `resolver`, timeouts, and retries.
- TLS certificates, protocols, and redirects.
- Cache keys, bypass, and validity.
- `limit_req`, `limit_conn`, `allow`/`deny`.
- Access logs, error logs, and sensitive data exposure.

When editing a shared snippet, locate every virtual host including that snippet in the repo and test all affected routes.

## 4. Validating Configuration in CI

### 4.1. Use the Matching Nginx Image or Binary

A config might pass on a developer laptop yet fail in production if the Nginx version or compiled modules differ. For instance, NGINX Plus directives or third-party modules may not exist in standard Open Source images.

In CI, use an image matching the target environment. For reproducible builds, pin images by digest instead of mutable tags:

~~~bash
NGINX_IMAGE="nginx:stable-alpine"
~~~

The value above is an example for the lab. In real pipelines, set this variable to an approved image pinned by exact digest/version. If production uses OS packages or custom-compiled binaries, CI should match the exact build profile and modules.

### 4.2. Run nginx -t Inside a Container

Suppose the repo has **conf.d/** and configs must load at **/etc/nginx/conf.d/**:

~~~bash
docker run --rm --entrypoint nginx -v "$PWD/conf.d:/etc/nginx/conf.d:ro" "$NGINX_IMAGE" -t
~~~

This runs Nginx in an ephemeral container, mounts configs read-only, and validates syntax. The container exits right after checking.

If configs reference certificates, snippets, or other files, mount test dependencies at matching paths:

~~~bash
docker run --rm --entrypoint nginx -v "$PWD/conf.d:/etc/nginx/conf.d:ro" -v "$PWD/test-certs:/etc/nginx/tls:ro" "$NGINX_IMAGE" -t
~~~

Test certificates serve CI/staging only. Target hosts must still run **nginx -t** against real certificates and private keys mounted at production paths.

If configs use dynamic modules, CI must contain those exact modules and **load_module** directives must point to actual files in the image. If upstream hostnames must resolve at load time, run the check on a network with matching DNS/services; an isolated container unable to resolve backend names may fail even though it works on the production network.

### 4.3. Inspect the Consolidated Config

**nginx -T** prints the parsed configuration including all included files. It is valuable during review to verify which files actually loaded and which context holds each directive.

Never dump full `nginx -T` output into public CI logs. It can expose internal hostnames, paths, network topology, or sensitive details. If saved, restrict access and retain only as long as needed.

### 4.4. Integrate Functional Tests

After syntax checks, spin up Nginx and backends in a test environment:

~~~bash
docker compose up -d
docker compose exec -T nginx nginx -t
curl --fail --silent --show-error http://127.0.0.1:8080/health
curl --fail --silent --show-error http://127.0.0.1:8080/api/version
docker compose down
~~~

These URLs are illustrative. Smoke tests should verify at least:

- Backend health endpoint through Nginx.
- A representative API route.
- Proper Host header and virtual host selection.
- Expected response status and body/headers.
- HTTP/HTTPS redirects if present.
- TLS certificate/SNI when testing HTTPS.
- WebSocket or gRPC routes if modified in the release.
- Cache hit/miss or access control if modified in the release.

A 200 status does not guarantee correctness. Nginx might return a default page or route to the wrong backend while still returning a success status. Assert body contents, backend identity headers, or request IDs appropriately.

### 4.5. General CI Pipeline Example

The snippet below illustrates jobs using pipeline-like YAML syntax; exact key names vary by CI provider:

~~~yaml
stages:
  - validate
  - integration
  - package

validate_nginx:
  stage: validate
  script:
    - docker run --rm --entrypoint nginx -v "$PWD/conf.d:/etc/nginx/conf.d:ro" "$NGINX_IMAGE" -t

integration_test:
  stage: integration
  script:
    - docker compose up -d
    - docker compose exec -T nginx nginx -t
    - ./tests/smoke-test.sh
    - docker compose down

package_config:
  stage: package
  script:
    - tar -czf nginx-config.tar.gz nginx.conf conf.d snippets
    - sha256sum nginx-config.tar.gz
  artifacts:
    paths:
      - nginx-config.tar.gz
~~~

This is an illustrative example. Ensure the integration job always cleans up containers even when tests fail, e.g., via `after_script` or shell `trap`. Never allow the package job to run if validation or integration tests fail.

## 5. Packaging and Delivering Artifacts

Artifacts must match the exact tested content. Avoid manually copying individual files from a working tree after testing, as untested edits might slip into deployment.

A standard workflow:

1. Create an archive or image containing the config.
2. Tag with commit SHA/release ID.
3. Compute checksum.
4. Store artifact in a controlled registry or artifact store.
5. Target host fetches the exact artifact by release ID.
6. Verify checksum before extracting.
7. Extract into a new release directory.
8. Set required owner/group and read permissions.
9. Keep the active release untouched until the candidate passes validation.

Example checksum verification on Linux:

~~~bash
sha256sum nginx-config.tar.gz > nginx-config.tar.gz.sha256
sha256sum --check nginx-config.tar.gz.sha256
~~~

The check command requires the checksum file created and distributed with the artifact. Never fetch checksums from the same untrusted source as the artifact when verifying cross-system integrity; protect the registry or release metadata.

## 6. Organizing Releases for Rollback

### 6.1. Use Immutable Release Directories

A clean Linux deployment pattern keeps multiple config versions in dedicated directories:

~~~text
/etc/nginx/
  nginx.conf
  releases/
    release-a1b2c3/
      conf.d/
        app.conf
    release-d4e5f6/
      conf.d/
        app.conf
  current -> /etc/nginx/releases/release-a1b2c3
~~~

The main **/etc/nginx/nginx.conf** keeps a stable path and includes configs via symlink:

~~~nginx
worker_processes auto;
pid /run/nginx.pid;
error_log /var/log/nginx/error.log warn;

events {
    worker_connections 2048;
}

http {
    include /etc/nginx/mime.types;
    default_type application/octet-stream;

    include /etc/nginx/current/conf.d/*.conf;
}
~~~

Nginx always reads the main file at one fixed path. Only the **current** symlink pointing to the selected release changes. This ensures testing and reloading always target the exact same configuration path.

Certificates/private keys should be managed via separate secret mounts with strict permissions. Secrets do not need to be packaged inside each config release.

### 6.2. Record the Current Release Before Changing

Before activating a new release:

~~~bash
PREVIOUS_RELEASE="$(readlink -f /etc/nginx/current)"
printf '%s\n' "$PREVIOUS_RELEASE"
~~~

Save this value in deployment logs or release metadata. If the `current` symlink does not exist or points to an unexpected directory, halt deployment and inspect initial state.

### 6.3. Switch the Symlink Atomically

After copying the candidate into the new release directory and checking permissions:

~~~bash
NEW_RELEASE="/etc/nginx/releases/release-d4e5f6"
NEXT_LINK="/etc/nginx/current.next.$$"

ln -s "$NEW_RELEASE" "$NEXT_LINK"
mv -Tf "$NEXT_LINK" /etc/nginx/current
~~~

On Linux with GNU coreutils, **mv -T** replaces the target symlink with the new symlink; when source and destination reside on the same filesystem, the rename is atomic. Do not run this if **current** is a real directory instead of a symlink. Verify filesystem type and tools on the target OS before using.

After swapping the symlink, running Nginx workers keep the loaded in-memory config until reloaded. The next step is running **nginx -t** through the stable config path to validate the new candidate.

## 7. Validating on the Target Host Before Reload

CI cannot verify every production condition. The target host may have different certificates, modules, file permissions, mounts, or DNS.

Before reloading:

1. Confirm you are on the right host/Pod/container.
2. Identify the service binary and flags.
3. Verify version and modules.
4. Confirm artifact and checksum.
5. Check owner/group and read permissions.
6. Check certificates, private keys, and included files.
7. Check upstream hostnames/resolvers and config dependencies.
8. Run **nginx -t** with the exact binary, prefix, and main config file.
9. Review the diff/effective config per internal process.
10. Proceed to reload only when validation passes.

Example with systemd:

~~~bash
systemctl cat nginx
systemctl show nginx -p ExecStart -p ExecReload
/usr/sbin/nginx -t -c /etc/nginx/nginx.conf
~~~

If the service uses **-p**, **-c**, **-g**, or a custom binary, pass those exact flags when validating. Never assume `nginx` in PATH is the binary systemd runs.

## 8. Safe Reloading and Graceful Shutdown

### 8.1. How Does Reload Work?

When the Nginx master process receives the **HUP** signal, it validates the new config and attempts to open required files, listeners, and resources.

If the config is valid and applicable:

1. Master spawns new worker processes with the new config.
2. New workers begin accepting new connections.
3. Old workers stop accepting new connections and enter graceful shutdown.
4. Old workers finish in-flight requests/connections per graceful shutdown mechanics.
5. Once no active connections remain, old workers exit.

If the new config is invalid or cannot be applied, master writes an error to the error log and continues running the old config. That is why checking the error log after reloading is mandatory; sending HUP successfully does not guarantee the new config loaded.

### 8.2. Reload via systemd

If the unit supports reload:

~~~bash
sudo systemctl reload nginx
sudo systemctl status nginx --no-pager
sudo journalctl -u nginx -n 100 --no-pager
~~~

**systemctl reload** runs the **ExecReload** command defined in the unit. Check **systemctl cat nginx** to confirm the unit genuinely sends a reload signal to the master process.

You can also use:

~~~bash
sudo nginx -s reload
~~~

This sends HUP to the master process using the PID file specified in Nginx's configuration. Pass the exact binary, prefix, and config file when the PID file is not at the default location.

Do not substitute restart for reload in routine workflows if the goal is preserving active connections. Restarting stops master/workers and can drop connections depending on how the service is managed.

### 8.3. Reload in Containers

If the Nginx master is PID 1 inside the container:

~~~bash
docker compose exec -T nginx nginx -t
docker compose kill -s HUP nginx
docker compose logs --tail=100 nginx
~~~

The HUP signal asks Nginx master to reload configuration. Confirm the image entrypoint actually runs Nginx master in a way that receives signals. If a wrapper process fails to forward signals properly, fix the entrypoint or use the image's supported reload mechanism.

### 8.4. Long-Lived Connections Can Retain Old Workers

WebSockets, streaming responses, or active keepalive connections can keep old workers alive during draining. Reloading does not immediately migrate every connection to new workers.

You can set **worker_shutdown_timeout** in the main context to cap graceful shutdown duration, though remaining connections are closed once it expires. Choose a value based on traffic patterns and application needs; never set it too low if services use WebSockets or long streams.

## 9. Smoke Testing After Reload

After reloading, test externally against real hostnames and paths:

~~~bash
curl --fail --silent --show-error http://127.0.0.1/health
curl --fail --silent --show-error -H 'Host: app.example.com' http://127.0.0.1/api/version
~~~

For HTTPS, preserve hostname/SNI and verify certificates:

~~~bash
curl --fail --silent --show-error --resolve app.example.com:443:127.0.0.1 https://app.example.com/health
~~~

If the environment uses an internal CA, pass the trusted CA with **--cacert** instead of disabling TLS verification. Never use **-k** for production smoke tests as it hides certificate errors.

Smoke tests should verify:

- Health endpoint through Nginx to backend.
- A representative route for each modified virtual host or location.
- Expected response status and contents.
- Host, scheme, and forwarded headers if apps depend on them.
- Redirect Locations and redirect hop count.
- TLS certificate/SNI.
- Upstream status and response times.
- Caching, WebSockets, gRPC, or rate limiting if changed in the release.

### 9.1. Inspect Logs and Metrics

After smoke tests, inspect:

~~~bash
sudo tail -n 100 /var/log/nginx/error.log
sudo tail -n 100 /var/log/nginx/access.log
~~~

Monitor:

- Unexpected spikes in 4xx/5xx.
- 502/503/504 from upstreams.
- Request time and upstream response time.
- New and old worker processes.
- Active connections and waiting connections.
- CPU, memory, file descriptors, and network.
- Load balancer health checks.
- Request distribution by virtual host/route.

Never log Authorization, Cookies, private keys, or sensitive headers just to verify a release.

## 10. Rollback When New Config Fails Checks

### 10.1. Case Where nginx -t Fails Before Reload

If the symlink switched to the candidate yet **nginx -t** fails, do not send HUP. Running workers continue using the previous in-memory config.

Restore the symlink to the prior release:

~~~bash
ROLLBACK_LINK="/etc/nginx/current.rollback.$$"

ln -s "$PREVIOUS_RELEASE" "$ROLLBACK_LINK"
mv -Tf "$ROLLBACK_LINK" /etc/nginx/current
/usr/sbin/nginx -t -c /etc/nginx/nginx.conf
~~~

Because the candidate was never reloaded, no reload is needed simply to keep old workers running. Once the symlink points back to the good release, re-verify the on-disk config and log the candidate's error.

### 10.2. Case Where Reload Succeeded Yet Smoke Test Fails

If the candidate passed **nginx -t** and reloaded, yet smoke tests fail, revert to the prior release and reload again:

~~~bash
ROLLBACK_LINK="/etc/nginx/current.rollback.$$"

ln -s "$PREVIOUS_RELEASE" "$ROLLBACK_LINK"
mv -Tf "$ROLLBACK_LINK" /etc/nginx/current

/usr/sbin/nginx -t -c /etc/nginx/nginx.conf
sudo systemctl reload nginx
~~~

After rollback, re-run smoke tests and read the error log. Never mark rollback complete merely because the symlink points to the old release; verify Nginx loaded the prior config and requests succeed.

### 10.3. Reload Failures May Not Return Command Errors

Nginx master can receive HUP, reject the new config, and keep serving the old config. The signaling command can exit 0 because the signal was delivered even though the new config failed to load.

Therefore combine:

- **nginx -t** prior to reload.
- Error log check immediately after reload.
- Smoke test confirming new behavior.
- Metrics and health checks.
- Rollback if checks fail.

Never rely solely on the exit code of **systemctl reload** or **nginx -s reload** as proof the new config is active.

### 10.4. Retain Old Releases During Observation

Never delete the previous release immediately after deploying. Keep at least the active release and one or more last-known-good releases per retention policy. Clean up old releases only after:

- The new release clears its observation window.
- No old workers still depend on previous on-disk config files.
- Rollback procedures have advanced to a newer release.
- Required artifacts and logs have been archived.

Rolling back Nginx config does not automatically undo database schema changes, backend API changes, or cache purges. Design backward-compatible changes and order releases so rolling back the proxy does not break application compatibility.

## 11. Multi-Host or Kubernetes Deployments

### 11.1. Multiple Nginx Instances Behind a Load Balancer

With multiple Nginx nodes, never deploy everywhere at once without observability. A safe rollout:

1. Pick one canary node.
2. Drain the node from the pool or reduce traffic per load balancer capabilities.
3. Stage the artifact and run **nginx -t**.
4. Reload and run smoke tests on that node.
5. Return the node to the pool once health checks pass.
6. Monitor error rates and latency.
7. Proceed in batches.
8. If the canary fails, roll back that node and halt the rollout.

When draining nodes, account for WebSockets and long-lived connections. The load balancer needs a drain window long enough to avoid severing active connections.

### 11.2. Kubernetes ConfigMap

Nginx does not automatically reload just because ConfigMap contents update inside a mounted volume. Kubernetes volume updates and Nginx config reloads are two separate actions.

A reproducible deployment approach:

- Create a new ConfigMap with a release-tagged name/version.
- Update the Pod template to reference the new ConfigMap.
- Trigger a rollout to create new Pods.
- Use readiness probes so new Pods enter the Service only once Nginx and backends are ready.
- Wait for **kubectl rollout status**.
- Keep old ConfigMaps so you can roll back the Deployment to the previous Pod template.

If using a sidecar or controller that sends HUP on ConfigMap changes, verify its file-watching mechanism and parse-error handling. Never assume a ConfigMap update means Nginx has loaded the new configuration.

### 11.3. Keep Rollouts and Rollbacks Synchronized

Across multiple replicas, record the release ID on each Pod/node. If some nodes run the new version while others run the old version, behavior varies by request routing. Verify version headers or internal endpoints in staging to identify each replica; avoid leaking internal debug info in public production responses.

## 12. Hands-on Lab: Deploying, Reloading, and Rolling Back With Docker Compose

The lab sets up one backend and one Nginx proxy. The proxy config includes a `/health` endpoint forwarded to the backend and a `/version` endpoint to identify the active release.

### 12.1. Create the Directory Structure

~~~text
nginx-safe-reload-lab/
  compose.yaml
  backend.conf
  conf.d/
    default.conf
  releases/
    proxy-v1.conf
    proxy-v2.conf
    proxy-bad.conf
~~~

### 12.2. File compose.yaml

~~~yaml
services:
  app:
    image: nginx:stable-alpine
    volumes:
      - ./backend.conf:/etc/nginx/conf.d/default.conf:ro
    expose:
      - "8080"

  nginx:
    image: nginx:stable-alpine
    depends_on:
      - app
    ports:
      - "8080:80"
    volumes:
      - ./conf.d:/etc/nginx/conf.d:ro
~~~

In the lab, both containers use the same image tag for simplicity. In real workflows, pin image version/digest and ensure the image contains production-matching modules. The **conf.d** folder is mounted at directory level read-only inside the container; you edit files on the host and send HUP to Nginx.

On Windows, run this lab from the WSL2 Linux filesystem so copy/rename operations and bind mounts behave close to Linux CI environments. Verify Docker Desktop shares the directory properly; if host file edits do not appear inside the container, inspect bind mounts before blaming reload.

### 12.3. File backend.conf

~~~nginx
server {
    listen 8080;
    server_name _;

    default_type text/plain;

    location = /health {
        return 200 "backend=ready\n";
    }

    location / {
        return 200 "backend=ok\n";
    }
}
~~~

### 12.4. Release v1: releases/proxy-v1.conf

~~~nginx
upstream app_backend {
    server app:8080;
}

server {
    listen 80;
    server_name _;

    proxy_set_header Host $host;
    proxy_set_header X-Forwarded-Proto $scheme;

    location = /health {
        proxy_pass http://app_backend/health;
    }

    location = /version {
        default_type text/plain;
        return 200 "proxy-config=v1\n";
    }

    location / {
        proxy_pass http://app_backend;
    }
}
~~~

### 12.5. Release v2: releases/proxy-v2.conf

Create a new release by changing the version response so reloads can be verified:

~~~nginx
upstream app_backend {
    server app:8080;
}

server {
    listen 80;
    server_name _;

    proxy_set_header Host $host;
    proxy_set_header X-Forwarded-Proto $scheme;

    location = /health {
        proxy_pass http://app_backend/health;
    }

    location = /version {
        default_type text/plain;
        return 200 "proxy-config=v2\n";
    }

    location / {
        proxy_pass http://app_backend;
    }
}
~~~

### 12.6. Functionally Broken Release: releases/proxy-bad.conf

This release is syntactically valid yet intentionally returns 503 on the health endpoint. It demonstrates the difference between syntax testing and smoke testing:

~~~nginx
upstream app_backend {
    server app:8080;
}

server {
    listen 80;
    server_name _;

    proxy_set_header Host $host;
    proxy_set_header X-Forwarded-Proto $scheme;

    location = /health {
        return 503 "not-ready\n";
    }

    location = /version {
        default_type text/plain;
        return 200 "proxy-config=bad\n";
    }

    location / {
        proxy_pass http://app_backend;
    }
}
~~~

### 12.7. Start Release v1

Set v1 as the initial config:

~~~bash
cp releases/proxy-v1.conf conf.d/default.conf
docker compose config
docker compose up -d
docker compose ps
~~~

Wait for the backend to become ready before probing through the proxy. For example, the loop below retries up to 20 times, one second apart:

~~~bash
for attempt in $(seq 1 20); do if curl --fail --silent http://127.0.0.1:8080/health >/dev/null; then break; fi; sleep 1; done
~~~

Validate syntax inside the container:

~~~bash
docker compose exec -T nginx nginx -t
~~~

Wait for backend readiness and run smoke tests:

~~~bash
curl --fail --silent --show-error http://127.0.0.1:8080/health
curl --fail --silent --show-error http://127.0.0.1:8080/version
~~~

Expected output:

~~~text
backend=ready
proxy-config=v1
~~~

Save the working release for rollback:

~~~bash
cp conf.d/default.conf releases/last-known-good.conf
~~~

### 12.8. Deploy v2 via Atomic File Replacement

Create a temporary file in the same directory as the destination and rename it:

~~~bash
cp releases/proxy-v2.conf conf.d/default.conf.next
mv -f conf.d/default.conf.next conf.d/default.conf
~~~

Because source and destination are in the same directory, on filesystems supporting atomic renames Nginx never sees a half-written file. Then test and reload:

~~~bash
docker compose exec -T nginx nginx -t
docker compose kill -s HUP nginx
docker compose logs --tail=50 nginx
~~~

Verify:

~~~bash
curl --fail --silent --show-error http://127.0.0.1:8080/health
curl --fail --silent --show-error http://127.0.0.1:8080/version
~~~

Version must be **proxy-config=v2** and health must be **backend=ready**. If version still reports v1, check the HUP signal, file mounts, and error log.

Once v2 passes smoke tests, update last-known-good so the upcoming rollback reverts to v2:

~~~bash
cp conf.d/default.conf releases/last-known-good.conf
~~~

### 12.9. Deploy a Runtime-Broken Release

Replace the config with the functionally broken release:

~~~bash
cp releases/proxy-bad.conf conf.d/default.conf.next
mv -f conf.d/default.conf.next conf.d/default.conf
docker compose exec -T nginx nginx -t
~~~

**nginx -t** is expected to succeed because syntax is valid. Send HUP:

~~~bash
docker compose kill -s HUP nginx
~~~

The health smoke test must fail. Wrap the command in a conditional so the shell proceeds to rollback:

~~~bash
if curl --fail --silent --show-error http://127.0.0.1:8080/health; then echo "Unexpected: health check passed"; exit 1; else echo "Expected: smoke test detected HTTP 503"; fi
~~~

Record status 503. This illustrates why syntax testing can never replace behavioral testing.

### 12.10. Roll Back to v2

Restore the saved last-known-good release:

~~~bash
cp releases/last-known-good.conf conf.d/default.conf.rollback
mv -f conf.d/default.conf.rollback conf.d/default.conf
docker compose exec -T nginx nginx -t
docker compose kill -s HUP nginx
~~~

Re-run smoke tests:

~~~bash
curl --fail --silent --show-error http://127.0.0.1:8080/health
curl --fail --silent --show-error http://127.0.0.1:8080/version
~~~

Expected output:

~~~text
backend=ready
proxy-config=v2
~~~

Record release ID, rollback reason, timestamp, test results, and relevant logs. After finishing the lab, stop containers:

~~~bash
docker compose down
~~~

Config and release files on the host remain intact.

## 13. Common Pitfalls in Deployment Pipelines

| Symptom | Possible Cause | How to Handle |
|---|---|---|
| CI passes yet production `nginx -t` fails | Different binary/modules, missing certs, wrong mounts or permissions | Test in matching image and run `nginx -t` on target host |
| `nginx -t` passes yet upstream returns 502 | Backend unreachable, DNS or port mismatch | Run integration tests and check network/upstream |
| Reload command succeeds yet routes stay old | HUP delivered but master rejected config or mounted file wasn't updated | Read error log, inspect effective config, smoke test version |
| Reload keeps old WebSockets open long | Old workers gracefully draining long-lived connections | Monitor old workers, pick suitable `worker_shutdown_timeout` |
| Rolled back symlink yet Nginx serves new release | Forgot to reload again after candidate had already loaded | Validate old release, reload, and run smoke tests |
| ConfigMap updated yet Nginx unchanged | Nginx doesn't auto-reload on volume updates | Use rollouts or controlled signal controllers |
| Smoke test gets 200 yet routes to wrong backend | Asserting only HTTP status | Assert body/headers, upstream identity, and Host |
| Artifact differs from tested content | Manual file copy or post-CI edit | Deploy immutable artifacts and verify checksums |
| Nginx cannot read private key | Wrong owner/group/mount/permissions | Fix secret mount and least-privilege permissions; never loosen arbitrarily |
| Some nodes run different versions | Rollout halted partway or node failed | Track release ID per node and complete/roll back batch |

## 14. Pre- and Post-Deployment Checklist

### Pre-Deployment

- [ ] Changes are committed and peer-reviewed.
- [ ] Nginx image/binary version and modules match target environment.
- [ ] `nginx -t` passes in CI.
- [ ] Integration and smoke tests pass.
- [ ] Artifact has release ID and checksum.
- [ ] Certificates/secrets are mounted from secure sources.
- [ ] Prior release is preserved for rollback.
- [ ] Health checks and rollback criteria are explicitly defined.
- [ ] Impact on WebSockets, streaming, and long-lived connections is assessed.
- [ ] Canary/batch rollout plan exists for multi-node deployments.

### Post-Reload

- [ ] Reload command targeted the exact master process.
- [ ] Error log shows no parse or file-open errors.
- [ ] Smoke tests meet expected statuses and contents.
- [ ] Host, scheme, redirects, and TLS work properly.
- [ ] Upstream health and response times are normal.
- [ ] Error rate, latency, CPU, memory, and connections are stable.
- [ ] Active release ID is recorded.
- [ ] Rollback remains available throughout the observation window.

## 15. Extension Exercises

### Exercise A: Add a Virtual Host to the Pipeline

Add **api.example.test** with its own upstream. Write smoke tests confirming the Host header selects the right virtual host and the route reaches the right backend. Validate the config in the production-matching image.

### Exercise B: Test a Syntax Error Before Reload

Create a candidate containing a nonexistent directive. Stage the candidate into the test config path, run **nginx -t**, and record the error. Verify HUP is never sent when syntax validation fails and the running config keeps serving requests.

### Exercise C: Rollback After a Functional Failure

Create a syntactically valid candidate that returns 503 on the health endpoint. Reload the candidate, run smoke tests, identify the failure criterion, and roll back to the good release. Record time to detect and time to recover.

### Exercise D: Canary Deployment

Simulate two Nginx instances sharing the same backend. Update one instance first, verify via the version endpoint, and only then update the second instance. If the canary fails, keep the old instance serving traffic and roll back the canary node.

### Exercise E: Long-Lived Connections

Create a WebSocket or streaming endpoint in the test environment. Reload Nginx while a connection is open and observe old workers. Test an appropriate `worker_shutdown_timeout` value, recording its impact on connections and drain time.

## 16. Completion Criteria

- Describe the lifecycle from commit to release.
- Validate configurations using the exact Nginx version and modules.
- Distinguish syntax checks from integration/smoke tests.
- Build versioned artifacts with checksums.
- Explain how to activate releases safely.
- Explain HUP, graceful reload, and old workers.
- Perform reloads via systemd or containers.
- Verify post-reload responses using smoke tests.
- Identify cases where the reload command succeeds yet the config fails to load.
- Roll back when syntax checks or smoke tests fail.
- Know how to perform canary rollouts across multiple nodes and rollouts with Kubernetes ConfigMaps.
- Record release IDs, test results, logs, and rollback reasons.

## 17. Self-Check Questions

1. Why isn't `nginx -t` sufficient to prove a new configuration works?
2. Why must CI use the exact same Nginx version and modules as production?
3. How do immutable artifacts and checksums aid rollback?
4. Why run `nginx -t` again on the target host after copying the artifact?
5. What does the Nginx master process do upon receiving HUP?
6. How do old workers handle active connections after a graceful reload?
7. Why can a reload command exit successfully even when Nginx rejects the new config?
8. What should be checked after reloading besides process status?
9. When do you need to roll back the symlink/file pointer and when do you need to reload again?
10. Why doesn't a ConfigMap update automatically reload Nginx?
11. How do WebSockets and streaming affect old worker drain times?
12. Why retain the previous release during the observation window?
13. Across multiple nodes, how do canary rollouts reduce risk?

Safe Nginx deployment connects configuration validation, functional testing, versioned artifacts, graceful reloading, and post-deployment smoke testing. Keeping the prior good release ready and verifying live behavior after reload lets operations teams catch faults early, roll back deterministically, and maintain service continuity during configuration changes.
