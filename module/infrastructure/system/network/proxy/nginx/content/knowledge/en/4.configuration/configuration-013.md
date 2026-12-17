# Distinguishing Process Environment Variables from Nginx Configuration Variables

## 1. Problem: Same Variable Symbol, Two Different Mechanisms

In the **NETWORK_PROXY_NGINX** module, learners practice configuring Nginx as a web server and reverse proxy with virtual hosts, locations, upstreams, load balancing, TLS/HTTPS, caching, WebSocket, gRPC, access control, rate limiting, and logging. When deploying the same Nginx configuration in front of different backends across local, staging, and production, a common need is passing the backend address via **environment variables**. However, many people confuse operating-system process environment variables with **Nginx configuration variables**.

For example, a shell exports:

~~~bash
export BACKEND_HOST=127.0.0.1
export BACKEND_PORT=3000
~~~

Yet inside an Nginx configuration file, the following **does not automatically** replace **$BACKEND_HOST** with **127.0.0.1**:

~~~nginx
# Example illustrating a mistaken expectation:
server {
    listen 8080;
    location /api/ {
        proxy_pass http://$BACKEND_HOST:3000;
    }
}
~~~

If Nginx has no registered configuration variable with that name, validation may report **unknown "backend_host" variable**. Notably, adding **env BACKEND_HOST;** to the Nginx file **also does not create a configuration variable named $BACKEND_HOST**.

These are two separate concepts:

- **Process environment variable**: a key–value pair supplied by the shell, systemd, container runtime, or parent process to a running process, such as **BACKEND_HOST**, **APP_MODE**, or **TZ**.
- **Nginx variable**: managed by Nginx and its modules, such as **$host**, **$request_uri**, **$remote_addr**, and **$upstream_addr**. Many are populated per request or connection.

This lesson explains where they differ, when each is processed, and how to use them properly when deploying reverse proxies.

### Learning Outcomes

After this lesson, you can distinguish both kinds of variables, understand the **env** directive, use Nginx variables in headers and logs, define variables with **map** or **set**, render templates with **envsubst** while preserving runtime variables, and troubleshoot deployment issues.

## 2. Comparison Table

| Property | Process environment variable | Nginx variable |
| --- | --- | --- |
| Examples | **BACKEND_HOST**, **APP_MODE**, **BACKEND_PORT** | **$host**, **$scheme**, **$request_uri**, **$upstream_response_time** |
| Who provides/creates it? | Parent process, shell, service manager, container runtime | Nginx core, HTTP modules, directives like **map**, **set** |
| Representation | **BACKEND_HOST=api.internal** | **$host** or **$request_uri** in configuration |
| Scope | Specific to a process's environment; child processes may inherit | Contexts and variable lifecycle rules defined by Nginx |
| When formed? | Typically when the process starts | At config load, on evaluation, or during request processing |
| Does value depend on request? | Normally no | Many do, such as **$host** and **$remote_addr** |
| Usable interchangeably? | **No** | **No** |
| Purpose | Deployment-time config, supplying data to scripts/modules | HTTP headers, logging, routing, cache keys, access limits |
| Changing value | Requires updating environment / recreating or restarting process appropriately | Varies per request, or edit config and reload when needed |

The **$** symbol in a shell and in an Nginx configuration looks identical, yet two completely different processors interpret it. For instance, **$BACKEND_HOST** in a shell command reads the shell environment; **$host** in an Nginx directive reads the HTTP variable provided by Nginx.

## 3. Three Stages: Startup, Config Load, and Request Handling

~~~mermaid
flowchart TD
    A["Shell / systemd / Docker<br/>BACKEND_HOST=api.internal"]
    B["Startup process environment"]
    T["Template rendering step<br/>envsubst (if used)"]
    F["Complete Nginx configuration"]
    M["Nginx master reads config"]
    W["Nginx worker"]
    R["HTTP request: Host, URI, headers"]
    V["Nginx variables: $host, $request_uri,<br/>$remote_addr, $upstream_addr"]
    O["Reverse proxy / response / logs"]
    A --> B
    B --> T
    T --> F
    F --> M
    M --> W
    R --> W
    W --> V
    V --> O
    B -. "env in main preserves value for process/supporting modules" .-> M
~~~

**Stage 1 – Process creation:** the shell or service manager supplies environment variables when spawning the process. Nginx normally strips most inherited environment variables except **TZ**; **env** at the main level can request keeping specific variables.

**Stage 2 – Reading configuration:** Nginx parses directives, contexts, and configuration variables. To inject backend addresses from environment variables, a script or entrypoint must **render a template file beforehand**. Nginx's config parser does not perform that substitution by default.

