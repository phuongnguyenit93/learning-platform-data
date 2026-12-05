# Building an executable JAR and container image

This lesson belongs to the **Application Packaging** chapter of the **SPRING_CLOUD_KUBERNETES** module. The goal is to turn a Spring Boot application into an executable JAR, create a container image from that JAR, and define the runtime contract so the image can be deployed to Kubernetes.

Spring Cloud Kubernetes provides DiscoveryClient, ConfigMap, Secret integration, and capabilities related to Spring Cloud LoadBalancer and Configuration Watcher. These features are selected based on application needs; the packaging step does not automatically grant RBAC permissions, create a Service, or make every configuration hot-reloadable.

## 1. Learning outcomes

After this lesson, you can:

- Distinguish between a regular JAR, an executable JAR, a container image, and a running container.
- Package using the Spring Boot Maven Plugin or Gradle Plugin and choose the right artifact for release.
- Build an image using a Dockerfile or Cloud Native Buildpacks, run a test, and identify which stage an error belongs to.
- Separate environment configuration and credentials from the artifact, while selecting the right Kubernetes integration parts.
- Prepare the entrypoint, port, memory, user permissions, and health endpoints for a Pod.

The running scenario throughout is the `catalog-service` service, serving HTTP on port `8080`. The service needs to use the same image in testing and production environments, while dependent service addresses, business configuration, and credentials are provided at runtime.

## 2. Four objects to distinguish

| Object | What does it contain? | How is it used? | Does not replace |
| --- | --- | --- | --- |
| Regular JAR | Classes and resources of a module; usually does not package all libraries to run standalone | Used as a library or run with an appropriate classpath | An executable JAR packaged by Spring Boot |
| Executable JAR | Application code, runtime libraries, and Spring Boot's launch mechanism | `java -jar ...` with a compatible Java runtime | Java runtime and OS libraries |
| Container image | Filesystem layers, Java runtime, application, and launch metadata | Pushed to a registry, then the runtime creates a container | Environment-specific configuration and Kubernetes identity |
| Container | A running instance from an image, with a process, resource limits, and granted mounts | Run with Docker or inside a Pod | The immutable image used for the next deployment |

"Executable" here means runnable via `java -jar`; it does not require embedding a shell script to execute directly with `./app.jar`.

```mermaid
flowchart LR
    A[Locked source code and dependencies] --> B[Build and test]
    B --> C[Executable JAR]
    C --> D[Dockerfile or Buildpacks]
    D --> E[Container image]
    E --> F[Registry and digest]
    F --> G[Container in Pod]
    H[Runtime configuration and Secrets] --> G
    I[ServiceAccount and RBAC if API is needed] --> G
```

The key principle throughout the process: the artifact contains **code and safe defaults**; the runtime environment provides **deployment configuration and access permissions**. One image can move across multiple environments without recompiling.

## 3. Project preparation and example conventions

The build snippets below apply to a Spring Boot project that already has a `@SpringBootApplication` class and build tool wrapper. Choose only **Maven or Gradle** for your project. These are configuration parts to add to an existing project, not a complete `pom.xml` or `build.gradle`.

Practice assumptions:

- Compile with Java 21 and run on Java 21; the chosen Spring Boot version must support this Java version.
- The project has a web starter matching the Spring Boot version and `spring-boot-starter-actuator` to serve HTTP and health endpoints.
- The Spring Boot plugin version matches the project's Spring Boot version.
- If adding Spring Cloud Kubernetes, the project already imports a `spring-cloud-dependencies` BOM compatible with Spring Boot. Do not manually assign isolated Kubernetes starter versions.
- The Docker daemon is accessible when building images; on Windows, use Linux containers mode for the Linux Dockerfile in this lesson.
- Only the cluster verification section requires `kubectl`, a test namespace, and appropriate deployment permissions.

