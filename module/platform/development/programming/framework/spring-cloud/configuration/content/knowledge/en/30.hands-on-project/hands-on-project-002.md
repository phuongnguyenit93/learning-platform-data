# Testing Multiple Profiles and Labels and Explaining the Selected Values

In Spring Cloud Config, the same application can receive different values depending on the profile and label requested by the client. A profile selects a configuration group by environment or feature; a label selects a repository version, typically a Git branch, tag, or commit. When multiple files declare the same property, the precedence order of the PropertySources determines the final value.

This lab sets up a Git config repository for the `orders-service` application, creates two labels `main` and `release-v1`, and calls Config Server with the profile combinations `dev`, `mysql`, `dev,mysql`, and `mysql,dev`. You will inspect the responses, identify the winning PropertySource, compare values across labels, and verify that the client is using the right configuration.

The goal is not just getting an HTTP 200 response. After each call, you should be able to explain: which application/profile/label the client requested, which revision Config Server read, which property source has the highest precedence, and why the final value was selected.

After completing this lab, you will be able to:

- Create a Git configuration repository with shared, per-application, and per-profile files.
- Create and distinguish branches and tags used as Config Server labels.
- Call the Environment endpoint with a single profile, multiple profiles, and different labels.
- Read `name`, `profiles`, `label`, `version`, and `propertySources` in the response.
- Explain the rule that the last profile has higher precedence when multiple profiles are active.
- Explain why an application-specific file can override a shared file.
- Verify the bound values in a Config Client.
- Distinguish content changes on the same label from changing the label a client requests.
- Document evidence so others can reproduce the results.

## 1. Problem Statement and Lab Architecture

A development team has an `orders-service` application. The application runs with shared configuration, profile-specific configuration, and application-specific configuration. The team maintains two configuration versions:

- `main`: configuration under active development.
- `release-v1`: configuration frozen for a release.

The application needs to fetch configuration from Config Server. We will inspect the same property `demo.timeout` across multiple profiles and labels to observe precedence.

~~~mermaid
flowchart LR
    G["Git config repository<br/>main / release-v1 / tag"] --> S["Spring Cloud Config Server"]
    C["orders-service<br/>profile + label"] -->|"GET /orders-service/{profile}/{label}"| S
    S --> E["Environment<br/>PropertySources + version"]
    E --> C
    C --> B["ConfigurationProperties bean"]
    B --> R["Runtime endpoint / actuator"]
~~~

Components:

| Component | Role in Lab |
|---|---|
| Git config repository | Stores `application*.yml` and `orders-service*.yml` |
| Branch `main` | Configuration under active development |
| Branch `release-v1` | A branch with different values for comparison |
| Tag `config-v1.0` | Immutable configuration milestone for a release |
| Config Server | Reads Git and exposes the Environment endpoint |
| Config Client | Requests configuration by application/profile/label |
| `DemoProperties` | Receives bound values for runtime verification |

You can use the Config Server and Config Client already available in your lab environment. The examples below use Config Server at `http://localhost:8888`.

## 2. Prepare the Git Config Repository

Create a separate repository directory, for example `C:/lab/config-repo` on Windows or `/work/config-repo` on Linux/macOS.

File structure:

~~~text
config-repo/
├── application.yml
├── application-dev.yml
├── application-mysql.yml
├── orders-service.yml
├── orders-service-dev.yml
└── orders-service-mysql.yml
~~~

Meaning:

- `application.yml`: shared configuration for all applications and profiles.
- `application-dev.yml`: shared configuration for the `dev` profile.
- `application-mysql.yml`: shared configuration for the `mysql` profile.
- `orders-service.yml`: configuration specific to `orders-service`.
- `orders-service-dev.yml`: configuration specific to `orders-service` when the `dev` profile is active.
- `orders-service-mysql.yml`: configuration specific to `orders-service` when the `mysql` profile is active.

Create each file with the following contents.

**application.yml**

~~~yaml
demo:
  message: shared-main
  timeout: 5s
  source: application.yml
  release: main
  datasource:
    platform: generic
~~~

**application-dev.yml**

~~~yaml
demo:
  message: shared-dev
  timeout: 2s
  source: application-dev.yml
  profile-marker: dev
~~~

**application-mysql.yml**

