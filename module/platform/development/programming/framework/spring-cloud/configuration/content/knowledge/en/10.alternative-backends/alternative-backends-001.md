# Native Backend with Classpath and Filesystem

Spring Cloud Config Server can read configuration from Git, but in some environments you may want to store configuration directly inside the Config Server application or in a directory on the host machine. The **Native backend** fulfills this need by reading configuration documents from the classpath or filesystem through Spring's resource mechanism.

The Native backend is well suited for local development, testing, small deployments, or environments where the platform already manages configuration files via volume or secret mounts. To choose the right storage approach, you need to distinguish between files located in the Config Server's classpath and files located on the host filesystem, as well as understand how `search-locations` combines with application, profile, and label.

## 1. How the Native Backend Works on the Config Server Side

The Native backend is an implementation of `EnvironmentRepository`. When a client requests configuration, Config Server searches for files in the configured locations, converts their contents into `PropertySource` objects, and returns an `Environment`.

Basic processing flow:

1. The client requests configuration by application, profile, and label.
2. Config Server selects the Native `EnvironmentRepository`.
3. The repository searches for YAML or properties documents in the classpath/filesystem locations.
4. Matching documents are converted into property sources and ordered according to Config Server's rules.
5. The client receives the remote configuration and adds the property sources to the application's `Environment`.

Important point: the `native` profile is the profile that activates the backend on Config Server itself. It is distinct from the `prod`, `dev`, or `test` profiles that clients request to select configuration content. A Config Server can run with the `native` profile while a client simultaneously requests configuration for the `prod` profile.

## 2. Enabling the Native Backend

To make Config Server use the Native backend, activate the `native` profile and declare `search-locations`:

```yaml
server:
  port: 8888

spring:
  profiles:
    active: native
  cloud:
    config:
      server:
        native:
          search-locations:
            - file:./config-repo
```

In this example:

- `spring.profiles.active: native` selects the Native repository on the Config Server side.
- `search-locations` lists the locations where the server will search for configuration files.
- `file:./config-repo` is a relative path based on the working directory of the Config Server process.

For production, an absolute path is usually easier to control:

```yaml
spring:
  profiles:
    active: native
  cloud:
    config:
      server:
        native:
          search-locations:
            - file:/etc/config-server/config-repo
```

If the Native configuration has no custom `search-locations`, Spring Cloud Config uses the default resource locations of the Spring Boot application. In real-world systems, you should explicitly declare the locations so operators know exactly where Config Server is reading files from.

## 3. Reading Configuration from the Classpath

The classpath is the set of resources packaged together with a Java application, such as under `src/main/resources`. When Config Server runs from a JAR, files in the resources directory reside inside the artifact and can be read using a `classpath:` URL.

Example Config Server project structure:

```text
config-server/
├── src/
│   └── main/
│       └── resources/
│           └── config-repo/
│               ├── application.yml
│               ├── application-prod.yml
│               ├── orders-service.yml
│               └── orders-service-prod.yml
└── build.gradle
```

Declaring a classpath location:

```yaml
spring:
  profiles:
    active: native
  cloud:
    config:
      server:
        native:
          search-locations:
            - classpath:/config-repo/
```

`classpath:/config-repo/` points to the `config-repo` directory in the Config Server's classpath. It does not point to a client's `src/main/resources`, nor does it automatically read resources from every Spring Boot application connecting to the server.

### When Should You Use the Classpath?

The classpath is suitable when the configuration set is small, changes infrequently, and needs to be packaged alongside the Config Server version. Every time a file changes, the team needs to build a new artifact and redeploy Config Server to include the new content in the classpath.

Advantages:

- No need to mount an additional configuration directory from the host.
- The path resides inside the artifact, making it easy to reproduce across deployments of the same version.
- Suitable for demos, hands-on labs, and default configurations that rarely change.

Limitations:

- Configuration changes are typically tied to Config Server's build and release pipeline.
- There is no independent configuration commit history like with the Git backend.
- Secrets packaged inside a JAR/image can be exposed to anyone with read access to the artifact; do not package plaintext secrets into the classpath.

## 4. Reading Configuration from the Filesystem

The filesystem backend reads files from a directory on the host machine or inside a container. This approach decouples the configuration lifecycle from the Config Server artifact.

Example directory structure:

```text
/etc/config-server/config-repo/
├── application.yml
├── application-prod.yml
├── orders-service.yml
├── orders-service-prod.yml
└── inventory-service.yml
```

Declaring the path:

```yaml
spring:
  profiles:
    active: native
  cloud:
    config:
      server:
        native:
          search-locations:
            - file:/etc/config-server/config-repo
```

In this case, Config Server needs read permissions on the directory and files. If running in Docker or Kubernetes, the directory must be mounted into the appropriate container or pod. Paths on the host do not automatically appear inside the container.

### Relative vs. Absolute Paths

