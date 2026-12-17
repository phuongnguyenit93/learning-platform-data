# Validating Configuration in CI Before Deployment

## 1. Why Validate Nginx Configuration in CI?

Nginx typically sits at the first point of entry for application requests. A minor error in `nginx.conf`, a virtual host, `location`, `upstream`, TLS, or an `include` file can prevent Nginx from starting, prevent it from reloading, or route requests to the wrong backend. If issues are only discovered after updating production servers, recovery takes longer and users may be impacted.

Continuous Integration (CI) enables validating configuration on every change before a configuration package reaches any deployment environment. A pipeline can check syntax, loading of dependent files, TLS certificates, required modules, and route behavior in a test environment.

This lesson belongs to the **Deployment** chapter of the `NETWORK_PROXY_NGINX` module. The module practices configuring Nginx as a web server and reverse proxy with virtual hosts, `location`, `upstream`, load balancing, and TLS/HTTPS; content extends to caching, WebSocket, gRPC, access control, rate limiting, logging, and troubleshooting errors in front of backends.

### Learning Objectives

After this lesson, you will be able to:

1. Design CI steps to validate Nginx configuration before deployment.
2. Run `nginx -t`, `nginx -T`, and `nginx -V` for their intended purposes.
3. Validate rendered configurations together with `include` files, certificates, and modules.
4. Use a container matching the production Nginx version for validation.
5. Add smoke tests for virtual hosts, static content, and reverse proxying.
6. Distinguish syntax validation from behavioral testing and runtime environment verification.
7. Protect private keys, secrets, and expanded configuration outputs in CI logs.
8. Deploy in a controlled manner, verify after reload, and roll back when needed.

## 2. What Should the Pipeline Check?

A well-structured pipeline typically divides checks into layers. Each layer catches a different class of errors.

| Check Layer | Objective | Examples |
|---|---|---|
| Change checks | Catch obvious issues before running Nginx | Valid YAML/JSON templates, secret scan, diff review |
| Config checks | Ensure Nginx can parse config and dependent files | `nginx -t` |
| Expanded config checks | Inspect content after processing `include` and directives | `nginx -T` in a protected environment |
| Compatibility checks | Ensure binary has required modules and version | `nginx -V`, image/version pinning |
| TLS checks | Ensure certificates and private keys can be loaded | Mount certificate fixtures or secret files |
| Behavioral checks | Send requests to live routes in a test environment | `curl`, verify status/headers/body |
| Integration checks | Verify Nginx reaches backends in test network | Backend service, DNS, ports, TLS/SNI |
| Deployment checks | Confirm reload and live endpoints after release | `nginx -t`, reload, health checks |

Not every change needs the entire heavyweight test suite. A header-only change might run config validation and relevant smoke tests. Changes to upstreams, TLS, rewrites, or access policies require corresponding integration tests.

### 2.1. Validate the Exact Final Configuration

Many systems generate configuration from templates or environment variables. CI must validate the **rendered file** that Nginx will actually read, not just the source template.

For example, a template might contain:

```nginx
upstream app_backend {
    server $BACKEND_HOST:$BACKEND_PORT;
}
```

After rendering, Nginx must receive the concrete configuration:

```nginx
upstream app_backend {
    server app.internal:8080;
}
```

If the template has a syntax error or an unsubstituted variable, only running `nginx -t` on the rendered file will catch the issue prior to deployment.

When using `envsubst`, restrict the list of substituted variables. Nginx also uses variables such as `$host`, `$remote_addr`, `$scheme`, `$request_uri`, and `$proxy_add_x_forwarded_for`. Broadly substituting all environment variables can accidentally erase or blank out Nginx variables.

Ensure the job installs `envsubst` (typically packaged in `gettext`/`gettext-base` depending on the image). Example rendering only two application-managed variables:

```bash
envsubst '$BACKEND_HOST $BACKEND_PORT' \
  < templates/upstream.conf.template \
  > build/nginx/conf.d/upstream.conf
```

After rendering, inspect the output file, check for leftover variables per project conventions, and run `nginx -t` on that exact build directory.

### 2.2. Validate All Dependent Files

Configuration can be syntactically valid yet miss an included file or certificate. The pipeline must provide the exact directory structure used in production:

- Main `nginx.conf`.
- Files in `conf.d/`, `sites-enabled/`, or project include directories.
- Proxy, TLS, security header, and logging snippets.
- `mime.types` or other referenced config files.
- Certificates, private keys, or TLS password files if referenced.
- Related `map`, `geo`, `upstream`, or resolver files.

