# Creating Conflicts Between Git, Environment Variables, and Command-Line Arguments

In this lab, you set up a Spring Cloud Config Server reading configuration from Git and a small Config Client. The same `lab.message` property is declared in Git, passed via an OS environment variable, and passed via a command-line argument. You will run the application multiple times to observe which value wins, inspect the property sources, and explain why the result changes.

The goal is to master two layers of precedence:

1. **Inside the Git repository:** shared files, application-specific files, and profile-specific files can declare the same key. Config Server merges them according to application/profile rules.
2. **Inside the Config Client:** when using Spring Boot Config Data import, configuration from Config Server is loaded as Config Data. Environment variables have higher precedence than Config Data, and command-line arguments have higher precedence than environment variables.

The final section covers a legacy bootstrap variant. This variant has different remote property source rules and requires configuration allowing overrides from inside the Git repository itself.

## 1. Expected Outcomes

After completing this lab, you will be able to:

- Create a Git repository containing shared configuration, application-specific configuration, and profile configuration.
- Configure Config Server to read Git branch `main`.
- Configure Config Client to load the right application, profile, and label.
- Intentionally create conflicts between Git, environment variables, and command-line arguments.
- Predict the effective value before running the application.
- Verify the value and property source using Spring Environment/Actuator.
- Explain the differences between Config Data import and legacy bootstrap.

## 2. Lab Architecture

~~~mermaid
flowchart TD
    G[Git config repository] -->|branch main| CS[Spring Cloud Config Server :8888]
    CS -->|Environment: precedence-client / dev / main| CL[Config Client]
    ENV[OS environment: LAB_MESSAGE] --> CL
    CLI[Command line: --lab.message] --> CL
    CL --> B[LabProperties]
    B --> OUT[Effective lab.message value]
~~~

Workspace organization:

~~~text
config-precedence-lab/
├── config-repo/                 # Git repository containing configuration
│   ├── application.yml
│   ├── application-dev.yml
│   ├── precedence-client.yml
│   └── precedence-client-dev.yml
├── config-server/               # Spring Boot + Config Server
└── precedence-client/           # Spring Boot + Config Client
~~~

Config Server reads the repository in `config-repo`. Config Client requests configuration for:

| Setting | Value |
|---|---|
| Application | `precedence-client` |
| Active profile | `dev` |
| Git label | `main` |
| Test property | `lab.message` |

You can use Maven or Gradle. The examples below use Maven and Spring Boot 3 with a compatible Spring Cloud release train. Manage versions using the Spring Boot parent and Spring Cloud BOM from the same compatible set; do not pick loose starter versions manually.

## 3. Create the Git Configuration Repository

Create the `config-repo` directory and four YAML files. All values are dummy data, not secrets.

`application.yml` — default shared configuration:

~~~yaml
lab:
  message: "git-shared-default"
  shared-note: "from application.yml"
~~~

`application-dev.yml` — shared configuration for the `dev` profile:

~~~yaml
lab:
  message: "git-shared-dev"
  profile-note: "from application-dev.yml"
~~~

`precedence-client.yml` — default configuration specific to the application:

~~~yaml
lab:
  message: "git-app-default"
  app-note: "from precedence-client.yml"
~~~

`precedence-client-dev.yml` — configuration specific to the application and the `dev` profile:

~~~yaml
lab:
  message: "git-app-dev"
  timeout: 4s
  app-profile-note: "from precedence-client-dev.yml"
~~~

The four files intentionally declare the same `lab.message` key with different values. For application `precedence-client` and profile `dev`, the application/profile-specific file has the highest precedence among the Git files above. Therefore, the expected remote value is `git-app-dev`.

### 3.1. Initialize the Git Repository

Open a terminal in `config-repo`:

~~~powershell
git init -b main
git add .
git commit -m "Add configuration precedence lab"
git status
git log -1 --oneline
~~~

If an older Git does not support `git init -b main`, use:

~~~powershell
git init
git branch -M main
git add .
git commit -m "Add configuration precedence lab"
~~~

