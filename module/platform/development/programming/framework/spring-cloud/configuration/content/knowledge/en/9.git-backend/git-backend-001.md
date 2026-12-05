# Connecting Local, HTTPS, and SSH Git Repositories

## 1. Git backend in Spring Cloud Config

Spring Cloud Config Server needs a storage source to read the configuration files requested by Config Clients. Git is a popular choice because it tracks change history, supports branches/tags/commits, and integrates well with pull request, review, automated check, and rollback workflows.

In Config Server, the `spring.cloud.config.server.git.uri` property specifies the repository that the server will read. How the URI is written depends on where the repository resides and the access protocol:

- `file://` uses a repository located on a filesystem accessible to the Config Server process.
- `https://` uses a remote repository over HTTPS, typically authenticated with a username and a token/password issued by the Git server.
- `ssh://` uses a remote repository over SSH, typically authenticated with a private key.

Config Server uses JGit to interact with Git. Therefore, access permissions must be granted to the OS account or container running Config Server, and authentication configuration must be provided to that process. The fact that a developer can clone the repository on a personal machine does not prove that Config Server also has read access.

## 2. Connecting a local repository with a file URI

A local repository is suitable for learning, testing, or an environment where the repository is already mounted onto the host running Config Server. The URI must point to a valid Git repository on the exact filesystem that the server process sees.

Example on Linux:

```yaml
spring:
  cloud:
    config:
      server:
        git:
          uri: file:///opt/config-repo
          default-label: main
          clone-on-start: true
```

For example, a path on Windows can be represented as a URI such as `file:///C:/config-repo`; you should verify how the runtime and JGit interpret paths on the deployed operating system. For Linux containers, the path must be the path inside the container, not the path on the host machine if it has not been mounted into the container.

Points to check:

- The path is absolute and follows valid `file:///...` URI syntax.
- The directory has been initialized as a Git repository and contains the commit/branch requested by the client.
- The account running Config Server has read permission for the repository and any required parent directories.
- If the repository is mounted from a volume, the volume is mounted before Config Server starts.
- `default-label` or the label sent by the client exists in that repository.

For example, a test repository can be created and committed using the Git CLI:

```bash
mkdir -p /opt/config-repo
cd /opt/config-repo
git init -b main
cat > application.yml <<'EOF'
platform:
  connect-timeout: 3s
EOF
git add application.yml
git commit -m "Add initial shared configuration"
```

The commands above only illustrate creating a repository. In a real environment, you need to configure the Git identity for the account performing commits and follow your organization's source code management process.

### Local repository vs. clone cache directory

Do not confuse `uri: file:///...` with the `basedir` property:

| Property | Meaning |
|---|---|
| `spring.cloud.config.server.git.uri` | Address of the source repository that Config Server reads. With `file://`, it is a repository on the filesystem; with HTTPS/SSH, it is a remote repository. |
| `spring.cloud.config.server.git.basedir` | Local directory where Config Server stores the clone/cache copy of the remote repository. |

Example `basedir` configuration for a remote repository:

```yaml
spring:
  cloud:
    config:
      server:
        git:
          uri: ${CONFIG_REPO_URI}
          basedir: ${CONFIG_GIT_BASEDIR:/var/cache/config-server}
```

The `basedir` directory must exist or be creatable and must allow the Config Server account to write to it. With multiple repositories, the server can create corresponding clone subdirectories. `basedir` is not a path sent by the client and does not replace the source repository URI.

A local backend is convenient during development, but has operational limitations: the repository is only available on the machine/volume accessible to Config Server. If running multiple instances, each instance may see a different filesystem or repository copy. To share data across instances, you must design a shared volume or explicit Git synchronization; a local directory on one container is not automatically shared with other containers.

## 3. Connecting a remote repository via HTTPS

HTTPS is typically suitable when the Git server provides an HTTPS URL and a token or deploy credential mechanism. Example:

```yaml
spring:
  cloud:
    config:
      server:
        git:
          uri: https://git.example.com/platform/config-repo.git
          username: ${CONFIG_GIT_USERNAME}
          password: ${CONFIG_GIT_TOKEN}
          default-label: main
          clone-on-start: true
          basedir: ${CONFIG_GIT_BASEDIR:/var/cache/config-server}
```

In this configuration:

- `uri` is the HTTPS URL of the repository.
- `username` is the username or deploy identity name required by the Git provider.
- `password` holds the token, deploy token, or corresponding credential; many Git providers do not accept regular account passwords for Git operations over HTTPS.
- `basedir` is where the local clone of the remote repository is stored.

For public repositories, `username` and `password` may not be required. For private repositories, use a token with minimum scope, preferring read-only. Do not use a personal token with administrative privileges if Config Server only needs to clone configuration.

Credentials should be supplied from a secret manager, container platform secret, or managed environment variables. Do not hardcode tokens directly into `application.yml`, a Dockerfile, a committed compose file, or the configuration Git repository served by Config Server itself.

### TLS and HTTPS certificates

If the Git server uses a certificate issued by an internal CA, the JVM running Config Server must trust that CA. Configure the truststore or trust material according to the policy of the deployed Java platform. Do not disable certificate verification to work around TLS errors; doing so removes server verification and can allow tokens to be sent to a spoofed endpoint.

When HTTPS fails, distinguish between DNS/connectivity errors, TLS/certificate errors, authentication errors, and repository authorization errors. These errors have different causes and remedies.

## 4. Connecting a remote repository via SSH

SSH is commonly used when an organization manages repositories using deploy keys or SSH keys. The URI takes the `ssh://` form and specifies the user, host, port (if non-default), and repository path.

Configuration example:

```yaml
spring:
  cloud:
    config:
      server:
        git:
          uri: ssh://git@git.example.com:22/platform/config-repo.git
          default-label: main
          clone-on-start: true
          private-key: ${CONFIG_GIT_PRIVATE_KEY}
          passphrase: ${CONFIG_GIT_KEY_PASSPHRASE:}
          strict-host-key-checking: true
          known-hosts-file: ${CONFIG_GIT_KNOWN_HOSTS_FILE}
```

`private-key` is the private key content used by JGit for authentication; it is not automatically a file path to a key file. Check how secrets are bound and which key formats are supported by the Spring Cloud Config/JGit version in use. If using the environment's default SSH mechanism, ensure the key, SSH config, and `known_hosts` file belong to the exact OS account running the server.

`passphrase` is required if the private key is protected by a passphrase. Store both the key and passphrase in a secret manager, restrict read permissions, and do not log them.

### Host key verification

SSH needs to verify the Git server that the client is connecting to. `known_hosts` stores verified host keys. When strict host key checking is enabled, JGit must have valid host key information to match against. Obtain the fingerprint from a trusted channel of your organization or Git provider and verify it before adding it to `known_hosts`.

Do not disable host key checking just to bypass connection errors in production. If a host key changes legitimately because the Git server was migrated or rotated keys, verify the new fingerprint through a trusted channel and update `known_hosts` following procedure. If a host key changes unexpectedly, treat it as a signal that requires investigation.

Detailed SSH properties such as `strict-host-key-checking`, `known-hosts-file`, `host-key`, `host-key-algorithm`, `private-key`, and `ignore-local-ssh-settings` may differ in support or behavior across release trains. Consult the documentation for the exact deployed version before applying advanced settings.

## 5. Choosing HTTPS or SSH?

| Criterion | HTTPS | SSH |
|---|---|---|
| Common authentication | Username + token/deploy credential | Private key and optionally passphrase |
| Secret management | Token stored in secret manager | Private key, passphrase, and `known_hosts` |
| Server verification | TLS certificate validation | SSH host key verification |
| Best suited when | Git provider issues tokens over HTTPS, infrastructure already manages CAs | Organization standardizes on deploy keys or SSH keys |
| Key considerations | Token scope, expiry, TLS trust | Key format, file permissions, host key, and known_hosts |

