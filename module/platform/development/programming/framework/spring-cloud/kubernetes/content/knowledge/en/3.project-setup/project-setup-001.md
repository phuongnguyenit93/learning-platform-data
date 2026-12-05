# Choosing a Compatible Spring Boot and Spring Cloud Release Train

## 1. Why Must You Choose Using a Compatibility Matrix?

A `SPRING_CLOUD_KUBERNETES` project typically uses multiple dependency layers: Spring Boot, Spring Framework, Spring Cloud, Spring Cloud Kubernetes, the Kubernetes client, and starters for discovery, ConfigMap, Secret, LoadBalancer, or Configuration Watcher. These layers should not be chosen independently by picking the latest version of each library.

Spring Boot provides the startup foundation and dependency management for a Spring application. Spring Cloud adds distributed abstractions such as discovery, load balancing, and configuration. Spring Cloud Kubernetes connects those abstractions to Kubernetes. A Spring Cloud Release Train groups Spring Cloud projects into a release line compatible with one or more Spring Boot lines.

```mermaid
flowchart TD
    Boot[Spring Boot] --> Framework[Spring Framework and base dependencies]
    Train[Spring Cloud Release Train] --> Cloud[Spring Cloud modules]
    Cloud --> Kubernetes[Spring Cloud Kubernetes]
    Kubernetes --> Client[Kubernetes client and API]
    App[Spring Application] --> Boot
    App --> Cloud
```

The goal of version selection is to establish a set of dependencies whose modules support one another, work cleanly with build plugins, and allow controlled upgrades. Even a dependency set that compiles successfully must be verified at runtime, because errors can surface when auto-configuration initializes, when calling the Kubernetes API, or when refreshing configuration.

## 2. Three Concepts to Distinguish

### Spring Boot

Spring Boot provides application startup mechanisms, auto-configuration, externalized configuration, Actuator, and dependency management. The Boot line determines many versions of Spring Framework, logging, JSON, HTTP servers, and underlying libraries used by the application.

### Spring Cloud Release Train

A Release Train is the version line of Spring Cloud. The train name should not be treated as a single dependency to add to an application. Typically, an application imports a Spring Cloud BOM so that Spring Cloud modules use compatible versions within the same train.

### Spring Cloud Kubernetes

Spring Cloud Kubernetes is a group of modules that integrate with Kubernetes. It can provide discovery, ConfigMap, Secret, Spring Cloud LoadBalancer, or Configuration Watcher depending on the component and version. Not every feature needs to be enabled in every application.

A Release Train does not replace the Spring Boot parent. Boot and Cloud must be selected according to the official compatibility table for the project's target line, and only then should you choose the Spring Cloud Kubernetes version supported in that Cloud line.

## 3. Version Selection Principles

A safe workflow can start from the Spring Boot version approved by your organization, or from a Spring Cloud line required by the platform. Then:

1. Identify the Spring Boot line and patch version you want to use.
2. Check the Spring Cloud compatibility table to select an appropriate Release Train.
3. Check the Spring Cloud Kubernetes documentation for that Spring Boot and Spring Cloud line.
4. Pick a stable patch version within the supported line.
5. Import the BOM in the right place and declare the required starters.
6. Inspect the dependency tree to catch modules pulled in with mismatched versions.
7. Run startup tests, integration tests, and verify behavior with Kubernetes.

Do not pick the newest train name if it does not support your project's Boot line. Likewise, do not assume that two identical version numbers imply compatibility.

## 4. The Compatibility Table Is the Authoritative Source

Spring Cloud publishes a compatibility table between Release Trains and Spring Boot. That table is the starting point for ruling out unsupported combinations. For each specific line, also read the Spring Cloud Kubernetes documentation because integration modules may have specific requirements, starter changes, or configuration changes.

| Decision | Question to Answer |
| --- | --- |
| Choose Boot | Which Boot line fits the JDK, container base image, and security policy? |
| Choose Release Train | Which train supports that exact Boot line? |
| Choose Spring Cloud Kubernetes | Which modules and versions belong to the selected matrix? |
| Choose Kubernetes client | Which client is managed by the starter and compatible with the cluster API? |
| Choose patch | Which patch release has passed the organization's security and regression checks? |

