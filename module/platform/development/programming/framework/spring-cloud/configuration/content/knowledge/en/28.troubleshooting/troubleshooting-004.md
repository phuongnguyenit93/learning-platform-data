# Git Clone or Fetch Failures Due to Tokens, SSH, Proxy, or Directory Permissions

## 1. Understand Exactly Where the Failure Occurs

When using Git as a backend, Spring Cloud Config Server must pull the remote repository and maintain a local working copy. This clone/fetch is performed by Config Server inside the Java process via JGit. It is not a Git operation executed by Config Client on the client's machine.

Basic flow:

```mermaid
flowchart LR
    C[Config Client] -->|GET /application/profile/label| S[Config Server]
    S --> R{Working copy exists?}
    R -->|No| CL[Clone remote Git]
    R -->|Yes| F[Fetch remote Git]
    CL --> D[Checkout label and read config files]
    F --> D
    D --> E[Return Environment response]
    G[(Git provider)] <--> CL
    G <--> F
    S --> FS[(basedir / local filesystem)]
    CL --> FS
    F --> FS
```

A clone/fetch error can originate from several layers:

- Incorrect URI or repository.
- Expired token/username, missing scopes, or lack of read permissions.
- Mismatched SSH private key, unauthorized key, or untrusted host key.
- DNS, firewall, proxy, or TLS blocking the connection.
- The account running Config Server cannot read keys/`known_hosts` or cannot write to the working directory.
- Full disk, read-only volume, missing home directory, or JGit unable to write local configuration.
- The remote is reachable, but the branch/tag/label does not exist or the local working copy has drifted.

It is important to locate the exact failing layer before rotating credentials, disabling TLS checks, or deleting the working copy.

## 2. Distinguish `clone-on-start` From Lazy Clone

By default, Config Server clones the remote repository when the first configuration request arrives. This is *lazy clone*. As a result, the Config Server process can start successfully even when the Git URI is wrong, the token has expired, or the repository is unreachable; the error only surfaces when the first client requests configuration.

You can instruct the server to clone immediately at startup:

```yaml
spring:
  cloud:
    config:
      server:
        git:
          uri: https://git.example.internal/platform/config-repo.git
          clone-on-start: true
```

`clone-on-start: true` catches URI, permission, and connectivity errors early during startup. With multiple repositories, you can enable it per repository in the `repos` configuration.

| Mode | When is the error detected? | Operational impact |
|---|---|---|
| Lazy clone (default) | On the first request needing that repository. | Server may report `UP` while config endpoints fail. |
| `clone-on-start: true` | During Config Server startup. | Deployment fails early if a required repository cannot be cloned. |

Choose the mode based on availability requirements. For essential repositories, `clone-on-start` prevents deployments from marking a server healthy before it can read configuration. For repositories used by only a subset of applications, consider lazy clone and per-repository health checks.

## 3. Verify the Repository and URI Before Checking Credentials

Inspect Config Server's runtime configuration and confirm:

- `spring.cloud.config.server.git.uri` points to the exact clone URL, not the repository's web UI URL.
- The protocol is accurate: `https://` or SSH such as `git@host:group/repo.git`.
- Organization/group, project, and repository names match.
- The repository still exists and the service account has read access.
- If using `repos` or pattern matching, the application/profile request matches the intended repository.
- If using `{application}` or `{profile}` placeholders, substituted values form a valid URI.
- If using `search-paths`, inspect the config directory path after cloning; that is a post-clone file lookup issue, not a Git authentication error.

HTTPS URI example:

```yaml
spring:
  cloud:
    config:
      server:
        git:
          uri: https://git.example.internal/platform/config-repo.git
```

SSH URI example:

```yaml
spring:
  cloud:
    config:
      server:
        git:
          uri: git@git.example.internal:platform/config-repo.git
```

Some Git providers return `404 Not Found` either when a repository does not exist **or** when the current identity does not have permission to see the repository. Do not conclude the URI is wrong solely from a 404; verify read access with the service account.

## 4. HTTPS: Check Username, Token, and Repository Read Permissions

Spring Cloud Config Server supports HTTP Basic authentication with two separate properties, `username` and `password`:

