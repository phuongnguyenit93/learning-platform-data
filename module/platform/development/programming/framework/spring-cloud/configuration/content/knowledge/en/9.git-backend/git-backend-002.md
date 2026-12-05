# Authenticating Private Repositories with Tokens, SSH Keys, and External Secret Configuration

Spring Cloud Config Server often reads configuration from a private Git repository. To clone and fetch the repository, Config Server must authenticate with the Git provider using an identity with read permissions. This information belongs to the connection between Config Server and Git; Config Client applications do not need to know the token or SSH key used to read the repository.

There are two common ways to authenticate remote Git repositories: HTTPS with a username and access token, or SSH with a public/private key pair. Whichever you choose, credentials must be supplied to Config Server from an external secret source, such as a secret manager, deployment platform secret, or securely mounted file. Do not place tokens, passwords, or private keys in the configuration Git repository or in a committed `application.yml` file.

This lesson focuses on private repository authentication and credential lifecycle management in operational environments. It also distinguishes secrets used to access Git from secrets that end applications need to read from Config Server.

After this lesson, you will be able to:

- Choose between an HTTPS token or an SSH deploy key for Config Server.
- Configure the Git URI and credentials using Spring Cloud Config Server properties.
- Load secrets from environment variables or a secret store without committing sensitive values.
- Keep SSH authentication secure with host key verification.
- Design least-privilege read access, rotate tokens/keys, and diagnose authentication errors.

## 1. Who needs to authenticate with Git?

In the Spring Cloud Config architecture, there are two separate connections:

1. **Config Server → Git provider:** Config Server clones or fetches the private repository to retrieve configuration files. This is where a Git token or SSH private key is needed.
2. **Config Client → Config Server:** a Spring Boot application calls the Config Server API to receive configuration. If Config Server is protected, the client needs an authentication mechanism with Config Server, such as HTTP Basic or OAuth2 depending on the deployment design.

Git credentials are not forwarded to Config Clients. A client only needs permission to read the configuration API it is authorized to access. Do not place Git tokens inside configuration files that Config Server distributes to applications.

~~~mermaid
flowchart LR
    G["Git provider / private repository"] <-->|"HTTPS token or SSH key"| S["Spring Cloud Config Server"]
    S -->|"Environment API over TLS with separate auth"| C["Spring Boot Config Client"]
    V["Secret manager / platform secret"] -->|"Supply runtime credentials"| S
~~~

For example, a repository has the URI:

~~~text
https://git.example.com/platform/config-repo.git
~~~

Config Server needs a token to read the repository. An application such as `order-service` only calls Config Server by application/profile/label; it does not need to know what the Git token is.

## 2. Preparing least-privilege access

Create a dedicated identity for Config Server, such as a service account or bot account specialized for reading configuration. Do not use a developer's personal token as a long-lived production credential.

That identity only needs repository read access. Specific permission names depend on the Git provider, but the principles are:

- Grant only the read permissions required for the repository content.
- Scope the token to the exact repository or relevant repository group if the provider supports it.
- Set an expiration time and a rotation schedule.
- Do not grant push, branch creation, member management, or repository admin permissions if Config Server only clones/fetches.
- Use separate credentials for development, staging, and production when environments have distinct permission boundaries.

If the provider supports read-only deploy tokens or deploy keys, this is usually a suitable choice for a service that only needs to retrieve configuration. Check the provider's policy to ensure actual permissions match the read-only goal.

## 3. HTTPS with username and access token

For HTTPS, Spring Cloud Config Server supports HTTP Basic authentication to a Git repository using two separate properties: `username` and `password`. In environments using a personal access token or deploy token, the token is typically passed in the `password` field; `username` must follow the Git provider's requirements.

Configuration example:

~~~yaml
spring:
  cloud:
    config:
      server:
        git:
          uri: https://git.example.com/platform/config-repo.git
          username: ${CONFIG_GIT_USERNAME}
          password: ${CONFIG_GIT_TOKEN}
          clone-on-start: true
~~~

The values `CONFIG_GIT_USERNAME` and `CONFIG_GIT_TOKEN` are supplied at runtime from a secret store or deployment environment. Only reference variable names are stored in the application repository, not actual token values.