Confirm the current branch is `main` and the working tree is clean. Config Server will use this branch as the label.

## 4. Create the Config Server

Create a Spring Boot application named `config-server` and add the dependency:

~~~xml
<dependency>
    <groupId>org.springframework.cloud</groupId>
    <artifactId>spring-cloud-config-server</artifactId>
</dependency>
~~~

Declare the startup class:

~~~java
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
~~~

In `config-server/src/main/resources/application.yml`, configure:

~~~yaml
server:
  port: 8888

spring:
  application:
    name: config-server
  cloud:
    config:
      server:
        git:
          uri: "file:///C:/work/config-precedence-lab/config-repo"
          default-label: main
~~~

Replace `C:/work/config-precedence-lab/config-repo` with the absolute path to the Git repository on your machine. On Windows, file URIs look like `file:///C:/...`; on Linux/macOS, for example `file:///home/your-user/config-precedence-lab/config-repo`. Paths containing spaces must be properly URI-encoded.

With a `file:` URI, Config Server operates directly on the local Git repository without cloning it. Therefore, this lab does not exercise `clone-on-start` or `refresh-rate` for remote Git backends. Those two properties apply when Config Server works with a remote Git repository: `clone-on-start` triggers cloning at server startup, while `refresh-rate` controls the fetch interval from the remote. If using a real remote Git repository, configure appropriate credentials and TLS; never put passwords in YAML files.

Start Config Server:

~~~powershell
cd .\config-server
mvn spring-boot:run
~~~

Or build and run the JAR:

~~~powershell
mvn clean package
java -jar .\target\config-server-0.0.1-SNAPSHOT.jar
~~~

The JAR command above assumes `pom.xml` sets `artifactId` to `config-server` and `version` to `0.0.1-SNAPSHOT`. If your project uses a different name or version, substitute the JAR filename Maven creates in the `target` directory.

Keep this terminal running throughout the lab.

### 4.1. Verify the Environment from Config Server

Open another terminal and call the endpoint:

~~~powershell
curl.exe http://localhost:8888/precedence-client/dev/main
~~~

The response is Environment JSON. Verify these fields:

- `name` is `precedence-client`.
- `profiles` includes profile `dev`.
- `label` is `main`.
- `propertySources` includes `precedence-client-dev`, `application-dev`, `precedence-client`, and `application`.
- The effective `lab.message` value on Config Server is `git-app-dev`.

The exact order and display names of property sources depend on the backend and version. For a file-based Git repository, Config Server's application/profile merging rules place the application- and profile-specific file as the most specific source. This endpoint tests merging on the server side; it does not include client environment variables or command-line arguments.

## 5. Create the Config Client

Create a Spring Boot application named `precedence-client`. Add the dependencies:

~~~xml
<dependencies>
    <dependency>
        <groupId>org.springframework.cloud</groupId>
        <artifactId>spring-cloud-starter-config</artifactId>
    </dependency>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-web</artifactId>
    </dependency>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-actuator</artifactId>
    </dependency>
</dependencies>
~~~

In `precedence-client/src/main/resources/application.yml`:

~~~yaml
spring:
  application:
    name: precedence-client
  profiles:
    active: dev
  config:
    import: "configserver:http://localhost:8888"
  cloud:
    config:
      label: main

management:
  endpoints:
    web:
      exposure:
        include: health,env
  endpoint:
    env:
      show-values: always
~~~

`spring.config.import` uses the Config Data API, the modern configuration loading mechanism in Spring Boot 2.4+. With this approach, neither `bootstrap.yml` nor `spring-cloud-starter-bootstrap` is needed. Because the import omits the `optional:` prefix, the application fails when it cannot connect to Config Server — fitting a lab where centralized configuration is required. The legacy variant in section 13 is a separate startup mode: you must explicitly enable the bootstrap context and use `bootstrap.yml`; do not configure both mechanisms in the same run.

