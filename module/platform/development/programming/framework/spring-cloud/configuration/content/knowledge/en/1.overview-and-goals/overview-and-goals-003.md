# Concepts: Configuration Sources, Environments, Profiles, Labels, and Secrets

A Spring Boot application needs many values to run properly in each context: dependent service addresses, timeouts, log levels, connection limits, feature flags, and database connection details. When there are multiple applications and multiple environments, scattering these values across individual codebases makes configuration prone to drift, hard to inspect, and difficult to trace when changes happen.

Spring Cloud Config provides a centralized way to organize configuration. Config Server reads configuration from a source such as Git and serves it over HTTP; Config Client fetches that configuration at startup. The concepts of **configuration source**, **environment**, **profile**, **label**, and **secret** determine precisely which configuration set an application receives, from which version, and with what level of protection.

After this lesson, you will be able to:

- Distinguish between local configuration, centralized configuration, and a Git repository used as a configuration source.
- Explain the relationships among application name, environment, Spring profile, and Git label.
- Read the structure of a configuration repository and Spring Cloud Config Server endpoints.
- Determine how duplicate keys are resolved according to precedence order.
- Choose secure approaches for storing and distributing secrets.
- Describe how to update configuration using refresh or Spring Cloud Bus and how to govern changes.

## 1. How Does Spring Cloud Config Organize Configuration?

You can picture the configuration flow as having three components:

1. **Configuration repository** stores configuration files. In the common model, this repository is a Git repository with commit history, branches, and tags.
2. **Config Server** connects to the configuration repository, finds the files matching a request, and exposes them over HTTP.
3. **Config Client** is a Spring Boot application that declares how to connect to Config Server. The client receives property sources from the server and places them into the Spring Environment for the application to use.

For example, a system has three applications: <code>order-service</code>, <code>inventory-service</code>, and <code>payment-service</code>. Instead of each application storing its own copy of configuration for every environment, the development team can use a single Config Server and a shared Git repository. Shared values are declared once; values specific to each application or profile are placed in their corresponding files.

Config Server does not dictate the application's entire business behavior on its own. It distributes properties organized within the configuration source. The application remains responsible for reading and using properties correctly, while the operations team is responsible for controlling the source, access permissions, and configuration versions.

A configuration lookup request is typically identified by three parts:

| Component | Meaning | Example |
|---|---|---|
| Application | Name of the application being configured, usually taken from <code>spring.application.name</code> | <code>inventory-service</code> |
| Profile | Profile currently active on the client | <code>dev</code>, <code>prod</code> |
| Label | Git label indicating which configuration version or branch to read | <code>main</code>, <code>release-2026.11</code>, commit hash |

These three parts answer three different questions: **which application**, **which configuration variant**, and **which version to read configuration from**.

## 2. Configuration Sources: Where Do Values Come From?

A configuration source is where the properties an application needs to read are stored. In a Spring Boot application, a source can be YAML or properties files packaged with the application, environment variables, startup arguments, a secret management system, or a centralized configuration service.

### Local Configuration

Local configuration resides within the application's deployment bundle, usually consisting of <code>application.yml</code>, <code>application.properties</code>, and profile-specific files. This is convenient for simple defaults, experimentation, or small applications. However, when multiple services share a value, the team may have to edit multiple places and struggle to keep copies consistent.

### Centralized Configuration with Config Server

With Spring Cloud Config, configuration is placed in a dedicated repository. Config Server reads that repository and returns property sources matching the client's application name, profile, and label. This allows teams to view change history via Git, require reviews before merging, and roll back to a known version.

A common Git repository layout:

~~~text
config-repo/
├── application.yml
├── application-dev.yml
├── application-prod.yml
├── inventory-service.yml
├── inventory-service-dev.yml
├── inventory-service-prod.yml
├── order-service.yml
└── order-service-prod.yml
~~~

Filenames express the scope of application:

- <code>application.yml</code>: default configuration that can be shared across multiple applications.
- <code>application-prod.yml</code>: shared configuration for applications running with the <code>prod</code> profile.
- <code>inventory-service.yml</code>: configuration specific to <code>inventory-service</code>, applied across profiles.
- <code>inventory-service-prod.yml</code>: configuration specific to <code>inventory-service</code> when the <code>prod</code> profile is active.

