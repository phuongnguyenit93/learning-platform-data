# Separating Shared Configuration from Service-Specific Configuration

A platform with multiple Spring Boot applications typically has two categories of configuration. The first category consists of values with shared meaning, such as logging conventions, time formats, certain default timeouts, or observability settings. The second category consists of values dependent on an individual service, such as listening port, queue names, API URLs, datasources, processing limits, or that service's own retry policy.

If everything is copied into each configuration file, shared values easily drift and updates become tedious. If everything is crammed into a single shared file, a change for one service can accidentally affect other services. Designing a repository for Spring Cloud Config requires balancing reuse against ownership boundaries: place a value at the broadest scope where it is genuinely valid, then supplement it with service-specific configuration where responsibility is clear.

This lesson explains how to separate shared configuration from service-specific configuration, how to choose a Git repository structure, how to coordinate application/profile/label, how to verify final values, and how to govern changes to reduce blast radius.

After this lesson, you will be able to:

- Identify which properties should be shared and which must belong to a single service.
- Design the file and directory structure for a Spring Cloud Config repository.
- Use default configuration and overrides by application or profile.
- Choose between a shared repository, per-application directories, and separate repositories.
- Control duplicate keys, impact scope, and configuration ownership.
- Inspect actual property sources and release changes traceably.

## 1. The Separation Principle: Share Only When Semantics Are Truly Identical

Do not decide configuration scope merely because two services currently happen to share the same value. Two properties with identical values today may carry different operational meanings and evolve in different directions in the future.

For example, <code>orders-service</code> and <code>inventory-service</code> both currently have an HTTP timeout of <code>2s</code>. If both use the same HTTP client library, the same load profile, and the same latency requirements, a default value can live in shared scope. However, if one service calls a fast internal system while the other calls a high-latency external provider, the timeout belongs in service-specific configuration even if the numbers happen to match right now.

A property is a good candidate for sharing when:

- It has the same meaning across the services that consume it.
- Those services have the same security and operational requirements for that property.
- Changes to the value should be reviewed and released together.
- A team or owner is responsible for the shared default.
- Services can override it intentionally if they have different needs.

A property should be placed per service when it describes that service's resources, behavior, or boundaries. For example:

- <code>spring.application.name</code>, HTTP port, or application name.
- URLs of dependent services, topic names, queue names, or consumer groups.
- Datasource, schema, pool size, and service-specific connection limits.
- Timeouts, retries, or circuit breakers tied to a specific call flow.
- Feature flags, business quotas, or data-processing policies of the service.
- Identity credentials and access permissions intended for a single application.

The practical rule is: **put defaults in shared scope when services are governed by a common policy; put differences in service scope when the decision belongs to that service's responsibility.** Never put plaintext secrets into Git simply to reuse a value across multiple applications.

## 2. Flat Structure: The Simplest Way to Start

The Spring Cloud Config Git backend supports file naming conventions based on application and profile. For small repositories or a moderate number of services, a flat structure is usually easy to understand and verify:

~~~text
config-repo/
├── application.yml
├── application-dev.yml
├── application-prod.yml
├── orders-service.yml
├── orders-service-dev.yml
├── orders-service-prod.yml
├── inventory-service.yml
├── inventory-service-dev.yml
├── inventory-service-prod.yml
├── payment-service.yml
└── payment-service-prod.yml
~~~

Meaning of the files:

| File | Scope |
|---|---|
| <code>application.yml</code> | Default values shared across applications |
| <code>application-dev.yml</code> | Shared values when the <code>dev</code> profile is active |
| <code>application-prod.yml</code> | Shared values when the <code>prod</code> profile is active |
| <code>orders-service.yml</code> | Values specific to <code>orders-service</code>, used across profiles |
| <code>orders-service-prod.yml</code> | Values specific to <code>orders-service</code> when running with the <code>prod</code> profile |
| <code>inventory-service.yml</code> | Values specific to <code>inventory-service</code>, used across profiles |
| <code>payment-service-prod.yml</code> | Values specific to <code>payment-service</code> under the <code>prod</code> profile |

The application name sent by the client—typically taken from <code>spring.application.name</code>—must match the filename convention. The profile determines which configuration variant to load. The label determines which Git version the server reads. These three concepts have distinct roles: application name selects the service, profile selects the environment or conventional behavior group, and label selects the repository version.

