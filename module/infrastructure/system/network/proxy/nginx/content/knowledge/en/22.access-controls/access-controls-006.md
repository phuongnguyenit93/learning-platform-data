# Combining Access Conditions with satisfy

## 1. Why Combine Multiple Access Conditions?

In the **NETWORK_PROXY_NGINX** module, Nginx is practiced as a web server and reverse proxy with virtual hosts, locations, upstreams, load balancing, TLS/HTTPS, caching, WebSocket, gRPC, access control, rate limiting, logging, and troubleshooting errors in front of backends. An internal service often needs multiple verification layers before forwarding a request:

- The client must come from an internal network or an allowed administrative address.
- The user must log in with a username/password.
- An external authentication service must confirm the user is authorized to access the resource.
- A JWT token or centralized login mechanism may be verified by the corresponding module.

Nginx provides the **satisfy** directive to combine results from several HTTP access control modules.

There are two modes:

- **satisfy all**: every access mechanism configured in scope must permit the request.
- **satisfy any**: at least one configured access mechanism must permit the request.

The default value is **all**.

For example, an administration page may require the client to both belong to the management network and pass Basic Authentication. In another case, a support portal might allow access if the client is on the management network **or** logs in with valid credentials.

The difference between AND and OR has direct security implications. With `any`, one satisfied condition suffices to bypass the remaining conditions. Therefore, you must clearly decide which conditions are considered sufficient to grant access.

### Learning Objectives

After this lesson, you can:

1. Explain the meaning of `satisfy all` and `satisfy any`.
2. Distinguish check results from `allow`/`deny`, Basic Authentication, and `auth_request`.
3. Design policies requiring multiple conditions simultaneously.
4. Design policies allowing any one of several authentication mechanisms.
5. Read AND/OR decision tables and predict HTTP statuses.
6. Understand `allow`/`deny` rule order and inheritance rules.
7. Combine IP allowlists with Basic Authentication or an authorization service.
8. Handle client addresses properly when Nginx sits behind a load balancer.
9. Distinguish access control from rate limiting and HTTP method restrictions.
10. Test configurations, logs, and permitted/denied access cases.

## 2. Where Does satisfy Operate?

The directive:

~~~nginx
satisfy all;
~~~

has the syntax:

~~~nginx
satisfy all | any;
~~~

The directive can be placed in these contexts:

- `http`
- `server`
- `location`

Default value:

~~~nginx
satisfy all;
~~~

It combines decisions from HTTP access modules supported by Nginx, including:

- **ngx_http_access_module**: client-address control via `allow` and `deny`.
- **ngx_http_auth_basic_module**: username/password authentication via HTTP Basic Authentication.
- **ngx_http_auth_request_module**: authorization via the result of a subrequest to another service.
- **ngx_http_auth_jwt_module**: JWT verification if the module is present in the running Nginx build; core docs record it since Nginx 1.13.10.
- **ngx_http_auth_oidc_module**: OpenID Connect integration when supported by the module and version; core docs record it since Nginx 1.27.4.

Additional modules may not be built or included in every Nginx package. Before using them, verify the exact binary, version, package, and provided features.

### 2.1. satisfy Is Not a General-Purpose Condition Engine

`satisfy` only combines decisions from the access modules listed in Nginx documentation. It does not combine arbitrary Nginx directives into general boolean expressions.

The following mechanisms serve distinct roles:

| Mechanism | Purpose | Directly Combined by satisfy? |
| --- | --- | --- |
| allow / deny | Allow or block by client address | Yes |
| auth_basic | Check username/password | Yes |
| auth_request | Call an external service for an authorization decision | Yes |
| auth_jwt / auth_oidc | Verify tokens or identity via corresponding module | Yes, if module is supported |
| limit_req | Limit request rate | No |
| limit_conn | Limit concurrent connections | No |
| limit_except | Restrict HTTP methods | Not a `satisfy` mechanism; can be used in the same location |
| proxy_cache | Cache responses | No |
| TLS client certificate | Verify client certificate during TLS handshake | Should not be treated as a `satisfy` branch of the HTTP modules above |

Rate limiting, method restrictions, and TLS can still be used alongside access control, yet they are evaluated by their own mechanisms. `satisfy` does not turn them into AND/OR branches.

The **allow** and **deny** directives together form a single access module decision. `satisfy` combines that IP decision with the result of Basic Authentication, `auth_request`, or another access module; it does not treat each individual `allow`/`deny` line as an independent branch.

## 3. Understanding satisfy all as Logical AND

With:

~~~nginx
satisfy all;
~~~

the request is permitted only if every configured and applicable access mechanism approves it.

For example, an administration page requiring both:

1. Client belongs to the management network.
2. User supplies valid Basic Authentication credentials.

~~~nginx
server {
    listen 443 ssl;
    server_name admin.example.test;

    ssl_certificate /etc/nginx/tls/admin-fullchain.pem;
    ssl_certificate_key /etc/nginx/tls/admin-privkey.pem;

    location /admin/ {
        satisfy all;

        allow 10.20.0.0/16;
        deny all;

        auth_basic "Admin area";
        auth_basic_user_file /etc/nginx/htpasswd-admin;

        proxy_pass http://admin_backend;
    }
}
~~~

Result:

- Clients outside the management network are denied even if they know the password.
- Clients inside the management network without valid credentials are prompted to authenticate or rejected.
- Only clients in the allowed network with valid credentials proceed to the backend.