~~~yaml
demo:
  message: shared-mysql
  timeout: 1500ms
  source: application-mysql.yml
  datasource:
    platform: mysql
~~~

**orders-service.yml**

~~~yaml
demo:
  message: orders-main
  timeout: 4s
  source: orders-service.yml
  service-name: orders-service
~~~

**orders-service-dev.yml**

~~~yaml
demo:
  message: orders-dev
  timeout: 800ms
  source: orders-service-dev.yml
  profile-marker: orders-dev
~~~

**orders-service-mysql.yml**

~~~yaml
demo:
  message: orders-mysql
  timeout: 1200ms
  source: orders-service-mysql.yml
  datasource:
    url: jdbc:mysql://mysql.internal:3306/orders
~~~

The values `message`, `timeout`, and `source` are intentionally declared across multiple files. They let us see which file wins. Properties appearing in only one source, such as `demo.service-name` or `demo.datasource.url`, show that a property source can add keys without overwriting the entire configuration structure.

## 3. Create Two Labels with Different Contents

Initialize the `main` branch and commit the baseline configuration:

~~~powershell
Set-Location C:/lab/config-repo
git init -b main
git add .
git commit -m "Add baseline orders configuration"
~~~

If an older Git version does not support `git init -b`, run `git init`, then rename the current branch to `main`.

Create the `release-v1` branch from the current snapshot:

~~~powershell
git switch -c release-v1
~~~

On the `release-v1` branch, modify values so this label can be recognized in the response.

In **application.yml**:

~~~yaml
demo:
  message: shared-release-v1
  timeout: 6s
  source: application.yml
  release: release-v1
  datasource:
    platform: generic
~~~

In **orders-service.yml**:

~~~yaml
demo:
  message: orders-release-v1
  timeout: 5s
  source: orders-service.yml
  service-name: orders-service
~~~

In **orders-service-dev.yml**:

~~~yaml
demo:
  message: orders-dev-release-v1
  timeout: 900ms
  source: orders-service-dev.yml
  profile-marker: orders-dev-release-v1
~~~

In **orders-service-mysql.yml**:

~~~yaml
demo:
  message: orders-mysql-release-v1
  timeout: 1300ms
  source: orders-service-mysql.yml
  datasource:
    url: jdbc:mysql://mysql.internal:3306/orders
~~~

Keep `application-dev.yml` and `application-mysql.yml` unchanged compared to `main`. This helps distinguish values read from application/profile-specific files from values inherited from shared files.

Commit the release branch and create a tag:

~~~powershell
git add .
git commit -m "Prepare release v1 configuration"
git tag config-v1.0
~~~

Switch back to `main`:

~~~powershell
git switch main
~~~

Inspect branches, tags, and commits:

~~~powershell
git branch --list
git tag --list
git log --oneline --decorate -5
~~~

The expected output includes branch `main`, branch `release-v1`, and tag `config-v1.0`. Branch `release-v1` and tag `config-v1.0` both point to the release commit just created. A tag is a convenient milestone for reproducing configuration; a branch can continue changing with new commits.

If using a remote repository, push both branches and the tag:

~~~powershell
git push origin main
git push origin release-v1
git push origin config-v1.0
~~~

## 4. Configure Config Server to Read the Repository

Config Server needs a Git URI pointing to the lab repository and a default label explicitly set to `main`.

Ensure both applications use a Spring Cloud BOM compatible with the Spring Boot version. Config Server requires the `spring-cloud-config-server` dependency; Config Client requires `spring-cloud-starter-config`. The client application in this example also uses `spring-boot-starter-web` for the `/config-view` endpoint and `spring-boot-starter-actuator` for checking Environment/refresh. To avoid library version mismatches, do not specify individual starter versions when managed by the BOM.

Example **application.yml** for Config Server:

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
          uri: file:///C:/lab/config-repo
          default-label: main
          clone-on-start: true
~~~

Change `uri` to your actual repository path. If using a remote Git server, replace it with an HTTPS or SSH URI and configure credentials via secrets/environment variables according to your environment policy.

The Config Server application must enable the server:

~~~java
import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.cloud.config.server.EnableConfigServer;

@SpringBootApplication
@EnableConfigServer
public class ConfigServerApplication {

    public static void main(String[] args) {
        SpringApplication.run(
            ConfigServerApplication.class,
            args
        );
    }
}
~~~

