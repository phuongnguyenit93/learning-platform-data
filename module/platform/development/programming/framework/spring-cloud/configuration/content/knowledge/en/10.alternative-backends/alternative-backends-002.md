# Configuring search-locations and File Paths on Windows or Linux

Spring Cloud Config Server typically reads configuration from Git, but it also supports the native backend to read files directly from the filesystem or classpath. The native backend is useful for local development, testing, running in environments with restricted Git connectivity, or when the deployment platform already mounts a configuration directory onto the server. To use this backend properly, you need to activate the `native` profile and declare `spring.cloud.config.server.native.search-locations` pointing to directories that the Config Server process can read.

Filesystem paths must be written using the resource location syntax that Spring understands. Windows and Linux represent paths differently at the operating system level, but Spring configuration should use `file:` URIs with forward slashes. This avoids character escaping bugs, wrong drive letters, working directory mismatches, and confusion between host paths and paths inside containers.

## 1. How Does the Native Backend Work?

The native backend is a type of Environment Repository in Spring Cloud Config Server. When the `native` profile is activated on Config Server itself, the server reads configuration files from the declared locations instead of fetching content from Git.

Basic configuration example:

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
            - file:/opt/spring-config
```

In this configuration:

- `spring.profiles.active: native` enables the native Environment Repository on Config Server.
- `spring.cloud.config.server.native.search-locations` lists the locations where the server searches for files.
- `file:/opt/spring-config` is an absolute path to a directory on the filesystem of the machine running Config Server.
- `server.port` specifies the application's HTTP port; it does not affect how files are searched.

The `native` profile must be activated on the Config Server application. Do not place this profile in the Config Client in an attempt to make the client read local files from the server. Clients still call Config Server over HTTP via `spring.config.import` or whichever bootstrap mechanism the project uses.

If Config Server is already running with other profiles, you can activate an environment profile together with `native`, such as `native,prod`. Verify that no other configuration profile inadvertently enables an additional backend or overrides native properties.

## 2. Organizing the Configuration Directory

Suppose the server reads a directory containing shared configuration, per-application configuration, and per-profile configuration:

```text
spring-config/
├── application.yml
├── order-service.yml
├── order-service-dev.yml
├── order-service-prod.yml
├── inventory-service.yml
└── inventory-service-prod.yml
```

The filenames follow Config Server conventions:

- `application.yml` contains properties shared across multiple applications.
- `{application}.yml` contains configuration specific to an application, such as `order-service.yml`.
- `{application}-{profile}.yml` contains configuration specific to a profile, such as `order-service-prod.yml`.

The Config Client declares its application name and profile:

```yaml
spring:
  application:
    name: order-service
  profiles:
    active: prod
  config:
    import: "configserver:http://config-server:8888"
```

The client requests configuration for `order-service` with the `prod` profile; Config Server searches for matching files in the configured native locations. `search-locations` only specifies where to look. The application name and profile still determine which filenames are selected.

Do not invent arbitrary filenames and expect Config Server to infer them automatically. If your team chooses a custom convention, configure search locations and placeholders intentionally, then verify the Environment response for each application/profile.

## 3. Path Syntax on Windows

On Windows, OS paths usually look like `C:\spring-config`, but backslashes act as escape characters in many configuration formats. For Spring resource locations, convert the path into a `file:` URI using forward slashes.

Example for directory `C:\spring-config`:

```yaml
spring:
  profiles:
    active: native
  cloud:
    config:
      server:
        native:
          search-locations:
            - "file:///C:/spring-config"
```

Another drive, such as `D:\shared\config-repository`, is represented as:

```yaml
spring:
  cloud:
    config:
      server:
        native:
          search-locations:
            - "file:///D:/shared/config-repository"
```

Keep the following points in mind:

- Use `file:///C:/...` for Windows drive paths; there are three `/` characters before the drive letter.
- Use `/` instead of backslashes inside the URI.
- Wrap the URI in quotes so YAML reads the value unambiguously as a string.
- Ensure the drive and directory exist in the logon session where the Config Server service runs.
- Grant read permissions to the account running the service; the permissions of the user opening an IDE are not necessarily the permissions of a Windows Service or background process.

