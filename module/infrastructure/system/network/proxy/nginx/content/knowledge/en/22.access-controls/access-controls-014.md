# WAF Modules, Update Workflows, and Compatibility Checks

## 1. Where Does a WAF Sit in an Nginx Architecture?

In the **NETWORK_PROXY_NGINX** module, Nginx can serve as a web server, reverse proxy, virtual host/location router, upstream forwarder, load balancer, and TLS/HTTPS terminator. When Nginx sits in front of web applications, a Web Application Firewall (WAF) module can inspect HTTP requests/responses to detect attack patterns and enforce policies before requests reach backends.

Within the same system, Nginx can also handle caching, WebSocket, and gRPC while applying access controls, rate limiting, logging, and error diagnostics. A WAF adds an HTTP content inspection layer ahead of upstreams; each route still must be configured so matching protective controls apply together.

A WAF focuses on application traffic semantics such as URIs, query strings, headers, cookies, and request bodies. It can detect indicators like injection, cross-site scripting, traversal, or protocol anomalies according to loaded rule sets.

```text
Client
  |
  | HTTPS
  v
NGINX
  |
  +---- TLS termination
  |
  +---- Virtual host / location
  |
  +---- WAF module + rule set
  |         |
  |         +---- Allow / log
  |         |
  |         +---- Block
  |
  v
Application upstream
  |
  v
Database / internal services
```

Nginx does not automatically become a WAF simply by acting as a reverse proxy. A WAF module and an appropriate rule set are required. Common options include ModSecurity v3 paired with the Nginx connector and OWASP Core Rule Set (CRS), or a commercial WAF solution supported by the vendor for your running Nginx version.

This lesson focuses on selecting modules, dynamic module loading, compatibility verification, ruleset management, staged rollouts, and rolling back when updates cause issues.

After this lesson, learners can:

1. Distinguish a WAF from network firewalls, reverse proxies, rate limiting, and authentication.
2. Describe where a WAF fits inside Nginx's request flow.
3. Identify the components of ModSecurity v3, the ModSecurity-nginx connector, and OWASP CRS.
4. Check Nginx version, build options, ABI, architecture, and dependencies before loading modules.
5. Configure dynamic modules in the main context and enable the WAF inside HTTP locations.
6. Deploy in `DetectionOnly` before switching to blocking mode.
7. Update pinned rulesets and test false positives and false negatives.
8. Design staging, canary, monitoring, and rollback workflows.
9. Inspect audit logs without exposing sensitive data.
10. Test the WAF with benign requests and simulated payloads in a lab environment.

## 2. What Problems Does a WAF Solve?

### 2.1. WAF Inspects HTTP at the Application Layer

Network firewalls normally filter connections by IP address, port, protocol, and connection state. A WAF can analyze HTTP content after Nginx decrypts TLS, including:

- URI paths and query strings.
- HTTP methods.
- Headers and cookies.
- Request bodies by `Content-Type`.
- Request sizes and structures.
- Data patterns indicating injection or exploit attempts.
- Certain protocol or encoding anomalies.

A WAF can block requests containing strings or structures matching rules. However, a WAF cannot guarantee an application has no vulnerabilities. Business logic, object-level access control, data validation, and application patching remain the responsibility of backend systems.

### 2.2. Distinguishing a WAF from Other Protection Layers

| Layer | Primary Question | Example |
| --- | --- | --- |
| Network firewall | Who may connect to this IP/port? | Allow only load balancer on port 443 |
| Reverse proxy | Where should the request be routed? | Select virtual host and upstream |
| WAF | Does the HTTP request violate security rules? | Detect XSS or SQL injection patterns |
| Authentication | Who is the caller? | Verify session or bearer token |
| Authorization | What may the caller do? | Check roles, tenants, and object permissions |
| Rate limiting | Does request frequency exceed thresholds? | Throttle requests per IP or key |
| Application validation | Is the data valid for business rules? | Check amount, ownership, and order state |

These layers complement each other. A request passing the WAF may still be unauthenticated or unauthorized to perform an action.

### 2.3. What Can a WAF Detect?

Depending on ruleset and configuration, a WAF can detect:

- SQL injection patterns.
- Cross-site scripting patterns.
- Local/remote file inclusion patterns.
- Path traversal.
- Protocol violations and malformed requests.
- Scanners or anomalous automation.
- Certain payloads related to command injection or deserialization.

Rules rely primarily on patterns and context rather than understanding the full semantics of every request. A valid application string can match an attack pattern and trigger a false positive.

### 2.4. What Are a WAF's Limitations?

- Cannot detect every attack variant or zero-day.
- Can be bypassed via encodings, parser differentials, or application logic.
- Can block legitimate requests if rules are overly broad.
- Does not replace framework, database, or application patches.
- Does not determine user permissions on individual records.
- Can increase CPU, memory, and latency when inspecting bodies or evaluating many rules.
- Does not protect traffic bypassing Nginx directly to backends.

A WAF is effective only when all protected paths traverse the gateway and rulesets are properly maintained.

## 3. Components of a WAF with Nginx

### 3.1. Nginx and Dynamic Modules

Nginx can compile modules statically at build time or load dynamic modules at startup. Dynamic modules package extra functionality as standalone files, yet modules must remain compatible with the Nginx binary.

