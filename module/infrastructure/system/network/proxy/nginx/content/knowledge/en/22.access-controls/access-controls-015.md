# Protecting Admin Endpoints, Status Pages, and Logging Systems

## 1. Why Must Admin Interfaces, Status Pages, and Logs All Be Protected?

In the **Access Controls** chapter of the **NETWORK_PROXY_NGINX** module, learners practice configuring Nginx as a web server and reverse proxy with virtual hosts, locations, upstreams, load balancing, and TLS/HTTPS. The module scope also extends to caching, WebSocket, gRPC, access control, rate limiting, logging, and troubleshooting errors in front of backends.

A reverse proxy typically exposes more operational endpoints than the URLs visited by end users. Examples:

- **Admin endpoints:** admin UIs, configuration-change APIs, deployment pages, or support tools.
- **Status pages:** Nginx status, health checks, metrics, or monitoring dashboards.
- **Logging systems:** access logs, error logs, audit logs, log collectors, and backups.

These surfaces hold high value for both operators and attackers. Admin interfaces can modify data or configuration; status pages can expose addresses, traffic volumes, and backend state; logs can contain user identities, internal paths, error details, or sensitive data.

Protecting them requires multiple layers: network restrictions, authentication, TLS, filesystem permissions, access recording, and log retention controls. Merely changing a URL to a hard-to-guess path or putting Basic Authentication on a single location is not enough to establish a secure boundary.

After this lesson, you can:

1. Identify which admin endpoints, status pages, and logs require protection.
2. Separate administrative listeners from listeners serving public users.
3. Combine `allow`/`deny` with Basic Authentication using `satisfy all`.
4. Protect status pages using `stub_status` and source access restrictions.
5. Distinguish open-source Nginx `stub_status` from Nginx Plus status APIs.
6. Configure dedicated access and error logs for sensitive endpoints.
7. Design log formats that omit passwords, tokens, cookies, or sensitive query strings.
8. Protect log files via filesystem permissions, rotation, and centralized logging.
9. Handle client addresses accurately when Nginx sits behind a load balancer.
10. Test 401, 403, status exposure, log permissions, and audit behavior using a standalone lab.

## 2. Identifying Assets and Trust Boundaries

### 2.1. Admin Endpoints

Common paths include:

| Group | Example | Risk if Exposed |
| --- | --- | --- |
| Web admin | `/admin/`, `/console/`, `/manage/` | Read or modify data and configuration |
| Admin API | `/api/admin/`, `/internal/ops/` | Scripted invocation of privileged operations |
| Deploy/control | `/deploy/`, `/reload/`, `/maintenance/` | Alter service versions or operational state |
| Support tools | `/support/`, `/debug/`, `/actuator/` | Expose configs, environment, dependencies |
| Backup/export | `/export/`, `/reports/private/` | Expose internal data or backups |

Path names are examples only. You must inventory dedicated hosts, URI rewrites, proxy routes, APIs, and backend applications. An admin route may exist under multiple hostnames or be reached via a different location if configuration is inconsistent.

### 2.2. Status Pages and Metrics

A status page can reveal:

- Connection and request counts.
- Active traffic and idle capacity.
- Times when the system receives heavy connections or hits resource limits.
- Health of individual components when using extended status APIs.
- Version or configuration details if the endpoint returns additional fields.

This info helps operations, yet also helps adversaries identify busy windows, service topology, or environment changes.

### 2.3. Logs Are Sensitive Operational Data

Access logs and error logs can contain:

- IP addresses, usernames, paths, and access timestamps.
- Query strings, referers, user agents, or client-supplied info.
- Hostnames, backend addresses, filesystem paths, and error messages.
- Tokens, session IDs, or personal data if log formats accidentally record headers/URLs.
- Traces of administrative activity and denied requests.

Logs are not public data. Never create a location serving log directories directly over HTTP. Only authorized personnel and systems tasked with operations/investigations should read logs under proper permissions.

### 2.4. Multi-Layer Protection Model

A practical model:

```mermaid
flowchart TD
    C["Client / operator"] --> F["Firewall / private network"]
    F --> N["Nginx management listener"]
    N --> A["IP allowlist"]
    A --> B["Basic auth / application auth"]
    B --> R["Admin route / status endpoint"]
    R --> U["Private upstream or Nginx status"]
    N --> L["Access and error logs"]
    L --> P["Protected log directory"]
    P --> S["Rotation / secure log collector"]
```

Each layer addresses a distinct problem:

- Firewall/private listener restricts who can connect to the management port.
- `allow`/`deny` restricts source IPs at Nginx.
- Basic Authentication or application mechanisms verify identity.
- TLS protects credentials and contents in transit.
- Private backends prevent clients from bypassing Nginx.
- Log permissions and collectors protect data after it is written.

## 3. Separating Admin Listeners from Public Traffic

### 3.1. Using a Dedicated Management Address or Port

If infrastructure permits, bind administrative virtual hosts to a private address or management interface:

```nginx
server {
    listen 10.20.0.10:8443 ssl;
    server_name admin.example.internal;

    ssl_certificate     /etc/nginx/tls/admin/fullchain.pem;
    ssl_certificate_key /etc/nginx/tls/admin/privkey.pem;

    # Admin locations...
}
```

`10.20.0.10` is an example. This address must actually be assigned on the Nginx host. Firewalls/security groups should allow only VPN, bastion, or management subnets to connect to this port.