This is the appropriate model when both factors are mandatory.

### 3.1. Decision Table for satisfy all

Suppose there are two mechanisms: IP check and Basic Authentication.

| IP Allowed? | Basic Auth Valid? | satisfy all |
| --- | --- | --- |
| Yes | Yes | Allow |
| Yes | No | Deny |
| No | Yes | Deny |
| No | No | Deny |

With more mechanisms, the same principle applies: every configured mechanism must approve.

### 3.2. satisfy all Is the Default

The following two configurations use the same combination mode:

~~~nginx
location /admin/ {
    satisfy all;
    allow 10.20.0.0/16;
    deny all;
    auth_basic "Admin";
    auth_basic_user_file /etc/nginx/htpasswd-admin;
}
~~~

and:

~~~nginx
location /admin/ {
    allow 10.20.0.0/16;
    deny all;
    auth_basic "Admin";
    auth_basic_user_file /etc/nginx/htpasswd-admin;
}
~~~

If `satisfy` is omitted, Nginx uses `all`. However, writing `satisfy all` explicitly in sensitive locations helps configuration readers understand the policy immediately.

## 4. Understanding satisfy any as Logical OR

With:

~~~nginx
satisfy any;
~~~

the request is permitted if at least one configured access module approves it.

For example, a support portal may allow:

- Clients from the internal operations network; **or**
- External users logging in with valid Basic Authentication.

~~~nginx
server {
    listen 443 ssl;
    server_name support.example.test;

    ssl_certificate /etc/nginx/tls/support-fullchain.pem;
    ssl_certificate_key /etc/nginx/tls/support-privkey.pem;

    location /support/ {
        satisfy any;

        allow 10.20.0.0/16;
        deny all;

        auth_basic "Support portal";
        auth_basic_user_file /etc/nginx/htpasswd-support;

        proxy_pass http://support_backend;
    }
}
~~~

Result:

- Clients in `10.20.0.0/16` are permitted by the IP branch, even without sending Basic credentials.
- Clients outside that network fail the IP branch yet can still be permitted if Basic Authentication succeeds.
- Clients outside the network without valid credentials are denied.

**This configuration intentionally allows the internal network to bypass the password.** Use it only when trusting every client on that network is an approved policy.

### 4.1. Decision Table for satisfy any

| IP Allowed? | Basic Auth Valid? | satisfy any |
| --- | --- | --- |
| Yes | Yes | Allow |
| Yes | No | Allow |
| No | Yes | Allow |
| No | No | Deny |

### 4.2. One Permitted Branch Can Bypass the Other Branch

This is the easiest place to introduce errors when switching from `all` to `any`.

Example:

~~~nginx
satisfy any;
allow 10.20.0.0/16;
deny all;
auth_basic "Admin";
auth_basic_user_file /etc/nginx/htpasswd-admin;
~~~

If a client is in the allowlist, the IP condition suffices to grant access. Basic Authentication is no longer mandatory for that client.

If the goal is requiring every administrator to log in, use `satisfy all` or design another authorization policy that fulfills the requirement.

### 4.3. Avoid allow all Inside satisfy any

Configuration:

~~~nginx
satisfy any;
allow all;
deny all;
auth_basic "Restricted";
auth_basic_user_file /etc/nginx/htpasswd;
~~~

already permits every client via the access module branch. Basic Authentication no longer restricts access as the configuration author might assume.

Audit every configured branch and ask: if only this single branch approves, should the request be permitted?

## 5. allow and deny: Rule Order Within the IP Branch

`ngx_http_access_module` checks rules in declaration order until it finds the first matching rule.

Example:

~~~nginx
location /internal/ {
    deny 192.0.2.25;
    allow 10.20.0.0/16;
    allow 192.0.2.0/24;
    deny all;
}
~~~

Result:

- `192.0.2.25` is denied by the first rule.
- Addresses in `10.20.0.0/16` are allowed.
- Addresses in `192.0.2.0/24`, except `.25`, are allowed.
- All remaining addresses are denied by `deny all`.

If `deny all` is placed before the allowlist, subsequent rules never get a chance to allow clients matched by the earlier rule.

### 5.1. IPv4, IPv6, and UNIX Socket Support

`allow` and `deny` support:

- A single IPv4 or IPv6 address.
- IPv4 or IPv6 CIDR.
- `all`.
- `unix:` to match UNIX-domain sockets in supported versions.

Example:

~~~nginx
location /ops/ {
    allow 10.20.0.0/16;
    allow 2001:db8:1200::/48;
    deny all;
}
~~~

The `2001:db8::/32` range is an IPv6 documentation prefix. Replace it with the actual prefix of your trusted network.

### 5.2. allow/deny Inheritance Rules

`allow`/`deny` directives are inherited from the previous configuration level **only if the current level declares no allow or deny directives at all**.

Example:

~~~nginx
server {
    allow 10.20.0.0/16;
    deny all;

    location /reports/ {
        # Inherits allow/deny from server.
    }

    location /public/ {
        allow all;
        # Rules at this location level replace the inherited rule set.
    }
}
~~~

When a location declares its own `allow`/`deny`, do not assume server-level rules are automatically added to the list. Write the complete policy in the location if a different rule set is needed.

## 6. Combining IP and Basic Authentication with satisfy all