**Stage 3 – Handling HTTP:** workers accept requests and evaluate **$host**, **$scheme**, **$remote_addr**, etc. per request. Upstream variables such as **$upstream_addr** or **$upstream_response_time** become meaningful once upstream interaction occurs.

This separation explains why **BACKEND_HOST** can remain fixed for a deployment while **$host** still varies across requests hitting the same worker.

## 4. Process Environment and the env Directive

### 4.1. Where Does the Environment Come From?

On Linux, an environment may be set by a shell:

~~~bash
export APP_MODE=staging
export BACKEND_HOST=127.0.0.1
export BACKEND_PORT=3000
~~~

When Nginx is launched by systemd, the service environment comes from unit settings like **Environment=** or **EnvironmentFile=**. In containers, values are supplied via **docker run --env**, Compose, or container-platform deployment specs.

Exporting a variable in one terminal window does not inject it into an Nginx instance already started earlier by systemd. Environments belong to **individual processes**, not a global mutable store shared across running processes.

### 4.2. What Does the env Directive in main Do?

~~~nginx
# main: outside all blocks.
env APP_MODE;
env BACKEND_HOST;
env WORKER_LABEL=nginx-edge-01;

events {
    worker_connections 1024;
}

http {
    server {
        listen 8080;
        location = /health {
            return 200 "ok";
        }
    }
}
~~~

- **env APP_MODE;** tells Nginx to preserve an existing environment variable named APP_MODE.
- **env BACKEND_HOST;** requests preserving BACKEND_HOST.
- **env WORKER_LABEL=nginx-edge-01;** sets an environment variable named WORKER_LABEL.

This directive helps libraries and modules that genuinely inspect the process environment. It **does not register** those names as HTTP variables usable with **$** inside **proxy_pass**, **log_format**, or **proxy_set_header**.

A common misconception:

~~~nginx
env BACKEND_HOST;

http {
    server {
        listen 8080;
        location /api/ {
            # The env directive above does not create $BACKEND_HOST.
            # proxy_pass http://$BACKEND_HOST:3000;
            return 200 "Example only";
        }
    }
}
~~~

**env** is valid only in the **main** context, never inside **http**, **server**, or **location**. Extension modules may provide ways to read environment variables, but only according to each module's own documentation; do not assume Nginx's built-in parser does this.

### 4.3. Can You Change the Environment and Reload?

Normally **nginx -s reload** instructs the master to re-read configuration and coordinate new workers; it does not pick up newly exported variables from an external shell, nor does it re-run external template-rendering scripts. When environment variables generate configuration files, re-render the files before validating and reloading. When the process environment itself must change, update/restart the service via your deployment mechanism.

For example, in Docker, changing environment variables in deployment manifests typically requires recreating or restarting the workload with the new environment. Reloading Nginx inside an existing container **does not re-run the container entrypoint**.

## 5. Built-in Nginx Variables: Dynamic per Request or Upstream

| Variable | Meaning | Use case |
| --- | --- | --- |
| **$host** | Request host per Nginx priority order, falling back to server name | Host header, logging, routing |
| **$http_host** | Raw HTTP Host header if sent | Inspecting client-supplied host |
| **$request_uri** | Original URI including query string | Logging, inspecting original URL |
| **$uri** | Current processed/normalized URI, mutable by internal redirects | Serving files, rewrites |
| **$args** | Query parameter string | Inspecting query arguments |
| **$remote_addr** | Peer IP seen by Nginx, affected by real-IP config if enabled | Logging, access control, rate limiting |
| **$scheme** | Protocol accepted by Nginx, usually http or https | X-Forwarded-Proto |
| **$http_user_agent** | User-Agent header value | Request observation |
| **$request_id** | Request ID generated by Nginx | Tracing between Nginx and backend |
| **$upstream_addr** | Actual upstream address contacted if used | Load-balancing diagnostics |
| **$upstream_status** | Upstream response status if available | Diagnosing backend errors |
| **$upstream_response_time** | Upstream response time | Measuring backend latency |
| **$request_time** | Request processing time at Nginx | Measuring proxy latency |

When Nginx answers directly without calling an upstream, **$upstream_...** variables lack upstream data and appear as **-** in logs. When upstreams are retried, a variable may contain multiple values.

**$remote_addr** is distinct from an environment variable named REMOTE_ADDR. Behind a load balancer, the peer IP is not necessarily the end user's IP; rely on forwarded headers only after establishing trusted upstream proxies.