A separate listener prevents admin hosts from accidentally being served on a public listener. It also creates an easily auditable boundary across firewalls, load balancers, and monitoring.

### 3.2. If a Public Listener Must Be Shared

You can protect an admin virtual host or prefix using IP allowlists and authentication. However, audit every `server` block, `location`, `rewrite`, and `alias` to verify no alternative path leads to the same resource without protection.

Use exact or deliberate prefix locations. For prefix-based admin routes, you can use:

```nginx
location ^~ /admin/ {
    # Access policy and proxy configuration
}
```

The `^~` prefix prevents Nginx from checking regex locations once this prefix is matched. It helps when the config includes regex locations serving static files or other routes. You must still audit the full location tree against the live configuration.

### 3.3. Never Expose Admin Upstreams Publicly

If Nginx proxies to an admin application, the backend should listen only on loopback or a private network:

```nginx
upstream admin_backend {
    server 127.0.0.1:9000;
}
```

If the backend listens on a public interface, clients can call the backend directly, bypassing allowlists, TLS termination, or Basic Authentication at Nginx. Firewalls must also block direct access from untrusted networks.

### 3.4. TLS Protects Credentials and Admin Sessions

Basic Authentication sends `username:password` in the `Authorization` header encoded as Base64. Base64 is not encryption. When using Basic Authentication, every network connection must use HTTPS/TLS; never use plain HTTP for management ports.

If TLS terminates at a load balancer in front of Nginx, evaluate both the load balancer → Nginx hop and the Nginx → backend hop. Internal hops also need TLS or a controlled private network aligned with your threat model.

## 4. Restricting Access Sources with allow and deny

### 4.1. Configuring an Allowlist

The `ngx_http_access_module` module provides two directives:

- `allow`: permits the specified address or network.
- `deny`: rejects the specified address or network.

Example allowing only a management subnet:

```nginx
location ^~ /admin/ {
    allow 10.20.0.0/24;
    deny all;

    # Authentication and proxy directives...
}
```

You can specify IPv4, IPv6, a single address, or CIDR. Choose the smallest subnet covering actual management machines.

### 4.2. Rules Are Evaluated in Order

Nginx checks rules sequentially and stops at the first matching rule. Example:

```nginx
allow 10.20.0.0/24;
deny 10.20.0.15;
deny all;
```

This configuration fails to exclude `10.20.0.15` because the subnet allow rule matches first. Place deny exceptions first:

```nginx
deny 10.20.0.15;
allow 10.20.0.0/24;
deny all;
```

At any configuration level, `allow`/`deny` directives are inherited from the parent level only when the current level declares no `allow` or `deny` of its own. When adding rules in a child location, verify whether `server`/`http` rules are still inherited or have been replaced.

### 4.3. Combining IP and Password with satisfy all

You can require both conditions simultaneously:

```nginx
location ^~ /admin/ {
    satisfy all;

    allow 10.20.0.0/24;
    deny all;

    auth_basic "Admin portal";
    auth_basic_user_file /etc/nginx/auth/admin.htpasswd;

    proxy_pass http://admin_backend;
}
```

With `satisfy all`, the request must be permitted by the IP access module and pass Basic Authentication. This is the right choice when policy requires users to both be on the management network and hold valid credentials.

`satisfy` defaults to `all`; declaring it explicitly in sensitive locations helps config readers immediately understand the policy.

### 4.4. Avoid satisfy any Unless Intentional

```nginx
location ^~ /admin/ {
    satisfy any;

    allow 10.20.0.0/24;
    deny all;

    auth_basic "Admin portal";
    auth_basic_user_file /etc/nginx/auth/admin.htpasswd;
}
```

With `satisfy any`, a single mechanism suffices to permit the request. A client from the allowed subnet can access without a password. This configuration is normally inappropriate if both IP and credentials are required.

Use `satisfy any` only when permitted branches are explicitly documented—for example, a dedicated fully trusted management network while external users must authenticate. Test every branch independently.

### 4.5. Client Address Behind a Load Balancer

If Nginx receives connections from a load balancer, `$remote_addr` may be the load balancer's address instead of the end client's. Consequently, `allow`/`deny` on `$remote_addr` may accidentally permit or deny all users.

Trust client-address headers only from identified proxies:

```nginx
http {
    set_real_ip_from 10.20.0.5;
    set_real_ip_from 10.20.0.6;

    real_ip_header X-Forwarded-For;
    real_ip_recursive on;
}
```

These addresses illustrate two trusted load balancers. Add only addresses/CIDRs of proxies you genuinely control. Never use `set_real_ip_from 0.0.0.0/0` or trust arbitrary client-sent `X-Forwarded-For` headers.

Firewalls should also ensure only legitimate load balancers can reach the backend listener. If Nginx or the backend accepts direct Internet connections, adversaries can set forwarded headers to spoof IPs.

## 5. Protecting Admin Endpoints

### 5.1. Combining an IP Allowlist and Basic Authentication

Example protecting an admin route and proxying to a private backend:

```nginx
upstream admin_backend {
    server 127.0.0.1:9000;
}

server {
    listen 10.20.0.10:8443 ssl;
    server_name admin.example.internal;

    ssl_certificate     /etc/nginx/tls/admin/fullchain.pem;
    ssl_certificate_key /etc/nginx/tls/admin/privkey.pem;

    location ^~ /admin/ {
        satisfy all;

        allow 10.20.0.0/24;
        deny all;

        auth_basic "Admin portal";
        auth_basic_user_file /etc/nginx/auth/admin.htpasswd;

        proxy_pass http://admin_backend;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;

        # Basic credentials were already checked by Nginx.
        # Do not forward Authorization to the backend if unnecessary.
        proxy_set_header Authorization "";
    }
}
```

