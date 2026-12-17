# Basic Authentication with auth_basic and Securing Password Files

## 1. When Is HTTP Basic Authentication Appropriate?

In the **Access Controls** chapter of the **NETWORK_PROXY_NGINX** module, learners practice configuring Nginx as a web server and reverse proxy with virtual hosts, **location**, **upstream**, load balancing, and TLS/HTTPS. The module scope also extends to caching, WebSocket, gRPC, access control, rate limiting, logging, and troubleshooting errors in front of backends.

HTTP Basic Authentication requires the client to supply a username and password before accessing a resource. Nginx verifies these credentials using the **ngx_http_auth_basic_module** module and a dedicated user file. This mechanism is suited for:

- Internal admin pages or operational dashboards with a small number of users.
- Staging, preview, or technical documentation environments needing restricted access.
- Support or reporting endpoints intended for a small staff group.
- An additional protective layer before requests reach the application.

Basic Authentication is easy to deploy and supported by browsers, curl, and HTTP clients. However, clients send the username/password pair encoded in Base64 inside the Authorization header. Base64 can be decoded back to plaintext, so credentials are protected only when transmitted over TLS/HTTPS. Never enable Basic Authentication over plain public HTTP.

After this lesson, you can:

1. Explain the HTTP Basic Authentication challenge/response flow.
2. Enable authentication using **auth_basic** and **auth_basic_user_file**.
3. Create, add, update, and delete accounts in a password file.
4. Choose a password hash format compatible with Nginx.
5. Place the password file outside the document root and restrict filesystem permissions.
6. Scope authentication to the proper virtual host or location.
7. Understand configuration inheritance and deliberately use **auth_basic off**.
8. Combine Basic Authentication with `allow`/`deny` when needed.
9. Distinguish 401, 403, and password file read errors.
10. Practice testing with Nginx, htpasswd, and curl.

## 2. How Does Basic Authentication Work?

### 2.1. Challenge and Authorization Header

When a client accesses a protected resource without sending credentials, Nginx returns:

- HTTP status **401 Unauthorized**.
- Header **WWW-Authenticate: Basic realm="..."**.

The client may display a login prompt or ask the user for a username and password. Once obtained, the client builds the `username:password` string, Base64-encodes it, and sends it in the header:

```http
Authorization: Basic dXNlcjpwYXNzd29yZA==
```

The Base64 value is merely a data representation, not cryptographic encryption. Anyone able to read the header can decode it to retrieve the username and password. TLS protects the header in transit.

### 2.2. Authentication Flow

```mermaid
sequenceDiagram
    participant C as Client
    participant N as Nginx
    participant P as Password file
    C->>N: GET /private/
    N-->>C: 401 + WWW-Authenticate
    C->>N: GET /private/ + Authorization: Basic ...
    N->>P: Look up username and verify password hash
    alt Valid credentials
        P-->>N: Password matches
        N-->>C: 200 OK + resource
    else Invalid
        P-->>N: Not found or wrong password
        N-->>C: 401 Unauthorized
    end
```

Nginx authenticates before returning the location's resource. If authentication succeeds, the request proceeds through subsequent processing steps such as serving static files or proxying to an upstream.

### 2.3. What Is a Realm?

**Realm** is the name of the protection space sent in the challenge. Example:

```nginx
auth_basic "Staging - restricted access";
```

Browsers may display this name in the login dialog. The realm helps clients distinguish protection zones; it is not a username, password, role name, or fine-grained authorization mechanism.

### 2.4. Basic Authentication Does Not Replace Application Authorization

Basic Authentication answers the question: "Did the client supply valid login credentials?" It does not inherently know which orders a user may view, which accounts they may edit, or which business operations they may execute.

If multiple users need roles, tenants, audit trails, centralized logout, MFA, or policy-based session revocation, use authentication/authorization in the application or an identity provider. Nginx Basic Authentication is suited as a simple protective gate, not a full identity management system.

## 3. The Two Core Directives

### 3.1. auth_basic

Syntax:

```nginx
auth_basic string | off;
```

- **string**: enables HTTP Basic Authentication and uses the string as the realm.
- **off**: disables Basic Authentication inherited from a parent configuration level.

The directive can be placed in `http`, `server`, `location`, and `limit_except` contexts. The default is `off`.

Example:

```nginx
location /reports/ {
    auth_basic "Private reports";
}
```

### 3.2. auth_basic_user_file

Syntax:

```nginx
auth_basic_user_file file;
```

This directive specifies the file containing usernames and password hashes. It can be placed in `http`, `server`, `location`, and `limit_except` contexts.

Example:

```nginx
location /reports/ {
    auth_basic "Private reports";
    auth_basic_user_file /etc/nginx/auth/reports.htpasswd;
}
```

The user file uses a one-account-per-line format:

```text
# comment
alice:$6$salt$hashed-password
bob:$apr1$salt$hashed-password
```

Nginx reads the username, retrieves the corresponding hash, and verifies the password sent by the client. Usernames must not contain a colon because it separates the username and password hash. The file may include comment lines starting with `#`.

### 3.3. Both Directives Must Be Declared

**auth_basic** enables the challenge; **auth_basic_user_file** provides the account source for verification. If only `auth_basic` is enabled without a matching user file, Nginx has no credential list to authenticate against.

Never place passwords directly inside `nginx.conf`. The configuration should contain only the realm and file path; password hashes belong in a separate file with restricted access permissions.

## 4. Creating and Managing Password Files

### 4.1. Preparing a Dedicated Directory

Place password files outside the document root, for example:

```text
/etc/nginx/
├── nginx.conf
├── conf.d/
└── auth/
    └── reports.htpasswd
```

Never place the file inside `/usr/share/nginx/html`, `/var/www/html`, or any directory that could be served directly via `root`/`alias`.

Create the directory:

```bash
sudo install -d -o root -g www-data -m 0750 /etc/nginx/auth
```

The example assumes Nginx workers belong to group `www-data`. On other systems, the group may be `nginx`; identify the actual worker group before setting permissions.

### 4.2. Creating the First User with htpasswd

`htpasswd` is part of the Apache HTTP Server toolset; on Debian/Ubuntu it is typically in the `apache2-utils` package, and on some other systems in `httpd-tools`.

Create a new password file and enter the password interactively:

```bash
sudo htpasswd -5 -c /etc/nginx/auth/reports.htpasswd alice
```

- **-c**: creates a new file. If the file already exists, this option overwrites and truncates the old contents.
- **-5**: generates a SHA-512 `crypt()` hash.
- **alice**: username added to the file.

The command prompts to enter and confirm the password, keeping the plaintext password off the command line.

Nginx supports passwords encrypted by the system `crypt()` function, Apache `apr1` format, and certain RFC 2307 formats. SHA-512 `crypt()` can be used when `crypt()` on the platform supports that format. Verify on the target OS and test login in a lab before deploying.

### 4.3. Adding a User Without Overwriting the File

To add a second user, omit the `-c` option:

```bash
sudo htpasswd -5 /etc/nginx/auth/reports.htpasswd bob
```

If `-c` is used again, the old file is overwritten and existing accounts are lost. This is a common administrative mistake when adding users.

### 4.4. Changing a Password

Reuse the existing username:

```bash
sudo htpasswd -5 /etc/nginx/auth/reports.htpasswd alice
```

`htpasswd` updates the hash for that user after entering the new password. After updating, test one successful login with the new password and confirm the old password is no longer accepted.

### 4.5. Deleting a User

Use the `-D` option:

```bash
sudo htpasswd -D /etc/nginx/auth/reports.htpasswd bob
```

After deletion, user `bob` no longer has a record in the file. Retest requests for that user and record the change in the audit trail per account management procedures.

### 4.6. Securing the Password File After Creation

Set owner, group, and mode:

```bash
sudo chown root:www-data /etc/nginx/auth/reports.htpasswd
sudo chmod 0640 /etc/nginx/auth/reports.htpasswd
sudo chmod 0750 /etc/nginx/auth
```