For example, when <code>orders-service</code> sends a request with the <code>prod</code> profile, Config Server can aggregate the matching shared and application-specific configuration sources from the selected label. Another application such as <code>inventory-service</code> receives its own files while still inheriting shared defaults.

### Example of Shared Values

Suppose every service shares a logging standard and a default timeout for routine HTTP operations:

~~~yaml
# application.yml
logging:
  level:
    root: INFO

platform:
  observability:
    tracing-enabled: true

http-client:
  connect-timeout: 2s
  read-timeout: 5s
~~~

These values belong here only if they are genuinely a shared standard. Do not place a specific API URL or a single service's queue name in <code>application.yml</code>, because other applications could receive properties they do not use or interpret differently.

### Example of Service-Specific Configuration

<code>orders-service.yml</code> can describe the dependencies and limits specific to the orders service:

~~~yaml
# orders-service.yml
server:
  port: 8081

orders:
  reservation:
    endpoint: http://inventory-service
    timeout: 1500ms
  events:
    topic: orders.events
~~~

<code>inventory-service.yml</code> describes resources specific to the inventory service:

~~~yaml
# inventory-service.yml
server:
  port: 8082

inventory:
  events:
    topic: inventory.events
  allocation:
    max-items-per-request: 100
~~~

<code>payment-service.yml</code> can declare the payment property group:

~~~yaml
# payment-service.yml
server:
  port: 8083

payment:
  provider:
    connect-timeout: 3s
    read-timeout: 10s
~~~

Even though the files live in the same repository, each application file has a clear ownership boundary. The service team can review service-specific values; the platform team reviews changes to <code>application.yml</code> because they can impact multiple services.

## 3. Profile-Specific Configuration: Override Only What Differs

An environment often needs some values to differ, but not every property should be repeated across every file. Keep shared values in the baseline file and override only the properties that actually change.

For example, <code>application.yml</code> defines default timeouts:

~~~yaml
# application.yml
http-client:
  connect-timeout: 2s
  read-timeout: 5s
~~~

In production, the team may increase the shared read timeout for services where it fits:

~~~yaml
# application-prod.yml
http-client:
  read-timeout: 7s
~~~

A service with stricter or special requirements can override further:

~~~yaml
# payment-service-prod.yml
payment:
  provider:
    read-timeout: 12s
~~~

The example above illustrates two different scopes. <code>application-prod.yml</code> adjusts the shared default for the profile; <code>payment-service-prod.yml</code> adjusts only payment-specific properties. There is no need to copy the entire <code>http-client</code> block or every other property into the service-specific file if they do not change.

This structure makes differences across environments easy for readers to spot. When a value does not appear in a specific file, it can still be inherited from the shared source. When a service needs a different value, the team overrides it in the appropriate application/profile file.

Note that <code>dev</code>, <code>test</code>, <code>staging</code>, and <code>prod</code> are organizational conventions. A Spring profile is a mechanism for selecting configuration and beans; it does not by itself guarantee the application is running on the corresponding infrastructure. The deployment pipeline must set the profile matching the environment and verify that the client sends the right profile to Config Server.

## 4. A Combined Example Across Configuration Layers

Suppose three services share observability standards and default timeouts, yet have their own URLs, ports, and business limits. A flat repository might contain:

~~~text
config-repo/
├── application.yml
├── application-prod.yml
├── orders-service.yml
├── orders-service-prod.yml
├── inventory-service.yml
├── inventory-service-prod.yml
├── payment-service.yml
└── payment-service-prod.yml
~~~

<code>application.yml</code> contains shared conventions:

~~~yaml
logging:
  level:
    root: INFO

management:
  endpoint:
    health:
      show-details: never

http-client:
  connect-timeout: 2s
  read-timeout: 5s
~~~

<code>application-prod.yml</code> adjusts only the shared policy for production:

~~~yaml
logging:
  level:
    root: WARN

http-client:
  connect-timeout: 1s
~~~

<code>orders-service.yml</code> contains orders-specific configuration:

~~~yaml
server:
  port: 8081

orders:
  inventory:
    base-url: http://inventory-service
  events:
    topic: orders.events
~~~

<code>orders-service-prod.yml</code> updates endpoints and limits for production:

~~~yaml
orders:
  inventory:
    base-url: https://inventory.internal
  reservation:
    max-retries: 2
~~~

