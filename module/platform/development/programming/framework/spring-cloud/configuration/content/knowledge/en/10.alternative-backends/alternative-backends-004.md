# Packaging Configuration with the Application or Mounting an External Directory into the Container

Spring Cloud Config Server does not have to read configuration from Git. With the native backend, the server can load files from the Config Server application's own classpath or from a filesystem visible to the container. These two deployment approaches fit different needs: packaging configuration inside the image to create an immutable release unit, or mounting an external configuration directory to update content independently of the image.

This article focuses on configuring the native backend, organizing files, packaging resources into a JAR, mounting a read-only directory in Docker Compose, and connecting Config Clients. It is important to distinguish the backend configuration that Config Server uses to locate files from the application configuration that Config Clients receive over HTTP.

## 1. The Native Backend in Spring Cloud Config

Config Server supports multiple storage backends. The Git backend reads a repository and maintains revision history; the native backend reads resources from the classpath or the server process's filesystem.

To use the native backend, enable the `native` profile on Config Server:

```yaml
spring:
  application:
    name: config-server
  profiles:
    active: native
  cloud:
    config:
      server:
        native:
          search-locations:
            - classpath:/config
            - file:/etc/config-repo
server:
  port: 8888
```

The Config Server application's dependencies must include `spring-cloud-config-server`. The main class still enables `@EnableConfigServer`:

```java
@SpringBootApplication
@EnableConfigServer
public class ConfigServerApplication {
    public static void main(String[] args) {
        SpringApplication.run(ConfigServerApplication.class, args);
    }
}
```

The `native` profile selects the native `EnvironmentRepository`. The `spring.cloud.config.server.native.search-locations` property declares the locations where the server searches for configuration files. You can specify one or more locations, including:

- `classpath:/config`: the `config` directory in the Config Server application's classpath.
- `file:/etc/config-repo`: a directory on the filesystem readable by the Config Server process.
- Other locations in Spring Resource format, provided the resource exists and is accessible.

Once search locations are explicitly declared, verify that they cover the exact locations needed. Do not rely on an incidental container working directory; prefer absolute paths for the filesystem so results do not depend on `WORKDIR`.

## 2. Organizing Configuration Files for the Native Backend

The native backend still uses the filename conventions by application and profile. For example:

```text
config-repo/
├── application.yml
├── application-prod.yml
├── orders-service.yml
├── orders-service-prod.yml
├── payment-service.yml
└── payment-service-prod.yml
```

- `application.yml`: shared default properties.
- `application-prod.yml`: shared properties for the `prod` profile.
- `orders-service.yml`: default configuration for the `orders-service` application.
- `orders-service-prod.yml`: configuration specific to `orders-service` when running `prod`.
- The `payment-service...` files play the corresponding role for the payment application.

Example `application.yml`:

```yaml
platform:
  region: ap-southeast-1
  connect-timeout: 2s
```

Example `orders-service.yml`:

```yaml
orders:
  retry:
    max-attempts: 2
  http:
    read-timeout: 5s
```

Example `orders-service-prod.yml`:

```yaml
orders:
  retry:
    max-attempts: 4
  http:
    read-timeout: 10s
```

A client with `spring.application.name=orders-service` and the `prod` profile requests the corresponding configuration from Config Server. Shared and specific files are combined into an `Environment` according to Config Server's property source rules. When the same key appears in multiple sources, inspect the `propertySources` order in the JSON response to determine the effective value.

## 3. Approach 1: Packaging Configuration in the Config Server JAR

If configuration changes infrequently and should be released alongside the Config Server version, you can place files in the project's resources:

```text
config-server/
└── src/
    └── main/
        └── resources/
            └── config/
                ├── application.yml
                ├── orders-service.yml
                └── orders-service-prod.yml
```

When building a Spring Boot executable JAR, resources in `src/main/resources` are placed on the classpath inside the JAR. Config Server can read them via `classpath:/config`.

Server configuration:

```yaml
spring:
  application:
    name: config-server
  profiles:
    active: native
  cloud:
    config:
      server:
        native:
          search-locations:
            - classpath:/config
```