Package configuration using the same path layout as the target runtime. If production uses `/etc/nginx/snippets/headers.conf`, the test container must have the file at that exact path or use a matching prefix.

## 3. Using nginx -t, nginx -T, and nginx -V

These three commands serve distinct purposes.

### 3.1. nginx -t: Configuration Validation

```bash
nginx -t
```

Nginx checks configuration syntax and attempts to open files referenced by config—such as includes, certificates, private keys, log paths, or auth files. If valid, it exits with a zero exit code and reports test success.

You can specify an explicit configuration file:

```bash
nginx -t -c /etc/nginx/nginx.conf
```

If using a custom prefix for a test configuration set:

```bash
nginx -t \
  -p /workspace/nginx-test/ \
  -c /workspace/nginx-test/nginx.conf
```

Relative paths in configuration must resolve properly against the prefix and include structure. Never run `nginx -t` against a different file than the one being deployed and treat that as validating the release.

`nginx -t` is the baseline gate for every configuration change. However, it does not prove requests will route properly, backends are available, firewalls are open, runtime DNS works, or applications return expected responses.

### 3.2. nginx -T: Inspect Expanded Configuration After Includes

```bash
nginx -T
```

`nginx -T` performs the same configuration check as `-t` while printing the complete configuration loaded by Nginx, including `include` files. This is useful for verifying which files were loaded, which directives were overridden, or whether a server/location block appears in the final config.

Output may contain internal paths, authentication details, sensitive headers, or values rendered from CI secrets. Never print raw `nginx -T` output to public job logs or widely accessible artifacts. When needed for debugging, write to a restricted-permission temp file, redact sensitive data per policy, and delete after use.

### 3.3. nginx -V: Confirm Version and Modules

```bash
nginx -V
```

This prints the Nginx version and build configure arguments. Use it to verify the binary includes modules required by the config—such as `http_ssl`, `http_v2`, `http_realip`, `http_stub_status`, or custom organization modules.

A configuration might validate on a developer machine yet fail in production if the binary differs in version or lacks a module. CI should use an image/package matching production, including edition and custom modules if applicable.

### 3.4. Checking Exit Codes and Warnings

The pipeline must halt if `nginx -t` exits non-zero. Beyond fatal errors, inspect warnings such as duplicate server names, deprecated directives, or ignored settings. Some warnings do not fail `nginx -t`, yet can route requests to an unintended virtual host.

Do not just grep for `successful` in stdout; check the process exit code and inspect stderr. In shell CI scripts, enable fail-on-error mode or explicitly check exit codes so the pipeline never continues deploying after a failed validation step.

## 4. Validating Using Containers Matching Production

Containers let you run the exact Nginx binary and modules without installing Nginx directly on CI runners. Choose an image matching production's version, edition, and modules. Pin specific tags; environments needing strict reproducibility can pin image digests.

Example repository structure:

```text
deploy/
  nginx/
    nginx.conf
    conf.d/
    snippets/
ci/
  nginx-certs/
    test.crt
    test.key
```

`test.crt` and `test.key` are test certificates solely for CI, never production private keys.

### 4.1. Running nginx -t Inside the Image

Example on a Linux runner with Docker:

```bash
docker run --rm \
  -v "$PWD/deploy/nginx/nginx.conf:/etc/nginx/nginx.conf:ro" \
  -v "$PWD/deploy/nginx/conf.d:/etc/nginx/conf.d:ro" \
  -v "$PWD/deploy/nginx/snippets:/etc/nginx/snippets:ro" \
  -v "$PWD/ci/nginx-certs:/etc/nginx/certs:ro" \
  nginx:1.28.0-alpine nginx -t
```

Replace `nginx:1.28.0-alpine` with your production image. If your config uses dynamic or custom-compiled modules, the test image must also install and load those exact modules.

Volumes are mounted read-only so Nginx cannot modify configuration during the job. If configuration references additional include paths, log files, `mime.types`, DH parameters, or secret files, mount them matching the live layout.

If configuration uses static upstream hostnames, the job must be able to resolve those names. You can run the container in a test network with matching service aliases or provide DNS/hosts fixtures. `nginx -t` may need to resolve hostnames when loading config, though it does not connect to backend ports; integration tests verify live connectivity.

### 4.2. Certificates and Private Keys in CI

If TLS configuration references certificates/keys, files must exist and be readable in the test environment. Two common approaches:

- Use self-generated test certificates with no production value to validate syntax, paths, and key/certificate pairs.
- Use CI secret/file variables to supply real certificates when validating deployment certificates; restrict job permissions, avoid printing contents, skip storing artifacts, and clean up files afterward.

Never commit production private keys to repositories. Never use test certificates to conclude production certificates are unexpired, match hostnames, have valid chains, or were freshly issued. Those checks must run separately on the actual deployment certificates.

### 4.3. Upstream Hostnames in Test Containers

If an upstream declares a static hostname like `server backend:8080;`, Nginx may need to resolve the name while loading configuration. Running `nginx -t` in a container outside a test network can fail because `backend` is unknown, even though production DNS resolves it.

To test properly, run the test container on the same Docker network as a mock backend or supply matching test DNS/hosts entries. Never replace a production hostname with a fake address inside a release just to make CI green; build dedicated test config or provision matching service names on the test network.

## 5. Organizing CI Pipeline Steps

A clean pipeline can include these jobs:

1. **Render:** generate final configuration from templates and non-sensitive environment variables.
2. **Config test:** run `nginx -t` with the exact binary/version and dependent files.
3. **Static review:** check warnings, secrets, includes, and route changes.
4. **Integration test:** start Nginx alongside a mock backend in a test network.
5. **Smoke test:** send requests with proper `Host` headers and verify status, headers, redirects, and bodies.
6. **Package:** bundle the tested configuration into a versioned/checksummed artifact.
7. **Deploy gate:** enforce approval conditions per release policy.
8. **Post-deploy check:** validate config on the target machine, reload, and verify live endpoints.

Independent jobs can run in parallel, but deployment must never proceed if config tests or integration tests fail. The deployed artifact must be the exact tested content; never re-render from a different variable set after CI passes without re-running validation.
## 6. Example GitLab CI Config Validation Job

The following example uses an Nginx image matching the production version. Config directories are copied into standard container paths so absolute paths and include files behave as in production.

```yaml
stages:
  - validate

nginx-config-test:
  stage: validate
  image:
    name: nginx:1.28.0-alpine
    entrypoint: [""]
  services:
    - name: nginx:1.28.0-alpine
      alias: backend
  script:
    - mkdir -p /etc/nginx/conf.d /etc/nginx/snippets /etc/nginx/certs
    - cp deploy/nginx/nginx.conf /etc/nginx/nginx.conf
    - cp -R deploy/nginx/conf.d/. /etc/nginx/conf.d/
    - cp -R deploy/nginx/snippets/. /etc/nginx/snippets/
    - cp -R ci/nginx-certs/. /etc/nginx/certs/
    - nginx -v
    - nginx -V
    - nginx -t
```

Adjust paths to fit your repository. The `backend` service provides the `backend` hostname on the CI network so static upstreams resolve; swap in an image/service fixture suited to your app if needed. If your project lacks snippets or TLS, omit those copies. If production runs a custom image, use that exact image in the job instead of substituting the default Nginx image.

This job serves as a gate: only when `nginx -t` succeeds can the pipeline advance. You can add rules so it runs when Nginx directories or templates change; however, changes to shared snippets must trigger validation for all virtual hosts including them.

### 6.1. Safely Inspecting Expanded Configuration

When needing to inspect the full loaded configuration:

```bash
nginx -T > /tmp/nginx-expanded.conf 2>&1
```

Never print this file to console or upload it as a default artifact. When debugging, restrict read permissions, retain briefly, and delete after analysis. Run `nginx -T` only in manual or maintainer-restricted jobs.

### 6.2. Supplying Test Certificates to Jobs

If `nginx.conf` references `/etc/nginx/certs/site.crt` and `/etc/nginx/certs/site.key`, place test certificates under `ci/nginx-certs/` with matching filenames. Test certificates should include SANs matching the test hostname if integration tests validate TLS.

When using CI file variables, copy files into a temp directory with restricted permissions before running Nginx. Never echo variables containing private keys, never enable shell tracing on secret-handling steps, and delete files once the job finishes.

`nginx -t` checks that Nginx can load certificates and private keys, yet does not replace verifying expiry, SAN/hostname, and chain trust. You can check expiry with:

```bash
openssl x509 -in ci/nginx-certs/test.crt -noout -dates -subject -ext subjectAltName
openssl x509 -in ci/nginx-certs/test.crt -checkend 0 -noout
```

At deployment time, run equivalent checks on the actual certificates being deployed. Never store production private keys in repositories, logs, or artifacts; supply them only via restricted secret stores/file variables.

