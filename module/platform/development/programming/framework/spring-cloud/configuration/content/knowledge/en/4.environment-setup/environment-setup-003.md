# Adding the Right Starters for Config Server, Config Client, and Actuator

A Spring Cloud Config system typically has at least two types of applications: an application that serves centralized configuration and applications that consume that configuration to run. Spring Cloud provides a dedicated dependency for each role. Spring Boot Actuator adds endpoints for health checks and operations. Choosing the right dependencies ensures each application has exactly the capabilities it needs, reduces unnecessary dependencies, and avoids confusion between starters.

In this lesson, we configure three main dependencies:

- `spring-cloud-config-server` for the Config Server application.
- `spring-cloud-starter-config` for the Config Client application.
- `spring-boot-starter-actuator` for an application that needs management and monitoring endpoints.

Actuator is an independent dependency that can be added to the server, the client, or both depending on operational needs. It does not replace Config Server or Config Client.

## Learning Objectives

After this lesson, you can:

- Distinguish between the dependencies for Config Server, Config Client, and Actuator.
- Manage Spring Cloud versions using a BOM compatible with Spring Boot.
- Declare dependencies in Maven or Gradle.
- Create minimal configuration so Config Server reads a Git repository and Config Client connects to the server.
- Selectively enable Actuator endpoints and understand the risks of exposing management endpoints.
- Inspect the dependency tree to detect missing or conflicting library versions.

## Choosing the Right Dependency by Role

| Application | Dependency | Purpose |
|---|---|---|
| Config Server | `org.springframework.cloud:spring-cloud-config-server` | Enables the configuration distribution API and backends such as Git |
| Config Client | `org.springframework.cloud:spring-cloud-starter-config` | Client integration to fetch configuration from Config Server |
| Server or Client needing monitoring/management | `org.springframework.boot:spring-boot-starter-actuator` | Provides endpoints such as health, info, and enabled management endpoints |

The two Config dependencies serve different roles. The server uses the `spring-cloud-config-server` artifact; the client uses the `spring-cloud-starter-config` starter. Do not add both to every application out of habit. Only the application responsible for serving configuration needs the server dependency; each application that needs to fetch remote configuration needs the client dependency.

`spring-boot-starter-actuator` belongs to Spring Boot, not to Spring Cloud Config starters. It can be added to Config Server to check the health of the central service, and to Config Client to observe or trigger supported operational actions. If an application does not need Actuator endpoints, adding this dependency is not required.

## Managing Versions with the Spring Cloud BOM

Spring Cloud libraries are released in release trains. The release train version must be compatible with the Spring Boot version in use. Consult the official Spring Cloud compatibility table before choosing a value for `spring-cloud.version`; do not pick an arbitrary latest version separately for Config Server or Config Client.

With Maven, you can import the BOM in the `dependencyManagement` section of the parent project or each standalone project:

```xml
<properties>
    <spring-cloud.version>YOUR_COMPATIBLE_SPRING_CLOUD_TRAIN</spring-cloud.version>
</properties>

<dependencyManagement>
    <dependencies>
        <dependency>
            <groupId>org.springframework.cloud</groupId>
            <artifactId>spring-cloud-dependencies</artifactId>
            <version>${spring-cloud.version}</version>
            <type>pom</type>
            <scope>import</scope>
        </dependency>
    </dependencies>
</dependencyManagement>
```

`YOUR_COMPATIBLE_SPRING_CLOUD_TRAIN` is a placeholder: replace it with a release train version confirmed compatible with your project's Spring Boot version. If the parent project already imports the BOM, child modules share that dependency management and do not need to import it repeatedly.

### Dependencies for Config Server

In the module implementing Config Server, declare:

```xml
<dependencies>
    <dependency>
        <groupId>org.springframework.cloud</groupId>
        <artifactId>spring-cloud-config-server</artifactId>
    </dependency>

    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-actuator</artifactId>
    </dependency>
</dependencies>
```

If the server only needs to serve configuration and does not use Actuator endpoints yet, you can omit the Actuator dependency. In real operations, a server health check is usually useful for load balancers and monitoring systems.