### 5.1. Variables in Access Logs

~~~nginx
http {
    log_format gateway
        '$remote_addr host=$host "$request" '
        'status=$status rt=$request_time '
        'upstream=$upstream_addr urt=$upstream_response_time';

    access_log /var/log/nginx/access.log gateway;

    server {
        listen 8080;
        location = /health {
            return 200 "ok";
        }
    }
}
~~~

**log_format** belongs in **http** context; **access_log** can be placed in **http**, **server**, or **location**. Variables inside logs are evaluated by Nginx against actual request activity without needing matching environment variables.

### 5.2. Variables in Reverse Proxies

~~~nginx
http {
    upstream api_pool {
        server 127.0.0.1:3000;
    }

    server {
        listen 8080;

        location /api/ {
            proxy_set_header Host $host;
            proxy_set_header X-Real-IP $remote_addr;
            proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
            proxy_set_header X-Forwarded-Proto $scheme;
            proxy_set_header X-Request-ID $request_id;
            proxy_pass http://api_pool;
        }
    }
}
~~~

**$host** and **$scheme** are evaluated per request. Backends can receive varying headers without reloading Nginx. Do not blindly trust client-sent HTTP Host or other headers; if backends use them to build links, redirects, or security decisions, restrict accepted virtual hosts.

## 6. Variables Created by map and set

### 6.1. map in http Context

~~~nginx
http {
    map $host $site_label {
        default              "unknown";
        api.example.test     "api";
        docs.example.test    "docs";
    }

    log_format named_site '$remote_addr site=$site_label "$request" $status';

    server {
        listen 8080;
        server_name api.example.test docs.example.test;
        access_log /var/log/nginx/access.log named_site;

        location / {
            proxy_set_header X-Site-Label $site_label;
            proxy_pass http://127.0.0.1:3000;
        }
    }
}
~~~

**$site_label** is an **Nginx configuration variable** created by map from **$host**. No **SITE_LABEL** environment variable is needed. Map values are usually evaluated when referenced. **map** must be declared inside **http**, never inside **server** or **location**.

A practical WebSocket example using map:

~~~nginx
http {
    map $http_upgrade $connection_upgrade {
        default upgrade;
        '' close;
    }

    server {
        listen 8080;

        location /ws/ {
            proxy_http_version 1.1;
            proxy_set_header Upgrade $http_upgrade;
            proxy_set_header Connection $connection_upgrade;
            proxy_pass http://127.0.0.1:9000;
        }
    }
}
~~~

**$http_upgrade** reads the Upgrade header; **$connection_upgrade** is an Nginx variable created by map. No environment variable named CONNECTION_UPGRADE is required.

### 6.2. set in server or location

~~~nginx
http {
    server {
        listen 8080;
        set $site_stage "demo";

        location = /health {
            add_header X-Site-Stage $site_stage always;
            return 200 "ok";
        }
    }
}
~~~

The rewrite module's **set** directive creates/assigns Nginx variables in supported contexts such as **server**, **location**, or valid **if** blocks. **set** does not run shell commands or modify the process environment. When mapping multiple rules by Host/header, map is usually clearer.

### 6.3. $uri Differs from $request_uri

**$request_uri** keeps the original request URI (usually including query string), while **$uri** represents the current URI and can change during Nginx rewrites or internal redirects. They are two Nginx variables with different semantics and evaluation timing; do not use them interchangeably in proxies, cache keys, or redirects.

## 7. Using Environment Variables to Generate Configs: Templates and envsubst

Goal: reuse a single Nginx template across local, staging, and production where backend IP/host/port vary. The straightforward solution is rendering a **template** into a real Nginx config file **before Nginx reads it**.

### 7.1. Templates Containing Both Environment Placeholders and Nginx Variables