This model lets `root` manage the file while workers in group `www-data` have read-only access. The parent directory allows worker traversal. If the worker group differs, substitute the appropriate group.

Verify:

```bash
namei -l /etc/nginx/auth/reports.htpasswd
stat /etc/nginx/auth/reports.htpasswd
```

Workers need read permission on the password file and traverse permission on every parent directory. Never grant `777` or write permission to Nginx workers when only authentication is needed.

### 4.7. Never Pass Passwords on the Command Line

Do not use:

```bash
htpasswd -b /etc/nginx/auth/reports.htpasswd alice MySecretPassword
```

The `-b` option puts the password directly on the command line. This value can appear in shell history, process listings, tool logs, or automation records. Use interactive input or an appropriate secrets flow.

## 5. Password Hash Formats Supported by Nginx

### 5.1. Formats Listed in Nginx Documentation

The `ngx_http_auth_basic_module` module supports:

| Group | Format | Notes |
| --- | --- | --- |
| System `crypt()` | Hash generated by `crypt()` | Can be created with `htpasswd` or `openssl passwd`; exact capabilities depend on platform |
| Apache apr1 | MD5-based Apache variant | Supported by Nginx for compatibility, yet is a legacy format |
| RFC 2307 PLAIN | Plaintext password | Should not be used |
| RFC 2307 SHA | Unsalted SHA-1 | Should not be used; vulnerable to rainbow tables |
| RFC 2307 SSHA | Salted SHA-1 | May appear in legacy LDAP data; not ideal for new hashes |

Not every format supported by a password-file generator is supported by Nginx. In particular, do not assume `htpasswd -B` (bcrypt) will work with Nginx: bcrypt is not among the formats documented by the Nginx module. Use a verified compatible `crypt()` format or a different authentication mechanism if stronger password hashing algorithms are required.

### 5.2. Creating SHA-512 crypt

On systems where `htpasswd` supports `-5`:

```bash
htpasswd -5 -c /etc/nginx/auth/reports.htpasswd alice
```

Or generate a hash using OpenSSL:

```bash
openssl passwd -6
```

OpenSSL prompts for a password and prints a SHA-512-crypt hash. You can place the hash in a record:

```text
alice:$6$salt$sha512-crypt-hash
```

Do not use this placeholder example hash as a real password. Ensure `crypt()` in the Nginx environment supports the chosen hash format and test actual authentication.

### 5.3. APR1-MD5 and Legacy Formats

APR1 can be generated with:

```bash
htpasswd -m -c /etc/nginx/auth/legacy.htpasswd alice
```

Nginx supports the Apache MD5 variant (`apr1`), but it is an older algorithm. Use it only when compatibility with legacy data or an assessed environment is needed; prefer a suitable `crypt()` format for new systems.

Never use `{PLAIN}` or `{SHA}` for new accounts. Nginx documentation warns that `SHA` here refers to unsalted SHA-1 and is unsuitable for new passwords.

### 5.4. Selecting a Verified Algorithm

Selection process:

1. Check formats supported by Nginx in the module documentation.
2. Check which options `htpasswd`/OpenSSL supports on the hash-generating system.
3. Verify that the OS `crypt()` library can validate that format.
4. Create a test user.
5. Test valid and invalid logins on a lab Nginx instance.
6. Only after testing should you use the same format for real accounts.

Do not convert an entire password file to a new format without verifying the Nginx version, system libraries, and rollback plan.

## 6. Protecting Password Files from Unauthorized Access

### 6.1. Place Outside the Web Root

Password files contain usernames and hashes. Although hashes are not plaintext passwords, an attacker can download the file and perform offline password guessing if the file is exposed.

Place the file outside every path served by Nginx. Example:

- Web content: `/srv/www/site`.
- Password file: `/etc/nginx/auth/site.htpasswd`.

Do not place the password file under `/srv/www/site/.htpasswd` assuming the leading dot automatically protects it. A static server configuration can still serve that file if no blocking rule exists.