Nginx checks IP and credentials before forwarding the request. The `proxy_set_header Authorization ""` line prevents forwarding client `Authorization` headers upstream. If the backend needs its own authentication mechanism, configure dedicated credentials or service identities instead of passing operators' raw Basic passwords.

### 5.2. Do Not Treat Basic Authentication as Business Authorization

Basic Authentication validates a username/password pair. It does not distinguish read-only admins, config-editing admins, deploy approvers, or account managers.

If the application has multiple roles, continue checking roles/permissions inside the application. An Nginx layer protecting the entire admin host does not replace per-feature authorization.

For browser-based admin UIs, the application still needs appropriate CSRF protections. Browsers automatically resend Basic credentials within the protection space; having Basic Authentication does not eliminate CSRF risks.

### 5.3. Restrict Methods Where the Application Has Clear Policy

If an endpoint permits only specific HTTP methods, apply `limit_except`:

```nginx
location ^~ /admin/read-only/ {
    satisfy all;

    allow 10.20.0.0/24;
    deny all;

    auth_basic "Read-only admin";
    auth_basic_user_file /etc/nginx/auth/admin-readonly.htpasswd;

    limit_except GET HEAD {
        deny all;
    }

    proxy_pass http://admin_backend;
}
```

The example allows only GET and HEAD. This is solely an Nginx-layer method restriction; the application must still enforce permissions and valid methods. Do not apply this pattern if the route needs POST for login, logout, or valid read actions.

### 5.4. Prevent Admin Routes from Appearing via Aliases or Other Locations

Verify:

- Can any regex location capture admin URIs before the prefix is matched?
- Can rewrites/internal redirects route requests to an unprotected location?
- Does another hostname proxy to the same backend without auth?
- Can a static `alias`/`root` accidentally serve exports, configs, or backups?
- Does the backend expose a direct port outside the private listener?

Use `nginx -T` to inspect the config after includes. This command can display internal details; only authorized operators should run it and share output.

## 6. Protecting Status Pages with stub_status

### 6.1. What Data Does stub_status Provide?

The `ngx_http_stub_status_module` module exposes basic Nginx metrics:

| Field | Meaning |
| --- | --- |
| Active connections | Number of active client connections, including Waiting |
| accepts | Total accepted client connections |
| handled | Total handled connections |
| requests | Total HTTP requests |
| Reading | Connections where Nginx is currently reading request headers |
| Writing | Connections where Nginx is currently writing responses |
| Waiting | Idle client connections waiting for the next request |

`stub_status` helps observe basic listener activity. It is not a comprehensive upstream dashboard, does not return log contents, and does not replace application metrics/telemetry.

### 6.2. Checking Whether the Module Is Built

`ngx_http_stub_status_module` is not built by default in every Nginx distribution. The module requires the build option:

```bash
nginx -V 2>&1 | grep -- --with-http_stub_status_module
```

If missing, `stub_status` reports an unknown directive error. Check package/build options or install an Nginx build with the module. Never fabricate a fake endpoint as a replacement if the module is absent.

### 6.3. Expose Status Only on Loopback

If the monitoring agent runs on the same host, bind the listener to loopback:

```nginx
server {
    listen 127.0.0.1:8081;
    server_name localhost;

    location = /basic_status {
        stub_status;

        allow 127.0.0.1;
        deny all;

        access_log /var/log/nginx/status-access.log admin_audit;
    }
}
```

Use an exact-match location so only `/basic_status` is exposed. Because the listener binds only to `127.0.0.1`, other machines cannot connect over network interfaces. `allow`/`deny` adds an HTTP-layer restriction.

If IPv6 loopback is also needed, configure listener `[::1]:8081` and `allow ::1` per system conventions.

### 6.4. Allowing Monitoring from a Management Network

If the collector runs on another host, bind the status listener to a private interface and require both IP and password over TLS:

```nginx
server {
    listen 10.20.0.10:8444 ssl;
    server_name metrics.example.internal;

    ssl_certificate     /etc/nginx/tls/metrics/fullchain.pem;
    ssl_certificate_key /etc/nginx/tls/metrics/privkey.pem;

    location = /basic_status {
        stub_status;

        satisfy all;
        allow 10.20.0.0/24;
        deny all;

        auth_basic "Nginx metrics";
        auth_basic_user_file /etc/nginx/auth/metrics.htpasswd;

        access_log /var/log/nginx/status-access.log admin_audit;
    }
}
```

Firewalls should allow only the monitoring subnet onto port 8444. Metrics accounts should be dedicated and issued only to collectors needing to read stats.

### 6.5. Distinguishing stub_status from Nginx Plus Status APIs

`stub_status` is open-source Nginx's basic status module. Nginx Plus has dedicated status modules/APIs providing richer metrics such as upstream and server zone details. Both mechanisms differ in directives, capabilities, and deployment prerequisites.

Do not take Nginx Plus status API snippets and apply them to open-source Nginx without verifying edition/modules. Regardless of mechanism, status endpoints must be source-restricted and never public.