The Spring Cloud release train is chosen according to the Spring Boot line, not the image name or Kubernetes version. Check the compatibility matrix and use a supported patch version for your project before applying the examples. [Spring Cloud: choosing versions and BOM](https://spring.io/projects/spring-cloud/).

The OS commands in this lesson use **PowerShell**. On Linux/macOS, change `.\mvnw.cmd` to `./mvnw` and `.\gradlew.bat` to `./gradlew`; Docker and Kubernetes commands keep the same meaning.

### 3.1. Include only necessary features at runtime

Do not add the `all` starter just because the application runs on Kubernetes. Dependency selection affects JAR size, enabled auto-configurations, and Kubernetes API access requirements.

| Need | Suitable integration | Impact on runtime package |
| --- | --- | --- |
| Call `http://inventory` via Kubernetes Service and DNS | Standard HTTP client with Service name | No DiscoveryClient needed just for DNS resolution |
| Use the `DiscoveryClient` abstraction | Choose a Kubernetes client discovery starter | Adds client runtime; prepare ServiceAccount and permissions to read required resources |
| Load ConfigMap/Secret via Kubernetes API | Choose the corresponding config starter | Prepare the import mechanism of the version in use and minimal RBAC |
| Receive environment variables or files mounted by Kubernetes | Use Spring Boot's external configuration mechanism | No Kubernetes client needed just to read already-provided data |
| Client-side load balancing in the app | Spring Cloud LoadBalancer and appropriate instance source | Verify the actual request path; do not assume equivalence to Service load balancing |
| Watch changes with Configuration Watcher | Deploy watcher component per chosen architecture | Manage as a separate workload, with its own permissions and notification channel |

For example, if you actually need Fabric8 DiscoveryClient, the dependency belongs to the `spring-cloud-starter-kubernetes-fabric8` family; if you need config, use `spring-cloud-starter-kubernetes-fabric8-config`. Use only one client family in the same application, avoiding mixing Fabric8 with the Kubernetes Java Client. [Spring Cloud Kubernetes starters catalog](https://docs.spring.io/spring-cloud-kubernetes/reference/getting-started.html).

### 3.2. Default configuration used for practice

Set the following values in the application configuration of the practice project:

```yaml
spring:
  application:
    name: catalog-service
  lifecycle:
    timeout-per-shutdown-phase: 20s

server:
  port: 8080
  shutdown: graceful

management:
  endpoints:
    web:
      exposure:
        include: health
  endpoint:
    health:
      probes:
        enabled: true
      show-details: never
```

Explicitly enabling probes allows using the same endpoints when running JAR, Docker, and Pod. If the application uses Spring Security, configure it to allow probe agents to access the right health endpoint; do not open all of Actuator to solve a `401` error.

## 4. Creating an executable JAR with Maven

### 4.1. Packaging configuration

In a Maven project inheriting from `spring-boot-starter-parent`, add or merge the following parts:

```xml
<packaging>jar</packaging>

<properties>
    <java.version>21</java.version>
</properties>

<build>
    <finalName>catalog-service</finalName>
    <plugins>
        <plugin>
            <groupId>org.springframework.boot</groupId>
            <artifactId>spring-boot-maven-plugin</artifactId>
            <executions>
                <execution>
                    <id>repackage</id>
                    <goals>
                        <goal>repackage</goal>
                    </goals>
                </execution>
            </executions>
        </plugin>
    </plugins>
</build>
```

The execution with id `repackage` is written explicitly to show the step of converting the JAR to an executable structure. Spring Boot's parent already configures this execution, so if the project fully inherits from it, declaring the plugin is usually enough. If using an internal parent, you must manage the plugin version and appropriate execution; importing a dependency-management BOM does not automatically configure the build plugin.

The `repackage` goal works on the archive created in the `package` phase. It does not replace the compilation step or the regular `jar`. [Spring Boot Maven Plugin: executable archive](https://docs.spring.io/spring-boot/maven-plugin/packaging.html).

### 4.2. Build and inspect the artifact

```powershell
.\mvnw.cmd clean verify
jar tf .\target\catalog-service.jar | Select-String 'BOOT-INF/classes|BOOT-INF/lib|layers.idx'
java -jar .\target\catalog-service.jar
```

`verify` goes through the preceding phases, including `package`; integration tests only run if the project has bound them to the corresponding lifecycle. Do not use `-DskipTests` as a default for release builds.

Open a second terminal once the application has started:

```powershell
Invoke-RestMethod http://localhost:8080/actuator/health/liveness
Invoke-RestMethod http://localhost:8080/actuator/health/readiness
```

The expected result for the demo configuration is status `UP` once the application is ready. After the test, stop the application before reusing port `8080` for the container.

Points to observe:

- `BOOT-INF/classes` contains application classes and resources; `BOOT-INF/lib` contains packaged runtime dependencies.
- The executable JAR manifest is managed by the plugin: the launcher class and the application main class have different roles. Do not arbitrarily edit `Main-Class` to fix startup errors.
- A file with the `.original` suffix is usually the archive before repackaging; do not select it as the runtime artifact.
- A stable filename `catalog-service.jar` only helps the Dockerfile copy the right input; release identity must still be tied to version, commit, and checksum.

If there are multiple main classes, configure `mainClass` in the Spring Boot plugin. If a module is only a shared library, it should usually publish a regular JAR; executable JARs are for deployable application modules.

## 5. Equivalent approach with Gradle

A Gradle project needs to apply the Java plugin, Spring Boot plugin, and an appropriate dependency management mechanism. With Groovy DSL, configure the output name and toolchain as follows:

```groovy
java {
    toolchain {
        languageVersion = JavaLanguageVersion.of(21)
    }
}

tasks.named('bootJar') {
    archiveFileName = 'catalog-service.jar'
}
```

Build and run:

```powershell
.\gradlew.bat clean build
jar tf .\build\libs\catalog-service.jar | Select-String 'BOOT-INF/classes|BOOT-INF/lib'
java -jar .\build\libs\catalog-service.jar
```

`bootJar` creates the executable JAR. When the plugin is properly applied, `build` also goes through creating this artifact. The `jar` task may simultaneously create a JAR with the `plain` classifier; that is a different artifact. [Spring Boot Gradle Plugin: executable and plain archive](https://docs.spring.io/spring-boot/gradle-plugin/packaging.html).

If you only invoke `bootJar`, do not infer that all tests have run. Use the appropriate build lifecycle for your pipeline, then take exactly `build/libs/catalog-service.jar` to create the image.

## 6. Verifying the JAR runs before creating an image

A JAR that runs fine in the IDE is not necessarily a valid executable JAR: the IDE may provide a classpath, environment variables, and working directory that the release package does not have.

Before moving to the image, verify:

1. Launch with `java -jar` from the newly built artifact, not using the IDE's Run button.
2. The Java runtime has the same major version as the demo configuration; do not let Java on PATH differ from the build tool's Java.
3. Health endpoints work, logs are written to console, and the application does not rely on files located on the developer's machine.
4. If the application code requires a database or other services, provide test dependencies or an appropriate profile; distinguish missing external dependencies from packaging errors.
5. If a Spring Cloud Kubernetes starter is present, control local configuration so it does not accidentally read kubeconfig or call a personal cluster during the packaging test.

With the practice configuration that only receives environment variables/files and does not use the Kubernetes API, you can disable unused integrations individually:

```yaml
spring:
  cloud:
    kubernetes:
      discovery:
        enabled: false
      config:
        enabled: false
      secrets:
        enabled: false
```

Apply the exact property names for the version in use and ensure no active `kubernetes:` import remains in this test mode. When the application needs these features on the cluster, re-enable them via deployment configuration; do not use disabling them to mask RBAC errors. [Spring Cloud Kubernetes configuration properties](https://docs.spring.io/spring-cloud-kubernetes/reference/appendix.html).

## 7. Creating an image with a Dockerfile

### 7.1. Minimal Dockerfile, running as a non-root user

This example uses the Maven artifact built in the previous section. In the practice project, create a `Dockerfile` with the content:

```dockerfile
ARG JAVA_RUNTIME_IMAGE=eclipse-temurin:21-jre
FROM ${JAVA_RUNTIME_IMAGE}

WORKDIR /opt/catalog
COPY --chown=10001:10001 target/catalog-service.jar app.jar

USER 10001:10001
EXPOSE 8080
ENTRYPOINT ["java", "-jar", "/opt/catalog/app.jar"]
```

Here the Java runtime resides in the base image, while the Maven wrapper, compiler, and source code do not need to be included in the runtime image. Numeric UID/GID `10001` is used consistently with the Pod example below; the application must work without needing to write to the installation directory.

With Gradle, change only the source path of `COPY` to `build/libs/catalog-service.jar`. Do not use `COPY target/*.jar app.jar` when the directory might contain multiple JARs; artifact selection mistakes are easily mistaken for Spring errors.

`ENTRYPOINT` in JSON form ensures Java is the main process and receives stop signals directly. `EXPOSE` is metadata describing the port; it does not publish the port on the host and does not create a Kubernetes Service.

You can restrict the build context for the Maven Dockerfile with `.dockerignore` in the practice project:

```dockerignore
**
!Dockerfile
!target/
!target/catalog-service.jar
```

This is an allowlist suitable only for a Dockerfile copying an already-built JAR. If switching to a Dockerfile that compiles source code in a builder stage, you must allow the corresponding build inputs.

### 7.2. Build and smoke test the image

```powershell
docker build --tag catalog-service:0.1.0 .
docker image inspect catalog-service:0.1.0
docker run --rm --name catalog-service-demo --memory=512m -p 8080:8080 -e 'JAVA_TOOL_OPTIONS=-XX:MaxRAMPercentage=60.0' catalog-service:0.1.0
```

The last command runs in the foreground. From a second terminal:

```powershell
Invoke-RestMethod http://localhost:8080/actuator/health/readiness
docker logs catalog-service-demo
docker stop --time 30 catalog-service-demo
```

What needs confirmation is that the image starts, responds on the health endpoint, and shuts down cleanly. `--rm` removes the container when it stops; the image remains for the next step.

`MaxRAMPercentage=60.0` is just a starting value for practicing with this Dockerfile image. Heap is not all of Java memory: there are also metaspace, code cache, thread stacks, direct buffers, and native memory. Measure in practice before setting production limits. Do not blindly combine multiple ways of setting heap such as `-Xmx` and buildpack-calculated settings and assume the outcome.

### 7.3. Layer optimization once the happy path works

The Dockerfile above puts the entire JAR into a single layer. When one class changes, the layer containing the whole JAR changes. A layered JAR lets you separate infrequently changing parts from frequently changing parts so the build tool can reuse the cache.

Common groups are `dependencies`, `spring-boot-loader`, `snapshot-dependencies`, and `application`. This optimization mainly helps reuse layers and reduce data transferred for subsequent releases; it does not guarantee a significant size reduction for the initial image. [Spring Boot: efficient container images](https://docs.spring.io/spring-boot/reference/packaging/container-images/efficient-images.html).

With Spring Boot lines supporting `jarmode=tools`, you can inspect and extract using:

```powershell
java -Djarmode=tools -jar .\target\catalog-service.jar list-layers
java -Djarmode=tools -jar .\target\catalog-service.jar extract --layers --destination .\target\extracted
```

When moving to a multi-stage Dockerfile, a prep stage extracts the JAR, and the runtime stage copies each group in least-frequently-changed-first order. The launch path depends on the extracted layout. Do not randomly mix `layertools`, `tools` commands, and launcher class names from different Spring Boot generations. Use the Dockerfile matching your application version. [Spring Boot: Dockerfiles and jarmode](https://docs.spring.io/spring-boot/reference/packaging/container-images/dockerfiles.html).

## 8. Creating an image with Cloud Native Buildpacks

Cloud Native Buildpacks is a suitable option when you want to delegate preparing the Java runtime and laying out layers to a builder instead of maintaining an application Dockerfile.

### 8.1. Maven

After the testing step, run:

```powershell
.\mvnw.cmd spring-boot:build-image '-Dspring-boot.build-image.imageName=catalog-service:0.1.0'
```

This goal builds the image via the Docker daemon and ensures the necessary packaging phase is executed. Do not invoke it thinking it is merely a file format conversion unrelated to the Maven lifecycle.

When the chosen builder uses Paketo Java buildpacks, you can add the following configuration to the Spring Boot Maven Plugin's `configuration` to select Java 21:

```xml
<configuration>
    <image>
        <env>
            <BP_JVM_VERSION>21</BP_JVM_VERSION>
        </env>
    </image>
</configuration>
```

`BP_JVM_VERSION` is a build configuration for the appropriate buildpack, not something that changes the Java version of an already-built container. The builder must support the requested Java version. Pin the builder/run image in CI per project policy and check the plugin documentation before making changes. [Spring Boot Maven Plugin: OCI image and buildpack configuration](https://docs.spring.io/spring-boot/maven-plugin/build-image.html).

### 8.2. Gradle

Equivalent command:

```powershell
.\gradlew.bat bootBuildImage --imageName=catalog-service:0.1.0
```

If you need to set the Java version via Paketo in Gradle Groovy DSL:

```groovy
tasks.named('bootBuildImage') {
    environment = ['BP_JVM_VERSION': '21']
}
```

`bootBuildImage` requires access to the Docker daemon; run `build` and necessary tests before treating the image as a release candidate. Buildpacks produce images with a non-root runtime user, but the UID and filesystem layout depend on the builder/run image; do not mechanically apply the UID `10001` from the Dockerfile above. [Spring Boot Gradle Plugin: OCI image](https://docs.spring.io/spring-boot/gradle-plugin/packaging-oci-image.html).

When smoke-testing a Buildpacks image, first use the JVM configuration provided by the builder; do not add the `JAVA_TOOL_OPTIONS` meant for the Dockerfile example by default. Check startup logs to understand the memory calculation mechanism in use.

### 8.3. Choosing a single build path for the pipeline

| Criterion | Dockerfile | Cloud Native Buildpacks |
| --- | --- | --- |
| Who maintains the Java runtime and filesystem layout? | Project team via Dockerfile/base image | Selected builder and run image platform |
| OS library customization | Direct, but must be self-managed | According to builder/buildpack capabilities or extended platform |
| Layer optimization | Self-designed or using layered JAR | Handled by buildpack according to supported capabilities |
| Main command | `docker build` | `spring-boot:build-image` or `bootBuildImage` |
| Things to pin | Base image, JAR, Dockerfile, architecture | Builder, run image, buildpacks, build config, architecture |

Both approaches produce images for registry and Kubernetes use. Choose one primary path for releases to avoid having two artifacts with the same name but different runtimes or launch mechanisms.

## 9. Separating configuration, Secrets, and Kubernetes permissions from the image

### 9.1. Build-once rule, supply configuration at runtime

| Information | Can it be in the JAR/image? | Appropriate source at deployment |
| --- | --- | --- |
| Business code, dependencies | Yes | Built from defined source code |
| Defaults such as HTTP port | Yes | Can be overridden by runtime configuration |
| Environment-specific endpoint addresses | Avoid hardcoding | Environment variables or ConfigMap |
| Passwords, private keys, tokens | No | Runtime-injected Secret or secret management system |
| Kubernetes API tokens, personal kubeconfig | No | Cluster-issued workload identity when needed |
| Whether discovery/config features are enabled | Have clear defaults | Runtime configuration matching architecture |

Deleting a Secret in the final layer does not remove it from earlier layers. Therefore, do not `COPY` a Secret into the image and then `RUN rm`, and do not pass runtime credentials via build arguments or store them in the Dockerfile.

Kubernetes can inject a ConfigMap into a container as environment variables or a volume. Environment variables from a ConfigMap do not automatically update in a running process; mounted files have their own update mechanism, but that does not mean Spring automatically rereads and rebinds every bean. [Kubernetes: ConfigMaps](https://kubernetes.io/docs/concepts/configuration/configmap/).

### 9.2. Loading configuration files with Spring Boot

If Kubernetes mounts `application.yaml` at `/etc/catalog/application.yaml`, the application can load that file via an environment variable:

```text
SPRING_CONFIG_IMPORT=file:/etc/catalog/application.yaml
```

If a Secret is mounted as key-named files under `/etc/catalog-secrets/`, another approach is:

```text
SPRING_CONFIG_IMPORT=configtree:/etc/catalog-secrets/
```

These are two different configuration loading examples; when needing both simultaneously, declare the locations using the exact syntax of your Spring Boot version. Use `optional:` only when missing that source is genuinely acceptable; for required configuration, letting the application fail clearly is usually easier to operate. [Spring Boot: external configuration and configuration tree](https://docs.spring.io/spring-boot/reference/features/external-config.html).

### 9.3. When are ServiceAccount and RBAC needed?

Distinguish two data paths:

- **Kubernetes injects data into the container:** environment variables and volumes declared in the Pod. The application only reads already-present data; it does not need to call the API itself to fetch them.
- **Application calls the Kubernetes API:** DiscoveryClient or config integration accesses resources on the cluster. In that case, an identity and access permissions scoped to the namespace and actual resource types used must be granted.

Building an image cannot create a RoleBinding for the application. Do not embed a developer's kubeconfig to bypass `Forbidden` errors, and do not grant cluster-admin permissions just to make a smoke test pass.

Configuration Watcher is a component that observes and notifies changes; adding it to the architecture does not make all properties in the application refreshable. Deploying the watcher, watch permissions, and the update reception mechanism must be designed separately. [Spring Cloud Kubernetes Configuration Watcher](https://docs.spring.io/spring-cloud-kubernetes/reference/spring-cloud-kubernetes-configuration-watcher.html).

If the update strategy is Pod rollout when ConfigMap/Secret changes, keep the same image; the new deployment restarts to pick up the new configuration. If the strategy is refresh, explicitly verify which bean types and properties are updated.

## 10. Pushing the image to a registry and verifying on Kubernetes

### 10.1. Image identity and pullability

Having an image in Docker on a laptop does not mean a Kubernetes node can run it. For clusters using a registry, the following example illustrates the tagging and pushing process:

```powershell
docker tag catalog-service:0.1.0 registry.example.com/training/catalog-service:0.1.0
docker push registry.example.com/training/catalog-service:0.1.0
```

`registry.example.com` is an illustrative address: replace it with your assigned registry, authenticate using the registry's mechanism, and configure pull permissions for the cluster if needed. For local clusters, use that cluster type's image loading mechanism rather than assuming all Docker daemons share the same image store.

A tag is a name that can point to different content; a digest identifies image content. When releasing, record the commit, JAR checksum, base/builder source, and the digest returned by the registry. Use a `repository@sha256:...` reference with the actual digest if you need to lock the exact deployed content. `imagePullPolicy: Always` does not make an overwritable tag immutable. [Kubernetes: image tags, digests, and pull policy](https://kubernetes.io/docs/concepts/containers/images/).

Beyond name and pull permissions, architecture must also match. A `linux/amd64`-only image will not automatically run on an ARM64 node. Build for the right architecture or publish a multi-platform image using pipeline-supported tooling.

### 10.2. A Deployment verifying the runtime contract

The following manifest uses the **Dockerfile image with UID 10001** and the environment variable/file configuration path; it does not enable Kubernetes API calling integrations. It illustrates the runtime contract of the packaged application, not a complete manifest for all Spring Cloud Kubernetes cases.

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: catalog-service
spec:
  replicas: 1
  selector:
    matchLabels:
      app: catalog-service
  template:
    metadata:
      labels:
        app: catalog-service
    spec:
      automountServiceAccountToken: false
      terminationGracePeriodSeconds: 30
      securityContext:
        runAsNonRoot: true
        runAsUser: 10001
        runAsGroup: 10001
        fsGroup: 10001
      containers:
        - name: app
          image: registry.example.com/training/catalog-service:0.1.0
          imagePullPolicy: IfNotPresent
          ports:
            - name: http
              containerPort: 8080
          env:
            - name: SPRING_CLOUD_KUBERNETES_DISCOVERY_ENABLED
              value: "false"
            - name: SPRING_CLOUD_KUBERNETES_CONFIG_ENABLED
              value: "false"
            - name: SPRING_CLOUD_KUBERNETES_SECRETS_ENABLED
              value: "false"
            - name: JAVA_TOOL_OPTIONS
              value: "-XX:MaxRAMPercentage=60.0"
          resources:
            requests:
              cpu: 250m
              memory: 256Mi
            limits:
              memory: 512Mi
          securityContext:
            allowPrivilegeEscalation: false
            readOnlyRootFilesystem: true
            capabilities:
              drop: ["ALL"]
          volumeMounts:
            - name: tmp
              mountPath: /tmp
          startupProbe:
            httpGet:
              path: /actuator/health/liveness
              port: http
            periodSeconds: 5
            failureThreshold: 30
          readinessProbe:
            httpGet:
              path: /actuator/health/readiness
              port: http
            periodSeconds: 5
          livenessProbe:
            httpGet:
              path: /actuator/health/liveness
              port: http
            periodSeconds: 10
      volumes:
        - name: tmp
          emptyDir:
            sizeLimit: 128Mi
```

Replace the image name before deploying. The `readOnlyRootFilesystem` setting requires the application to write only to provided mounts, such as `/tmp` in the demo. If a library needs another writable directory, add an appropriate volume; do not default to switching the whole process back to root. [Kubernetes: security context](https://kubernetes.io/docs/tasks/configure-pod-container/security-context/).

If the application needs to call the Kubernetes API, change this contract: use a dedicated ServiceAccount, enable appropriate token mounting, attach minimal Role/RoleBinding, and re-enable the right features. If switching to a Buildpacks image, recheck the UID, writable directories, and memory settings according to that image.

The three probes serve different purposes:

- `startupProbe` gives the application time to start before the other probes begin operating.
- `readinessProbe` describes ability to receive traffic; a readiness failure does not trigger a container restart.
- `livenessProbe` detects a state requiring a restart; avoid coupling it to external databases or the Kubernetes API.

The example shares the application port for Actuator so probes hit the HTTP server serving requests. If separating the management port, consider that health might still respond while the business port is broken. [Spring Boot: Kubernetes probes](https://docs.spring.io/spring-boot/reference/actuator/endpoints.html).

A direct entrypoint to Java allows receiving `SIGTERM`. The demo's graceful shutdown timeout is 20 seconds, while the Pod termination grace period is 30 seconds. This is only an illustrative budget: real applications may have multiple shutdown phases and endpoint propagation delays. Measure shutdown time before deciding on configuration. [Spring Boot: graceful shutdown](https://docs.spring.io/spring-boot/reference/web/graceful-shutdown.html).

### 10.3. Observing the first run

Assuming the manifest is saved as `catalog-deployment.yaml` in the practice project and namespace `training` already exists:

```powershell
kubectl apply -n training -f .\catalog-deployment.yaml
kubectl rollout status -n training deployment/catalog-service
kubectl get pods -n training -l app=catalog-service
kubectl logs -n training deployment/catalog-service
kubectl port-forward -n training deployment/catalog-service 8080:8080
```

From a second terminal, call the readiness endpoint again on `localhost:8080`. `port-forward` only helps verify HTTP in this test; it does not prove that a Kubernetes Service, DNS, or ingress route is configured properly.

If the Pod does not work, get the Pod name from `get pods`, then inspect `kubectl describe pod -n training <pod-name>` and container logs. Diagnosing by stage is faster than immediately changing dependencies or increasing permissions.

## 11. Common errors and how to isolate them

| Symptom | Stage to check first | Specific check |
| --- | --- | --- |
| `no main manifest attribute` | Artifact selection or build config | Did you grab the executable JAR? Did Maven run repackage or Gradle run bootJar? |
| Missing class when running outside IDE | Runtime dependencies | Is a dependency marked with the wrong scope/configuration? Does the JAR contain needed libraries? |
| `UnsupportedClassVersionError` | Java runtime | Is the container's Java compatible with the compiled bytecode? |
| Docker build cannot find JAR | Build inputs | Has it been built? Are build context, artifact name, and `.dockerignore` right? |
| Buildpacks cannot connect to Docker | Image build tool | Is Docker daemon running and is context accessible? |
| `ImagePullBackOff` | Image distribution | Does the name/digest exist, are pull permissions and registry connectivity right? |
| `exec format error` | Image architecture | Does the image OS/CPU match the node? |
| Container starts then exits | Application startup | Read configuration error logs, external dependencies, and working directory |
| `Forbidden` from Kubernetes API | Identity and RBAC | ServiceAccount, namespace, and permissions for the right resource types; image build does not grant these |
| `Permission denied` | Filesystem permissions | Can the actual UID read the JAR and write to the right volume? |
| Container gets `OOMKilled` | Pod/process memory | Container limit, heap, and off-heap memory; inspect termination state and actual metrics |
| Readiness `404`, `401`, or timeout | HTTP contract | Port, path, Actuator starter, security, and startup time |
| ConfigMap changed but value stays old | Config update strategy | Using env or files? Is refresh designed, or is a rollout needed? |

Do not conclude "the container image is broken" just because a Pod is not Ready. The image might be completely runnable yet lack a Secret, lack API permissions, or fail to reach a dependency on the cluster network.

## 12. Complete hands-on exercise

Follow a single build path so you can explain the provenance of the final image:

1. Choose Maven or Gradle, explicitly recording the project's Java and compatible Spring Boot/Spring Cloud versions.
2. Use web and Actuator for the test; only add Spring Cloud Kubernetes starters when an identified need exists.
3. Build with tests, identify the right executable JAR, run with `java -jar`, and call readiness.
4. Choose Dockerfile or Buildpacks; build an image with a tag tied to the commit, then smoke test the image.
5. Record the image's Java runtime, runtime user, entrypoint, port, and required writable directories.
6. Run the same image twice with a different non-sensitive configuration, such as `SERVER_PORT`; adjust port mapping accordingly and confirm no rebuild is needed.
7. Push the image to a registry or load it into a local cluster via the appropriate mechanism, then verify the Pod and health endpoints.
8. If integrating the Kubernetes API, separately verify ServiceAccount/RBAC and discovery/config behavior; health results do not substitute for this functional test.
9. Stop a container or replace a Pod to observe shutdown, comparing against the termination time budget.

Example of step 6 for the chosen image:

```powershell
docker run --rm -p 8081:8081 -e SERVER_PORT=8081 catalog-service:0.1.0
```

In another terminal:

```powershell
Invoke-RestMethod http://localhost:8081/actuator/health/readiness
```

The Image ID does not change when only passing different environment variables. Conversely, changing dependencies or Java code must produce a new artifact/image. This is the boundary to understand before introducing ConfigMap, Secret, and Configuration Watcher into operations.

### Completion criteria

- Have an executable JAR runnable outside the IDE with an identified source artifact.
- Have an image running as a non-root user, with accessible health endpoints and a clear configuration contract.
- No Secrets or personal kubeconfig inside the JAR, image, or build configuration.
- Have evidence that the image uses the same content across environments, along with tag/digest info for traceability.
- Distinguish packaging errors, image distribution errors, runtime configuration errors, and RBAC errors.
- Explain why the application selects or omits DiscoveryClient, config starter, Spring Cloud LoadBalancer, and Configuration Watcher.

### Self-check questions

1. Why does running well in the IDE not prove `target/catalog-service.jar` is a valid executable JAR?
2. When both `catalog-service.jar.original` and `catalog-service.jar` exist, which file do you take for the Dockerfile? Based on what?
3. Why does adding `EXPOSE 8080` not make the browser automatically able to reach the application inside the container?
4. If a Kubernetes Service can be called via DNS, when is adding DiscoveryClient actually needed?
5. Why can the same image still behave wrong in another environment even when the image checksum is identical?
6. A ConfigMap changed, yet the process using environment variables still reads the old value: should this be handled at the build step or via runtime update strategy?
7. Why can changing one line of Java code still cause Docker to re-transfer a large layer when using a minimal Dockerfile?
8. If readiness succeeds but DiscoveryClient gets `Forbidden`, what two different things do these results tell you?
