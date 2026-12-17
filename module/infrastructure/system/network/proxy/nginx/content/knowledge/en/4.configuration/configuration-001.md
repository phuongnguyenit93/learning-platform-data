# Directive Syntax, Semicolons, Blocks, and Comments in Nginx

## 1. Lesson Objectives

In the **Configuration** chapter of the **NETWORK_PROXY_NGINX** module, learners will practice using Nginx as a web server and reverse proxy: from virtual hosts, `location`, `upstream`, load balancing, and TLS/HTTPS to caching, WebSocket, gRPC, access control, rate limiting, logging, and diagnosing errors in front of backends. Before learning those features, it is necessary to read and write the **Nginx configuration language** accurately.

After this lesson, you can:

1. Distinguish between **simple directives** and **block directives**; know when a `;` is required and when to use `{ }`.
2. Read the nested structure of `events`, `http`, `server`, `location`, and `upstream` blocks.
3. Write comments with `#`, organize configurations into multiple files via `include`, and use quotation marks when parameters contain spaces or special characters.
4. Identify errors such as missing semicolons, extra semicolons, mismatched braces, wrong parameter counts, and directives placed in the wrong context.
5. Validate the configuration with `nginx -t` before applying changes and understand the limitations of this check.

> **Scope:** This lesson focuses on configuration file syntax and structure. HTTP examples use illustrative addresses and ports; installing Kubernetes or a real backend is not required to understand the grammar.

## 2. Nginx Configuration Is a Sequence of Directives

Nginx does not use JSON, YAML, or a general-purpose programming language syntax. Configuration files are **sequences of directives** consisting of a directive name and parameters, separated by spaces, tabs, or newlines. Directives have two basic forms.

### 2.1. Simple Directives: Ending with a Semicolon

General form:

```text
directive_name param_1 param_2 ... ;
```

Examples:

```nginx
worker_processes auto;
listen 8080;
server_name app.example.test;
root /srv/www/app;
proxy_read_timeout 30s;
```

How to read `listen 8080;`:

- `listen`: directive name.
- `8080`: parameter passed to this directive.
- `;`: directive terminator.

Each directive requires its own number and type of parameters. Not every directive accepts multiple values. For example, `server_name` can take multiple hostnames, whereas `root` requires a single path. Some directives have optional parameters or default values; check the documentation for **that specific directive**.

**Important rule:** a newline does not terminate a directive. The `;` character determines where a simple directive ends.

```nginx
# The following two forms are equivalent:
server_name app.example.test api.example.test;

server_name
    app.example.test
    api.example.test
;
```

Although Nginx allows spanning across multiple lines, place `;` immediately after the last parameter for readability and easier troubleshooting.

### 2.2. Block Directives: Opening with `{`, Closing with `}`

General form:

```text
block_name [parameter] {
    child_directive_1 ...;
    child_directive_2 ...;
}
```

Example:

```nginx
server {
    listen 8080;
    server_name app.example.test;

    location /api/ {
        proxy_pass http://127.0.0.1:9000;
    }
}
```

In this example, `server` and `location` are block directives. `listen`, `server_name`, and `proxy_pass` are simple directives.

- `{` marks the **start** of the configuration inside the block.
- `}` marks the **end** of the block.
- Directives inside must follow the **context** permitted by Nginx.
- **Do not place `;` immediately after `}`** of a block such as `server`, `http`, `location`, or `upstream`.

A block may take a parameter before `{`: `location /api/ { ... }`, `upstream backend { ... }`. Some blocks do not take parameters: `events { ... }`, `http { ... }`.

### 2.3. Quick Identification Rules

| What you see | How to interpret | Terminating character |
| --- | --- | --- |
| `listen 8080;` | Simple directive with parameter | `;` |
| `server_name a.example.test b.example.test;` | Simple directive with multiple parameters | `;` |
| `server { ... }` | Block directive | `}` |
| `location /api/ { ... }` | Block with parameter `/api/` | `}` |
| `include /etc/nginx/conf.d/*.conf;` | Simple directive used to load other configurations | `;` |

Common mistakes:

```nginx
# WRONG: missing semicolon
listen 8080

# WRONG: extra semicolon after a block
server {
    listen 8080;
};

# CORRECT
server {
    listen 8080;
}
```

