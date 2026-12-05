# Reading the Spring Boot, Spring Cloud, and Spring Cloud Kubernetes Matrix

In the **Compatibility and Upgrades** chapter of the Spring Cloud Kubernetes (`SPRING_CLOUD_KUBERNETES`) module, this lesson guides you in determining a well-founded set of versions before adding dependencies or upgrading an application. That version set directly affects `DiscoveryClient`, reading ConfigMaps/Secrets, Spring Cloud LoadBalancer, Configuration Watcher, and clients calling the Kubernetes API.

The goal is not to memorize a fixed table of numbers. You need to know how to find the right sources, read the conditions for each row, apply your choices in the build tool, and verify the versions actually used.

After this lesson, you will be able to:

- Distinguish between Spring Boot, Spring Cloud release train, and Spring Cloud Kubernetes versions.
- Trace from a Spring Boot line to the matching release train, and then to the component versions managed by the BOM.
- Detect overridden dependencies, mixed Kubernetes client families, or documentation for the wrong version.
- Distinguish between library compatibility, support lifecycle, and the ability to run on an actual cluster.

## 1. Three Products Use Three Versioning Schemes

Suppose a document states:

```text
Spring Boot:             4.0.0
Spring Cloud BOM:        2025.1.0
Spring Cloud Kubernetes: 5.0.0
```

The three numbers do not need to match:

| Component | Role | Where it is typically declared or looked up |
| --- | --- | --- |
| Spring Boot | Application foundation, auto-configuration, and management of many common libraries | Boot parent, Boot BOM, or plugin and dependency management configuration |
| Spring Cloud release train | Coordinated set of Spring Cloud project versions released together | `spring-cloud-dependencies` BOM |
| Spring Cloud Kubernetes | Spring integration with Kubernetes through selected features | Version managed by the train BOM and the application's dependency tree |
| Kubernetes Java client | HTTP/API library used by an implementation | Transitive dependencies, component BOM, and client documentation |
| Kubernetes cluster | Platform running workloads and serving the Kubernetes API | Cluster information; not a Spring dependency version |