```yaml
spring:
  cloud:
    config:
      server:
        git:
          uri: https://git.example.internal/platform/config-repo.git
          username: ${CONFIG_GIT_USERNAME}
          password: ${CONFIG_GIT_TOKEN}
```

For Git providers using a Personal Access Token (PAT), deploy token, or app password, how `username`/`password` should be set depends on the provider. Many providers require an account/bot username with the PAT in the `password` field; some providers issue tokens with a dedicated username. Follow your provider's documentation rather than assuming every token follows the same rule.

Check the following:

1. The token has not expired, been revoked, or been rotated while Config Server still holds the old value.
2. The token has repository/content read permission; administrative or write permissions are unnecessary.
3. The token is scoped to the right organization/project/repository.
4. If the organization uses SSO/SAML, the token is authorized for that organization.
5. The account/bot has not been suspended and the repository has not been renamed or moved to another namespace.
6. The token value loaded into the Config Server process is genuinely the new one; check the secret reference/version without printing the token to logs.

Do not embed credentials inside the URI such as `https://user:token@host/repo.git`. URLs can appear in logs, exceptions, process arguments, or Actuator metadata. Keep the URI clean and supply credentials via a secret manager or environment injection.

### Distinguish Authentication Errors From Authorization Errors

| Symptom | Common cause | How to handle |
|---|---|---|
| `401 Unauthorized` | Username/token missing, wrong, expired, or rejected by provider. | Verify credentials and how the provider expects PATs to be passed. |
| `403 Forbidden` | Identity authenticated, but token lacks permissions or is blocked by policy. | Grant read repository permission and check SSO/organization policies. |
| `404 Not Found` | Wrong URI or provider hides repositories without access. | Verify clone URL and permissions using the exact service account. |
| `Authentication is required` | JGit did not receive valid credentials. | Check `username`/`password` binding and secret injection. |
| `not authorized`/`access denied` | Token lacks repository read permission or branch is protected by policy. | Check repo permissions and provider-side policies. |

## 5. Do Not Confuse Git CLI Credential Helpers With JGit Credentials

Spring Cloud Config Server uses JGit to access Git. JGit runs inside the JVM and does not necessarily use the Git CLI, Git Credential Manager, `credential.helper`, shell profile, or the interactive login of the user opening a terminal.

Therefore, a `git clone` command succeeding on a developer's laptop does not prove Config Server can clone. The two environments may differ in:

- OS user/service account.
- `HOME`, `.ssh` directory, `.gitconfig`, and credential store.
- Java trust store and proxy properties.
- Private key files, `known_hosts`, and file read permissions.
- Environment variables and secret versions.
- Network routes, DNS, and firewall rules.

Test under the exact identity running Config Server. Git CLI commands are only a supplementary check for URI, DNS, and basic permissions; they do not fully simulate JGit's transport or Spring Cloud Config's SSH configuration.

You can use `git ls-remote` to confirm an identity can list refs from the remote:

```bash
git ls-remote https://git.example.internal/platform/config-repo.git HEAD
git ls-remote git@git.example.internal:platform/config-repo.git HEAD
```

Only run the command matching the configured protocol and under the service identity. For HTTPS, let an approved credential helper or secure prompt supply credentials; never put a PAT into the URL. If `git ls-remote` succeeds while Config Server still fails, inspect JGit properties, the Java trust store, SSH mode, proxy settings, and the filesystem.

## 6. SSH: Private Key, Deploy Key, and `known_hosts`

With an SSH URI, JGit by default may use local SSH configuration such as `~/.ssh/known_hosts` and `/etc/ssh/ssh_config`. These files are read from the Config Server process environment, not from a logged-in developer account.

Example:

```text
git@git.example.internal:platform/config-repo.git
```

Check:

- The public key matching the private key has been added to the Git provider as a deploy key or service account key.
- The deploy key is attached to the right repository with read access.
- The private key resides on a filesystem readable by Config Server.
- The private key was not corrupted by formatting, line breaks, or encoding issues when mounted from a secret.
- The hostname in the URI matches an entry in `known_hosts`.
- The SSH host key matches the Git provider's official fingerprint.
- If the Git server uses a non-default SSH port, the `known_hosts` entry reflects the exact hostname/port.