The "WRONG" patterns are for illustration only and must not be inserted into a running configuration.

## 3. Contexts Determine Where Directives Can Be Placed

An Nginx file has a nested structure. The outermost region, not enclosed in any `{ }` pair, is called the **main context**. Blocks create child contexts. For example, `http` contains HTTP processing configuration; `server` inside `http` declares a virtual host; `location` inside `server` selects how to handle a URI.

```mermaid
flowchart TD
    A["main context: top-level configuration"] --> B["events { ... }"]
    A --> C["http { ... }"]
    C --> D["upstream api_backend { ... }"]
    C --> E["server { ... }"]
    E --> F["location / { ... }"]
    E --> G["location /api/ { ... }"]
```

| Context | Typical location/meaning | Illustrative directives |
| --- | --- | --- |
| `main` | Outside all blocks | `worker_processes`, `pid`, `include`, `events`, `http` |
| `events` | Configuration block for event-level connection processing | `worker_connections` |
| `http` | Configuration block for HTTP | `include`, `log_format`, `upstream`, `server`, `map` |
| `server` in `http` | HTTP virtual host | `listen`, `server_name`, `root`, `location` |
| `location` | How to handle requests matching a URI | `proxy_pass`, `try_files`, `return` (depending on directive) |
| `upstream` in `http` | Backend server group used for load balancing | `server` (defines backend), `least_conn`, `keepalive` |

A directive name may appear in multiple contexts with corresponding meanings, but **not every directive can be placed everywhere**. For example:

```nginx
# WRONG: location cannot be placed directly in main context
location /api/ {
    proxy_pass http://127.0.0.1:9000;
}

# WRONG: server_name does not belong in events context
events {
    server_name app.example.test;
}
```

Nginx typically reports errors such as `"location" directive is not allowed here` or `"server_name" directive is not allowed here`. Both `;` and braces may be syntactically valid, yet the configuration still fails because the **context is invalid**.

### 3.1. Same Name `server`, Potentially Different Meanings

```nginx
http {
    upstream api_backend {
        server 127.0.0.1:9000;
        server 127.0.0.1:9001;
    }

    server {
        listen 8080;
        server_name api.example.test;

        location / {
            proxy_pass http://api_backend;
        }
    }
}
```

Inside `upstream`, `server 127.0.0.1:9000;` is a **simple directive** declaring a backend and **must end with `;`**. Inside `http`, `server { ... }` is a **block directive** for a virtual host and **closes with `}`**. The same word `server` does not mean the same grammar or role in every context.

Other modules also open their own contexts. For example, `stream { ... }` is used when an appropriate TCP/UDP processing module is present; HTTP `http`/`server` cannot be arbitrarily replaced with `stream`/`server` while keeping HTTP directives. When encountering `"directive is not allowed here"`, inspect the context tree and module documentation.

### 3.2. Context and Configuration Inheritance

Some directives may be declared at multiple levels, such as `http`, `server`, and `location`, and follow inheritance/override rules from parent to child. However, **there is no rule that "every directive in a parent automatically applies to children"**. Some modules merge or do not inherit when the same directive type appears at a child level; order and scope can differ. When you need to predict the behavior of `add_header`, `proxy_set_header`, rate limiting, or caching, read the exact context and inheritance description for that specific directive.

## 4. Semicolons, Whitespace, and Newlines

Nginx uses whitespace as parameter delimiters. A directive can usually be written on a single line, or split across multiple lines as long as it has not ended with `;` or opened a block.

```nginx
# CORRECT: single line
proxy_set_header X-Forwarded-Proto $scheme;

# CORRECT: multiple lines, ; at the end
proxy_set_header
    X-Forwarded-Proto
    $scheme
;

# CORRECT: a block can be placed across multiple lines
location /api/
{
    proxy_pass http://127.0.0.1:9000;
}
```

Although valid, follow the familiar layout: `location /api/ {` on the same line, each child directive on its own line, and consistent indentation.

**Do not confuse terminating characters with characters inside parameters.** The `:` in `http://` or `127.0.0.1:9000` is unrelated to `;`; `/` separates path segments; `$host` is a variable name. These characters do not terminate a directive on their own.

A subtle error:

```nginx
# WRONG: Nginx continues reading after 8080 because ; is missing
server {
    listen 8080
    server_name app.example.test;
}
```