Start Config Server and inspect the repository clone logs. Once the server is ready, test a call:

~~~powershell
curl.exe --fail --silent --show-error "http://localhost:8888/orders-service/dev/main"
~~~

The response should have `name` set to `orders-service`, profiles containing `dev`, `label` set to `main`, and the property sources from the repository. If the request returns no data, check the Git URI, repository read permissions, branch label, and filenames before proceeding.

## 5. Read the Environment Response Before Running the Client

Call the following URLs in sequence:

~~~powershell
curl.exe --fail --silent --show-error "http://localhost:8888/orders-service/dev/main"
curl.exe --fail --silent --show-error "http://localhost:8888/orders-service/mysql/main"
curl.exe --fail --silent --show-error "http://localhost:8888/orders-service/dev,mysql/main"
curl.exe --fail --silent --show-error "http://localhost:8888/orders-service/mysql,dev/main"
~~~

An Environment response typically includes these fields:

| Field | What to Observe |
|---|---|
| `name` | Application resolved by the server |
| `profiles` | Profiles applied |
| `label` | Requested/resolved label |
| `version` | Git revision if provided by the backend |
| `propertySources` | List of sources in precedence order |

Inspect the response and locate `demo.message`, `demo.timeout`, and `demo.source`. Do not just read the final value: check which PropertySources contain the property and which source appears first.

In an Environment response, a PropertySource appearing earlier has higher precedence than one appearing later. With the default repository, application- and profile-specific files appear ahead of shared files. When multiple profiles are active, the last profile has higher precedence than earlier profiles.

## 6. Test Each Profile on the `main` Label

Call the `dev` profile:

~~~powershell
curl.exe --fail --silent --show-error "http://localhost:8888/orders-service/dev/main"
~~~

Expected values:

| Property | Selected Value | Source |
|---|---|---|
| `demo.message` | `orders-dev` | `orders-service-dev.yml` |
| `demo.timeout` | `800ms` | `orders-service-dev.yml` |
| `demo.source` | `orders-service-dev.yml` | `orders-service-dev.yml` |
| `demo.release` | `main` | `application.yml` |
| `demo.datasource.platform` | `generic` | `application.yml` |

Explanation: `orders-service-dev.yml` matches both the application and the profile, so it has higher precedence than `application-dev.yml`, `orders-service.yml`, and `application.yml`. Properties not declared in higher-precedence sources can be inherited from lower-precedence sources.

Call the `mysql` profile:

~~~powershell
curl.exe --fail --silent --show-error "http://localhost:8888/orders-service/mysql/main"
~~~

Expected values:

| Property | Selected Value | Source |
|---|---|---|
| `demo.message` | `orders-mysql` | `orders-service-mysql.yml` |
| `demo.timeout` | `1200ms` | `orders-service-mysql.yml` |
| `demo.source` | `orders-service-mysql.yml` | `orders-service-mysql.yml` |
| `demo.datasource.platform` | `mysql` | `application-mysql.yml` |
| `demo.datasource.url` | `jdbc:mysql://mysql.internal:3306/orders` | `orders-service-mysql.yml` |

`demo.datasource.platform` is not present in the service-specific `orders-service-mysql.yml`, so the value from `application-mysql.yml` can still be used. `demo.datasource.url` exists only in the application-specific file, so it is supplied from that source.

## 7. Test Multiple Profiles and Reverse Profile Order

This is the key part of the lab. Call with `dev,mysql`:

~~~powershell
curl.exe --fail --silent --show-error "http://localhost:8888/orders-service/dev,mysql/main"
~~~

By Spring Boot profile rules, the last profile in the list has higher precedence. Therefore `mysql` overrides `dev` for conflicting keys.

The expected PropertySource order from highest to lowest in the default repository is:

1. `orders-service-mysql.yml`
2. `application-mysql.yml`
3. `orders-service-dev.yml`
4. `application-dev.yml`
5. `orders-service.yml`
6. `application.yml`

Selected values:

| Property | Value | Winning Source |
|---|---|---|
| `demo.message` | `orders-mysql` | `orders-service-mysql.yml` |
| `demo.timeout` | `1200ms` | `orders-service-mysql.yml` |
| `demo.datasource.platform` | `mysql` | `application-mysql.yml` |
| `demo.profile-marker` | `orders-dev` | `orders-service-dev.yml` |
| `demo.release` | `main` | `application.yml` |