### Dependencies for Config Client

In each application module that needs to fetch remote configuration, declare:

```xml
<dependencies>
    <dependency>
        <groupId>org.springframework.cloud</groupId>
        <artifactId>spring-cloud-starter-config</artifactId>
    </dependency>

    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-actuator</artifactId>
    </dependency>
</dependencies>
```

If the client does not need Actuator endpoints, you can omit the second dependency. The client can still fetch configuration at startup via the Config Data API without Actuator.

## Declaring Dependencies with Gradle

With Gradle, import the Spring Cloud BOM as a platform so Spring Cloud dependencies receive synchronized versions. The example below uses Groovy DSL for the Config Server module:

```groovy
ext {
    set('springCloudVersion', 'YOUR_COMPATIBLE_SPRING_CLOUD_TRAIN')
}

dependencies {
    implementation platform("org.springframework.cloud:spring-cloud-dependencies:${springCloudVersion}")
    implementation 'org.springframework.cloud:spring-cloud-config-server'
    implementation 'org.springframework.boot:spring-boot-starter-actuator'
}
```

In the Config Client module, keep the BOM and replace the Config Server dependency with the client starter:

```groovy
dependencies {
    implementation platform("org.springframework.cloud:spring-cloud-dependencies:${springCloudVersion}")
    implementation 'org.springframework.cloud:spring-cloud-starter-config'
    implementation 'org.springframework.boot:spring-boot-starter-actuator'
}
```

Replace the placeholder value with the appropriate release train. If the project already manages the BOM in a plugin or higher-level dependency management configuration, follow the existing version management approach instead of declaring the platform multiple times per module.

## Setting Up the Config Server Application

After adding the server dependency, annotate the application class with `@EnableConfigServer`:

```java
@SpringBootApplication
@EnableConfigServer
public class ConfigServerApplication {
    public static void main(String[] args) {
        SpringApplication.run(ConfigServerApplication.class, args);
    }
}
```

Example server configuration using Git as the backend:

```yaml
# config-server/src/main/resources/application.yml
server:
  port: 8888

spring:
  application:
    name: config-server
  cloud:
    config:
      server:
        git:
          uri: https://git.example.com/platform/config-repo.git
```

Config Server will read the specified repository and serve configuration by application, profile, and label. If the repository is private, configure credentials using secrets or your deployment environment's secure mechanism. Do not commit usernames, passwords, tokens, or private keys to public configuration files.

The server dependency provides Config Server capabilities; the `@EnableConfigServer` annotation activates the server in the application. Without the annotation, adding the dependency does not automatically turn a Spring Boot application into a Config Server.

## Setting Up the Config Client Application

After adding `spring-cloud-starter-config`, declare the application name and Config Server address in the client configuration. For Spring Boot using the Config Data API, use `spring.config.import`:

```yaml
# order-service/src/main/resources/application.yml
spring:
  application:
    name: order-service
  config:
    import: "optional:configserver:http://localhost:8888"
```

The name `order-service` is used by Config Server to select the corresponding configuration. The active profile and label can further determine the environment variant and configuration version.

The `optional:` prefix allows the client to continue starting up if Config Server is unreachable when loading configuration. This is suitable when remote configuration is optional or the application has safe defaults. If the application strictly requires central configuration to function properly, omit `optional:` so connection failures surface immediately at startup.

In legacy systems using the bootstrap context, the declaration may differ and may require `spring-cloud-starter-bootstrap`. Do not add the bootstrap dependency simply because you are using Config Client with the Config Data API; follow the initialization mechanism supported by your project's Spring Boot/Spring Cloud versions.

## Adding Actuator and Enabling Required Endpoints

Actuator provides operational endpoints. For example, `health` helps monitoring systems check application status; `info` can display build or version information if the application has configured the corresponding data. When using Spring Cloud Config Client, the `refresh` endpoint can be used to ask the client to refresh configuration in models that support refresh.

Example basic configuration:

```yaml
management:
  endpoints:
    web:
      exposure:
        include: health,info
  endpoint:
    health:
      show-details: when_authorized
```

