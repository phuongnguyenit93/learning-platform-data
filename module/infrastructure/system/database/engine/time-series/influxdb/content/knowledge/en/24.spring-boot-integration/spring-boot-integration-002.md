# Declaring Typed Configuration and Loading Secrets from the Environment

> **Chapter:** Spring Boot Integration  
> **Module:** DATABASE_ENGINE_TIME_SERIES_INFLUXDB  
> **Scope:** Organizing InfluxDB configuration into a typed bean using @ConfigurationProperties, validating configuration at startup, and loading tokens from the environment or a configuration tree mounted by the deployment platform. The client examples illustrate the InfluxDB 2.x Java client; the final section distinguishes configuration across InfluxDB generations.

## 1. Why Is Typed Configuration Needed?

A Spring Boot application typically runs across multiple environments: developer workstation, testing, staging, and production. Each environment may use a different InfluxDB server, organization, bucket, and token. If the URL or token is hardcoded in source code, every environment change requires editing code or building a new artifact.

Spring Boot provides externalized configuration so the same application binary can receive values from:

- application.yaml or application.properties.
- External configuration files outside the JAR.
- Environment variables supplied by the shell, container, or deployment platform.
- Java system properties and command-line arguments.
- Configuration trees mounted from Kubernetes Secrets, Docker secrets, or other deployment systems.
- Config data integrations from secret management systems, such as Spring Cloud Vault.

@ConfigurationProperties groups related values into a typed Java object. Consequently, the application can validate the URL, token, organization, bucket, and timeouts before creating the InfluxDB client.

This lesson addresses three tasks:

1. Declaring a structured, strongly typed InfluxDB configuration group.
2. Enforcing valid values so the application fails fast when configuration is invalid or missing.
3. Loading secrets from the environment or mounted secret files without putting tokens into Git or the JAR.

After this lesson, learners can:

- Distinguish @ConfigurationProperties, @Value, and Environment.
- Declare an InfluxDB configuration POJO with @ConfigurationProperties.
- Enable binding with @ConfigurationPropertiesScan or @EnableConfigurationProperties.
- Use Jakarta Bean Validation to validate configuration.
- Understand relaxed binding and environment variable renaming rules.
- Know which configuration source overrides which.
- Load tokens from environment variables or configtree.
- Create an InfluxDB client bean from validated configuration.
- Manage tokens, rotation, and client lifecycle in the Spring context.
- Test configuration without writing real data to the database.

## 2. Configuration Flow from Environment to InfluxDB Client

Individual services should not read environment variables or create clients on their own. A clear configuration flow centralizes validation, security, and lifecycle management.

~~~mermaid
flowchart TD
    A["application.yaml / profile config"] --> E["Spring Environment"]
    B["Environment variables"] --> E
    C["Mounted secrets / configtree"] --> E
    D["System properties / command line"] --> E
    E --> F["Configuration Binder"]
    F --> G["InfluxProperties"]
    G --> H{"Bean Validation"}
    H -->|Valid| I["InfluxDBClient bean"]
    H -->|Invalid| J["Application startup fails"]
    I --> K["Service beans"]
    K --> L["InfluxDB API"]
~~~

| Component | Responsibility |
| --- | --- |
| Property source | Supplies values from files, environment, or secret mounts |
| Environment | Merges configuration sources according to precedence rules |
| Binder | Converts key/value pairs into properties on a Java object |
| InfluxProperties | Describes InfluxDB configuration using Java types |
| Bean Validation | Rejects missing or invalid configuration |
| InfluxDBClient bean | Creates and manages the shared client in the Spring context |
| Service | Uses the injected client to execute business operations |

If validation fails, Spring does not complete the ApplicationContext. This is the desired behavior for mandatory connection settings: services should not start when the URL or token is missing.

## 3. Version Scope and Dependencies

The examples in this lesson use common APIs from Spring Boot 3.5.x/4.0.x and InfluxDB 2.x Java client 8.x. Spring Boot 3.x and 4.x use the jakarta.validation namespace; do not mix in javax.validation imports from legacy Spring Boot applications.

For the InfluxDB 2.x Java client, reference dependency:

~~~xml
<dependency>
    <groupId>com.influxdb</groupId>
    <artifactId>influxdb-client-java</artifactId>
    <version>8.0.0</version>
</dependency>
~~~

Add the validation starter from the matching Spring Boot BOM:

~~~xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-validation</artifactId>
</dependency>
~~~

If the project needs configuration suggestions and IDE autocomplete, add the configuration processor as optional:

~~~xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-configuration-processor</artifactId>
    <optional>true</optional>
</dependency>
~~~