Neither protocol is secure merely by being chosen. Security depends on credential provisioning, server verification, repository authorization, secret rotation, and access monitoring. Choose the protocol that fits your organization's existing operational standards.

## 6. Complete Git backend configuration for a deployment environment

A server configuration can source sensitive values from the environment:

```yaml
server:
  port: 8888

spring:
  application:
    name: config-server
  cloud:
    config:
      server:
        git:
          uri: ${CONFIG_REPO_URI}
          default-label: ${CONFIG_GIT_DEFAULT_LABEL:main}
          basedir: ${CONFIG_GIT_BASEDIR:/var/cache/config-server}
          clone-on-start: true
          search-paths:
            - '{application}'
            - common
```

Variables such as `CONFIG_REPO_URI`, `CONFIG_GIT_DEFAULT_LABEL`, and `CONFIG_GIT_BASEDIR` are supplied at deployment time. For HTTPS, add username/token. For SSH, add the private key, passphrase if needed, and host key verification configuration. Avoid configuring multiple credential types simultaneously when unused; keeping configuration minimal reduces confusion.

`clone-on-start: true` makes Config Server attempt to access the repository at startup. This helps detect invalid URIs, missing read permissions, or incorrect default branches early. In production environments, consider the impact when Git is temporarily unavailable: the server may fail to start if the backend is a hard requirement. Retry policies, timeouts, readiness, and recovery procedures should be designed alongside the deployment strategy.

## 7. Principles for protecting credentials and repositories

Configuration Git repositories often contain internal information. Repository read access is also sensitive because clients can receive the values returned by Config Server.

Apply the following principles:

- Create a dedicated service account or deploy key for Config Server, granting only the necessary repository read permissions.
- Use tokens with minimum scope and an appropriate expiration; establish a renewal/rotation process before expiration.
- Store tokens, private keys, and passphrases in a secret manager or platform secret store.
- Never commit credentials into Git repositories, sample configuration files, logs, pipeline output, or container images.
- Restrict read permissions on the local directory/volume if using `file://`; the server account needs only minimal permissions.
- Enable TLS certificate validation for HTTPS and SSH host key verification for SSH.
- Monitor authentication failures, host key changes, repository access, and credential issuance/revocation activity.
- When a credential is exposed, revoke or rotate it at the Git provider, update the server secret, and re-verify access.

Do not share the same administrative token between Config Server and developers. Separating credentials per environment (dev/staging/prod) narrows the scope of revocation and incident investigation.

## 8. Verifying connectivity after configuration

Verify layer by layer rather than just looking at whether the application started:

1. **URI**: confirm the scheme is `file://`, `https://`, or `ssh://` matching the chosen access method.
2. **Filesystem/network**: the server can see the local path or reach the Git provider's hostname/port.
3. **Authentication**: the token or key is valid and has not expired.
4. **Authorization**: the service account has read access to the right repository.
5. **Host verification**: the TLS certificate or SSH host key is verified successfully.
6. **Git reference**: the selected branch/tag/commit exists in the repository.
7. **Config lookup**: application, profile, and label return the expected property sources.

Example verification endpoint call:

```text
GET http://localhost:8888/order-service/dev/main
```

The `Environment` response indicates whether Config Server found configuration files for the application/profile/label. If the Git connection succeeds but the response is missing properties, check filenames and `search-paths`; do not keep changing credentials when the actual issue lies in the repository structure.

When checking a remote repository, you can use the Git CLI under the exact deployment account to verify DNS, network, and access permissions. However, the Git CLI and JGit may use different credential/SSH configurations; a successful CLI check does not completely prove Config Server is configured properly. Confirm further with Config Server logs and actual endpoint responses.