### 6.2. Minimum Filesystem Permissions

Example:

| Component | Owner/Group | Mode | Purpose |
| --- | --- | --- | --- |
| `/etc/nginx/auth` | `root:www-data` | `0750` | Root manages, workers traverse |
| `site.htpasswd` | `root:www-data` | `0640` | Root writes, workers read-only |
| `nginx.conf` | `root:root` or admin group | `0640` | Workers do not need write access to config |

If workers run under group `nginx`, use that group instead of `www-data`. Check the full path with `namei -l`; permissions on the final file alone are insufficient if parent directories disallow traversal.

### 6.3. Do Not Mount Password Files in Public Locations

In containers, mount password files at a dedicated read-only path whenever possible. Example read-only volume:

```yaml
volumes:
  - ./secrets/site.htpasswd:/etc/nginx/auth/site.htpasswd:ro
```

Ensure the UID/GID inside the container can read the file. Never commit password files into public Git repositories, image layers, or build artifacts. Manage the file via a secret store or the environment's secret distribution workflow.

### 6.4. Backups and Rotation

Password files are authentication data. Protect backups to the same standard as the original file:

- Restrict who can read backups.
- Encrypt backup storage if policy requires it.
- Do not attach files to uncontrolled tickets/logs.
- When users leave the team, remove or rotate credentials promptly.
- Use individual passwords per person; avoid shared accounts.
- Maintain an audit trail of account changes without recording plaintext passwords.

If a password file is exposed, rotate passwords for the accounts in that file and investigate where the file might have been copied.

## 7. Scoping Authentication

### 7.1. Protecting a Single Location

Example protecting only `/internal/`:

```nginx
server {
    listen 443 ssl;
    server_name docs.example.test;

    ssl_certificate     /etc/nginx/tls/docs/fullchain.pem;
    ssl_certificate_key /etc/nginx/tls/docs/privkey.pem;

    location / {
        root /srv/www/docs;
        index index.html;
    }

    location ^~ /internal/ {
        root /srv/www/docs;

        auth_basic "Internal documentation";
        auth_basic_user_file /etc/nginx/auth/docs.htpasswd;
    }
}
```

Requests to `/` do not require Basic Authentication; requests under `/internal/` require credentials. Inspect nested locations, regex locations, and internal redirects to ensure sensitive resources cannot be served through another unauthenticated location.

### 7.2. Protecting an Entire Virtual Host

Place both directives at the `server` level:

```nginx
server {
    listen 443 ssl;
    server_name staging.example.test;

    auth_basic "Staging site";
    auth_basic_user_file /etc/nginx/auth/staging.htpasswd;

    location / {
        root /srv/www/staging;
        index index.html;
    }
}
```

Child locations inherit authentication settings if they do not redefine the corresponding directives. This approach suits virtual hosts that are entirely private environments.

### 7.3. Disabling Inherited Authentication with auth_basic off

Suppose an entire server requires login, yet a health check must be public:

```nginx
server {
    listen 443 ssl;
    server_name staging.example.test;

    auth_basic "Staging site";
    auth_basic_user_file /etc/nginx/auth/staging.htpasswd;

    location = /health {
        auth_basic off;
        return 200 "ok\n";
    }

    location / {
        root /srv/www/staging;
        index index.html;
    }
}
```

`auth_basic off` cancels the `auth_basic` inherited from the parent level. Use it only for endpoints genuinely permitted to be public; health endpoints must not return internal info, environment variables, or sensitive state.

### 7.4. Directive Inheritance

Auth directives are inherited from the parent configuration level when the current level does not redefine them. When adding `auth_basic` to a child location, verify whether `auth_basic_user_file` is inheriting the intended file.

To avoid confusion, explicitly declare the directive pair in locations with their own policies:

```nginx
location /admin/ {
    auth_basic "Admin";
    auth_basic_user_file /etc/nginx/auth/admin.htpasswd;
}
```

Use `nginx -T` to inspect included configurations and verify actual locations before deploying.