This is a common pattern for protecting admin pages or internal documentation.

~~~nginx
location /admin/ {
    satisfy all;

    allow 10.20.0.0/16;
    deny all;

    auth_basic "Administration";
    auth_basic_user_file /etc/nginx/htpasswd-admin;

    proxy_pass http://admin_backend;
}
~~~

Meaning:

- `allow`/`deny` checks the client address.
- `auth_basic` requires a username/password.
- `auth_basic_user_file` points to the credentials file.
- `satisfy all` requires both mechanisms to permit the request.

### 6.1. Basic Authentication Must Traverse HTTPS

HTTP Basic Authentication sends credentials in the `Authorization` header as Base64-encoded text. Base64 is not security encryption; anyone reading traffic can recover the username/password.

Therefore:

- Enable TLS on endpoints requiring Basic Authentication.
- Use valid certificates.
- Protect the `htpasswd` file from public access.
- Grant file read access only to the necessary Nginx account.
- Use strong passwords and a credential rotation/revocation process.
- Never write the `Authorization` header into access logs.

### 6.2. auth_basic off Can Disable Inherited Authentication

If a server declares:

~~~nginx
server {
    auth_basic "Private site";
    auth_basic_user_file /etc/nginx/htpasswd;
}
~~~

a child location can disable Basic Authentication with:

~~~nginx
location /health/ {
    auth_basic off;
}
~~~

This can fit public health checks, yet can also inadvertently open a sensitive endpoint. When reviewing configurations, search for every occurrence of `auth_basic off` and verify its purpose.

## 7. Combining IP Allowlists with an Authorization Service via auth_request

When access rights depend on users, tenants, roles, or account status, an `htpasswd` file may be insufficient. Nginx can send a subrequest to an authorization service using **auth_request**.

Core rules:

- Subrequest returns 2xx: original request is permitted.
- Subrequest returns 401 or 403: rejected with the corresponding status.
- Other statuses are treated as authorization processing errors.
- On a 401 response, the `WWW-Authenticate` header from the subrequest is forwarded to the client.

The `ngx_http_auth_request_module` module has been available since Nginx 1.5.4 and is not built by default in every binary. When building from source, the module requires **--with-http_auth_request_module**; inspect the packages/build options of the actual instance.

### 7.1. Diagram

~~~text
Client
  |
  | GET /reports/monthly
  v
Nginx
  |
  +-- allow/deny: is client in internal network?
  |
  +-- auth_request: send subrequest to auth service
  |       |
  |       +-- 2xx  -> authorization pass
  |       +-- 401  -> authentication required
  |       +-- 403  -> access denied
  |       +-- other -> authorization error
  |
  +-- satisfy all: all mechanisms must approve
  |
  v
Reports backend
~~~

### 7.2. Configuration Requiring Both IP and Authorization Service

~~~nginx
http {
    upstream auth_service {
        server 10.20.2.20:8080;
    }

    upstream reports_backend {
        server 10.20.3.11:8080;
    }

    server {
        listen 443 ssl;
        server_name reports.example.test;

        ssl_certificate /etc/nginx/tls/reports-fullchain.pem;
        ssl_certificate_key /etc/nginx/tls/reports-privkey.pem;

        location /reports/ {
            satisfy all;

            allow 10.20.0.0/16;
            deny all;

            auth_request /_authorize;

            auth_request_set $authenticated_user
                $upstream_http_x_auth_user;

            proxy_set_header X-Authenticated-User $authenticated_user;
            proxy_set_header X-Original-URI $request_uri;

            proxy_pass http://reports_backend;
        }

        location = /_authorize {
            internal;

            proxy_pass http://auth_service/verify;

            proxy_pass_request_body off;
            proxy_set_header Content-Length "";

            proxy_set_header Host auth.internal;
            proxy_set_header X-Original-URI $request_uri;
            proxy_set_header X-Original-Method $request_method;
            proxy_set_header Authorization $http_authorization;
            proxy_set_header Cookie $http_cookie;
        }
    }
}
~~~

In this example:

- The client must reside within the allowlisted network.
- The authorization service must return 2xx.
- The subrequest passes URI, method, and required credential info to the auth service.
- `auth_request_set` extracts the `X-Auth-User` header from the authorization response.
- Nginx overwrites the `X-Authenticated-User` header sent to the reports backend with the value received from the trusted service.
- `location = /_authorize` uses `internal` so clients cannot call the internal endpoint directly.

The authorization service must validate credentials, permissions, and tenants according to application logic. Never trust a client-supplied identity header. Forward only identity verified by the auth service.

### 7.3. satisfy any with auth_request

`satisfy any` can be used if policy allows either access path:

- Client belongs to the trusted operations network; or
- Authorization service confirms the user has permission.

~~~nginx
location /partner-tools/ {
    satisfy any;

    allow 10.20.0.0/16;
    deny all;

    auth_request /_authorize;

    proxy_pass http://partner_backend;
}
~~~

When the client is inside `10.20.0.0/16`, the IP branch suffices to allow the request. Clients outside that network must be approved by the auth service.

Use this model only if the internal network is genuinely an independent authorization factor. If the auth service must validate users on every request, use `satisfy all`.

### 7.4. Handling Auth Service Errors

If the auth service fails to respond, returns 5xx, or times out, Nginx must not treat that as a successful authorization result.

