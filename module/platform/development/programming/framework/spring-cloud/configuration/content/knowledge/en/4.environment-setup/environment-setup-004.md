# Setting Up a Git Configuration Repository with a Minimal Client Application

This lab sets up a small Spring Cloud Config environment on a development machine: a Git repository storing configuration, a Config Server application reading that repository, and a Spring Boot application acting as a Config Client. When finished, the client will fetch values from Git via Config Server and use those values in a REST endpoint.

The goal is to understand the complete path of configuration and know how to inspect each stage when errors occur. The local environment uses a Git repository on the machine for easy observation; when moving to a shared environment, you can replace the local URI with the Git server URL and configure appropriate credentials.

## 1. Architecture and Components to Prepare

We create three independent parts:

1. `config-repo`: a Git repository containing shared and application-specific YAML files.
2. `config-server`: a Spring Boot application with Spring Cloud Config Server, serving configuration over HTTP on port `8888`.
3. `sample-client`: a Spring Boot application with Spring Cloud Config Client, reading configuration from the server and exposing a verification endpoint on port `8080`.

```mermaid
flowchart LR
    Git[(config-repo)] -->|Git local URI| Server[Config Server :8888]
    Client[Config Client :8080] -->|GET /sample-client/dev/main| Server
    Server -->|Environment + PropertySources| Client
    Client -->|GET /greeting| User[Browser / curl]
```

Tools to prepare:

- A JDK compatible with the Spring Boot version chosen by the project; JDK 17 is a common baseline for many Spring Boot 3.x projects.
- Git to initialize the repository and commit configuration.
- Maven or Gradle to build the two applications.
- An IDE or editor to create projects and edit Java/YAML.
- Ports `8888` and `8080` not already in use by other applications.

When creating the projects, select compatible Spring Boot and Spring Cloud release train versions according to the official Spring Cloud compatibility table. You can create two separate projects using Spring Initializr:

| Project | Dependencies to Select |
|---|---|
| `config-server` | Spring Cloud Config Server |
| `sample-client` | Spring Web, Config Client |

Both projects must use the same compatible Spring Boot/Spring Cloud version management set. Do not manually mix starter versions from different release trains, as that can cause dependency errors or startup failures.

## 2. Creating the Configuration Git Repository

Create a `config-repo` directory in an easy-to-find location. The example below uses PowerShell on Windows:

```powershell
New-Item -ItemType Directory -Force "$HOME\config-repo" | Out-Null
Set-Location "$HOME\config-repo"
git init -b main
```

If an older version of Git does not support `git init -b`, run `git init` and rename the branch with `git branch -M main`.

Create `application.yml` containing shared configuration:

```yaml
app:
  greeting: "Hello from centralized configuration"

service:
  region: local
```

Create `sample-client.yml` containing client-specific configuration:

```yaml
service:
  name: sample-client
```

Create `sample-client-dev.yml` containing values specific to the `dev` profile:

```yaml
app:
  greeting: "Hello from dev profile"
```

Repository structure at this point:

```text
config-repo/
├── application.yml
├── sample-client.yml
└── sample-client-dev.yml
```

File naming conventions help Config Server locate configuration by application and profile:

- `application.yml`: applies globally across applications.
- `sample-client.yml`: applies specifically to the application named `sample-client`.
- `sample-client-dev.yml`: applies specifically to `sample-client` when the profile is `dev`.

Commit the files to Git:

```powershell
git add application.yml sample-client.yml sample-client-dev.yml
git commit -m "Add initial sample client configuration"
git branch --show-current
```

The last command should output `main`, because Config Server will be configured to use this label. If Git asks for a commit identity, configure `user.name` and `user.email` for your development environment and commit again. Do not put passwords, tokens, private keys, or secret data into these sample files.

## 3. Creating the Config Server Application

In the `config-server` project, ensure the `spring-cloud-config-server` dependency is present. If the project was generated with Spring Initializr, Spring Cloud dependency management is typically already declared for the selected release train. With Maven, the core dependency structure looks like this:

```xml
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

<dependencies>
    <dependency>
        <groupId>org.springframework.cloud</groupId>
        <artifactId>spring-cloud-config-server</artifactId>
    </dependency>
</dependencies>
```

`spring-cloud.version` must be declared in the POM's `properties` section with a release train compatible with the chosen Spring Boot version. Do not use this dependency snippet as a standalone project without the Spring Boot parent/plugin and build configuration.

On the startup class, enable Config Server with `@EnableConfigServer`:

```java
package com.example.configserver;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.cloud.config.server.EnableConfigServer;

@SpringBootApplication
@EnableConfigServer
public class ConfigServerApplication {

    public static void main(String[] args) {
        SpringApplication.run(ConfigServerApplication.class, args);
    }
}
```

Declare the application name, port, and Git backend in `config-server/src/main/resources/application.yml`:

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
          uri: "file:///C:/path/to/config-repo"
          default-label: main
          clone-on-start: true