### 6.6. Do Not Turn Health Checks into Status Dumps

Public health checks, if truly required, should return only minimal outcomes such as 200/503. Never return connection counts, upstream lists, internal hostnames, versions, or dependency details to arbitrary Internet clients.

Separate readiness/liveness endpoints from operational status pages. Load balancer health checks only need enough info to decide whether an instance accepts traffic; operational dashboards carry richer data and need tighter access controls.

## 7. Protecting Access Logs and Error Logs

### 7.1. Distinguishing Both Log Types

- **Access log:** records requests and responses according to the configured log format.
- **Error log:** records warnings and errors encountered while Nginx processes requests, connections, config, or upstreams.

Common directives:

| Directive | Role | Context |
| --- | --- | --- |
| `log_format` | Defines fields and structure of access logs | `http` |
| `access_log` | Selects access log file/collector and format | `http`, `server`, `location`, `limit_except` |
| `error_log` | Selects error log file/collector and severity | `main`, `http`, `server`, `location`, and supported contexts |

Access logs help investigate who accessed which endpoint and with what outcome. Error logs help diagnose config, permission, upstream, or connection issues. Both can hold sensitive data and require protection.

### 7.2. Creating a Dedicated Log Format for Admin Endpoints

The default `combined` format includes fields such as `$request`, `$remote_user`, `$http_referer`, and `$http_user_agent`. `$request` contains the request line, usually including the query string. If query strings hold tokens or personal data, default logs capture them.

You can define a dedicated format recording only required metadata:

```nginx
http {
    log_format admin_audit escape=json
        '{"time":"$time_iso8601",'
        '"client":"$remote_addr",'
        '"user":"$remote_user",'
        '"method":"$request_method",'
        '"uri":"$uri",'
        '"status":$status,'
        '"bytes_sent":$body_bytes_sent,'
        '"request_time":$request_time,'
        '"upstream":"$upstream_addr",'
        '"upstream_status":"$upstream_status",'
        '"upstream_time":"$upstream_response_time"}';
}
```

This format logs the URI path via `$uri`, omitting query strings like `$request_uri` or `$args`. `escape=json` escapes special characters in logged values so output can be parsed as JSON.

`escape=json` has been supported since Nginx 1.11.8. On older versions, omit this parameter and rely on default escaping; never use `escape=none` for untrusted client data.

`user` here comes from `$remote_user` after Basic Authentication. Keep the user field only if needed for auditing and allowed by data policy; otherwise omit it or use an application-normalized identifier.

### 7.3. Data That Should Not Be Logged Directly

Do not add the following fields to admin access logs without explicit risk justification:

- `$http_authorization`: may contain Basic credentials or bearer tokens.
- `$http_cookie`: may contain session cookies.
- `$request` or `$request_uri`: may contain sensitive query strings.
- `$args`: contains all query parameters.
- Request body: may contain passwords, tokens, personal data, or form contents.
- `$http_referer`: may carry prior page URLs and query strings.
- Secrets, API keys, database URLs, or private keys emitted in application headers.

If path segments themselves contain personal data, consider omitting full URIs in favor of route labels or application-normalized identifiers.

### 7.4. Nginx Logs Do Not Replace Application Audit Logs

Nginx can log client IP, Basic username, method, URI, status, processing time, and upstream. Yet Nginx cannot know for certain which business object an operation altered, before/after values, or why the application permitted the action.

Actions such as adding/deleting users, changing roles, modifying configurations, exporting data, or exercising break-glass privileges require application-level audit events. Application logs should record actor, action, object, outcome, reason, and correlation ID per policy, without logging raw passwords, tokens, or session IDs.

### 7.5. Do Not Disable Logging on Sensitive Endpoints

Never use `access_log off` simply to avoid storing admin requests. Disabling logs destroys investigation trails and hampers anomaly detection.

Instead, choose a safe format, log only necessary fields, restrict readers, and enforce sensible retention. If high-volume health checks must be excluded from access logs, use explicit conditional logging while keeping audit logs on admin/status endpoints.

## 8. Securing Log Files on the Filesystem and Log Collectors

### 8.1. Separate Admin Log Directories

Example:

```text
/var/log/nginx/
├── access.log
├── error.log
├── admin/
│   ├── access.log
│   └── error.log
└── status/
    └── access.log
```

Separating logs allows independent owner/group permissions, read access, retention, and alerting for sensitive endpoints. Paths are examples; pick locations matching OS and log management conventions.

### 8.2. Minimum Filesystem Permissions

Example on Linux where root manages logs and the operations group has read-only access:

```bash
sudo install -d -o root -g adm -m 0750 /var/log/nginx/admin
sudo touch /var/log/nginx/admin/access.log
sudo touch /var/log/nginx/admin/error.log
sudo chown root:adm /var/log/nginx/admin/access.log
sudo chown root:adm /var/log/nginx/admin/error.log
sudo chmod 0640 /var/log/nginx/admin/access.log
sudo chmod 0640 /var/log/nginx/admin/error.log
```

This model assumes the master process can open/write log files and group `adm` is permitted to read. If Nginx runs non-root or under a dedicated service account, adjust owner/group to match actual processes. Never grant `777` or world-writable permissions.

Operators who only need to read logs should not have permission to edit/delete logs. Deployment accounts should not automatically hold read access to every log unnecessarily.

### 8.3. Protecting Logs at Rest

Logs may be read by privileged host users, backup systems, or collectors. Ensure you:

- Restrict read permissions and audit group memberships.
- Protect backups and exports to the same standard as original logs.
- Encrypt at rest and during transit across untrusted networks per policy.
- Log and monitor log access.
- Use centralized logging or controlled storage to limit tampering/deletion on source hosts.
- Alert if log writing stops or filesystems near capacity.

### 8.4. Rotation and Reopening Log Files

Logs must rotate to prevent unbounded growth and disk exhaustion. After `logrotate` renames or creates new files, Nginx must reopen log file descriptors. Trigger reopening via:

```bash
sudo nginx -s reopen
```

Or send `USR1` to the master process per your system's workflow. Never merely truncate an open file or assume Nginx automatically switches to a renamed file; workers keep writing to the old file descriptor.

Simple `logrotate` example:

```text
/var/log/nginx/admin/*.log {
    daily
    rotate 30
    missingok
    notifempty
    compress
    delaycompress
    sharedscripts
    postrotate
        /usr/sbin/nginx -s reopen
    endscript
}
```

Binary path, PID file, and retention days must match the target host. `rotate 30` is illustrative; real retention must align with legal, contractual, and internal policies.

### 8.5. Centralized Logging

Logs can be shipped to a central platform via agents or syslog. Across networks, use authenticated and encrypted transport per collector design. Never send logs containing tokens or personal data to external services without legal basis and matching data policies.

Preserve timestamps, host/service identities, and correlation IDs to join Nginx and backend logs. If logs convert to JSON, verify escaping and defenses against log injection from client data.

### 8.6. Capacity and Retention Limits

Excessive logs can fill disks and halt Nginx or applications from writing. Monitor:

```bash
df -h /var/log/nginx
du -sh /var/log/nginx
find /var/log/nginx -type f -name '*.log' -printf '%s %p\n'
```

`find` can incur heavy I/O when many files exist; run full tree inventories at an appropriate cadence. Rely on filesystem metrics and alerts rather than manual checks after incidents occur.

## 9. Client Addresses and Audit Logs Behind a Reverse Proxy

### 9.1. Establishing Trusted Source IPs

With a CDN, load balancer, or ingress ahead of Nginx, access logs may record the proxy's address instead of the client's. Configure the real IP module only for trusted proxies. Never accept forwarded headers from arbitrary sources.

Example:

```nginx
http {
    set_real_ip_from 10.20.0.5;
    set_real_ip_from 10.20.0.6;
    real_ip_header X-Forwarded-For;
    real_ip_recursive on;
}
```

Once set, `$remote_addr` reflects the client address determined across the trusted proxy chain. Verify with requests from legitimate networks and requests carrying forged `X-Forwarded-For` headers from untrusted networks.

### 9.2. Do Not Trust Client-Sent Identity Headers

If the backend consumes headers like `X-Authenticated-User` or `X-Admin-Role`, Nginx must overwrite client-supplied values. The backend may trust those headers only when paths to the backend are restricted to Nginx and headers originate from a trusted auth source.

Never use arbitrary client headers as proof of admin privilege. If propagating identity across services, design signed tokens/service identities or proper internal authentication mechanisms.

### 9.3. Correlation IDs

An admin request can traverse CDN, Nginx, API gateway, and backend. Correlation IDs link events across logs. If clients can supply their own request IDs, normalize/validate length and characters or mint fresh IDs at the trusted gateway. Never allow client data to inject new log lines via unescaped CR/LF characters or delimiters.

## 10. Reference Configuration Combining Admin, Status, and Logs

This example illustrates three separate surfaces. IPs, hostnames, certificates, and upstreams are placeholders to replace with your real environment.

```nginx
http {
    log_format admin_audit escape=json
        '{"time":"$time_iso8601",'
        '"client":"$remote_addr",'
        '"user":"$remote_user",'
        '"method":"$request_method",'
        '"uri":"$uri",'
        '"status":$status,'
        '"request_time":$request_time,'
        '"upstream":"$upstream_addr",'
        '"upstream_status":"$upstream_status",'
        '"upstream_time":"$upstream_response_time"}';

    upstream admin_backend {
        server 127.0.0.1:9000;
    }

    # Admin host binds only to private interface.
    server {
        listen 10.20.0.10:8443 ssl;
        server_name admin.example.internal;

        ssl_certificate     /etc/nginx/tls/admin/fullchain.pem;
        ssl_certificate_key /etc/nginx/tls/admin/privkey.pem;

        access_log /var/log/nginx/admin/access.log admin_audit;
        error_log  /var/log/nginx/admin/error.log warn;

        location ^~ /admin/ {
            satisfy all;

            allow 10.20.0.0/24;
            deny all;

            auth_basic "Admin portal";
            auth_basic_user_file /etc/nginx/auth/admin.htpasswd;

            proxy_pass http://admin_backend;
            proxy_set_header Host $host;
            proxy_set_header X-Real-IP $remote_addr;
            proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
            proxy_set_header X-Forwarded-Proto $scheme;
            proxy_set_header Authorization "";
        }
    }

    # Status intended solely for co-located agent.
    server {
        listen 127.0.0.1:8081;
        server_name localhost;

        access_log /var/log/nginx/status/access.log admin_audit;

        location = /basic_status {
            stub_status;
            allow 127.0.0.1;
            deny all;
        }
    }

    # If collector runs on another host, use private listener + TLS + auth.
    server {
        listen 10.20.0.10:8444 ssl;
        server_name metrics.example.internal;

        ssl_certificate     /etc/nginx/tls/metrics/fullchain.pem;
        ssl_certificate_key /etc/nginx/tls/metrics/privkey.pem;

        access_log /var/log/nginx/status/access.log admin_audit;

        location = /basic_status {
            stub_status;

            satisfy all;
            allow 10.20.0.0/24;
            deny all;

            auth_basic "Nginx metrics";
            auth_basic_user_file /etc/nginx/auth/metrics.htpasswd;
        }
    }
}
```

