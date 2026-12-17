# Proxy Variables and Tool-Specific Configuration

You are inside a corporate network that must route through an HTTP proxy to download packages. `curl` reaches the registry, yet `git clone` still fails; `npm install` works in your terminal yet fails when CI runs inside a container; `Invoke-WebRequest` in PowerShell takes a different connection path. Setting `HTTPS_PROXY` once **does not guarantee** every tool automatically uses the same proxy or the same proxy-bypass rules.

In the **Tool Environments** chapter of module **OPERATING_SYSTEM_SHELL_AND_ENVIRONMENT**, this lesson clarifies the boundaries between **shell environment variables**, **tool-specific configurations**, **operating system settings**, and the **real network**. This is essential when mastering Bash, PowerShell, `PATH`, quoting, pipelines, exit codes, scripts, containers, and verifiable automation.

> **Safety principle:** all hostnames such as `proxy.example.net`, `packages.example.org`, and `internal.example.org` in this lesson are **hypothetical**. Never copy config-writing commands onto work machines or production CI without administrative authorization. Proxy URLs can contain usernames, passwords, and internal hostnames; **never print raw proxy credentials into terminals, logs, tickets, chat, or Git repositories**. Examples setting variables are clearly scoped and should be tested in an isolated session.

## 1. Learning Objectives

After this lesson, you will be able to:

- Explain HTTP/HTTPS forward proxies, how clients connect, and why **an `https://` target URL does not require the proxy URL to start with `https://`**.
- Distinguish `http_proxy`, `https_proxy`, `HTTP_PROXY`, `HTTPS_PROXY`, `ALL_PROXY`, `NO_PROXY`, `no_proxy`, and **program-dependent** rules.
- Understand the **uppercase `HTTP_PROXY` security exception in `curl`** and HTTPoxy/CGI risks.
- Recognize that `NO_PROXY` is a bypass list **without completely uniform semantics** across tools; analyze domain suffixes, ports, IPv4/IPv6, CIDR, and localhost.
- Inspect proxy variables at **Process/User/Machine** on Windows or shell sessions on Unix; distinguish inheritance from persistent configuration.
- Diagnose proxy behavior in `curl`, `wget`, Git, npm, pip/Requests, APT, Maven/Gradle, Docker, and PowerShell without leaking secrets.
- Explain how tools arbitrate among **CLI flags, config files, environment, and OS proxy/PAC**, along with proxy authentication.
- Distinguish network/DNS failures, proxy auth `407`, firewalls, TLS trust, certificate errors, and registry/package-manager errors.
- Design a diagnostic workflow **scope → config source → connection path → trust → result** that recovers cleanly without disabling TLS verification.
- Configure least-privilege proxy settings for **one command, one project, or one job/container**, avoiding leaking credentials to unrelated processes.

## 2. Where Does a Proxy Sit in the Connection Path?

A **forward proxy** accepts connections from a client and reaches destination hosts on the client's behalf according to network policy:

```text
             Direct (no proxy)
  Client ----------------------------> origin.example.org

                  Via proxy
  Client -----> proxy.example.net:3128 -----> origin.example.org
                 |                              |
                 +--- auth / allowlist / log ---+
```

A proxy may enforce egress controls, logging, caching, authentication, or policy inspection. It is neither a **VPN**, nor a DNS resolver, nor a firewall, though those systems may operate alongside it.

### 2.1. HTTP Target and HTTPS Target Differ from Proxy Scheme

These two URLs describe the **destination**:

```text
http://packages.example.org
https://packages.example.org
```

Whereas the proxy URL describes the **protocol used to connect to the proxy**:

```text
http://proxy.example.net:3128
```

An HTTPS request can legitimately use an **HTTP proxy URL** via HTTP `CONNECT` to establish a TLS tunnel to the origin. Thus, the common configuration:

```text
http_proxy=http://proxy.example.net:3128
https_proxy=http://proxy.example.net:3128
```

is not an error simply because `https_proxy` starts with `http://`. If the proxy endpoint genuinely serves **HTTPS to the proxy itself**, the value can start with `https://` when the client supports it. **Never swap schemes mechanically based on the variable name.**

### 2.2. TLS to Origin and TLS to Proxy Can Be Two Separate Layers

```text
Client --(HTTP or HTTPS to proxy)--> Proxy
Client ===== TLS tunnel to origin via CONNECT ===== Origin
```

When using HTTP `CONNECT`, the **origin's** certificate still must be verified by the client. If an enterprise deploys **TLS inspection**, the client may see certificates signed by an enterprise-managed CA. Installing/trusting that CA must follow security policy; **never solve this by disabling TLS verification**.

### 2.3. DNS and SOCKS Proxies Can Differ

An HTTP proxy client may send the target hostname to the proxy to resolve inside the tunnel. With SOCKS, whether DNS resolves at the client or proxy depends on protocol and client choice—for example, `socks5://` vs. `socks5h://` in tools supporting that distinction.

Do not assume every proxy resolves DNS for the client; when seeing `Could not resolve host`, determine whether the client failed to resolve the **proxy host** or the **origin host**.

## 3. Common Proxy Environment Variables

| Variable | Common meaning | Notes |
| --- | --- | --- |
| `http_proxy` | Proxy for requests targeting HTTP URLs | `curl` prefers lowercase and **ignores uppercase `HTTP_PROXY`** on case-sensitive systems |
| `https_proxy` | Proxy for requests targeting HTTPS URLs | Value is often an HTTP proxy URL; `https://` is not mandatory |
| `HTTP_PROXY` | Uppercase form accepted by many libraries | Has an important security exception in `curl`; never assume portability |
| `HTTPS_PROXY` | Uppercase form for HTTPS destinations | Read by many tools, though precedence order can differ |
| `ALL_PROXY` / `all_proxy` | General fallback for protocols lacking a dedicated proxy | Not all tools support SOCKS or this fallback |
| `NO_PROXY` / `no_proxy` | List of destinations that **bypass** the proxy | Matching rules are implementation-dependent; no universal parser |
| `FTP_PROXY` / `ftp_proxy` | Proxy for certain FTP tools/protocols | Meaningful only when the tool still supports it |

On Linux/macOS, environment variable names are **case-sensitive**, so `https_proxy` and `HTTPS_PROXY` can coexist with **two different values**. `curl` generally prioritizes lowercase when both are defined; other tools may choose differently.

On Windows, environment variable names are generally **case-insensitive** at the OS level. Never build scripts expecting Windows to keep two separate values differing only by case.

### 3.1. Illustrative Example Without Credentials

```text
http_proxy  = http://proxy.example.net:3128
https_proxy = http://proxy.example.net:3128
no_proxy    = localhost,127.0.0.1,.internal.example.org
```

Here `no_proxy` intends to bypass the proxy for local addresses and an internal domain. **There is no guarantee** all tools interpret leading dots identically or bypass IPv6 loopback when only `127.0.0.1` is listed.

### 3.2. Proxy URLs with Username/Password Are Sensitive Data

A URL format seen in many tools:

```text
scheme://username:password@proxy.example.net:3128
```

is shown **conceptually only** and should be avoided in real scripts. Credentials in environment variables, shell history, process arguments, diagnostic logs, Docker configs, CI variable expansion, or config files can be read by anyone with access.

When networks require proxy authentication, prefer **credential helpers, OS-integrated auth, secret stores, or organization-approved mechanisms**; never store raw passwords in docs, repositories, or `Dockerfile`s.

### 3.3. Why Is `HTTP_PROXY` an Exception in `curl`?

In CGI environments, an HTTP request header named `Proxy` could produce an `HTTP_PROXY` environment variable. If an HTTP client blindly trusted that value as its proxy, **external requests could hijack the proxy used by a server-side program**—the class of vulnerabilities known as *HTTPoxy*.

Therefore, per `curl` documentation, on case-sensitive operating systems `curl` accepts only **lowercase `http_proxy`** for HTTP targets; `HTTPS_PROXY` and others may be uppercase. **Never populate `HTTP_PROXY` from untrusted headers or pass it down to child processes.**

### 3.4. Environment Is an Input, Not a Mandatory Contract for Every Program

These variables are **conventions supported by many HTTP libraries**. A program may:

- Read no proxy environment variables at all.
- Read only lowercase, only uppercase, or both.
- Read environment once at startup/client creation and cache it.
- Prioritize CLI flags, config files, OS settings, PAC, or API options.
- Select proxies per URL, scheme, registry, or account.

Therefore, never claim "since I ran `export HTTPS_PROXY`, every application must be going through the proxy."

## 4. `NO_PROXY` Is Not a Standardized Configuration Language

For many HTTP clients, `NO_PROXY` lists hosts/domains that should **bypass the proxy**. However, leading dots, wildcards, IP addresses, CIDR ranges, ports, and short hostnames are handled differently across libraries.

### 4.1. Commonly Seen Entries

```text
localhost,127.0.0.1,::1,.internal.example.org
```

The goal is usually sending loopback and internal traffic direct. However, `localhost` **differs** from `127.0.0.1` and `::1` in some matchers: a client may compare **the literal hostname in the URL** without resolving DNS to detect loopback addresses.

If a container service calls `http://service:8080`, `NO_PROXY=localhost` will not bypass the proxy for hostname `service`.

### 4.2. Domain Matching and Leading Dots

In `curl`, an entry like `.example.org` typically matches the domain and subdomains under `curl`'s rules. Intended example:

```text
no_proxy=.internal.example.org
```

Yet other implementations interpret `example.org`, `.example.org`, and `*.example.org` differently. Consult the **exact client's documentation**, and test the apex domain, subdomains, and suffix-trap hosts like `notexample.org`.

### 4.3. `*` Can Disable Proxying for All Destinations

In `curl`:

```text
NO_PROXY=*
```

means **bypass the proxy for every host**. This is not a safe "quick fix" in environments requiring proxy egress; it can cause direct connection attempts, firewall drops, or network policy violations.

Do not assume `*` carries the same meaning in every tool or insert broad wildcards into CI/shared environments without authorization.

### 4.4. CIDR and IP Addresses

`curl` supports CIDR notation in `NO_PROXY` starting in **curl 7.86.0**, e.g.:

```text
no_proxy=127.0.0.1,192.0.2.0/24
```

However, many other tools and libraries **do not support CIDR** in `NO_PROXY`, or match only literal hosts without resolving IP addresses. Distinguish **the host string in the URL** from DNS-resolved IPs; never expect `NO_PROXY=10.0.0.0/8` to work universally across programs.

### 4.5. Port-Specific Bypass

Some clients accept `host:port` entries; others do not, or match ports under custom rules. Thus:

```text
no_proxy=internal.example.org:8443
```

cannot be treated as portable syntax. When applications use multiple ports on the same host, test the **actual client** instead of assuming `curl`-like parsing.

### 4.6. A Bad `NO_PROXY` Causes Both Failures and Risks

- **Too broad:** traffic goes direct, bypassing expected egress controls.
- **Too narrow:** internal traffic goes to an external egress proxy, leaking internal hostnames/service names and failing.
- **Cross-tool inconsistency:** `curl` bypasses, while npm or Java still routes through the proxy.
- **Resolver confusion:** some clients match domain names before DNS; others inspect IPs separately.

The solution is **defining the bypass list per tool**, testing it, and scoping it cleanly—rather than pasting one giant `NO_PROXY` string into every profile.

## 5. Environment Variable Scope: Command, Session, User, and Machine

Proxy env vars are **inherited by child processes** like any other environment variable. Seeing a variable in your terminal **does not prove** a service, IDE, CI runner, or container started with the same environment block.

### 5.1. Bash: Setting Proxy for a Single Invocation

With an **illustrative command** that makes no network calls:

```bash
https_proxy='http://proxy.example.net:3128' \
    curl --version
```

The shell passes `https_proxy` only to **`curl --version`**, without modifying persistent config. `curl --version` prints version metadata without connecting to the network; here we practice **per-command assignment syntax**, not live proxy connectivity.

### 5.2. Bash: Setting for the Shell and Child Processes

```bash
# EFFECTIVE in the current shell and subsequently spawned children:
export https_proxy='http://proxy.example.net:3128'

# Check only whether the variable name is defined, without printing its value:
if printenv https_proxy >/dev/null; then
    printf 'https_proxy is set\n'
fi
```

`export` puts the variable into the environment passed to children. It **does not update previously started processes**, nor does it become an OS-wide setting.

### 5.3. Bash: Using a Subshell to Keep the Session Clean

```bash
(
    export http_proxy='http://proxy.example.net:3128'
    export https_proxy='http://proxy.example.net:3128'
    export no_proxy='localhost,127.0.0.1,.internal.example.org'

    # Run verified commands inside this subshell scope.
    # curl --version
)

# The parent shell's proxy environment was not changed by the block above.
```

Note: if the parent shell **already had proxy variables**, the subshell inherits them before the new assignments run. For a deterministic environment, **explicitly control every relevant variable** across both cases (upper/lower), rather than setting one variable and assuming old ones vanished.

### 5.4. PowerShell: Changing Only the Process Environment

```powershell
# ILLUSTRATION: changes environment only in this PowerShell session.
$env:HTTPS_PROXY = 'http://proxy.example.net:3128'

# Inspect only proxy variable names present; DO NOT print values.
Get-ChildItem Env: |
    Where-Object { $_.Name -match '(?i)(^|_)proxy$' } |
    Select-Object -ExpandProperty Name
```

In Windows PowerShell 5.1 or PowerShell 7+, `$env:NAME` alters **`Process` scope**. It does not write User/Machine registry entries, alter Windows Proxy Settings, or guarantee running `Invoke-WebRequest`, Git, or other apps pick up the change.

### 5.5. PowerShell: Save/Restore in the Same Session

```powershell
$original = [Environment]::GetEnvironmentVariable(
    'HTTPS_PROXY', 'Process'
)

try {
    $env:HTTPS_PROXY = 'http://proxy.example.net:3128'
    # Run only trusted tools here.
}
finally {
    [Environment]::SetEnvironmentVariable(
        'HTTPS_PROXY', $original, 'Process'
    )
}
```

This pattern restores **one variable**, yet other proxy-variable casings or tool-specific configs may remain. `finally` runs only if the process gets to execute cleanup. For stronger isolation, launch a **child process with a controlled environment**.

### 5.6. Windows `User`/`Machine` Is Not `Process`

On Windows, environment variables can exist in `User` and `Machine`. Inspect a **specific variable name**:

```powershell
$name = 'HTTPS_PROXY'

[pscustomobject]@{
    ProcessDefined = ($null -ne
        [Environment]::GetEnvironmentVariable($name, 'Process'))
    UserDefined = ($null -ne
        [Environment]::GetEnvironmentVariable($name, 'User'))
    MachineDefined = ($null -ne
        [Environment]::GetEnvironmentVariable($name, 'Machine'))
}
```

This is a **read-only diagnostic** printing neither URLs nor credentials. Creating persistent `User`/`Machine` variables requires authorization, approval, and safety review because future sessions inherit credentials; storing proxy passwords in `Machine` scope is discouraged.

### 5.7. CI, Services, and IDEs Differ from Interactive Terminals

A build runner or service account may:

- Skip `~/.bashrc`, PowerShell profiles, or personal config files.
- Run under a different identity and `HOME`.
- Read proxy env once at process startup and cache it.
- Receive an environment constructed by a container runtime or service manager.
- Pick up config from mounted volumes, project files, or org policies.

When a proxy works in your terminal yet fails in CI, inspect the **exact process/launcher**, instead of adding persistent machine-wide variables "just to be sure."

## 6. `curl`: Environment, Flags, and Security Exception

`curl` is useful for network diagnostics because its proxy rules are well documented. Even so, `curl` version, libcurl build options, native proxy support, and TLS backends can vary.

### 6.1. How `curl` Selects Proxy Variables

For target URL:

```text
http://api.example.org/health
```

`curl` on case-sensitive systems checks lowercase `http_proxy`; for:

```text
https://api.example.org/health
```

`curl` can read `https_proxy` or `HTTPS_PROXY`. If no protocol-specific variable is set, `ALL_PROXY`/`all_proxy` can act as fallback.