If the path contains spaces, the URI must encode spaces as `%20`. For example:

```yaml
search-locations:
  - "file:///C:/Spring%20Cloud/config"
```

In Windows Server environments, avoid relying on network drives mapped in a user's desktop session. A service running under a different account may not see that mapping. If you need to read a network directory, configure a path and access identity suitable for the service account, or mount the network resource in a way supported by the operating platform.

## 4. Path Syntax on Linux

On Linux, absolute paths typically start with `/`, such as `/etc/spring-config` or `/opt/config-repository`. They can be represented using a `file:` URI as follows:

```yaml
spring:
  profiles:
    active: native
  cloud:
    config:
      server:
        native:
          search-locations:
            - "file:/etc/spring-config"
```

Or written in URI form with three forward slashes:

```yaml
search-locations:
  - "file:///etc/spring-config"
```

Both forms point to an absolute file path on Linux. Choose one consistent style across the project to reduce confusion when reading and reviewing configuration.

If configuration is placed under `/opt/config-repository`, for example:

```yaml
spring:
  cloud:
    config:
      server:
        native:
          search-locations:
            - "file:///opt/config-repository"
```

Confirm that the user running Config Server has `x` permission on each parent directory to traverse the directory tree and `r` permission on the configuration files. Having read permission on files without traversal permission on parent directories can still prevent the server from opening files.

Relative paths like `file:./config` depend on the process working directory. When running from an IDE, systemd, Docker, or Kubernetes, the working directory may differ. For environments requiring stable operations, use an absolute path or an explicitly managed environment variable.

## 5. Declaring Multiple Search Locations

`search-locations` accepts one or more resource locations. You can place a shared directory and an application-specific directory in the list:

```yaml
spring:
  profiles:
    active: native
  cloud:
    config:
      server:
        native:
          search-locations:
            - "file:///etc/spring-config/common"
            - "file:///etc/spring-config/services"
```

Example structure:

```text
/etc/spring-config/
├── common/
│   └── application.yml
└── services/
    ├── order-service.yml
    ├── order-service-prod.yml
    └── inventory-service.yml
```

If you want to split directories by application name, the native backend supports placeholders in search locations, such as `{application}`, `{profile}`, and `{label}`. For example:

```yaml
spring:
  cloud:
    config:
      server:
        native:
          search-locations:
            - "file:///etc/spring-config/{application}"
```

With this setup, a request for `order-service` searches in the corresponding directory `/etc/spring-config/order-service`. You can organize directories by profile or label if your system's conventions require it, but carefully verify the actual path produced by each request.

When multiple locations are present, do not assume the declaration order automatically implies the same precedence semantics across every directory layout. If the same key appears in multiple locations, call the Environment endpoint and inspect the `propertySources` order as well as the final value received by the Config Client. Avoid placing the same key in multiple directories unless there is a documented override purpose.

## 6. Distinguishing `file:` and `classpath:`

The native backend can read resources from either the filesystem or the classpath:

```yaml
spring:
  cloud:
    config:
      server:
        native:
          search-locations:
            - "classpath:/config"
            - "file:/etc/spring-config"
```

The two location types have different lifecycles:

| Location Type | Data Source | Update Method |
|---|---|---|
| `classpath:` | Resources packaged inside the JAR or Config Server application's classpath | Usually requires building/redeploying or updating the classpath |
| `file:` | Files outside the process, located on the filesystem or a mounted directory | Files can be replaced without rebuilding the server; check caching and when the server re-reads them |

`classpath:` is convenient for sample configuration or data bundled with the artifact. `file:` is suitable when configuration files need to be decoupled from the deployment package. For production, external directories must be managed as a deployment component with versioning, access permissions, backups, and a rollback procedure.

Do not place plaintext secrets in the classpath or native files just because those files live outside Git. Secret protection must still be designed separately, such as provisioning secrets from Vault/KMS or the platform's secret manager.

## 7. Moving Paths into Environment Variables

