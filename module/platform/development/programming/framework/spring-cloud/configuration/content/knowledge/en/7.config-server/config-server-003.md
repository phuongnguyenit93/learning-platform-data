# Connecting a Git Repository with `spring.cloud.config.server.git.uri`

Spring Cloud Config Server can retrieve configuration from several backends. Git is a popular choice because each configuration change is stored as a commit that can be reviewed, diffed, tagged, and rolled back. To use the Git backend, Config Server needs to know the repository address, default branch or label, authentication method, and local clone location.

The central property is `spring.cloud.config.server.git.uri`. Its value points to the repository that Config Server clones and reads. Once connected, the server serves property sources by application name, profile, and label via an HTTP API.

## Learning Objectives

After this lesson, you will be able to:

- Declare `spring.cloud.config.server.git.uri` in the Config Server configuration.
- Prepare a Git repository and organize configuration files by application/profile.
- Choose a default branch using `default-label` and understand the relationship between labels and the API.
- Configure `search-paths` and the local clone directory.
- Connect to public or private repositories over HTTPS/SSH using secure credentials.
- Verify that Config Server has cloned and read the right configuration from Git.
- Recognize common errors when connecting to a repository.

## Prerequisites

Before configuring the Git backend, prepare:

- A Spring Boot application with the `spring-cloud-config-server` dependency.
- A startup class annotated with `@EnableConfigServer`.
- A Git repository containing YAML or properties files.
- A repository address accessible from the machine or container running Config Server.
- Appropriate credentials if the repository is private.

Example startup class:

```java
@SpringBootApplication
@EnableConfigServer
public class ConfigServerApplication {
    public static void main(String[] args) {
        SpringApplication.run(ConfigServerApplication.class, args);
    }
}
```

The dependency and annotation have distinct roles: the dependency provides the Config Server implementation, while `@EnableConfigServer` enables server functionality in the application.

## Declaring `spring.cloud.config.server.git.uri`

In the Config Server's `application.yml`, set the repository URI under `spring.cloud.config.server.git`:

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
          uri: https://github.com/acme/platform-config.git
          default-label: main
          clone-on-start: true
```

In this example:

- `uri` is the Git repository address. You can use HTTPS or SSH depending on your access policy.
- `default-label` specifies the default branch, tag, or label when a client does not pass a label. The example uses the `main` branch; set this to the actual branch name in your repository.
- `clone-on-start: true` instructs the server to clone the repository at startup. This allows an invalid URI or permission error to be detected early during deployment.

If you omit `clone-on-start` or set it to `false`, cloning may occur on the first configuration request. This can help the server start when the Git backend is not yet ready, but connection errors will appear later when clients query it. In environments where deployment configuration errors should surface early, enabling `clone-on-start` is generally easier to operate.

`uri` must be a repository address reachable by the Config Server process. An address working on a developer machine does not automatically mean a container or production server can reach it. Verify DNS, network routes, proxies, firewalls, and TLS certificates from the exact environment running the server.

## Preparing the Configuration Repository

Config Server reads configuration files named by application and profile. A simple repository might have the structure:

```text
platform-config/
├── application.yml
├── application-prod.yml
├── order-service.yml
├── order-service-dev.yml
├── order-service-prod.yml
├── inventory-service.yml
└── inventory-service-prod.yml
```

Meaning of the files:

- `application.yml`: shared properties that can apply to multiple applications.
- `application-prod.yml`: shared properties for the `prod` profile.
- `order-service.yml`: default properties specific to the `order-service` application.
- `order-service-dev.yml`: properties for `order-service` when using the `dev` profile.
- `order-service-prod.yml`: properties for `order-service` when using the `prod` profile.
- `inventory-service*.yml`: corresponding configuration for the inventory application.

Example `order-service-prod.yml`:

```yaml
server:
  port: 8081

spring:
  datasource:
    url: jdbc:postgresql://db-prod.internal:5432/orders

orders:
  reservation-timeout: 15s
  max-items-per-order: 50
```

Put only appropriate configuration values into Git. Passwords, tokens, and private keys should come from a secret manager or a protected runtime source. Configuration files may contain placeholders or reference names to secrets, depending on how the system integrates them.

## Branches, Tags, and Labels

Config Server uses labels to select a revision in the Git repository. A label is typically a branch name, tag, or commit. If the client does not send a label, the server uses the configured `default-label`; therefore, declare the default branch explicitly rather than relying on assumptions about branch names.

For example, suppose a repository has the branches:

```text
main
release/2026.11
feature/new-pricing
```

Clients can request configuration for the `main` or `release/2026.11` label, depending on the version and how labels are encoded in URLs. With the standard API, the path has the form:

```text
/{application}/{profile}/{label}
```

Example:

```text
GET http://localhost:8888/order-service/prod/main
```

This request means fetching configuration for the `order-service` application, `prod` profile, from the `main` label. If reproducible configuration is required, you can use a release tag or specific commit rather than a branch that continues to change. When using a label containing `/`, follow Spring Cloud Config's and any upstream proxy's label encoding rules; some URL configurations use a special representation for forward slashes.

## Organizing Directories with `search-paths`

By default, Config Server looks for files at the repository root. When a repository grows large, you can organize configuration into directories and declare `search-paths`:

```yaml
spring:
  cloud:
    config:
      server:
        git:
          uri: https://github.com/acme/platform-config.git
          default-label: main
          search-paths:
            - shared
            - '{application}'