The Actuator `env` endpoint and `show-values: always` are for local use with non-sensitive data only, to observe property sources. Do not deploy this value-display setting to production. In real environments, restrict endpoints, require authentication, and mask sensitive values.

### 5.1. Create a Typed Configuration Class

Create a record:

~~~java
import java.time.Duration;

import org.springframework.boot.context.properties.ConfigurationProperties;

@ConfigurationProperties(prefix = "lab")
public record LabProperties(
        String message,
        Duration timeout,
        String sharedNote,
        String profileNote,
        String appNote,
        String appProfileNote) {
}
~~~

Enable properties scanning:

~~~java
import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.boot.context.properties.ConfigurationPropertiesScan;

@SpringBootApplication
@ConfigurationPropertiesScan
public class PrecedenceClientApplication {

    public static void main(String[] args) {
        SpringApplication.run(PrecedenceClientApplication.class, args);
    }
}
~~~

### 5.2. Print the Effective Values in the Lab

Create a runner to observe the output:

~~~java
import org.springframework.boot.ApplicationArguments;
import org.springframework.boot.ApplicationRunner;
import org.springframework.stereotype.Component;

@Component
public class PrecedenceReport implements ApplicationRunner {

    private final LabProperties properties;

    public PrecedenceReport(LabProperties properties) {
        this.properties = properties;
    }

    @Override
    public void run(ApplicationArguments args) {
        System.out.println("lab.message = " + properties.message());
        System.out.println("lab.timeout = " + properties.timeout());
        System.out.println("lab.shared-note = " + properties.sharedNote());
        System.out.println("lab.profile-note = " + properties.profileNote());
        System.out.println("lab.app-note = " + properties.appNote());
        System.out.println("lab.app-profile-note = "
                + properties.appProfileNote());
    }
}
~~~

The runner prints only non-sensitive lab data. Production applications should not dump full configuration or secrets into logs.

Build the client:

~~~powershell
cd .\precedence-client
mvn clean package
~~~

The commands below assume `pom.xml` sets `artifactId` to `precedence-client` and `version` to `0.0.1-SNAPSHOT`, so the JAR is named `precedence-client-0.0.1-SNAPSHOT.jar`. Change the filename if your project uses a different version.

The client includes `spring-boot-starter-web`, so each `java -jar` command starts an embedded server and holds port `8080` until the process exits. When running sections 6–13 sequentially, keep Config Server on port `8888` running; open a second terminal to call Actuator if needed, then return to the client terminal and press **Ctrl+C** to stop the client. Wait for the process to exit and release port `8080` before starting the next client command. Never start a new instance while the previous one is still listening on this port.

## 6. Run 1: Configuration from Git Only

Ensure the `LAB_MESSAGE` environment variable is unset and no `--lab.message` argument is passed.

In PowerShell:

~~~powershell
Remove-Item Env:LAB_MESSAGE -ErrorAction SilentlyContinue
java -jar .\target\precedence-client-0.0.1-SNAPSHOT.jar
~~~

Expected output:

~~~text
lab.message = git-app-dev
lab.timeout = PT4S
lab.profile-note = from application-dev.yml
lab.app-note = from precedence-client.yml
lab.app-profile-note = from precedence-client-dev.yml
~~~

`lab.message` is `git-app-dev` because Config Server merged the Git files for application `precedence-client` and profile `dev`. The other properties show that the application received data from multiple contexts.

If the result is not `git-app-dev`, check in order:

1. Is Config Server pointing to the right repository directory?
2. Does `git branch --show-current` return `main`?
3. Does the client have `spring.application.name=precedence-client`?
4. Is the active profile `dev`?
5. Is `spring.cloud.config.label` set to `main`?
6. What value does the `/precedence-client/dev/main` endpoint on Config Server return?

## 7. Run 2: Git Conflicts with an Environment Variable

Set the environment variable for the Java process:

~~~powershell
$env:LAB_MESSAGE = "from-env"
java -jar .\target\precedence-client-0.0.1-SNAPSHOT.jar
~~~

Expected output:

~~~text
lab.message = from-env
~~~