Before applying:

- Create log directories and password files with appropriate owner/group/mode.
- Ensure `10.20.0.10` is actually assigned on the Nginx host.
- Restrict firewalls so only management and monitoring subnets reach private ports.
- Ensure `admin_backend` is reachable only from Nginx.
- Confirm Nginx includes the `stub_status` module.
- Install valid certificates and verify TLS.
- If a load balancer sits in front, trust only exact proxy CIDRs in Real IP configuration.
- Verify no other locations expose bypass paths to the same admin backend.
- Run `nginx -t` before reloading and test both permitted and denied requests.

Do not copy the sample config verbatim if your host's listeners, user/group, certificates, modules, or network differ from the example.

## 11. Testing and Troubleshooting

### 11.1. Checking Config and Listeners

```bash
sudo nginx -t
sudo nginx -T
ss -lnt
```

Confirm:

- Admin listener binds only to management IP/interface.
- Local status binds only to loopback if the agent is co-located.
- No public listener serves admin/status.
- Exact/prefix locations and `allow`/`deny` rules match as intended.
- Password files and log directories carry appropriate permissions.

`nginx -T` can print internal details; never paste full output into public tickets or uncontrolled chats.

### 11.2. Testing Admin Access

| Test | Expected Outcome |
| --- | --- |
| Client outside allowlist, no credentials | Denied |
| Client inside allowlist, no credentials | 401 challenge |
| Client inside allowlist, wrong password | 401 |
| Client inside allowlist, valid password | Request forwarded to backend |
| Client outside allowlist, valid password | Denied by IP policy |
| Backend called directly from public network | Connection refused/unreachable |

With `satisfy all`, the client must satisfy both IP policy and authentication. If outcomes differ, inspect Real IP settings, `allow`/`deny` order, `satisfy`, and matched location.

### 11.3. Testing Status Endpoints

```bash
curl -i http://127.0.0.1:8081/basic_status
```

Expect basic status output (`Active connections`, `accepts`, `handled`, `requests`, `Reading`, `Writing`, `Waiting`). Test from another machine: connections to the loopback listener must fail because the port is not bound to a network interface.

If Nginx reports `unknown directive stub_status`, check build options:

```bash
nginx -V 2>&1
```

Look for `--with-http_stub_status_module`. If absent, install/build Nginx with the module or remove the status endpoint from configuration.

### 11.4. Auditing Log Format and Sensitive Data

Send a test request carrying a simulated query containing a marker string, then inspect the access log. When the format uses `$uri`, query strings are omitted from the URI field. Never use real passwords/tokens as test data.

Search for forbidden fields:

```bash
grep -R -E 'Authorization|Bearer |session|token=' /var/log/nginx/admin
```

This is a sample check, not an exhaustive scanner. You may also need to check log collectors, APM, application logs, and backups because sensitive data can be logged at other layers.

### 11.5. Distinguishing Common Errors

| Symptom | Possible Cause | Investigation Direction |
| --- | --- | --- |
| Admin always returns 403 | IP outside allowlist, wrong real IP, or earlier deny rule matched | Check `$remote_addr`, proxy chain, and rule order |
| Admin returns 401 despite right password | Wrong user file, hash, or worker cannot read file | Check auth file, permissions, and error log |
| IPs outside management network gain access | Public listener, `satisfy any`, or access rules not applied | Check `listen`, firewall, `satisfy`, and location |
| Status page exposed to Internet | Listener bound to `0.0.0.0`/public or missing `allow`/`deny` | Bind loopback/private, check firewall |
| `stub_status` reports unknown directive | Module not built | Check `nginx -V` and package |
| Status returns 404 | Wrong exact location, `server_name`, or listener | Check `Host` header, port, and location |
| Access log records no requests | `access_log off`, wrong path, or write permissions | Check inherited config, file owner, and error log |
| Logs grow too fast | Bot scans, loops, or verbose log format | Analyze statuses/paths, rate limits, and rotation |
| Query tokens appear in logs | Format uses `$request` or `$request_uri` | Switch to format omitting args and handle old logs per policy |
| Logs do not switch to new file after rotation | Nginx did not reopen log files | Send `nginx -s reopen` and verify `postrotate` |
| Client IP is always the load balancer | Missing real IP config or proxy not in trust list | Check `set_real_ip_from` and `real_ip_header` |
| Backend receives Basic `Authorization` | Proxy forwards `Authorization` header | Strip header via `proxy_set_header` if backend does not need it |

## 12. Lab: Protecting an Admin Endpoint and Status Page on Loopback

This lab runs a standalone Nginx instance on Linux. `/admin/` requires local IP and Basic Authentication; `/basic_status` binds solely to loopback. Access logs record method, URI path, and status without recording query strings or `Authorization` headers.

This lab uses HTTP on loopback only. Any environment reachable over real networks must use HTTPS and firewalls/private networks.

