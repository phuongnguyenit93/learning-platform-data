# Initializing the Server with @EnableConfigServer

Spring Cloud Config Server is a centralized service that provides configuration to Spring Boot applications over HTTP. Instead of letting each application manage its own separate copy of configuration, a team can store configuration in Git, deploy a Config Server, and have Config Clients query it by application name, profile, and label. Server initialization involves adding the right dependency, enabling `@EnableConfigServer`, configuring the backend, and testing the endpoint before connecting clients.

## 1. Creating a Spring Boot Application for Config Server

Config Server is a standalone Spring Boot application. It requires the `spring-cloud-config-server` dependency and a Spring Cloud release train compatible with the project's Spring Boot version. You should manage Spring Cloud versions using the `spring-cloud-dependencies` BOM rather than declaring an arbitrary version solely for the Config Server module.

Example dependency in Maven when the BOM has already been imported in `dependencyManagement`:

```xml
<dependency>
    <groupId>org.springframework.cloud</groupId>
    <artifactId>spring-cloud-config-server</artifactId>
</dependency>
```

With Gradle, the corresponding dependency is:

```kotlin
dependencies {
    implementation("org.springframework.cloud:spring-cloud-config-server")
}
```

The server application name should clearly reflect its role, for example `configuration-server`. This is the Spring Boot application name of the server itself; it is not the application name that a client passes to the endpoint to retrieve configuration.

## 2. Enabling Functionality with @EnableConfigServer

Place `@EnableConfigServer` on the configuration class or main startup class of the Spring Boot application:

```java
package com.example.configserver;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.cloud.config.server.EnableConfigServer;

@SpringBootApplication
@EnableConfigServer
public class ConfigurationServerApplication {

    public static void main(String[] args) {
        SpringApplication.run(ConfigurationServerApplication.class, args);
    }
}
```

`@SpringBootApplication` sets up the Spring Boot application and component scanning. `@EnableConfigServer` imports the required Spring Cloud Config Server configuration, registers the components that serve configuration endpoints, and connects them to the declared backend repository. After the application starts successfully, the server can accept HTTP requests to return the `Environment` for an application, profile, and label.

Merely adding the dependency is not enough to turn the application into a Config Server; you must enable this annotation. Conversely, the annotation does not create a configuration store on its own. The server must be pointed to a backend and given the corresponding access permissions.

## 3. Configuring the Git Backend

In production environments, Git is a common backend because it preserves change history, supports review, and allows selecting revisions by branch, tag, or commit. Declare the repository location in the Config Server's `application.yml`:

```yaml
server:
  port: 8888

spring:
  application:
    name: configuration-server
  cloud:
    config:
      server:
        git:
          uri: https://github.com/example-org/config-repository.git
          default-label: main
          clone-on-start: true
```

Where:

- `server.port` sets the HTTP port of the Config Server.
- `spring.application.name` identifies the server application itself.
- `spring.cloud.config.server.git.uri` points to the Git repository containing the configuration files.
- `default-label` selects the default label when the client does not send a label.
- `clone-on-start: true` instructs the server to clone the repository on startup so access or Git configuration errors are detected early.

The repository can be organized by application and profile:

```text
config-repository/
├── application.yml
├── application-prod.yml
├── billing-api.yml
├── billing-api-prod.yml
├── inventory-api.yml
└── inventory-api-prod.yml
```

`application.yml` holds shared values; `billing-api.yml` holds configuration specific to the billing service; `billing-api-prod.yml` adds configuration for the `prod` profile. Config Server combines the files matching the application, profile, and label triple requested by the client.

If the repository has dedicated subdirectories, you can declare `search-paths`:

```yaml
spring:
  cloud:
    config:
      server:
        git:
          uri: https://github.com/example-org/config-repository.git
          default-label: main
          search-paths:
            - config
            - services
```

The server will look for configuration in the declared paths inside the repository. Make sure the actual directory structure matches `search-paths`; otherwise, the repository will clone successfully, but the response may miss the expected property sources.

## 4. Accessing Private Repositories

For private Git repositories, Config Server needs appropriate authentication credentials. With HTTPS, you can configure a username and password or a token issued by the Git provider. Pass them through environment variables or a secret manager:

```yaml
spring:
  cloud:
    config:
      server:
        git:
          uri: https://github.com/example-org/private-config.git
          username: ${CONFIG_GIT_USERNAME}
          password: ${CONFIG_GIT_TOKEN}
          default-label: main
```

Environment variables must be provided to the Config Server process at deployment time. Do not commit tokens, passwords, or private keys into the configuration repository or the server source code. Grant least-privilege read access to the credentials and maintain a rotation process when credentials are replaced.

If using SSH, configure the private key and verify the host key according to your deployment environment's policy. Avoid disabling SSH host verification just to make the connection work. With HTTPS, use TLS and trusted certificates. In addition to Git read permissions, protect the Config Server's own HTTP endpoints with authentication, authorization, and network access restrictions.

## 5. Starting and Verifying the Server