Notice that `demo.profile-marker` is declared only in the `dev`-profile files. Because `orders-service-dev.yml` remains in the property source list, that property can still exist even though `mysql` has higher precedence for conflicting keys.

Now reverse the profile order:

~~~powershell
curl.exe --fail --silent --show-error "http://localhost:8888/orders-service/mysql,dev/main"
~~~

Expected precedence order:

1. `orders-service-dev.yml`
2. `application-dev.yml`
3. `orders-service-mysql.yml`
4. `application-mysql.yml`
5. `orders-service.yml`
6. `application.yml`

Conflicting keys now come from the `dev` profile file of `orders-service`:

| Property | Value | Winning Source |
|---|---|---|
| `demo.message` | `orders-dev` | `orders-service-dev.yml` |
| `demo.timeout` | `800ms` | `orders-service-dev.yml` |
| `demo.datasource.platform` | `mysql` | `application-mysql.yml` |
| `demo.profile-marker` | `orders-dev` | `orders-service-dev.yml` |
| `demo.release` | `main` | `application.yml` |

Why is `demo.datasource.platform` still `mysql`? Because `application-dev.yml` does not declare this key. The `application-mysql.yml` source still supplies the value even though `dev` is the highest-precedence profile. Precedence resolves each key individually; it does not discard lower-precedence PropertySources entirely.

If the response from your version has a different order than the table, use the actual `propertySources` as evidence and check the version/release train, repository implementation, and search locations configuration. Do not draw conclusions from filenames without inspecting the response.

## 8. Compare `main` and `release-v1` Labels

Call the same `dev` profile with the `main` label:

~~~powershell
curl.exe --fail --silent --show-error "http://localhost:8888/orders-service/dev/main"
~~~

Then call the `release-v1` label:

~~~powershell
curl.exe --fail --silent --show-error "http://localhost:8888/orders-service/dev/release-v1"
~~~

Comparison:

| Property | `dev/main` | `dev/release-v1` |
|---|---|---|
| `demo.message` | `orders-dev` | `orders-dev-release-v1` |
| `demo.timeout` | `800ms` | `900ms` |
| `demo.source` | `orders-service-dev.yml` | `orders-service-dev.yml` |
| `demo.release` | `main` | `release-v1` |

PropertySource names may look identical because both labels contain the same filenames. The values and `version` tell you which revision the server read. Check the `label` and `version` fields in the response to verify.

Also test the tag:

~~~powershell
curl.exe --fail --silent --show-error "http://localhost:8888/orders-service/dev/config-v1.0"
~~~

Because tag `config-v1.0` points to the `release-v1` commit at the time the tag was created, the resulting configuration must match that release content. If additional commits are made to branch `release-v1` after creating the tag, the branch may change while the tag still points to the old commit.

### What Role Does a Label Play?

- A branch is suitable for configuration under active development that can change with new commits.
- A tag is suitable for released configuration milestones that need to be reproducible.
- A commit ID identifies a specific revision, useful for investigation or exact rollback.
- The default label is used by Config Server when the request does not specify a label, according to server configuration.

In this lab, the default label is set to `main`, so requesting `/orders-service/dev` is equivalent to requesting configuration on that default label. Check Config Server's `default-label` if the result differs from expectations.

## 9. Test the Default Label and a Non-Existent Label

Call without passing a label:

~~~powershell
curl.exe --fail --silent --show-error "http://localhost:8888/orders-service/dev"
~~~

If Config Server sets `default-label: main`, the output must match `/orders-service/dev/main`.

Try a non-existent label:

~~~powershell
curl.exe --include "http://localhost:8888/orders-service/dev/no-such-label"
~~~

Observe the HTTP status and error body. Do not automatically assume the server falls back to `main`. Error behavior depends on the backend, server version, and label handling configuration; the point of this exercise is to recognize that the request could not read the intended revision and investigate the root cause.

Do not rely on non-existent labels as a fallback mechanism in production unless explicitly designed. Implicit fallbacks can cause clients to boot with configuration from a different release.

## 10. Connect the Config Client to Config Server

In `orders-service`, declare the application name, profiles, label, and Config Server URI.

Example client **application.yml**:

~~~yaml
spring:
  application:
    name: orders-service
  profiles:
    active: dev,mysql
  config:
    import: "configserver:http://localhost:8888"
  cloud:
    config:
      label: main

management:
  endpoints:
    web:
      exposure:
        include: health,info,env,configprops
  endpoint:
    env:
      show-values: when-authorized
    configprops:
      show-values: when-authorized
~~~

`spring.config.import` is Spring Boot's Config Data mechanism. In the lab, the import omits the `optional:` prefix so the application fails at startup if mandatory remote configuration cannot be fetched. If your goal is to test degraded mode, you can switch to `optional:configserver:...`, but you must provide local defaults and understand that the application may start without receiving remote properties.

`spring.cloud.config.label` chooses the label the client sends to the server. To test another label, change it to `release-v1` or `config-v1.0`, then restart the client to ensure the bootstrap fetch uses the new label.

### Bind Configuration to a Bean

Example using `@ConfigurationProperties`:

~~~java
import java.time.Duration;

import org.springframework.boot.context.properties.ConfigurationProperties;

@ConfigurationProperties(prefix = "demo")
public class DemoProperties {

    private String message;
    private Duration timeout;
    private String source;
    private String release;

    // Add getters and setters for the fields.
}
~~~

Register scanning:

~~~java
import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.boot.context.properties.ConfigurationPropertiesScan;

@SpringBootApplication
@ConfigurationPropertiesScan
public class OrdersServiceApplication {

    public static void main(String[] args) {
        SpringApplication.run(
            OrdersServiceApplication.class,
            args
        );
    }
}
~~~

Create an endpoint exposing only the non-sensitive lab properties:

~~~java
import java.util.Map;

import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
public class ConfigViewController {

    private final DemoProperties properties;

    public ConfigViewController(DemoProperties properties) {
        this.properties = properties;
    }

    @GetMapping("/config-view")
    public Map<String, Object> view() {
        return Map.of(
            "message", properties.getMessage(),
            "timeout", properties.getTimeout().toString(),
            "source", properties.getSource(),
            "release", properties.getRelease()
        );
    }
}
~~~

Call the endpoint:

~~~powershell
curl.exe --fail --silent --show-error "http://localhost:8080/config-view"
~~~

The returned values must match the prediction from Config Server's Environment endpoint for the corresponding application/profile/label. If they differ, also check local property sources, environment variables, system properties, and the client's refresh state.

Note: `Duration.toString()` typically formats values in ISO-8601, such as `PT0.8S` instead of the configured string `800ms`. Compare equivalent durations or reformat them before doing text comparisons.

## 11. Comprehensive Test Matrix

Run the requests and record the actual results in the table:

| Application | Profile | Label | Expected `demo.message` | Expected `demo.timeout` |
|---|---|---|---|---|
| orders-service | `dev` | `main` | orders-dev | 800ms |
| orders-service | `mysql` | `main` | orders-mysql | 1200ms |
| orders-service | `dev,mysql` | `main` | orders-mysql | 1200ms |
| orders-service | `mysql,dev` | `main` | orders-dev | 800ms |
| orders-service | `dev` | `release-v1` | orders-dev-release-v1 | 900ms |
| orders-service | `dev` | `config-v1.0` | orders-dev-release-v1 | 900ms |

For each row, record:

- The URL called.
- HTTP status.
- `name`, `profiles`, `label`, `version`.
- The order of `propertySources`.
- Final values of `demo.message` and `demo.timeout`.
- The file/PropertySource supplying the winning value.
- Explanation of why that source has the highest precedence.

If there is a discrepancy from the expected table, record the actual output first and then investigate the cause. Verify that the branch/tag was pushed or exists in Config Server's clone, filenames are exact, and `propertySources` are returned in the expected order.

## 12. Distinguishing Multiple Profiles from Multiple Labels

These two concepts control two different dimensions:

- Multiple profiles: instructs Config Server to combine configurations across multiple profiles, such as `dev,mysql`.
- Multiple labels: instructs the client to try or fetch configuration from multiple revision labels, depending on the Spring Cloud Config version and feature configuration.

In the main lab, we pass a single label per request so results are clear and easy to reproduce. You can extend this to a list of labels:

~~~yaml
spring:
  cloud:
    config:
      label: feature,main
~~~