When both cases of a valid variable exist on a case-sensitive OS, `curl` generally prefers **lowercase**. Exception: `curl` **rejects uppercase `HTTP_PROXY`** for HTTP targets because of HTTPoxy.

### 6.2. `--proxy` Sets a Proxy for a Single Invocation

```bash
# ILLUSTRATION; performs a network connection if run:
curl --proxy 'http://proxy.example.net:3128' \
    --head 'https://packages.example.org/'
```

`--proxy` sets the proxy for that call alone without touching `~/.curlrc` or persistent variables. On networks requiring auth, use approved auth mechanisms; **never put `user:password@...` into shell history**.

### 6.3. `--noproxy` Is a Per-Command Bypass

```bash
# ILLUSTRATION: option to bypass proxy for specific hostnames in this call.
curl --noproxy 'localhost,127.0.0.1' \
    --head 'http://localhost:8080/'
```

Passing `--noproxy '*'` in `curl` forces all hosts direct; never use it to bypass corporate proxies. `--noproxy` applies only to **`curl`**, without modifying process `NO_PROXY` or how npm/Maven connect.

### 6.4. Check Version Info First

```bash
curl --version
```

This normally makes no network calls. Version output helps check features like CIDR support in `NO_PROXY`. On Windows/PowerShell, `curl` can be an alias in Windows PowerShell 5.1; check command resolution in the PowerShell section before assuming you are running the `curl` binary.

### 6.5. Do Not Enable Verbose Mode Casually on Requests with Secrets

```bash
# SENSITIVE LOG RISK: illustrate only when authorized.
curl --verbose 'https://packages.example.org/'
```

`-v` can reveal proxy hostnames, headers, proxy auth exchanges, or network configuration depending on version and redaction. Never attach **raw verbose logs** to public tickets. When investigating, narrow scope, use test endpoints, redact output, and follow org rules.

## 7. GNU Wget: `.wgetrc` Alongside Environment

GNU Wget supports standard variables `http_proxy`, `https_proxy`, `ftp_proxy`, and `no_proxy`, alongside config-file directives in `.wgetrc` and CLI flags.

### 7.1. Dedicated Config File

Descriptive example only; do not create a real `.wgetrc`:

```text
# GNU Wget config syntax, not Bash syntax:
use_proxy = on
http_proxy = http://proxy.example.net:3128/
https_proxy = http://proxy.example.net:3128/
no_proxy = localhost,.internal.example.org
```

In Wget, settings in `.wgetrc` can override matching environment variables. Thus, even with `https_proxy` set in the process, `wget` can use another proxy defined in its config file.

### 7.2. Disabling Proxy for a Single Invocation

```bash
# ILLUSTRATION ONLY; connects directly if executed:
wget --no-proxy 'https://packages.example.org/'
```

`--no-proxy` disables proxy use for that Wget call. Never use it as a workaround when policy mandates proxy egress; verify first whether the destination is an **authorized direct internal host**.

### 7.3. Wget Does Not Behave Identically to `curl`

The two tools can differ in case handling, `no_proxy` matching, authentication, versions, and config files. Never rely on `curl` results as sole proof for **Wget**; inspect the actual GNU Wget config and version being run.

## 8. Git: `http.proxy` Can Override Proxy Environment

Git uses HTTP transport for `https://...` remotes and has its own `http.proxy` setting. In Git/libcurl, `http.proxy` can **override proxies provided via `http_proxy`, `https_proxy`, and `all_proxy`** per Git documentation.

### 8.1. Common Git Config Layers

| Scope | Example source | Impact |
| --- | --- | --- |
| System | Machine-wide Git config | Affects multiple accounts using that Git install |
| Global | User's Git config | Affects multiple repositories of that user |
| Local | `.git/config` inside repository | That repository only |
| Worktree | Worktree config when enabled/supported | Per-worktree scope |
| CLI `-c` | `git -c key=value ...` | Applies to that Git invocation |
| Environment | `http_proxy`, `https_proxy`, etc. | Proxy source Git/libcurl may read |

Exact precedence for **every** option also depends on the key, config includes, flags, and Git version. `git -c` scopes changes to one call. **Never assume `git config --global` cannot be overridden.**

### 8.2. Inspecting Config Origin Without Printing Credentials

In an authorized repository, a helpful command is:

```bash
git config --list --show-origin --show-scope
```

**Warning:** full output may contain proxy URLs with credentials, tokens in remote URLs, and internal details. Never run and paste raw output into public chat. On supporting Git versions, you can print **key names only**:

```bash
git config --name-only --list |
    grep -Ei '(^http\..*proxy$|^remote\..*proxy$)'
```

Even key names can expose internal hosts/paths if URL-scoped keys are used. Never treat them as public by default.

### 8.3. Setting a Proxy for a Single Git Invocation

```bash
# ILLUSTRATION; DOES NOT RUN FETCH/CLONE:
git -c http.proxy='http://proxy.example.net:3128' --version
```

This illustrates `-c`, while `--version` performs no network I/O and thus **does not verify proxy connectivity**. With real `fetch`/`clone`, ensure network authorization and check which remote/HTTP transport Git uses.

### 8.4. URL-Scoped Config in Git

Git supports URL-specific HTTP settings such as:

```ini
# Git config syntax example, not a shell script:
[http "https://packages.example.org/"]
    proxy = http://proxy.example.net:3128
```

Prefix matching, precedence, and host-scoped proxy rules follow Git's specs. The advantage is limiting a proxy to **one remote/domain** instead of applying it to all requests. However, avoid writing to `.git/config` or user `.gitconfig` when you only intend to test one invocation.

### 8.5. Git SSH Does Not Automatically Read HTTP Proxy Vars

A Git remote like:

```text
git@example.org:team/repo.git
```

uses **SSH transport**, not HTTPS/libcurl. `http.proxy` and `HTTPS_PROXY` do not automatically apply to SSH. SSH has its own `ProxyCommand`, `ProxyJump`, and config settings; never add them to `~/.ssh/config` without security guidance.

When `git clone` fails, first determine whether the **remote URL uses HTTPS or SSH**, then troubleshoot the right proxy layer.

### 8.6. Never Use `http.sslVerify=false` to Fix Proxy Errors

If Git reports TLS certificate errors, disabling SSL/TLS verification "just to make clone work" removes destination/proxy verification and can mask MITM attacks. Fix the CA bundle/trust store, TLS inspection CA, and **admin-approved CA configuration** instead.

## 9. npm/Node.js: `.npmrc`, Environment, and Child Apps

`npm` has its own settings such as `proxy`, `https-proxy`, `noproxy`, `registry`, and `cafile`/`strict-ssl` in supporting versions. Many npm registry requests use HTTP libraries supporting `HTTP_PROXY`, `HTTPS_PROXY`, or lowercase variants, yet **that does not mean every Node.js app uses the same mechanism**.

### 9.1. npm Config Sources

| Source | Example | Impact |
| --- | --- | --- |
| CLI option | `--https-proxy` where supported | Only that npm invocation |
| npm environment | `npm_config_*` variables per npm rules | Interpreted by npm under its rules |
| Project `.npmrc` | Config file in project | Affects developers and CI in that project |
| User `.npmrc` | User's npm config | Multiple projects for that user |
| Global/built-in config | Installation-level npm config | Affects broad scopes |
| `HTTP_PROXY`/`HTTPS_PROXY` | npm process environment | May be read by the HTTP fetch library |

**Do not infer precedence order from row order in the table.** npm merges sources per npm rules and version; dependencies or lifecycle scripts may run separate HTTP clients.

### 9.2. Illustrative `.npmrc` Example Only

```ini
# NEVER put credentials into committed files.
proxy=http://proxy.example.net:3128
https-proxy=http://proxy.example.net:3128
noproxy=localhost,.internal.example.org
registry=https://registry.npmjs.org/
```

This registry URL is a common public example; enterprises often mandate an **approved internal mirror/registry**. Never bypass or switch away from an internal mirror just because a package fails to install: it may be a mandatory supply-chain security control.

### 9.3. `npm install` Spawning Scripts Is a Separate Layer

During package scripts or lifecycle hooks, child processes may:

- Inherit proxy environment variables.
- Receive certain npm config variables.
- Invoke `git`, `curl`, Python, Java, or binaries with completely different proxy rules.
- Download dependencies from URLs outside the npm registry.