### 12.1. Creating Lab Directories

```bash
mkdir -p /tmp/nginx-admin-guard-lab/www/admin
mkdir -p /tmp/nginx-admin-guard-lab/auth
mkdir -p /tmp/nginx-admin-guard-lab/logs

printf 'Admin endpoint is protected.\n' \
  > /tmp/nginx-admin-guard-lab/www/admin/index.html
```

The commands assume worker user/group `www-data`. Substitute your system's actual group.

```bash
sudo chown -R root:www-data /tmp/nginx-admin-guard-lab/www
sudo find /tmp/nginx-admin-guard-lab/www -type d -exec chmod 0750 {} \;
sudo find /tmp/nginx-admin-guard-lab/www -type f -exec chmod 0640 {} \;

sudo chown root:www-data /tmp/nginx-admin-guard-lab/auth
sudo chmod 0750 /tmp/nginx-admin-guard-lab/auth

sudo chown root:adm /tmp/nginx-admin-guard-lab/logs
sudo chmod 0750 /tmp/nginx-admin-guard-lab/logs
```

The Nginx master needs permission to open log files; workers need read permission on web content and password files. If running Nginx under a non-root user, adjust log permissions for the service account.

### 12.2. Creating the Password File

Create a lab user using SHA-512 `crypt()` if supported by `htpasswd` and system `crypt()`:

```bash
sudo htpasswd -5 -c /tmp/nginx-admin-guard-lab/auth/users.htpasswd alice
sudo chown root:www-data /tmp/nginx-admin-guard-lab/auth/users.htpasswd
sudo chmod 0640 /tmp/nginx-admin-guard-lab/auth/users.htpasswd
```

Enter the password interactively. Never pass passwords directly on the command line. If the system lacks `-5`, use a hash format supported by Nginx and verify it in the lab environment.

### 12.3. Lab Nginx Configuration

Create `/tmp/nginx-admin-guard-lab/nginx.conf`:

```nginx
user www-data www-data;
worker_processes 1;
pid /tmp/nginx-admin-guard-lab/nginx.pid;
error_log /tmp/nginx-admin-guard-lab/logs/error.log warn;

events {
    worker_connections 128;
}

http {
    log_format admin_audit escape=json
        '{"time":"$time_iso8601",'
        '"client":"$remote_addr",'
        '"user":"$remote_user",'
        '"method":"$request_method",'
        '"uri":"$uri",'
        '"status":$status,'
        '"request_time":$request_time}';

    server {
        listen 127.0.0.1:18088;
        server_name localhost;

        location ^~ /admin/ {
            satisfy all;

            allow 127.0.0.1;
            deny all;

            auth_basic "Admin lab";
            auth_basic_user_file /tmp/nginx-admin-guard-lab/auth/users.htpasswd;

            alias /tmp/nginx-admin-guard-lab/www/admin/;
            index index.html;

            access_log /tmp/nginx-admin-guard-lab/logs/admin-access.log admin_audit;
        }
    }

    server {
        listen 127.0.0.1:18089;
        server_name localhost;

        location = /basic_status {
            stub_status;

            allow 127.0.0.1;
            deny all;

            access_log /tmp/nginx-admin-guard-lab/logs/status-access.log admin_audit;
        }
    }
}
```

This is a standalone main-level config. If your Nginx build lacks `stub_status`, remove the second server or install a build with the module. If the worker user differs from `www-data`, change the `user` directive and directory permissions accordingly. Never paste full `events`/`http` blocks into a running production config.

### 12.4. Validate and Start

```bash
sudo nginx -t -c /tmp/nginx-admin-guard-lab/nginx.conf
sudo nginx -c /tmp/nginx-admin-guard-lab/nginx.conf
```

Expect Nginx to report `syntax is ok` and `test is successful`.

### 12.5. Unauthenticated Admin Access

```bash
curl -i http://127.0.0.1:18088/admin/
```

Expect HTTP 401 and `WWW-Authenticate` header. File contents must not be returned.

### 12.6. Admin Access with Valid Password

```bash
curl -i -u alice http://127.0.0.1:18088/admin/
```

Curl prompts interactively for the password. Expect HTTP 200 and body `Admin endpoint is protected.`.

### 12.7. Test Wrong Password

```bash
curl -i -u alice http://127.0.0.1:18088/admin/
```

Enter an incorrect password. Expect 401 and no admin content returned.

### 12.8. Access the Status Page

```bash
curl -i http://127.0.0.1:18089/basic_status
```

Expect `Active connections`, `accepts`, `handled`, `requests`, `Reading`, `Writing`, and `Waiting`. Port 18089 binds strictly to loopback.

### 12.9. Inspect Access Logs

```bash
tail -n 30 /tmp/nginx-admin-guard-lab/logs/admin-access.log
tail -n 30 /tmp/nginx-admin-guard-lab/logs/status-access.log
tail -n 30 /tmp/nginx-admin-guard-lab/logs/error.log
```

Confirm logs capture method, path, status, and processing time. Query strings and `Authorization` headers are omitted by the sample format.

### 12.10. Check Listeners and Stop Lab

```bash
ss -lnt '( sport = :18088 or sport = :18089 )'
sudo nginx -s quit -c /tmp/nginx-admin-guard-lab/nginx.conf
```

`ss` output must show both listeners bound only to `127.0.0.1`. Stop Nginx after finishing tests. Delete the lab directory only after confirming it is test data and no process still uses it.