A dynamic module is typically loaded with:

```nginx
load_module modules/ngx_http_modsecurity_module.so;
```

The `load_module` directive belongs in the **main context**, outside `events` and `http`. Relative paths resolve against the Nginx prefix; in production, use the exact module path provided by your package/build.

### 3.2. ModSecurity Engine

ModSecurity is a WAF engine. Version v3 is implemented as the `libmodsecurity` library, which can integrate into Nginx via a connector.

The engine is responsible for:

- Parsing requests and supported HTTP components.
- Evaluating rules.
- Maintaining transaction state and anomaly scores.
- Writing audit logs per policy.
- Returning detection/blocking outcomes per engine mode.

The Nginx connector passes request/response data between Nginx and the ModSecurity engine.

### 3.3. ModSecurity-nginx Connector

The **ModSecurity-nginx** connector integrates the ModSecurity v3 engine with Nginx. Once built and loaded, configurations can use directives such as:

```nginx
modsecurity on;
modsecurity_rules_file /etc/nginx/modsec/main.conf;
```

- **modsecurity on** enables WAF processing in the selected context.
- **modsecurity_rules_file** loads the ModSecurity configuration/rules file.

Connector and engine must be built/installed according to a compatibility matrix. Do not check only the Nginx version; verify connector version, `libmodsecurity`, compiler/runtime dependencies, and rulesets.

### 3.4. OWASP Core Rule Set

OWASP CRS is a general-purpose rule set for web applications. CRS is commonly paired with ModSecurity to detect prevalent attack classes.

CRS comprises setup configuration and a rules directory. Loading typically follows:

1. ModSecurity engine configuration file.
2. CRS setup file selecting paranoia level, anomaly thresholds, and options.
3. Required exclusion rule files.
4. CRS rule files.

Include order matters. Exclusions must be placed according to exclusion type and the documentation of the CRS version in use.

### 3.5. Commercial WAF Solutions

Some platforms provide dedicated WAFs for Nginx with vendor-managed policies, signatures, dashboards, and support matrices. For instance, NGINX App Protect WAF has its own installation and lifecycle.

Never mix packages, modules, or policies across different products without verified compatibility guidance. Always follow vendor documentation for exact Nginx version, OS, architecture, and release.

## 4. Compatibility Checks Before Installing Modules

### 4.1. Gathering Running Nginx Details

Before making changes, record:

```bash
nginx -v
nginx -V 2>&1
nginx -t
nginx -T
```

- **nginx -v**: Nginx version.
- **nginx -V**: version, compiler, and configure arguments.
- **nginx -t**: validates configuration and module loading.
- **nginx -T**: prints configuration after includes.

`nginx -T` output may contain internal paths, hostnames, and sensitive config details; review before sharing.

### 4.2. Checking Module Paths and Packages

Depending on distribution, dynamic modules may reside in:

- `/usr/lib/nginx/modules/`
- `/usr/lib64/nginx/modules/`
- `/etc/nginx/modules/`
- A `modules` directory under the Nginx prefix.

Never guess paths. Inspect the package manager, configure arguments, and documentation of installed packages.

For example, on Debian/Ubuntu inspect packages:

```bash
dpkg -l | grep -E 'nginx|modsecurity'
```

On RPM-based systems:

```bash
rpm -qa | grep -E 'nginx|modsecurity'
```

Use the exact command for your OS. Never mix Nginx packages from multiple repositories simultaneously without confirming shared build provenance.

### 4.3. Checking Version and ABI

Dynamic modules depend on the Nginx build. Cross-check:

| Factor | Why It Matters |
| --- | --- |
| Nginx version | API/module ABI can change across releases |
| Configure arguments | Certain build options alter module interfaces |
| Architecture | Module must match CPU architecture and binary format |
| Compiler/runtime | Module may depend on compiler or library ABI |
| Dynamic module compatibility | Must build with compatibility options supported by Nginx |
| Connector version | Must match Nginx API and ModSecurity engine |
| `libmodsecurity` version | Connector requires matching API and dependencies |
| OS/package source | Packages from different repositories may be incompatible |

The **--with-compat** option helps enable dynamic module compatibility across certain build configurations, yet does not guarantee a module works with every Nginx version or binary. The safest approach is building the module against the exact Nginx source version and configure arguments of the target binary, or installing module packages supplied by the same repository/vendor.

### 4.4. Inspecting the Module File

Before loading:

```bash
file /usr/lib/nginx/modules/ngx_http_modsecurity_module.so
ldd /usr/lib/nginx/modules/ngx_http_modsecurity_module.so
```

Adjust the path to match your host. Verify:

- File exists and is readable.
- File architecture matches the Nginx binary.
- All shared library dependencies resolve.
- Module was built from a compatible source/package.
- Module file was not replaced by an unverified build.

If `ldd` reports missing libraries, install the right dependencies from trusted sources or fix runtime library paths per package docs. Never download random `.so` files from the Internet and load them into production Nginx.

### 4.5. Checking Nginx Build Options

For self-built connectors, matching source and build configuration are required. General workflow:

```text
Running Nginx binary
       |
       +--> record version and configure arguments
       |
       v
Download matching Nginx source version
       |
       v
Prepare ModSecurity v3 and connector source
       |
       v
Configure with --with-compat and matching build options
       |
       v
Build dynamic module
       |
       v
Verify module binary/dependencies
       |
       v
Load in staging and run nginx -t
```

Illustrative build commands:

```bash
./configure --with-compat --add-dynamic-module=/src/ModSecurity-nginx
make modules
```

In practice, include all required configure arguments matching the target Nginx binary. Running only those two illustrative flags does not guarantee compatibility with an arbitrary Nginx package.

### 4.6. Incompatibility Symptoms

| Symptom | Possible Cause |
| --- | --- |
| `unknown directive load_module` | Nginx build or config context lacks dynamic module support |
| `cannot open shared object file` | Wrong module path or file missing |
| `module is not binary compatible` | Module built for different Nginx ABI/build |
| `undefined symbol` | Incompatible module or dependency library |
| `error while loading shared libraries` | Missing runtime library |
| `nginx -t` passes yet WAF does not block | WAF not enabled in location, ruleset unloaded, or in `DetectionOnly` |
| Nginx starts yet request latency spikes | Overly heavy ruleset, body inspection, or logging overhead |

Never resolve binary compatibility errors by bypassing checks or force-loading modules. Rebuild/reinstall the module matching the target.

## 5. Loading a Dynamic WAF Module into Nginx

### 5.1. load_module in the Main Context

Example:

```nginx
load_module modules/ngx_http_modsecurity_module.so;

events {
    worker_connections 1024;
}

http {
    # HTTP configuration
}
```

`load_module` must reside at the top level of configuration, before `events`/`http`. Never place it inside `server` or `location`.

The module path in the example is relative. For specific packages, an absolute path may be required, such as:

```nginx
load_module /usr/lib/nginx/modules/ngx_http_modsecurity_module.so;
```

Use only a path verified to exist on the host.

### 5.2. Configuring the ModSecurity Rules File

Create a master configuration file, such as `/etc/nginx/modsec/main.conf`:

```apache
Include /etc/nginx/modsec/modsecurity.conf
Include /etc/nginx/modsec/crs/crs-setup.conf
Include /etc/nginx/modsec/crs/rules/*.conf
```

Paths depend on package and CRS installation layout. Verify actual directories and include order per the release documentation in use.

`modsecurity.conf` typically configures engine mode, body inspection, audit logging, and request body limits. CRS setup holds ruleset parameters; rule files execute detection.

### 5.3. Enabling WAF for a Location

```nginx
server {
    listen 8080;
    server_name app.lab.test;

    location / {
        modsecurity on;
        modsecurity_rules_file /etc/nginx/modsec/main.conf;

        proxy_pass http://app_backend;
    }
}
```

`modsecurity` can be placed in `http`/`server`/`location` context as supported by the connector. Placing it at `server` or `location` clearly defines which requests undergo inspection.

If any special location bypasses the WAF, document the reason, keep its scope narrow, and test to ensure no sensitive route opens unintentionally.

### 5.4. Enabling WAF for an Entire Virtual Host

```nginx
server {
    listen 443 ssl;
    server_name app.example.test;

    modsecurity on;
    modsecurity_rules_file /etc/nginx/modsec/main.conf;

    location / {
        proxy_pass http://app_backend;
    }

    location /healthz {
        proxy_pass http://health_backend;
    }
}
```

When placed at `server` context, `/healthz` also undergoes inspection unless overridden. Do not disable the WAF on health endpoints by habit; evaluate whether the endpoint truly needs public exposure and can be kept minimal.

### 5.5. Request and Response Inspection Scope

The WAF can inspect request bodies and certain response data depending on engine/connector/config. Response inspection can increase CPU/memory usage and risk logging sensitive data.

Do not enable broad response body inspection without a defined goal. For many applications, request inspection and response headers are a better starting point; adjust per threat model and connector docs.

## 6. DetectionOnly and Blocking Mode

### 6.1. Start with DetectionOnly

ModSecurity supports common modes:

- **Off**: rules are not evaluated.
- **DetectionOnly**: detects and logs matches without blocking via WAF decisions.
- **On**: evaluates rules and can block requests via disruptive actions.

Starting in `DetectionOnly` lets you observe real traffic, catch false positives, and tune exclusions before enabling blocking.

Example in `modsecurity.conf`:

```apache
SecRuleEngine DetectionOnly
```

During this phase, requests still reach the backend even when audit logs record rule matches. Never treat `DetectionOnly` as complete protection.

### 6.2. Switching to On After Tuning

Once tested and false positives are addressed, switch:

```apache
SecRuleEngine On
```

Then rerun the test suite and monitor block rates, application errors, latency, and audit logs.

Never jump straight from `DetectionOnly` to `On` across all of production without staging or canarying. A new rule may block valid traffic unseen in basic tests.

### 6.3. CRS Anomaly Scoring

CRS typically uses anomaly scoring: multiple rule matches contribute points toward inbound/outbound scores. When the score exceeds the configured threshold, the request can be blocked.

Key parameters:

- Paranoia level.
- Inbound anomaly score threshold.
- Outbound anomaly score threshold.
- Rule exclusions.
- Application-specific enabled/disabled rules.