Nginx may interpret the following part as additional parameters to `listen`, then report an invalid number or value of parameters. **The error message may point to the next directive**, not necessarily the exact spot where you forgot `;`.

## 5. Comments with the Hash Symbol `#`

Use `#` to leave notes for configuration readers. Everything from `#` to the end of the line is not processed as a directive, provided the `#` appears **outside a quoted string**.

```nginx
# Virtual host configuration for the demo application
server {
    listen 8080; # HTTP port for testing
    server_name app.example.test;

    # Path /api/ goes to the internal backend
    location /api/ {
        proxy_pass http://127.0.0.1:9000;
    }

    # location /old/ {
    #     return 410;
    # }
}
```

Comments can occupy a whole line or follow a completed directive. To disable multiple lines, place `#` on **each line**. C-style block comment syntax (`/* ... */`) is not valid comment syntax in Nginx configuration.

Example when a parameter contains `#`:

```nginx
# Use quotes to keep # as part of the value:
add_header X-Demo-Note "release #1" always;

# A separate comment still starts after the directive:
add_header X-Environment "staging" always; # testing environment only
```

**Note:** `#` inside a quoted value is data. In complex values containing `;`, `#`, spaces, or braces, manage quotation marks and escaping properly; if quotes are omitted, the parser may misinterpret directive or comment boundaries.

### 5.1. Comments Should Explain *Why*

Instead of writing:

```nginx
# Proxy pass forwards to backend
proxy_pass http://127.0.0.1:9000;
```

use comments that clarify assumptions or rationale:

```nginx
# Preserve the /api/... URI so the backend handles the /api/ prefix itself.
proxy_pass http://127.0.0.1:9000;
```

Comments explaining why a value was chosen, where certificates are managed, or special conditions are far more useful than repeating the directive name. Avoid putting tokens, passwords, or secret keys in either directives or comments when the configuration may be viewed or copied.

## 6. Quotes, Escaping, and Variables in Parameters

### 6.1. Quotes Group Multiple Words into One Parameter

Example:

```nginx
server {
    listen 8080;

    # Header value containing spaces is kept as a single parameter:
    add_header X-Description "Nginx reverse proxy" always;

    location = /health {
        default_type text/plain;
        return 200 "service healthy";
    }
}
```

If quotes are omitted in a directive that accepts only a single value containing spaces, the words are split into multiple parameters and easily cause an error. Nginx accepts single or double quotation marks for many parameters; some special characters may require backslash escaping. Escaping rules and variable support depend on the directive and module, so **do not treat everything inside quotes as an expression in a programming language**.

### 6.2. Nginx Variables Begin with `$`

Some directives allow using built-in variables or variables created by modules:

```nginx
location /api/ {
    proxy_set_header Host $host;
    proxy_set_header X-Real-IP $remote_addr;
    proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
    proxy_set_header X-Forwarded-Proto $scheme;

    proxy_pass http://127.0.0.1:9000;
}
```

Here `$host` is the host value Nginx determines for the request, `$remote_addr` is typically the peer address Nginx sees, and `$scheme` is the protocol on the connection to Nginx. With an upstream proxy/load balancer in front, `$remote_addr` is not necessarily the end-user IP; obtaining the real address requires appropriate configuration and trusted sources.

Do not confuse `$uri` with `$request_uri`: `$request_uri` is the original request URI including the query string, while `$uri` is the current normalized URI and may change during internal processing. When logging, writing rewrites, or proxying, choose variables according to their actual meaning.

### 6.3. Path-Like or URL-Like Values Are Still Parameters

```nginx
root /srv/www/example;
proxy_pass http://127.0.0.1:9000;
include /etc/nginx/conf.d/*.conf;
```

`/`, `.`, `:`, and `*` belong to the value; the directive terminator is still `;`. The `*` in an `include` path is a glob pattern handled by the include mechanism, not a block starter.

## 7. `include`: Splitting Files Without Creating a New Context

A real-world Nginx configuration usually spans multiple files: a main file (often `nginx.conf`), virtual host groups, upstreams, TLS, or shared rules. `include` instructs the parser to read the specified files **at the location of the include directive**.

Example layout:

```text
/etc/nginx/
├── nginx.conf
├── conf.d/
│   └── api.conf
└── snippets/
    └── proxy-headers.conf
```