Do not embed tokens directly into the URI such as:

~~~text
https://username:token@git.example.com/platform/config-repo.git
~~~

Credentials in URLs easily leak into logs, exceptions, command histories, monitoring dashboards, or diagnostic outputs. Spring Cloud Config documentation recommends declaring `username` and `password` as separate properties rather than placing them in the URI.

With Git providers using tokens, verify the username format according to the token type. Some providers require the service account's username; some deploy token types use a provider-issued username. Do not assume all providers accept the same username.

### Configuring via environment variables

Spring Boot supports relaxed binding from environment variables. The corresponding Git properties can be supplied using variable names:

~~~text
SPRING_CLOUD_CONFIG_SERVER_GIT_URI
SPRING_CLOUD_CONFIG_SERVER_GIT_USERNAME
SPRING_CLOUD_CONFIG_SERVER_GIT_PASSWORD
~~~

For example, the deployment platform injects `CONFIG_GIT_TOKEN` into `SPRING_CLOUD_CONFIG_SERVER_GIT_PASSWORD` before starting Config Server. Ensure the variable is provided in the process environment, restrict read access to deployment configurations, and avoid printing environment variables to logs.

### Configuring via secret files

Another option is mounting secrets as files and using Spring Boot Config Data import of type `configtree`. Example:

~~~yaml
spring:
  config:
    import: "configtree:/run/secrets/"
  cloud:
    config:
      server:
        git:
          uri: https://git.example.com/platform/config-repo.git
          username: config-reader
          clone-on-start: true
~~~

The `/run/secrets` directory can contain a file whose name matches the property key:

~~~text
/run/secrets/
  spring.cloud.config.server.git.password
~~~

The file content is the token. Config tree maps the file content to the corresponding property for Spring Cloud Config Server to use. This approach is helpful when the container platform or secret manager already supports mounting secrets as files. File permissions must be restricted to the user running Config Server; do not bake secret files into the image and do not commit them to the repository.

For mandatory secrets in production, avoid using the `optional:` prefix for `configtree` import if a missing secret should cause the application to fail startup.

## 4. SSH with deploy keys

SSH uses a key pair:

- **Public key:** registered at the Git provider as a deploy key or service account key, with read-only permissions if only clone/fetch is needed.
- **Private key:** placed only on Config Server or the secret store supplying credentials to Config Server. Do not commit the private key, send it to Config Clients, or share it among users.

The Git URI uses SSH format, for example:

~~~text
git@git.example.com:platform/config-repo.git
~~~

Spring Cloud Config uses JGit to access the repository. By default, JGit can read SSH configuration on the server's filesystem, such as `~/.ssh/known_hosts` and system SSH config. This works on stably managed servers. In containers or cloud environments, the filesystem is often managed differently; in those cases, SSH can be configured using Spring Cloud Config properties.

Example property-based SSH configuration:

~~~yaml
spring:
  cloud:
    config:
      server:
        git:
          uri: git@git.example.com:platform/config-repo.git
          ignore-local-ssh-settings: true
          private-key: ${CONFIG_GIT_PRIVATE_KEY}
          host-key: ${CONFIG_GIT_HOST_KEY}
          host-key-algorithm: ssh-ed25519
          strict-host-key-checking: true
          clone-on-start: true
~~~

In this example:

- `ignore-local-ssh-settings` enables configuring SSH through properties instead of reading local SSH configuration.
- `private-key` contains valid private key content.
- `host-key` and `host-key-algorithm` specify the Git server's host key to verify server identity.
- `strict-host-key-checking` keeps host key verification enabled.
- `clone-on-start` instructs Config Server to clone the repository at startup to detect invalid URIs or credentials early.

When `ignore-local-ssh-settings=true` and `strict-host-key-checking=true`, Config Server must have `host-key` or `known-hosts-file` to verify the Git server's host key. Without verification information, Config Server cannot securely authenticate the host key and may refuse to start. Do not set `strict-host-key-checking=false` just to make the connection work; that option accepts any host key and opens the risk of a man-in-the-middle server impersonating the Git server.