Higher paranoia levels catch more patterns yet increase false positives and processing cost. Choose the appropriate level using test data rather than blindly picking the maximum.

### 6.4. False Positives and False Negatives

- **False positive**: a legitimate request flagged by a rule as an attack.
- **False negative**: a malicious request missed by rules.

For example, a valid search field containing SQL-like characters can trigger an SQLi rule. Conversely, an encoded or obfuscated payload may fail to match an expected rule.

WAF tuning balances detection capability against application availability. Never fix false positives by disabling the entire WAF.

## 7. Managing False Positives and Rule Exclusions

### 7.1. Investigate Before Creating Exclusions

When audit logs record a rule match:

1. Record request ID, URI, method, and timestamp.
2. Identify rule ID, message, severity, and anomaly score.
3. Verify whether the request is genuinely valid for business logic.
4. Identify which exact parameter/header/cookie triggered the rule.
5. Create a reproducible test.
6. Choose the narrowest possible exclusion.
7. Rerun both positive and negative tests.

Never add exclusions simply because a request was blocked. That request might be a real attack indicator.

### 7.2. Prefer Target-Scoped Exclusions

When a rule false-positives on one specific parameter, prefer excluding only that target within the relevant route rather than removing the entire rule.

Approach:

- Scope to the exact URI needed.
- Exclude only the specific argument.
- Keep checks active on all other arguments.
- Record ticket/justification and approver.
- Add tests confirming the exclusion creates no broad bypass.

Exclusion syntax depends on ModSecurity/CRS version. Consult docs for your installed release and keep exclusion files separate for easy review.

### 7.3. Avoid Disabling Rules Globally

Risky practices:

- Deleting rules across all of CRS.
- Disabling entire SQLi/XSS rule groups because of one valid field.
- Disabling the WAF for an entire API.
- Skipping all requests carrying cookies or query strings.
- Raising the anomaly threshold so high nothing ever gets blocked.

Such changes severely degrade protection. If a rule is genuinely incompatible, document the reason, scope, and residual risk assessment.

### 7.4. Version Control for Policies

Manage these files in a repository or configuration management system:

- ModSecurity base config.
- CRS setup config.
- Exclusion rules.
- Module/version inventory.
- Artifact or package hashes.
- Test cases and expected outcomes.
- Release notes and rollback instructions.

Avoid editing vendor CRS rule files directly when separate override/exclusion files can be used. During CRS updates, vendor rule diffs must remain clean for review.

## 8. WAF Module and Ruleset Update Workflows

### 8.1. Separate Two Update Streams

There are at least two distinct change tracks:

1. **Module/engine updates**: Nginx connector, `libmodsecurity`, or vendor WAF module.
2. **Ruleset updates**: OWASP CRS, custom rules, policies, and exclusions.

Both tracks carry different compatibility scopes and risks. Do not bundle module binary upgrades and rule policy upgrades into a single rollout without clear justification.

### 8.2. Module Update Workflow

1. Record Nginx version, build arguments, OS, architecture, and dependencies.
2. Read the compatibility matrix/release notes of the connector or vendor.
3. Select the matching package/module build.
4. Save current artifacts, checksums, and package versions.
5. Build/install the module in staging.
6. Load the module and run `nginx -t`.
7. Test benign requests, WAF detection, and blocking.
8. Measure CPU, memory, latency, and error rates.
9. Canary to a slice of traffic or one instance.
10. Roll out gradually; keep old artifacts and rollback steps ready.

### 8.3. CRS Update Workflow

1. Pin the new CRS version instead of pulling a floating branch.
2. Read release notes and breaking changes.
3. Diff rules, setup defaults, and exclusions.
4. Update CRS in staging.
5. Run `DetectionOnly` against representative traffic.
6. Analyze false positives and write narrow exclusions.
7. Run positive/negative security tests.
8. Enable blocking in staging.
9. Canary in production and watch block rates.
10. Complete rollout after meeting acceptance criteria.

### 8.4. Include Order and Upgrades

A master file might look like:

```apache
Include /etc/nginx/modsec/modsecurity.conf
Include /etc/nginx/modsec/crs/crs-setup.conf
Include /etc/nginx/modsec/custom-exclusions-before.conf
Include /etc/nginx/modsec/crs/rules/*.conf
Include /etc/nginx/modsec/custom-exclusions-after.conf
```

This is an illustrative layout. Exact filenames and exclusion placement must follow your CRS version's documentation. Some exclusions must load before the ruleset to alter targets; others must load afterward. Never copy this order blindly if CRS docs specify otherwise.

### 8.5. Pin Versions and Verify Sources

Never fetch unpinned `latest` URLs in production workflows. Record:

- Exact release/tag.
- Official distribution source.
- Checksum or signature if provided by vendor.
- Nginx connector version.
- `libmodsecurity` version.
- CRS version.
- Deployment date and approver.

Internal package managers or artifact repositories ensure exact reproducibility and reliable rollbacks.

## 9. Full-Stack Compatibility Verification

### 9.1. Compatibility Matrix

Before updating, build a table:

| Component | Values to Record | Check |
| --- | --- | --- |
| Nginx | Version, package source, configure args | `nginx -V` |
| OS | Distribution, release, architecture | OS package metadata |
| Connector | Version/tag and build options | Release notes/build metadata |
| ModSecurity engine | `libmodsecurity` version | Package metadata or version output |
| Runtime libraries | Shared dependencies | `ldd`/module package dependencies |
| CRS | Release/tag | CRS changelog/version |
| Custom rules | Commit/version | Git/release artifact |
| TLS/OpenSSL | Version and build linkage if relevant | `nginx -V`/package metadata |
| Deployment | systemd/container/orchestrator | Actual runbook |

A module may load cleanly while its ruleset or engine still exhibits incompatible directives or behaviors. Therefore, verification does not stop at `nginx -t`.

### 9.2. Checks After Loading the Module

Run:

```bash
nginx -t
nginx -T
nginx -V 2>&1
```

Then:

- Inspect error logs during Nginx start/reload.
- Confirm the WAF module loaded.
- Confirm target locations have `modsecurity on`.
- Confirm rules files were read.
- Send benign requests and test payloads.
- Confirm audit logs record rule matches.
- Confirm `DetectionOnly` or `On` mode matches intent.

### 9.3. Compatibility Testing Matrix

| Test | DetectionOnly | Blocking Mode |
| --- | --- | --- |
| Normal request | Passes, no unexpected rule matches | Passes |
| Test payload matching rule | Logged in audit, normally passes | Blocked per rule/action |
| Valid request with special chars | Logged if matching rule | Passes only if policy/exclusions are right |
| Large body within limit | Processed per config | Processed per config |
| Body exceeding limit | Per engine/body limit policy | Per engine/body limit policy |
| URI encoding | Parsed per connector/engine | Parsed and evaluated per rules |
| Multipart upload | Verify parser and limits | Verify parser and limits |
| JSON API | Verify `Content-Type`/body parser | Verify `Content-Type`/body parser |

Do not test only a single XSS/SQLi payload. Real applications use JSON, multipart, file uploads, Unicode, URL encoding, and diverse API methods.

### 9.4. Performance Testing

A WAF adds CPU and latency. Measure at least:

- Requests per second.
- p50/p95/p99 latency.
- CPU per Nginx worker.
- Memory usage.
- Audit log throughput and disk usage.
- Blocked request ratio.
- Upstream error rates.
- Body size distribution.

Measure identical workloads before and after updates. If latency spikes, identify which rule group, body inspection, logging, or parser causes the overhead before altering policy.

## 10. Audit Logging and Data Protection

### 10.1. Audit Logs Aid Rule Match Investigations

ModSecurity can write audit logs capturing transactions and rule matches. Example general configuration:

```apache
SecAuditEngine RelevantOnly
SecAuditLog /var/log/modsecurity/audit.log
SecAuditLogParts ABIJDEFHZ
```

Supported directives and audit log parts depend on engine version. Check version-specific documentation before deploying.

### 10.2. Audit Logs Can Contain Sensitive Data

Requests may carry:

- `Authorization` headers.
- Session cookies.
- Personal data.
- Query parameters.
- JSON bodies.
- File upload metadata or contents.

Configure audit parts and redaction appropriately to avoid storing tokens/passwords or unneeded data. Protect log files with filesystem permissions, retention, encryption, and access policies. Never share raw audit logs in public channels.

### 10.3. Monitoring Metrics

Track:

- Total requests evaluated by WAF.
- Requests triggering rule matches.
- Blocked request counts.
- Top rule IDs and URIs.
- False positive reports.
- WAF processing latency.
- Audit log disk usage.
- Running module/ruleset versions.
- Requests failing due to body/parser limits.

A sudden spike in block rate after an update may indicate an attack campaign or new false positives. Cross-check traffic, release timestamps, and rule IDs before rolling back.

## 11. Rolling Back When Updates Cause Incidents

### 11.1. Pre-Deploy Preparation

Save:

- Nginx binary/package version.
- Current module `.so` or module package.
- `libmodsecurity` package/version.
- CRS release and custom configs.
- File checksums.
- Tested Nginx configuration snapshot.
- `nginx -t` and test suite results.
- Environment-specific reload/restart procedures.

Do not back up config files alone. If a new module binary proves incompatible, rollback also requires restoring the exact binary and dependencies.

### 11.2. Module Rollback

If the new module fails to load:

1. Halt the rollout.
2. Restore the known-working module/package.
3. Restore dependencies if the new version altered them.
4. Run `nginx -t`.
5. Reload/restart per runbook.
6. Verify the old module loads and traffic recovers.
7. Record logs and root cause.

### 11.3. Ruleset Rollback

If a new ruleset falsely blocks valid traffic:

1. Revert to the previously pinned CRS release or saved policy snapshot.
2. Restore pre-update exclusions/configs.
3. Run `nginx -t` and the test suite.
4. Canary deploy.
5. Monitor block rates, application errors, and latency.
6. Open an issue to analyze the rule causing false positives before the next attempt.

Never delete audit logs from the failed deployment; preserve evidence per retention policy for investigation.

### 11.4. Degraded Mode

If the WAF engine cannot operate, temporarily disabling the WAF is a high-impact security decision requiring:

- Approving owner sign-off.
- Exact route/instance scope.
- Explicit time limit.
- Compensating controls such as ingress restrictions, rate limits, or disabling risky routes.
- Alerting and auditing.
- Scheduled time to re-enable the WAF.

Never leave the WAF disabled indefinitely simply because one update failed.

## 12. Lab: Testing ModSecurity and CRS in Front of a Backend

This lab uses Nginx, ModSecurity v3 connector, OWASP CRS, Node.js, and curl on Linux. Package/module installation depends on distribution; the lab assumes a compatible module and CRS are installed. All listeners bind to loopback.

### 12.1. Diagram and Ports

```text
curl
 |
 v
NGINX 127.0.0.1:18085
 |
 +---- ModSecurity connector
 |         |
 |         +---- ModSecurity engine + OWASP CRS
 |
 v
Node.js backend 127.0.0.1:3206
```

| Component | Address |
| --- | --- |
| Nginx | `127.0.0.1:18085` |
| Node.js backend | `127.0.0.1:3206` |
| WAF config | `/etc/nginx/modsec/main.conf` |
| Audit log | `/var/log/modsecurity/audit.log` |
| Test host | `waf.lab.test` |

### 12.2. Check Module and CRS

Inspect Nginx:

```bash
nginx -V 2>&1
nginx -t
```

Confirm the module file exists at the path used by `load_module` with no missing dependencies. Confirm ModSecurity config files and CRS exist.

Do not proceed with the lab if the module is incompatible or `nginx -t` errors. First fix the package/build per the compatibility matrix.

### 12.3. Configure ModSecurity in DetectionOnly

In `/etc/nginx/modsec/modsecurity.conf`, set:

```apache
SecRuleEngine DetectionOnly
SecRequestBodyAccess On
SecResponseBodyAccess Off

SecAuditEngine RelevantOnly
SecAuditLog /var/log/modsecurity/audit.log
SecAuditLogParts ABIJDEFHZ
```

This is an illustrative config. Keep body limits, redaction, and parser options aligned with your engine version and application. Create the log directory, grant write permissions to the proper worker/user, and secure the logs.

Create master file `/etc/nginx/modsec/main.conf`:

```apache
Include /etc/nginx/modsec/modsecurity.conf
Include /etc/nginx/modsec/crs/crs-setup.conf
Include /etc/nginx/modsec/crs/rules/*.conf
```

Adjust paths per your CRS package. If custom exclusions exist, include them in the order mandated by your CRS release docs.

### 12.4. Create Node.js Backend

Create `app.js`:

```javascript
const http = require("node:http");

let requests = 0;

const server = http.createServer((req, res) => {
  requests += 1;

  const url = new URL(req.url, "http://127.0.0.1");

  res.writeHead(200, {
    "Content-Type": "application/json",
    "Cache-Control": "no-store"
  });

  res.end(JSON.stringify({
    backendRequests: requests,
    path: url.pathname,
    query: Object.fromEntries(url.searchParams.entries())
  }) + "\n");
});

server.listen(3206, "127.0.0.1", () => {
  console.log("WAF lab backend listening on 127.0.0.1:3206");
});
```

Run:

```bash
node app.js
```

The backend binds only to loopback. Never expose port 3206 to external networks in the lab.

### 12.5. Nginx Configuration

In main context, load the module:

```nginx
load_module modules/ngx_http_modsecurity_module.so;
```

In HTTP context, declare upstream and server:

```nginx
upstream waf_lab_backend {
    server 127.0.0.1:3206;
}

server {
    listen 127.0.0.1:18085;
    server_name waf.lab.test;

    location / {
        modsecurity on;
        modsecurity_rules_file /etc/nginx/modsec/main.conf;

        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_pass http://waf_lab_backend;
    }
}
```

If `load_module` is already declared in the main file, do not duplicate it. If the file is included inside `http`, place only `upstream`/`server` inside it; `load_module` must remain in main context.

### 12.6. Validate and Reload

```bash
sudo nginx -t
sudo nginx -T
sudo systemctl reload nginx
sudo ss -lntp
```

Reload only once `nginx -t` succeeds. Confirm Nginx listens on `127.0.0.1:18085` and the backend listens on `127.0.0.1:3206`.

### 12.7. Normal Request

```bash
curl --noproxy '*' -i \
  --resolve 'waf.lab.test:18085:127.0.0.1' \
  'http://waf.lab.test:18085/search?q=nginx'
```

Expect HTTP 200 and JSON returned by the backend. This establishes a baseline confirming reverse proxy and backend function.

### 12.8. Simulated XSS Payload in DetectionOnly

Send a harmless test string in the lab environment:

```bash
curl --noproxy '*' -i \
  --resolve 'waf.lab.test:18085:127.0.0.1' \
  'http://waf.lab.test:18085/search?q=%3Cscript%3Ealert%281%29%3C%2Fscript%3E'
```

In `DetectionOnly`, the request usually still reaches the backend, yet the audit log may record a rule match. Exact behavior depends on CRS version, parsers, and rule configuration.

Inspect the audit log:

```bash
sudo tail -n 100 /var/log/modsecurity/audit.log
```

Locate transaction ID, rule ID, message, and anomaly score. Never share raw logs if they contain sensitive data.

### 12.9. Switch to Blocking Mode in the Lab