Therefore, **npm reaching the registry does not prove all `postinstall` scripts will succeed on the network**. Inspect child tools, egress destinations, and allowed policies.

### 9.4. Checking npm Version and Config Sources Safely

```bash
npm --version
npm config get userconfig
```

These commands typically print only the version and config file path (the path itself may still be internal info). By contrast, `npm config list`, `npm config get proxy`, `npm config get https-proxy`, or `npm install --verbose` logs **can expose hostnames and credentials**. Run them only in controlled investigations and redact before sharing.

### 9.5. A Node.js App Is Not Automatically `npm`

Node apps using `fetch`, `http`, `https`, Axios, or other HTTP clients have **proxy behavior varying by Node version and library**. `.npmrc` configures `npm`, not arbitrary HTTP requests inside your Node application.

Always check the documentation of the **HTTP client actually used by the app**, not just `npm config`.

## 10. Python: `pip` and `Requests` Have Separate Config Layers

Python is an ecosystem, not a single HTTP client. `pip`, `urllib`, `requests`, `httpx`, raw sockets, and custom client code can all handle proxies differently.

### 10.1. `pip`: Options, Config, and Environment

`pip` supports `--proxy`, `PIP_PROXY`, and `pip.conf`/`pip.ini` per OS; underlying HTTP libraries can also read standard proxy environment variables.

```bash
# Prints only pip version metadata for the invoked interpreter:
python -m pip --version
```

Avoid running `pip install --proxy 'http://user:password@...'` in terminals that record history or runner logs. Commands like `python -m pip config debug` help locate config sources yet **may print sensitive values**; never paste raw output into tickets.

### 10.2. Do Not Confuse pip `index-url` with `proxy`

Two distinct concepts:

```text
index-url  = URL of the package repository/mirror
proxy      = intermediate server forwarding network requests
```

An organization may require `pip` to use an **internal index** together with a specific proxy. Switching `index-url` to public PyPI when hitting a proxy error does not necessarily fix connectivity and may violate supply-chain policy.

### 10.3. Requests: Environment Usage When Enabled

Python `requests` commonly honors `http_proxy`, `https_proxy`, `no_proxy`, `all_proxy`, and uppercase equivalents based on environment; proxies can also be passed per request.

Snippet making **no network calls**, only constructing an object:

```python
import requests

session = requests.Session()
print("trust_env:", session.trust_env)
session.close()
```

In `requests`, `trust_env` governs whether environment sources (including proxy vars and certain config files) are used. **Never set `trust_env=False` just to bypass a proxy**; use it only when the app has an explicit, approved network contract.

### 10.4. `session.proxies` Can Interact Unexpectedly with Environment

Per `requests` documentation, `session.proxies` can be **overridden by proxy environment variables in certain code paths**; to force a specific proxy, docs recommend passing `proxies` **directly on the request**. Even then, do not generalize precedence across every HTTP library or version from one `requests` behavior.

If a Python app running under cron/CI misses a proxy, inspect **the exact Python process's environment** and that HTTP client's config, not just `pip config` in a dev terminal.

### 10.5. `NO_PROXY` and Trust Bundles Are Separate Mechanisms

In `requests`, `REQUESTS_CA_BUNDLE` or dedicated CA parameters specify certificates to **verify TLS certificates**; they do not decide which hosts bypass the proxy.

Never use `verify=False` in `requests` or `--trusted-host` in `pip` to mask an unverified proxy problem. If a proxy performs valid TLS inspection, install its CA per organizational policy and verify the certificate chain.

## 11. Java Tools: Maven and Gradle Do Not Use Comma-Separated `NO_PROXY` by Default

Many Java networking libraries rely on **JVM system properties**, framework configs, or custom `ProxySelector` implementations. Maven and Gradle have distinct official configurations.

### 11.1. Maven: `<proxies>` in `settings.xml`

Conceptual example, **not a file you must create**:

```xml
<settings>
  <proxies>
    <proxy>
      <id>example-proxy</id>
      <active>true</active>
      <protocol>http</protocol>
      <host>proxy.example.net</host>
      <port>3128</port>
      <nonProxyHosts>localhost|*.internal.example.org</nonProxyHosts>
    </proxy>
  </proxies>
</settings>
```

Maven uses **`|` (pipe)** to delimit `nonProxyHosts` per Java/Maven conventions, unlike the comma-separated `NO_PROXY` common elsewhere. Maven's user settings file is often `~/.m2/settings.xml`, though CI/tools can specify another path. Never hard-code plaintext username/password in examples or commit internal settings.

### 11.2. Gradle: JVM System Properties

Example snippet in `gradle.properties`:

```properties
systemProp.http.proxyHost=proxy.example.net
systemProp.http.proxyPort=3128
systemProp.https.proxyHost=proxy.example.net
systemProp.https.proxyPort=3128
systemProp.http.nonProxyHosts=localhost|*.internal.example.org
```

Gradle documents proxy settings via **JVM system properties**; you cannot assume `https_proxy` or `NO_PROXY` will be honored by every plugin or repository resolver.

Details vary by Java/Gradle version and plugins. The Gradle Daemon persists across commands; after updating config, verify the **daemon and live environment**, not just the terminal where you edited variables.

### 11.3. `nonProxyHosts` Is Not Identical to `no_proxy`

In Maven/Gradle/JVM, wildcards, case sensitivity, separators, and ports follow Java/tool rules:

```text
nonProxyHosts = localhost|*.internal.example.org
no_proxy      = localhost,.internal.example.org
```

They express **similar intent** yet are not byte-for-byte interchangeable. A valid `curl` string can be **invalid** if pasted straight into `gradle.properties`.

### 11.4. Java TLS/CA Uses Its Own Truststore

A JVM may use the Java truststore or a custom trust manager. When a proxy performs TLS inspection, browsers and `curl` succeeding **does not prove** Maven or Gradle trusts that CA.

Do not blindly guess changes to:

```text
https.protocols / trustStore / disable SSL checks
```

Inspect the certificate chain and apply an administrator-approved truststore strategy scoped to the tools that need it.

## 12. APT on Debian/Ubuntu: Package Manager Proxy Config

APT may read `http_proxy` in appropriate contexts, and also supports dedicated options such as:

```text
Acquire::http::Proxy
Acquire::https::Proxy
Acquire::http::Proxy::hostname
```

along with per-host, direct, and proxy auto-detection mechanisms depending on version.

### 12.1. Example APT Config Syntax

```text
// Illustrative apt.conf snippet, NOT a shell script:
Acquire::http::Proxy "http://proxy.example.net:3128/";
Acquire::https::Proxy "http://proxy.example.net:3128/";
```

Such lines may be placed in `apt.conf` or under `apt.conf.d` per target system conventions. **Never edit machine-wide APT config** just to test one command; it requires machine permissions and policy approval.

### 12.2. `DIRECT` and Per-Host Config

APT supports `DIRECT` in proxy config to bypass the proxy for a specific host. That **differs** from setting `NO_PROXY=*` across an entire process or all tools.

APT directives must follow **APT syntax**; never copy `Acquire::http::Proxy` into `.npmrc` or an environment variable expecting it to work.

### 12.3. `sudo apt` May Not See Shell Variables

Commands run via `sudo` get a **different** environment from the user's terminal according to `sudoers`/PAM/launcher rules. Consequently:

- `curl` seeing `http_proxy` in a developer shell does not guarantee APT sees it.
- `sudo` may strip environment variables by policy.
- Machine-wide APT config may still apply even when Process env lacks the variable.
- Never default to `sudo -E` to forward the entire environment (which can leak credentials or untrusted variables).

Follow your organization's runbook to configure APT or the workload environment properly.

## 13. Docker: Daemon, Build, and Container Proxies Differ

Docker involves at least **three distinct network contexts**:

```text
  Host / Docker CLI
          |
          v
  Docker daemon  --------> Image registry
          |
          +----> Docker build process ----> package repositories
          |
          +----> Running container  ------> API/services
```

**A single `HTTPS_PROXY` in the host terminal does not configure all three.** The Docker daemon may run as a separate service; builds and containers receive environments from Docker config and flags.