If using `known-hosts-file`, the `known_hosts` file must contain the host key matching the hostname in the Git URI. Verify the Git server's fingerprint through a trusted channel before adding the host key to the file. Do not blindly grab an unverified key from a suspect connection.

### Private key format

JGit and the Spring Cloud Config version in use may have specific requirements for private key format. Current documentation notes cases where RSA keys must be in a PEM format supported by JGit; a private key starting with `OPENSSH PRIVATE KEY` may not be accepted by the corresponding library version. When encountering an invalid private key error, check the key type, format, and JGit/Spring Cloud Config version before changing configuration.

Do not put private key contents into documentation, tickets, or logs. If the private key has a passphrase, check the supported property in your Spring Cloud Config version and supply the passphrase from a secret store following the same principles.

## 5. Loading SSH keys from external secrets

Private keys are typically multi-line content. Passing them directly through environment variables can strip newlines or cause improper escaping by the deployment system. If the platform supports mounting secret files, prefer file mounting or `configtree`.

Example:

~~~yaml
spring:
  config:
    import: "configtree:/run/secrets/"
  cloud:
    config:
      server:
        git:
          uri: git@git.example.com:platform/config-repo.git
          ignore-local-ssh-settings: true
          host-key-algorithm: ssh-ed25519
          strict-host-key-checking: true
          clone-on-start: true
~~~

The secret directory can contain:

~~~text
/run/secrets/
  spring.cloud.config.server.git.private-key
  spring.cloud.config.server.git.host-key
~~~

If using `host-key` instead of `known-hosts-file`, supply the exact host key and matching algorithm. If using `known-hosts-file`, configure the path to that file and ensure it contains verified host keys. The private key must have restricted file permissions, readable only by the user running Config Server.

Alternatively, the secret management platform injects the private key content into `CONFIG_GIT_PRIVATE_KEY` and the host key into `CONFIG_GIT_HOST_KEY`. When using this approach, preserve all newlines in the key; test startup using the exact actual packaging and deployment method.

## 6. Do not confuse Git credentials with application secrets

There are distinct types of secrets in the system:

| Secret type | Who uses it? | Where it is managed |
|---|---|---|
| Git token or SSH private key | Config Server to clone/fetch the repository | Config Server secret store |
| Database password, business API token | Config Client application | Secret manager or appropriate encryption/distribution mechanism for the application |
| Credential to call Config Server | Config Client | Client secret store or workload identity |
| Git server host key | Config Server to verify the SSH server | Trusted SSH configuration of Config Server |

Spring Cloud Config can encrypt application configuration values, such as ciphertext values prefixed with `{cipher}`, so the repository stores encrypted data instead of plaintext secrets. This mechanism serves secrets distributed to applications, such as database passwords. It does not replace protecting the Git token or private key that Config Server needs to read the repository.

Config Server's encryption/decryption key also needs separate management. Do not store the decryption key alongside ciphertext in the same Git repository. If using a secret manager, restrict who can read it, encrypt at rest and in transit, and audit access events.

## 7. Rotating tokens and SSH keys

Credentials that expire or may be exposed require a clear replacement procedure. Do not wait until a token expires to discover that Config Server can no longer read the repository.

A safe rotation procedure:

1. Create a new credential for the appropriate service account, deploy token, or deploy key; grant minimum read permissions.
2. Put the new credential into the secret store as a new version, keeping the old credential during a controlled transition window.
3. Update the secret used by Config Server and deploy/restart the instances that need to pick up the new value. Environment variables and secret files already injected into a process do not necessarily change automatically when the secret store updates.
4. Verify each Config Server instance can clone or fetch the repository using the new credential. If there are multiple replicas, confirm all received the right secret version.
5. Once instances are operating stably, revoke the old token or remove the old deploy key at the Git provider.
6. Record the change timestamp, owner, permission scope, and expiration of the new credential.

If a token or private key is compromised, revoke the exposed credential immediately, inspect logs/audits to determine impact scope, generate a replacement credential, and verify Config Server reconnects. Do not merely delete the secret from the current file or Git commit; Git history, build logs, artifacts, and deployment logs may still contain the old value.

With SSH deploy keys, you can generate a new key pair and register the new public key before replacing the private key in the secret store. After verifying connectivity with the new key, delete the old public key from the Git provider. Do not share one common private key across multiple unrelated systems.