Suppose the main configuration includes **include /etc/nginx/conf.d/*.conf;** inside **http**. Template **gateway.conf.template** is designed for direct insertion into http context:

~~~nginx
# gateway.conf.template
upstream api_pool {
    server $BACKEND_HOST:$BACKEND_PORT;
}

server {
    listen 8080;
    server_name gateway.example.test;

    location /api/ {
        proxy_set_header Host $host;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
        proxy_pass http://api_pool;
    }
}
~~~

In this template:

- **$BACKEND_HOST** and **$BACKEND_PORT** are placeholders replaced from environment variables **once at render time**.
- **$host**, **$proxy_add_x_forwarded_for**, and **$scheme** are Nginx variables that **must remain intact** in the rendered file so workers evaluate them per request.

Never run envsubst indiscriminately over every variable name in a template; if the shell lacks **host** or **scheme**, unrestricted envsubst replaces them with empty strings, breaking config syntax or behavior.

### 7.2. Replace Only Explicitly Whitelisted Deployment Variables

Linux shell example with **envsubst** (usually part of gettext):

~~~bash
export BACKEND_HOST=127.0.0.1
export BACKEND_PORT=3000

# Single quotes preserve $ in the variable list passed to envsubst.
envsubst '$BACKEND_HOST $BACKEND_PORT' \
    < /etc/nginx/templates/gateway.conf.template \
    > /etc/nginx/conf.d/gateway.conf

# Reload only when validation passes.
nginx -t && nginx -s reload
~~~

Write permissions to target paths are required; paths and service management tools vary across installations. Perform reload only where authorized to modify the running service.

After rendering cleanly, the resulting **gateway.conf** looks like:

~~~nginx
upstream api_pool {
    server 127.0.0.1:3000;
}

server {
    listen 8080;
    server_name gateway.example.test;

    location /api/ {
        proxy_set_header Host $host;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
        proxy_pass http://api_pool;
    }
}
~~~

The backend address is now a static value in the Nginx config, while runtime Nginx variables remain intact.

**envsubst** is a text-substitution tool running outside Nginx. It does not inspect requests, track backend health, or participate in Nginx load balancing.

### 7.3. Validate Inputs Before Rendering

If **BACKEND_HOST** is unset, **server $BACKEND_HOST:$BACKEND_PORT;** renders as **server :3000;** and fails. If a placeholder contains semicolons or newlines from an untrusted source, injected text can corrupt Nginx semantics or syntax.

Validate beforehand:

~~~bash
if [ -z "$BACKEND_HOST" ] || [ -z "$BACKEND_PORT" ]; then
    echo "Missing backend configuration" >&2
    exit 1
fi
~~~

This is **shell syntax**, not nginx.conf syntax. In production, also validate hostname format and numeric port range, reject control characters, and render files safely. **nginx -t** verifies syntax and load conditions, not whether the backend returns valid responses.

### 7.4. Docker and Entrypoints

Some Nginx images—including many official images—provide an entrypoint that renders templates from conventional paths like **/etc/nginx/templates/*.template** into **/etc/nginx/conf.d/** at container startup. This depends on the specific image and entrypoint; directly installed Nginx or custom images do not offer this automatically.

When updating environment variables in Docker Compose or Kubernetes, you generally must re-apply/restart the workload so the new process gets the updated environment and re-runs the template script. Sending a reload signal to Nginx inside a running container **does not re-run the entrypoint**.

### 7.5. When Can Nginx Variables Be Used in proxy_pass?

Nginx allows certain configuration variables in **proxy_pass** where syntax/context supports them. However, Nginx variables created by **set** or **map** still differ from environment variables. Using variables in `proxy_pass` introduces specific DNS resolution, URI handling, and upstream selection rules; evaluate carefully before replacing a static upstream with a dynamic target. When the goal is simply swapping backends across deployment environments, **rendering a static upstream** is usually easier to audit.

## 8. Diagnosing Common Confusions

| Symptom / expectation | Cause | Resolution |
| --- | --- | --- |
| **BACKEND_HOST** set in shell, yet Nginx reports **unknown variable** | Environment name does not become an Nginx variable | Render template or use an actually supported module feature |
| Added **env BACKEND_HOST;** yet **$BACKEND_HOST** still fails | env preserves environment, does not create HTTP variables | Use valid Nginx variables or template rendering |
| **env directive is not allowed here** | Placed env inside http/server/location | Move env to main |
| **map directive is not allowed here** | Placed map inside server/location | Move map to http |
| **set directive is not allowed here** | Placed set inside http | Use a supported context or switch to map |
| **$host** becomes empty after rendering | envsubst replaced runtime variables too | Pass explicit variable whitelist to envsubst |
| Reloaded yet still hits old backend | File was not re-rendered or process environment unchanged | Inspect rendered file, environment update flow, and reload |
| Syntax error right after rendering | Empty/malformed env var or invalid characters injected | Validate input values, inspect rendered file, run nginx -t |
| HTTP 502/504 despite passing nginx -t | Backend wrong port, down, protocol mismatch, or timeout | Check backend connectivity, error log, upstream metrics |
| Wrong IP used for rate limiting | Trusting X-Forwarded-For directly or missing real-IP setup | Trust only controlled proxies; check what IP Nginx sees |

A classic bug when running envsubst without a variable list:

~~~nginx
# In template:
proxy_set_header Host $host;

# If envsubst replaces $host with empty string:
proxy_set_header Host ;
~~~

The rendered file may break syntax; in other directives, it can even remain syntactically valid while behaving wrong. Always inspect the actual files Nginx loads.

## 9. Layer-by-Layer Verification Workflow

### Layer 1: Environment Where Rendering Runs

Verify deployment variables exist **inside the exact process executing the render script**. Avoid dumping the entire environment to logs, as it may contain credentials, tokens, or secrets. Seeing a variable in an admin's interactive terminal does not prove the container entrypoint sees it.

### Layer 2: Rendered Nginx Configuration Files

~~~bash
nginx -T
nginx -t
~~~

**nginx -T** displays loaded configuration and included files, catching stale backends or blanked-out runtime variables. **nginx -t** checks syntax and loading conditions. `nginx -T` output may contain sensitive config data; review before saving or sharing.

### Layer 3: Live Requests and Upstream Variables

~~~nginx
http {
    log_format gateway_debug
        '$remote_addr "$request" status=$status '
        'backend=$upstream_addr upstream_status=$upstream_status '
        'upstream_time=$upstream_response_time';

    access_log /var/log/nginx/access.log gateway_debug;

    server {
        listen 8080;
        server_name gateway.example.test;

        location /api/ {
            proxy_pass http://127.0.0.1:3000;
        }
    }
}
~~~

Send a test request:

~~~bash
curl -i -H 'Host: gateway.example.test' \
    http://127.0.0.1:8080/api/health
~~~

In access logs, **$upstream_addr** shows which backend Nginx tried, while **$upstream_status** and **$upstream_response_time** show upstream response and latency when upstream data exists. Combine error logs, backend status, and direct backend probes to separate template bugs from network or app failures.

## 10. Security When Using Environment Variables and Rendered Configs

Environment variables are handy for deployment, yet **not inherently secret-safe**. Values can leak through diagnostic tools, CI logs, process inspection, or rendered files. When Nginx acts as a shared gateway:

- Avoid embedding passwords, tokens, or TLS private key contents directly in logs, response headers, or config files visible in **nginx -T**.
- For TLS, prefer referencing certificate/key files with strict permissions or supported secret mechanisms.
- Restrict read permissions on templates, rendered configs, and logs.
- Never substitute HTTP client-controlled values directly into Nginx config templates.
- Trust **X-Forwarded-For** or similar headers only after configuring trust boundaries for upstream proxies.

Values feeding cache keys, rate limiting, and access control must rely on verified Nginx variables, never guessed from environment-like names.

## 11. Practice: One Template for Three Environments

| Environment | BACKEND_HOST | BACKEND_PORT |
| --- | --- | --- |
| Local | 127.0.0.1 | 3000 |
| Staging | staging-api.internal | 8080 |
| Production | prod-api.internal | 8080 |

**Requirement:** one Nginx template containing **upstream api_pool**, a virtual host listening on port 8080, and **location /api/** forwarding requests to the matching backend while adding **X-Request-ID** for tracing.

Complete the following:

1. Write a template with placeholders **$BACKEND_HOST** and **$BACKEND_PORT** in the upstream definition.
2. Inside **location /api/**, use Nginx variables **$host**, **$scheme**, and **$request_id** for backend headers.
3. Write an envsubst command replacing only those two environment variables while preserving all Nginx variables.
4. Render once per environment; verify backend addresses change in the rendered file while virtual host/location structure remains identical.
5. Validate with **nginx -t**, then send **curl** with the matching Host and observe access/error logs.
6. Explain why **env BACKEND_HOST;** in main cannot replace template rendering.
7. Analyze the failure if unrestricted envsubst replaces **$request_id** with an empty string.

The expected outcome is reusing one Nginx structure where upstream targets adapt per environment while runtime variables continue evaluating per request.

## 12. Key Points to Remember

- **Environment variables** are process-level data; **Nginx variables** are managed by Nginx/modules. Both can use **$** in different contexts without automatically connecting.
- The **env** directive in **main** preserves/sets environment entries for processes and modules that read them; it **does not** create matching HTTP variables.
- **map** in **http** and **set** in supported contexts create/assign Nginx variables without altering the process environment.
- **envsubst** processes templates **before Nginx loads configuration**. Substitute only a whitelist of deployment variables so **$host**, **$scheme**, and other runtime variables stay intact.
- When troubleshooting, trace **deployment environment → rendered files → nginx -t/nginx -T → live requests and upstream logs**.