## 8. Combining Basic Authentication with IP Address Restrictions

### 8.1. satisfy all

You can require both a valid IP address and a correct password:

```nginx
location /admin/ {
    satisfy all;

    allow 192.0.2.0/24;
    deny all;

    auth_basic "Admin portal";
    auth_basic_user_file /etc/nginx/auth/admin.htpasswd;
}
```

With `satisfy all`, all relevant access control mechanisms must permit the request. The client must originate from an allowed IP range and provide valid credentials.

### 8.2. satisfy any

If configured as:

```nginx
location /admin/ {
    satisfy any;

    allow 192.0.2.0/24;
    deny all;

    auth_basic "Admin portal";
    auth_basic_user_file /etc/nginx/auth/admin.htpasswd;
}
```

The request is permitted if any one of the mechanisms allows it. With this configuration, IPs in the allow range can access without a password; callers outside the range must pass Basic Authentication. Use this only if it matches the intended policy.

### 8.3. Order of allow and deny

`allow`/`deny` rules are evaluated in order. Place allowed ranges before the `deny all` rule:

```nginx
allow 192.0.2.0/24;
allow 198.51.100.10;
deny all;
```

Do not confuse `satisfy any` with "require both factors". If both the right IP and right password are required, use `satisfy all` and test from both allowed and denied networks.

## 9. Basic Authentication and Reverse Proxy

### 9.1. Protecting a Route Before Proxying Upstream

You can require login before forwarding requests to a backend:

```nginx
upstream reports_backend {
    server 127.0.0.1:9000;
}

server {
    listen 443 ssl;
    server_name reports.example.test;

    location /reports/ {
        auth_basic "Reports";
        auth_basic_user_file /etc/nginx/auth/reports.htpasswd;

        proxy_pass http://reports_backend;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
    }
}
```

Nginx authenticates the request before forwarding. If the backend also needs to know the authenticated user, design a dedicated identity header in a controlled manner. Do not forward the raw `Authorization` header to the backend unnecessarily; Basic credentials could be logged or handled unexpectedly by the application.

### 9.2. Do Not Trust Client-Supplied Identity Headers

If Nginx adds an authenticated user header, overwrite any client-supplied value before sending upstream. Example:

```nginx
proxy_set_header X-Authenticated-User $remote_user;
```

`$remote_user` contains the username authenticated by HTTP Basic. The backend should trust this header only when requests arrive from Nginx over a controlled network path and cannot be accessed directly by external clients. If the backend can be called directly, enforce independent authentication or appropriate network restrictions.

### 9.3. Do Not Shared-Cache Protected Responses

Responses from authenticated routes may depend on username or user permissions. Do not enable shared `proxy_cache` keyed solely by URL when responses differ by identity.

If caching is strictly required, design cache keys and bypass/no-cache conditions based on identity and prove one user's response cannot be served to another user. For admin pages or personal reports, the safest simple choice is disabling shared caching.

### 9.4. TLS Must Protect Every Hop Carrying Credentials

If TLS terminates at a load balancer in front of Nginx, the Basic header is forwarded to Nginx over the internal hop. Protect this hop with TLS or a controlled network segment according to your threat model. Never assume "HTTPS at the browser" means all internal hops are encrypted.

## 10. Testing with curl and Browsers

### 10.1. Unauthenticated Request

```bash
curl -i https://staging.example.test/internal/
```