For example, <code>application.yml</code> may contain default log levels and shared limits. <code>inventory-service-dev.yml</code> contains the service address for development; <code>inventory-service-prod.yml</code> contains the internal address for the production environment. These files are configuration data and do not need to contain application Java code.

~~~yaml
# application.yml
logging:
  level:
    root: INFO

service-client:
  connect-timeout: 2s
~~~

~~~yaml
# inventory-service-dev.yml
inventory:
  api-base-url: http://localhost:8091
~~~

~~~yaml
# inventory-service-prod.yml
inventory:
  api-base-url: https://inventory.internal
~~~

Applications read properties using familiar Spring mechanisms such as <code>@Value</code> or <code>@ConfigurationProperties</code>. For groups of related properties, <code>@ConfigurationProperties</code> generally helps bundle configuration into a clear, testable, and maintainable type.

Place shared default values in the broad scope, then override only the differences that are truly necessary at the application or profile scope. This organization reduces duplication and helps readers recognize what is a general rule and what is an exception.

## 3. Environments and Spring Profiles

These two concepts often appear together, yet they have different meanings.

**Environment** describes the deployment and operational context of an application. Common environments are <code>dev</code> (development), <code>test</code> (testing), <code>staging</code> (pre-production), and <code>prod</code> (production). Each environment has its own infrastructure, data, access permissions, service addresses, and operational requirements.

**Spring profile** is Spring's mechanism for selecting a group of configurations or beans suited to a runtime scenario. Profiles are activated via <code>spring.profiles.active</code>, the <code>SPRING_PROFILES_ACTIVE</code> environment variable, or startup arguments. Config Client sends its active profiles to Config Server to receive the corresponding configuration files.

In a simple system, a team may use the <code>dev</code> profile for the development environment and <code>prod</code> for the production environment. However, this relationship does not have to be one-to-one. One environment can activate multiple profiles, such as <code>prod,metrics</code>; the <code>metrics</code> profile can enable monitoring configuration while <code>prod</code> selects production service addresses and resource limits.

| Perspective | Environment | Spring profile |
|---|---|---|
| Answers the question | Where is the application deployed, and on what infrastructure? | Which set of configurations and beans should Spring apply? |
| Example | <code>dev</code>, <code>staging</code>, <code>prod</code> | <code>dev</code>, <code>prod</code>, <code>metrics</code>, <code>cloud</code> |
| Scope | Deployment and operations workflow | Spring's configuration mechanism |
| Relationship | May correspond to a profile by team convention | Can be used independently or combined across multiple profiles |

A profile does not create a deployment environment by itself. Activating <code>prod</code> only selects configuration named <code>prod</code>; the team must still ensure the application is actually deployed to production infrastructure, has appropriate permissions, and connects to the right services.

When configuration needs to vary by environment, align naming conventions between the deployment pipeline and <code>spring.profiles.active</code>. Avoid letting a pipeline deploy to production while the application still runs with the <code>dev</code> profile, because the application could pick up wrong addresses, limits, or development-only behavior.

## 4. Label: Selecting the Configuration Version in Git

A profile selects the configuration **variant**; a label selects the **source version** containing that variant.

When Config Server uses a Git backend, a label typically points to a branch, tag, or commit. For example:

- <code>main</code> points to the primary configuration development branch.
- <code>release-2026.11</code> points to a released tag.
- <code>a1b2c3d</code> represents a specific commit.

If the client does not specify a label, Config Server uses the default label configured on the server. With a Git backend, the property commonly used to set this value is <code>spring.cloud.config.server.git.default-label</code>.

Labels directly affect reproducibility. If production always pulls configuration from the <code>main</code> branch, the branch content can change over time; two startups of the exact same application version could therefore receive different configuration. Pinning production to a release tag or an approved commit makes it possible to determine the exact configuration set running. Development branches remain useful for environments that need to receive frequent new changes.

Example of three requests:

| Request | Application | Profile | Label | Purpose |
|---|---|---|---|---|
| Local development | <code>inventory-service</code> | <code>dev</code> | <code>main</code> | Testing configuration under development |
| Release testing | <code>inventory-service</code> | <code>staging</code> | <code>release-2026.11</code> | Verifying finalized configuration |
| Production runtime | <code>inventory-service</code> | <code>prod</code> | <code>release-2026.11</code> | Using the exact approved configuration set |