Under the default behavior prior to Spring Cloud Config 4.2.0, the client tries labels sequentially until one is accepted. Starting in 4.2.0, if `spring.cloud.config.send-all-labels=true` is enabled and both client and server run supported versions, the client can send the label list in a single request so the server returns property sources from those labels. By default, `send-all-labels` is `false`.

Do not enable `send-all-labels` unilaterally when Config Server is running an older version. Check compatibility for both client and server in the release train documentation you are using. When verifying a specific label, calling a URL with a single explicit label remains the simplest and easiest-to-read approach.

## 13. Modify Configuration and Refresh the Client

Try a change on the `main` branch, such as changing `demo.timeout` in `orders-service-dev.yml` from `800ms` to `700ms`.

Commit the change:

~~~powershell
git switch main
git add orders-service-dev.yml
git commit -m "Tune dev timeout"
~~~

Query Config Server again:

~~~powershell
curl.exe --fail --silent --show-error "http://localhost:8888/orders-service/dev/main"
~~~

If the server returns the new value, the Git backend has picked up the new commit. A running client may still hold the old value until refreshed.

Send a local refresh if the client has exposed and secured the Actuator endpoint:

~~~powershell
curl.exe --request POST "http://localhost:8080/actuator/refresh"
~~~

Then check `/config-view` again. If the bean uses `@RefreshScope` or an appropriate rebinding mechanism, the value can update to the new configuration. A plain singleton holding fields bound at startup does not automatically change values just because the Environment changes.

If you change `spring.cloud.config.label` from `main` to `release-v1`, restart the client to perform a bootstrap fetch with the new label. Do not confuse changing contents on the same branch with switching to a different label.

In multi-instance deployments, Spring Cloud Bus can broadcast a refresh event to multiple clients. Verify that every instance fetched and applied the update successfully; a successful response from the publisher does not prove every instance updated its values.

## 14. Practice Questions and Required Explanations

Answer using evidence from the responses, not just a single value.

**Question 1.** With profile `dev,mysql` and label `main`, why is `demo.timeout` equal to `1200ms`?

Hint: identify the profile-specific files for `orders-service`, then compare the order of profiles `dev` and `mysql`.

**Question 2.** If you change the profile to `mysql,dev`, what is the value of `demo.timeout`? Why?

Hint: the last profile has higher precedence. Find the first PropertySource containing this key.

**Question 3.** With `dev,mysql`, why can `demo.profile-marker` still come from `orders-service-dev.yml` even though `mysql` has higher precedence?

Hint: a lower-precedence source can still supply keys not declared by higher-precedence sources.

**Question 4.** Why do `dev/main` and `dev/release-v1` have the same PropertySource names yet different timeout values?

Hint: filenames do not determine revision contents; inspect `label` and `version`.

**Question 5.** Do `dev/release-v1` and `dev/config-v1.0` produce the same results in the lab? Under what condition would they differ?

Hint: a branch can continue receiving commits; a tag stays on the commit it points to.

**Question 6.** If Config Server returns the new timeout but `/config-view` still shows the old value, what should you check?

Hint: client refresh, local property sources, bean binding, and `@RefreshScope`.

**Question 7.** If a request omits the label, which label does Config Server use? What evidence confirms this?

Hint: check `default-label` in Config Server and the `label` field in the response.

**Question 8.** If the `mysql` profile lacks `demo.message`, does that value disappear?

Hint: lower-precedence property sources can still provide keys not declared by higher-precedence sources.

## 15. Sample Explanation Table

A good answer presents both the order and the source of each key:

| Request | Highest-Precedence Source | `demo.timeout` | Reason |
|---|---|---|---|
| `dev/main` | `orders-service-dev.yml` | `800ms` | App-specific + profile-specific |
| `mysql/main` | `orders-service-mysql.yml` | `1200ms` | App-specific + profile-specific |
| `dev,mysql/main` | `orders-service-mysql.yml` | `1200ms` | `mysql` is the last profile |
| `mysql,dev/main` | `orders-service-dev.yml` | `800ms` | `dev` is the last profile |
| `dev/release-v1` | `orders-service-dev.yml` on release label | `900ms` | Same filename, different revision content |

For other properties, identify the winning source per key. Never conclude that a single PropertySource wins for every property; it wins only when it contains the requested key and outranks other sources containing that key.

## 16. Troubleshooting Mismatched Results