Design:

- Appropriate timeouts for the subrequest.
- Multiple auth service instances if high availability is required.
- Logging and monitoring for subrequest statuses.
- Fail-closed policies for sensitive resources.
- Incident procedures when the auth service is disrupted.

With `satisfy any`, evaluate every other branch carefully: if an IP allowlist still permits access, requests may proceed along that branch without the auth service. That is a consequence of OR, not automatic fail-closed behavior.

## 8. Combining Basic Authentication and auth_request

Some systems require two distinct steps:

- Basic Authentication verifies credentials at Nginx.
- `auth_request` asks the application whether the authenticated user is authorized for the specific resource.

You can use:

~~~nginx
location /finance/ {
    satisfy all;

    auth_basic "Finance portal";
    auth_basic_user_file /etc/nginx/htpasswd-finance;

    auth_request /_finance_authorize;

    proxy_pass http://finance_backend;
}
~~~

If `allow`/`deny` is added, the IP condition must also pass.

This pattern is useful when Basic Authentication acts solely as a coarse login gate while the application checks resource-level permissions. However, avoid maintaining two independent identity systems without clear justification; provisioning, rotation, and revocation must remain consistent.

## 9. Combining JWT or OpenID Connect

Nginx core documentation lists `auth_jwt` and `auth_oidc` as modules that `satisfy` can combine with `access`, Basic Authentication, and `auth_request` in their respective editions/versions.

Conceptual illustration:

~~~nginx
location /api/private/ {
    satisfy all;

    allow 10.20.0.0/16;
    deny all;

    # Configure auth_jwt or auth_oidc per installed module.

    proxy_pass http://api_backend;
}
~~~

Do not copy this snippet as a complete configuration. JWT/OIDC requires additional settings for issuer, key/JWKS, audience, claims, and token policies per the module/edition in use.

If you need IP **or** JWT, `satisfy any` can express that policy. Yet if an allowed IP suffices, every client in that network can pass without a token. Verify whether that is intended.

## 10. Combining Access Control with Method Restrictions

`satisfy` does not restrict HTTP methods. To allow only GET/HEAD or specific methods, use a dedicated method control mechanism such as `limit_except`.

Example:

~~~nginx
location /downloads/ {
    satisfy all;

    allow 10.20.0.0/16;
    deny all;

    auth_basic "Downloads";
    auth_basic_user_file /etc/nginx/htpasswd-downloads;

    limit_except GET HEAD {
        deny all;
    }

    proxy_pass http://downloads_backend;
}
~~~

In this example:

- `satisfy all` requires both IP and Basic Authentication.
- `limit_except` blocks methods other than GET/HEAD.
- A POST request is not allowed merely because IP and password are valid.

Test methods separately with curl:

~~~bash
curl -i -X GET https://downloads.example.test/file
curl -i -X POST https://downloads.example.test/file
curl -i -X DELETE https://downloads.example.test/file
~~~

Do not confuse access authentication with operational authorization. Someone allowed to view documents is not necessarily allowed to upload, edit, or delete them.

## 11. Combining Access Control with Rate Limiting

A request may be authenticated and authorized yet still exceed rate limits. These two controls serve different purposes.

Example:

~~~nginx
http {
    limit_req_zone $binary_remote_addr
        zone=login_rate:10m
        rate=5r/m;

    server {
        location /login/ {
            satisfy all;

            allow 10.20.0.0/16;
            deny all;

            auth_basic "Login gateway";
            auth_basic_user_file /etc/nginx/htpasswd-operators;

            limit_req zone=login_rate burst=3 nodelay;
            limit_req_status 429;

            proxy_pass http://login_backend;
        }
    }
}
~~~

- `satisfy all` evaluates access rights.
- `limit_req` caps request rate by the defined key.
- `limit_req_status 429` sets the status when a request is rate-limited.
- A legitimate user can still be rate-limited if sending too many requests.

Similarly, `limit_conn` controls concurrent connections. `satisfy` does not bypass or merge these limits.

## 12. Client Address When Nginx Sits Behind a Reverse Proxy

`allow`/`deny` normally evaluates the client address seen by Nginx. If Nginx sits behind a load balancer or CDN, the TCP peer address may be the upstream proxy's IP.

Example:

~~~text
Client 203.0.113.25
      |
      v
Load balancer 198.51.100.10
      |
      v
Nginx
~~~

Without Real IP configured, Nginx sees `198.51.100.10`. Consequently, `allow`/`deny` may allow or block based on the load balancer's IP rather than the end client's IP.

### 12.1. Configuring Trusted Proxies

The HTTP Real IP module is not built by default in every Nginx binary. When building from source, `--with-http_realip_module` is required; verify the module is available before using Real IP directives.

Example:

~~~nginx
http {
    set_real_ip_from 198.51.100.10;
    set_real_ip_from 198.51.100.0/24;

    real_ip_header X-Forwarded-For;
    real_ip_recursive on;

    server {
        location /admin/ {
            satisfy all;

            allow 203.0.113.0/24;
            deny all;

            auth_basic "Admin";
            auth_basic_user_file /etc/nginx/htpasswd-admin;
        }
    }
}
~~~

The IPs and network ranges in this example are illustrative documentation addresses. Replace them with the exact addresses or CIDRs of trusted proxies/load balancers.