### Configure SSH Using Filesystem Files

If using default local configuration, ensure the service account has:

```text
<service-home>/.ssh/id_ed25519
<service-home>/.ssh/known_hosts
```

On Linux, standard permissions are owner-only access on `.ssh` (`700`) and owner-only read/write on the private key (`600`). On Windows, use NTFS ACLs to restrict read access on the private key to the exact service identity. Do not copy the private key into a developer account's home directory and assume a Windows/Linux service account will pick it up.

### Configure SSH Using Spring Properties

In container or cloud environments, you can configure SSH directly via properties. Enable `ignore-local-ssh-settings` under `spring.cloud.config.server.git`:

```yaml
spring:
  cloud:
    config:
      server:
        git:
          uri: git@git.example.internal:platform/config-repo.git
          ignore-local-ssh-settings: true
          private-key: ${CONFIG_GIT_PRIVATE_KEY}
          known-hosts-file: /etc/config-server/ssh/known_hosts
          strict-host-key-checking: true
```

`private-key` must contain a valid private key. `known-hosts-file` must contain a verified host key. In property-based mode, `strict-host-key-checking` defaults to `true`; you must supply `host-key` or `known-hosts-file` to verify the server.

You can configure `host-key` together with `host-key-algorithm` directly instead of a `known_hosts` file. If `host-key` is set, the matching algorithm must also be set.

**Do not set `strict-host-key-checking: false` to fix a host key error.** Setting it to `false` disables host key verification completely; the connection may accept a spoofed server via man-in-the-middle attacks or DNS spoofing. Update `known_hosts` with a fingerprint obtained from a trusted channel instead.

`ignore-local-ssh-settings` is a top-level setting of the Git backend; do not place it inside an individual repository entry under `repos`.

## 7. Diagnose Common SSH Errors

| Message | Common cause | How to handle |
|---|---|---|
| `Permission denied (publickey)` | Private key mismatch, not loaded, or public key not authorized on repo. | Check key pair, deploy key, identity, and file path. |
| `Host key verification failed` | Missing/wrong `known_hosts` entry or host key changed. | Obtain official fingerprint, verify it, and update `known_hosts`. |
| `No authentication methods available` | JGit found no suitable SSH method/credentials. | Check private key, property/file configuration, and `preferred-authentications` if needed. |
| `invalid privatekey`/parse error | Malformed key, truncated lines, or bad encoding. | Mount the file intact or pass multiline secrets properly. |
| `Connection timed out` on SSH port | Firewall, route, DNS, or SSH port unreachable. | Check egress, DNS, port, and SSH bastion/proxy per architecture. |
| `Could not resolve hostname` | Wrong DNS or hostname unresolvable from container/host. | Check DNS resolver and hostname in URI. |

You can use OpenSSH to test connectivity from the same service identity:

```bash
ssh -T -o BatchMode=yes git@git.example.internal
```

For verbose testing in a controlled environment:

```bash
ssh -vvv -T -o BatchMode=yes git@git.example.internal
```

The command above tests OpenSSH; it does not prove JGit uses the same key/configuration. If Spring Cloud Config uses `ignore-local-ssh-settings: true`, inspect the `private-key`, `known-hosts-file`, and `host-key` properties the JVM actually receives.

## 8. Proxy: Configure for the Right Protocol and Each Repository

Config Server can reach a Git backend through an HTTP or HTTPS proxy. Proxy configuration belongs to each repository; when using composite/multiple repositories, configure the proxy for every backend that must traverse a proxy.

HTTPS proxy example:

```yaml
spring:
  cloud:
    config:
      server:
        git:
          uri: https://git.example.internal/platform/config-repo.git
          proxy:
            https:
              host: proxy.corp.internal
              port: 3128
              username: ${GIT_PROXY_USERNAME}
              password: ${GIT_PROXY_PASSWORD}
              non-proxy-hosts: localhost|127.*|*.corp.internal
```

Properties include `host`, `port`, `username`, `password`, and `nonProxyHosts`. You can configure `proxy.http` and `proxy.https` separately if the network uses different proxies for the two protocols.

Check in order:

1. Can Config Server resolve the proxy hostname?
2. Can the container/host connect to the proxy port?
3. Does the proxy require authentication? `407 Proxy Authentication Required` usually indicates missing or wrong proxy credentials.
4. Does `nonProxyHosts` accidentally include the Git host in the bypass list or vice versa?
5. Does the proxy allow HTTP CONNECT to the Git host and required HTTPS/SSH port?
6. Does the proxy perform TLS inspection and replace certificates with an internal CA?

An HTTP/HTTPS backend proxy does not automatically configure the SSH path. For SSH through a bastion or proxy command, verify the capabilities and configuration of the SSH transport in use; do not assume `proxy.https` applies to SSH.

## 9. TLS and Certificates When Cloning Over HTTPS

Errors such as `SSLHandshakeException`, `PKIX path building failed`, `unable to find valid certification path`, `certificate expired`, or hostname mismatch are usually trust/certificate issues, not token issues.

Check:

- The Git server certificate is valid and includes the full intermediate chain.
- The hostname in the URI is listed in the certificate's Subject Alternative Name.
- The JVM running Config Server trusts the required root/intermediate CA.
- If a proxy performs TLS inspection, the internal CA has been added to the right JVM trust store.
- The host/container clock is accurate; clock skew can make a certificate appear not yet valid or expired.
- Config Server is using the right trust store after a restart/rollout.

Do not use `skip-ssl-validation: true` as a production workaround for certificate errors. This property disables Git server certificate validation and leaves the connection vulnerable to spoofing. Install the proper CA into the trust store and keep validation enabled.

## 10. Check DNS, Routing, Firewalls, and Timeouts

If logs report connect timeout, connection refused, or unknown host, separate the network checks:

| Layer | Question | Error sign |
|---|---|---|
| DNS | Does the Git/proxy hostname resolve to the expected IP from runtime? | `UnknownHostException`, `Could not resolve hostname`. |
| Routing | Does the container/host have a route to the target IP? | Timeout, unreachable network. |
| Firewall/egress | Is outbound HTTPS/SSH port allowed? | Connection timeout or reset. |
| Proxy | Is a proxy required for outbound access? | Direct timeout, 407, or CONNECT rejected. |
| Server listener | Is the Git provider listening on the expected port? | Connection refused. |
| JGit timeout | Is the connection timeout too short for the network? | Timeout even though the network path eventually works. |

Config Server provides `spring.cloud.config.server.git.timeout`, in seconds, to configure how long to wait for an HTTP or SSH connection. The default value in current documentation is 5 seconds.

Example:

```yaml
spring:
  cloud:
    config:
      server:
        git:
          timeout: 15
```

Only increase the timeout after confirming routing/proxy work and there is a legitimate slow-network reason. A longer timeout will not fix wrong DNS, blocked firewalls, or bad credentials; it only makes requests fail later.

## 11. Directory Permissions: `basedir` Must Be Writable by the Service Account

With a remote Git backend, Config Server clones the repository into a local working copy. `spring.cloud.config.server.git.basedir` specifies where the clone is stored. If unconfigured, the server uses an OS temporary directory prefixed with `config-repo-`; some operating systems or containers periodically clean temporary directories, causing the working copy to disappear.

Configure a stable directory on a writable volume:

```yaml
spring:
  cloud:
    config:
      server:
        git:
          basedir: /var/lib/config-server/git-cache
```

Ensure:

- The parent directory exists and the service user can create subdirectories.
- The service user has read, write, and traverse (`x`) permissions on parent directories.
- The filesystem is not mounted read-only.
- Sufficient disk space and inodes remain available.
- No other process cleans up or modifies the working copy while Config Server is running.
- Do not use world-writable directories or share directories uncontrollably across applications.
- With multiple Config Server instances, give each instance its own working copy or use a supported shared filesystem design; never let multiple processes delete/modify the same clone without coordination.

On Linux you can check:

```bash
id configsvc
namei -l /var/lib/config-server/git-cache
df -h /var/lib/config-server
df -i /var/lib/config-server
```

Verify writability using the exact service account, not just `root`:

```bash
sudo -u configsvc test -w /var/lib/config-server
```