The Spring Cloud release train uses a year-based format such as `2025.1`; `2025.1.0` is a specific release on that train. Do not read `2025` as a major number corresponding to Spring Boot. Within the same train, component projects can also carry different version numbers. [Supported Versions — Spring Cloud](https://github.com/spring-cloud/spring-cloud-release/wiki/Supported-Versions)

An example that easily causes confusion is Spring Cloud Kubernetes moving from the 3.3.x line to 5.0.x when joining the 2025.1 train, skipping the 4.0.x line to align its numbering with related components. Do not assume on your own that Boot 4 must go with Spring Cloud Kubernetes 4. [Spring Cloud 2025.1.0 Release Announcement](https://spring.io/blog/2025/11/25/spring-cloud-2025-1-0-aka-oakwood-has-been-released/)

## 2. Use the Right Source for Each Question

No single page answers every compatibility relationship in full.

| Question | Source to open |
| --- | --- |
| Which generation of Spring projects goes with this Spring Boot line? | [Spring Generations](https://spring.io/projects/generations/) |
| Which Spring Cloud train supports this Boot line, and are there service release conditions? | [Spring Cloud Project Page](https://spring.io/projects/spring-cloud/) and the train's release notes |
| Which Spring Cloud Kubernetes version does a specific Cloud BOM manage? | The BOM's POM for that exact version, release notes, and effective dependency management |
| How are Spring Cloud Kubernetes starters and properties used? | Reference documentation for the exact version line selected |
| Which Java, Maven, Gradle, and web platforms are required? | System Requirements and migration guide for that exact Spring Boot version |
| Is the version line still maintained? | The project's Support section and applicable support policy |
| Which cluster APIs can the client call? | Kubernetes client documentation, APIs used by the feature, and testing on the target cluster |

The Supported Versions wiki page has a useful table for looking up components and history, but that page itself directs readers to Spring Generations for official compatibility information. Use it alongside current sources rather than treating a wiki snapshot as a permanent support commitment.

In the reference documentation, check the version badge at the top of the page. Unversioned URLs may redirect to a newer line; property examples for 5.x do not automatically apply to a 3.x application.

## 3. Reading a Matrix Row Properly

### 3.1. Sample Excerpt Table for Practice

The rows below were cross-checked on **25-11-2026**. This is an excerpt for learning purposes, not an exhaustive list of all trains or a recommendation to choose the latest version:

| Spring Cloud train | Related Spring Boot line | Spring Cloud Kubernetes line |
| --- | --- | --- |
| 2025.1.x — Oakwood | 4.0.x; adds support for 4.1.x starting with Cloud 2025.1.2 | 5.0.x |
| 2025.0.x — Northfields | 3.5.x | 3.3.x |
| 2024.0.x — Moorgate | 3.4.x | 3.2.x |

The Boot column and service release conditions should be cross-checked at [Spring Cloud](https://spring.io/projects/spring-cloud/); the Kubernetes column is looked up via the [Spring Cloud component table](https://github.com/spring-cloud/spring-cloud-release/wiki/Supported-Versions). Older rows help identify systems currently in operation; appearing in the table does not guarantee they still have OSS support at the time you read this.

### 3.2. A Version Line Is Not Yet a Build Version

`2025.1.x` describes a line, not a value to copy verbatim into `<version>`. A build needs a concrete version such as `2025.1.0` or a service release confirmed to be suitable.

Similarly, the `Spring Cloud Kubernetes 5.0.x` row does not mean you can arbitrarily mix any Kubernetes 5.0 patch with any patch of the train. For a given BOM, start by using the set of versions that BOM manages; if you override it, you are creating a combination that requires separate evaluation.

### 3.3. Read the Conditions After the Line Name

From the first row, you must not conclude:

```text
Boot 4.1.x + Cloud 2025.1.0 is definitely a supported pair.
```

The condition "starting with 2025.1.2" matters: support coverage was added in a specific service release. When choosing a patch older than that milestone, you must re-read the release notes and the compatibility check mechanism of that exact selected patch.

That is why finding both numbers in the same row is still not enough. A sound decision needs to record the **line**, the **concrete version**, and the **applicable conditions**.

## 4. Workflow to Trace From Requirements to a Dependency Set

Suppose the `orders` service needs `DiscoveryClient` and reads a ConfigMap via the Kubernetes API.

### Step 1: Identify Platform Constraints

Record:

- The Spring Boot version currently in use or the target line permitted by your organization.
- The JDK on build machines, CI, and the application runtime image.
- The build tool and wrapper in use.
- The target cluster, the APIs used, and the Spring Cloud Kubernetes features actually needed.

If the requirement fixes Boot 3.5.x, start looking up from Boot 3.5.x. Do not pick the latest Spring Cloud Kubernetes first and force everything else to follow.

### Step 2: Find the Train Matching the Boot Line

Check official sources, read notes and service release milestones. Then check the support lifecycle. A pair that was once compatible may no longer be a suitable choice for new deployments.

### Step 3: Select a Concrete Cloud BOM

Lock in a GA release belonging to the matching train. Read the release notes for that release and the relevant changes since the currently running version. Do not replace `2025.1.x` with a guessed value or use `SNAPSHOT` just because you saw it on a documentation page.

### Step 4: Look Up the Component Version Managed by the BOM

At tag `v2025.1.0`, the `spring-cloud-dependencies` POM sets `spring-cloud-kubernetes.version=5.0.0` and imports the corresponding `spring-cloud-kubernetes-dependencies` BOM. This is concrete evidence for the train → component relationship. [Spring Cloud BOM 2025.1.0 POM](https://raw.githubusercontent.com/spring-cloud/spring-cloud-release/v2025.1.0/spring-cloud-dependencies/pom.xml)

### Step 5: Inspect the Resolved Dependencies

Inspect the effective POM and dependency tree after declaring them. You must catch any organization parent, profile, other BOM, or hand-written `<version>` that caused the result to differ from what was expected.

### Step 6: Verify Behavior in the Target Environment

Successful startup only confirms part of the picture. For `orders`, you need to verify discovery, configuration, API permissions, and request serving; only verify the features that the service actually uses.

## 5. Reading a BOM: Managing Versions Differs From Adding Features

A BOM, short for Bill of Materials, is a central place to manage dependency versions. Importing a BOM does not automatically put every library in the list onto the classpath. The application still has to declare the dependencies it needs. [Dependency Mechanism — Maven](https://maven.apache.org/guides/introduction/introduction-to-dependency-mechanism.html)

Common relationship:

```mermaid
flowchart TD
    A["Boot parent or Boot BOM"] --> B["Application base libraries"]
    C["Spring Cloud BOM: specific version"] --> D["Spring Cloud Kubernetes BOM"]
    D --> E["Managed starter and client versions"]
    F["Dependencies declared by the application"] --> G["Effective dependency graph"]
    B --> G
    E --> G
    H["Overrides, profiles, other BOMs"] --> G
```

Two points to distinguish:

1. **The Spring Cloud BOM does not choose Spring Boot on behalf of the application.** You still declare the Boot parent or appropriate Boot management mechanism.
2. **Dependency management does not replace build plugin management.** If not inheriting the Boot parent, you must configure the plugins and build defaults required by the project.

The Boot parent provides dependency management along with many build defaults; simply importing the Boot BOM does not bring all of those defaults. [Using the Maven Plugin — Spring Boot](https://docs.spring.io/spring-boot/maven-plugin/using.html)

Even if you see a property named `spring-boot.version` in the Cloud BOM source, do not assume the consumer has already selected Boot. You need to inspect the actual role of the property and the effective configuration of the application.

## 6. Maven Example: Declaring a Version Set by Train

The following example uses the **historical GA milestone** Boot 4.0.0 + Cloud 2025.1.0 to illustrate how to read and verify a BOM. This is not a recommendation to use old patches for production; when deploying, choose a patch that is still supported and verify sources at the time of decision.

This POM skeleton illustrates dependency management for an application choosing the Kubernetes Java Client:

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <parent>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-parent</artifactId>
        <version>4.0.0</version>
        <relativePath/>
    </parent>

    <groupId>vn.example</groupId>
    <artifactId>orders</artifactId>
    <version>1.0.0</version>

    <properties>
        <java.version>17</java.version>
        <spring-cloud.version>2025.1.0</spring-cloud.version>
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

    <dependencies>
        <dependency>
            <groupId>org.springframework.boot</groupId>
            <artifactId>spring-boot-starter</artifactId>
        </dependency>
        <dependency>
            <groupId>org.springframework.cloud</groupId>
            <artifactId>spring-cloud-starter-kubernetes-client</artifactId>
        </dependency>
    </dependencies>
</project>
```

Things to read from the example:

- Boot is selected by the parent, while Cloud is selected by the BOM.
- The Kubernetes starter has no `<version>` of its own because its version is already managed.
- The discovery starter is added under `dependencies`; simply importing the BOM does not enable discovery.
- There is no Config starter in the example yet. When you need to read ConfigMaps/Secrets via PropertySource, add `spring-cloud-starter-kubernetes-client-config` from the same client family.

Starter names and scopes should be checked in [Starters — Spring Cloud Kubernetes 5.0](https://docs.spring.io/spring-cloud-kubernetes/reference/5.0/getting-started.html). The POM above does not yet contain application code, API connection settings, or RBAC manifests; it specifically illustrates how to declare the version set.

There is no need to import an additional Kubernetes BOM with a self-chosen version if the train BOM already manages the exact set the application uses. Another BOM or a direct `<version>` can override the result; ordering and management scope should be inspected in the effective POM.

## 7. Cross-Checking Declarations Against Effective Versions

The PowerShell commands below are for a learner's Maven project that includes the Maven Wrapper. If using a pre-installed `mvn` command, substitute the prefix accordingly. You do not need a cluster to inspect the dependency graph.

### 7.1. Checking Java and Declared Values

```powershell
java -version
.\mvnw.cmd -version
.\mvnw.cmd help:evaluate "-Dexpression=project.parent.version" -q -DforceStdout
.\mvnw.cmd help:evaluate "-Dexpression=spring-cloud.version" -q -DforceStdout
```

With the POM in section 6, the last two expressions are expected to output `4.0.0` and `2025.1.0`, respectively. If the project uses an internal parent, `project.parent.version` is the version of that parent, which does not automatically equate to the Boot version.

Read `mvn -version` to know which JDK is actually running Maven. A value of `java.version=17` does not prove the runtime image also uses a suitable Java version.

### 7.2. Reading the Effective POM

```powershell
.\mvnw.cmd help:effective-pom -Dverbose
```

Look for the management source of the Kubernetes starter, Spring Cloud Commons, and related client libraries. If there are multiple profiles, use the same profiles and parameters that CI uses to build artifacts, as results can differ when profiles differ.

Do not expect an imported BOM to appear as a JAR in the dependency tree. A BOM is metadata for dependency management; check it in the effective configuration and the versions it manages.

### 7.3. Reading the Dependency Tree

```powershell
.\mvnw.cmd dependency:tree "-Dincludes=org.springframework.cloud:*" -Dverbose
.\mvnw.cmd dependency:tree "-Dincludes=io.kubernetes:*,io.fabric8:*" -Dverbose
```

Output to look for includes:

- The starter version actually selected.
- The Kubernetes and Cloud Commons modules accompanying it.
- The client family appearing in the runtime graph.
- Dependencies replaced or omitted due to conflicts.

At the GA milestone being illustrated, Kubernetes BOM 5.0.0 manages Kubernetes Java Client 24.0.0 and Fabric8 7.4.0. These are independent numbers, not cluster version names. [Spring Cloud Kubernetes BOM 5.0.0 POM](https://raw.githubusercontent.com/spring-cloud/spring-cloud-kubernetes/v5.0.0/spring-cloud-kubernetes-dependencies/pom.xml)

A dependency graph with a single version per artifact can still be a wrong combination. For example, the Kubernetes starter might be pinned to another line while Commons stays on the old train. Therefore, "no conflicts remaining" does not yet mean "matches the matrix."

## 8. Choosing One Kubernetes Client Family and the Right Feature Set

Spring Cloud Kubernetes has starters using Fabric8 and starters using the Kubernetes Java Client. The documentation requires choosing one family and not mixing both starter families in the same application. [Starters — Spring Cloud Kubernetes](https://docs.spring.io/spring-cloud-kubernetes/reference/getting-started.html)

For the `orders` service, you can list requirements beforehand:

| Need | Questions to answer when choosing dependencies or components |
| --- | --- |
| DiscoveryClient | Do we need to fetch instance lists through the Spring abstraction? Which implementation should we choose? |
| ConfigMap/Secret PropertySource | Does the application read via the API or only via mounted files/environment variables? |
| Spring Cloud LoadBalancer | Do we need client-side instance selection or does Kubernetes Service DNS already suffice? |
| Configuration Watcher | Do we need refresh notifications? Which image and configuration does the separate controller run with? |
| Pod Health | Which Boot Actuator features and probes are needed? Are external dependencies accidentally pulled into liveness? |

Do not add an `-all` starter just to "have enough libraries to be safe." Fewer dependencies make it easier to see features clearly, scope RBAC permissions, and identify auto-configuration behaviors that need testing.

The Configuration Watcher controller deployed as a separate image does not automatically change versions just because you change the Cloud BOM in your application. Record both the application library version and the controller image along with how they communicate. Check the documentation for the line you are using instead of assuming they are upgraded together.

## 9. The Spring Matrix Does Not Replace the Client and Cluster Matrices

The following three checks are independent in scope:

| Relationship | What must be confirmed |
| --- | --- |
| Boot ↔ Cloud ↔ Spring Cloud Kubernetes | The library set and platform generation are coordinated |
| Kubernetes client ↔ Kubernetes API | The client supports the APIs and behaviors needed on the target cluster |
| Workload ↔ actual cluster | Tokens, CA, DNS, network, namespace, RBAC, and accessible resources |

The name `Spring Cloud Kubernetes 5.0.0` does not mean it requires "Kubernetes 5.0". Similarly, Kubernetes Java Client 24.0.0 does not mean the cluster must be 1.24.

If using the Kubernetes Java Client, check the [official client documentation](https://github.com/kubernetes-client/java#compatibility). If using Fabric8, check the [Fabric8 documentation](https://github.com/fabric8io/kubernetes-client#compatibility-with-kubernetes). Read the matrix notes and the scope of the APIs the application needs; do not substitute these tables with the version skew rules specific to `kubectl`.

For example, discovery may query Endpoints or EndpointSlice depending on the implementation and configuration. The right dependency set does not grant extra `list` or `watch` permissions to a ServiceAccount. A 403 error warrants investigating access permissions; it does not prove that Boot and Cloud are incompatible.

Integration tests should cover real usage behavior: reading the right ConfigMap in the target namespace, handling Secrets as designed, discovering ready instances, and receiving configuration updates if that feature is enabled.

## 10. Compatibility Verifier Is a Scoped Signal

Spring Cloud has a mechanism that checks the Boot version on the classpath against Cloud's requirements. If they do not match, the application may fail to start with a message stating that Boot is incompatible with the release train. [Spring Cloud Compatibility Verification](https://docs.spring.io/spring-cloud-commons/reference/5.0/spring-cloud-commons/common-abstractions.html#spring-cloud-compatibility-verification)

When encountering that error:

1. Record the actually resolved Boot version, Cloud BOM, and Cloud Commons present on the classpath.
2. Look up the matrix and conditions for the exact service release.
3. Look for overrides, parents, or profiles causing the result to deviate from the expected set.
4. Adjust the version set to a well-founded combination and re-verify.

Do not treat setting `spring.cloud.compatibility-verifier.enabled=false` or editing the list of accepted versions as a way to make two libraries compatible. Those options change the guardrail check; they do not fix the APIs or the dependency graph.

Conversely, the verifier passing without error also does not prove that:

- All third-party libraries are suitable.
- ConfigMap import, Secret binding, or refresh works properly.
- The Kubernetes client can call the required APIs.
- RBAC and Pod networking are correct.
- The watcher, load balancing, and health probes behave as desired.

Categorizing errors helps choose the next check:

| Symptom | First thing to investigate |
| --- | --- |
| Verifier reports incompatible Boot | Boot/Cloud pairing and effective dependencies |
| `NoSuchMethodError`, `NoClassDefFoundError` | Overridden versions, API changes, or missing dependencies |
| Missing PropertySource or discovery bean | Starters, auto-configuration, properties, and changes between lines |
| Kubernetes API returns 403 | Identity, verbs, resources, and namespace |
| API does not exist or model mismatch | Target API and client capabilities |
| Probes fail after upgrade | Ports, paths, security, startup, and health configuration |

## 11. Technical Compatibility Differs From Support Duration

Three questions must be answered separately:

1. **Is the version set within the published compatibility range?**
2. **Is that line still maintained under the support type you use?**
3. **Do the specific artifacts meet your system's security and operational requirements?**

`GA` or `stable` describes release status; it does not guarantee a line will still be maintained years later. A newer patch in the chosen line also does not prove that every overridden library was updated alongside it.

When planning deployments, check the Support pages for Spring Cloud, Spring Boot, and related components; distinguish OSS support from commercial support according to applicable terms. Symbols such as asterisks or dashes in historical tables must be read with their legends. Do not infer support duration solely from the year in the train name.

Upgrading from Boot 3 to Boot 4 also involves platform requirements and API changes. For example, the Boot 4.0 migration guide states a baseline of Spring Framework 7 and Jakarta EE 11 along with the removal of deprecated APIs. Having a compatibility row does not eliminate application migration work. [Spring Boot 4.0 Migration Guide](https://github.com/spring-projects/spring-boot/wiki/Spring-Boot-4.0-Migration-Guide)

For JDK and build tools, check [Boot 4.0 System Requirements](https://docs.spring.io/spring-boot/4.0/system-requirements.html) when working with that line; do not carry over JDK, Maven, or Gradle limits from an older line to a new line.

## 12. Three Matrix-Reading Exercises

### Exercise A: Changing Only the Kubernetes Starter

An application uses:

```text
Boot:                  3.5.x
Cloud train:           2025.0.x
Kubernetes starter:    overridden to 5.0.x
```

**Assessment:** there is no basis to treat this as a combination of the 2025.0 train. The excerpt table shows this train manages the Kubernetes 3.3.x line.

**How to handle:** inspect the specific BOM, remove the override if there is no reason for it, and verify the graph. If the goal is to move to Kubernetes 5.0.x, plan with the matching Boot/Cloud lines and assess migration rather than changing only the starter version number.

### Exercise B: Missing a Service Release Condition

A team plans to use Boot 4.1.x with Cloud 2025.1.0 because they see "4.1.x" in the "2025.1.x" row.

**Assessment:** the condition "starting with 2025.1.2" was overlooked.

**How to handle:** select a Cloud release meeting the support milestone, check the BOM and release notes of that specific release, and then inspect actual dependencies. Do not merely change the label in the design document.

### Exercise C: Matrix Is Right, but Reading Config Gives 403

The dependency graph matches the BOM; the application starts up and then receives a 403 when reading a ConfigMap.

**Assessment:** there is no evidence suggesting the versions need to be changed.

**How to handle:** identify the Pod's ServiceAccount, namespace, and the verb/resource the client calls; cross-check the Role/RoleBinding. A library matrix does not replace authorization.

## 13. Recording Decisions So Others Can Verify Them

A decision note should include concrete versions and supporting sources. Learning example:

```text
Goal: understand the dependency set of the 2025.1.0 GA milestone
Spring Boot: 4.0.0
Spring Cloud BOM: 2025.1.0
Spring Cloud Kubernetes: 5.0.0, managed by the BOM
Client family: Kubernetes Java Client
Starters used: discovery; add Config only when needed
Version overrides: none in this example
Source: Boot/Cloud table + BOM POM at tag v2025.1.0
Next checks: support, JDK/runtime, graph, and integration on the target cluster
Scope conclusion: illustrates dependency structure, not production approval
```

For real systems, add the selected patch, the date sources were checked, the watcher image if applicable, the cluster version, and functional test results. Document intentional overrides along with their rationale rather than leaving them hidden in a submodule or profile.

You are reading the matrix properly when you can explain the chain **Boot → Cloud train → specific BOM → resolved Spring Cloud Kubernetes and client**, while pointing out what that chain does not prove about support, access permissions, and runtime behavior on Kubernetes.