When using information from a blog post or a sample repository, cross-check it against the current Spring release documentation. For instance, sample code may pin an older version for illustration purposes, whereas a new project requires a different supported line.

## 5. Maven: Using a BOM to Maintain a Consistent Version Baseline

With Maven, you can import the Spring Cloud BOM inside `dependencyManagement` so Spring Cloud modules use the versions managed by the train. Version values in the example are placeholders; replace them with the confirmed lines from your project's compatibility matrix.

```xml
<properties>
    <java.version>17</java.version>
    <spring-boot.version>BOOT_VERSION</spring-boot.version>
    <spring-cloud.version>CLOUD_TRAIN_VERSION</spring-cloud.version>
</properties>

<parent>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-parent</artifactId>
    <version>${spring-boot.version}</version>
    <relativePath/>
</parent>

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

Starter dependencies usually do not need an explicit version if the BOM manages them:

```xml
<dependencies>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-actuator</artifactId>
    </dependency>
    <dependency>
        <groupId>org.springframework.cloud</groupId>
        <artifactId>spring-cloud-starter-kubernetes-client</artifactId>
    </dependency>
    <dependency>
        <groupId>org.springframework.cloud</groupId>
        <artifactId>spring-cloud-starter-loadbalancer</artifactId>
    </dependency>
</dependencies>
```

Starter names in the example must be verified against the documentation for the chosen version line. Do not mix in starters from a different client implementation just because the names look similar. If a dependency requires its own version, document the reason clearly and check for conflicts with the BOM.

## 6. Gradle: `platform` and `enforcedPlatform`

With Gradle, a BOM can be applied via `platform`. `enforcedPlatform` forces dependencies to follow the BOM, but reduces the ability for an external module to select a different version. Choose the approach that fits your repository conventions and inspect the dependency graph carefully.

```groovy
plugins {
    id 'java'
    id 'org.springframework.boot' version 'BOOT_VERSION'
    id 'io.spring.dependency-management' version 'PLUGIN_VERSION'
}