On Windows, inspect NTFS ACLs on the `basedir` folder and its parent folders, confirming the Windows Service identity has Modify/Create files permissions. On Kubernetes, check `runAsUser`, `runAsGroup`, `fsGroup`, volume mounts, and `readOnlyRootFilesystem`.

## 12. Home Directory and JGit Config Inside Containers

An error can still appear even when `basedir` is writable: JGit needs to write local configuration in the home/XDG config directory. Log example:

```text
Cannot save config file 'FileBasedConfig[/.config/jgit/config]'
java.io.IOException: Creating directories for /.config/jgit failed
```

The path `/.config/jgit` indicates that the process may lack a writable home directory or `XDG_CONFIG_HOME` points to an unsuitable location.

There are two fixes according to Spring Cloud Config documentation:

1. Give the service user a writable home directory in the container.
2. Set `XDG_CONFIG_HOME` to a directory where the Java process has write permission.

Dockerfile/container environment example:

```dockerfile
ENV HOME=/home/configsvc
ENV XDG_CONFIG_HOME=/home/configsvc/.config
```

Ensure the directory actually exists and its owner/group matches the runtime UID/GID. Do not just set environment variables while ignoring filesystem permissions.

## 13. Distinguish `basedir` Permissions From Local File Repository Permissions

The two URI types use the filesystem differently:

| URI | How Config Server uses it | Required permissions |
|---|---|---|
| Remote HTTPS/SSH URI | Clones/fetches into local `basedir`. | Write permission on `basedir`, home/XDG, and read permission on credentials/keys. |
| `file:/path/to/repo` | Opens the local repository directly without cloning like remote Git. | Traverse/read permission on the repository and `.git`; write permission on the remote repository is not needed for normal reads. |

With a `file:` URI, use a concrete path; do not use symlinks at the repository root or `.git` to redirect elsewhere. Current Spring Cloud Config releases validate symlinks/paths to reduce filesystem and TOCTOU risks. If symlinks worked in an older setup, newer versions may reject them; switch to the real path instead of trying to bypass validation.

## 14. Local Cache, `refresh-rate`, and Fetch Failure Scenarios

After a successful clone, Config Server retains a local working copy. If the remote Git server becomes temporarily unavailable, the server can continue returning configuration from the local copy as long as the requested branch and files still exist.

`spring.cloud.config.server.git.refresh-rate` controls fetch frequency, in seconds:

| Value | Behavior |
|---:|---|
| `0` (default) | Fetches updates on every configuration request. |
| Positive number | Fetches only after the minimum refresh interval has elapsed. |
| Negative number | Does not refresh from remote. |

When the remote becomes unavailable after a successful clone, the server keeps serving the last local revision. This helps availability but may return stale configuration. When the server restarts while the remote is still down and lazy clone has no local copy yet, configuration requests will fail.

If the local working copy gets altered unexpectedly or becomes dirty, `force-pull: true` can force the server to discard local modifications and reset the working copy to match the remote on every fetch. Enable this only when policy requires the local cache to always mirror the remote; local modifications will be discarded.

Do not delete `basedir` while Config Server is actively handling requests. If you need to rebuild a corrupted working copy:

1. Remove the instance from traffic or perform a planned stop of Config Server.
2. Confirm remote Git is working and credentials are valid.
3. Back up logs and metadata needed for investigation; do not copy secrets to unprotected locations.
4. Delete the specific failing repository's clone/cache directory following operational procedures.
5. Restart or trigger a fresh clone, then verify the returned revision/label.

## 15. Step-by-Step Diagnostic Procedure

When encountering a clone/fetch error, follow these steps to avoid changing multiple variables at once.

### Step 1: Identify the Request and Selected Repository

Record the application, profile, label, timestamp, and repository URI selected by Config Server. If using multiple repositories, check whether pattern matching selected the wrong repository.

### Step 2: Read the Root Exception in Config Server Logs

Find the deepest cause such as HTTP 401/403/404, `UnknownHostException`, `ConnectException`, `SSLHandshakeException`, SSH host key error, or `AccessDeniedException`. Do not rely solely on the HTTP 500 returned to Config Client.

### Step 3: Check Networking From Runtime

Check DNS, routing, egress, proxy, ports, and TLS from the exact host/container. Testing from a developer laptop is not enough to conclude Config Server runtime shares the same network path.