## 8. Verifying connectivity and handling errors

You can enable `clone-on-start` during deployment so Config Server attempts to clone the repository immediately at startup. If the URI, token, or SSH key is wrong, errors surface early rather than waiting until the first config request. In high-availability environments, combine Git backend health checks with monitoring of the most recent fetch.

| Symptom | Possible cause | How to check |
|---|---|---|
| HTTPS returns 401 | Wrong or expired username or token, or wrong token type | Confirm username per provider, secret version, and expiration |
| HTTPS returns 403 | Valid identity but missing repository read permission | Check repository scope, deploy token permissions, and policy |
| SSH reports publickey denied | Public key not registered, private key mismatch, or wrong SSH user | Match URI, deploy key, and public key fingerprint |
| SSH reports private key invalid | Wrong key format or content lost newlines | Check format supported by JGit and how secret is mounted |
| SSH host key verification failed | Host key changed or wrong `known_hosts`/`hostKey` | Verify fingerprint via a trusted channel and update host key |
| Connection timeout or DNS failure | Network, DNS, firewall, proxy, or route misconfiguration | Check network path directly from Config Server to the Git provider |
| Config Server starts but first request fails | Repository is cloned lazily on the first request | Enable `clone-on-start` to detect errors early |
| One replica reads, another fails | Secret or network permissions differ between instances | Compare secret versions, network policies, and per-instance logs |

Do not enable debug logging that exposes HTTP Authorization headers, tokens, private keys, or the full environment for diagnostics. When sharing logs, mask sensitive values beforehand. You may log the credential-stripped URI, error codes, repository name, fetch timestamp, and service account identity at a level that does not reveal secrets.

## 9. Production configuration checklist

Before moving Config Server connected to a private repository into production, confirm:

- The Git URI uses HTTPS or SSH pointing to the right endpoint; the URI does not contain a username/token.
- Credentials belong to a dedicated service account or deploy identity with only required read permissions.
- Tokens have expiration dates and a rotation schedule; SSH private keys are stored in a secret store.
- SSH host key verification is enabled; the host key or `known_hosts` has been verified.
- The Git server's TLS certificate is validated; SSL validation is not disabled to bypass certificate errors.
- Secrets are injected at runtime, not baked into Git, container images, or build artifacts.
- Config Server has permission to read Git secrets, while Config Clients cannot read Git credentials.
- `clone-on-start` or suitable health checks detect repository errors early.
- Config Server instances use the same secret revision and consistent network permissions.
- Procedures for rotation, revocation, and handling compromised credentials have been tested.

## 10. Self-check

1. Why should a Git token be supplied to Config Server without being sent to Config Clients?
2. When using HTTPS, why should `username` and `password` be declared separately rather than embedding the token in the Git URI?
3. How does a read-only deploy key differ from a developer's personal SSH key in purpose and ownership?
4. When `ignore-local-ssh-settings` and `strict-host-key-checking` are enabled, what does Config Server need `hostKey` or `knownHostsFile` for?
5. Why should you not disable strict host key checking to resolve SSH connection errors?
6. If you update a token in the secret manager, why do you need to check and redeploy/restart Config Server instances?
7. What type of secrets does `{cipher}` in the configuration repository protect, and why does it not replace Git credentials?
8. When Config Server receives a 403 error from the Git provider, which permissions should be checked before creating a new token?

Try implementing this in a development environment with a private repository containing only mock configuration. Create a read-only service identity, configure Config Server sequentially with an HTTPS token and an SSH deploy key, and enable `clone-on-start` to confirm each authentication method works. Then rotate the secret with a new version, redeploy Config Server, verify fetching succeeds, and revoke the old credential. Never use real tokens or private keys in practice exercises or learning repositories.

## References

- [Spring Cloud Config — Git Backend: Authentication and SSH configuration](https://docs.spring.io/spring-cloud-config/reference/server/environment-repository/git-backend.html)
- [Spring Cloud Config — Server](https://docs.spring.io/spring-cloud-config/reference/server.html)
- [Spring Boot — Externalized Configuration and Configuration Trees](https://docs.spring.io/spring-boot/reference/features/external-config.html)