- `set_real_ip_from` defines which peers may supply replacement addresses.
- `real_ip_header` selects the header containing the client address.
- `real_ip_recursive on` finds the address outside trusted proxies in the header chain when multiple proxies exist.

**Never set `set_real_ip_from 0.0.0.0/0` or `::/0` to trust every source.** If clients connecting directly can supply `X-Forwarded-For`, blindly trusting headers allows IP spoofing and allowlist bypasses.

### 12.2. Verifying the Actual IP

You can log:

~~~nginx
log_format access_policy
    'remote=$remote_addr '
    'original_peer=$realip_remote_addr '
    'request="$request" '
    'status=$status';

access_log /var/log/nginx/access-policy.log access_policy;
~~~

- `$remote_addr` is the client address after Real IP module adjustment if configured.
- `$realip_remote_addr` retains the original peer address prior to replacement.

Compare both values to confirm Nginx trusts only the right proxies. Never use client-sent headers directly as proof of a trusted address.

## 13. Inheritance Rules and Location Matching

`satisfy`, `allow`/`deny`, `auth_basic`, and `auth_request` each have their own configuration scope. A selected location can change the policy relative to the server level.

### 13.1. allow/deny Inherit Only When the Current Level Declares No Rules

Example:

~~~nginx
server {
    allow 10.20.0.0/16;
    deny all;

    location /reports/ {
        # Inherits server allow/deny.
    }

    location /public/ {
        allow all;
        # Rules at this location replace the inherited rule set.
    }
}
~~~

Once a location contains an `allow` or `deny` directive, Nginx does not merge parent-level rules into that location's rule set.

### 13.2. auth_basic Can Be Inherited and Turned Off

~~~nginx
server {
    auth_basic "Private";
    auth_basic_user_file /etc/nginx/htpasswd;

    location /health/ {
        auth_basic off;
    }
}
~~~

Audit `auth_basic off` exceptions to verify they expose only intended endpoints.

### 13.3. Confirming Which Location Is Actually Selected

A request may be processed by:

- An exact location.
- A prefix location.
- A prefix with a priority modifier.
- A regex location.
- A new location after an internal redirect.

Do not place policy on one location and assume every related URI passes through it. Test the root URI, sub-URIs, direct files, and rewritten endpoints.

Run:

~~~bash
sudo nginx -T
sudo nginx -t
~~~

to inspect the effective configuration and validate syntax before reloading.

## 14. Common satisfy Design Mistakes

### 14.1. Using any When all Is Required

Example:

~~~nginx
satisfy any;
allow 10.20.0.0/16;
deny all;
auth_basic "Admin";
auth_basic_user_file /etc/nginx/htpasswd;
~~~

The author wanted both an internal IP and a password, yet `any` requires only one branch to allow. Clients on the internal network can enter without a password.

Change to `satisfy all` when both conditions are mandatory.

### 14.2. Forgetting deny all

Example:

~~~nginx
location /internal/ {
    allow 10.20.0.0/16;
}
~~~

Without a matching `deny` rule, other clients may not be blocked as intended. For allowlists, typically end with `deny all`:

~~~nginx
location /internal/ {
    allow 10.20.0.0/16;
    deny all;
}
~~~

### 14.3. Placing deny all Before the Allowlist

Incorrect example:

~~~nginx
location /internal/ {
    deny all;
    allow 10.20.0.0/16;
}
~~~

The `deny all` rule matches first and stops evaluation. Place specific rules before general rules.

### 14.4. Trusting X-Forwarded-For from Arbitrary Clients

If Nginx uses this header without restricting trusted proxies, clients can claim an allowed IP. Use the Real IP module with `set_real_ip_from` only for trusted proxies and block direct connection paths if the architecture requires it.

### 14.5. Treating Basic Authentication as Encryption

Basic Authentication does not encrypt credentials. Use HTTPS and never write the `Authorization` header to logs.

### 14.6. Treating satisfy as a Rate Limiter

`satisfy` does not limit request rates or connection counts. Use `limit_req`/`limit_conn` separately and monitor statuses generated by those directives.

### 14.7. Assuming auth_request Returning 500 Is a Normal Denial

`auth_request` treats statuses other than 2xx, 401, and 403 as errors. Check timeouts, 5xx responses, and auth service health. Design fail-closed behavior for sensitive resources and never rely on an auth service outage to grant access.

### 14.8. Testing from Only One Address

A `satisfy any` configuration may allow internal IPs while requiring passwords from external networks. If you test only from the internal network, you may miss that Basic Authentication is bypassed. Always test every branch and combination.

## 15. Logging and Troubleshooting Access Decisions

A useful access log:

~~~nginx
http {
    log_format access_policy
        'time=$time_iso8601 '
        'remote=$remote_addr '
        'peer=$realip_remote_addr '
        'request="$request" '
        'status=$status '
        'request_time=$request_time';

    server {
        access_log /var/log/nginx/access-policy.log access_policy;
    }
}
~~~

Common statuses:

| Status | Typical Meaning | What to Check |
| ---: | --- | --- |
| 200/2xx | Request permitted and backend succeeded | Check upstream and response. |
| 301/302 | Redirect before or after access policy | Check URI and target location. |
| 401 | Basic Authentication demands credentials or `auth_request` returned 401 | Check `WWW-Authenticate` and auth service. |
| 403 | `allow`/`deny` or authorization denied | Check IP after Real IP, rule order, and `auth_request`. |
| 429 | Rate limiting rejected request if `limit_req_status` configured | Check `limit_req` zone and rate. |
| 500 | Internal error or authorization subrequest error | Check error log and auth service. |
| 502/504 | Auth/backend upstream unavailable or timed out | Check connectivity, DNS, timeouts, and upstream logs. |