## 7. Integration Testing and Smoke Testing

`nginx -t` confirms Nginx can load configuration. It does not confirm backends are listening, routes return expected payloads, `Host` headers match the right virtual host, or proxy headers propagate correctly. Those behaviors must be tested with Nginx running.

### 7.1. Running Nginx with a Test Backend

You can use Docker Compose to spin up an isolated test network. Example structure:

```text
ci/
  compose.nginx.yml
  backend/
    index.html
    api/
      health
```

The mock backend serves static files from `ci/backend/`. Test Nginx configuration points its upstream to the backend service hostname on the Compose network.

Minimal route configuration compatible with the backend fixture:

```nginx
upstream app_backend {
    server backend:80;
}

server {
    listen 80;
    server_name app.example.test;

    location = /healthz {
        default_type text/plain;
        return 200 "edge ok\n";
    }

    location /api/ {
        proxy_pass http://app_backend;
    }
}
```

The backend fixture needs `ci/backend/api/health`. When Nginx receives `/api/health`, the request is proxied to the `backend` service on the same Compose network.

Abbreviated Compose file:

```yaml
services:
  backend:
    image: nginx:1.28.0-alpine
    volumes:
      - ./backend:/usr/share/nginx/html:ro
    networks:
      - nginx-test

  edge:
    image: nginx:1.28.0-alpine
    ports:
      - "127.0.0.1:18080:80"
    volumes:
      - ../deploy/nginx/nginx.conf:/etc/nginx/nginx.conf:ro
      - ../deploy/nginx/conf.d:/etc/nginx/conf.d:ro
      - ../deploy/nginx/snippets:/etc/nginx/snippets:ro
    depends_on:
      - backend
    networks:
      - nginx-test

networks:
  nginx-test:
```

Volume paths in Compose are relative to the directory containing the Compose file. Adjust them to match your actual layout. If Nginx config references certificates or other dependent files, mount those directories as well. The Nginx backend here is merely a basic HTTP fixture and does not fully represent production applications.

When testing HTTPS, add port 443 mapping and mount the test certificate directory into `edge`. Do not expose test ports on all runner interfaces; keep loopback binding like the HTTP port example.

### 7.2. Sending Requests with the Right Virtual Host

Start the stack:

```bash
docker compose -f ci/compose.nginx.yml up -d --wait
```

Verify the Nginx-served endpoint and proxied route:

```bash
curl --fail --silent --show-error \
  -H 'Host: app.example.test' \
  http://127.0.0.1:18080/healthz

curl --fail --silent --show-error \
  -H 'Host: app.example.test' \
  http://127.0.0.1:18080/api/health
```

Verify additional behaviors relevant to your change:

- HTTP redirects to HTTPS with expected status and `Location`.
- Virtual host selection via the `Host` header.
- Static content returns expected MIME types and cache headers.
- Reverse proxy forwards proper `Host`, `X-Real-IP`, `X-Forwarded-For`, and `X-Forwarded-Proto`.
- Disallowed routes return 403/404 per policy.
- WebSocket upgrade or gRPC only when supported by modules and test backends.
- TLS certificate matches hostname, chain is trusted, and handshake succeeds.

Finish testing and tear down containers/networks:

```bash
docker compose -f ci/compose.nginx.yml down --remove-orphans
```

Use dedicated fixtures and networks for CI. Never point smoke tests at live production backends unless governed by a controlled testing process.

### 7.3. Testing TLS with SNI

When testing HTTPS over loopback, use `curl --resolve` to send the exact hostname/SNI to the test address:

```bash
curl --fail --silent --show-error \
  --resolve app.example.test:443:127.0.0.1 \
  --cacert ci/nginx-certs/test-ca.crt \
  https://app.example.test/healthz
```

This tests the TLS connection and verifies the certificate against the test CA. Do not use `-k` in certificate verification tests because it bypasses certificate validation. If you only want to test an HTTPS route and intentionally skip trust chain validation, explicitly document that limitation in test results.
## 8. Pre-Deployment Verification on Target Hosts

CI running in containers lacks full production context. Before reloading on target machines, verify the right artifact and live environment dependencies.

Recommended sequence:

1. Download the exact CI-verified artifact and verify its checksum/version.
2. Place config into a new release directory without overwriting the active config immediately.
3. Provision certificates, private keys, include files, and secrets per target host management.
4. Run `nginx -t -c` against the new release config file and right prefix.
5. Inspect config diff and file permissions.
6. Switch the active config path to the new release using your organization's atomic/standardized mechanism.
7. Trigger reload via the service manager or master process.
8. Call health endpoints and post-release smoke tests.
9. Monitor error logs, access logs, upstream status, and metrics after reload.