The `LAB_MESSAGE` variable is mapped to the `lab.message` property by Spring Boot relaxed binding: converting the name to uppercase and replacing dots with underscores. In modern Config Data import, environment variables take higher precedence than Config Data values, including data imported from Config Server.

Clear the environment variable after the run:

~~~powershell
Remove-Item Env:LAB_MESSAGE
~~~

If you do not clear it, subsequent runs in the same terminal will still receive `from-env`, making it look like Git or command-line arguments are not working.

On Bash/zsh, the equivalent command is:

~~~bash
LAB_MESSAGE=from-env java -jar target/precedence-client-0.0.1-SNAPSHOT.jar
~~~

This syntax sets the variable for a single process only, so you do not need to unset it afterwards.

## 8. Run 3: Git and Environment Conflict with Command Line

Keep the environment variable and add a double-dash argument:

~~~powershell
$env:LAB_MESSAGE = "from-env"
java -jar .\target\precedence-client-0.0.1-SNAPSHOT.jar --lab.message=from-cli
~~~

Expected output:

~~~text
lab.message = from-cli
~~~

Command-line arguments are added by Spring Boot to the Environment as a property source with higher precedence than environment variables and Config Data. Therefore, when all three sources declare `lab.message`, the value from `--lab.message=from-cli` wins.

Clear the environment variable:

~~~powershell
Remove-Item Env:LAB_MESSAGE
~~~

On Bash/zsh:

~~~bash
LAB_MESSAGE=from-env java -jar target/precedence-client-0.0.1-SNAPSHOT.jar --lab.message=from-cli
~~~

## 9. Result Matrix

| Git Config Server | Environment | Command line | Effective Value |
|---|---|---|---|
| `git-app-dev` | None | None | `git-app-dev` |
| `git-app-dev` | `from-env` | None | `from-env` |
| `git-app-dev` | None | `from-cli` | `from-cli` |
| `git-app-dev` | `from-env` | `from-cli` | `from-cli` |

With Config Data import, the relevant precedence order in this lab is:

~~~text
Command-line arguments
        ↓
OS environment variables
        ↓
Imported Config Data (Config Server/Git)
~~~

Downward arrows indicate decreasing precedence. Java system properties sit between OS environment variables and command-line arguments in Spring Boot's default property source order.

This result applies to Config Data import. Do not blindly apply this table to legacy bootstrap, because remote property sources in bootstrap follow different override rules.

## 10. Verify Property Sources with Actuator

While the client is running, query the endpoint:

~~~powershell
curl.exe http://localhost:8080/actuator/env/lab.message
~~~

The `env` response shows the effective value and the property sources containing that key. Verify the source name corresponds to:

- Config Server/Config Data when there is no local override.
- `systemEnvironment` when `LAB_MESSAGE` wins.
- `commandLineArgs` when `--lab.message` wins.

The exact display name may have a prefix or wrapper depending on the Spring Boot version. What matters is confirming that the highest-precedence source containing the key is providing the effective value.

If you do not want to expose Actuator, you can use a debugger or a diagnostic test that reads `Environment.getProperty("lab.message")`. In production, expose the `env` endpoint only on a secured management network and never enable plaintext display for secrets.

## 11. Test Changing Values in Git

Update `lab.message` in `precedence-client-dev.yml`:

~~~yaml
lab:
  message: "git-app-dev-v2"
  timeout: 4s
  app-profile-note: "from precedence-client-dev.yml"
~~~

Commit the change:

~~~powershell
cd ..\config-repo
git add precedence-client-dev.yml
git commit -m "Change dev message for precedence lab"
git log -1 --oneline
~~~

Ensure `LAB_MESSAGE` is cleared and `--lab.message` is not passed. Because Config Server uses a `file:` URI, it reads the committed local repository directly without creating a local clone. Call the endpoint again to confirm Config Server sees the new commit:

~~~powershell
curl.exe http://localhost:8888/precedence-client/dev/main
~~~