Expected:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Basic realm="Staging site"
```

### 10.2. Logging In with curl

Use `-u` with only the username so curl prompts for the password interactively:

```bash
curl -i -u alice https://staging.example.test/internal/
```

Never embed plaintext passwords directly in commands or scripts without proper secret handling.

### 10.3. Testing Invalid Credentials

Enter a wrong password:

```bash
curl -i -u alice https://staging.example.test/internal/
```

Expect `401 Unauthorized`. Ensure no private response is returned when credentials are wrong.

### 10.4. Testing a Public Location

If the server has `/health` configured with `auth_basic off`:

```bash
curl -i https://staging.example.test/health
```

Expect the endpoint to return the designed public status without requiring login.

### 10.5. Testing in a Browser

Navigate to the protected URL over HTTPS. The browser may display a username/password dialog upon receiving the challenge. After login, browsers typically retain credentials within that protection space and resend them for requests in that space.

To test access revocation, close the session/browser or use a fresh client; do not rely on an open dialog session to conclude an old password still works.

## 11. Common Troubleshooting

| Symptom | Possible Cause | How to Check |
| --- | --- | --- |
| Always returns 401 despite valid input | Incompatible hash, wrong username, file not read properly | Check hash format, user record, and error log |
| 401 even before password prompt | Request enters a protected location | Check `auth_basic` inherited from `server`/`http` |
| No login dialog shown | Client ignores challenge or proxy strips header | Check `WWW-Authenticate` in response |
| Nginx fails to open password file | Wrong path, worker lacks read permission, or missing parent traverse | `namei -l`, `stat`, error log |
| Adding a user makes existing users disappear | Used `htpasswd -c` on an existing file | Restore backup and add users without `-c` |
| Password file downloadable via URL | File placed inside document root or public alias | Move file outside web root and test URI |
| Allowed IP skips password | `satisfy any` allows one condition to suffice | Check `satisfy`; use `all` if both are required |
| Valid user still receives 403 | Another access rule or filesystem permission denies access | Check `allow`/`deny`, `satisfy`, error log |
| Changed hash yet login fails | Hash format unsupported by Nginx or platform `crypt()` mismatch | Create test user and verify on target host |
| Backend receives Basic credentials unexpectedly | `Authorization` header proxied upstream | Check `proxy_set_header` and backend/logs |
| One user's response shown to another | Shared cache key ignores identity or misconfigured caching | Disable shared cache or design safe bypass/no-cache |

### 11.1. Inspecting Loaded Configuration

```bash
sudo nginx -t
sudo nginx -T
```

`nginx -T` can print sensitive configuration; share/save only relevant sections and redact internal details before sending to others.

### 11.2. Checking Password File Permissions

```bash
namei -l /etc/nginx/auth/reports.htpasswd
stat /etc/nginx/auth/reports.htpasswd
```

Ensure workers have traverse permission on all parent directories and read permission on the file. If owner/group was just modified, check the worker process and effective supplementary groups.

### 11.3. Distinguishing 401 and 403

- **401 Unauthorized**: missing credentials or invalid username/password; response typically includes `WWW-Authenticate`.
- **403 Forbidden**: request rejected by another policy after authentication or due to resource access permissions.

Do not try to fix a 403 by changing password hashes when the root cause is an IP rule, filesystem permission, or other policy.

## 12. Lab: Protecting a Static Directory with auth_basic

This lab runs a standalone Nginx instance on loopback. A `/private/` directory requires Basic Authentication; the password file sits outside the web directory. Use HTTP on loopback only in the lab. Any environment accessed over a real network must use HTTPS.

### 12.1. Creating the Lab Structure

```bash
mkdir -p /tmp/nginx-auth-lab/www/private
mkdir -p /tmp/nginx-auth-lab/auth
printf 'This report is protected.\n' > /tmp/nginx-auth-lab/www/private/index.html
```

The commands below assume worker user/group `www-data`:

```bash
sudo chown -R root:www-data /tmp/nginx-auth-lab/www
sudo find /tmp/nginx-auth-lab/www -type d -exec chmod 0750 {} \;
sudo find /tmp/nginx-auth-lab/www -type f -exec chmod 0640 {} \;
sudo chown root:www-data /tmp/nginx-auth-lab/auth
sudo chmod 0750 /tmp/nginx-auth-lab/auth
```

If workers run as `nginx`, substitute the appropriate group. The master process needs read access to configuration; workers need read access to web files and the password file.

### 12.2. Creating the Password File

Create user `alice` with SHA-512 `crypt()`:

```bash
sudo htpasswd -5 -c /tmp/nginx-auth-lab/auth/users.htpasswd alice
sudo chown root:www-data /tmp/nginx-auth-lab/auth/users.htpasswd
sudo chmod 0640 /tmp/nginx-auth-lab/auth/users.htpasswd
```

Enter the password interactively. If the lab machine lacks `htpasswd`, install the distribution's package or use `openssl passwd -6` to generate a hash and write the `username:hash` entry to the file. Verify Nginx and the system's `crypt()` library support the chosen format.

### 12.3. Lab Nginx Configuration

Create `/tmp/nginx-auth-lab.conf`:

```nginx
user www-data www-data;
worker_processes 1;
pid /tmp/nginx-auth-lab.pid;
error_log /tmp/nginx-auth-lab-error.log info;