Do not add explicit versions to Spring Boot dependencies if the project already uses spring-boot-starter-parent or the spring-boot-dependencies BOM. Let the application's BOM manage aligned versions. Pin the InfluxDB Java client version to a release tested with the project's JDK.

spring-boot-starter-validation provides the Jakarta Bean Validation implementation for constraints such as @NotBlank, @Min, @Max, and @AssertTrue. Declaring annotations without a validation implementation on the classpath will not enforce the constraints as intended.

## 4. Declaring application.yaml Without Real Tokens

A baseline configuration file can set default URL, organization, bucket, and timeouts. The token is referenced from an environment variable:

~~~yaml
app:
  influx:
    url: ${INFLUX_URL:http://localhost:8086}
    org: ${INFLUX_ORG:factory-ops}
    bucket: ${INFLUX_BUCKET:factory-raw}
    token: ${INFLUX_TOKEN:}
    connect-timeout-ms: ${INFLUX_CONNECT_TIMEOUT_MS:5000}
    read-timeout-ms: ${INFLUX_READ_TIMEOUT_MS:30000}
    write-timeout-ms: ${INFLUX_WRITE_TIMEOUT_MS:10000}
~~~

Explanation:

- app.influx is an application-defined prefix, not a mandatory property namespace from InfluxData.
- url is the InfluxDB 2.x base URL, such as http://localhost:8086 or an InfluxDB Cloud HTTPS URL.
- org is the organization name.
- bucket is the default bucket for writes.
- token is read from INFLUX_TOKEN; the default value is empty so Bean Validation catches a missing token.
- The timeouts are in milliseconds and are converted into HTTP client timeouts.

The default values in the example are solely for local environments. Production must supply the URL, organization, bucket, and token of the target environment. Never put real tokens into application.yaml, including files named application-prod.yaml.

If you prefer not to use placeholders in YAML, properties can be bound directly from environment variables using relaxed binding rules described later.

## 5. Creating the Typed InfluxProperties Class

Instead of scattering multiple @Value annotations across services, create a single class describing connection configuration.

~~~java
package com.example.telemetry.config;

import java.net.URI;

import jakarta.validation.constraints.AssertTrue;
import jakarta.validation.constraints.Max;
import jakarta.validation.constraints.Min;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotNull;

import org.springframework.boot.context.properties.ConfigurationProperties;
import org.springframework.validation.annotation.Validated;

@ConfigurationProperties(prefix = "app.influx")
@Validated
public class InfluxProperties {

    @NotNull
    private URI url;

    @NotBlank
    private String token;

    @NotBlank
    private String org;

    @NotBlank
    private String bucket;

    @Min(1)
    @Max(120000)
    private long connectTimeoutMs = 5000;

    @Min(1)
    @Max(300000)
    private long readTimeoutMs = 30000;

    @Min(1)
    @Max(300000)
    private long writeTimeoutMs = 10000;

    @AssertTrue(message =
        "app.influx.url must be an absolute http(s) URL without user info")
    public boolean isUrlSupported() {
        if (url == null) {
            return true;
        }

        String scheme = url.getScheme();
        boolean supportedScheme =
            "http".equalsIgnoreCase(scheme)
                || "https".equalsIgnoreCase(scheme);

        return url.isAbsolute()
            && url.getHost() != null
            && url.getUserInfo() == null
            && supportedScheme;
    }

    public URI getUrl() {
        return url;
    }

    public void setUrl(URI url) {
        this.url = url;
    }

    public String getToken() {
        return token;
    }

    public void setToken(String token) {
        this.token = token;
    }

    public String getOrg() {
        return org;
    }

    public void setOrg(String org) {
        this.org = org;
    }

    public String getBucket() {
        return bucket;
    }

    public void setBucket(String bucket) {
        this.bucket = bucket;
    }

    public long getConnectTimeoutMs() {
        return connectTimeoutMs;
    }

    public void setConnectTimeoutMs(long connectTimeoutMs) {
        this.connectTimeoutMs = connectTimeoutMs;
    }

    public long getReadTimeoutMs() {
        return readTimeoutMs;
    }

    public void setReadTimeoutMs(long readTimeoutMs) {
        this.readTimeoutMs = readTimeoutMs;
    }

    public long getWriteTimeoutMs() {
        return writeTimeoutMs;
    }

    public void setWriteTimeoutMs(long writeTimeoutMs) {
        this.writeTimeoutMs = writeTimeoutMs;
    }
}
~~~

### 5.1. Why Use Each Data Type?

| Property | Java Type | Reason |
| --- | --- | --- |
| url | URI | Allows validating scheme, host, and user info |
| token | String | Binder receives the secret from multiple property sources; converted to char[] when creating the client |
| org | String | Organization name |
| bucket | String | Bucket name |
| connectTimeoutMs | long | Numeric value, can enforce min/max bounds |
| readTimeoutMs | long | Numeric value, can enforce min/max bounds |
| writeTimeoutMs | long | Numeric value, can enforce min/max bounds |

Using URI instead of a plain String catches URLs missing a host or containing embedded user information. Using integer types for timeouts lets the Binder convert values from YAML/environment to numbers before the application initializes the HTTP client.

### 5.2. What Does Validation Protect Against?

- @NotNull requires the URL to be present.
- @NotBlank rejects empty or whitespace-only token, organization, or bucket values.
- @Min and @Max bound timeouts within a valid operational range.
- @AssertTrue checks that the URL has an HTTP/HTTPS scheme, a host, and no embedded username/password.

isUrlSupported() returns true when url is null so the failure is reported by @NotNull on the url property; this avoids generating an extra secondary URL error when the base value is missing.

Validation here checks configuration shape. It does not prove that the server exists, the token is accepted, or the bucket actually exists on the server. Those conditions are only verified when the application calls the InfluxDB API.

## 6. Registering the ConfigurationProperties Bean

There are two common approaches. Choose one based on project structure; there is no need to enable both for the same class.

### 6.1. Automatic Scanning with ConfigurationPropertiesScan

In the application class:

~~~java
package com.example.telemetry;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.boot.context.properties.ConfigurationPropertiesScan;

@SpringBootApplication
@ConfigurationPropertiesScan
public class TelemetryApplication {

    public static void main(String[] args) {
        SpringApplication.run(TelemetryApplication.class, args);
    }
}
~~~

@ConfigurationPropertiesScan scans starting from the application class package and its subpackages. Place InfluxProperties in com.example.telemetry.config so the class is discovered.

If properties classes live outside the scanned package tree, specify packages explicitly:

~~~java
@ConfigurationPropertiesScan({
    "com.example.telemetry.config",
    "com.example.shared.config"
})
~~~

### 6.2. Explicit Registration with EnableConfigurationProperties

To register individual classes:

~~~java
@Configuration(proxyBeanMethods = false)
@EnableConfigurationProperties(InfluxProperties.class)
public class InfluxConfiguration {
}
~~~

When using this approach, @ConfigurationPropertiesScan is not needed for InfluxProperties. Explicit registration works well for small configuration modules or dedicated auto-configurations.

## 7. Creating the InfluxDB Client Bean from Validated Configuration

After Spring binds and validates InfluxProperties, create the client as a shared bean.

Example with the InfluxDB 2.x Java client:

~~~java
package com.example.telemetry.config;

import java.util.concurrent.TimeUnit;

import okhttp3.OkHttpClient;

import com.influxdb.client.InfluxDBClient;
import com.influxdb.client.InfluxDBClientFactory;
import com.influxdb.client.InfluxDBClientOptions;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
public class InfluxClientConfiguration {

    @Bean(destroyMethod = "close")
    public InfluxDBClient influxDBClient(InfluxProperties properties) {

        OkHttpClient.Builder httpClient =
            new OkHttpClient.Builder()
                .connectTimeout(
                    properties.getConnectTimeoutMs(),
                    TimeUnit.MILLISECONDS
                )
                .readTimeout(
                    properties.getReadTimeoutMs(),
                    TimeUnit.MILLISECONDS
                )
                .writeTimeout(
                    properties.getWriteTimeoutMs(),
                    TimeUnit.MILLISECONDS
                );

        InfluxDBClientOptions options =
            new InfluxDBClientOptions.Builder()
                .url(properties.getUrl().toString())
                .authenticateToken(
                    properties.getToken().toCharArray()
                )
                .org(properties.getOrg())
                .bucket(properties.getBucket())
                .okHttpClient(httpClient)
                .build();

        return InfluxDBClientFactory.create(options);
    }
}
~~~

Benefits of this registration approach:

- There is a single place where the client is created.
- All services receive the same configured bean.
- Validation occurs before Spring constructs the client bean.
- Timeouts are configured centrally.
- Spring calls close() when the ApplicationContext closes thanks to destroyMethod.

Do not create a new client for each request or each point. The client holds HTTP resources and should be reused across the application lifecycle. If also using asynchronous WriteApi, manage and close the writer according to its lifecycle to flush pending data.

### 7.1. Injecting the Client into a Service

~~~java
import com.influxdb.client.InfluxDBClient;
import org.springframework.stereotype.Service;

@Service
public class SensorMetricsService {

    private final InfluxDBClient influxDBClient;

    public SensorMetricsService(InfluxDBClient influxDBClient) {
        this.influxDBClient = influxDBClient;
    }
}
~~~

This example only illustrates constructor injection and lifecycle. It does not prove the token has write permission or that the server is reachable; verifying live connectivity requires executing a controlled test query/write.

## 8. Why Use ConfigurationProperties Instead of Multiple @Value Annotations?

@Value fits when a bean needs one or two simple values. When there is a group of related settings, @ConfigurationProperties is easier to maintain.

| Criterion | @Value | @ConfigurationProperties |
| --- | --- | --- |
| Single property | Suitable | Usable but slightly verbose |
| Structured property group | Hard to group | Natural |
| Relaxed binding | More limited support | Full support |
| Object-level validation | Not built-in at group level | Combines @Validated and Jakarta Validation |
| Metadata/autocomplete | No | Can generate metadata |
| Unit testability | Requires testing each consuming bean | Can test the properties bean directly |
| Nested properties | Often requires many placeholders | Supports nested objects |

There is no need to replace every @Value in the application. Choose @ConfigurationProperties for application-defined configuration with multiple fields that require validation.

## 9. Relaxed Binding and Environment Variable Names

Spring Boot allows multiple ways of writing property names that map to the same Java property. With prefix app.influx, the canonical property names are:

~~~text
app.influx.url
app.influx.org
app.influx.bucket
app.influx.token
~~~

The corresponding direct environment variable names are:

| Property key | Environment variable |
| --- | --- |
| app.influx.url | APP_INFLUX_URL |
| app.influx.org | APP_INFLUX_ORG |
| app.influx.bucket | APP_INFLUX_BUCKET |
| app.influx.token | APP_INFLUX_TOKEN |

Rules to convert a canonical property name into an environment variable:

1. Replace dots with underscores.
2. Remove dashes.
3. Convert everything to uppercase.

For example, the property app.influx.connect-timeout-ms converts directly to APP_INFLUX_CONNECTTIMEOUTMS, not APP_INFLUX_CONNECT_TIMEOUT_MS.

In the YAML earlier, we used the placeholder ${INFLUX_CONNECT_TIMEOUT_MS:5000}. With that approach, the environment variable name is chosen by the author of the placeholder, so readable separators can be kept. Distinguish placeholder variable names from names inferred automatically by the Binder.

### 9.1. Direct Configuration via Environment

If you do not declare placeholders for each field in YAML, you can bind directly:

~~~bash
export APP_INFLUX_URL="https://influx.example.internal:8086"
export APP_INFLUX_ORG="factory-ops"
export APP_INFLUX_BUCKET="factory-raw"
export APP_INFLUX_TOKEN="replace-with-a-scoped-token"
export APP_INFLUX_CONNECTTIMEOUTMS="5000"
export APP_INFLUX_READTIMEOUTMS="30000"
export APP_INFLUX_WRITETIMEOUTMS="10000"
~~~

The Binder converts numeric values to long. If a value is not a number or falls outside validation bounds, the ApplicationContext fails to start.

On Windows PowerShell, declaring environment variables for the current process:

~~~powershell
$env:APP_INFLUX_URL = "http://localhost:8086"
$env:APP_INFLUX_ORG = "factory-ops"
$env:APP_INFLUX_BUCKET = "factory-raw"
$env:APP_INFLUX_TOKEN = "<SCOPED_TOKEN>"
~~~

Do not place real tokens into committed or widely shared scripts. Shell configuration only exists for the scope of the process/shell; production secret delivery should be managed by the deployment platform.

## 10. Configuration Sources and Precedence Order

Spring Boot merges multiple property sources into the Environment. When the same property is declared in multiple sources, the higher-precedence source determines the final value.

Important sources, ordered from lowest to highest precedence:

| Relative Level | Source | Example |
| --- | --- | --- |
| Low | Default properties | SpringApplication.setDefaultProperties() |
| | Config data files | application.yaml, application-prod.yaml |
| | OS environment variables | APP_INFLUX_URL |
| | Java system properties | -Dapp.influx.url=... |
| High | SPRING_APPLICATION_JSON | JSON in environment/system property |
| Higher | Command-line arguments | --app.influx.url=... |

The full order also includes sources such as @PropertySource, JNDI, servlet parameters, and test property sources. The table above focuses on sources commonly seen in service applications.

Example:
- application.yaml sets the local URL.
- Deployment sets APP_INFLUX_URL to the staging URL.
- JVM argument -Dapp.influx.url=... can override the environment.
- Command-line argument --app.influx.url=... can override all of the above.

Do not use command-line arguments to pass production tokens. Command lines can appear in process listings, shell history, deployment system logs, or diagnostic tools.

### 10.1. Do Not Confuse Precedence with Profiles

application-prod.yaml is a profile-specific config data file. It is loaded when the prod profile is active and can override non-profile configuration. Environment variables have higher precedence than config data.

Therefore, if application-prod.yaml has the production URL but APP_INFLUX_URL still points to staging, the environment variable can cause the application to connect to staging. When investigating a wrong-environment issue, inspect the resolved value in Environment and which source supplied it.

## 11. Using Profiles for Non-Sensitive Configuration

Values can be separated by environment.

application.yaml:

~~~yaml
app:
  influx:
    url: ${INFLUX_URL:http://localhost:8086}
    org: ${INFLUX_ORG:dev-org}
    bucket: ${INFLUX_BUCKET:dev-raw}
    token: ${INFLUX_TOKEN:}
    connect-timeout-ms: 5000
    read-timeout-ms: 30000
    write-timeout-ms: 10000
~~~

application-prod.yaml:

~~~yaml
app:
  influx:
    url: https://influx.production.example:8086
    org: production-ops
    bucket: metrics-raw
~~~

Activating the profile:

~~~bash
export SPRING_PROFILES_ACTIVE=prod
~~~

Profile files should contain non-sensitive endpoints and resource names if organizational policy permits. Production tokens should still come from a dedicated secret source. Never create application-prod.yaml containing tokens and commit it to the repository.

Profiles are a way to select configuration by environment, not a security mechanism. Anyone with read access to the JAR or config files can still read secrets stored directly inside them.

## 12. Loading Tokens from Environment Variables

For containers or VMs, the deployment platform can inject environment variables:

~~~text
INFLUX_URL=https://influx.production.example:8086
INFLUX_ORG=production-ops
INFLUX_BUCKET=metrics-raw
INFLUX_TOKEN=<SECRET_INJECTED_AT_RUNTIME>
~~~

With YAML using placeholders, INFLUX_TOKEN is substituted into app.influx.token. With direct relaxed binding, use APP_INFLUX_TOKEN.

Advantages:
- No need to modify or rebuild the JAR when rotating tokens.
- The same artifact can run across multiple environments.
- Container/orchestrator platforms can manage values per deployment.

Limitations:
- Environment variables may be readable by processes or users with runtime control.
- Some tools may display environment variables in diagnostics.
- Updating a secret on the platform does not automatically change values already bound in a running Spring ApplicationContext.

Environment variables are a common configuration delivery method, but not a secret manager by themselves. For production, use the platform's secrets mechanism to supply values and restrict read access.

## 13. Loading File-Based Secrets with configtree

Kubernetes Secrets or Docker secrets are typically mounted as files. Spring Boot provides configtree to turn filenames and directory structures into property keys.

Example mounted directory:

~~~text
/run/secrets/
  app/
    influx/
      token
~~~

The contents of the token file contain only the InfluxDB token, with no key name or YAML wrapper.

In application-prod.yaml:

~~~yaml
spring:
  config:
    import: "configtree:/run/secrets/"

app:
  influx:
    url: https://influx.production.example:8086
    org: production-ops
    bucket: metrics-raw
    connect-timeout-ms: 5000
    read-timeout-ms: 30000
    write-timeout-ms: 10000
~~~

Spring Boot creates the property app.influx.token from the path /run/secrets/app/influx/token. InfluxProperties binds that property like any other value.

### 13.1. When to Use optional?

If the secret mount is mandatory for the application to run in production, do not add the optional: prefix. If the directory does not exist, the application stops immediately and reports a config data location error.

If the same artifact also runs locally without a secret mount, you can use a separate profile or optional import:

~~~yaml
spring:
  config:
    import: "optional:configtree:/run/secrets/"
~~~

However, optional: only ignores a missing location error. It does not make the token optional. @NotBlank will still cause the application to fail if no token is provided by another source.

### 13.2. Separating Regular Config and Secrets

Multiple files can be mounted:

~~~text
/run/secrets/
  app/
    influx/
      token
  external/
    api-key
~~~

Each path creates the corresponding property:
- app.influx.token
- external.api-key

Regular settings such as URL, bucket, and timeouts can live in application-prod.yaml or a ConfigMap. The token lives in the Secret mount. This separation ensures someone administering endpoints does not necessarily have permission to read tokens.

## 14. Secret Manager Integration

Spring Boot does not automatically encrypt/decrypt all properties with a built-in encryption mechanism. If your organization uses a centralized secret management system, use the appropriate integration instead of writing custom encryption algorithms inside @ConfigurationProperties.

For example, with HashiCorp Vault, Spring Cloud Vault can bring secrets into the Spring Environment via Config Data integration. When properly configured, InfluxProperties still binds normally; the Java class does not need to know whether the secret came from the environment, configtree, or Vault.

Principles:
- Use an organization-supported secret manager.
- Issue InfluxDB tokens with least privilege.
- Restrict secret read access by workload/service account.
- Do not log secrets or include them in exception messages.
- Track token rotation and expiration.
- Do not confuse Base64-encoding a secret with cryptographic encryption.

Base64 is only encoding; it does not protect a secret from anyone who can read the value.

## 15. Failing Fast on Missing or Invalid Configuration

For mandatory properties, do not provide fake defaults for production. An empty token must stop the application at startup rather than waiting until the first request hits a 401.

| Value | Expected Outcome |
| --- | --- |
| app.influx.token missing | @NotBlank causes validation to fail |
| app.influx.org empty | @NotBlank causes validation to fail |
| app.influx.bucket empty | @NotBlank causes validation to fail |
| URL is ftp://host | @AssertTrue rejects the scheme |
| URL has no host | @AssertTrue rejects the URL |
| Timeout equals 0 | @Min(1) rejects it |
| Timeout exceeds limit | @Max rejects it |
| Timeout contains letters that cannot convert to number | Binder reports a binding error |

Fail fast does not mean querying InfluxDB right when the ApplicationContext creates the bean. The factory can construct the client without performing a network request. If a real readiness check is needed, build a separate health indicator or startup check with clear timeouts and retry policies; do not mix network availability with configuration validation.

## 16. Testing ConfigurationProperties

You can test binding with Spring test properties without a real token or production database.

Example of a test starting the context with dummy values:

~~~java
package com.example.telemetry.config;

import static org.junit.jupiter.api.Assertions.assertEquals;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;

@SpringBootTest(properties = {
    "app.influx.url=http://localhost:8086",
    "app.influx.org=test-org",
    "app.influx.bucket=test-bucket",
    "app.influx.token=test-token",
    "app.influx.connect-timeout-ms=1000",
    "app.influx.read-timeout-ms=2000",
    "app.influx.write-timeout-ms=2000"
})
class InfluxPropertiesTest {

    @Autowired
    private InfluxProperties properties;

    @Test
    void bindsInfluxConfiguration() {
        assertEquals("test-org", properties.getOrg());
        assertEquals("test-bucket", properties.getBucket());
        assertEquals(1000, properties.getConnectTimeoutMs());
    }
}
~~~

The test needs JUnit Jupiter and Spring Boot Test imports per the project's BOM. If the test only verifies binding, there is no need to call InfluxDB write or query operations.

### 16.1. Testing Validation Failure

Another test can use ApplicationContextRunner or a context test with an empty token to confirm startup fails. The goal is to verify that the error message pinpoints the invalid property without printing the token value.

Do not use production tokens in tests. Do not run configuration tests by calling real write endpoints against a shared bucket.

### 16.2. Testing Configuration Sources

When verifying precedence, supply two different values:
- application.yaml: app.influx.org=file-org
- Environment: APP_INFLUX_ORG=env-org

The bound value must be env-org. Unset the environment variable after the test to avoid affecting subsequent local runs.

## 17. Inspecting Configuration Without Exposing Secrets

Actuator provides diagnostic endpoints such as env and configprops to inspect property sources and binding results. These endpoints can be useful when investigating why a URL or bucket is incorrect.

However:
- Do not expose env or configprops publicly.
- Only enable required endpoints on an administrative network.
- Verify sanitization for sensitive properties, especially custom token keys.
- Do not copy full diagnostic outputs into tickets or logs if they could contain sensitive information.
- Do not print the InfluxProperties object via toString() if it has a token field.

A common security mistake is using Lombok @Data on a properties class containing a token. @Data generates toString() automatically and can print the token. If using Lombok, exclude the token field from toString() with @ToString.Exclude, or implement toString() manually with only non-sensitive information.

## 18. Token Rotation and Client Lifecycle

When a token is rotated:

1. Create a new token with equivalent or narrower permissions.
2. Update the secret in the deployment environment.
3. Restart the instance or use a designed client refresh/recreate mechanism.
4. Verify writes/queries with the new token.
5. Revoke the old token after instances have switched over.

@ConfigurationProperties are bound to objects during ApplicationContext startup. Changing an environment variable inside a running container does not automatically update bound objects or replace the token inside an already created client.

With standard setups, a rolling restart is a simple way for each instance to pick up the new secret and create a new client. If the system requires hot rotation without restart, you must design bean/lifecycle support to swap the client safely; do not merely edit a secret file and assume the existing client reloads it.

Do not close a singleton client when a single request finishes. Spring manages the bean and invokes the destroy method when the context closes. When replacing a client at runtime, prevent new requests from using the old instance before closing it.

## 19. Configuration Differences by InfluxDB Generation

The bean example in section 7 uses the InfluxDB 2.x Java client and the parameter set URL, token, organization, and bucket.

| Server | Configuration Group to Bind | Client |
| --- | --- | --- |
| InfluxDB 1.x native | URL, username, password, database, retention policy | org.influxdb:influxdb-java |
| InfluxDB 1.8 v2 compatibility API | URL, compatibility token, database/RP mapping per API | com.influxdb:influxdb-client-java with createV1() or appropriate compatibility API |
| InfluxDB 2.x | URL, API token, organization, bucket | com.influxdb:influxdb-client-java |
| InfluxDB 3.x | Host, database token, database | com.influxdb:influxdb3-java |

If a module uses InfluxDB 3, create a dedicated properties class, such as prefix app.influx3, with host, database, and database-token; the bean uses the v3 Java client's factory/API. Do not just change the URL in a v2 bean while keeping org, bucket, and InfluxDBClientFactory.create() and assume compatibility.

If one application needs to connect to multiple InfluxDB generations simultaneously, separate configurations by prefix and separate beans by name or qualifier. Do not use a single ambiguous properties object holding bucket, database, org, username, and multiple tokens if the values do not belong to the same connection.

## 20. Troubleshooting Spring Boot Configuration

| Symptom | Common Cause | Resolution |
| --- | --- | --- |
| Could not resolve placeholder | Required placeholder has no source | Check environment variables or add an appropriate default |
| BindException | Value cannot be converted to URI/long | Check URL and timeout formatting |
| BindValidationException | Violation of NotBlank, Min, Max, or URL validation | Read the property name in the error; fix the configuration source |
| Token is always empty | Wrong variable name or incorrect secret mount | Check placeholders and relaxed binding |
| Local URL still used in production | Environment override not injected or profile not active | Check active profile and property sources |
| Environment has token but bean misses it | Variable name does not match prefix or placeholder | Use APP_INFLUX_TOKEN for direct binding or INFLUX_TOKEN when YAML references it |
| Configtree cannot find file | Wrong mount path or directory structure | Check spring.config.import and file names |
| Token not updated after rotation | Properties/client were created at startup | Restart or implement a controlled client recreate mechanism |
| 401 after app start | Invalid, expired, or wrong-cluster token | Verify credentials against the server |
| 403 on write | Token lacks Write permission on bucket | Grant the proper scope; do not grant global admin |
| Client uses wrong bucket | Profile/env overrides default value | Check resolved value of app.influx.bucket |
| Secret appears in logs | Logging full properties object or request | Exclude secrets from toString, logs, and diagnostics |

### 20.1. Investigation Workflow

1. Confirm SPRING_PROFILES_ACTIVE and which profile files were loaded.
2. Check environment variable names against the app.influx prefix.
3. Check whether placeholders have empty defaults or are mandatory.
4. Confirm configtree path and mounted secret files.
5. Read the Binder/Bean Validation error to identify the specific property.
6. Verify URL, organization, and bucket without printing the token.
7. Verify the token has Read/Write permission on the right bucket.
8. If the token was recently rotated, confirm instances created a new client.
9. Only after configuration is valid, check network/TLS and the InfluxDB API.

## 21. Practice Exercises with Answers

**Exercise 1 — Declaring prefix.** With an InfluxProperties class annotated with @ConfigurationProperties(prefix = "app.influx"), what is the canonical name of the URL property?

**Answer:** app.influx.url.

**Exercise 2 — Relaxed binding.** Which environment variable binds directly to app.influx.bucket?

**Answer:** APP_INFLUX_BUCKET.

**Exercise 3 — Validation.** Why does token use @NotBlank instead of only @NotNull?

**Answer:** @NotNull still accepts empty strings or whitespace-only strings; @NotBlank rejects both.

**Exercise 4 — Timeout.** Is connect-timeout-ms: 0 valid with the class in this lesson?

**Answer:** No. @Min(1) requires at least 1 millisecond.

**Exercise 5 — Config precedence.** application.yaml sets factory-ops, and the environment sets APP_INFLUX_ORG=prod-ops. Which value is bound?

**Answer:** prod-ops, because environment variables have higher precedence than config data.

**Exercise 6 — Secret file.** The file /run/secrets/app/influx/token imported via configtree:/run/secrets/ produces which property?

**Answer:** app.influx.token.

**Exercise 7 — Optional import.** Does using optional:configtree: make the required token optional?

**Answer:** No. It only allows ignoring a missing location; @NotBlank still requires the token to have a value from another source.

**Exercise 8 — Bean lifecycle.** Why is the InfluxDB client created with @Bean(destroyMethod = "close")?

**Answer:** Spring calls close() when the ApplicationContext closes, releasing HTTP client resources.

**Exercise 9 — Rotation.** Does updating an environment variable inside a running container automatically change the token in the current client bean?

**Answer:** No. Bound configuration and the already-created client do not re-read the environment automatically; a restart or controlled client-recreate mechanism is required.

**Exercise 10 — Versions.** Can the InfluxDBClientFactory.create(url, token, org, bucket) bean be used for InfluxDB 3 merely by changing the URL?

**Answer:** No. InfluxDB 3 uses a separate Java client and API, with host, database token, and database.

## 22. Pre-Deployment Checklist

| Item | Question | Acceptance Criterion |
| --- | --- | --- |
| Prefix | Is the property prefix consistent? | Uses app.influx or a standardized prefix |
| Binding | Is the class scanned/enabled? | Properties bean exists in the context |
| Types | Do URI, String, and timeouts have appropriate types? | Not leaving every value as String |
| Validation | Do required fields have constraints? | Missing token/URL causes startup failure |
| URL | Does it have a valid scheme/host? | HTTP/HTTPS only and no embedded credentials |
| Environment | Do variable names match relaxed binding? | APP_INFLUX_* maps to the right fields |
| Precedence | Are override sources known? | Not accidentally connecting to the wrong environment |
| Secret | Is the token outside Git/JAR? | Uses environment or secret manager |
| Configtree | Are mount path and file keys correct? | app.influx.token is bound |
| Permissions | Does the token have only needed permissions? | Writers/readers do not use operator tokens |
| Client bean | Is the client created once? | Services inject the shared bean |
| Lifecycle | Does the client have a destroy method? | Closed on context shutdown |
| Rotation | Is there a token replacement plan? | Controlled restart/recreate of client |
| Diagnostics | Are secrets kept unexposed? | Not logging tokens or raw toString |
| Tests | Are there binding and validation tests? | Tests use dummy tokens, do not write to production |
| Version | Does client family match server? | Not using v2 factory for v3 |

## 23. Version Scope and Key Takeaways

This lesson focuses on Spring Boot 3.5.x/4.0.x with Jakarta Validation and the InfluxDB 2.x Java client. @ConfigurationProperties, Binder, relaxed binding, configtree, and validation are Spring Boot mechanisms; the InfluxDBClientFactory example is an API of the 2.x Java client.

Key takeaways:

- application.yaml contains regular configuration and placeholders, never production tokens.
- @ConfigurationProperties groups configuration into a typed object.
- @Validated activates Bean Validation for the properties class.
- APP_INFLUX_TOKEN is the direct relaxed-binding name for app.influx.token.
- configtree turns mounted secret files into properties.
- Spring Boot does not encrypt properties automatically; use a proper secret manager.
- Changing an environment variable does not automatically update bound configuration or a running client bean.
- Client v1, v2, and v3 have different namespaces and factories.

## 24. Official Documentation for Reference

1. [Spring Boot 4.0 — Externalized Configuration](https://docs.spring.io/spring-boot/4.0/reference/features/external-config.html) — property sources, precedence, environment variables, relaxed binding, and configtree.
2. [Spring Boot 3.5 — Externalized Configuration](https://docs.spring.io/spring-boot/3.5/reference/features/external-config.html) — same external configuration mechanisms for Boot 3.5 applications.
3. [Spring Boot — Type-safe Configuration Properties](https://docs.spring.io/spring-boot/reference/features/external-config.html#features.external-config.typesafe-configuration-properties) — @ConfigurationProperties, scanning, relaxed binding, and validation.
4. [Spring Boot — Validation](https://docs.spring.io/spring-boot/reference/io/validation.html) — Jakarta Bean Validation integration.
5. [InfluxDB Java client — InfluxDBClientFactory API](https://influxdata.github.io/influxdb-client-java/apidocs/com/influxdb/client/InfluxDBClientFactory.html) — factory for URL, token, organization, bucket, and options.
6. [InfluxDB Java client — InfluxDBClientOptions.Builder API](https://influxdata.github.io/influxdb-client-java/apidocs/com/influxdb/client/InfluxDBClientOptions.Builder.html) — token authentication, org/bucket, and custom OkHttp client.
7. [InfluxDB Java client repository](https://github.com/influxdata/influxdb-client-java) — dependencies, Java runtime, and 2.x client examples.
8. [Spring Cloud Vault Reference](https://docs.spring.io/spring-cloud-vault/reference/) — integrating secrets/config data from HashiCorp Vault.

> **Implementation principle:** declare InfluxDB configuration as a typed properties bean, validate before creating the client, load tokens from the environment or secret mounts, grant least-privilege token permissions, and let Spring manage the client lifecycle. The same artifact can run across environments without embedding credentials in source code.