```

The repository can then be structured as follows:

```text
platform-config/
├── shared/
│   ├── application.yml
│   └── application-prod.yml
├── order-service/
│   ├── order-service.yml
│   └── order-service-prod.yml
└── inventory-service/
    ├── inventory-service.yml
    └── inventory-service-prod.yml
```

`shared` contains shared configuration; `{application}` is replaced by the application name in the request. Paths in `search-paths` are relative paths inside the cloned repository. Placeholders like `{profile}` or `{label}` can be used in directory patterns when a repository structure requires deeper separation. Check the API output after changing search paths to ensure the server actually reads the expected files.

If subdirectories are not needed, keeping files at the root makes configuration simpler. Do not add `search-paths` arbitrarily, because directory structure and file names together determine which property sources are returned.

## Storing the Local Clone

Config Server clones the remote repository into a directory on the machine or container. You can specify the clone directory using `basedir`:

```yaml
spring:
  cloud:
    config:
      server:
        git:
          uri: https://github.com/acme/platform-config.git
          basedir: /var/lib/config-server/git/platform-config
          clone-on-start: true
```

This directory must be writable by the user running Config Server and have sufficient disk space. In containers, choose a volume or path with a lifecycle matching your deployment model. Do not share a single directory directly modified concurrently by multiple uncoordinated Config Server processes. When multiple instances are needed, each instance should have its own clone area or use a supported deployment mechanism.

The local clone is a working cache for the server, not the primary source of truth. The remote Git repository remains the place where history and configuration releases are managed. Do not edit files directly in the clone directory to change configuration; changes must be committed and reviewed in the source repository.

## Connecting to a Public Repository over HTTPS

For public repositories, an HTTPS URI typically requires no credentials:

```yaml
spring:
  cloud:
    config:
      server:
        git:
          uri: https://github.com/acme/platform-config.git
          default-label: main
          clone-on-start: true
```

If cloning over HTTPS fails, check whether the URL is the repository's clone URL. A repository's web page URL and Git clone URL often share a base but may differ in suffix or access requirements. Test using `git ls-remote` from the exact machine/container running the server if the environment allows it.

## Connecting to a Private Repository over HTTPS

For private repositories, Config Server needs a username and password/token accepted by the Git provider. Example using environment placeholders:

```yaml
spring:
  cloud:
    config:
      server:
        git:
          uri: https://github.com/acme/platform-config.git
          username: ${CONFIG_GIT_USERNAME}
          password: ${CONFIG_GIT_TOKEN}
          default-label: main
          clone-on-start: true
```

On many Git platforms, the password field can accept a personal access token or equivalent credential instead of an account password. The token should have read-only access to the required repository and an appropriate expiration. Create a dedicated token for Config Server, scope it to the repository, and supply it from a secret manager or the platform's secret management mechanism.

Do not hardcode tokens directly in `application.yml`, Dockerfiles, images, command lines, or logs. Placeholders are only safe when the runtime environment actually supplies values from a protected source. Also restrict access to environment configuration and Actuator endpoints to prevent exposing authentication credentials through diagnostic endpoints.

## Connecting to a Private Repository over SSH

If the organization uses SSH deploy keys, the URI can use SSH format:

```yaml
spring:
  cloud:
    config:
      server:
        git:
          uri: git@github.com:acme/platform-config.git
          default-label: main
          clone-on-start: true
          ignore-local-ssh-settings: true
          private-key: ${CONFIG_GIT_PRIVATE_KEY}
          strict-host-key-checking: true
          known-hosts-file: /etc/config-server/ssh/known_hosts