After building:

```bash
mvn clean package
java -jar target/config-server.jar
```

If using Gradle, run the corresponding build task and launch the generated JAR. The JAR filename depends on the project's artifact configuration.

**Advantages of packaging:**

- Configuration and the Config Server version are released together.
- The image can be self-contained without needing to mount a separate configuration directory.
- Deployments are easy to reproduce because the JAR contains both the application and its resources.
- Suitable for default configurations or configurations that rarely change relative to the image lifecycle.

**Considerations:**

- Configuration changes require rebuilding the JAR/image and redeploying Config Server.
- Even a small configuration change creates a new image version.
- If multiple applications share the server, configuration release schedules must be coordinated with the server's release schedule.
- Do not embed secrets in the JAR because images and artifacts may be stored, copied, or widely distributed.

Packaging configuration with the server is advantageous when you want an immutable, traceable artifact. Each release should be tied to an image version or digest so you know exactly which configuration set was packaged.

## 4. Approach 2: Mounting a Configuration Directory Outside the Container

If you want to update configuration files independently of the Config Server image, you can keep a directory on the host or a separately managed volume and mount it into the container. Config Server reads the mounted location using a `file:` URI.

Example directory layout on a development machine:

```text
workspace/
├── compose.yaml
├── config-server/
│   ├── Dockerfile
│   └── target/config-server.jar
└── config-repo/
    ├── application.yml
    ├── orders-service.yml
    └── orders-service-prod.yml
```

Config Server declares the path inside the container:

```yaml
spring:
  application:
    name: config-server
  profiles:
    active: native
  cloud:
    config:
      server:
        native:
          search-locations:
            - file:/etc/config-repo
```

Docker Compose mounts the directory from the host to that path:

```yaml
services:
  config-server:
    build:
      context: ./config-server
    environment:
      SERVER_PORT: "8888"
      SPRING_PROFILES_ACTIVE: native
      SPRING_CLOUD_CONFIG_SERVER_NATIVE_SEARCH_LOCATIONS: file:/etc/config-repo
    volumes:
      - ./config-repo:/etc/config-repo:ro
    ports:
      - "127.0.0.1:8888:8888"
    restart: unless-stopped
```

The `:ro` flag makes the mount read-only inside the container. Config Server can read files but cannot write changes back to the configuration directory. This is the right choice for a service whose sole responsibility is distributing configuration.

The paths on the two sides have different meanings:

- `./config-repo` is a relative path on the host, resolved from the directory containing the Compose file.
- `/etc/config-repo` is the path inside the container.
- `file:/etc/config-repo` is the URI Spring Resource uses to access the container's filesystem.

Do not declare `file:./config-repo` unless you are certain of the process's working directory. For containers, absolute paths are easier to control and do not depend on `WORKDIR`.

## 5. Dockerfile for Config Server

When using an external mounted directory, the image only needs to contain the Config Server application. Example Dockerfile:

```dockerfile
FROM eclipse-temurin:17-jre-jammy

WORKDIR /app
COPY target/config-server.jar app.jar

EXPOSE 8888

ENTRYPOINT ["java", "-jar", "/app/app.jar"]
```

The JAR must be built before Compose builds the image. Maven example:

```bash
mvn -pl config-server -am package -DskipTests
docker compose build config-server
docker compose up -d config-server
```

Adjust the module and JAR name according to your actual project. If the Dockerfile uses `COPY target/config-server.jar`, that file must exist in the build context before running the build command.

When using configuration packaged in the JAR, no volume mount is needed. Configuration files are placed in `src/main/resources/config` and read via `classpath:/config`.

## 6. Combining Classpath and Filesystem

Multiple search locations can be declared:

```yaml
spring:
  cloud:
    config:
      server:
        native:
          search-locations:
            - classpath:/config
            - file:/etc/config-repo
```

This approach lets you package some default values with the server and place mutable configuration in the mounted directory. For example, the classpath holds shared configuration that rarely changes, while the filesystem holds environment-specific adjustments.