### Step 4: Check Credentials by Protocol

- HTTPS: username/token, scopes, expiration, SSO, and repository permissions.
- SSH: private key, deploy key, host key, `known_hosts`, service home, and SSH config mode.

### Step 5: Check the Filesystem

Check `basedir`, home, XDG config path, UID/GID, read/write permissions, disk space, inodes, mount flags, and key files.

### Step 6: Check Clone/Fetch State

Distinguish between never cloned, remote fetch failed, dirty local copy, label checkout failed, or branch missing. Check `refresh-rate` and `force-pull` if the server is serving from cache.

### Step 7: Fix One Cause and Retest

Replace the token, fix `known_hosts`, update proxy/CA, or fix directory permissions based on the identified cause. Use `clone-on-start` in a test environment or deployment window to confirm a fresh clone succeeds.

## 16. Quick Symptom and Resolution Table

| Symptom/log | Failure layer | Priority action |
|---|---|---|
| `Authentication is required` | HTTPS credentials | Check username/token, expiry, and secret injection. |
| HTTP `401` | Invalid token | Issue a new token and verify provider-specific auth format. |
| HTTP `403` | Insufficient permissions | Grant read-only repository permission and check SSO/policies. |
| HTTP `404` | URI or hidden permissions | Verify clone URL and access with the service account. |
| `Permission denied (publickey)` | SSH key | Check private key, deploy key, and identity. |
| `Host key verification failed` | SSH trust | Verify fingerprint and update `known_hosts` with exact host/port. |
| `PKIX path building failed` | TLS trust | Install CA/intermediate certificates into JVM trust store. |
| `No subject alternative DNS name` | Hostname mismatch | Use a hostname matching SAN or issue a proper certificate. |
| `407 Proxy Authentication Required` | Proxy auth | Configure proxy `username`/`password`. |
| `Connection timed out` | Network/proxy/firewall | Check DNS, routes, egress, and timeout. |
| `AccessDeniedException` on `basedir` | Filesystem permissions | Fix permissions for service UID/GID on parent and `basedir`. |
| `No space left on device` | Disk/inodes | Free or expand volume and check inodes. |
| `/.config/jgit/config` not writable | HOME/XDG | Provide writable HOME or set `XDG_CONFIG_HOME`. |
| Cloned successfully but property missing | Checkout/search path/config naming | Check label, branch, `search-paths`, and file names. |
| Fetch fails yet endpoint still returns 200 | Local working copy/cache | Check revision and `refresh-rate`; response may be serving stale data. |

## 17. Sample Configuration for Production HTTPS

Combined example for Git HTTPS via proxy, with a dedicated cache directory and eager cloning:

```yaml
spring:
  cloud:
    config:
      server:
        git:
          uri: https://git.example.internal/platform/config-repo.git
          username: ${CONFIG_GIT_USERNAME}
          password: ${CONFIG_GIT_TOKEN}
          basedir: /var/lib/config-server/git-cache
          clone-on-start: true
          timeout: 15
          refresh-rate: 30
          proxy:
            https:
              host: ${GIT_PROXY_HOST}
              port: ${GIT_PROXY_PORT:3128}
              username: ${GIT_PROXY_USERNAME}
              password: ${GIT_PROXY_PASSWORD}
              non-proxy-hosts: localhost|127.*
```

This is a structural example. Keep the proxy section only if the environment actually requires a proxy; tokens and passwords must come from a secret manager. Git server/proxy CAs must be trusted by the JVM. `refresh-rate: 30` means the server does not fetch the remote on every request; weigh freshness against stale behavior when the Git backend is unavailable.

## 18. Protecting Credentials and Logs During Troubleshooting

Clone/fetch errors often tempt operators to enable debug logs or print configurations. Avoid exposing credentials during diagnostics:

- Do not print `CONFIG_GIT_TOKEN`, proxy passwords, or private keys.
- Do not use URIs with embedded user/password/token in the URL.
- Do not enable HTTP wire logging in production if logs could capture Authorization headers.
- When sharing stack traces, strip URIs containing credentials and unnecessary internal details.
- Use read-only, narrowly scoped tokens dedicated to Config Server.
- Rotate tokens/private keys if you suspect they were written to logs or tickets.
- Do not disable TLS certificate validation or SSH host key verification just to make errors disappear.
- Restrict read permissions on `basedir`, `.ssh`, keystores, and runtime configuration files.