### 13.1. Daemon Proxy

On Docker Engine, the daemon can have its own proxy config for pulling from image registries, configured via daemon config or service environment.

Structural example only—do not edit `daemon.json` unnecessarily:

```json
{
  "proxies": {
    "http-proxy": "http://proxy.example.net:3128",
    "https-proxy": "http://proxy.example.net:3128",
    "no-proxy": "localhost,127.0.0.1,.internal.example.org"
  }
}
```

Per Docker Docs, explicit daemon proxy config can **take precedence over** daemon environment variables. **Docker Desktop** manages proxy settings via its Desktop UI; do not apply Linux Engine `daemon.json` recipes blindly across every Desktop setup.

### 13.2. Docker Client Config Can Supply Proxy Vars to Builds/Containers

Docker CLI reads user configuration such as `~/.docker/config.json`; per Docker Docs, its `proxies` section can supply proxy env vars to created builds/containers:

```json
{
  "proxies": {
    "default": {
      "httpProxy": "http://proxy.example.net:3128",
      "httpsProxy": "http://proxy.example.net:3128",
      "noProxy": "localhost,127.0.0.1,.internal.example.org"
    }
  }
}
```

This is a **different config layer from the daemon**. Host client proxy config does not prove daemon image pulls or container runtime traffic follow the same path.

### 13.3. Build Args, Runtime Environment, and Image Layers

Docker provides mechanisms such as:

```bash
# ILLUSTRATION ONLY; build requires context and creates build effects.
docker build \
    --build-arg HTTPS_PROXY='http://proxy.example.net:3128' \
    .

# ILLUSTRATION ONLY; running a container performs real execution.
docker run \
    --env HTTPS_PROXY='http://proxy.example.net:3128' \
    example-image:tag
```

Build args **differ** from runtime `--env`. For supported proxy build args, Docker has special handling to avoid persisting certain proxy args into image history/cache under specific conditions. Even so, **never put secrets into Dockerfile `ENV` or accidentally print build args inside `RUN`/logs**; applications or layers can still expose them.

### 13.4. Container Env Can Be Inspected

Per Docker Docs, container environment variables appear in container configuration via APIs/`inspect` and risk persisting inside images if committed improperly. Treat proxy URLs containing credentials as secrets and use authorized injection methods.

**Never run `docker inspect` or dump full config and share raw output** while troubleshooting, because it may expose other sensitive variables.

### 13.5. `NO_PROXY` Inside Containers Must Reflect Container Network Names

An app inside a container may reach `http://db:5432`, `http://service:8080`, or internal DNS names. Inside a container, `localhost` refers to **the container itself**, not the host or sibling containers.

Hence, host `NO_PROXY` may be wrong inside a container. Identify the **exact hostnames and ports of real requests** rather than copying a laptop's bypass list verbatim.

### 13.6. Kubernetes Also Has Multiple Scopes

In Kubernetes, proxy env vars can be injected into individual Pods/Containers, whereas image pulls are handled by the node's container runtime. Variables set inside a Deployment **do not configure the node's container runtime proxy**.

When hitting `ImagePullBackOff`, separate the **node→registry** path from the **container→API** path. Each requires the right owner, policy, and logs.

## 14. PowerShell: `Invoke-WebRequest` and Native `curl.exe`

PowerShell spans multiple HTTP clients. Typing the same command in PowerShell does not guarantee the same proxy stack.

### 14.1. `Invoke-WebRequest` in PowerShell 7+

Per Microsoft Learn, PowerShell 7+ uses **`.NET HttpClient.DefaultProxy`** in supporting web cmdlets. On Windows, it can read proxies from **environment variables**, falling back to user proxy settings when env vars are unset. On macOS it can use system proxy settings; on Linux, without matching proxy env vars, the default is generally direct.

This explains why PowerShell 7+ can behave **differently from `curl`** under the exact same environment:

- .NET may accept uppercase `HTTP_PROXY` per its own rules, whereas `curl` on case-sensitive systems enforces the HTTPoxy exception.
- .NET applies its own parsing rules for `NO_PROXY` and OS proxy settings.
- Web cmdlets accept `-Proxy` where supported.
- Outcomes also depend on runtime, authentication, and TLS trust.

### 14.2. Windows PowerShell 5.1 Does Not Follow Modern .NET Paths

Windows PowerShell 5.1 runs on **.NET Framework** and can pull proxy config from legacy Windows Internet/proxy APIs. Do not take PowerShell 7's `HttpClient.DefaultProxy` behavior and assert it matches every `Invoke-WebRequest` in PS 5.1.

When two sessions differ, compare:

```powershell
$PSVersionTable.PSVersion
$PSVersionTable.PSEdition
$Host.Name
```

These commands are read-only runtime checks; they do not test proxy connectivity.

### 14.3. Check Whether PowerShell Calls `curl` or an Alias

In **Windows PowerShell 5.1**, `curl` can be an alias for `Invoke-WebRequest`, rather than `curl.exe`. In PowerShell 7+ or other environments, resolution differs.

```powershell
Get-Command -Name curl -All -ErrorAction SilentlyContinue |
    Select-Object CommandType, Name, Source

Get-Command -Name curl.exe -ErrorAction SilentlyContinue |
    Select-Object CommandType, Name, Source
```

Never conclude "`curl` ignored `https_proxy`" until you confirm whether you ran the **`curl` binary** or the **PowerShell web cmdlet**.

### 14.4. `-Proxy` on Web Cmdlets Is Per-Invocation

Syntax example; **does not run automatically**:

```powershell
# ILLUSTRATION: running this sends a request via the specified proxy.
Invoke-WebRequest `
    -Uri 'https://packages.example.org/' `
    -Proxy 'http://proxy.example.net:3128'
```

Web cmdlet `-Proxy` differs from `curl --proxy`. Supply credentials per documentation for your `Invoke-WebRequest`/`Invoke-RestMethod` version and security policy; never hard-code passwords into URIs or scripts.

### 14.5. `Invoke-RestMethod` and Other .NET Applications

`Invoke-RestMethod` shares the web cmdlet family, yet a custom C# application can configure `HttpClientHandler`, `WebProxy`, `HttpClient`, or `UseProxy = false`, overriding environment handling. Never assume **every .NET app** resolves proxies like PowerShell.

Likewise, `git.exe`, `curl.exe`, and `python.exe` are separate native processes: they can inherit environment variables, yet do not use PowerShell web cmdlet settings.

## 15. Operating System Proxy Settings: PAC, Browser, and WinHTTP

Many enterprises configure proxies through **Windows Settings**, Group Policy/MDM, PAC/WPAD, or managed mechanisms. Those layers are **not identical** to `HTTPS_PROXY` in the environment.

### 15.1. Windows User Proxy and PAC

On Windows, a user may have manual proxy settings, auto-detect, or **PAC (Proxy Auto-Configuration)**. PAC scripts can decide per hostname/URL whether a request goes `DIRECT` or through a specific proxy.

However:

- Not every CLI tool evaluates PAC or Windows proxy settings.
- Tools with `--proxy` or environment variables may override or ignore OS settings.
- PAC scripts can be updated dynamically by org policy.
- Software may cache proxy decisions during a session.

Never disable PAC/WPAD or edit machine-wide policies just to make a package tool work.

### 15.2. WinHTTP Is a Separate Layer

Windows maintains WinHTTP proxy configuration used by certain services and APIs. A standard read-only inspection command on Windows:

```powershell
# Read-only WinHTTP proxy check; modifies nothing:
netsh winhttp show proxy
```

Output describes **only WinHTTP settings**, not all browsers, `curl`, npm, or PowerShell 7+. Never infer from `Direct access` that every application bypasses proxies.

**Never run** `netsh winhttp set proxy` or `reset proxy` casually: that modifies system/service behavior beyond one tool.

### 15.3. Browser Works, Yet CLI Fails

Browsers can use system proxy/PAC, cookies, integrated authentication, and their own certificate stores. Meanwhile:

- `curl` may use environment variables and its build's trust store.
- Git uses libcurl/config and credential helpers.
- npm uses its fetch library and `.npmrc`.
- JVM uses the Java truststore and system properties.
- Docker daemon is a background service with its own environment.