However, when the same key appears in both places, the property source order determines the effective value. Do not guess based on YAML line order; instead, call the Environment JSON endpoint and inspect `propertySources`. If you need clear override rules, design each source to own a distinct group of keys or test precedence using the exact version of Spring Cloud in use.

Another configuration can use placeholders by application, profile, or label in search locations:

```yaml
spring:
  cloud:
    config:
      server:
        native:
          search-locations:
            - classpath:/config
            - file:/etc/config-repo/{application}
            - file:/etc/config-repo/{profile}
```

The native backend supports placeholders in search locations. They help look up directories based on request context. Organize the directory tree accordingly and confirm results via the JSON endpoint. Do not confuse these placeholders with `${...}` used to resolve property values in Spring.

## 7. Configuring Config Client to Connect to a Native Config Server

From the client's perspective, the server-side backend does not change how Config Server is called. Clients still use Config Data import:

```yaml
spring:
  application:
    name: orders-service
  profiles:
    active: prod
  config:
    import: "configserver:http://config-server:8888"
```

In Docker Compose, the hostname `config-server` is the service name on the Compose network. Do not use `localhost:8888` from a client container because localhost points to the client container itself.

If you want the application to continue starting up when Config Server is temporarily unreachable, you can use:

```yaml
spring:
  config:
    import: "optional:configserver:http://config-server:8888"
```

Choose `optional:` only when the client has safe default values and can accept operating without remote configuration. If properties from Config Server are required, let the application fail startup when configuration cannot be loaded to avoid running with missing or incorrect settings.

The client can package its own `application.yml` to declare the application name, profile, Config Server address, and required connection settings. This is the client's startup configuration; it is not the directory read by the native backend. Business properties provided by Config Server enter the Spring `Environment` alongside other property sources according to the applicable precedence rules.

## 8. Verifying That Config Server Is Reading the Right Location

After starting the server, call the Environment endpoint:

```bash
curl http://localhost:8888/orders-service/prod
```

The JSON response shows the application, profile, label, and list of property sources. Abbreviated example:

```json
{
  "name": "orders-service",
  "profiles": ["prod"],
  "propertySources": [
    {
      "name": "file:/etc/config-repo/orders-service-prod.yml",
      "source": {
        "orders.http.read-timeout": "10s"
      }
    },
    {
      "name": "file:/etc/config-repo/application.yml",
      "source": {
        "platform.region": "ap-southeast-1"
      }
    }
  ]
}
```

Actual source names depend on the location and backend version. Check these indicators:

1. Does the response have the right application and profile?
2. Do the property sources come from `classpath:` or `file:` as expected?
3. Do the values match the packaged or mounted configuration files?
4. Do duplicate keys follow the intended precedence order?

You can verify that the client receives configuration by calling a health endpoint or an application endpoint that returns non-sensitive values. Do not create diagnostic endpoints that expose the entire `Environment` in production.

## 9. Updating Files and Refreshing Clients

With the classpath backend, files live inside the built JAR. To change content, build a new JAR/image and redeploy Config Server.

With the filesystem backend, files can be updated on the host or volume mount without rebuilding the image. After making changes, verify whether Config Server already returns the new content for an Environment request. Re-reading and caching behavior depend on the version and backend settings, so inspect the response directly rather than assuming all changes appear immediately.

Even after Config Server returns new values, running Config Clients do not automatically update their `Environment` just because the source files changed. Trigger a refresh according to the application's design, for example:

- Call a protected refresh endpoint on the client.
- Use Spring Cloud Bus to broadcast refresh events to multiple clients.
- Redeploy clients if the change requires a restart or beans do not support refresh.

Beans that need runtime updates must be designed appropriately, such as using `@RefreshScope` or an intentional state update mechanism. After refreshing, check logs, metrics, and effective values on each instance.

## 10. How Do the Native Backend and Git Backend Differ?