Example validation and reload on a target host:

```bash
sudo nginx -t -c /etc/nginx/nginx.conf
sudo systemctl reload nginx
sudo systemctl is-active nginx
```

If the system does not use `systemd`, use the platform's corresponding reload mechanism. Only reload after config validation succeeds. Reloading Nginx typically spawns new workers with the new configuration while letting old workers finish in-flight requests; monitor the service and logs to confirm reload succeeded.

### 8.1. Immutable Artifacts

A common pitfall is having CI test one configuration while deployment re-renders the template with different variables. When that happens, the deployed content was never tested.

To prevent this:

- Package rendered config files into a versioned/checksummed artifact.
- Promote the same artifact across staging and production.
- Inject secrets/certificates at deploy time only when policy forbids storing them in artifacts; still test structure with fixtures and test live files on target hosts before reloading.
- Record Nginx version, image digest, and config commit alongside the release.
- Never manually edit files inside an artifact after CI passes.

## 9. Rolling Back When New Configuration Fails

Configuration can pass `nginx -t` yet break runtime behavior after reload—such as picking the wrong virtual host, proxying the wrong URI, adding incompatible headers, or setting timeouts too short.

Prepare rollback before deploying:

- Retain the previous configuration/release.
- Record the active artifact's checksum and version.
- Know how to restore symlinks or active config to the old release.
- Define health checks and rollback thresholds.
- Ensure the old release's certificates and secrets remain valid.
- Log changes to investigate after recovery.

If the new release causes errors, switch back to the old config, run `nginx -t` against the old config, then reload. Re-verify endpoints and upstreams after rolling back. Do not delete old releases immediately after deploy; keep them per retention policy for rapid recovery.

If `nginx -t` fails on the target host before reloading, abort deployment and retain the current active configuration. If reload succeeded yet smoke tests fail, roll back per the prepared procedure and re-verify service health.

### 9.1. Example Release Using Versioned Directories

One approach keeps each configuration version in its own directory with a symlink pointing to the active release:

```text
/etc/nginx/releases/
  2026-12-06T120000/
  2026-12-06T140000/
/etc/nginx/current -> /etc/nginx/releases/2026-12-06T120000/
```

The deployment sequence must align with Nginx's actual paths:

1. Create a new release directory and copy the artifact.
2. Place certificates/secrets and set required file permissions.
3. Validate the new release configuration using the exact prefix.
4. Switch the `current` symlink to the new release atomically on the same filesystem.
5. Reload Nginx and run health checks.
6. If smoke tests fail, switch the symlink back to the old release, validate, and reload again.

Never switch symlinks without checking paths, permissions, and dependent files. If Nginx uses absolute paths outside the release directory, ensure those files are also versioned or compatible across releases.
## 10. Common CI Failures and Troubleshooting

| Symptom | Possible Cause | Investigation Steps |
|---|---|---|
| `nginx: [emerg] unknown directive` | Test image lacks module or differs from production binary | Compare `nginx -V` and image digests |
| `could not open ... include file` | Missing file or wrong mount path | Check directory layout and include paths |
| `cannot load certificate` | Certificate missing, wrong permissions, or invalid format | Mount right file; check PEM format and read permissions |
| `private key does not match public key` | Certificate and private key do not form a pair | Regenerate fixture or load matching secret pair |
| `host not found in upstream` | Upstream DNS/service name missing in test network | Spin up backend service or DNS fixture |
| Tests pass but route returns 404 | Config test only checks syntax | Add integration/smoke tests for URI and `Host` |
| Tests pass but production fails reload | Target host lacks secret, module, or dependent file | Run validation on target host before reloading |
| Pipeline leaks sensitive config | Printed `nginx -T` output or enabled shell tracing | Disable tracing, restrict logs/artifacts, delete temp files |
| CI runs newer image than production | Floating tag or unpinned version | Pin exact version or matching digest |
| Smoke test fails to resolve backend | Containers on different networks or wrong DNS | Use matching Compose network and service aliases |
| Requests slow after reload | Timeout, upstream, or buffering changed | Inspect access logs, upstream timings, and error logs |

### 10.1. Separating Config Errors from Runtime Errors