events {
    worker_connections 128;
}

http {
    access_log /tmp/nginx-auth-lab-access.log;

    server {
        listen 127.0.0.1:18087;
        server_name localhost;

        location = /health {
            auth_basic off;
            return 200 "ok\n";
        }

        location /private/ {
            alias /tmp/nginx-auth-lab/www/private/;
            index index.html;

            auth_basic "Private lab";
            auth_basic_user_file /tmp/nginx-auth-lab/auth/users.htpasswd;
        }
    }
}
```

This configuration is a standalone main-level instance. If the worker user is not `www-data`, change the `user` directive and directory group ownership. Do not paste full `events`/`http` blocks into a running production Nginx configuration.

### 12.4. Validate and Start

```bash
sudo nginx -t -c /tmp/nginx-auth-lab.conf
sudo nginx -c /tmp/nginx-auth-lab.conf
```

Expected output is `syntax is ok` and `test is successful`.

### 12.5. Request Without Credentials

```bash
curl -i http://127.0.0.1:18087/private/
```

Expected:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Basic realm="Private lab"
```

### 12.6. Request with Valid Credentials

```bash
curl -i -u alice http://127.0.0.1:18087/private/
```

Curl will prompt for the password. Expect `200 OK` and body `This report is protected.`.

### 12.7. Request with Wrong Credentials

Try entering a wrong password:

```bash
curl -i -u alice http://127.0.0.1:18087/private/
```

Expect `401 Unauthorized`; the file contents must not be returned.

### 12.8. Test Public Endpoint

```bash
curl -i http://127.0.0.1:18087/health
```

Expect `200 OK` without credentials. This endpoint demonstrates `auth_basic off` on a child location.

### 12.9. Verify the Password File Is Outside the Web Root

The password file sits in `/tmp/nginx-auth-lab/auth/`, while web content is in `/tmp/nginx-auth-lab/www/private/`. The two directory trees are independent. Verify the configuration has no `root` or `alias` pointing into the `auth` directory.

### 12.10. Stop the Lab Instance

```bash
sudo nginx -s quit -c /tmp/nginx-auth-lab.conf
```

Stops after Nginx finishes processing connections. Clean up `/tmp/nginx-auth-lab` only after confirming it is lab data and no process is using it.

## 13. Practice Exercises

### Exercise A — Reading the Challenge

A request without `Authorization` receives `401` and `WWW-Authenticate: Basic realm="Internal"`.

**Question:** What is Nginx asking the client to do?

**Answer:** The client needs to supply a username/password for the protection space with realm `Internal`, then resend the request with header `Authorization: Basic ...`.

### Exercise B — Does Base64 Protect Passwords?

An operations team believes `Authorization: Basic ...` is secure because the string is Base64-encoded.

**Answer:** No. Base64 is a reversible encoding. HTTPS/TLS must be used to protect credentials in transit.

### Exercise C — Adding a New User

The file already contains user `alice`. Which command adds `bob` without deleting existing accounts?

**Answer:**

```bash
htpasswd -5 /etc/nginx/auth/reports.htpasswd bob
```

Do not use `-c` when the file already exists.

### Exercise D — Why Does bcrypt Fail to Log In?

The file was created with `htpasswd -B`, yet Nginx fails to authenticate.