dependencies {
    implementation platform("org.springframework.cloud:spring-cloud-dependencies:CLOUD_TRAIN_VERSION")
    implementation 'org.springframework.boot:spring-boot-starter-actuator'
    implementation 'org.springframework.cloud:spring-cloud-starter-kubernetes-client'
    implementation 'org.springframework.cloud:spring-cloud-starter-loadbalancer'
}
```

In projects that use the dependency management plugin, declarations may differ. What matters is keeping a single clear source of version management and avoiding mixing multiple BOMs that manage the same module. If multiple platforms exist, document their order and rationale because ordering can affect resolved versions.

## 7. Choosing the JDK and Spring Boot Together

Spring Boot, build plugins, runtime images, and libraries must all support the JDK chosen by the project. A newer JDK does not automatically make older Boot versions compatible. Before upgrading the JDK, check the requirements of Boot, the Gradle or Maven plugin, the base image, and key libraries.

| Component | What to Check |
| --- | --- |
| Local and CI JDK | Compiler, toolchain, and test runtime |
| JDK in container | Whether the runtime image has the right version and architecture |
| Spring Boot | Whether the Boot line supports the chosen JDK |
| Build plugin | Whether the Maven/Gradle plugin runs on that JDK |
| Kubernetes image | Startup script, memory flags, and certificate store |
| Native or AOT | Whether plugins and starters support this build path |

For example, if the application is built with JDK 17 while the container runs JDK 11, failures may appear only when the Pod starts. This is a container image runtime issue, not a discovery or ConfigMap bug.

## 8. Choosing Spring Cloud Kubernetes Modules Based on Need

The scope of `SPRING_CLOUD_KUBERNETES` covers integrating Spring applications with DiscoveryClient, ConfigMap, Secret, Spring Cloud LoadBalancer, and Configuration Watcher. Select the minimal set of components that meets your actual needs:

| Need | Component to Consider | Question Before Adding |
| --- | --- | --- |
| Call Service by DNS | Spring Boot HTTP client and Service | Is a discovery abstraction truly needed? |
| Discovery via Spring Cloud | Appropriate discovery starter | Which resources need to be read and with what permissions? |
| Client-side instance selection | Spring Cloud LoadBalancer | Is the target a Service or a Pod? |
| Read cluster configuration | ConfigMap/Secret integration | Initial load or runtime refresh? |
| Watch configuration changes | Configuration Watcher or suitable mechanism | Which beans apply the changes? |
| Pod health | Actuator and Kubernetes probes | Do endpoints and ports match? |

Adding a starter does not automatically create Services, Deployments, RBAC rules, or ConfigMaps. Those resources are still managed by manifests and deployment pipelines. Application dependencies also do not automatically grant permissions to read the API server.

## 9. Avoid Mixing API and Client Generations

Spring Cloud Kubernetes may offer multiple ways to integrate with a Kubernetes client depending on the version line. A project must pick an implementation supported by the documentation of the chosen line, and then keep starters, configuration, and RBAC permissions consistent.

Do not add multiple discovery starters or multiple client implementations simultaneously just for experimentation without understanding which auto-configurations will be activated. Doing so can cause duplicate beans, mismatched endpoints, bloated dependency trees, or startup failures due to configuration conditions.

When switching implementations, verify:

- The artifact and starter names supported in the selected line.
- Configuration property names and the default namespace.
- How the client authenticates with the API server.
- The `get`, `list`, or `watch` permissions required by the component.
- How temporary API server unavailability is handled.
- Impact on image size, startup time, and logs.

## 10. Inspecting the Dependency Graph

A successful build only tells you that the compiler and resolver accepted the dependencies. You must inspect the dependency graph to catch cases where two versions of Spring Framework, Reactor, Jackson, the Kubernetes client, or a Cloud module appear together.

```text
Maven:  mvn dependency:tree
Gradle: ./gradlew dependencies
```

This guide only describes the inspection commands so learners understand the workflow; running the build or Gradle is outside the scope of this article. In real projects, save the dependency tree of released builds for comparison during upgrades.

Signs to watch out for:

| Warning Sign | Risk |
| --- | --- |
| Two versions of Spring Framework | `NoSuchMethodError` or auto-configuration condition failures |
| Two versions of Kubernetes client | Incompatible beans or APIs |
| Arbitrary BOM overrides | Untested combination outside the train |
| Starter pulling in an unused client | Larger image and broader permission/configuration surface |
| Test dependencies differing from runtime | Tests pass green while the container fails at runtime |

Exclusions can resolve a specific conflict, but every exclusion should document its reason and have a regression test. Do not use exclusions to mask an unverified version combination.

## 11. Verifying the Application After Selecting Versions

Minimum verification should pass through the following layers:

1. The application starts in a local or test container environment.
2. Actuator health returns a valid status on the probed port.
3. Required configuration binds properly to `@ConfigurationProperties`.
4. Discovery or Service URLs use the correct namespace.
5. The client has least-privilege RBAC permissions if Kubernetes API access is needed.
6. ConfigMaps and Secrets are read via the designed delivery path.
7. LoadBalancer handles timeouts and unready instances.
8. Configuration Watcher only refreshes beans capable of applying changes.
9. Logs do not print Secrets or tokens.
10. Deployment rollout and rollback work in a staging namespace.

```mermaid
flowchart LR
    Matrix[Boot/Cloud Matrix] --> BOM[BOM and dependencies]
    BOM --> Start[Application startup]
    Start --> Health[Actuator and probes]
    Health --> K8s[Kubernetes API, Service, ConfigMap, Secret]
    K8s --> RBAC[Least-privilege RBAC]
    RBAC --> Runtime[Runtime and rollout verification]