- Syntax, context, missing includes, and unreadable certificates/keys usually surface during `nginx -t`.
- DNS issues, network routing, firewalls, non-listening backends, or wrong application responses require runtime testing.
- Hostname/SNI, chain, or client trust issues require TLS testing with the exact hostname and CA.
- Performance issues appearing only under load require load testing and monitoring latency/CPU/connections—not `nginx -t`.

When a pipeline fails, preserve exit codes and necessary logs without storing secret contents. Report clearly which step failed so the author knows whether to inspect config, images, test networks, or the deployment environment.

## 11. Self-Check Exercises

1. **Final configuration:** Why must CI validate the rendered file rather than only the template?  
   **Answer:** Nginx loads the rendered output; templates can have unsubstituted variables or broken rendering, and Nginx variables like `$host` must not be stripped by `envsubst`.

2. **nginx -t:** What does this command confirm?  
   **Answer:** Syntax, contexts, and ability to open referenced dependent files; it does not prove backends work or routes return the expected content.

3. **nginx -T:** Why protect its output?  
   **Answer:** Expanded configuration can expose internal details, secret values, or sensitive paths.

4. **nginx -V:** When should you inspect it?  
   **Answer:** When configuration uses modules or you need to confirm version/build flags match production.

5. **Containers:** Why use an image matching production?  
   **Answer:** Binary, modules, version, and parser behavior must match the target runtime.

6. **Certificates:** Why can CI use test certificates?  
   **Answer:** To check paths, read permissions, and certificate/key pairing without putting production private keys in repositories; real certificates still need verification at deploy time.

7. **Upstream DNS:** Why might a test container report `host not found`?  
   **Answer:** The container lacks access to the DNS/network defining the upstream hostname; spin up matching services or DNS fixtures.

8. **Smoke tests:** Why is config validation insufficient on its own?  
   **Answer:** Only sending real requests verifies virtual hosts, routes, headers, backends, and actual responses.

9. **Artifacts:** Why avoid re-rendering configuration with different variables after CI?  
   **Answer:** The deployed config diverges from tested content and is no longer verified.

10. **Rollback:** If `nginx -t` passes yet post-reload health checks fail, what should you do?  
    **Answer:** Restore the previous release, validate the old config, reload, and verify endpoints/backends.

## 12. Checklist and Official References

Before approving an Nginx deployment, verify:

- [ ] CI validates the rendered configuration file.
- [ ] `envsubst` substitutes only designated app variables; Nginx variables remain intact.
- [ ] All `include` files and dependent paths are present.
- [ ] Jobs use the Nginx version, edition, and modules matching production.
- [ ] `nginx -t` succeeds and the pipeline checks its exit code.
- [ ] Warnings about duplicate server names or deprecated directives have been reviewed.
- [ ] `nginx -T` runs only in protected jobs; output is not public.
- [ ] Test certificates/keys are readable; production private keys never enter repositories or artifacts.
- [ ] Upstream hostnames resolve within the test network.
- [ ] Smoke tests verify `Host` headers, routes, statuses, redirects, and expected responses.
- [ ] TLS tests use exact hostnames/SNI and CAs when verifying trust.
- [ ] The tested artifact stays unchanged through staging and production.
- [ ] Target hosts run config validation with live files and secrets before reloading.
- [ ] Post-deploy health checks and explicit rollback criteria are defined.
- [ ] The previous release remains ready for recovery.
- [ ] CI logs contain no tokens, private keys, or sensitive config contents.

Official references:

- [Nginx — Command-line parameters](https://nginx.org/en/docs/switches.html): `-t`, `-T`, `-c`, `-p`, and `-V` options.
- [Nginx — Beginner’s Guide](https://nginx.org/en/docs/beginners_guide.html): configuration structure, validation, and reload.
- [Nginx — ngx_http_core_module](https://nginx.org/en/docs/http/ngx_http_core_module.html): core directives and contexts.
- [Nginx — Configuring HTTPS servers](https://nginx.org/en/docs/http/configuring_https_servers.html): certificates, private keys, and TLS configuration.
- [Docker — Compose networking](https://docs.docker.com/compose/how-tos/networking/): service names and DNS on Compose networks.
- [GitLab CI/CD YAML syntax](https://docs.gitlab.com/ci/yaml/): job, image, stage, and script configuration.

**Key takeaway:** CI must validate the exact final configuration using the binary and modules matching production. `nginx -t` is the syntax and dependency gate; smoke tests verify routing and backends. Keep artifacts immutable, protect secrets, re-validate on target hosts before reloading, and prepare rollback before releasing.