A browser opening a URL proves only that the **browser's path** succeeded. Diagnose each CLI against its own proxy stack.

### 15.4. Linux Desktop Proxy vs. CLI

A Linux desktop environment may have GUI proxy settings, whereas an SSH login shell receives only the environment initialized by login/session. A systemd daemon may inherit neither `~/.profile` nor desktop session proxies.

On macOS, system proxy settings and shell environments can likewise diverge. **Do not overload all shell startup files** just because one app needs a proxy.

### 15.5. Proxy Env Is Not `PATH`

`PATH` governs how the shell finds the executable. Proxy variables govern **network behavior if the tool chooses to read them**. If `curl` resolves to a different binary via `PATH`, editing `HTTPS_PROXY` may fix nothing.

When investigating, record the **exact binary and version** alongside proxy config. The same command name does not guarantee the same binary or code path.

## 16. Securing Proxy Credentials and TLS

Configuring a proxy for HTTP requests may be an ordinary requirement, yet **how credentials, CAs, and bypass lists are handled** determines real security exposure.

### 16.1. Never Embed Passwords in Proxy URLs

A URL like:

```text
http://username:password@proxy.example.net:3128
```

is unsafe for storing secrets, even when supported by tools. It can leak via:

- Shell history or process command lines.
- `env`, `printenv`, or PowerShell `Get-ChildItem Env:`.
- `npm config list`, Git config, `pip config debug`, or verbose logging.
- CI logs when shell tracing (`set -x`) or debug mode is enabled.
- Container metadata, image layers, or build logs.
- Support tickets, crash reports, profilers, or child processes inheriting the environment.

**Never print full `env` or `Get-ChildItem Env:`** in diagnostics, especially on machines using proxy authentication.

### 16.2. Special Encoding in URLs Is Not Security

If a username has special characters, URL parsers may require **percent-encoding** per URI rules. Yet `%40` for `@` or `%3A` for `:` **does not hide secrets** and is not encryption.

Prefer credential-store/OS-integrated authentication or authorized proxy configuration, minimizing plaintext exposure. For any script handling real passwords, enforce secret-management and rotation policies.

### 16.3. Each Application Supports Different Authentication Schemes

Proxies may require Basic, NTLM, Negotiate/Kerberos, or org-specific schemes. One tool can pass Windows user tokens automatically, another needs explicit proxy auth options, and some schemes are unsupported on certain OSes/builds.

You cannot fix `407 Proxy Authentication Required` universally by renaming `https_proxy` to `HTTPS_PROXY`. Determine **which auth scheme the proxy requires** and whether the client supports it.

### 16.4. Never Disable TLS Verification to "Fix Proxies"

Shortcuts that weaken connection verification are **never default fixes**:

```text
curl --insecure
git config http.sslVerify false
NODE_TLS_REJECT_UNAUTHORIZED=0
npm config set strict-ssl false
requests.get(..., verify=False)
```

Never run those commands or set those variables just to silence certificate errors. Inspect the origin CA, proxy TLS inspection CA, certificate chain, hostname, system clock, and **the specific client's trust store**.

### 16.5. `HTTPS_PROXY` Does Not Guarantee End-to-End Trust

An HTTPS target reached via HTTP `CONNECT` preserves end-to-end TLS to the origin if uninterrupted. However, enterprise networks may enforce TLS interception per policy, presenting a chain signed by a corporate CA.

Never import CAs from untrusted sources or copy unknown certificate bundles onto production systems. Trust distribution must come from authorized administrators through trusted channels.

### 16.6. Proxies Are Also a Privacy Boundary

Proxies may log hostnames, URLs, and request metadata per policy. A misconfigured `NO_PROXY` can send internal hostnames to an external proxy; an overly broad bypass can evade egress controls.

When designing `NO_PROXY`, list only destinations authorized for direct access—never add broad wildcards "to avoid errors." Technical reachability does not imply permission to bypass network policy.

### 16.7. CI Reproducibility and Auditability

A trustworthy CI job should:

1. Receive proxy settings **scoped strictly to the job/container** that needs them.
2. Fetch credentials from an organization-managed secret store.
3. Keep secrets out of committed files, Docker `ENV`, build outputs, and debug logs.
4. Use approved CA bundles/truststores and enforce TLS checks.
5. Record **destination, tool/version, proxy source, and outcome** without printing secrets.
6. Clean up and rotate credentials, leaving none in workspaces or artifacts.

## 17. Connection Troubleshooting: Pinpointing the Failing Layer

A "package download failed" symptom can originate in many layers:

```text
               Tool fails to download data
                              |
                      Identify executable
                         and version
                              |
                   Verify real URL/protocol
                              |
                Inspect tool config + env (redacted)
                              |
                    Which proxy did tool pick?
                              |
                +-------------+-------------+
                |                           |
             Direct                      Via proxy
                |                           |
        DNS / firewall / TLS       Proxy DNS / TCP / auth
                |                           |
                +-------------+-------------+
                              |
                Origin TLS / HTTP / app error
```

### 17.1. Common Symptom Table

| Symptom | Potentially involved layer | Appropriate check |
| --- | --- | --- |
| Cannot resolve **proxy hostname** | Proxy DNS | DNS/network to proxy from exact process/network |
| Cannot resolve **origin hostname** | Origin DNS or direct route | Was proxy selected? Does client or proxy resolve origin? |
| TCP connection refused/timed out | Port, firewall, route, or proxy service | Verify endpoint/port and actual network scope |
| HTTP `407 Proxy Authentication Required` | Proxy authentication | Required auth scheme and valid credentials |
| HTTP `401 Unauthorized` | Usually **origin** authentication | Distinguish origin response from proxy response |
| HTTP `403 Forbidden` | Origin or proxy/policy | Check response headers/logs from the responding hop |
| `certificate verify failed` | TLS trust/chain/hostname | Client CA, origin, inspection CA, and system clock |
| `curl` works, Git fails | Git config/HTTP transport/credentials | `http.proxy`, remote URL type, libcurl |
| `curl` works, Java fails | JVM proxy properties or truststore | Maven/Gradle config and Java TLS chain |
| Browser works, terminal fails | PAC/OS proxy vs. env/CLI | Inspect each proxy stack separately |
| Terminal works, CI fails | Different user/launcher/container env | Inspect the actual runner and child |
| `docker pull` fails, container has Internet | Daemon proxy vs. container proxy | Daemon registry path and Docker Desktop/Engine config |
| Container fails, `docker pull` works | App/container network/config | Runtime env, DNS, and `NO_PROXY` |
| Tool fails only for internal hosts | `NO_PROXY` or split-horizon DNS | Actual host, bypass list, client matching rules |
| Tool fails only for HTTPS | `CONNECT`, proxy auth, or TLS trust | Proxy scheme/port and certificate chain |
| Log shows unexpected hostname | Config file/CLI flag overriding env | Check config sources and scope |
| Changed env yet tool ignores it | Running process cached proxy client | Restart target process per procedure |

### 17.2. `curl` Exit Codes Only Hint at the Failing Layer

Common `curl` exit codes:

| Code | Typical hint |
| --- | --- |
| `5` | Could not resolve proxy |
| `6` | Could not resolve host |
| `7` | Failed to connect to host/proxy |
| `22` | HTTP response treated as failure under flags like `--fail` |
| `28` | Operation timeout |
| `35` | SSL/TLS handshake error |
| `60` | Certificate verification failed |

These are **diagnostic hints**, not absolute proof the root cause is the proxy. Flags like `curl --fail` change how HTTP statuses map to exit codes; always inspect error text, tool version, and endpoint.

### 17.3. Ordered Investigation Procedure

1. **Confirm the real command:** `curl.exe` or PowerShell alias? `git.exe` over HTTPS or SSH? Which child tool does npm/pip spawn?
2. **Confirm where it runs:** laptop, container, Docker daemon, CI runner, service, or WSL?
3. **List configured proxy sources:** which env vars exist, and do tool config files hold proxy keys? Never print credentials.
4. **Determine precedence for that exact version:** CLI flags, config, env, OS settings, PAC, defaults.
5. **Separate direct vs. proxy:** which hosts match `NO_PROXY`, and did the request actually go to the proxy?
6. **Check authorized connectivity:** DNS and TCP to the right hop; never test against unauthorized endpoints.
7. **Check authentication and TLS:** `407` vs. `401`; CA trust vs. proxy selection.
8. **Change one layer only**, record snapshot/approval, and re-test.
9. **Verify the real consumer**, exit status, and avoid storing logs with secrets.