`nginx.conf` may declare:

```nginx
worker_processes auto;

events {
    worker_connections 1024;
}

http {
    include /etc/nginx/conf.d/*.conf;
}
```

Because `api.conf` is loaded **inside `http`**, it can contain `server` blocks without adding a second `http`:

```nginx
# /etc/nginx/conf.d/api.conf
server {
    listen 8080;
    server_name api.example.test;

    location /api/ {
        include /etc/nginx/snippets/proxy-headers.conf;
        proxy_pass http://127.0.0.1:9000;
    }
}
```

A snippet loaded inside `location` can contain:

```nginx
# /etc/nginx/snippets/proxy-headers.conf
proxy_set_header Host $host;
proxy_set_header X-Real-IP $remote_addr;
proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
proxy_set_header X-Forwarded-Proto $scheme;
```

Every directive in an included file must still be placed in the right context and terminated with valid syntax. `include` itself is a **simple directive**, so it always requires `;`.

**Operational notes:**

- There is no rule that all `*.conf` files are automatically loaded. They only take effect when the active configuration file has a matching `include`.
- Directories, filenames, and paths depend on how Nginx is installed. Paths shown here illustrate common Linux layouts.
- The placement of `include` determines the context of the loaded content; copying a file containing `server { ... }` inside `location` causes a context error.
- If included files declare duplicate directives, behavior may be valid, overriding, or an error depending on the directive. Do not rely on glob file ordering to resolve configuration conflicts without explicit verification.

## 8. Complete Configuration Example: From Syntax to Reverse Proxy

Suppose a web application serves static files at `/srv/nginx-demo` and an API listens on `127.0.0.1:9000`, `127.0.0.1:9001`. The file below illustrates a complete structure at the `main`, `events`, `http`, `upstream`, `server`, and `location` levels. Every `;` and `{ }` has a specific role.

```nginx
# nginx.conf: learning example, assuming backends and web directory already exist.
worker_processes auto;

events {
    worker_connections 1024;
}

http {
    # An HTTP backend pool
    upstream api_backend {
        server 127.0.0.1:9000;
        server 127.0.0.1:9001;
    }

    # Virtual host receiving requests on port 8080
    server {
        listen 8080;
        server_name localhost;

        root /srv/nginx-demo;
        index index.html;

        # Exact match for /health
        location = /health {
            default_type text/plain;
            return 200 "ok";
        }

        # Static files; return 404 if file does not exist
        location /assets/ {
            try_files $uri =404;
        }

        # Proxy all requests starting with /api/
        location /api/ {
            proxy_set_header Host $host;
            proxy_set_header X-Real-IP $remote_addr;
            proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;

            # No trailing / on URL: preserve the /api/ prefix
            proxy_pass http://api_backend;
        }
    }
}
```

### 8.1. Reading the Configuration Layer by Layer

1. `worker_processes auto;` is a simple directive in `main`.
2. `events { ... }` contains `worker_connections 1024;`. `events` ends with `}`.
3. `http { ... }` contains all HTTP configuration.
4. `upstream api_backend { ... }` declares the backend group. The two lines `server 127.0.0.1:9000;` and `server 127.0.0.1:9001;` are simple directives.
5. `server { ... }` declares the HTTP virtual host on port `8080`.
6. `location = /health { ... }` is an exact match; `location /assets/` and `location /api/` are prefix locations.
7. `proxy_pass http://api_backend;` references the upstream name and forwards HTTP requests to the backends.

The `proxy_pass` example above does not include a trailing `/` on the upstream URL because we want to preserve the request path. If you write `proxy_pass http://api_backend/;` inside `location /api/`, Nginx applies the URI prefix replacement rule: `/api/users` usually becomes `/users` at the backend. This is a **routing behavior change**, not a change in `;` syntax.

### 8.2. Extended Examples Still Use the Same Syntax

When learning TLS/HTTPS, caching, WebSocket, gRPC, and rate limiting, new directives still follow the same two syntactic forms:

```nginx
# Standalone patterns; place only in the appropriate context/module in real configs.

# TLS in HTTP server:
# listen 443 ssl;
# ssl_certificate /etc/nginx/certs/fullchain.pem;
# ssl_certificate_key /etc/nginx/certs/privkey.pem;

# Proxy cache (declare zone in http, enable in server/location):
# proxy_cache_path /var/cache/nginx keys_zone=demo:10m;
# proxy_cache demo;

# WebSocket over HTTP proxy:
# proxy_set_header Upgrade $http_upgrade;
# proxy_set_header Connection "upgrade";

# gRPC:
# grpc_pass grpc://127.0.0.1:50051;

# Request rate limiting (define zone in http):
# limit_req_zone $binary_remote_addr zone=per_ip:10m rate=10r/s;
# limit_req zone=per_ip burst=20 nodelay;

# Access logging:
# access_log /var/log/nginx/access.log;
```

The `#` lines above are syntax examples only and are **not enabled**. To deploy in practice, uncomment them, place directives in the right context, prepare certificates, backends, cache directories, and protocol headers, and verify the corresponding modules. Do not simply remove every `#` and treat it as a production-ready configuration.

## 9. Detecting and Fixing Common Syntax Errors

| Situation | Wrong example | How to fix |
| --- | --- | --- |
| Missing `;` | `listen 8080` | `listen 8080;` |
| Adding `;` after a block | `server { ... };` | `server { ... }` |
| Missing `{` | `location /api/ proxy_pass ...;` | `location /api/ { proxy_pass ...; }` |
| Missing `}` | Opening `http {` then reaching end of file | Close all blocks properly, from inside out |
| Wrong context | `proxy_pass` in `main` | Move directive into a valid context, usually `location` |
| Wrong parameter count | `listen 8080 8081;` | Split into `listen 8080;` and `listen 8081;` if intending to listen on both |
| Confusing backend definition and virtual host | `server 127.0.0.1:9000 { }` in `upstream` | Use `server 127.0.0.1:9000;` |
| Missing `;` after `include` | `include /etc/nginx/conf.d/*.conf` | `include /etc/nginx/conf.d/*.conf;` |
| Using C-style multiline comments | `/* note */` | Use `#` on each line |
| Splitting a parameter containing spaces | `add_header X-Note build stable;` | `add_header X-Note "build stable";` (depending on context/directive version) |

When reading error messages, prioritize identifying the **file, line, directive, and enclosing block**. The reported line may simply be where the parser noticed a mismatch caused by an earlier line.

### 9.1. Errors from Nested Braces

```nginx
# WRONG: missing } for location, so closing of server and http is misaligned
http {
    server {
        listen 8080;

        location /api/ {
            proxy_pass http://127.0.0.1:9000;
    }
}
```

Correct configuration:

```nginx
http {
    server {
        listen 8080;

        location /api/ {
            proxy_pass http://127.0.0.1:9000;
        }
    }
}
```

Good habit: when opening a block, immediately add the closing brace before writing directives inside; use consistent indentation to spot mismatched braces easily.

### 9.2. Errors from Placing a Valid Directive in the Wrong Place

```nginx
# WRONG: HTTP upstream cannot be placed inside HTTP server
http {
    server {
        listen 8080;

        upstream api_backend {
            server 127.0.0.1:9000;
        }
    }
}
```

Move `upstream` up to be a direct child of `http`:

```nginx
http {
    upstream api_backend {
        server 127.0.0.1:9000;
    }

    server {
        listen 8080;
        location /api/ {
            proxy_pass http://api_backend;
        }
    }
}
```

Nginx may report a context error before checking the rest of the file. Therefore, fix each error and re-run the check.

## 10. Checking Before Applying: `nginx -t`, `nginx -T`, and Reload

On a Linux machine with Nginx installed, you can run:

```bash
# Test configuration syntax and included files:
sudo nginx -t

# When using a non-default configuration file:
sudo nginx -t -c /etc/nginx/nginx.conf

# Print the loaded configuration along with the test:
sudo nginx -T
```

`nginx -t` helps catch many errors: missing `;`, mismatched braces, invalid directives in a context, bad parameters, missing configuration/include file paths, or insufficient permissions for certain resources checked during configuration load. `nginx -T` is useful for tracing where blocks come from after `include`; **its output may contain paths, referenced certificates, and sensitive configuration information**, so control how logs are shared.

When `nginx -t` succeeds, apply changes using your service management method, for example:

```bash
# Tell running Nginx to reload configuration:
sudo nginx -s reload

# Or on systems using systemd:
sudo systemctl reload nginx
```