## 13. Practice Exercises

### Exercise A — Choosing a Listener for Status Pages

A monitoring agent runs on the same host as Nginx. Which address should the status endpoint bind to?

**Answer:** Loopback, such as `127.0.0.1:8081`. Other hosts cannot connect over network interfaces; `allow`/`deny` and access logs can still be added.

### Exercise B — Combining IP and Password

An admin endpoint is restricted to subnet `10.20.0.0/24` and users with valid passwords.

**Suggested Answer:**

```nginx
satisfy all;
allow 10.20.0.0/24;
deny all;
auth_basic "Admin";
auth_basic_user_file /etc/nginx/auth/admin.htpasswd;
```

Both IP policy and Basic Authentication must allow the request.

### Exercise C — Why Does the Allowlist Receive the Wrong IP?

Nginx sits behind a load balancer. Access logs record the load balancer's address for every request.

**Answer:** Nginx sees the load balancer as its direct peer. Configure real IP only for trusted proxies via `set_real_ip_from` and `real_ip_header`; never trust `X-Forwarded-For` from arbitrary sources.

### Exercise D — Why Do Query Tokens Appear in Logs?

The log format uses `$request_uri`.

**Answer:** `$request_uri` includes the query string. Switch to a format using `$uri` if only the path is needed, or emit a normalized route label; never log tokens or session secrets.

### Exercise E — `stub_status` Reports Unknown Directive

**Question:** What should be checked?

**Answer:** Check `nginx -V` to verify whether the build includes `--with-http_stub_status_module`. This module is not built by default in every Nginx binary.

### Exercise F — Logrotate Renamed the File, Yet Nginx Writes to the Old File

**Answer:** Nginx still holds the old file descriptor open. Send `nginx -s reopen` or `USR1` to the master process per PID/service configuration to open the new file.

### Exercise G — Are Nginx Logs Sufficient to Audit Admin Privilege Changes?

An admin sends `POST /admin/users/42/role`, and Nginx logs status 200.

**Answer:** Not sufficient. Nginx only records the HTTP request and response. The application must record actor, target object, action, result, and change reason per audit policy, without logging raw passwords/tokens/session IDs.

## 14. Deployment Checklist

- [ ] Inventoried all admin hosts, APIs, deploy routes, status pages, and log paths.
- [ ] Management listeners bind strictly to private interfaces or are firewall-restricted.
- [ ] TLS protects credentials and contents across all relevant network hops.
- [ ] Admin upstreams cannot be reached directly from public networks.
- [ ] `allow`/`deny` use accurate CIDRs, proper order, and end with `deny all` when needed.
- [ ] Client addresses behind load balancers are trusted only from verified proxy CIDRs.
- [ ] `satisfy all` is used whenever both IP allowlist and authentication are mandatory.
- [ ] `satisfy any` is used only under an explicit, approved grant policy.
- [ ] Basic Authentication does not replace application role/permission checks or CSRF protection.
- [ ] Password files stay outside the web root with minimal read permissions.
- [ ] Status pages use `stub_status` or status APIs matching the edition/module.
- [ ] `stub_status` binds strictly to loopback/private interfaces and restricts source access.
- [ ] Public health checks return only minimal information.
- [ ] Access logs use a dedicated format for sensitive endpoints.
- [ ] Log formats omit `Authorization`, cookies, tokens, passwords, request bodies, or sensitive query strings.
- [ ] URI paths are also reviewed if they might carry personal data.
- [ ] Error logs are not left at `debug` level long-term in production.
- [ ] Log directories and files have proper owner/group/mode permissions.
- [ ] Log backups and collectors enforce read controls, integrity, and secure transport.
- [ ] `logrotate` reopens files; disk usage and retention are monitored.
- [ ] Applications record audit events for privilege changes and administrative operations.
- [ ] Tested clients inside/outside allowlists, right/wrong passwords, status endpoints, and log outputs.
- [ ] Executed `nginx -t`, verified listeners with `ss`, and audited loaded config with `nginx -T`.

## 15. References

- [NGINX ngx_http_access_module](https://nginx.org/en/docs/http/ngx_http_access_module.html) — `allow`, `deny`, rule ordering, and inheritance.
- [NGINX ngx_http_stub_status_module](https://nginx.org/en/docs/http/ngx_http_stub_status_module.html) — `stub_status`, build option, and status fields.
- [NGINX ngx_http_log_module](https://nginx.org/en/docs/http/ngx_http_log_module.html) — `log_format`, `access_log`, buffering, syslog, and log variables.
- [NGINX Core Module](https://nginx.org/en/docs/ngx_core_module.html) — `error_log` and supported contexts.
- [OWASP Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html) — data to omit/redact, log protection, integrity, retention, and monitoring.

---

### Key Takeaways

Admin endpoints require dedicated network boundaries, authentication, and TLS; backends must never expose paths bypassing Nginx. When both IP and password are required, combine `allow`/`deny` with `satisfy all`. Status pages should bind to loopback if agents run on the same host; for remote monitoring, use private listeners, TLS, and authentication.

Logs are also sensitive data. Use deliberate log formats that omit `Authorization`, cookies, tokens, passwords, request bodies, or secret-bearing query strings. Protect log files with filesystem permissions, rotation, retention, and controlled collectors. Nginx access logs assist request investigations; business changes and admin privilege updates still require application-level audit events.