**Answer:** `htpasswd -B` generates bcrypt. bcrypt is not among the formats documented by the `auth_basic` module. Choose a format supported by Nginx such as system-compatible `crypt()` or APR1 when legacy compatibility is needed, and retest.

### Exercise E — Valid User Still Gets 403

Basic Authentication succeeded, yet the client's IP is not in the allowlist and the location uses `satisfy all`.

**Answer:** The request is still denied because both the IP rule and password must pass simultaneously. Check the `allow`/`deny` range or `satisfy` policy.

### Exercise F — Why Can't the Worker Read the Password File?

File mode `0640`, owner `root:nginx`, yet workers run under group `www-data`.

**Answer:** Workers do not belong to the group with read permission on the file. Grant read permission via the appropriate group or ACL, while ensuring traverse permission on parent directories. Never grant write access or use `777`.

### Exercise G — Should Protected Routes Be Cached?

A location uses Basic Authentication and a shared `proxy_cache` keyed by URL. Two different logged-in users might receive personalized content.

**Answer:** Do not use a shared cache keyed solely by URL. Disable shared caching or design cache keys/bypass/no-cache to isolate identities and guarantee one user's response is never served to another user.

## 14. auth_basic Deployment Checklist

- [ ] Accurately identified the virtual hosts/locations requiring protection.
- [ ] `auth_basic` has a recognizable realm containing no sensitive information.
- [ ] `auth_basic_user_file` points to the right password file.
- [ ] Password file resides outside the document root and any path servable via `root`/`alias`.
- [ ] Password hash format is supported by Nginx and tested on the target system.
- [ ] `{PLAIN}` and `{SHA}` are not used for new passwords.
- [ ] `htpasswd -B` bcrypt is not assumed to be compatible with Nginx.
- [ ] `htpasswd -c` is used only when creating a new file; adding users omits `-c`.
- [ ] Passwords do not appear in command lines, shell history, or logs.
- [ ] Password file has appropriate owner/group; workers have read-only access.
- [ ] Parent directories grant workers traverse permission without unnecessary write permissions.
- [ ] Password files and backups are protected as authentication data.
- [ ] HTTPS protects every hop transmitting credentials.
- [ ] `auth_basic off` applies only to endpoints genuinely allowed to be public.
- [ ] `satisfy all/any` reflects the exact IP and password policy.
- [ ] Backends do not trust client-supplied identity headers.
- [ ] Personalized responses are not shared-cached by URL ignoring identity.
- [ ] Tested valid credentials, invalid credentials, deleted users, and public endpoints.
- [ ] Verified 401, 403, `WWW-Authenticate`, and error logs.
- [ ] Executed `nginx -t` before reloading and tested requests post-deployment.

## 15. References

- [NGINX ngx_http_auth_basic_module](https://nginx.org/en/docs/http/ngx_http_auth_basic_module.html) — `auth_basic`, `auth_basic_user_file`, contexts, and password formats.
- [Apache htpasswd](https://httpd.apache.org/docs/current/en/programs/htpasswd.html) — creating, adding, changing, and deleting users; SHA-512 `crypt()` options and keeping passwords off the command line.
- [RFC 7617 — The Basic HTTP Authentication Scheme](https://www.rfc-editor.org/rfc/rfc7617) — Basic credentials format, Base64, and TLS protection requirements.
- [NGINX ngx_http_access_module](https://nginx.org/en/docs/http/ngx_http_access_module.html) — `allow`, `deny`, and combining with `satisfy`.

---

### Key Takeaways

`auth_basic` enables HTTP Basic challenges and defines the realm; `auth_basic_user_file` points to the list of usernames and password hashes. Nginx validates credentials before letting requests proceed. When creating or updating files, run `htpasswd` interactively, avoid `-b`, and use `-c` only when creating a new file.

Basic Authentication sends credentials in Base64, which is not encryption; HTTPS is mandatory on real networks. Password files must reside outside the web root, have minimal filesystem permissions, and use a hash format supported by Nginx. Test 401, 403, file read permissions, `auth_basic` inheritance, and exempted endpoints before deploying.