To allow the same Config Server package to run across multiple operating systems or environments, you can externalize the configuration location into an environment variable:

```yaml
spring:
  profiles:
    active: native
  cloud:
    config:
      server:
        native:
          search-locations:
            - "${CONFIG_REPOSITORY_LOCATION:file:/opt/spring-config}"
```

On Linux, you can supply the variable before startup:

```bash
export CONFIG_REPOSITORY_LOCATION=file:///etc/spring-config
java -jar config-server.jar
```

PowerShell on Windows can set the variable for the current process:

```powershell
$env:CONFIG_REPOSITORY_LOCATION = 'file:///C:/spring-config'
java -jar config-server.jar
```

If using a Windows Service, Docker, or Kubernetes, declare the variable in the corresponding service/deployment configuration. The environment variable must contain a valid `file:` URI that the Spring Resource Loader can read. Do not mix Windows paths with Linux container environment variables: a process inside a container only sees the container filesystem and the volumes mounted into it.

You can use Spring Boot's standard environment variable naming to set the native property directly. The variable name corresponding to `spring.cloud.config.server.native.search-locations` is:

```text
SPRING_CLOUD_CONFIG_SERVER_NATIVE_SEARCHLOCATIONS
```

If providing multiple locations via a single string environment variable, use the delimiter syntax supported by Spring Boot and verify the binding result in the actual environment. For complex multi-directory setups, declaring a list in YAML is usually easier to review.

## 8. Paths When Config Server Runs in Docker or Kubernetes

A common mistake is configuring a host path and expecting Config Server inside a container to access it automatically. Containers have their own filesystem. If the host directory is not mounted, a `file:` URI inside the container cannot read those files.

Example Docker bind mount of a host configuration directory into a container:

```bash
docker run --rm \
  -p 8888:8888 \
  -v /srv/spring-config:/etc/spring-config:ro \
  -e SPRING_PROFILES_ACTIVE=native \
  -e SPRING_CLOUD_CONFIG_SERVER_NATIVE_SEARCHLOCATIONS=file:///etc/spring-config \
  config-server:1.0.0
```

In this example, `/srv/spring-config` is the path on the Linux host, while `/etc/spring-config` is the path visible inside the container. Config Server only uses the path inside the container. Mounting with `:ro` ensures the process only reads configuration and prevents unintended modifications to source data.

With Kubernetes, you can mount a ConfigMap or a volume into the Pod:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: config-server
spec:
  replicas: 1
  selector:
    matchLabels:
      app: config-server
  template:
    metadata:
      labels:
        app: config-server
    spec:
      containers:
        - name: config-server
          image: config-server:1.0.0
          env:
            - name: SPRING_PROFILES_ACTIVE
              value: native
            - name: SPRING_CLOUD_CONFIG_SERVER_NATIVE_SEARCHLOCATIONS
              value: file:///etc/spring-config
          volumeMounts:
            - name: config-files
              mountPath: /etc/spring-config
              readOnly: true
      volumes:
        - name: config-files
          configMap:
            name: config-server-files