### 17.4. Why Doesn't a Timeout Prove the Proxy Variable Is Wrong?

Timeouts can stem from DNS, firewalls, an overloaded proxy, an unresponsive origin, or TLS/trust issues. Changing `NO_PROXY` and seeing different behavior does not prove the intended egress path; combine **hop-by-hop connectivity, request path, and redacted logs**.

## 18. Hands-On Practice: Observing Proxy Config Without Leaking Values

This practice identifies **which proxy variable names are set** and **which exact tool is invoked**. None of the steps below require Internet requests, environment changes, or writing files.

### 18.1. Bash: Listing Defined Proxy Variable Names

```bash
for name in \
    http_proxy https_proxy all_proxy no_proxy \
    HTTP_PROXY HTTPS_PROXY ALL_PROXY NO_PROXY
do
    if printenv "$name" >/dev/null 2>&1; then
        printf 'defined: %s\n' "$name"
    fi
done
```

Output shows **variable names only**; no URLs or credentials are printed. On case-sensitive systems both casings may appear. Output does not reflect private Git/npm/Java configs, and a **defined** variable could still be empty or ignored by a tool.

### 18.2. PowerShell: Printing Proxy Variable Names Only

```powershell
Get-ChildItem Env: |
    Where-Object {
        $_.Name -match '^(?i)(http_proxy|https_proxy|all_proxy|no_proxy)$'
    } |
    Select-Object -ExpandProperty Name
```

This omits `.Value`. Even variable names may be treated as internal metadata under some policies; never attach full environments to incident records.

### 18.3. PowerShell: Checking Command Resolution

```powershell
foreach ($name in @('curl', 'curl.exe', 'git', 'npm', 'python')) {
    Get-Command -Name $name -All -ErrorAction SilentlyContinue |
        Select-Object CommandType, Name, Source
}
```

Shows **which commands PowerShell resolves**, without invoking those programs. Missing outputs simply mean a tool is not installed. An alias or function can shadow a native executable of the same name.

### 18.4. Bash: Do Not Confuse Shell Expansion with Proxy Content

In Bash, you can inspect a **simulated** URL in a local variable without making connections:

```bash
demo_proxy='http://proxy.example.net:3128'
printf 'Length of demonstration URL: %s\n' "${#demo_proxy}"
```

This prints no secrets and alters no global environment. With **real proxy URLs containing credentials**, however, even length, hostnames, or token fragments can be sensitive; avoid logging more metadata than necessary.

### 18.5. Verifying the Network Contract Before Live Tests

Before any test that touches the network, document:

| Field | What to record (without secrets) |
| --- | --- |
| Tool | Exact binary name and version |
| Destination | Permitted host/protocol/port for testing |
| Proxy source | Environment, CLI flag, config file, PAC, or daemon |
| Bypass | Tool-specific `NO_PROXY`/`nonProxyHosts` rules |
| Identity | User, service, container, or CI runner |
| Trust | Admin-approved CA/truststore |
| Expectation | Via proxy or direct, expected HTTP status/exit code |
| Security | Where logs are redacted, cleanup/rollback plan |

### 18.6. Scenario-Based Decision Matrix

| Scenario | Context to configure | Do not choose blindly |
| --- | --- | --- |
| `curl` needs proxy for one URL | `--proxy` on an authorized command | Persistent Machine variables |
| `git fetch` HTTPS in one repo | Git `http.proxy`/URL-specific or scoped env | SSH proxy when remote is HTTPS |
| `git clone` SSH | SSH transport/network policy | Assuming `HTTPS_PROXY` suffices |
| npm registry works yet `postinstall` fails | Actual child tool and process env | Editing only `.npmrc` and stopping |
| `pip` uses internal index | pip index/config and HTTP proxy | Switching index to public PyPI |
| Gradle fails to fetch dependencies | JVM properties and truststore | Pasting comma-separated `NO_PROXY` into `nonProxyHosts` |
| `docker pull` fails | Docker daemon/registry network | Setting proxy only inside containers |
| Container fails calling internal API | Container app env/DNS/`NO_PROXY` | Editing only daemon proxy |
| `Invoke-WebRequest` differs from `curl.exe` | .NET/Windows proxy stack and curl config | Assuming `curl` is always the native binary |
| Browser works yet CLI fails | Each client's proxy/PAC and credentials | Disabling TLS verification |

### 18.7. Completion Criteria for a Diagnosis

A proxy issue is **explained** when you know:

1. **Which process** actually originates the network request.
2. **Which layer** selects the proxy and why.
3. Traffic reaches the **right hop** under network policy (proxy or direct).
4. Whether the fault is DNS, TCP connectivity, authentication, certificates, or the application.
5. The fix sits at the **narrowest scope** and is reproducible via runbook/test.
6. No credentials leaked, TLS protections remain intact, and changes are reversible.

## 19. Practice Exercises with Answers

### Exercise 1 — Which URL Does `HTTPS_PROXY` Describe?

Given:

```text
HTTPS_PROXY=http://proxy.example.net:3128
```

**Question:** Is this wrong because the proxy URL starts with `http://`?

**Answer:** No. `HTTPS_PROXY` typically applies to requests with **HTTPS target URLs**; an HTTP proxy handles HTTPS targets via `CONNECT`. The proxy URL scheme describes how the client talks to the proxy, and need not match the origin's scheme.

### Exercise 2 — Why Does `curl` Ignore `HTTP_PROXY` on Linux?

**Answer:** `curl` intentionally ignores uppercase `HTTP_PROXY` for HTTP targets on case-sensitive systems to prevent HTTPoxy via CGI headers. Use a supported `curl` config such as lowercase `http_proxy` when authorized; do not assume every other client has this same exception.

### Exercise 3 — Can `http_proxy` and `https_proxy` Share the Same Value?

**Answer:** Yes, when the same proxy endpoint handles both HTTP and HTTPS requests through appropriate mechanisms. Still, never assume a single proxy server allows every protocol through the network.

### Exercise 4 — If `ALL_PROXY` Is Set, Do Protocol-Specific Variables Still Matter?

**Answer:** Yes. In `curl`, **protocol-specific** proxy variables generally take priority over the `ALL_PROXY` fallback. Another library might not support `ALL_PROXY` at all; read the target tool's contract.

### Exercise 5 — Does `NO_PROXY=localhost` Bypass `127.0.0.1`?

**Answer:** Do not assume so. Some clients match **literal hostnames in the URL** without equating the two. If loopback hostname, IPv4, and IPv6 must all bypass, test `localhost`, `127.0.0.1`, and `::1` against the real tool's parser.

### Exercise 6 — Is `NO_PROXY=192.0.2.0/24` Portable?

**Answer:** No. `curl` added CIDR support in **7.86.0**, yet many other `NO_PROXY` parsers do not recognize CIDR ranges. For other tools, read docs and test rather than copying CIDR into every environment.

### Exercise 7 — Why Is `NO_PROXY=*` Dangerous?

**Answer:** In `curl` it bypasses the proxy for all hosts. On networks requiring proxy egress, it can make requests go direct, fail, or violate controls. Never use it as a "quick fix" or place it in machine-wide environments.

### Exercise 8 — Setting Proxy for One Bash Invocation

**Answer:**

```bash
https_proxy='http://proxy.example.net:3128' \
    curl --version
```

This passes the variable only to that `curl` process without touching profiles. Since `curl --version` makes no network connection, it tests syntax/binary invocation only, **not live proxy connectivity**.

### Exercise 9 — Git HTTPS Fails Even Though `curl` Works

**Answer:** Check whether `git` uses HTTPS or SSH transport, `http.proxy` or URL-specific proxy keys, Git config origins, and credentials. `http.proxy` can override environment variables; never change machine-wide proxy settings just for one repository.

### Exercise 10 — Does a Git SSH Remote Use `HTTPS_PROXY`?