## 19. Hands-On Lab

### Step 1: Create a Test Git Repository

Create a dedicated configuration repository with `application.yml` and `orders-service.yml`. Grant read-only access to the service account used by Config Server.

**Expected outcome:** confirm the URI is right and the service account has read permissions.

### Step 2: Simulate a Bad Token

Change the test token to an expired token or one without read permissions. Enable `clone-on-start: true` in a lab environment and observe the root exception.

**Expected outcome:** distinguish authentication failures from authorization failures.

### Step 3: Switch to SSH

Generate a read-only deploy key, add the public key to the repository, and mount the private key and `known_hosts` into runtime. Enable property-based SSH config with `ignore-local-ssh-settings: true`.

**Expected outcome:** clone succeeds when the key and host key match; fails safely when the host key mismatches.

### Step 4: Simulate Proxy and TLS

Place the Git backend behind an HTTPS proxy in a lab environment. Test bad proxy credentials, then test an untrusted CA.

**Expected outcome:** distinguish proxy 407 errors from TLS trust failures and know where to fix each configuration.

### Step 5: Simulate a `basedir` Error

Set `basedir` to a directory not writable by the service account. Observe `AccessDeniedException`; grant proper permissions to the service user and retry.

**Expected outcome:** confirm permissions must belong to the exact identity running the JVM.

### Step 6: Simulate a Git Outage After Cloning

Clone successfully, then block connectivity to the remote Git server. Call Config Server and observe the local working copy continuing to serve the old revision. Restore Git and confirm fetches resume according to `refresh-rate`.

**Expected outcome:** distinguish clone failure, fetch failure, and stale data from the local cache.

## 20. Self-Check

1. Why can Config Server start up successfully even when the Git repository is unreachable?
2. How does `clone-on-start` change when errors are detected?
3. Why does a successful `git clone` on a developer machine not prove Config Server's JGit will succeed?
4. What permissions does an HTTPS token need and why should tokens not be embedded in the URI?
5. How do the roles of an SSH private key and `known_hosts` differ?
6. How does `ignore-local-ssh-settings` change the way JGit obtains SSH configuration?
7. Why should you not set `strict-host-key-checking: false`?
8. Where is an HTTP/HTTPS proxy configured and why must it be configured per repository?
9. How do you distinguish a TLS trust error from a token error?
10. How do `basedir`, `HOME`, and `XDG_CONFIG_HOME` affect clone/fetch?
11. Why can Config Server return old configuration when the remote Git server is unavailable?
12. How do `refresh-rate` and `force-pull` solve two different problems?
13. When should Config Server be stopped before rebuilding the working copy?
14. What data must never be printed to logs during troubleshooting?

Upon completing the lab, learners can classify clone/fetch failures across authentication, SSH trust, proxy, TLS, and filesystem layers; test under the exact identity running Config Server; remediate credentials or directory permissions in a controlled way; and recognize when the server is serving from an older local working copy.

## References

- [Spring Cloud Config – Git Backend](https://docs.spring.io/spring-cloud-config/reference/server/environment-repository/git-backend.html): URI, HTTP authentication, SSH key/known_hosts, timeout, `clone-on-start`, `refresh-rate`, and `force-pull`.
- [Spring Cloud Config – Accessing Backends Through a Proxy](https://docs.spring.io/spring-cloud-config/reference/server/environment-repository/accessing-backends-through-a-proxy.html): per-repository HTTP/HTTPS proxy configuration.
- [Spring Cloud Config – Version Control Backend Filesystem Use](https://docs.spring.io/spring-cloud-config/reference/server/environment-repository/version-control-backend-filesystem-use.html): `basedir`, temp directories, filesystem permissions, and local path hardening.
- [Git – git-ls-remote](https://git-scm.com/docs/git-ls-remote): verifying the ability to list refs from a remote repository.
- [OpenSSH – ssh](https://man.openbsd.org/ssh): testing SSH connectivity and client configuration.