A relative path like `file:./config-repo` depends on the working directory at the time the process starts. If systemd, a Docker entrypoint, or the deployment platform changes the working directory, Config Server may search in a different location.

An absolute path like `file:/etc/config-server/config-repo` makes the required mount point explicit and makes access permissions easier to verify. For production, prefer paths explicitly specified in the deployment manifest.

### Updating Files While the Server Is Running

The filesystem can be updated without repackaging the JAR, though you must verify how Config Server reads and caches resources in the version being used. After replacing a file, call the Environment API again to confirm the server returns the new content. Running clients may still retain previously loaded values; they will need an appropriate refresh workflow or a restart depending on the bean types and configuration.

## 5. Organizing Filenames by Application and Profile

The Native backend uses Spring Cloud Config's familiar filename conventions. For example, with application `orders-service` and profile `prod`:

```text
config-repo/
├── application.yml
├── application-prod.yml
├── orders-service.yml
└── orders-service-prod.yml
```

| Filename | Scope |
|---|---|
| `application.yml` | Shared default configuration. |
| `application-prod.yml` | Shared configuration when the client requests the `prod` profile. |
| `orders-service.yml` | Default configuration specific to orders service. |
| `orders-service-prod.yml` | Configuration specific to orders service under the `prod` profile. |

Example `application.yml` content:

```yaml
app:
  region: ap-southeast-1
  connect-timeout: 2s
  read-timeout: 5s
```

Example `orders-service-prod.yml` content:

```yaml
server:
  port: 8081

app:
  payment:
    endpoint: https://payments.internal.example.com
```

The client requests configuration using the application name and profile:

```yaml
spring:
  application:
    name: orders-service
  config:
    import: "configserver:http://localhost:8888"
```

The profile can be activated in the deployment environment:

```bash
SPRING_PROFILES_ACTIVE=prod
```

Config Server runs with the `native` profile, yet still finds `orders-service-prod.yml` because the client requests the `prod` profile. The two profiles serve two different roles.

## 6. Using Placeholders in search-locations

The Native backend supports placeholders in search locations, helping organize configuration by application, profile, or label. For example:

```yaml
spring:
  profiles:
    active: native
  cloud:
    config:
      server:
        native:
          search-locations:
            - file:/etc/config-repo/{application}
            - classpath:/shared-config
```

For a request with application `orders-service`, the first location resolves to the directory `/etc/config-repo/orders-service`. The `classpath:/shared-config` location can hold shared values.

Commonly used placeholders:

- `{application}`: the application name requested by the client.
- `{profile}`: the profile requested by the client.
- `{label}`: the label requested by the client.

You can use them to separate directories by individual application or version:

```yaml
spring:
  cloud:
    config:
      server:
        native:
          search-locations:
            - file:/etc/config-repo/{application}/{profile}
```

Verify the path after placeholder substitution and ensure that the directory exists. When combining multiple classpath/filesystem locations, do not assume which source wins if the same key is declared in multiple places; inspect `propertySources` in the Environment API to confirm the actual precedence order.

Labels in the Native backend do not behave like Git branches or commits. They do not automatically create version history. If `{label}` is used in `search-locations`, the label only participates in constructing the resource path according to that configuration. To track file versions, manage versioning externally, such as through Git, artifact versioning, or a separate release process.

## 7. Combining Multiple Classpath and Filesystem Locations

The Native backend allows declaring multiple `search-locations`. A common pattern is storing shared values in the classpath and environment-specific configuration on the filesystem:

```yaml
spring:
  profiles:
    active: native
  cloud:
    config:
      server:
        native:
          search-locations:
            - classpath:/shared-config/
            - file:/etc/config-server/environment-config/
```

The classpath can hold shared values, while the filesystem contains overrides tailored to the deployment environment. This combination allows a single Config Server artifact to be shared across multiple environments while still receiving separately mounted configuration.

However, when the same key appears in multiple locations, the outcome depends on the order of property sources returned by the repository and how Spring processes them. Keep source responsibilities clear, avoid unnecessary duplicate key declarations, and verify the result via the Environment API.

If you need complex precedence rules across multiple independent backends, consider a Composite repository or a backend with clear versioning capabilities. The Native backend is best suited when resource locations have a simple, well-controlled structure.

## 8. Deploying the Native Backend in Docker and Kubernetes

With Docker, you can mount the configuration directory from the host into the container:

```yaml
services:
  config-server:
    image: example/config-server:1.0.0
    ports:
      - "8888:8888"
    volumes:
      - ./config-repo:/etc/config-server/config-repo:ro
    environment:
      SPRING_PROFILES_ACTIVE: native
```

Config Server uses `file:/etc/config-server/config-repo` as the search location. Mounting with `:ro` ensures the process only reads configuration content, reducing the risk of the application accidentally modifying files.

In Kubernetes, you can mount a ConfigMap or an appropriate volume into the pod:

```yaml
volumeMounts:
  - name: config-repo
    mountPath: /etc/config-server/config-repo
    readOnly: true
volumes:
  - name: config-repo
    configMap:
      name: config-server-repository
```

This example illustrates how to mount a ConfigMap. For large datasets, versioning requirements, or controlled updates, you can use a volume and a separate file distribution mechanism. Do not put secrets into a ConfigMap; use a Kubernetes Secret or an appropriate secret manager.

When running in a container, verify:

- Whether the mount path matches `search-locations`.
- Whether the files are present inside the container/pod.
- Whether the user running Java has read permissions on the files.
- Whether the volume updates in a way supported by the platform.
- Whether Config Server reads the new content on the next request.

## 9. Comparing Classpath and Filesystem

| Criterion | Classpath | Filesystem |
|---|---|---|
| Location | Packaged inside the JAR or Config Server's classpath. | Directory on the host or a volume mount. |
| Updates | Usually requires building the artifact and redeploying. | Files/volumes can be updated independently of the artifact. |
| Reproducibility | Tied to the artifact version. | Depends on the snapshot/version of the directory or volume. |
| Best suited for | Demos, testing, infrequently changing configuration. | Environment configuration, container deployments, and platform-managed files. |
| History management | No built-in Git history. | No built-in Git history; requires a separate versioning mechanism. |
| Primary risks | Secrets or configuration packaged inside the artifact. | Incorrect paths, file permissions, misconfigured mounts, or out-of-band content edits. |

Choose the classpath when configuration is part of the artifact and changes at the same release cadence. Choose the filesystem when you need to decouple configuration files from the artifact lifecycle and the platform can reliably manage mounts, access permissions, and file updates.

## 10. Security and Change Governance

The Native backend has no Git authentication or automatic commit history. Security depends on filesystem permissions, artifact deployment permissions, and how the platform distributes files.

Several operational principles:

- Grant read permissions on the configuration directory only to the service account running Config Server.
- Mount the directory as read-only if Config Server only needs to read.
- Do not package passwords, tokens, private keys, or plaintext secrets in the classpath.
- Retrieve secrets from a secret manager or a protected secret mount.
- Restrict `search-locations` to dedicated directories; do not point to broad directories such as `/` or an entire home directory.
- Review and version file changes using Git or an external artifact management system.
- Record the deployed configuration version so you can roll back when needed.
- After an update, verify the Config Server response and perform a refresh on running clients.

If multiple people or multiple processes have write access to the configuration directory, establish a change control process to avoid concurrent updates or unintended overwrites. For systems requiring strong auditing, rollback, and review, the Git backend generally provides a more convenient governance foundation.

## 11. Testing and Troubleshooting the Native Backend

After Config Server starts, call the Environment API by application, profile, and label:

```bash
curl -i http://localhost:8888/orders-service/prod/main
```

Inspect the `name`, `profiles`, `label`, `version`, and `propertySources` fields. With the Native backend, version metadata does not necessarily correspond to a Git commit; focus on verifying that the right files and values are returned.

Common scenarios:

| Symptom | Causes to Check |
|---|---|
| File not found | Incorrect `search-locations`, mismatched application/profile name, or file not packaged/mounted. |
| Works on dev machine but fails in container | Different relative path, wrong mount path, or insufficient read permissions for the runtime user. |
| Only receives shared configuration | `spring.application.name` does not match the specific file or `{application}` placeholder resolves differently than expected. |
| Profile file not picked up | Client is not sending the expected profile or the file suffix does not match the profile. |
| Value gets overridden | Multiple search locations declare the same key; check the `propertySources` order. |
| File just updated but client has not changed | Config Server may have read the new content, but the client has not refreshed or the bean does not support refresh. |
| Resource read error | Filesystem permissions, encoding, YAML/properties syntax, or volume mount. |

Diagnostic procedure:

1. Confirm Config Server is running with the `native` profile.
2. Confirm `search-locations` is correct and resolves to existing resources.
3. Inspect the files from inside the Config Server runtime, not just from the host.
4. Check read permissions and YAML/properties file contents.
5. Call the appropriate Environment API endpoint and examine the property sources list.
6. If the server returns the correct values, inspect the `Environment` and refresh behavior on the client side.

## 12. Summary

- The Native backend is an `EnvironmentRepository` that reads configuration files from the classpath or filesystem.
- The `native` profile enables the backend on Config Server; profiles like `prod`, `dev`, or `test` are still requested by clients to select configuration content.
- `classpath:` reads resources packaged with Config Server; `file:` reads resources on the filesystem or a volume mount.
- `spring.cloud.config.server.native.search-locations` defines where to look for files and can use application, profile, and label placeholders.
- The Native backend does not provide commit history like Git; labels only select resources according to how search locations are configured and do not inherently represent branches or commits.
- For containers, verify mount paths, read permissions, and the working directory; prefer absolute paths for production.
- Protect the filesystem, do not package plaintext secrets, version changes externally, and verify responses with the Environment API.
