# Absolute Paths, Relative Paths, and Configuration Prefix in Nginx

## 1. One Short Path Can Point to Multiple Places

Suppose Nginx has the configuration:

~~~nginx
server {
    listen 8080;
    server_name app.example.test;
    root html;
    access_log logs/access.log;
}
~~~

Reading this snippet alone, we cannot yet tell whether Nginx looks for web files in <code>/etc/nginx/html</code> or writes access logs to <code>/etc/nginx/logs</code>. Both <code>html</code> and <code>logs/access.log</code> are **relative paths**; Nginx needs a base directory to resolve them into real filesystem paths.

In Nginx, that key base directory is called the **prefix** (path prefix). There is also the **configuration prefix**, which relates to the location of the main configuration file and how <code>include</code> paths are resolved. Distinguishing these two concepts prevents common incidents:

- A config works on machine A, then reports missing certificates, include files, or cache directories on machine B.
- <code>nginx -t</code> succeeds, yet requests return 404 because <code>root</code> points to the wrong directory.
- Moving a <code>server</code> file into <code>conf.d</code> misleads the author into assuming <code>include</code> is relative to that moved file's directory.
- Running Nginx with <code>-p</code> for testing unintentionally relocates logs, PID, or temporary files.
- A packaged Nginx installation uses different paths than a self-compiled build.

In the <code>NETWORK_PROXY_NGINX</code> module, understanding paths is foundational when deploying web servers and reverse proxies, virtual hosts, upstreams, TLS/HTTPS, proxy caching, logging, and diagnosing issues before backends.

**After this lesson**, learners should be able to distinguish absolute and relative paths, explain the roles of <code>-p</code>/<code>-c</code>, predict where Nginx reads or writes files per directive, and verify effective paths on a real installation.

## 2. Three Easily Confused Types of "Paths"

An Nginx configuration file can contain filesystem paths, HTTP URIs, and upstream addresses. They do not share a single resolution rule.

| Expression | Type | Meaning |
| --- | --- | --- |
| <code>/srv/www/site/index.html</code> | Absolute filesystem path (Linux) | Starts from filesystem root <code>/</code> |
| <code>html</code> | Relative filesystem path | Requires an appropriate base determined by Nginx/directive |
| <code>logs/access.log</code> | Relative filesystem path | Log file location, not a URL |
| <code>/api/users</code> in <code>location</code> | Request URI | Used to match HTTP handling rules |
| <code>/api/</code> after <code>proxy_pass http://backend/;</code> | URI component at proxy target | Participates in URI rewriting rules, not an on-disk directory |
| <code>http://127.0.0.1:8080</code> | Upstream address | Backend receiving requests over the network |
| <code>unix:/run/app/backend.sock</code> | Socket endpoint | Connection over a Unix-domain socket, not a document root |

In this lesson, **"absolute" and "relative" primarily refer to Linux filesystem paths in Nginx**. Examples assume Nginx runs on Linux; on Windows, file path syntax and distributions may differ.

### Absolute Paths

Examples:

~~~nginx
root /srv/www/site;
access_log /var/log/nginx/site.access.log;
error_log /var/log/nginx/site.error.log warn;
ssl_certificate /etc/nginx/tls/fullchain.pem;
ssl_certificate_key /etc/nginx/tls/privkey.pem;
~~~

These paths resolve from the filesystem root. Changing Nginx's prefix does not shift them to another directory. To work properly, the corresponding files or directories must exist, and the Nginx process must have appropriate access permissions.

### Relative Paths

Examples:

~~~nginx
root html;
access_log logs/site.access.log;
pid logs/nginx.pid;
~~~

These paths lack a leading <code>/</code>. For filesystem-path directives such as <code>root</code>, logs, and PID, Nginx usually resolves them relative to the **runtime prefix**. Specifically, <code>include</code> resolves relative to **the directory containing the main configuration file**; we examine that separately below.

Do not treat the terminal's current working directory (<code>pwd</code>) when running a command as the default base for all Nginx paths. Running commands from another directory does not shift all relative paths inside the configuration to that directory.

## 3. Runtime Prefix and Configuration Prefix

### 3.1. Runtime Prefix: Base for Many Nginx Paths