<code>inventory-service.yml</code> might contain:

~~~yaml
server:
  port: 8082

inventory:
  allocation:
    max-items-per-request: 100
  events:
    topic: inventory.events
~~~

For a request to <code>orders-service/prod/&lt;label&gt;</code>, Config Server finds the matching shared configuration and application-specific configuration. The application can receive the <code>WARN</code> log level from shared production configuration, port and topic from orders-specific configuration, and the production inventory URL from the profile-specific file.

Do not rely on guesswork to know exactly which source wins when the same key appears in multiple property sources. Inspect Config Server's Environment response, the <code>propertySources</code> list, and the precedence order in the client's Spring Environment. Direct verification is especially important when a property is declared across <code>application.yml</code>, profile files, and service files.

## 5. Choosing How to Organize the Repository

There is no single structure that fits every organization. Three common approaches exist and can be combined depending on scale and ownership.

### One Shared Repository, Flat Files

Example:

~~~text
config-repo/
├── application.yml
├── application-prod.yml
├── orders-service.yml
├── inventory-service.yml
└── payment-service.yml
~~~

Best suited when the number of services is still small, a platform team manages configuration centrally, and the shared review process is clear.

Advantages:

- Easy to see the entire configuration and shared relationships.
- Easy to search for duplicated keys.
- A single commit can update related values in the same release.
- Config Server only needs to connect to one repository.

Points to manage:

- Multiple teams editing the same repository can cause review contention.
- Git permissions are usually at repository level; separating read access per service is hard without additional mechanisms.
- Changes to shared files have a wide blast radius.
- A growing repository can make reviews and validation harder.

### One Repository, Split into Directories by Scope

As the number of services grows, you can use search paths to organize configuration into directories:

~~~text
config-repo/
├── shared/
│   ├── application.yml
│   └── application-prod.yml
├── orders-service/
│   ├── orders-service.yml
│   └── orders-service-prod.yml
├── inventory-service/
│   ├── inventory-service.yml
│   └── inventory-service-prod.yml
└── payment-service/
    ├── payment-service.yml
    └── payment-service-prod.yml
~~~

The Config Server Git backend supports configuring <code>search-paths</code>. Example:

~~~yaml
spring:
  cloud:
    config:
      server:
        git:
          uri: https://git.example.com/platform/config-repo.git
          default-label: main
          search-paths:
            - shared
            - '{application}'
~~~

In this example, the server searches for configuration in the shared directory and the directory matching the requested application name. The <code>{application}</code> placeholder is replaced by the application name in the request. Additional placeholders can be used as needed, but verify how search paths are applied in your project's Spring Cloud Config version.

Directory partitioning makes the repository easier to navigate and helps service teams find their own configuration area. However, directories do not automatically create a security boundary. If everyone has read access to the entire repository, they can still read other services' files. Search paths also do not replace authorization rules.

When using multiple search paths, inspect the order and property sources returned by the server. If the same key is declared in both <code>shared</code> and a service directory, verify the outcome against the actual response rather than assuming directory order alone determines precedence.

### Separate Repositories by Service or Business Domain

Example:

~~~text
platform-config/
orders-config/
inventory-config/
payment-config/
~~~

This fits when service teams have substantially different release lifecycles, access permissions, sensitivity levels, or approval workflows.

Advantages:

- Read/write permissions can be enforced per repository.
- Service teams manage their own configuration history and reviews independently.
- Changes in one service repository do not share commits with other services.
- Release lifecycles and branch protection workflows can be decoupled.

Costs to account for:

- Config Server must manage multiple URIs and credentials.
- Shared changes may require updates across multiple repositories.
- Consistent version/label conventions are needed across sources.
- When combining multiple repositories, you must verify precedence order and behavior when a backend fails.
- Operations, auditing, and credential synchronization become more complex.

If you choose multiple repositories, you can configure multiple Git repositories by application pattern or use a composite repository mechanism. Clearly define which repository serves which application, how conflicts are resolved when multiple sources provide the same key, and whether an unavailable source fails the request.

## 6. Dividing Ownership and Avoiding Overly Broad Shared Configuration

A repository is only a storage location. To keep configuration easy to operate, teams must define who owns each scope and who has permission to modify it.

A reference responsibility model:

| Scope | Typical Owner | Example Changes |
|---|---|---|
| Platform defaults | Platform team | Logging standards, tracing, default timeouts |
| Environment configuration | Platform/operations team | Default values for staging or production |
| Service-specific configuration | Service owning team | Dependency URLs, queues, pool sizes, business limits |
| Secrets | Service owner and security/operations team | Granting access, rotating secrets, updating references |

Guidelines to keep boundaries clear:

- Put properties in <code>application.yml</code> only when they share the same semantics and policy across consuming applications.
- Use service-scoped namespaces—such as <code>orders.*</code>, <code>inventory.*</code>, <code>payment.*</code>—to avoid generic keys like <code>timeout</code> or <code>url</code>.
- Do not let one service's specific settings become a global default merely because that service was created first.
- Avoid copying the same value into multiple files when it genuinely has one owner and one source of truth.
- For values that may vary by service, provide a bounded shared default and let services declare explicit exceptions.
- Document why a service overrides a shared policy so reviewers know the override is intentional.

One sign of overly broad shared configuration is when <code>application.yml</code> contains many keys used by only a single service. One sign of over-fragmentation is when different repositories contain identical copies of many properties and a simple change requires updating multiple places. Adjust boundaries when synchronization overhead or blast radius starts to grow.

## 7. Managing Secrets in the Repository Structure

Database passwords, API tokens, private keys, signing keys, and Git credentials must not appear in plaintext in the repository, whether in shared files or service-specific files.

Approaches to organizing secrets:

- Place secret references in configuration while actual values come from a secret manager or deployment platform.
- Inject environment variables or secret mounts scoped to the specific service that needs them.
- If using Spring Cloud Config encryption, store ciphertext in Git and manage the decryption key separately with strict access control.

Do not put a shared secret in <code>application.yml</code> simply because several services need the same type of credential. Each service should have its own identity and least-privilege permissions. Two services connecting to the same system does not mean they should share an account or have identical permissions.

Once a secret is committed, deleting it in a newer revision does not remove it from Git history. Revoke or rotate the value, check logs and repository clones, and handle history remediation according to organizational policy. Read access to the Git repository and read access to secrets should also be treated as separate permissions.

## 8. Avoiding Duplicate Keys and Determining Effective Values

A key declared in multiple places may be an intentional override, or it may be a sign of unclear design. Before adding a property, check whether that key already exists in shared scope, profile scope, or service scope.

For example, the key <code>http-client.read-timeout</code> appears in:

- <code>application.yml</code>: default <code>5s</code>.
- <code>application-prod.yml</code>: production default <code>7s</code>.
- <code>payment-service-prod.yml</code>: payment-specific <code>12s</code>.

This is a defensible override chain if payment genuinely requires a longer wait time. Conversely, if the same key <code>database.url</code> appears in <code>application.yml</code> and multiple service files with different meanings, the namespace structure is too broad and error-prone.

To verify the result:

1. Call the Config Server endpoint using the exact application, profile, and label.
2. Read the <code>propertySources</code> list in the response and identify which source provides the key.
3. Check the effective value in the client's Spring Environment in case local sources override it.
4. Check the bound value in beans, especially when using <code>@ConfigurationProperties</code>.
5. Document which keys are permitted to be overridden and the rationale for the exception.

Example endpoint:

~~~http
GET http://config.internal:8888/orders-service/prod/release-2026.11
~~~

Do not rely on filenames alone to conclude the final value with certainty. Server configuration may have multiple search paths or repositories; clients may also have environment variables and runtime arguments. The actual response and client Environment are the proof of which sources and values were loaded.

## 9. Validating the Repository Before Release

A configuration repository should be validated before merging changes, especially for shared files. Checks can include:

1. **Syntax check:** parse all YAML/Properties files to catch formatting errors.
2. **Filename check:** confirm application and profile match published conventions.
3. **Key check:** detect duplicate keys, obsolete keys, wrong namespaces, or properties placed in the wrong scope.
4. **Required check:** ensure services have required URLs, timeouts, pool sizes, and essential values.
5. **Secret check:** scan for tokens, passwords, private keys, and sensitive-looking strings; do not treat automated scans as a substitute for human review.
6. **Config Server response check:** test representative application/profile/label combinations to verify the expected property sources are returned.
7. **Application check:** run startup tests or integration tests to verify binding and validation.
8. **Scope-based review:** changes to <code>application.yml</code> require reviewers who understand multi-service impact; changes to service files require review by the service owner.