```

Runtime verification is critical because the same artifact can behave differently at startup depending on whether a ServiceAccount is present, which namespace it runs in, or when the Kubernetes API returns data different from local environments.

## 12. Selection Example for `order-service`

Suppose `order-service` only calls `inventory-service` via a stable URL, receives order-limit configuration through environment variables, and uses Actuator for readiness. The initial setup may only need Spring Boot, an HTTP client, Actuator, and Kubernetes manifests. There is no need to add DiscoveryClient, LoadBalancer, or Configuration Watcher if requirements do not call for them.

When the application needs a unified discovery model across multiple environments, the team can add Spring Cloud Kubernetes discovery and LoadBalancer. Before doing so, they must decide whether Services or Pods are the targets, what API permissions must be granted, and how to behave when discovery is temporarily unavailable.

When order limits need to be updated without a rollout, the team must choose a ConfigMap reload mechanism, a watcher, and a bean refresh strategy. If safe refresh cannot be proven, a controlled rollout remains the more predictable option. The chosen Spring Cloud Kubernetes version must support that exact mechanism within the project's compatibility matrix.

## 13. Controlled Version Upgrades

Upgrades should change one major axis at a time whenever possible. For example, first upgrade patches within the same Boot line; then run security and regression checks; next move to a new Release Train or Boot minor version. Upgrading JDK, Boot, Cloud, Kubernetes client, and the base image all at once makes it hard to pinpoint the cause when errors occur.

Upgrade workflow:

1. Record the current Boot, Cloud train, Spring Cloud Kubernetes, JDK, and image versions.
2. Read the compatibility matrix of the upgrade target.
3. Compare release notes and breaking changes for the modules in use.
4. Update the BOM and starters together in an intentional change.
5. Check the dependency tree and resolver warnings.
6. Run startup, configuration, discovery, and health tests.
7. Package the new image and verify in a test namespace.
8. Perform a limited rollout while observing readiness and logs.
9. Prepare rollback for both the image and compatible configuration.

Do not assume an image rollback alone is enough if the new version changed schemas, Secret formats, or ConfigMap key names. Spring application upgrades and Kubernetes manifest upgrades must be treated as coupled changes.

## 14. Common Mistakes

### Picking the Latest Version of Each Module

The newest modules may belong to different Boot lines. The resolver may succeed in selecting dependencies, yet the runtime combination is unsupported. Always choose Boot and the Cloud train together as a matrix.

### Pinning Versions on Every Starter

Manually specifying individual versions for each starter can override the BOM. Only pin a version separately when there is a clear reason and you have inspected the dependency tree.

### Assuming Matching Major Numbers Imply Compatibility

Names like `spring-cloud-kubernetes` or `spring-cloud-loadbalancer` are not enough to conclude compatibility. Always check the Boot line, Cloud train, and module documentation.

### Enabling Every Spring Cloud Kubernetes Feature

Every starter adds code, configuration, permissions, and operational surface. If Service DNS already meets your needs, discovery APIs may be unnecessary overhead.

### Checking Only Compilation

Dependencies may compile cleanly yet fail when auto-configuration initializes, when reading a ServiceAccount token, or when the Kubernetes API returns resources. Runtime testing is mandatory.

### Using Spring Cloud Kubernetes to Fix Deployment Bugs

Integration libraries do not replace Deployments, Services, probes, the scheduler, or RBAC. Identify the responsible layer before adding a dependency.

## 15. Self-Check

### Is a Release Train a starter?

No. A Release Train is a version management line for Spring Cloud projects. An application typically imports the train's BOM and then selects the required starters.

### Can you pick Spring Boot first and then take any Cloud train?

No. You must use the compatibility table to select a train that supports the Boot line in use.

### Does a BOM guarantee dependencies always work at runtime?

No. A BOM helps manage a baseline of versions designed to be compatible, but the application still requires verification of startup, Kubernetes API calls, RBAC, configuration, and runtime behavior.

### Must an application calling a Service via DNS use `DiscoveryClient`?

No. DNS and Service may be sufficient. `DiscoveryClient` should only be added when the application needs a discovery abstraction or Cloud components that rely on it.

### When is Configuration Watcher needed?

When business requirements call for detecting configuration changes and applying them at runtime, and the application has a safe refresh mechanism. Otherwise, a controlled rollout is usually more predictable.

### Why shouldn't everything be upgraded at once?

Because when an error occurs, it becomes difficult to distinguish whether the root cause is the JDK, Boot, Cloud train, starter, Kubernetes client, container image, or configuration. Upgrading along one axis at a time makes diagnosis and rollback much clearer.

## Conclusion

Choosing Spring Boot and a Spring Cloud Release Train is a compatibility matrix decision, not a matter of piecing together the latest versions. Start from the Boot line and JDK, look up the supported train, select the appropriate Spring Cloud Kubernetes version, import the BOM, and inspect the dependency tree.

Within the scope of `SPRING_CLOUD_KUBERNETES`, only add discovery, ConfigMap, Secret, LoadBalancer, or Configuration Watcher when deployment requirements call for them. After selecting versions, verify runtime behavior with real namespaces, ServiceAccounts, RBAC, probes, and rollouts. This approach keeps dependencies lean, permissions clear, and upgrades traceable.