```

This is an example illustrating a ConfigMap mount. ConfigMaps are suitable for non-secret configuration data; do not use them to store passwords or private keys. If configuration is updated, check how the volume updates and when Config Server re-reads the files. Some applications or caches may still hold old values until refreshed or restarted.

When running multiple Config Server replicas, every replica must see the same data version or follow a synchronized release process. If each Pod mounts different content, the same request from a Config Client may receive different configuration depending on which replica the load balancer selects.

## 9. Verifying Search Locations and Read Permissions

Before connecting Config Clients, check each layer:

1. Confirm that the `native` profile is active on Config Server.
2. Check the resolved `search-locations` value after configuration binding.
3. Confirm that the path exists in the filesystem visible to the server process.
4. Check that the account running the server has directory traversal and file read permissions.
5. Confirm that filenames match the application/profile being queried.
6. Call the Environment endpoint and inspect the `propertySources` list.
7. Call it again from the Config Client's network to confirm hostname, port, and API path.

Example of testing the Environment endpoint:

```bash
curl -i http://localhost:8888/order-service/prod/main
```

If configuration exists, the response typically includes one or more property sources. If the response is empty, check `search-locations`, file structure, and application/profile names. Depending on `spring.cloud.config.server.accept-empty`, an empty Environment may be returned as a successful response or rejected. Therefore, inspect both the HTTP status and the response body.

### Checking with OS Commands

On Linux, you can use:

```bash
ls -ld /etc/spring-config
find /etc/spring-config -maxdepth 2 -type f
```

On Windows PowerShell:

```powershell
Test-Path 'C:\spring-config'
Get-ChildItem -Path 'C:\spring-config' -Recurse -File
```

These commands should be run in the same environment or under the same identity that Config Server uses. If the server runs in a container, inspect inside the container rather than checking only the host.

## 10. Common Path Errors

| Symptom | Possible Cause | Resolution |
|---|---|---|
| Config Server returns an empty Environment | Wrong `search-locations`, wrong filename, wrong profile, or file not inside searched location | Check the `native` profile, URI, and file structure |
| Cannot read Windows path | Improper backslashes, missing `/` characters, wrong drive letter, or service account lacks permissions | Use `file:///C:/...` and verify permissions for the server process account |
| Cannot read Linux path | Relative path, wrong mount, or missing traverse/read permissions | Use an absolute path and check parent directory and file permissions |
| Works locally but fails in Docker | Host path is not bind-mounted into the container | Mount the directory and point `search-locations` to the container path |
| Replicas return different configuration | Replicas mount or cache different content versions | Synchronize volumes, release workflow, and refresh behavior |
| New file does not appear in response | Server/cache has not re-read it or file is outside search path | Check location, cache, and restart/refresh according to design |
| YAML fails to parse | Invalid YAML syntax or incompatible data type | Check syntax and Config Server logs |

In particular, do not confuse `file:///C:/spring-config` on a Windows host with `/etc/spring-config` inside a Linux container. Paths must always be evaluated from the perspective of the running Config Server process.

## 11. The Native Backend in Production

The native backend does not provide built-in commit history, pull requests, branch protection, and audit trails like Git. If using the native backend in production, the team must provide equivalent capabilities through a file management system or deployment pipeline:

- Version the configuration directory or the artifact containing configuration.
- Review and validate changes before copying/mounting them onto the server.
- Keep a backup before updating and maintain a rollback plan.
- Synchronize content across Config Server replicas.
- Monitor disk capacity, access permissions, and availability of the filesystem/network volume.
- Do not store plaintext secrets; provision secrets via a secret management system.
- Verify actual values via the API before and after refreshing clients.

If multiple teams need to modify configuration, track history, and roll back by commit, the Git backend is usually more convenient. The native backend fits best when the filesystem is an intentionally managed configuration source, not an ad-hoc directory on a personal machine.

## 12. Principles to Remember

- Activate the `native` profile on Config Server to use the filesystem/classpath backend.
- Use `spring.cloud.config.server.native.search-locations` to declare resource locations.
- Use `file:///C:/...` for Windows drives and `file:/...` or `file:///...` for Linux absolute paths.
- Prefer forward slashes, quoted URIs, and absolute paths.
- Distinguish `file:` from `classpath:` by storage method and update lifecycle.
- Paths in a container are paths inside the container; mount host directories or volumes to the matching location.
- Check read permissions of the account running the server, not just the logged-in user's permissions.
- Verify application/profile/label and `propertySources` via the Config Server API.
- For production use, design versioning, review, replica synchronization, backups, and rollback for the file source yourself.

`search-locations` is the bridge between the native backend and the filesystem accessible to Config Server. When the `native` profile, `file:` URIs, file layout, read permissions, and container paths are configured consistently, Config Server can serve configuration from Windows, Linux, or mounted volumes without depending on developer machine paths.

## References

- [Spring Cloud Config Server — File System Backend](https://docs.spring.io/spring-cloud-config/reference/server/environment-repository/file-system-backend.html)
- [Spring Cloud Config Server — Official Documentation](https://docs.spring.io/spring-cloud-config/reference/server.html)