Spring Boot exposes only a limited set of endpoints over HTTP by default; explicitly list the endpoints you actually need. If your operational workflow requires triggering refresh over HTTP, you can add `refresh` to the exposure list:

```yaml
management:
  endpoints:
    web:
      exposure:
        include: health,info,refresh
```

The refresh endpoint can change the configuration currently used by the application. Protect the endpoint with authentication and authorization, restrict access via internal networks or a dedicated management port, and allow only authorized operators or operational systems to invoke it. Do not broadly expose sensitive endpoints such as `env`, `configprops`, `heapdump`, `threaddump`, or `beans`; they can leak internal details or configuration data.

If using Spring Cloud Bus to broadcast refresh notifications across multiple instances, you must add the Bus dependency corresponding to your broker (such as AMQP or Kafka) and configure the broker. That is a separate extension; `spring-boot-starter-actuator` does not provide a broker or broadcast mechanism on its own.

## Verifying Dependencies and Configuration

After editing the build file, inspect the dependency tree to make sure the module received the right artifacts and has no conflicting versions.

With Maven:

```bash
mvn dependency:tree -Dincludes=org.springframework.cloud,org.springframework.boot:spring-boot-starter-actuator
```

With Gradle:

```bash
./gradlew dependencies --configuration runtimeClasspath
```

Checkpoints:

- The Config Server module has `spring-cloud-config-server` and the application class has `@EnableConfigServer`.
- The Config Client module has `spring-cloud-starter-config` and `spring.config.import` pointing to the correct server address.
- Only modules that require operational endpoints add `spring-boot-starter-actuator`.
- The Spring Cloud BOM is compatible with Spring Boot; no individual versions are declared that cause release train drift.
- Config Server reads the configuration repository and Config Client receives configuration for the expected application name/profile.
- Required Actuator endpoints work and are protected according to access policy.

When testing via HTTP, you can call the server's configuration endpoint, for example `GET http://localhost:8888/order-service/default`. If Actuator is installed and the health endpoint is exposed, check `GET http://localhost:8888/actuator/health` on the server or the corresponding path on the client. Paths and access permissions may vary based on `management.server.port`, `management.endpoints.web.base-path`, and the application's security configuration.

## Common Dependency Configuration Errors

| Symptom | Possible Cause | Resolution |
|---|---|---|
| `@EnableConfigServer` is not recognized | Missing `spring-cloud-config-server` or incorrect BOM | Add the server dependency and inspect the dependency tree |
| Client fails to load configuration | Missing `spring-cloud-starter-config`, wrong URL, or missing `spring.config.import` | Check the dependency, Config Server address, and application name |
| Application fails at startup saying Config Server cannot be found | Mandatory import used while server is not ready or address is wrong | Check network, readiness, and `optional` policy |
| `/actuator/health` is unavailable over HTTP | Missing Actuator or endpoint is not exposed/base path changed | Add the starter if needed and check management configuration |
| Cannot call `/actuator/refresh` | Missing refresh support, endpoint not exposed, or blocked by security | Check Spring Cloud dependency, Actuator, exposure, and access permissions |
| Library compatibility error or `NoSuchMethodError` | Incompatible Spring Boot and Spring Cloud release train or overridden dependency | Use the compatibility matrix and remove unnecessary version overrides |

Do not resolve compatibility errors by upgrading a single Spring Cloud dependency while leaving the rest on an older release train. First identify the Spring Boot version, select the matching BOM, and let the BOM manage the related Spring Cloud modules.

## Conclusion

Properly setting up Spring Cloud Config starts with matching the right dependency to the right role: Config Server uses `spring-cloud-config-server`, Config Client uses `spring-cloud-starter-config`, and management and monitoring endpoints come from `spring-boot-starter-actuator`. The Spring Cloud BOM keeps Cloud dependencies aligned with the Spring Boot version.

After declaring dependencies, enable `@EnableConfigServer` on the server, configure `spring.config.import` on the client, and expose only the Actuator endpoints that are genuinely needed. Verifying the dependency tree, Config Server reachability, and protection policies for management endpoints keeps the environment stable and easy to operate.