After confirming the module, ruleset, and logging work, change:

```apache
SecRuleEngine DetectionOnly
```

to:

```apache
SecRuleEngine On
```

Run `nginx -t` then reload. Resend the test request from step 12.8.

Expect the request to be blocked if matched rules carry disruptive actions and the anomaly score exceeds CRS thresholds. Response status is typically 403, yet verify per your config and rule version.

Resend the normal request from step 12.7; it must continue succeeding.

### 12.10. Observing a False Positive

Test a valid business string containing special characters that the application genuinely needs. If CRS matches:

1. Identify the rule ID in the audit log.
2. Inspect the input and route.
3. Confirm the request is business-valid.
4. Test a narrow exclusion in staging.
5. Retest malicious payloads to ensure the rule still protects other targets.

Never disable an entire rule group simply to let one request through.

### 12.11. Verify the Backend Receives No Blocked Requests

The backend returns `backendRequests`, incrementing on each received request. Compare:

- Normal request: `backendRequests` increments.
- Request blocked by WAF: `backendRequests` does not increment.
- Request in `DetectionOnly`: `backendRequests` normally increments even if audit logs record matches.

This distinguishes detection from blocking and proves the WAF executes ahead of the backend.

### 12.12. Simulating a Ruleset Rollback

In staging, save the current `main.conf` and CRS release before updating. When a new version introduces false positives:

- Restore the previously pinned CRS release.
- Restore matching exclusions/configs.
- Run `nginx -t`.
- Rerun normal requests and test payloads.
- Inspect audit logs and `backendRequests`.

Never perform a rollback by randomly deleting a CRS directory currently referenced by Nginx.

## 13. Production WAF Update Checklist

### Before Updating

- Record Nginx version and configure arguments.
- Record connector, engine, CRS, and OS package versions.
- Verify the compatibility matrix.
- Pin artifacts and checksums.
- Back up modules, rulesets, configs, and exclusions.
- Prepare a staging environment and test suite.
- Define a `DetectionOnly`/canary plan.
- Define rollback thresholds.

### During Updating

- Load the module in staging.
- Run `nginx -t` and verify dependencies.
- Verify ruleset includes and rule order.
- Run benign, positive, and negative tests.
- Measure latency, CPU, memory, and log volume.
- Tune false positives with narrow exclusions.
- Canary by instance/traffic slice.
- Monitor block rates and application errors.

### After Updating

- Confirm running module/ruleset versions.
- Inspect audit logs and metrics.
- Confirm protected routes are not bypassed.
- Verify backends receive no blocked requests.
- Archive release records and test evidence.
- Retain old artifacts for rollback.
- Schedule the next exclusion review and update cycle.

## 14. Common Troubleshooting

| Symptom | Possible Cause | How to Check |
| --- | --- | --- |
| Nginx reports module binary incompatible | Module built for different Nginx version/build | `nginx -V`, module build metadata |
| Nginx reports `unknown directive modsecurity` | Connector unloaded or build missing module | `load_module`, `nginx -V`, `nginx -t` |
| Nginx cannot read `.so` | Wrong path or permissions | `file`, `ldd`, filesystem permissions |
| Nginx fails to start after update | Missing shared library or undefined symbol | Error log, `ldd`, package versions |
| Requests not inspected by WAF | `modsecurity off`, wrong rules file, or location not matched | `nginx -T`, audit log |
| `DetectionOnly` logs yet does not block | Expected mode behavior | `SecRuleEngine` |
| Valid requests get 403 | False positive or overly strict thresholds/paranoia | Rule ID, audit log, CRS config |
| Test payloads go undetected | Rules not included, wrong parser, or test misses rules | CRS includes, content type, audit log |
| CPU spikes after update | Too many rules, heavy body inspection, or heavy logging | CPU, latency, rule matches, body sizes |
| Audit log stays empty | Wrong audit engine/path/permissions | `SecAuditEngine`, directory permissions |
| Log disk grows rapidly | Overly broad audit parts or high traffic | Log volume, retention, redaction |
| CRS update blocks excessive traffic | New rules, thresholds, or mismatched exclusions | Diff release, block rate, rule IDs |
| WAF bypassed via one location | That location lacks WAF or sets `modsecurity off` | `nginx -T`, route coverage |
| Staging passes yet production fails | Different traffic mix, body sizes, or package/builds | Compatibility matrix and production metrics |

### 14.1. Investigation Workflow

1. Determine whether the failure occurs when Nginx loads the module, loads rules, or processes requests.
2. Check `nginx -V` and package/module provenance.
3. Run `nginx -t` and read the error log.
4. Confirm `modsecurity on` in the right context.
5. Confirm rules files and CRS includes succeed.
6. Check `SecRuleEngine` mode.
7. Read audit logs by transaction/rule ID.
8. Compare the request against known test cases.
9. Check CPU/latency/body sizes.
10. If an update causes an outage, roll back to known-working artifacts and rulesets.

### 14.2. Verification Commands

```bash
sudo nginx -t
sudo nginx -T
sudo nginx -V 2>&1
file /usr/lib/nginx/modules/ngx_http_modsecurity_module.so
ldd /usr/lib/nginx/modules/ngx_http_modsecurity_module.so
sudo tail -n 100 /var/log/nginx/error.log
sudo tail -n 100 /var/log/modsecurity/audit.log
```