## 9. Common errors and troubleshooting

| Symptom | Common cause | Resolution |
|---|---|---|
| `file://` cannot open repository | Wrong URI, relative path, unmounted volume, or server account lacks permission. | Use an absolute URI, check the filesystem inside the right container/host, and verify read permissions. |
| HTTPS returns 401 | Wrong or expired token, username does not match provider requirements, or credential not passed to process. | Verify token, scope, expiry, and secret injection mechanism. |
| HTTPS returns 403 | Identity authenticated but lacks permission to read the repository or branch. | Grant read-only permission to the right repository. |
| SSL handshake error | JVM does not trust the CA, certificate expired, or hostname mismatch. | Update truststore/certificate and verify hostname. |
| SSH reports `Permission denied (publickey)` | Private key does not match deploy key, key format unsupported, or service account cannot read key. | Check key, passphrase, secret permissions, and Git identity. |
| SSH reports host key verification failed | Host key not in `known_hosts` or fingerprint changed. | Verify fingerprint via a trusted channel and update known_hosts. |
| Server cannot find label | Branch/tag/commit does not exist or default label is wrong. | Check Git refs in the right repository and verify label configuration. |
| Clone succeeds but endpoint lacks config | Wrong filename, mismatched profile/application, or wrong `search-paths`. | Call the endpoint with application/profile/label and inspect property sources. |
| Error on server startup | `clone-on-start` detected invalid URI, auth, host verification, or branch. | Read the root cause in logs and verify each connection layer. |

Never include tokens, private keys, passphrases, or full URLs containing credentials in logs when sharing errors. Redact sensitive data before sending logs to support teams.

## 10. Hands-on exercise

### Step 1: Use a local repository

Create a local Git repository with a `main` branch and an `application.yml` file. Configure Config Server with a `file:///...` URI, start the server, and call an endpoint for an application/profile.

**Expected outcome:** distinguish the local repository path from the clone cache directory and verify the server's filesystem permissions.

### Step 2: Switch to HTTPS

Create a private repository on a Git provider, issue a read-only token, and pass the username/token into the deployment environment. Configure the HTTPS URI, restart the server, and test the endpoint.

**Expected outcome:** verify the token is provisioned properly, TLS is validated, and Config Server can read the private repository.

### Step 3: Switch to SSH

Create a read-only deploy key, register the public key on the Git provider, supply the private key via a secret store, and configure `known_hosts` after verifying the fingerprint. Use an `ssh://` URI and test the endpoint.

**Expected outcome:** confirm private key, passphrase (if any), and host key verification work.

### Step 4: Test intentional failures

Try using a nonexistent label, an invalid token in a test environment, or restricted filesystem permissions. Read logs to distinguish URI, authentication, authorization, host verification, and file-lookup errors.

**Expected outcome:** identify the exact failing layer and the corresponding fix.

### Step 5: Standardize deployment

Move credentials out of configuration files, restrict service account permissions, set a writable `basedir`, enable `clone-on-start` where appropriate, and record the tested label/revision.

**Expected outcome:** achieve a repeatable, auditable Git backend configuration.

## 11. Self-check

1. How does `spring.cloud.config.server.git.uri` differ from `basedir`?
2. When should a local repository via `file://` be used?
3. Why must a local repository in a container be mounted into the filesystem seen by Config Server?
4. When using HTTPS, what do `username` and `password` typically contain for a private repository?
5. Is `private-key` in SSH configuration the key content or a file path?
6. What does `known_hosts` protect against and why must you verify the fingerprint before adding a host key?
7. Why does successful Git CLI access not prove JGit in Config Server is configured properly?
8. Which layers should be checked when Config Server cannot read a repository?

Upon completing this exercise, learners can configure Config Server to read local, HTTPS, or SSH Git repositories; manage credentials securely; distinguish source repositories from clone caches; and diagnose issues at the right connection layer.