In the response, verify `version` and that `lab.message` is `git-app-dev-v2`. Once the endpoint returns the new value, restart the Config Client so it loads the updated Config Data on its next startup:

~~~powershell
cd ..\precedence-client
java -jar .\target\precedence-client-0.0.1-SNAPSHOT.jar
~~~

If the endpoint still returns the old value:

1. Check that the new commit was created in the right `config-repo` directory and on the `main` branch.
2. Check that `spring.cloud.config.server.git.uri` points to that exact repository path.
3. Check that the request uses application `precedence-client`, profile `dev`, and label `main`.
4. Verify the client no longer has an overriding environment variable or command-line argument.

Do not restart Config Server to force a re-clone in this lab: with a `file:` URI, there is no local clone. If you need to practice `clone-on-start` or `refresh-rate`, configure a remote Git URI in a separate variant; those properties are not exercised in a local-repository lab.

## 12. Distinguish Command-Line Arguments from Java System Properties

Both of the following ways can set properties, but they belong to different sources:

~~~powershell
# Spring Boot command-line argument
java -jar .\target\precedence-client-0.0.1-SNAPSHOT.jar --lab.message=from-cli

# JVM system property
java -Dlab.message=from-system-property -jar .\target\precedence-client-0.0.1-SNAPSHOT.jar
~~~

In Spring Boot's default order, Java system properties have higher precedence than OS environment variables but lower precedence than command-line arguments. Therefore, if passed together:

~~~powershell
$env:LAB_MESSAGE = "from-env"
java -Dlab.message=from-system-property -jar .\target\precedence-client-0.0.1-SNAPSHOT.jar --lab.message=from-cli
~~~

The effective value is still `from-cli`.

In an IDE, `--lab.message=...` must be placed under Program arguments; `-Dlab.message=...` belongs under VM options. Placing them in the wrong field is a common reason a lab gives unexpected results.

## 13. Variant: Testing Legacy Bootstrap

Spring Boot 2.4+ uses the Config Data API with `spring.config.import` as the modern configuration loading mechanism. Legacy bootstrap is the older mechanism, using a separate bootstrap context and disabled by default in modern Spring Boot versions. To try this variant, temporarily remove `spring.config.import` from the client's `application.yml` and enable legacy bootstrap using **one** of the following two methods.

Method A — add the dependency to Config Client's `pom.xml` (keeping the existing `spring-cloud-starter-config` dependency):

~~~xml
<dependency>
    <groupId>org.springframework.cloud</groupId>
    <artifactId>spring-cloud-starter-bootstrap</artifactId>
</dependency>
~~~

Method B — enable bootstrap via a system property or environment variable without adding the starter:

~~~powershell
# PowerShell: set the variable in the terminal used to run the client
$env:SPRING_CLOUD_BOOTSTRAP_ENABLED = "true"
~~~

If using Method B with an environment variable, keep it set in the terminal for all legacy runs and unset it when finished. Using a JVM system property instead passes `-Dspring.cloud.bootstrap.enabled=true` on each launch command.

Create `precedence-client/src/main/resources/bootstrap.yml` to declare the Config Server, application, and profile for the bootstrap context:

~~~yaml
spring:
  application:
    name: precedence-client
  profiles:
    active: dev
  cloud:
    config:
      uri: http://localhost:8888
      label: main
~~~

The application name and profile in `bootstrap.yml` determine the context the client requests; here the client loads `precedence-client/dev/main`. Do not leave `spring.config.import` in `application.yml` when running the legacy variant, to avoid initializing both loading mechanisms simultaneously.