Never log passwords, `Authorization` headers, session cookies, or tokens. If request correlation is needed, use a request ID and log minimal info.

### 15.1. Diagnostic Commands

~~~bash
# Validate configuration.
sudo nginx -t

# Print entire loaded configuration.
sudo nginx -T

# View build options and modules.
nginx -V 2>&1

# Test request without credentials.
curl -i https://admin.example.test/admin/

# Test Basic Authentication.
curl -i -u operator https://admin.example.test/admin/
~~~

When testing Basic Authentication, curl prompts for the password if only the username is passed. Avoid putting passwords directly on the command line where they can leak via shell history or process lists.

## 16. Lab A: Combining IP and Basic Authentication with satisfy all

This lab verifies an AND policy. Only clients from a permitted network with valid credentials can access the resource.

### 16.1. Diagram

~~~text
Client
  |
  v
Nginx :8443
  |
  +-- IP allowlist
  |
  +-- Basic Authentication
  |
  +-- satisfy all
  |
  v
Protected backend
~~~

Prerequisites:

- Nginx HTTP access module.
- Nginx Basic Authentication module.
- Lab certificate for HTTPS.
- A backend or static response to observe outcomes.
- One client inside the allowlist network and one outside it.

### 16.2. Creating the Password File

Use `htpasswd` from Apache HTTP Server utilities:

~~~bash
sudo htpasswd -c /etc/nginx/htpasswd-lab operator
~~~

The command prompts interactively for the password. Ensure Nginx workers have read permission on the file and unrelated users cannot read it.

Prepare a lab backend at **127.0.0.1:9002** to return test content. Use a real backend or separate static server; do not use the `return` directive inside the location to simulate a protected response because `return` runs in the rewrite phase and can terminate the request before the access phase.

### 16.3. Configuration

~~~nginx
server {
    listen 8443 ssl;
    server_name access-lab.example.test;

    ssl_certificate /etc/nginx/tls-lab/server-fullchain.pem;
    ssl_certificate_key /etc/nginx/tls-lab/server-privkey.pem;

    location /protected/ {
        satisfy all;

        allow 10.20.0.0/16;
        deny all;

        auth_basic "Access lab";
        auth_basic_user_file /etc/nginx/htpasswd-lab;

        proxy_pass http://127.0.0.1:9002;
    }
}
~~~

Replace the CIDR with your actual lab network. Use the lab backend to observe responses after the access phase permits the request; do not replace `proxy_pass` with `return` in this example because `return` can finish the request in the rewrite phase before access checks execute.

### 16.4. Testing

Test from a client inside the allowlist network:

~~~bash
# Without credentials.
curl -i https://access-lab.example.test:8443/protected/

# With credentials.
curl -i -u operator https://access-lab.example.test:8443/protected/
~~~

Expected results:

- Missing/invalid credentials: 401.
- Valid credentials and allowed IP: 200.
- Valid credentials but IP outside allowlist: 403.

If you have only one lab machine, use two network namespaces/VMs or two hosts with different addresses to test the IP policy. You cannot simulate a real client address simply by adding `X-Forwarded-For` when Nginx does not trust a proxy sending that header.

## 17. Lab B: Replacing satisfy all with satisfy any

Use the same Lab A configuration but change:

~~~nginx
satisfy any;
~~~

Keep `allow`/`deny` and Basic Authentication unchanged.

Retest from both networks:

| Client | Credentials | Expected Result |
| --- | --- | --- |
| Allowed IP | None | 200 |
| Allowed IP | Valid | 200 |
| IP outside allowlist | Valid | 200 |
| IP outside allowlist | None or wrong | 401/403 depending on access/auth branch evaluated |

What to observe: clients inside the allowlist network are allowed by the IP branch without needing a password. External clients must pass Basic Authentication.

After the lab, restore `satisfy all` if the real policy requires both IP and password.

## 18. Lab C: Combining IP and auth_request

This lab demonstrates checking IP together with an authorization service. Use a mock auth service in the lab environment; do not connect to a production authentication service.

### 18.1. Nginx Configuration

~~~nginx
http {
    upstream lab_auth {
        server 127.0.0.1:9001;
    }

    upstream lab_app {
        server 127.0.0.1:9002;
    }

    server {
        listen 127.0.0.1:8080;
        server_name localhost;

        location /reports/ {
            satisfy all;

            allow 127.0.0.1;
            deny all;

            auth_request /_auth;

            proxy_pass http://lab_app;
        }

        location = /_auth {
            internal;

            proxy_pass http://lab_auth/verify;
            proxy_pass_request_body off;
            proxy_set_header Content-Length "";
            proxy_set_header X-Original-URI $request_uri;
            proxy_set_header X-Original-Method $request_method;
        }
    }
}
~~~

### 18.2. Auth Service Responses

Configure the mock auth service to return these responses:

- 204 or 200: allow.
- 401: login required.
- 403: permission denied.
- 500: authorization service error.

Send a test request:

~~~bash
curl -i http://127.0.0.1:8080/reports/monthly
~~~

When the auth service returns 2xx and the IP matches the allowlist, the request is forwarded to the app backend. When the auth service returns 401/403, Nginx rejects with the corresponding status.

Replace `satisfy all` with `satisfy any` to observe the impact of the IP branch. Because loopback is allowed, the request may be permitted by IP without approval from the auth service. This directly illustrates the difference between AND and OR.

### 18.3. Testing the Internal Endpoint

Try calling directly:

~~~bash
curl -i http://127.0.0.1:8080/_auth
~~~

Expected result: 404 because a location with `internal` does not serve direct client requests. This request may only be called internally via `auth_request`.

## 19. Troubleshooting: Mistakes Combining Access Conditions

| Symptom | Possible Cause | How to Check |
| --- | --- | --- |
| Internal clients need no password despite Basic Auth configured | `satisfy any` lets the IP branch suffice | Switch to `satisfy all` if passwords are mandatory. |
| User with right password still gets 403 | IP outside allowlist under `satisfy all` | Check `$remote_addr` and CIDR. |
| External client still has access | `satisfy any` and Basic Auth succeeded, or `allow all` | Inspect every access branch. |
| All clients get 403 | `deny all` placed before allowlist or actual IP differs from expected | Check rule order and Real IP. |
| Allowlist works on one location yet fails on another | Child location `allow`/`deny` replaces inherited rule set | Run `nginx -T` and explicitly write rules in the location. |
| Basic Auth never prompts | `auth_basic off` or request matched another location | Check location matching and inheritance. |
| Basic Auth always returns 401 | Wrong credentials, unreadable file, or unsupported hash | Check `htpasswd` and error log. |
| `auth_request` always returns 500 | Auth service unavailable or invalid status | Check subrequest, upstream status, and timeouts. |
| `auth_request` returns 401 when 403 expected | Auth service returned wrong denial type | Distinguish unauthenticated from authenticated-but-unauthorized. |
| Auth service approves yet request still gets 403 | `satisfy all` has another access branch denying | Check `allow`/`deny` and other access modules. |
| IP allowlist admits wrong users | Nginx trusts `X-Forwarded-For` from untrusted sources | Narrow `set_real_ip_from` and block direct access. |
| Nginx sees load balancer IP instead of client | Real IP or PROXY protocol not properly configured | Check peer, `real_ip_header`, and trusted proxies. |
| Client sends forged `X-Forwarded-For` and is allowed | Trusted proxy range too broad or traffic bypasses proxy | Trust only real proxies and restrict connection paths. |
| Valid request gets 429 | `limit_req` operates independently of `satisfy` | Check rate limit zone and burst. |
| POST denied despite all access checks passing | `limit_except` or method policy blocking | Check HTTP method and location. |
| Health check unreachable | Health endpoint inherits auth/access policy | Design a narrow exception and ensure no other resources open. |
| PURGE or admin API accessed unexpectedly | One `satisfy any` branch is too permissive | Audit every grant path and logs. |

### Diagnostic Workflow

1. Identify the server and location chosen for the URI.
2. Check whether `satisfy` is currently `all` or `any`; if omitted, it defaults to `all`.
3. List the access modules actually configured in the location.
4. Check `allow`/`deny` order and inheritance rules.
5. Check Basic Authentication and the user file.
6. If `auth_request` is used, inspect subrequest URI, status, headers, and timeouts.
7. Check the client address after Real IP, not merely the `X-Forwarded-For` header.
8. Correlate statuses 401, 403, 429, 500, and 502/504.
9. Check `limit_req`, `limit_conn`, and `limit_except` as independent layers.
10. Test combinations of IP/credentials/authorization to uncover `any` branches unintentionally granting access.
11. Never log passwords, cookies, or tokens.
12. Run `nginx -t` and `nginx -T` before reloading.

## 20. satisfy Policy Design Checklist

Before deploying:

- State the policy in plain language: are all conditions required, or only one?
- List every access module participating in the decision.
- Choose `satisfy all` if every condition is mandatory.
- Choose `satisfy any` only if each individual branch is genuinely sufficient to grant access.
- Place specific `allow` rules before general `deny` rules.
- Verify `allow`/`deny` inheritance in child locations.
- Confirm `auth_basic` is not unexpectedly disabled.
- If using `auth_request`, explicitly specify 2xx, 401, 403, and service errors.
- Trust IPs/headers only from verified proxies.
- Use HTTPS for Basic Authentication.
- Restrict read permissions on password files and secrets.
- Audit locations reached via internal redirects or rewrites.
- Apply `limit_req`/`limit_conn` and method policies separately where needed.
- Test every combination of IP, credentials, and authorization.
- Monitor logs for 401/403/429 and auth service errors.
- Review policy after every location or reverse proxy change.

## 21. Exercises and Self-Check Questions

### Exercise 1. Designing an AND Policy

An admin page permits only staff on the VPN and requires login via Basic Authentication. Write the appropriate `satisfy` configuration. Explain the outcome when the IP is right but the password is wrong.

### Exercise 2. Designing an OR Policy

A support portal allows staff on the operations network direct access, while external partners must log in. Write a `satisfy any` configuration and describe the risk of expanding the CIDR.

### Exercise 3. Reading a Decision Table