The runtime prefix is typically set when compiling/installing Nginx, or supplied at runtime via <code>-p</code>. On a self-compiled build, the default prefix might be <code>/usr/local/nginx/</code>; Linux distro packages often place binaries, configuration files, logs, and data in separate paths.

Example:

~~~bash
nginx -p /srv/nginx-lab/ -c conf/nginx.conf -t
~~~

In this command, <code>-p /srv/nginx-lab/</code> sets the runtime prefix to <code>/srv/nginx-lab/</code>. If the config uses <code>root www;</code>, web files are expected under <code>/srv/nginx-lab/www/</code>. With <code>access_log logs/access.log;</code>, the log file is expected at <code>/srv/nginx-lab/logs/access.log</code>.

<code>-p</code> does not merely change where configuration is read; it can affect many relative file paths including logs, PID, temp files, or caches. Absolute paths remain fixed at their specified locations.

### 3.2. Configuration File: The <code>-c</code> Option

The <code>-c</code> option specifies the **main configuration file**:

~~~bash
nginx -c /etc/nginx/nginx.conf -t
~~~

If the path after <code>-c</code> is **absolute**, Nginx uses that exact location. If it is **relative**, Nginx resolves it against the active runtime prefix:

~~~bash
nginx -p /srv/nginx-lab/ -c conf/nginx.conf -t
~~~

The main configuration file in this example is <code>/srv/nginx-lab/conf/nginx.conf</code>.

### 3.3. Configuration Prefix: Reference Base for include

Once the main configuration file path is determined, Nginx also has a **configuration prefix**: the directory containing the main configuration file. Relative filenames in <code>include</code> directives are resolved against this configuration prefix.

With the command:

~~~bash
nginx -p /srv/nginx-lab/ -c conf/nginx.conf -t
~~~

we get:

| Component | Value in example |
| --- | --- |
| Runtime prefix | <code>/srv/nginx-lab/</code> |
| Main configuration file | <code>/srv/nginx-lab/conf/nginx.conf</code> |
| Configuration prefix | <code>/srv/nginx-lab/conf/</code> |
| <code>include conf.d/*.conf;</code> | Searches inside <code>/srv/nginx-lab/conf/conf.d/</code> |
| <code>root www;</code> | Uses document root <code>/srv/nginx-lab/www/</code> |
| <code>access_log logs/access.log;</code> | Writes to <code>/srv/nginx-lab/logs/access.log</code> |

**Key point:** inside the very same file, <code>include conf.d/*.conf;</code> and <code>root www;</code> can take **two different base directories**. Therefore, you cannot resolve every relative path simply by "joining with the directory of the file currently being read."

## 4. Do Not Guess Directory Layout from the Operating System

A packaged installation may place:

- Main configuration file in <code>/etc/nginx/nginx.conf</code>.
- Virtual host files in <code>/etc/nginx/conf.d/</code> or another include structure.
- Access/error logs in <code>/var/log/nginx/</code>.
- PID file in a system runtime folder such as <code>/run/</code>.
- Web root in <code>/usr/share/nginx/html/</code> or an application directory.

These are **common examples**, not a fixed contract across all Nginx builds. Some builds set prefix to <code>/usr/share/nginx/</code> while keeping main config in <code>/etc/nginx/nginx.conf</code>; manual builds may use <code>/usr/local/nginx/</code>.

To see how the active binary was compiled, run:

~~~bash
nginx -V 2>&1
~~~

The <code>configure arguments</code> line may include options such as:

~~~text
--prefix=/usr/share/nginx
--conf-path=/etc/nginx/nginx.conf
--error-log-path=/var/log/nginx/error.log
--http-log-path=/var/log/nginx/access.log
--pid-path=/run/nginx.pid
--modules-path=/usr/lib/nginx/modules
~~~

These lines illustrate **build flags you might encounter**, without asserting your machine uses those exact values.

| Parameter / option | Role |
| --- | --- |
| <code>--prefix=...</code> | Prefix selected at build time |
| <code>--conf-path=...</code> | Default main config location for this build |
| <code>--error-log-path=...</code> | Default error log path per build |
| <code>--http-log-path=...</code> | Default HTTP access log path per build |
| <code>--pid-path=...</code> | Default PID file location per build |
| <code>--modules-path=...</code> | Dynamic modules directory per build config |
| <code>nginx -p PREFIX</code> | Overrides runtime prefix when invoking command |
| <code>nginx -c FILE</code> | Selects a specific main configuration file |

Build defaults can be overridden by directives in the config or startup flags. To know which file is actually used, inspect **build options, startup arguments, and active directives together**.

## 5. Practice: Building an Easy-to-Verify Nginx Directory Tree

Suppose a lab environment has the following structure:

~~~text
/srv/nginx-lab/
├── conf/
│   ├── nginx.conf
│   ├── conf.d/
│   │   └── site.conf
│   └── snippets/
│       └── proxy-headers.conf
├── www/
│   ├── index.html
│   └── assets/
│       └── logo.svg
├── logs/
└── cache/
~~~

These files and directories are hypothetical for the lesson. Nginx does not automatically create this entire tree. Log/cache directories must be created beforehand, and the process needs appropriate write permissions.

### File <code>/srv/nginx-lab/conf/nginx.conf</code>

~~~nginx
worker_processes 1;
pid logs/nginx.pid;
error_log logs/error.log warn;

events {
    worker_connections 512;
}

http {
    access_log logs/access.log;

    include conf.d/*.conf;
}
~~~

Paths resolve to:

- <code>logs/nginx.pid</code> → <code>/srv/nginx-lab/logs/nginx.pid</code>.
- <code>logs/error.log</code> → <code>/srv/nginx-lab/logs/error.log</code>.
- <code>logs/access.log</code> → <code>/srv/nginx-lab/logs/access.log</code>.
- <code>conf.d/*.conf</code> → matching files under <code>/srv/nginx-lab/conf/conf.d/</code>.

### File <code>/srv/nginx-lab/conf/conf.d/site.conf</code>

~~~nginx
server {
    listen 127.0.0.1:8088;
    server_name app.example.test;

    root www;
    index index.html;

    location / {
        try_files $uri $uri/ =404;
    }

    location /api/ {
        include snippets/proxy-headers.conf;
        proxy_pass http://127.0.0.1:9000;
    }
}
~~~

### File <code>/srv/nginx-lab/conf/snippets/proxy-headers.conf</code>

~~~nginx
proxy_set_header Host $host;
proxy_set_header X-Real-IP $remote_addr;
proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
proxy_set_header X-Forwarded-Proto $scheme;
~~~

Now trace three requests:

| Request | How Nginx handles it |
| --- | --- |
| <code>GET /</code> | Looks for index file inside document root <code>/srv/nginx-lab/www/</code> |
| <code>GET /assets/logo.svg</code> | Looks up <code>/srv/nginx-lab/www/assets/logo.svg</code> |
| <code>GET /api/users</code> | Forwards HTTP request to <code>127.0.0.1:9000</code>; does not use document root to locate API files |

Because <code>proxy_pass</code> in the example has no replacement URI after the upstream address, URI <code>/api/users</code> is forwarded to the backend under standard proxy rules.

**Easy mistake:** <code>site.conf</code> is stored in <code>conf/conf.d</code>, yet <code>include snippets/proxy-headers.conf;</code> still looks under <code>/srv/nginx-lab/conf/snippets/</code>, **not** <code>/srv/nginx-lab/conf/conf.d/snippets/</code>. Configuration prefix is determined from the main configuration file and does not change whenever Nginx descends into nested includes.

To test configuration before starting the demo service:

~~~bash
nginx -p /srv/nginx-lab/ -c conf/nginx.conf -t
~~~

To print the loaded configuration files:

~~~bash
nginx -p /srv/nginx-lab/ -c conf/nginx.conf -T
~~~

These commands assume Nginx and the illustrative files are prepared. In a private lab, Nginx needs permission to open required files; <code>-t</code> may fail due to paths or permissions even when directive structure is valid.

## 6. Why Is <code>include</code> Not Relative to the Including File?

Imagine the main config contains:

~~~nginx
# /srv/nginx-lab/conf/nginx.conf
http {
    include conf.d/*.conf;
}
~~~

And a file inside <code>conf.d</code> contains:

~~~nginx
# /srv/nginx-lab/conf/conf.d/site.conf
server {
    include snippets/site-common.conf;
}
~~~

The relative path in <code>include snippets/site-common.conf;</code> is still resolved against **the main file's configuration prefix**. Nginx looks for:

~~~text
/srv/nginx-lab/conf/snippets/site-common.conf
~~~

If the file actually lives at <code>/srv/nginx-lab/conf/conf.d/snippets/site-common.conf</code>, fix the include path or use an absolute path.

This also applies when splitting configs across multiple <code>server</code> and <code>upstream</code> files. Moving a sub-file does not turn that file's directory into a new prefix.

### Wildcard Includes

~~~nginx
include conf.d/*.conf;
~~~

The <code>*</code> character selects multiple files. Wildcards are convenient when deploying many virtual hosts, yet syntactically valid configuration does not guarantee every expected file was included. If the pattern matches zero files, configuration testing can still pass while the expected virtual host stays unloaded. Always verify what Nginx actually reads.

<code>nginx -T</code> is helpful because it prints configuration contents and included files; however, it **does not precompute** all default values or every resolved path. You must verify path resolution against real files yourself.

## 7. <code>root</code>, <code>alias</code>, and HTTP URIs Are Distinct Mechanisms

For web servers, disk paths depending on prefix are only half the story. After determining the document root, Nginx also maps **URIs** to file paths.

### 7.1. <code>root</code>: Appends URI to Document Root

~~~nginx
server {
    listen 8080;
    server_name app.example.test;
    root /srv/www/site;

    location /images/ {
        try_files $uri =404;
    }
}
~~~

For request <code>GET /images/cat.png</code>, Nginx looks up:

~~~text
/srv/www/site/images/cat.png
~~~

If <code>root /srv/www/site;</code> is replaced with <code>root www;</code> in a lab with prefix <code>/srv/nginx-lab/</code>, the result becomes:

~~~text
/srv/nginx-lab/www/images/cat.png
~~~

**Two-step resolution:** resolve <code>root</code> if relative, then append the URI to the document root per directive semantics.

### 7.2. <code>alias</code>: Replaces the Location-Matched URI Prefix

~~~nginx
location /images/ {
    alias /srv/shared/pictures/;
}
~~~

For the same request <code>/images/cat.png</code>, Nginx looks up:

~~~text
/srv/shared/pictures/cat.png
~~~

<code>alias</code> replaces the <code>/images/</code> prefix with the specified directory. In prefix locations ending with <code>/</code>, also end the <code>alias</code> value with <code>/</code> as shown to avoid unintended path concatenation.

| Configuration | Request | Target file |
| --- | --- | --- |
| <code>root /srv/www/site;</code> | <code>/images/cat.png</code> | <code>/srv/www/site/images/cat.png</code> |
| <code>root www;</code>, prefix <code>/srv/nginx-lab/</code> | <code>/images/cat.png</code> | <code>/srv/nginx-lab/www/images/cat.png</code> |
| <code>location /images/ { alias /srv/shared/pictures/; }</code> | <code>/images/cat.png</code> | <code>/srv/shared/pictures/cat.png</code> |

Thus, knowing the prefix only resolves relative file paths. Knowing which file serves a request also requires identifying the effective <code>server</code>, <code>location</code>, and file-mapping directive.

### 7.3. <code>try_files</code> Does Not Search Inside the Config Directory

Example:

~~~nginx
root /srv/www/site;

location / {
    try_files $uri $uri/ /index.html;
}
~~~

<code>try_files</code> checks candidates under the effective <code>root</code>/<code>alias</code> context and can then perform an internal redirect. It does not treat the directory containing <code>nginx.conf</code> as the search base simply because the filename appears in config.

For single-page applications, the final <code>/index.html</code> in the example is a URI for internal routing; it is not an instruction to "open file <code>/index.html</code> at the filesystem root."

## 8. Common Path Groups in Reverse Proxy Systems

Different components of the module use paths for different purposes:

| Feature | Example directive | Effect of relative path |
| --- | --- | --- |
| Static web server | <code>root www;</code> | Document root depends on prefix and URI mapping |
| Location static files | <code>alias /srv/files/;</code> | Absolute example, unaffected by prefix |
| Access log | <code>access_log logs/access.log;</code> | Log file path depends on prefix |
| Error log | <code>error_log logs/error.log warn;</code> | Log file path depends on prefix |
| Master PID | <code>pid logs/nginx.pid;</code> | PID file depends on prefix |
| Proxy cache | <code>proxy_cache_path cache/proxy ...;</code> | Cache data directory depends on prefix |
| Temp files | <code>client_body_temp_path temp/client;</code> | Temp directory depends on prefix |
| HTTPS | <code>ssl_certificate /etc/nginx/tls/fullchain.pem;</code> | Absolute example, independent of prefix |
| Dynamic module | <code>load_module /usr/lib/nginx/modules/ngx_stream_module.so;</code> | Absolute path locates exact module file |
| Additional config files | <code>include conf.d/*.conf;</code> | Uses configuration prefix, unlike the rest |

When using caching, pay special attention to disk storage paths. For example, in `http` context:

~~~nginx
proxy_cache_path cache/proxy
    levels=1:2
    keys_zone=public_cache:10m
    max_size=512m
    inactive=10m;
~~~

If the runtime prefix is <code>/srv/nginx-lab/</code>, cache lives under <code>/srv/nginx-lab/cache/proxy/</code>. Switching to another prefix makes Nginx treat a different directory as the cache area. That causes cache MISS spikes, loss of visibility into prior cached entries from the new runtime's viewpoint, or write permission errors. Do not confuse <code>keys_zone</code> (shared memory for metadata) with the on-disk cache directory.

### HTTPS and Certificate Paths

Example:

~~~nginx
server {
    listen 443 ssl;
    server_name app.example.test;

    ssl_certificate /etc/nginx/tls/fullchain.pem;
    ssl_certificate_key /etc/nginx/tls/privkey.pem;

    location / {
        proxy_pass http://127.0.0.1:8080;
    }
}
~~~

Certificate paths in this example are illustrative: files must exist, certificates must match the hostname, and private keys must be protected with tight permissions. Across multiple environments or automated certificate issuance tools, absolute paths reduce ambiguity. Using an absolute path does not issue or renew certificates automatically.

## 9. Comparing Two Runs of the Same Configuration

Suppose the same <code>conf/nginx.conf</code> file contains:

~~~nginx
pid logs/nginx.pid;
error_log logs/error.log warn;

events {}

http {
    include conf.d/*.conf;
}
~~~

We compare two environments:

| Property | Environment A | Environment B |
| --- | --- | --- |
| Command | <code>nginx -p /srv/nginx-A/ -c conf/nginx.conf -t</code> | <code>nginx -p /srv/nginx-B/ -c conf/nginx.conf -t</code> |
| Main config | <code>/srv/nginx-A/conf/nginx.conf</code> | <code>/srv/nginx-B/conf/nginx.conf</code> |
| Include | <code>/srv/nginx-A/conf/conf.d/*.conf</code> | <code>/srv/nginx-B/conf/conf.d/*.conf</code> |
| Error log | <code>/srv/nginx-A/logs/error.log</code> | <code>/srv/nginx-B/logs/error.log</code> |
| PID | <code>/srv/nginx-A/logs/nginx.pid</code> | <code>/srv/nginx-B/logs/nginx.pid</code> |

In this case, changing prefix **changes both the relative main config path and where runtime files are written**.

However, if both commands point to the same absolute main config file:

~~~bash
nginx -p /srv/nginx-A/ -c /etc/nginx/nginx.conf -t
nginx -p /srv/nginx-B/ -c /etc/nginx/nginx.conf -t
~~~

then the configuration prefix for both is <code>/etc/nginx/</code>. A line <code>include conf.d/*.conf;</code> inside that file resolves to <code>/etc/nginx/conf.d/</code> for both, whereas relative runtime paths such as <code>logs/error.log</code> still switch between prefix A and B.

This is the clearest demonstration that **runtime prefix and configuration prefix can differ**.

## 10. Common Path Errors and Troubleshooting

| Symptom | Possible cause | First check |
| --- | --- | --- |
| Nginx cannot open include file | Wrong relative path/pattern or file missing | Main config path, configuration prefix, <code>nginx -T</code> |
| <code>nginx -t</code> fails opening error log | Log directory missing or process lacks permissions | Prefix, log file, and parent directory permissions |
| Static files return 404 | Wrong <code>root</code>/<code>alias</code> or wrong URI mapping | Compute target file from URI and effective location |
| HTTPS fails to initialize | Wrong cert/key path, missing permissions, or invalid file | Real path and error log message |
| Cache always MISSes after switching environments | Prefix shifted cache directory, or cache policy changed | <code>proxy_cache_path</code>, on-disk directory, and cache key |
| PID not found when signaling | Configured PID path differs from running process | Startup flags, <code>pid</code>, service status |
| Virtual host disappears after splitting files | <code>include</code> no longer matches moved file | <code>nginx -T</code>, directory layout, and wildcard |
| Config works interactively but differs under systemd/container | Different binary, startup flags, prefix, or mounts/permissions | Actual startup command and filesystem inside the environment |

### 10.1. "Cannot Open File" vs. "Config Valid but Data Missing"

If Nginx reports:

~~~text
open() "/srv/nginx-lab/logs/error.log" failed (2: No such file or directory)
~~~

the path in the error message shows the **already resolved path** Nginx tried to open. Do not just verify that the config says <code>logs/error.log</code>; check the exact absolute location shown in the error.

Conversely, with <code>root www;</code>, <code>nginx -t</code> may PASS even when <code>www/index.html</code> does not exist. Whether Nginx can parse a config and whether it can serve a specific resource are two separate checks.

### 10.2. Do Not Fix Configurations Based on Assumptions About <code>pwd</code>

For example, an operator stands in:

~~~bash
cd /tmp
nginx -p /srv/nginx-lab/ -c conf/nginx.conf -t
~~~

This does not make <code>root www;</code> point to <code>/tmp/www/</code>. The runtime prefix has been explicitly specified. When analyzing, record the **startup command, main config path, and effective directives**, rather than focusing on the terminal working directory.

## 11. Systematic Pre-Deployment Verification

### Step 1 — Identify Binary and Default Paths

~~~bash
nginx -V 2>&1
~~~

Inspect version, <code>--prefix</code>, <code>--conf-path</code>, <code>--pid-path</code>, and related build paths. Then compare them with <code>-p</code> and <code>-c</code> in the actual startup command (a service manager or container may override them).

### Step 2 — Identify the Active Configuration Being Read

~~~bash
nginx -p /srv/nginx-lab/ -c conf/nginx.conf -T
~~~

This command targets the lab setup described earlier. On a live system, identify the exact binary and startup options to avoid checking the wrong configuration. <code>-T</code> prints included config contents as well; output may expose backend names, internal details, or embedded secrets, so keep it within authorized scope.

### Step 3 — Build an Effective-Path Table

For each key directive, record:

| Question | Example answer |
| --- | --- |
| Which context is the directive in? | <code>access_log</code> inside <code>http</code> |
| Absolute or relative path? | <code>logs/access.log</code> is relative |
| Reference base? | Runtime prefix <code>/srv/nginx-lab/</code> |
| Resolved path? | <code>/srv/nginx-lab/logs/access.log</code> |
| Do file/directory and permissions exist? | Must be checked on the real host/container |

Build the same table for <code>root</code>, <code>alias</code>, logs, PID, cache, certificates, include files, and application assets to serve.

### Step 4 — Validate Syntax and Openable Resources

~~~bash
nginx -p /srv/nginx-lab/ -c conf/nginx.conf -t
~~~

Apply configuration only after validation passes. Production hosts may have multiple Nginx masters or a service manager; when reloading, signal the right process and configuration, and avoid running demo commands against live user-facing services.

### Step 5 — Verify HTTP Behavior While Running

For example, if the lab listens on <code>127.0.0.1:8088</code>:

~~~bash
curl -i --resolve app.example.test:8088:127.0.0.1 \
  http://app.example.test:8088/

curl -i --resolve app.example.test:8088:127.0.0.1 \
  http://app.example.test:8088/assets/logo.svg

curl -i --resolve app.example.test:8088:127.0.0.1 \
  http://app.example.test:8088/api/health
~~~

The API request succeeds only if a backend at <code>127.0.0.1:9000</code> is running with a matching route. On failure, read the error log and distinguish file-path errors, missing upstreams, and application errors.

## 12. Practice Exercises

### Exercise 1 — Compute Actual Paths

An Nginx process is checked with:

~~~bash
nginx -p /opt/demo-nginx/ -c config/main.conf -t
~~~

<code>config/main.conf</code> contains:

~~~nginx
pid run/server.pid;
error_log log/error.log warn;

events {}

http {
    include sites/*.conf;
}
~~~

<code>config/sites/app.conf</code> contains:

~~~nginx
server {
    listen 127.0.0.1:8080;
    root public;

    location /api/ {
        include snippets/proxy.conf;
        proxy_pass http://127.0.0.1:9000;
    }
}
~~~

Fill in the resolved locations:

1. Main configuration file.
2. Directory containing files matching <code>sites/*.conf</code>.
3. File searched by <code>include snippets/proxy.conf;</code>.
4. PID file and error log.
5. File serving <code>GET /images/banner.png</code> when the file exists and the default location handles it.

**Answers:**

| Item | Expected path |
| --- | --- |
| Main configuration | <code>/opt/demo-nginx/config/main.conf</code> |
| Site include | <code>/opt/demo-nginx/config/sites/*.conf</code> |
| Snippet include | <code>/opt/demo-nginx/config/snippets/proxy.conf</code> |
| PID | <code>/opt/demo-nginx/run/server.pid</code> |
| Error log | <code>/opt/demo-nginx/log/error.log</code> |
| Static file for <code>/images/banner.png</code> | <code>/opt/demo-nginx/public/images/banner.png</code> |

### Exercise 2 — Switching Runtime Prefix Without Moving Config

A team changes the command from:

~~~bash
nginx -p /srv/release-A/ -c /etc/nginx/nginx.conf -t
~~~

to:

~~~bash
nginx -p /srv/release-B/ -c /etc/nginx/nginx.conf -t
~~~

<code>/etc/nginx/nginx.conf</code> contains:

~~~nginx
pid logs/nginx.pid;
error_log logs/error.log warn;

events {}

http {
    include conf.d/*.conf;
}
~~~

**Question:** which paths change, and which remain unchanged?

**Answer:** the main config file and relative <code>include</code> files remain under <code>/etc/nginx/</code>, because the configuration prefix did not change. Relative runtime paths such as <code>logs/nginx.pid</code> and <code>logs/error.log</code> switch from <code>/srv/release-A/logs/</code> to <code>/srv/release-B/logs/</code>. If site files specify <code>root www;</code>, their document root shifts accordingly. Absolute paths inside site files stay unchanged unless edited explicitly.

### Exercise 3 — Distinguish File Paths from URIs

Consider two locations:

~~~nginx
location /static/ {
    alias /srv/assets/;
}

location /api/ {
    proxy_pass http://127.0.0.1:9000/;
}
~~~

Request <code>/static/logo.png</code> maps to disk file <code>/srv/assets/logo.png</code>. Request <code>/api/users</code> goes to the backend, and in this prefix-location form the backend receives URI <code>/users</code> because <code>proxy_pass</code> includes the URI part <code>/</code>. No <code>/users</code> filesystem directory is opened by Nginx merely because the proxy rewrote that URI.

## 13. Principles to Remember

- When encountering a relative path, first determine **whether that directive resolves against the runtime prefix or the configuration prefix**.
- Option <code>-p</code> sets the runtime prefix; <code>-c</code> chooses the main config file. A relative main config path resolves against the runtime prefix.
- Relative <code>include</code> paths resolve from the directory of the **determined main config file**, never changing base per nested include file.
- <code>root</code> and <code>alias</code> involve both filesystem paths and URI mapping rules; do not equate them with upstream addresses.
- Absolute paths avoid prefix ambiguity, yet still require checking file existence, permissions, mounts, Nginx build, and runtime environment.
- <code>nginx -t</code> validates config syntax and resources opened during testing; real requests and logs confirm static files, backends, caching, and TLS work as intended.

When deploying Nginx as a web server or reverse proxy, a useful verification chain is **startup command → runtime prefix → main config → configuration prefix → included files → context and directives → resolved paths → live request/log results**. Clarifying each link catches path mistakes before they become 404s, 502s, TLS failures, or lost cache data in production.