```

Replace `C:/path/to/config-repo` with the absolute path to the `config-repo` directory on your Windows machine. The URI uses `/` slashes, not `\`. For example, if the repository is at `D:\workspace\config-repo`, the corresponding URI is `file:///D:/workspace/config-repo`.

On Linux or macOS, you can use a corresponding path such as `file:///home/user/config-repo`. Once the repository is hosted on a Git server, replace the `file:///...` URI with the appropriate HTTPS or SSH URL and supply credentials to Config Server via a secret manager or environment variables. Do not commit credentials to `application.yml`.

Key properties:

- `uri`: address of the Git repository that Config Server reads.
- `default-label`: default branch/tag when the client does not pass a label; here it is `main`.
- `clone-on-start`: tells the server to clone the repository at startup, helping catch URI or access permission errors early.

## 4. Starting and Verifying Config Server

Run the Config Server application from its project directory:

```powershell
.\mvnw.cmd spring-boot:run
```

If using the Gradle wrapper, run `.\gradlew.bat bootRun`. When started successfully, the server listens on `http://localhost:8888`.

Send a request to retrieve configuration for `sample-client`, profile `dev`, label `main`:

```powershell
Invoke-RestMethod "http://localhost:8888/sample-client/dev/main" |
    ConvertTo-Json -Depth 10
```

The response is an Environment object containing application/profile/label metadata and the `propertySources` list. Expected values include:

- `app.greeting` has value `Hello from dev profile`.
- `service.name` has value `sample-client`.
- `service.region` has value `local`.

If you do not see these keys, check the filenames, Git branch, URI, and commits. Config Server reads committed Git contents; uncommitted changes in the working directory may not be served as you expect. If the repository changes after the server has cloned it, make sure the server refreshes its clone according to the mechanism in use or restart the server in this local lab.

## 5. Creating the Minimal Config Client Application

In the `sample-client` project, add the `spring-cloud-starter-config` and `spring-boot-starter-web` dependencies. With Maven, the core dependencies section is:

```xml
<dependencies>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-web</artifactId>
    </dependency>

    <dependency>
        <groupId>org.springframework.cloud</groupId>
        <artifactId>spring-cloud-starter-config</artifactId>
    </dependency>
</dependencies>
```

The client project must also import the same Spring Cloud BOM via `${spring-cloud.version}` as Config Server so dependencies are managed consistently.

Create the startup class:

```java
package com.example.sampleclient;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;

@SpringBootApplication
public class SampleClientApplication {

    public static void main(String[] args) {
        SpringApplication.run(SampleClientApplication.class, args);
    }
}
```

Declare Config Data import in `sample-client/src/main/resources/application.yml`:

```yaml
server:
  port: 8080

spring:
  application:
    name: sample-client
  profiles:
    active: dev
  config:
    import: "configserver:http://localhost:8888"
  cloud:
    config:
      label: main
```

With Spring Boot 2.4 and later, `spring.config.import` is the standard way to load Config Data. If Config Server is mandatory, keep `configserver:` so the application reports an error when it cannot fetch configuration. If the development environment needs to allow running when Config Server is temporarily unavailable and safe default values exist, you can use `optional:configserver:http://localhost:8888`.

Projects using the legacy bootstrap mechanism may need `bootstrap.yml` along with the bootstrap starter. Follow the configuration approach for the Spring Boot/Spring Cloud versions in your project, and do not mix legacy bootstrap with Config Data import unless you have a clear reason.

Create a REST controller that reads properties from `Environment` via `@Value`:

```java
package com.example.sampleclient;

import org.springframework.beans.factory.annotation.Value;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
public class GreetingController {

    private final String greeting;
    private final String serviceName;
    private final String region;

    public GreetingController(
            @Value("${app.greeting:No greeting yet}") String greeting,
            @Value("${service.name:unknown}") String serviceName,
            @Value("${service.region:unknown}") String region) {
        this.greeting = greeting;
        this.serviceName = serviceName;
        this.region = region;
    }

    @GetMapping("/greeting")
    public GreetingResponse greeting() {
        return new GreetingResponse(greeting, serviceName, region);
    }

    public record GreetingResponse(String greeting, String serviceName, String region) {
    }
}
```

Values are injected when the bean is created. This lab only needs to confirm that configuration is fetched at startup; runtime refresh and updating beans will be covered in the refresh section.

## 6. Running the Client and Verifying Loaded Configuration

Keep Config Server running. Open a second terminal, navigate to the `sample-client` project directory, and run:

```powershell
.\mvnw.cmd spring-boot:run
```

Or use the Gradle wrapper with `.\gradlew.bat bootRun`. As the client starts, the logs should show the application connecting to Config Server and completing configuration loading. If Config Server is unavailable and `spring.config.import` lacks `optional:`, the application will fail during startup.

Call the client endpoint:

```powershell
Invoke-RestMethod "http://localhost:8080/greeting" |
    ConvertTo-Json -Depth 5
```

The expected response looks like:

```json
{
  "greeting": "Hello from dev profile",
  "serviceName": "sample-client",
  "region": "local"
}
```

This result confirms the basic end-to-end flow: Git holds the committed files, Config Server reads Git, Config Client requests the right application/profile/label, and Spring injects the properties into the bean.

## 7. Testing a Configuration Change and Re-verifying

To observe how Git version-controls configuration, modify `app.greeting` in `sample-client-dev.yml`:

```yaml
app:
  greeting: "Dev configuration has been updated"
```

Commit the change:

```powershell
git add sample-client-dev.yml
git commit -m "Update sample client greeting"
```

In this simple local environment, restart Config Server so it reads the new repository version, then restart Config Client so the client requests the updated configuration. Call `/greeting` again and confirm the value changed.

Committing to Git does not automatically update beans in a running client. Without refresh or webhook/Bus configured, the client only fetches configuration again upon restart. This behavior is important to understand before deploying a multi-instance system.

## 8. Testing Application, Profile, and Label Variants

Try changing the client profile from `dev` to `default`, or create another profile such as `test` by adding `sample-client-test.yml` to Git:

```yaml
app:
  greeting: "Hello from test profile"
```

Commit the file, change `spring.profiles.active` to `test`, and restart the client. Config Server will look up configuration for application `sample-client`, profile `test`, and label `main`.

To test labels, create another Git branch:

```powershell
git switch -c experiment
```

Modify a value, commit on the `experiment` branch, and send a request directly to Config Server:

```powershell
Invoke-RestMethod "http://localhost:8888/sample-client/dev/experiment" |
    ConvertTo-Json -Depth 10
```

Because Config Server holds a clone of the local repository from the previous startup, stop and restart Config Server after creating the new branch so its clone picks up the `experiment` label. In a system using remote Git, configure and verify an appropriate repository refresh interval.

The client can request this label by changing `spring.cloud.config.label` to `experiment` and restarting. Once finished testing, you can return to the main branch with `git switch main`. Do not use an experimental branch for production without going through a configuration review and release process.

## 9. Common Issues and Troubleshooting

| Symptom | Common Cause | How to Check |
|---|---|---|
| Config Server fails to start | Missing `@EnableConfigServer`, wrong dependency version, or invalid Git URI | Check startup logs, verify dependencies, and check `spring.cloud.config.server.git.uri` |
| Config Server cannot read repository | Wrong path, branch does not exist, directory lacks `git init`, or server lacks read permissions | Run `git status`, `git branch --show-current`, check the absolute URI and filesystem permissions |
| Endpoint returns 404 or missing keys | Wrong application/profile/label or filenames do not follow convention | Call the endpoint in the form `/{application}/{profile}/{label}` and check YAML filenames |
| Client cannot connect to Config Server | Wrong host/port, server not running, firewall, or missing Config Client dependency | Call the server endpoint from the same machine/container as the client; check connection logs |
| Client starts but lacks expected properties | Wrong `spring.application.name`, profile, or label; uncommitted configuration | Check the client's `application.yml` and the Environment response from the server |
| Edited YAML still returns old values | Config Server is using an old clone/cache or commit went to a different branch | Verify commit/branch, refresh the repository per configuration, or restart the server in the lab |
| Client does not update after commit | Client has not re-read configuration and has not received a refresh event | Restart the client in the lab; learn about Actuator refresh/Bus in the corresponding lesson |

When diagnosing, inspect step by step from source to consumer: does Git have the right commit, does Config Server return the right Environment, does the client request the right application/profile/label, and does the bean read the right key? Isolating each stage reveals whether the issue is in the repository, server, client, or property binding.

## 10. Moving Local Configuration to a Shared Git Server

Once the lab runs cleanly, you can move the repository from the local filesystem to an internal Git server or an organization-approved Git service:

1. Create a dedicated repository for configuration and push the commits to the remote.
2. Configure least-privilege read access for the account used by Config Server.
3. Change `spring.cloud.config.server.git.uri` from `file:///...` to the remote URL.
4. Store credentials in a secret manager or protected environment variables; never store credentials in Git.
5. Choose the branch/tag for `default-label` and define how labels are released for each environment.
6. Verify HTTPS/TLS, client authentication, Config Server endpoint access permissions, and logging policies.

In production, deploy Config Server with monitoring and availability appropriate to how heavily applications depend on it. Do not expose configuration endpoints or management endpoints to the public Internet. The Git repository should have code review and change history; secrets should be managed through a dedicated secret management system.

After this lab, you have a Git configuration repository, a Config Server reading that repository, and a Config Client receiving properties by application/profile/label. This provides the baseline environment to continue learning about property source precedence, runtime refresh, Spring Cloud Bus, secret protection, and configuration change governance.