Run Config Server using the project's Maven or Gradle wrapper:

```bash
./mvnw spring-boot:run
```

Or:

```bash
./gradlew bootRun
```

On Windows, you can use `mvnw.cmd` or `gradlew.bat`. When `clone-on-start` is enabled, check the logs to confirm that the server has accessed and cloned the repository. If the application fails to start, check the URI, DNS, network, credentials, read permissions, and default label.

Once the server is running at `http://localhost:8888`, you can query configuration for an application:

```bash
curl -i http://localhost:8888/billing-api/default/main
```

Or query the production configuration:

```bash
curl -i http://localhost:8888/billing-api/prod/main
```

The endpoint follows the form `/{application}/{profile}/{label}`. A successful response is typically an `Environment` JSON containing the application name, list of profiles, label, Git revision, and `propertySources`. Each property source indicates a configuration source retrieved from the repository. Example abbreviated structure:

```json
{
  "name": "billing-api",
  "profiles": ["prod"],
  "label": "main",
  "version": "a1b2c3d4",
  "propertySources": [
    {
      "name": ".../billing-api-prod.yml",
      "source": {
        "acme.billing.connect-timeout": "4s"
      }
    }
  ]
}
```

This is an illustrative example; actual source names, revision, and content depend on the repository. Check `name`, `profiles`, `label`, and `version` to confirm the query matched as expected. If you receive HTTP 404 or an empty `propertySources` list, check the application name, profile, label, and `search-paths`.

## 6. Basic Endpoints and Reading Responses

In addition to querying a specific application, Config Server exposes endpoints of the form:

| Endpoint | Purpose |
| --- | --- |
| `/{application}/{profile}/{label}` | Retrieve the `Environment` for the application, profile, and label |
| `/{application}/{profile}` | Retrieve configuration using the server's default label |
| `/{application}-{profile}.yml` | Return configuration in YAML format |
| `/{application}-{profile}.properties` | Return configuration in properties format |

YAML or properties endpoints are useful for manual inspection, while Config Clients typically use the `Environment` endpoint to receive the list of property sources and metadata. How results are interpreted depends on the format and Config Server version.

When multiple files declare the same key, inspect the `propertySources` list to understand which sources are combined and their precedence order. Config Server is responsible for resolving sources by application, profile, and label; Spring's `Environment` on the client continues merging remote property sources with other sources such as environment variables or command-line arguments. Therefore, the final value in the application may differ from the value seen in a single Git file.

## 7. Troubleshooting Common Issues

| Symptom | Causes to Check |
| --- | --- |
| Server fails to start | Missing `@EnableConfigServer`, missing dependency, incompatible Spring Boot/Spring Cloud versions |
| Unable to clone repository | Incorrect Git URI, DNS/network issues, credentials, or read permissions |
| HTTP 404 or no property sources | Incorrect application, profile, label, or `search-paths` |
| Server returns stale configuration | Label points to an unexpected branch/tag/commit or the local repository copy has not updated as configured |
| Client cannot connect | Incorrect host/port, firewall, TLS, authentication, or server not yet ready |
| Client receives configuration but application uses a different value | Another property source has higher precedence in the Spring `Environment` |

To isolate the issue, first check the server startup logs and repository clone status. Next, call the endpoint directly with the exact application, profile, and label. Only when the server's response is correct should you move on to inspecting the Config Client, property source ordering, and bean binding.

## 8. Securing Config Server in Deployment Environments

Config Server can serve internal URLs, connection details, and some sensitive data to multiple services. Therefore, both access paths must be protected: from the server to Git and from clients to the server.

- Use TLS for HTTP endpoints and authenticate clients according to system requirements.
- Restrict which networks can access Config Server; do not expose configuration endpoints to the public Internet without proper protection layers.
- Use Git credentials with read-only access to the necessary repository and store credentials in a secret manager.
- Do not log tokens, passwords, or secret values, and do not include them in configuration examples.
- Review changes in the repository, protect release branches/tags, and record the deployed revision.
- Enable only necessary diagnostic endpoints; protect Actuator and any endpoints that could expose configuration.

When secret configuration is needed, use Spring Cloud Config's encryption mechanism or integrate a secret manager according to organizational policy. Do not treat a private Git repository as automatically safe for storing plaintext passwords.

## 9. Summary of the Initialization Process

1. Create a Spring Boot application and import a compatible Spring Cloud BOM.
2. Add the `spring-cloud-config-server` dependency.
3. Enable `@EnableConfigServer` on the application class.
4. Configure `server.port`, Git URI, default label, and search paths if needed.
5. Supply credentials via a secret manager or environment variables; do not write secrets into source code.
6. Start the server and check the repository clone logs.
7. Call the `/{application}/{profile}/{label}` endpoint to verify `Environment` and `propertySources`.
8. Secure the endpoints before connecting Config Clients in shared or production environments.

Once Config Server starts properly and serves configuration from Git, the centralized configuration distribution foundation is ready for Config Client integration. From here, each application can select configuration by service name, profile, and revision managed by the team.