```

`private-key` is the private key used to authenticate with the Git server. The key must be provided to the Config Server process from a secret manager or equivalent protected source. `known-hosts-file` provides verified host keys for the Git server; `strict-host-key-checking: true` enforces SSH host verification instead of accepting unknown hosts. `ignore-local-ssh-settings` ensures the SSH settings declared for the application are used instead of the local SSH configuration of the OS account running the server.

A deploy key should only have read access to the configuration repository. Do not reuse a developer's personal private key in production. Do not disable host key checking just to bypass connection errors; update `known_hosts` from a trusted source and verify the server's fingerprint.

Exact SSH property details may vary by Spring Cloud Config version and its bundled JGit version. If using an older version, check the documentation for your exact release train before applying advanced properties.

## Multiple Git Repositories

A single Config Server can serve multiple application groups from different repositories. In that case, instead of using only one `git.uri`, you can declare sub-repositories under `spring.cloud.config.server.git.repos` and use `pattern` to select a repository by application name/profile.

Illustrative example:

```yaml
spring:
  cloud:
    config:
      server:
        git:
          repos:
            commerce:
              pattern:
                - order-service
                - cart-service
              uri: https://github.com/acme/commerce-config.git
              default-label: main
            warehouse:
              pattern:
                - inventory-service
                - shipping-service
              uri: https://github.com/acme/warehouse-config.git
              default-label: main
```

When a request arrives for `order-service`, the server selects the `commerce` repository; `inventory-service` is served from the `warehouse` repository. Multi-repository configuration is useful when teams need separate permissions or release lifecycles. If all applications share the same access permissions and release process, a single repository may be easier to manage.

When using multiple repositories, verify that patterns do not overlap unintentionally, each repository's credentials are properly supplied, and each repository has an appropriate default branch/label. Also verify via the API for each application to catch cases where the server picks the wrong source.

## Verifying the Git Backend Connection

After configuring, start Config Server and inspect the logs. With `clone-on-start: true`, startup logs typically show the repository clone/fetch process. Do not pass tokens or private keys in verification commands or share logs containing credentials.

You can test the repository directly from the machine running the server:

```bash
git ls-remote https://github.com/acme/platform-config.git
```

This command verifies the URL and Git access at the transport level; it does not confirm that Config Server has bound the right properties or is using the expected label. Next, call the Config Server API:

```bash
curl -i http://localhost:8888/order-service/prod/main
```

A successful response typically contains the application name, profile, label, commit version, and `propertySources` list. Check `propertySources` for the expected files and values. If the server returns empty configuration or not found, verify the application name, profile, label, file names, and `search-paths`.

On PowerShell, you can use:

```powershell
Invoke-RestMethod -Uri 'http://localhost:8888/order-service/prod/main'
```

Test the endpoint from the same network that Config Clients use. If Config Server is behind a reverse proxy or has a context path, the actual URL needs to account for those settings.

## Common Errors and Troubleshooting

| Symptom | Possible Cause | How to Fix |
|---|---|---|
| `clone-on-start` prevents Config Server from starting | Invalid URI, unreachable DNS or network, invalid credentials | Check URL, DNS, firewall, and repository read permissions from the server runtime environment |
| HTTP 401/403 during HTTPS clone | Expired token, insufficient permissions, or wrong username/token | Generate a read-only repository credential, update the secret, and verify permissions |
| SSH reports host key verification failed | Missing host key or changed fingerprint | Verify the fingerprint from a trusted source and update `known_hosts` |
| SSH reports public key denied | Deploy key not attached to repository or wrong private key | Check the key pair and read-only permission of the deploy key |
| API returns incorrect configuration | Wrong application/profile/label or file outside search path | Check the endpoint, file names, branch, and `search-paths` |
| Stale configuration continues to appear | Server is using a different label/commit, local clone has not updated, or backend caching | Check the label, returned commit, fetch logs, and backend refresh policy |
| Works on local machine but fails in container | Container lacks route, CA certificate, credentials, or write permission to clone directory | Test from inside the container and configure volume/secret/network accordingly |

Do not work around TLS errors by disabling certificate verification in production. Install the proper CA certificate into the runtime's trust store and verify the Git host's certificate chain.

## Workflow for Configuration Changes via Git

Once connected, manage changes with a traceable workflow:

1. Create a branch for the configuration change and edit the file for the right application/profile.
2. Run syntax checks, schema validation, and secret scanning.
3. Review the diff and verify no credentials or binary/large data were added by mistake.
4. Merge into the branch or create a release tag according to environment policy.
5. Verify Config Server returns the right label/commit and expected property sources.
6. Have clients refresh or restart according to the deployment process, then observe instance status.

Git provides change history and rollback points. Config Server serves configuration on demand. A merged commit alone does not guarantee all running clients have received and applied the new version; a distribution/refresh step and post-change verification are required.

## Conclusion

`spring.cloud.config.server.git.uri` is the property that identifies the Git repository Config Server uses as its configuration source. For a stable connection, configure the URI, default label, search paths, and clone directory properly; private repositories require HTTPS or SSH credentials supplied from a secure source with least-privilege permissions.

When the repository is clearly organized by application/profile, each change can be reviewed and tied to a specific commit/label. Testing from the exact environment running the server, querying the API by application/profile/label, and verifying both commit and property sources ensure Config Server distributes the exact configuration released by the team.