A label is neither an environment name nor a profile name. A single label can contain many files for many applications and profiles; the profile is used to select the matching files inside the Git version that the label points to.

## 5. Connecting Config Server and Config Client

The following example illustrates a Config Server reading a Git repository and listening on port <code>8888</code>. The actual repository URI and credentials must be supplied via secure deployment configuration.

~~~yaml
# Config Server configuration
server:
  port: 8888

spring:
  cloud:
    config:
      server:
        git:
          uri: https://git.example.com/platform/config-repo.git
          default-label: main
~~~

On the client side, declare the application name, profile, and Config Server. With modern Spring Boot, the Config Data API allows using <code>spring.config.import</code> to load configuration from Config Server:

~~~yaml
# Initial configuration of inventory-service
spring:
  application:
    name: inventory-service
  profiles:
    active: dev
  config:
    import: "optional:configserver:http://localhost:8888"
  cloud:
    config:
      label: main
~~~

The value of <code>spring.application.name</code> specifies the application Config Server should look up. The <code>dev</code> profile selects the configuration variant. <code>spring.cloud.config.label</code> specifies which Git version to read.

The <code>optional:</code> prefix lets the application continue starting when Config Server is unreachable; in that case, the application may fall back to only the other available configuration sources. This is helpful in some development environments, but it can mask configuration distribution failures if the application strictly requires centralized configuration. For services that need remote configuration to start safely, consider declaring a required import and designing Config Server availability accordingly.

You can check how Config Server resolves a request using the endpoint:

~~~http
GET http://localhost:8888/inventory-service/dev/main
~~~

The endpoint has the form <code>/{application}/{profile}/{label}</code>. The response contains the property sources that the client can load. When checking, verify that the application name, profile, and label match what you expect; a successful HTTP response can still return the wrong configuration set if any one of the three values was chosen incorrectly.

## 6. Precedence Order When Multiple Sources Declare the Same Property

A property can appear in multiple places: a shared file, an application-specific file, a profile-specific file, local configuration, environment variables, or startup arguments. Spring needs a precedence rule to decide the effective value.

There are two layers to consider.

### Precedence Among Files in the Configuration Repository

In Config Server's typical organization, configuration is merged from broader scope to narrower scope. For example, for <code>inventory-service</code> and profile <code>prod</code>, the relevant files may include:

1. <code>application.yml</code>
2. <code>application-prod.yml</code>
3. <code>inventory-service.yml</code>
4. <code>inventory-service-prod.yml</code>

Values in files specialized for the application and profile can override shared values. Thus, if <code>application.yml</code> sets <code>service-client.connect-timeout</code> to <code>2s</code> while <code>inventory-service-prod.yml</code> sets it to <code>1s</code>, the application can receive <code>1s</code> from the more specific source. Inspect the <code>propertySources</code> list returned by Config Server when you need to confirm the actual order.

### Precedence Among Property Sources on the Application Side

After the client loads configuration, Spring Boot resolves properties from the property sources in the Spring Environment. The exact order depends on the Spring Boot version, how Config Data imports are declared, and Spring Cloud Config's override policy. Parameters such as <code>spring.cloud.config.allowOverride</code>, <code>spring.cloud.config.overrideNone</code>, and <code>spring.cloud.config.overrideSystemProperties</code> control which local sources are allowed to override remote sources; they must be configured intentionally and according to the version in use.

Startup arguments, Java system properties, and environment variables are commonly used to supply per-deployment values. They can also have higher precedence than configuration in files. Therefore, do not look at a single YAML file and conclude that it is the value the application is actually using.

When a value is not as expected:

- Identify the exact property name and every place where that property is declared.
- Check the application, profile, and label the client actually sends.
- Inspect the list of property sources and value origins in the Spring Environment.
- Review Config Server override policies along with environment variables or startup arguments.

Actuator provides the <code>env</code> endpoint to help inspect the property environment and the origin of certain values. This endpoint can expose sensitive information if display settings are misconfigured; restrict access to authorized users and mask sensitive data according to operational policy.

## 7. Secrets and Sensitive Data