| Criterion | Native Backend | Git Backend |
| --- | --- | --- |
| Data source | Classpath or filesystem | Git repository |
| Location configuration | `search-locations` | `uri`, `search-paths`, credentials |
| Revision | Based on current artifact or files | Branch, tag, commit |
| Change history | Provided by artifact/filesystem management process | Git history |
| Updates | Rebuild artifact or update mounted files | Commit/push and fetch repository |
| Best suited for | Labs, packaged configuration, file shares, or simple systems | Configuration governance with review, traceability, and revision-based rollback |

The native backend does not provide Git commit history. If using the `{label}` placeholder in search locations, the label is used as part of the search path in the filesystem/classpath; it does not automatically check out a branch or tag like the Git backend. To have verifiable history and rollback, manage versions of the image, artifact, or configuration directory through a separate mechanism.

For systems with many applications and environments, the Git backend is usually more convenient for review, auditing, and release governance. The native backend fits when you want to distribute packaged resources or load from a filesystem with its own deployment workflow.

## 11. Common Errors When Using Classpath or File Locations

| Symptom | Possible Cause | How to Check |
| --- | --- | --- |
| Server cannot find classpath files | Files not in resources or wrong classpath path | Inspect JAR contents and `classpath:/config` |
| Server cannot find mounted files | Incorrect volume mount or path does not exist in container | Check `docker compose config`, mounts, and read permissions |
| Config Server still uses old files | Image not rebuilt or server has not read updated mount content | Check JAR/image and the Environment endpoint |
| Client cannot connect to server | Using localhost inside a container or service not ready | Use service hostname and check network/health |
| Wrong profile or application | Incorrect application/profile name sent by client | Check the Environment URL and filenames |
| Key has unexpected value | Multiple locations declare the same key | Inspect `propertySources` and source ordering |
| Updates not visible on client | Client has not refreshed or bean does not support refresh | Check refresh events and bean lifecycle |
| Permission denied | Container user lacks read permission on directory or files | Check owner, mode, and process user |

Several useful inspection commands:

```bash
# View Compose configuration after interpolation
docker compose config

# View containers and ports
docker compose ps

# View Config Server logs
docker compose logs -f config-server

# Call the Environment endpoint from the host machine
curl http://localhost:8888/orders-service/prod
```

If you need to inspect paths inside the container, open a shell in the container or run a file-listing command supported by the base image. Verify the exact path Spring is using, not just the directory on the host.

## 12. Security and Operations

Centralized configuration can contain internal addresses, resource names, and sensitive operational parameters. Whether data resides in a JAR or a mounted directory, restrict who can read and modify it.

- Do not package plaintext passwords, tokens, or private keys into a JAR or image.
- Mount the directory as read-only if Config Server only needs to read.
- Grant least-privilege filesystem permissions to the container user.
- Use a secret manager or key-managed encryption for sensitive data.
- Protect the Config Server HTTP API with TLS, authentication, and authorization.
- Do not expose Actuator or configuration endpoints to public networks.
- Track versions of images, JARs, and configuration directories for traceability.
- If running multiple Config Server replicas, ensure all replicas see identical content and read permissions.

If a mounted directory is updated directly, use an atomic swap process or versioned directories and switch mounts/symlinks according to platform plans. Avoid partially writing files while the server is reading them. After each change, call the Environment endpoint to confirm the new data before triggering client refreshes.

## 13. Choosing a Deployment Approach

- Choose **classpath/JAR** when configuration changes at the same pace as Config Server and you want to release a self-contained artifact.
- Choose **filesystem mount** when you want to decouple the configuration lifecycle from the image and use a volume or directory managed outside the container.
- Choose **combining both** when you have packaged defaults and separately governed overrides; you must test precedence order.
- Choose the **Git backend** when you need commit history, reviews, tags, auditing, and revision-based configuration rollback.

The native backend lets Config Server read configuration from existing deployment locations without requiring Git. Whether files are packaged on the classpath or mounted externally, clients access them through the same application/profile API and receive configuration in the Spring `Environment`. Operational procedures should verify the data source, effective values, and refresh status before considering a change applied system-wide.