| Symptom | Possible Cause | How to Check |
|---|---|---|
| HTTP 404 or label read error | Branch/tag missing in remote or wrong label | `git branch`, `git tag`, check URI |
| `demo.timeout` is always `5s` | Only the shared base file was loaded | Check filenames and `propertySources` |
| Profile `dev,mysql` does not select mysql | Request profile order differs from expected or different server/repo | Check `profiles` field and PropertySource list |
| `release-v1` still returns old content | Config Server clone has not seen new commit or wrong label | Check Git revision and server logs |
| Config Server is correct but client is stale | Client has not refreshed or bean does not support updates | Check refresh output, Environment, and bean |
| Client picks local value | Environment variable/system property/local file overrides it | Check `/actuator/env/{property}` |
| Some instances show different revisions | Instances fetched at different times or inconsistent refresh | Record label/version on each instance |
| Tag and branch give different results | Branch received new commits after the tag was created | Compare commit IDs |

Notes to keep in mind:

- Ensure Config Server points to the right repository.
- Use explicit labels in URLs when testing.
- Do not rely on default branches unless `default-label` is configured.
- Do not use `optional:configserver:` if startup must fail when remote config is missing.
- Do not log or share the full Environment if secrets are present.
- Protect `/actuator/env`, `/actuator/configprops`, and refresh endpoints.
- Never commit passwords, tokens, or private keys to the Git config repository.

## 17. Extension: Testing Precedence with a New Property

Add a `demo.banner` property with different values across three files:

In **application.yml**:

~~~yaml
demo:
  banner: shared-banner
~~~

In **application-dev.yml**:

~~~yaml
demo:
  banner: dev-banner
~~~

In **orders-service-dev.yml**:

~~~yaml
demo:
  banner: orders-dev-banner
~~~

Commit the changes to `main`, then call:

~~~powershell
curl.exe --fail --silent --show-error "http://localhost:8888/orders-service/dev/main"
~~~

Explain why `demo.banner` is `orders-dev-banner`. Next, remove this key from `orders-service-dev.yml`, call again, and observe the value switch to the shared profile source. Then remove it from `application-dev.yml` and observe the fallback to `application.yml`.

This experiment demonstrates that precedence operates per key. When the highest-precedence source does not declare a property, Spring Environment continues searching subsequent sources.

## 18. Lab Completion Checklist

- [ ] Created a Git repository with shared, per-application, and per-profile files.
- [ ] Created branches `main` and `release-v1`.
- [ ] Created tag `config-v1.0` from the release commit.
- [ ] Config Server reads the right repository and default label.
- [ ] Called the Environment endpoint for profiles `dev` and `mysql`.
- [ ] Called the Environment endpoint for `dev,mysql` and `mysql,dev`.
- [ ] Recorded the order of `propertySources` for each request.
- [ ] Identified the selected values of `demo.message` and `demo.timeout`.
- [ ] Compared `main`, `release-v1`, and `config-v1.0`.
- [ ] Verified `label` and `version` in the responses.
- [ ] Bound values into `DemoProperties` in the Config Client.
- [ ] Verified runtime output via `/config-view`.
- [ ] Tested modifying configuration on the same label and refreshing the client.
- [ ] Distinguished refreshing content from changing the label requested by the client.
- [ ] Explained the results based on property sources and precedence.
- [ ] Kept secrets out of the repository and secured Actuator endpoints.

## 19. References

- [Spring Cloud Config — Environment Repository](https://docs.spring.io/spring-cloud-config/reference/server/environment-repository.html): application/profile/label resolution and profile precedence rules.
- [Spring Cloud Config — Client](https://docs.spring.io/spring-cloud-config/reference/client.html): Config Data import, how clients choose application/profile/label, and multi-label support.
- [Spring Cloud Config — Quickstart](https://docs.spring.io/spring-cloud-config/docs/current/reference/html/quickstart.html): Config Server and Config Client configuration examples.

Your lab results must explain why the same property changes when switching profiles, reversing profile order, or changing labels. Base your explanation on the Environment response, `propertySources`, and revision, then cross-check with the bean in the Config Client. Once you clearly distinguish that profiles choose configuration groups, labels choose repository versions, and PropertySources determine winning values, you can reproduce and explain running configurations rather than guessing from YAML files.