**Version note:** For Spring Cloud `2022.0.0`–`2022.0.2`, `PropertySourceLocator` (including Spring Cloud Config's locator) runs by default in the main application context instead of the bootstrap context. If using legacy bootstrap on those versions, add the following property to `bootstrap.yml` to force the locator to run in the bootstrap context:

~~~yaml
spring:
  cloud:
    config:
      initialize-on-context-refresh: true
~~~

Alternatively, choose a newer Spring Cloud release train still compatible with your Spring Boot version. Starting with Spring Cloud `2022.0.3`, `PropertySourceLocator` invocation behavior was adjusted.

After editing `application.yml`, adding the dependency to `pom.xml` if you chose Method A, and creating `bootstrap.yml`, rebuild the client from the `precedence-client` project directory (where `pom.xml` lives). This step ensures the JAR contains the new dependency and configuration before running:

~~~powershell
mvn clean package
~~~

Only after the build completes should you launch the JAR using the single legacy activation method you chose:

~~~powershell
# Method A: spring-cloud-starter-bootstrap added to pom.xml
java -jar .\target\precedence-client-0.0.1-SNAPSHOT.jar

# Method B: SPRING_CLOUD_BOOTSTRAP_ENABLED=true set in the terminal
java -jar .\target\precedence-client-0.0.1-SNAPSHOT.jar

# Or Method B: pass the JVM system property directly
java -Dspring.cloud.bootstrap.enabled=true -jar .\target\precedence-client-0.0.1-SNAPSHOT.jar
~~~

On Bash/zsh, Method B can be run with `SPRING_CLOUD_BOOTSTRAP_ENABLED=true java -jar target/precedence-client-0.0.1-SNAPSHOT.jar` or `java -Dspring.cloud.bootstrap.enabled=true -jar target/precedence-client-0.0.1-SNAPSHOT.jar`. Once finished with environment-variable runs, clear the variable in PowerShell using `Remove-Item Env:SPRING_CLOUD_BOOTSTRAP_ENABLED`.

In legacy bootstrap, remote property sources are loaded in the bootstrap context and have high precedence by default, so local environment variables or command-line arguments may fail to override remote properties. If you want environment/system/command line to override remote properties, place these flags in the **remote property source in Git**, for example `precedence-client.yml`:

~~~yaml
spring:
  cloud:
    config:
      allow-override: true
      override-system-properties: false
~~~

Meaning:

- `allow-override: true` grants the client permission to override remote property sources.
- `override-system-properties: false` positions remote property sources so system properties, environment variables, and command-line arguments can win; local config files still cannot override remote properties.
- If `override-none: true` is set, all local property sources can override remote properties, including local configuration files.

These flags must reside in the remote configuration. Putting `spring.cloud.config.allow-override=true` in the client's local `application.yml` or `bootstrap.yml` does not grant permission to override remote sources. After adding them to `precedence-client.yml`, run the client using one of the two legacy activation methods above, test `LAB_MESSAGE=from-env` and `--lab.message=from-cli` in turn, and inspect `/actuator/env/lab.message` to see which property source wins. If you chose Method B via environment variable, re-set `SPRING_CLOUD_BOOTSTRAP_ENABLED=true` before each run; when testing the environment override, set `LAB_MESSAGE=from-env` as well. If you chose the system property, include `-Dspring.cloud.bootstrap.enabled=true` in every Java command. Results from this variant may differ from the main lab because remote property sources follow distinct override rules.

## 14. Extension Exercises

Perform the following experiments and record the effective value along with the winning property source:

1. Switch the active profile from `dev` to `prod`; create `application-prod.yml` and `precedence-client-prod.yml` with different values.
2. Keep `LAB_MESSAGE=from-env`, but pass `--lab.message=from-cli`; confirm the command line wins.
3. Also set `-Dlab.message=from-system-property`; compare system properties with environment variables and command-line arguments.
4. Pass `--spring.cloud.config.label=<git-branch>` to read another configuration branch.
5. Create an `experiment` branch in the config repo, change `lab.message`, and start the client with that label.
6. Clear `LAB_MESSAGE` and omit the command-line argument to verify Git becomes the winning source again.
7. Run the client while Config Server is stopped; confirm that the mandatory import causes startup to fail.
8. Change the import to `optional:configserver:http://localhost:8888` and observe the fallback. Only use non-sensitive fallbacks; never use default values to mask missing required secrets.
9. Add a new key `lab.release-note` in Git and verify it binds to a new field in `LabProperties`.
10. Pass a property via command line that does not exist in Git to see that local sources can add new keys, not merely override existing ones.

## 15. Diagnostic Table for Unexpected Results

| Symptom | Possible Cause | How to Check |
|---|---|---|
| Client always receives the Git value | Environment variable misnamed or command-line argument not passed to the process | Check `LAB_MESSAGE`, Program arguments, and `/actuator/env/lab.message` |
| Environment variable does not override | Running legacy bootstrap without remote override allowed, or wrong variable name | Confirm Config Data import vs. legacy bootstrap and check `allow-override` if using legacy |
| Command line does not override | Argument placed in VM options instead of Program arguments, or SpringApplication disabled command-line properties | Run `java -jar ... --lab.message=...` directly |
| Git returns default instead of profile value | Wrong active profile or missing profile-specific file | Check `spring.profiles.active` and the `/application/profile/label` endpoint |
| Config Server does not see new commit with `file:` URI | Committed to the wrong directory/branch or URI/application/profile/label mismatch | Check commits in `config-repo`, `spring.cloud.config.server.git.uri`, and `/precedence-client/dev/main` |
| Client fails to start | Config Server is unavailable or mandatory import is unreachable | Check Config Server health and Config Client logs |
| Actuator does not show the source | `env` endpoint is not exposed or insufficient permissions | Check management exposure and authorization |
| Different results when running in IDE | IDE has its own environment/program/VM arguments | Inspect Run/Debug configuration and clear stale entries |
| Different results across two terminals | Environment variable was set in only one shell or one process | Check the environment in the exact terminal running Java |

## 16. Completion Checklist

- [ ] Git repository contains `application.yml`, `application-dev.yml`, `precedence-client.yml`, and `precedence-client-dev.yml`.
- [ ] Git branch `main` has commits and a clean working tree.
- [ ] Config Server reads the local repository directly via `file:` URI and returns the expected application/profile/label.
- [ ] Config Client uses `spring.config.import=configserver:...`.
- [ ] `LabProperties` binds properties from Git.
- [ ] Git-only run yields `git-app-dev`.
- [ ] Environment variable run yields `from-env`.
- [ ] Command-line + environment variable run yields `from-cli`.
- [ ] Actuator/debugger confirms the winning property source.
- [ ] Modified Git, committed, and observed the client receiving the new value.
- [ ] Distinguished `--property=value` from `-Dproperty=value`.
- [ ] Understood why legacy bootstrap requires remote override flags to allow local overrides.
- [ ] Enabled legacy bootstrap, configured `bootstrap.yml`, and ran the variant separately without `spring.config.import`.
- [ ] Cleared environment variables after completing the lab.

## 17. Conclusion

When using Spring Boot Config Data import, Git supplies baseline values merged by Config Server according to application and profile. Environment variables can replace those values at runtime, while command-line arguments take even higher precedence and are typically suited for temporary overrides during debugging or special tasks. Whenever results deviate from predictions, inspect the winning property source instead of reading only the YAML files in Git.

Legacy bootstrap has its own remote override rules: by default, remote sources have high precedence and allow local overrides only when the remote repository grants permission via `spring.cloud.config.allow-override`. Documenting clearly which mechanism is in use is essential for managing configuration consistently across multiple applications and environments.

## References

- [Spring Boot — Externalized Configuration](https://docs.spring.io/spring-boot/reference/features/external-config.html)
- [Spring Cloud Config — Config Client and Config Data import](https://docs.spring.io/spring-cloud-config/reference/client.html)
- [Spring Cloud Commons — Overriding remote properties in bootstrap context](https://docs.spring.io/spring-cloud-commons/reference/spring-cloud-commons/application-context-services.html)
- [Spring Cloud 2022.0.3 — Application Context Hierarchies and PropertySourceLocator](https://docs.spring.io/spring-cloud/docs/2022.0.3/reference/htmlsingle/)
- [Spring Cloud Config — Environment Repository and profile precedence](https://docs.spring.io/spring-cloud-config/reference/server/environment-repository.html)