Substitute your system's module and log paths. Redact audit logs before sharing externally.

## 15. Common Misconceptions

| Misconception | Reality |
| --- | --- |
| Nginx reverse proxy is a WAF by default | False: requires a WAF module and ruleset |
| A WAF replaces authentication | False: a WAF inspects request patterns; authentication verifies the caller |
| A WAF replaces application authorization | False: object and business permissions still require the application |
| Dynamic modules work with any Nginx version | False: requires ABI, build option, and dependency compatibility |
| `--with-compat` guarantees compatibility across all versions | False: it does not replace building against the exact Nginx target |
| Passing `nginx -t` proves the ruleset works properly | False: requests and audit logs must be tested |
| `DetectionOnly` blocks requests | False: this mode detects/logs without enforcing blocks |
| Blocking mode should be enabled immediately after install | False: traffic observation and false-positive tuning are needed first |
| A new CRS release is always safe to deploy straightaway | False: new rules can alter blocking behavior |
| False positives should be fixed by disabling whole rule groups | False: prefer narrow target/route exclusions |
| Audit logs can be shared verbatim | False: they may contain tokens, cookies, and sensitive bodies |
| A WAF blocks every request with attack indicators | False: detection depends on rules, parsers, encodings, and policies |
| Rollback only requires restoring config files | False: it may also require restoring module binaries, engines, CRS, and dependencies |
| A WAF increases security at zero cost | False: adds CPU, memory, latency, and log storage overhead |
| Every location in a server is automatically protected | Depends on context and overrides; audit route coverage |

## 16. Practice Exercises

### Exercise 1 — Diagramming WAF Placement

Diagram `Client → TLS termination → Nginx routing → WAF → Upstream`. Explain whether blocked requests reach the backend and why a WAF does not replace authentication.

### Exercise 2 — Checking Module Compatibility

Build a table of Nginx version, configure arguments, OS architecture, connector version, `libmodsecurity` version, and CRS release. Specify conditions to verify before loading the module.

### Exercise 3 — Configuring a Dynamic Module

Write a configuration placing `load_module` in the main context and enabling `modsecurity` inside a proxy location. Explain why `load_module` must not go inside `server`/`location`.

### Exercise 4 — DetectionOnly and Blocking

Design two tests using the same simulated payload: first in `DetectionOnly`, second with `On`. Record HTTP status, backend request count, and audit log entries.

### Exercise 5 — False Positives

A valid search field triggers an SQLi rule. Design a process to verify the request, locate the rule ID, and write a narrow exclusion. Explain why disabling the whole SQLi group is wrong.

### Exercise 6 — Updating CRS

Create a plan to upgrade CRS from release A to release B covering version pinning, release note review, rule diffing, staging, canary, metrics, and rollback.

### Exercise 7 — Performance Evaluation

Measure RPS, p95/p99 latency, CPU, memory, and audit log volume before and after enabling the WAF. Explain when body inspection or rule scope must be adjusted.

### Exercise 8 — Incompatible Module Binary

Nginx reports `module is not binary compatible` after a package update. Write the sequence for checking versions, configure arguments, ABI, architecture, shared libraries, and package provenance.

### Exercise 9 — Rollback

A CRS update causes a spike in false positives and block rates. Write a procedure to restore the ruleset, exclusions, run `nginx -t`, run regression tests, and re-roll out.

### Acceptance Criteria

- Distinguish a WAF from firewalls, reverse proxies, authentication, authorization, and rate limiting.
- Explain the roles of the Nginx module, ModSecurity engine, connector, and CRS.
- Inspect Nginx version, configure options, ABI, architecture, and dependencies.
- Load dynamic modules properly in the main context.
- Enable the WAF in the right HTTP context/location and rules file.
- Distinguish `DetectionOnly` from blocking mode.
- Investigate false positives and craft narrow exclusions.
- Update modules/rulesets using pinned versions and compatibility matrices.
- Execute staging, canary, monitoring, and rollback.
- Test normal requests, test payloads, audit logs, and backend request counts.
- Protect audit logs and sensitive data.

## 17. Official References

- [NGINX — Building dynamic modules](https://nginx.org/en/docs/dev/development_guide.html#modules): module and build principles.
- [NGINX Core Module — load_module](https://nginx.org/en/docs/ngx_core_module.html#load_module): loading dynamic modules in the main context.
- [ModSecurity](https://github.com/owasp-modsecurity/ModSecurity): WAF engine and official source code.
- [ModSecurity-nginx connector](https://github.com/owasp-modsecurity/ModSecurity-nginx): connector integrating ModSecurity with Nginx.
- [OWASP Core Rule Set](https://coreruleset.org/): general-purpose ruleset for web application protection.
- [OWASP CRS Documentation](https://coreruleset.org/docs/): installation, configuration, anomaly scoring, and exclusions.
- [NGINX App Protect WAF](https://docs.nginx.com/nginx-app-protect-waf/): NGINX commercial WAF documentation.
- [OWASP Web Application Firewall](https://owasp.org/www-community/Web_Application_Firewall): WAF concepts and role.