A good repository check does not merely ask “Is the YAML valid?”—it also asks “Which services receive this value?” and “Who could this change affect?” That is why both content and distribution scope must be tested.

## 10. Managing Labels and Releasing Configuration

Configuration is versioned alongside Git. Standardize how branches, tags, and commits are used across environments.

An example convention:

| Purpose | Suggested Label | Update Policy |
|---|---|---|
| Active development | <code>main</code> or development branch | Receives frequent changes |
| Integration testing | Test branch or tag | Locked per test cycle |
| Staging | Release candidate tag | Changed only when a new candidate is cut |
| Production | Release tag or immutable commit | Updated only after approval |

Do not assume a label is an environment. Profiles select the configuration variant; labels select the Git version. You can combine <code>prod</code> with a release tag, or use different profiles with the same label if multiple environments need to read from the same repository version.

For production, pinning to an approved tag or commit makes configuration reproducible. If clients only track the moving <code>main</code> branch, the same application version could receive different content at two different times. When a rollback is needed, you can revert to a verified tag/commit and refresh or redeploy the service according to procedure.

## 11. Change Workflow for Shared and Service-Specific Configuration

A configuration change should have a clear scope, owner, and verification method.

### When Changing Shared Values

For example, increasing the default timeout for HTTP clients:

1. Identify which services use that key and whether any downstream dependencies are affected.
2. Check existing service-specific values to avoid unintended conflicts.
3. Open a pull request describing the reason, impact scope, and verification plan.
4. Run syntax, configuration, and integration checks against representative services.
5. Review with the platform team and relevant service owners.
6. Release via a controlled label, then monitor error rates and connectivity after the update.

### When Changing Service-Specific Configuration

For example, changing a topic for <code>orders-service</code>:

1. The orders team confirms the new topic name exists and publish/subscribe permissions are in place.
2. Edit only the files belonging to the target service and profile.
3. Verify the client receives the right configuration at the intended label.
4. Coordinate deployment order of producers and consumers if both sides must switch together.
5. Monitor message flow after refresh or redeployment.

Even if a change in a shared repository is meant to affect only one service, check whether the key could be inherited by another application. And if you change a shared property while testing only one service, you may miss impacts on other consumers.

## 12. Common Design Mistakes

| Poor Organization | Consequence | Corrective Direction |
|---|---|---|
| Putting one service's URL in <code>application.yml</code> | Other applications receive unrelated or wrong properties | Move it to the service's own file |
| Copying all keys into every profile file | Hard to keep synchronized and values drift | Set shared defaults, override only differences |
| Using generic keys like <code>url</code> or <code>timeout</code> across domains | Name collisions with different meanings | Use namespaces by function or service |
| Splitting too many repositories for values that always change together | Higher synchronization and release overhead | Group by lifecycle and ownership |
| Dumping all configuration into one repository with no owners | Slow reviews and unclear accountability | Assign owners by directory, file, or workflow |
| Using a continuously changing branch for production | Hard to reproduce configuration versions | Pin to approved tags or commits |
| Placing plaintext secrets in shared files | Multiple applications and users can read them | Use a secret manager or encryption with separate keys |
| Skipping property source checks after changing search paths | Values get overridden unexpectedly | Check endpoint responses per application |

## 13. Configuration Repository Design Checklist

- [ ] Classified properties into shared, environment-specific, and service-specific scopes.
- [ ] Every shared property shares the same semantics and policy across consuming applications.
- [ ] Service-specific configuration is placed in clearly named application files or directories.
- [ ] Application, profile, and label naming conventions align with the deployment pipeline.
- [ ] Profile-specific configuration contains only values that genuinely differ.
- [ ] Namespaces prevent key collisions across business domains.
- [ ] Repository structure fits scale, access control, and release lifecycles.
- [ ] Each configuration scope has an appropriate owner and reviewer.
- [ ] Secrets are not stored in plaintext in Git; secret read access is scoped per service.
- [ ] YAML syntax, required keys, property sources, and bound values are validated before release.
- [ ] Production uses traceable labels with a rollback plan.
- [ ] Shared changes are tested across multiple affected services.

A well-designed configuration repository makes it clear which values are platform defaults, which belong to an environment, and which are decided by each service. When scope, ownership, and override rules are clearly designed, Spring Cloud Config can distribute configuration consistently while preserving the independence each application needs.