**Answer:** No guarantee. SSH uses its own transport and config, such as `ProxyCommand`/`ProxyJump` when permitted. `https_proxy` applies to HTTP(S) clients and does not automatically configure Git's `ssh`.

### Exercise 11 — npm Reaches Registry Yet `postinstall` Fails

**Answer:** Lifecycle scripts may invoke **different native tools or HTTP libraries** than npm itself. Identify the exact child process and destination, inspect inherited env, that tool's own proxy config, and proxy auth/TLS. Never assume npm registry success means all child tools share the same path.

### Exercise 12 — Is `pip`'s Internal Index a Proxy?

**Answer:** No. An internal index is a **package source**. A proxy is an intermediary server forwarding requests. `pip` may need both. Never switch the index to public PyPI as a workaround if policy mandates an internal mirror.

### Exercise 13 — Does Maven Accept Comma-Separated `nonProxyHosts`?

**Answer:** Maven/JVM uses a **`|`-delimited** list with Java wildcard rules—e.g., `localhost|*.internal.example.org`—not the comma-separated grammar of `NO_PROXY` in many CLIs.

### Exercise 14 — `docker pull` Fails While Host `curl` Works

**Answer:** The Docker daemon has its **own** proxy environment/config, often running as a service under a different account. Inspect the daemon's registry network and Docker Engine/Desktop config; do not assume the daemon inherits variables from your host terminal.

### Exercise 15 — Container Cannot Reach `http://service:8080`

**Answer:** Check how `service` resolves in container DNS, whether `NO_PROXY` **inside the container** bypasses it properly, egress/proxy policies, and ports. Container `localhost` is not another container service.

### Exercise 16 — What Is `curl` in PowerShell 5.1?

**Answer:** It **may** be an alias for `Invoke-WebRequest`. Verify with:

```powershell
Get-Command -Name curl -All -ErrorAction SilentlyContinue |
    Select-Object CommandType, Name, Source
```

Never infer `Invoke-WebRequest` behavior from `curl.exe` documentation.

### Exercise 17 — Browser Uses Proxy; Will PowerShell 7 Also Use It?

**Answer:** Possibly, yet not guaranteed. Browsers may rely on PAC or OS integration, while PowerShell 7+ web cmdlets rely on `.NET HttpClient.DefaultProxy` and OS-specific env/fallback behavior. Test the actual tool and version rather than extrapolating from a browser.

### Exercise 18 — How Does `407` Differ from a TLS Certificate Error?

**Answer:** `407 Proxy Authentication Required` indicates the proxy demands authentication; certificate verification failure concerns TLS trust, chain, or hostname verification. Inspect proxy scheme, auth, origin/interception, and truststore. **Never use `--insecure` to fix proxy auth errors.**

### Exercise 19 — Should Proxy Passwords Go into `Dockerfile ENV`?

**Answer:** No. Environment values inside images, containers, or build logs can leak via image layers, metadata, and inspection. Use approved infrastructure secret/proxy mechanisms, keep scopes tight, and never commit secrets to `Dockerfile`s.

### Exercise 20 — Planning a CI Proxy Fix

**Scenario:** A laptop downloads packages fine, a CI container fails to fetch Maven dependencies, `curl` on the runner reaches some URLs, yet the Maven build reports a certificate error.

**Suggested answer:**

1. Identify the exact job, image, **JDK/Maven version**, user, and dependency host.
2. Inspect proxy env variable names and Maven/JVM configs present **without printing credentials**.
3. Determine whether Maven uses `<proxies>` in `settings.xml`, JVM properties, or a dedicated transport/plugin.
4. Check Java-formatted `nonProxyHosts` and verify whether the destination should go via proxy or direct.
5. Separate TCP, HTTP `407`, and **Java TLS truststore/certificate chain** issues; `curl` succeeding does not prove Java trusts the same CA.
6. Obtain org-approved CA/truststore and proxy authentication; **never disable TLS verification**.
7. Apply minimal configuration scoped to the job/runner, protecting secrets and avoiding raw debug dumps.
8. Re-test on that exact runner, verify exit codes/artifacts, and write a runbook with rollback steps.

## 20. Key Takeaways

- **Proxy env vars are only one config source.** Shells, tool configs, CLI flags, OS proxy/PAC, daemons, and HTTP libraries each enforce their own precedence.
- **`http_proxy`/`https_proxy` select the proxy per target URL scheme**, not necessarily requiring the proxy's own URL scheme to match. HTTPS via an HTTP proxy normally uses `CONNECT`.
- **`curl` specifically ignores uppercase `HTTP_PROXY` for HTTP targets on case-sensitive systems** to mitigate HTTPoxy; never treat casing as universally portable across tools.
- **`NO_PROXY` has no unified grammar** for suffixes, wildcards, ports, CIDR, IPv6, or IP resolution. Verify in the real client; `NO_PROXY=*` can make `curl` bypass the proxy for all hosts.
- **Set proxies in the narrowest needed scope:** one command, one process, one project, or one runner. Environment variables are inherited by children but do not update already-running processes.
- **Git HTTP has `http.proxy`; npm has `.npmrc`; pip/Requests have their own configs; Maven/Gradle use JVM properties/settings; APT uses `Acquire::*`; Docker separates daemon/client/build/container configs.** Never copy one config syntax across tools.
- **PowerShell 5.1 and 7+ use different HTTP stacks; `curl` may be an alias in PS 5.1.** WinHTTP, browser PAC, and `.NET HttpClient.DefaultProxy` are not one shared setting.
- **Proxy auth differs from TLS trust.** HTTP `407` is not proof of a bad certificate; certificate errors must never be "solved" by turning off TLS verification.
- **Proxy URLs can hold credentials or internal hostnames.** Never print raw `env`, npm/Git config, `docker inspect`, or verbose logs to shared systems; never hard-code passwords into source files.
- **Diagnose along the real request path:** verify binary, identity, environment, config sources, proxy vs. direct, DNS/TCP/auth/TLS, and confirm with the real consumer and network policy.

## References

Consult the documentation below for **exact tool versions** and organizational policy:

- [curl — environment variables and proxies](https://curl.se/docs/manpage.html): `http_proxy`, `HTTPS_PROXY`, `ALL_PROXY`, `NO_PROXY`, and uppercase exception.
- [Git — git-config](https://git-scm.com/docs/git-config): `http.proxy`, URL-specific HTTP config, and config scopes.
- [GNU Wget Manual — Proxies](https://www.gnu.org/software/wget/manual/html_node/Proxies.html): `http_proxy`, `https_proxy`, `no_proxy`, and `.wgetrc`.
- [npm Docs — Config](https://docs.npmjs.com/cli/using-npm/config/): `proxy`, `https-proxy`, `.npmrc`, and environment.
- [pip Documentation — pip command options](https://pip.pypa.io/en/stable/cli/pip/): `--proxy`, `PIP_PROXY`, config, and flags.
- [Requests — Advanced Usage: Proxies](https://docs.python-requests.org/en/latest/user/advanced/): environment, per-request proxies, and `trust_env`.
- [APT transport HTTP](https://manpages.debian.org/unstable/apt/apt-transport-http.1.en.html): `Acquire::http::Proxy`, per-host proxies, and `DIRECT`.
- [Maven — Configuring a Proxy](https://maven.apache.org/guides/mini/guide-proxies.html): `settings.xml` and `nonProxyHosts`.
- [Gradle — Networking with Gradle](https://docs.gradle.org/current/userguide/networking.html): JVM system properties and `nonProxyHosts`.
- [Docker — Daemon proxy configuration](https://docs.docker.com/engine/daemon/proxy/): daemon proxy and Docker Desktop differences.
- [Docker — Use a proxy server with Docker CLI](https://docs.docker.com/engine/cli/proxy/): client config, build args, containers, and secret risks.
- [Microsoft Learn — Invoke-WebRequest](https://learn.microsoft.com/en-us/powershell/module/microsoft.powershell.utility/invoke-webrequest): proxy behavior by PowerShell/OS and `-Proxy`.

**Conclusion:** Proper proxy configuration is not "set one variable for the whole machine"; it is **supplying the right settings to the right HTTP client, the right process, and the right network policy**, while preserving TLS verification and protecting credentials.