Secrets are values that unauthorized parties must not read or use, such as database passwords, access tokens, signing keys, certificates, and service credentials. These values must be managed differently from ordinary configuration such as log levels or timeouts.

A Git repository may be accessed by many people and pipelines. Commit history can also retain values that were removed in newer commits. Therefore, do not place plain-text secrets in the configuration repository, even if the repository is private. Removing a value from the current file does not remove it from Git history; if a secret has been committed, revoke or rotate the secret and clean up history according to your organization's security process.

Common options include:

- **Secret manager or Vault:** store secrets in a dedicated system, grant read permissions by service identity, and audit access activity.
- **Environment variables or deployment platform secret mounts:** the pipeline or platform injects secrets into the process at runtime. Restrict read access and avoid printing values to logs.
- **Encrypting values in the configuration source:** Spring Cloud Config supports property encryption/decryption mechanisms. Encrypted values can be stored in Git; Config Server uses a separately managed key to decrypt when needed.

With Spring Cloud Config's encryption mechanism, encrypted values are typically marked with the <code>{cipher}</code> prefix. Config Server needs an appropriate encryption key, such as a symmetric key or keystore configuration. The key must be stored outside the configuration repository and protected by a suitable key management mechanism. If ciphertext lives in Git while the decryption key also lives in the same repository, the protection goal is practically defeated.

Encryption does not replace access control. Combine the following layers of protection:

1. Use HTTPS between clients and Config Server; authenticate clients and restrict read access by application or operations group.
2. Restrict read permissions on the repository and encryption keys; separate configuration repository administration permissions from secret viewing permissions.
3. Do not write tokens, passwords, or sensitive configuration contents to logs, error messages, or diagnostic data.
4. Do not expose endpoints that return configuration or sensitive Actuator endpoints to untrusted networks.
5. Rotate secrets periodically and immediately upon any sign of exposure; verify that services have picked up the new values.

Whether secrets come from Vault, environment variables, or Config Server, the application may still hold plain-text values in memory while using them. Consequently, process access permissions, logs, heap dumps, and diagnostic channels also fall within the scope of secret protection.

## 8. Configuration Refresh and Spring Cloud Bus

Config Client typically loads configuration during startup. When a new commit is pushed to the Git repository, running applications do not automatically reload every value just because the repository changed. Teams need a refresh mechanism or planned restarts.

With properly configured Spring Boot Actuator and Spring Cloud, an application can enable the refresh endpoint. Beans annotated with <code>@RefreshScope</code> are recreated on refresh; beans configured via <code>@ConfigurationProperties</code> can be rebound according to the refresh mechanism of the version in use.

Example endpoint configuration:

~~~yaml
management:
  endpoints:
    web:
      exposure:
        include: health,info,refresh
~~~

Once the endpoint is enabled and protected by authentication, operators can send a <code>POST /actuator/refresh</code> request to an instance to trigger a configuration reload. Test with real beans beforehand: not every library, connection, or already-initialized object can change safely during a refresh. Some changes still require restarting the service.

In a system with many instances, calling refresh on each instance one by one adds operational overhead. **Spring Cloud Bus** solves broadcasting change notifications to applications participating in the same bus. The bus typically uses a broker such as RabbitMQ or Kafka. When one instance receives a refresh event, related instances can also receive the notification and update their configuration.

The endpoint commonly used to broadcast the event is <code>POST /actuator/busrefresh</code>, depending on Spring Cloud Bus configuration and version. This endpoint must have restricted access as a wide-impact operational action. An accidentally sent refresh event can cause many instances to reload configuration simultaneously.

An update procedure should include: pushing the change to Git, verifying the version and contents, sending the refresh signal, confirming instances received the configuration, and observing logs and metrics afterward. For changes affecting connections or resources, consider rolling refreshes in batches or controlled redeployments.

## 9. Configuration Change Governance

Centralized configuration can affect multiple applications at the same time. A small mistake in a shared file can impact every service using that file. Therefore, configuration changes must be governed like code changes.

A practical workflow may include:

1. **Create clearly scoped changes:** specify the application, profile, property, reason, and affected services.
2. **Review via Git:** use pull requests, approvers, and branch protection. Changes to shared values should be reviewed by platform owners.
3. **Automated checks:** validate YAML syntax, data types, critical property names, and internal rules. Integration tests can be run against Config Server to confirm the expected configuration set is returned.
4. **Promote across environments:** verify in <code>dev</code>, then <code>test</code> or <code>staging</code>, before promoting the approved label to <code>prod</code>.
5. **Pin versions and keep an audit trail:** use tags or commits for released configuration; record the application, profile, label, timestamp, and approver.
6. **Refresh and observe:** verify instances loaded the expected version; monitor startup errors, connections, logs, and operational metrics.
7. **Roll back when needed:** switch back to a known-good label or commit, then refresh or redeploy according to procedure.

For production, labels pointing to immutable tags or commits aid state reproducibility. If a mutable branch is used, clearly define who is allowed to update the branch and how to record which version each deployment used.

Permissions should also be separated by responsibility. Developers can propose configuration for their own service; platform owners review shared values; operators approve changes affecting production; application accounts only have permission to read the sources they need. This separation of duties reduces the risk that a single compromised account can modify or read all configuration.

## 10. End-to-End Example: One Application Across Environments

Suppose <code>inventory-service</code> runs in <code>dev</code>, <code>staging</code>, and <code>prod</code>. The team has a Git repository containing shared files and application-specific files. When the application starts, the following steps occur:

1. The deployment pipeline sets <code>spring.application.name=inventory-service</code>.
2. The pipeline sets the profile matching the environment, such as <code>staging</code>.
3. The client connects to Config Server and requests application <code>inventory-service</code>, profile <code>staging</code>, label <code>release-2026.11</code>.
4. Config Server reads the exact Git version and merges matching sources, from shared configuration to service-specific configuration.
5. The client loads property sources into the Spring Environment. If the same key has multiple values, Spring applies the configured precedence order.
6. The application starts with the appropriate service addresses and limits. Secrets are retrieved from a protected source or decrypted using a separately managed key.
7. When changes are needed, the team creates a new commit, reviews, tests, releases a new label, and refreshes or redeploys the service.

If <code>inventory-service-prod.yml</code> has an incorrect value, the team can trace back from the running label version to the Git commit, pull request, and approver. If recovery is needed, the team can switch the client back to a label confirmed to work well. Git history and deployment metadata make investigation evidence-based.

## 11. Common Misconceptions to Avoid

| Misconception | Correct understanding |
|---|---|
| Environment and profile are the same concept | An environment is the deployment context; a profile is Spring's configuration selection mechanism. |
| Profile determines configuration version | Profile selects the variant; label selects the branch, tag, or commit in the Git source. |
| Application name is just for display | <code>spring.application.name</code> is used by Config Server to locate the application's specific configuration. |
| Private Git can store plain-text passwords | Private repositories still have history and multiple access accounts; secrets require dedicated storage and protection controls. |
| A new commit immediately updates all instances | Instances usually need a refresh or restart; Bus can broadcast notifications to multiple instances. |
| Refresh guarantees every change takes effect | Only components supporting the refresh mechanism update safely; some changes require a restart. |
| Deleting a secret from the file is enough | Secrets may remain in Git history; exposed values must be revoked or rotated. |

## 12. Checklist When Designing Centralized Configuration

- [ ] Each application has a stable <code>spring.application.name</code> consistent with configuration filenames.
- [ ] Profile conventions between pipelines and deployment environments are standardized.
- [ ] Labels for each environment are clearly defined; production uses traceable versions.
- [ ] Shared configuration and service-specific configuration are placed in their proper scopes, minimizing duplicate declarations.
- [ ] The team understands precedence order among property sources and knows how to inspect effective values.
- [ ] Secrets are not committed in plain text; decryption keys are managed outside the Git repository.
- [ ] Config Server, Actuator endpoints, and the Bus broker are authenticated with restricted access permissions.
- [ ] Configuration changes have review, validation, release audit trails, and rollback plans.
- [ ] The refresh procedure has been tested with real beans and connections.
- [ ] After each update, the team verifies that instances received the expected application, profile, and label.

When these concepts are properly organized, Spring Cloud Config helps multiple Spring Boot applications share a versioned configuration source, receive the right variant by profile, and track versions by label. Controlling precedence order, protecting secrets, refreshing safely, and governing changes ensure configuration is distributed consistently throughout development and operations.