Given three mechanisms: IP allowlist, Basic Authentication, and `auth_request`. Build a result table for `satisfy all` and `satisfy any` across pass/fail combinations. Explain the case where `auth_request` returns 500.

### Exercise 4. Fixing allow/deny Order

The following configuration does not work as expected:

~~~nginx
location /internal/ {
    deny all;
    allow 10.20.0.0/16;
}
~~~

Fix the order and explain why the first matching rule decides the outcome.

### Exercise 5. Combining auth_request

A report is accessible only from the corporate network and the auth service must confirm the user holds role `analyst`. Write a configuration with `satisfy all`, `auth_request`, and an internal authorization location.

### Exercise 6. Analyzing satisfy any

A location uses `satisfy any` with `allow 10.20.0.0/16`, `deny all`, and `auth_basic`. An internal user sends no credentials and still gains access. Explain whether this is an Nginx bug or a consequence of the policy.

### Exercise 7. Real IP and Trusted Proxies

Nginx sits behind two load balancers. Describe how to configure `set_real_ip_from`, `real_ip_header`, and `real_ip_recursive`. Why must arbitrary addresses sending `X-Forwarded-For` not be trusted?

### Exercise 8. Access Control and Rate Limiting

An API allows only valid users and at most 10 requests/second per IP. Which directive determines access rights? Which directive limits rate? Why does `satisfy` not replace `limit_req`?

### Exercise 9. Location Inheritance

A server has `allow`/`deny` at the server level. A child location adds a single `allow` directive. Explain why the server-level rule set is no longer inherited intact.

### Exercise 10. Comprehensive Testing

Design a test matrix covering internal/external IP, valid/invalid/missing Basic Auth, and `auth_request` pass/401/403/500. Define expected statuses and edge cases requiring separate verification.

### Self-Check Questions

1. What values does `satisfy` accept?
2. What is the default value of `satisfy`?
3. Which logical operation does `satisfy all` represent?
4. Which logical operation does `satisfy any` represent?
5. Which access modules are listed by Nginx core for `satisfy`?
6. In what order are `allow`/`deny` evaluated?
7. Why must `deny all` be placed after an allowlist?
8. What happens if `satisfy any` is set and the IP allowlist passes while Basic Auth fails?
9. When should `satisfy all` be used?
10. When is `satisfy any` appropriate?
11. What does `auth_request` returning 2xx mean?
12. What does `auth_request` returning 401 or 403 mean?
13. Why is a status other than 2xx/401/403 from `auth_request` treated as an error?
14. Why should an `auth_request` location use `internal`?
15. What information can `auth_request_set` extract from a subrequest?
16. Why does Basic Authentication require HTTPS?
17. What effect can `auth_basic off` have on inherited configuration?
18. How are `allow`/`deny` inherited in child locations?
19. Why must `set_real_ip_from` be restricted?
20. What are the roles of `real_ip_header` and `real_ip_recursive`?
21. Does `satisfy` control `limit_req` or `limit_conn`?
22. Does `satisfy` replace `limit_except`?
23. Why test both internal and external clients?
24. What information should be logged for troubleshooting without leaking credentials?

## 22. Key Takeaways

- **satisfy all** is the default and requires every configured access mechanism to permit the request.
- **satisfy any** permits the request when at least one configured access mechanism approves it.
- Access modules listed by Nginx core include `access` (`allow`/`deny`), `auth_basic`, `auth_request`, `auth_jwt`, and `auth_oidc` where supported by the module/version.
- `allow`/`deny` evaluates rules sequentially up to the first match; for allowlists, place `deny all` at the end.
- `satisfy any` with an IP allowlist and Basic Authentication means clients in the allowlist can enter without a password.
- `satisfy all` is appropriate when both IP and authentication are required; `satisfy any` is appropriate only when each branch alone is a sufficient grant condition.
- `auth_request` uses a subrequest: 2xx permits, 401/403 denies, other statuses are errors.
- An `auth_request` location should be protected with `internal`; identity from the auth service must be verified and overwrite client headers before forwarding to the backend.
- `allow`/`deny` is inherited from a parent level only when the current level declares no `allow` or `deny`.
- Basic Authentication requires HTTPS; never log `Authorization` or passwords.
- When behind a proxy, trust addresses/headers only from proxies declared via `set_real_ip_from`.
- `satisfy` does not replace rate limiting, method restrictions, TLS policies, or application authorization.
- Always test individual pass/fail branches and AND/OR combinations before deploying to production.

### Official References for Cross-Checking

- Nginx — Core module (satisfy): https://nginx.org/en/docs/http/ngx_http_core_module.html#satisfy
- Nginx — HTTP access module (allow/deny): https://nginx.org/en/docs/http/ngx_http_access_module.html
- Nginx — HTTP Basic Authentication module: https://nginx.org/en/docs/http/ngx_http_auth_basic_module.html
- Nginx — HTTP auth request module: https://nginx.org/en/docs/http/ngx_http_auth_request_module.html
- Nginx — HTTP Real IP module: https://nginx.org/en/docs/http/ngx_http_realip_module.html
- Nginx — Building from sources (module build options): https://nginx.org/en/docs/configure.html

Hostnames, IPs, CIDRs, accounts, upstreams, and certificates in the examples are illustrative only. Before production, verify actual modules, selected locations, client addresses behind trusted proxies, `all`/`any` policies, and every branch capable of granting access.