Do not apply a configuration while `nginx -t` still reports errors. Even when `nginx -t` succeeds, it **does not prove** that backends are running, `location` routes match your intent, certificates are trusted by clients, WebSocket/gRPC work end-to-end, or authentication policies are appropriate. Add HTTP request checks after reload, for example:

```bash
curl -i http://127.0.0.1:8080/health
curl -i -H "Host: api.example.test" http://127.0.0.1:8080/api/orders
```

The `/health` request should return `200 ok` per the example above. The `/api/orders` request will only succeed if the assumed backends actually exist and have a matching route. In the full example file, `server_name localhost;` may still receive requests to this port when it is the default server, but when deploying multiple virtual hosts, use the Host matching your real configuration.

### 10.1. Minimal Editing Workflow

1. Edit the right source or included file, keeping braces balanced and `;` intact.
2. Run `nginx -t`, reading errors by **file and line number**.
3. Fix mistakes and re-test until it succeeds.
4. Reload via the corresponding operational tool.
5. Send test requests, monitor access/error logs, and verify the backend receives the expected host/path.

If a new error appears after reload, first determine whether it is a **parse/config error**, a **routing error**, or a **backend connection error**. These three groups require different diagnostic approaches.

## 11. Practice Exercises

### Exercise 1: Find Punctuation Errors

The following snippet is invalid:

```nginx
http {
    upstream backend {
        server 127.0.0.1:9000
    };

    server {
        listen 8080
        location /api/ {
            proxy_pass http://backend;
        }
    }
}
```

**Task:** identify the three `;`/block errors and fix the configuration snippet.

<details>
<summary>Hints and Solution</summary>

- Add `;` after `server 127.0.0.1:9000`.
- Remove `;` after the closing `}` of `upstream`.
- Add `;` after `listen 8080`.

```nginx
http {
    upstream backend {
        server 127.0.0.1:9000;
    }

    server {
        listen 8080;
        location /api/ {
            proxy_pass http://backend;
        }
    }
}
```

</details>

### Exercise 2: Identify Contexts

Given the list of directives `worker_processes`, `worker_connections`, `upstream`, `server_name`, and `proxy_pass`, place each directive into its commonly used context.

**Suggested answers:**

- `worker_processes` → `main`.
- `worker_connections` → `events`.
- `upstream` (for HTTP) → `http`.
- `server_name` (HTTP virtual host) → `server` inside `http`.
- `proxy_pass` → typically in `location` inside an HTTP `server` (some extended contexts may be supported per directive documentation).

### Exercise 3: Comments and Quotes

Adjust the following snippet so that the header value is the full phrase "hello nginx", and the line below is just a comment:

```nginx
server {
    listen 8080;
    add_header X-Lab hello nginx;
    /* this is a demo */
}
```

**Answer:**

```nginx
server {
    listen 8080;
    add_header X-Lab "hello nginx";
    # this is a demo
}
```

### Exercise 4: Verify with a Request

With the `/health` example in Section 8, predict:

- What will `curl -i http://127.0.0.1:8080/health` return if Nginx has started successfully?
- Does `nginx -t` verify that the two backends `127.0.0.1:9000` and `127.0.0.1:9001` are serving the API?

**Suggested answers:** `/health` is configured with `return 200 "ok";`, so HTTP 200 and body `ok` are expected. `nginx -t` checks the configuration; it **does not send requests to the two backends** to prove the API service is healthy.

## 12. Checklist Before Leaving This Lesson

- [ ] Every simple directive ends with `;`.
- [ ] Every block directive has balanced `{ }` and no `;` after `}`.
- [ ] `server`, `location`, and `upstream` are placed in the right context.
- [ ] `#` is used for comments; values with spaces or `#` are properly quoted.
- [ ] Every `include` has `;`; included files are compatible with the calling context.
- [ ] `nginx -t` succeeds, followed by verifying HTTP behavior after reload.

**Remember:** Nginx reads configurations as **directive + parameters + terminator**. Simple directives end with `;`; block directives open with `{` and close with `}`. Valid syntax also depends on context, parameter counts, and `include` files. Mastering these rules helps you configure virtual hosts, reverse proxies, load balancing, TLS, caching, WebSocket, gRPC, and logging without being stalled by foundational errors.
