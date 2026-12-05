# Choosing between a buildpack or a Dockerfile

In the **Application Packaging** chapter of the **SPRING_CLOUD_KUBERNETES** module, this lesson helps you choose how to create container images for Spring applications running on Kubernetes. The two options examined are **Cloud Native Buildpacks** via Spring Boot and a **Dockerfile** managed by the development team.

Both can produce images containing the same application code, DiscoveryClient, ConfigMap or Secret reader components, and Spring Cloud LoadBalancer. The difference lies in how the image is created, controlled, and maintained. Choosing a buildpack or a Dockerfile does not automatically grant Kubernetes permissions, create a Service, or deploy a Configuration Watcher.

## 1. Learning outcomes

After this lesson, you can:

- Explain what a builder, buildpack, run image, and Dockerfile are responsible for.
- Create an image for a Spring Boot application in both ways, using the same Java version.
- Compare customizability, caching, runtime updates, and operational overhead.
- Keep environment-specific configuration, credentials, and Kubernetes permissions outside the image.
- Propose a choice based on concrete requirements and measurable evidence.

This lesson focuses on **JVM applications**. Native images are a different packaging option with their own AOT, build resource, and testing requirements; enabling a buildpack does not automatically convert an application to a native image.

## 2. Defining the exact boundary between build and deployment

A deployment workflow can be viewed as follows:

```mermaid
flowchart LR
    A[Source code and dependencies] --> B[Test and package JAR]
    B --> C{Create image}
    C --> D[Spring Boot and Buildpacks]
    C --> E[Dockerfile and build tool]
    D --> F[Container registry]
    E --> F
    F --> G[Deployment referencing image]
    H[ConfigMap, Secret, and ServiceAccount] --> G
    G --> I[Pod running on Kubernetes]
```

The image should contain application code, dependencies, and the required runtime. The Deployment determines which image runs, resource limits, configuration injected into the container, and the ServiceAccount identity.

For example, `orders-service` uses DiscoveryClient to find `inventory-service`. The image contains the libraries and code calling DiscoveryClient; the namespace, ServiceAccount, and resource read permissions are determined at deployment time. No packaging step can replace RBAC configuration.

Similarly, one image used in both staging and production can receive different timeout values from a ConfigMap. This is the basis for **building once and promoting the same image across environments**, rather than creating an image pre-loaded with each cluster's information.

## 3. How do buildpacks work?

### 3.1. Main components

**Cloud Native Buildpacks — CNB** provides a workflow for creating images from applications using reusable components:

| Component | Responsibility |
| --- | --- |
| Builder image | Provides the build environment, lifecycle, and assembled buildpacks |
| Buildpack | Detects the application and contributes required components, such as a JVM or how to run a JAR |
| Run image | Provides the OS base for the application image at runtime |
| Application image | The final output pushed to a registry and used in a Deployment |

The builder image is not the final application image. Choosing a builder means choosing a toolset and conventions; choosing a run image means choosing a compatible runtime base.

In the approach used in this lesson, Maven locally or in CI packages the application; the Spring Boot Maven Plugin uses buildpacks to create an OCI image. Do not infer that the entire Maven process runs inside the builder. Other CNB platforms may take source code directly and organize the workflow differently.

### 3.2. How buildpacks help development teams

Application teams can use a shared configuration to select Java, build image layers, and standardize startup. Platform teams manage the builder and update process instead of requiring every service to write an entire Dockerfile from scratch.

Spring Boot supports the `spring-boot:build-image` command, and the generated image runs as a non-root user. However, this command **still requires access to a Docker daemon**. "No Dockerfile needed" does not mean "no container build infrastructure needed." See [Spring Boot: Packaging OCI Images](https://docs.spring.io/spring-boot/3.5/maven-plugin/build-image.html).

Buildpacks also do not remove the team's responsibilities: you still must inspect dependencies, builder provenance, JVM version, output image, and actual Pod behavior at runtime.

## 4. What level of control does a Dockerfile provide?

A Dockerfile describes the image creation steps: choosing a base image, copying artifacts, adding OS libraries if needed, defining the user, working directory, and launch command.

This option fits when an application has requirements that available buildpacks do not conveniently satisfy, such as:

- JNI libraries that must accompany a specific set of OS libraries.
- Internal policies requiring a specific base image.
- An auxiliary executable or agent needing a custom layout.
- CI workflows that have standardized on Dockerfiles with a team responsible for updating shared templates.

In return, the team must manage more details: base image versions, file permissions, runtime user, layers, caching, and patching paths.

A Dockerfile does not automatically produce a smaller or more secure image. The result depends on its contents and maintenance process. Docker recommends using appropriate base images, limiting runtime components, and separating stages with multi-stage builds when beneficial. See [Docker: Building best practices](https://docs.docker.com/build/building/best-practices/).

## 5. Comparing before choosing

| Criterion | Buildpack via Spring Boot | Dockerfile |
| --- | --- | --- |
| Initial effort | Fewer steps for standard Spring Boot apps | Must describe and maintain image creation steps |
| Java management | Declared via buildpack config and supported builder | Directly choose a base image with suitable Java |
| Adding OS components | May require bindings, extra buildpacks, or custom builder | Actively write install steps or use an internal base |
| Application layering | Organized by tooling per buildpack capabilities | Need to design layer order and contents |
| Runtime base updates | Can rebuild or rebase when compatible | Usually rebuild from updated base image |
| Startup conventions | Follows buildpack launcher and components | Follows team-defined ENTRYPOINT and CMD |
| CI | Requires environment compatible with plugin and builder | Depends on chosen Dockerfile build tool |
| Multi-architecture support | Must verify builder, run image, and buildpacks all support it | Must verify base image, build tool, and libraries all support it |
| Multi-service maintenance | Favorable when a centrally managed builder exists | Favorable when a centrally managed standard Dockerfile or base image exists |

These are evaluation angles, not performance guarantees. You cannot conclude that a buildpack image is always larger, a Dockerfile always builds faster, or one always starts faster without measuring under identical conditions.

## 6. Preparing a shared application for both approaches

### 6.1. Example assumptions

The configuration snippets below are for an application:

- Application name: `orders-service`.
- Spring Boot `3.5.x` line, running Java `21` JVM.
- Has Maven Wrapper, web dependency, and Actuator.
- Manages Spring Cloud and Spring Cloud Kubernetes versions compatible with the project's Spring Boot version.
- Produces a Spring Boot executable JAR at `target/orders-service.jar`.

This is an example version baseline, not a claim about the latest version. Real projects need to pin patch versions, BOMs, and plugin versions in the build configuration.

The practice machine needs JDK 21, Docker running in Linux containers mode, and the ability to download required dependencies or images. If using Windows PowerShell, replace `./mvnw` with `.\mvnw.cmd`; commands are written on one line for easy switching between shells.

**Filenames, commands, and manifests in this lesson are examples for learners to apply to their practice application; they do not imply they have already been created or run in this module.**

### 6.2. Packaging-related Maven configuration

If the project inherits from `spring-boot-starter-parent`, you can merge the following configuration into the existing `build` section:

```xml
<build>
    <finalName>orders-service</finalName>
    <plugins>
        <plugin>
            <groupId>org.springframework.boot</groupId>
            <artifactId>spring-boot-maven-plugin</artifactId>
            <configuration>
                <layers>
                    <enabled>true</enabled>
                </layers>
                <image>
                    <builder>paketobuildpacks/builder-jammy-java-tiny:latest</builder>
                    <env>
                        <BP_JVM_VERSION>21</BP_JVM_VERSION>
                    </env>
                </image>
            </configuration>
        </plugin>
    </plugins>
</build>
```

Here the parent manages the plugin version and `repackage` execution configuration. If not using this parent, you need to declare the corresponding plugin version and bind the `repackage` goal to the lifecycle so `package` creates an executable JAR; merely importing a dependency BOM does not automatically configure the Maven plugin.

`BP_JVM_VERSION` controls the Java placed into the image by the buildpack. The JDK version used for compilation and the application's bytecode level must also be compatible; changing this variable does not automatically convert newer Java bytecode into older Java bytecode.

The `latest` tag on the builder only shortens the practice example. In CI, replace it with an approved version reference or digest, while also managing a compatible run image. Pinning only the builder while leaving a mutable run-image tag still does not lock all inputs.

## 7. Option A: creating an image with a buildpack

### 7.1. Build the image

At the root directory of the example application:

```shell
./mvnw spring-boot:build-image -Dspring-boot.build-image.imageName=orders-service:bp-lab
```

The `build-image` goal ensures the lifecycle up to `package` has run before creating the image. There is no need to add `-DskipTests` to the default flow. If binding image creation to the Maven lifecycle, choose an appropriate goal like `build-image-no-fork` to avoid running the lifecycle redundantly.

The name `orders-service:bp-lab` is an image tag for comparison; it is not the Spring Boot or Java version.

Inspect the metadata of the created image:

```shell
docker image inspect orders-service:bp-lab --format '{{.Config.User}}'
docker image inspect orders-service:bp-lab --format '{{.Os}}/{{.Architecture}}'
docker image inspect orders-service:bp-lab --format '{{json .Config.Entrypoint}} {{json .Config.Cmd}}'
```

Observe the runtime user, architecture, and launch configuration. With buildpacks, a launcher may participate in setting up the JVM before the application runs; do not change the entrypoint out of habit from hand-written images.

### 7.2. Test run outside the cluster

Prepare a `local` profile that does not depend on the Kubernetes API, while providing the application's required dependent services. Then run:

```shell
docker run --rm --memory=1g -p 8080:8080 -e SPRING_PROFILES_ACTIVE=local orders-service:bp-lab
```

In another terminal:

```shell
curl http://localhost:8080/actuator/health
```

Setting `SPRING_PROFILES_ACTIVE=local` alone does not automatically create a profile or disable all integrations. You must actually configure that profile, including how to handle config imports or Kubernetes features the application is using. If the application strictly requires starting in a cluster, perform the smoke test with a test Deployment instead of the local step.

Paketo has startup JVM configuration components, including a Memory Calculator that computes the heap budget from the memory limit and non-heap portions. Therefore, test with limits similar to a Pod; do not compare an unlimited container with a tightly constrained one. See [Paketo: Java Buildpack Reference](https://paketo.io/docs/reference/java-reference/).

## 8. Option B: layered Dockerfile

### 8.1. Package the JAR first

```shell
./mvnw clean package
```

Verify the main artifact is `target/orders-service.jar`. Avoid broad wildcards when the build directory contains multiple JARs, such as regular JARs, executable JARs, or multi-module artifacts.

The example below uses the `jarmode=tools` feature of the selected Spring Boot line to separate layers. Do not copy verbatim `layertools` syntax or launcher classes from a different Spring Boot generation. Spring Boot also notes this mode is not used with archives that embed a fully executable launch script. See [Spring Boot: Dockerfiles](https://docs.spring.io/spring-boot/3.5/reference/packaging/container-images/dockerfiles.html).

### 8.2. Sample Dockerfile

```dockerfile
FROM eclipse-temurin:21-jre-jammy AS extract
WORKDIR /workspace
COPY target/orders-service.jar application.jar
RUN java -Djarmode=tools -jar application.jar extract --layers --destination extracted

FROM eclipse-temurin:21-jre-jammy
WORKDIR /app

RUN groupadd --gid 10001 app \
    && useradd --uid 10001 --gid app --no-create-home --shell /usr/sbin/nologin app

COPY --from=extract --chown=10001:10001 /workspace/extracted/dependencies/ ./
COPY --from=extract --chown=10001:10001 /workspace/extracted/spring-boot-loader/ ./
COPY --from=extract --chown=10001:10001 /workspace/extracted/snapshot-dependencies/ ./
COPY --from=extract --chown=10001:10001 /workspace/extracted/application/ ./

USER 10001:10001
EXPOSE 8080
ENTRYPOINT ["java", "-jar", "application.jar"]
```

Key points to understand:

1. The `extract` stage only unpacks the built JAR; it does not run Maven compilation and does not start the Spring application.
2. Less frequently changing dependency layers are copied before the application layer to improve cache reuse chances.
3. `application.jar` in the extracted layout references its accompanying libraries; you must not copy only this file and omit the other directories.
4. User `10001` is explicitly created and used at runtime. The `groupadd` and `useradd` commands here rely on the Ubuntu Jammy base; do not assume they exist in distroless or Alpine images.
5. An exec-form ENTRYPOINT lets Java directly receive container signals. With a custom wrapper script, signals must be forwarded properly, typically via `exec`.
6. `EXPOSE 8080` documents the intended port; it does not create a Kubernetes Service or automatically open the port externally.

The `21-jre-jammy` tag can still change content. Release pipelines should replace `FROM` references with verified digests and have a process for bumping digests during updates.

### 8.3. Restricting the build context

Because this Dockerfile only takes an already-compiled JAR, you can use an allowlist-style `.dockerignore` for the required inputs:

```text
*
!Dockerfile
!target/
target/*
!target/orders-service.jar
```

The rules above are specific to the example structure. If switching to compiling Maven inside the Dockerfile, you must redesign the context to include source code, wrapper, and necessary configs.

Do not place `kubeconfig`, ServiceAccount tokens, private keys, or registry passwords into the context and use `COPY . .`. If the build process needs access to a private artifact repository, use your build tool's ephemeral secret mechanism; do not pass secrets via `ARG` or `ENV` in a Dockerfile. See [Docker: Build secrets](https://docs.docker.com/build/building/secrets/).

### 8.4. Build and run

```shell
docker build --pull -t orders-service:df-lab .
docker image inspect orders-service:df-lab --format '{{.Config.User}}'
docker image inspect orders-service:df-lab --format '{{.Os}}/{{.Architecture}}'
docker run --rm --memory=1g -p 8080:8080 -e SPRING_PROFILES_ACTIVE=local orders-service:df-lab
```

Stop the container from Option A before reusing port 8080. Run the same health and business checks with the same profile, input data, and resource limits.

If manually setting heap via `JAVA_TOOL_OPTIONS` in the Dockerfile option, leave room for metaspace, thread stacks, direct buffers, and native libraries. Do not set `-Xmx` equal to the entire container memory limit.

## 9. Same image contract when deploying to Kubernetes

### 9.1. What belongs in the image, and what belongs in the environment?

| Content | Appropriate place to manage | Need to rebuild image on change? |
| --- | --- | --- |
| Business logic and Spring Cloud Kubernetes dependencies | JAR inside the image | Yes |
| JRE version or OS libraries | Image runtime layers | Requires a new image via rebuild or compatible update mechanism |
| Timeouts, allowed query namespaces | Deployment config or ConfigMap | Not necessarily; depends on how the app receives changes |
| Passwords and business tokens | Secret or secret management system | No; requires proper reload or rotation handling |
| Permissions to read Services, Endpoints, or config | Role, RoleBinding, and ServiceAccount | No |
| Probes, requests, and limits | Workload manifest | No |

A ConfigMap injected via environment variables does not automatically update its values in a running process. Config volumes have their own update mechanism, but a file changing does not mean Spring beans have already received the new value. Configuration Watcher and refresh or restart mechanisms must be designed around the version, config loading method, and bean types. See [Kubernetes: ConfigMaps](https://kubernetes.io/docs/concepts/configuration/configmap/).

Secrets must be provided at runtime with restricted access; putting information into a Secret does not justify baking it into an image layer. See [Kubernetes: Secrets](https://kubernetes.io/docs/concepts/configuration/secret/).

### 9.2. A manifest usable for both packaging approaches

Before using the example, push the chosen image to a registry accessible by the cluster. For instance, after replacing `registry.example.com` with an actual registry and logging in via your environment's mechanism:

```shell
docker tag orders-service:bp-lab registry.example.com/training/orders-service:bp-lab
docker push registry.example.com/training/orders-service:bp-lab
```

If choosing Dockerfile, replace the source and target tags accordingly. Record the digest returned by the registry. For private registries, configure `imagePullSecrets` or node authentication; CI login credentials are not automatically passed to kubelet.

The manifest below makes three assumptions:

- Namespace `training` and ServiceAccount `orders-service` already exist.
- RBAC grants only the permissions that enabled Spring Cloud Kubernetes features actually require.
- The application has Actuator, probes enabled, and probe endpoints accessible on port 8080.

**`IMAGE_REF` is a placeholder** and must be replaced with an actual reference, such as repository name with `@sha256:` and the full digest returned by the registry. Do not apply the manifest without replacing this value.

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-service
  namespace: training
spec:
  replicas: 1
  selector:
    matchLabels:
      app: orders-service
  template:
    metadata:
      labels:
        app: orders-service
    spec:
      serviceAccountName: orders-service
      terminationGracePeriodSeconds: 40
      containers:
        - name: orders-service
          image: IMAGE_REF
          ports:
            - name: http
              containerPort: 8080
          env:
            - name: MANAGEMENT_ENDPOINT_HEALTH_PROBES_ENABLED
              value: "true"
            - name: SERVER_SHUTDOWN
              value: graceful
            - name: SPRING_LIFECYCLE_TIMEOUT_PER_SHUTDOWN_PHASE
              value: 25s
          resources:
            requests:
              cpu: 250m
              memory: 512Mi
            limits:
              cpu: "1"
              memory: 1Gi
          securityContext:
            runAsNonRoot: true
            allowPrivilegeEscalation: false
            capabilities:
              drop:
                - ALL
          startupProbe:
            httpGet:
              path: /actuator/health/liveness
              port: http
            periodSeconds: 5
            failureThreshold: 36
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
```

Resource and timing values are starting points for the hands-on exercise, not optimal configurations for every application. The 25-second timeout applies to each Spring shutdown phase; if there are multiple phases or long-running tasks, measure total time and adjust the Pod's grace period.

The manifest does not force a specific UID to avoid assuming the buildpack image's UID matches the Dockerfile's. `runAsNonRoot` still must be verified against actual metadata and file permissions. If adding `readOnlyRootFilesystem`, identify writable paths and mount suitable volumes, especially temporary directories. See [Kubernetes: Security Context](https://kubernetes.io/docs/tasks/configure-pod-container/security-context/).

Do not replace a buildpack image's launcher with `command: ["java", ...]` just to look like a Dockerfile: doing so may bypass runtime environment setup components.

Probes are Kubernetes checks; merely writing `HEALTHCHECK` in a Dockerfile does not replace these probes. Spring Security configuration must allow kubelet to call the probe endpoints. Liveness should not directly depend on a database or Kubernetes API experiencing transient errors, as that can cause cascading restarts. See [Spring Boot: Kubernetes Probes](https://docs.spring.io/spring-boot/3.5/reference/actuator/endpoints.html#actuator.endpoints.kubernetes-probes).

### 9.3. Spring Cloud Kubernetes features do not change by build method

- **DiscoveryClient:** requires dependencies, discovery configuration, and an access path to the discovery data source. For clients calling the Kubernetes API directly, the ServiceAccount needs appropriate permissions; switching to a Dockerfile will not solve a `403 Forbidden` error.
- **ConfigMap and Secret:** distinguish API-based reading from Kubernetes mounting or environment variable injection. Reading via API requires application permissions; mounting config does not mean the application must also be granted permission to list Secrets.
- **Spring Cloud LoadBalancer:** requires the right dependency and configuration if the application actually uses client-side load balancing. A buildpack image does not automatically add this library. If only needing to reach a Kubernetes Service via DNS, evaluate whether an extra client layer is needed.
- **Configuration Watcher:** is a component that must be deployed and granted permissions separately per the chosen model; it does not appear automatically when building the application image.

An image should not contain `kubectl` just so the JVM can perform discovery. Client libraries using the API do not need to shell out to a CLI; do not add cluster admin tools to the runtime without a specific need.

## 10. Caching, patching, and reproducibility

### 10.1. What does caching help with?

Infrequently changing dependency layers can be reused when only modifying business code. This can reduce build time or the amount of data transferred. However, the outcome still depends on whether the cache exists on CI or the node, layer ordering, and whether dependencies changed.

Build cache, registry image cache, and node image cache are three different things. A fast build does not guarantee a Pod on a fresh node will pull quickly; an image already on a node does not prove the build process is efficient.

### 10.2. Rebase has limited scope

With compatible CNB images, **rebase** can swap run image layers without rebuilding the entire application. Ensure the new run image is compatible and still run verification and release a new image. Rebase does not automatically fix vulnerable Maven dependencies, nor does it guarantee updating a buildpack-contributed JRE in another layer. See [Cloud Native Buildpacks: Rebase](https://buildpacks.io/docs/for-app-developers/concepts/rebase/).

With a Dockerfile, you typically update the base image and rebuild. If you merely rebuild while still using an old base digest, you will not automatically receive new patches.

Both cases require deploying a **new image** to the Deployment. Running Pods do not automatically swap OS or JRE when a registry tag gets updated.

### 10.3. Pinning inputs and recording outputs

A release pipeline should record:

- Source code commit, resolved dependencies, and build tool versions.
- Builder, run image, or base images, along with related digests.
- Target architecture and configuration affecting the build process.
- Output image digest, test results, and inventory metadata.

Pinning inputs enables controlled investigation and reproduction; it is not enough to assert two builds will always yield identical digests if timestamps or non-deterministic sources remain. Deploying by digest references the exact tested content, whereas tags can point to different content. See [Kubernetes: Images](https://kubernetes.io/docs/concepts/containers/images/).

When changing the builder, base image, or JVM vendor, treat it as a runtime change requiring testing. "Same Java 21" does not guarantee identical TLS settings, native libraries, or memory behavior.

## 11. Decision process via a small experiment

### 11.1. Keep comparison conditions consistent

Use the same commit, dependency set, CPU architecture, business configuration, and resource budget. Record the JRE vendor and patch version of each image; if they differ, do not attribute every difference to the packaging method.

For Java on ARM and AMD64, native libraries must also be checked. Do not just rename a tag or force a platform and assume the image runs on every node.

### 11.2. Collecting evidence

| Check | What to record |
| --- | --- |
| Build with cold cache | Time and amount of data downloaded |
| Rebuild after modifying only one class | Reused layers and build time |
| Pull on a node without the image | Time and actual downloaded size |
| Start with identical CPU/memory limits | Time until readiness succeeds |
| Run identical load | Memory, CPU, latency, and errors |
| Stop Pod while requests are in flight | Stop signal, completed requests, and exit duration |
| Read config and discovery in cluster | Required features work with limited permissions |
| Update runtime with a patch | Steps, time, and level of manual intervention |

Do not use the local size shown by Docker alone to conclude network transfer volume; compressed layer sizes, shared layers, and caches can produce different results.

### 11.3. Three decision scenarios

**Scenario A — many standard Spring services:** the team has a centrally managed builder, needs no special OS libraries, and wants to standardize Java and update workflows. Buildpacks are a reasonable starting point. Confirm CI can access the daemon, builder, and runtime download sources.

**Scenario B — mandatory JNI libraries and internal base:** the application depends on native libraries verified on a specific OS base. If available builders do not satisfy this and nobody maintains a custom builder, a Dockerfile usually expresses the requirements more directly. The application team must take responsibility for updating the base and libraries.

**Scenario C — tool-constrained CI:** the pipeline lacks a Docker daemon compatible with the Spring Boot plugin. This is a build infrastructure issue to resolve first. Switching to a Dockerfile does not eliminate the need for build tooling; confirm the pipeline has a supported backend, needed permissions, and registry access.

If the organization already has a custom builder meeting Scenario B's requirements, buildpacks can still fit. Base the decision on actual platform capability, not just technology names.

## 12. Diagnosing errors at the right layer

| Symptom | Check first | What not to conclude prematurely |
| --- | --- | --- |
| Buildpack cannot connect to Docker | Daemon, context, endpoint, and CI permissions | Buildpacks do not support the application |
| Cannot download JVM or dependencies | Egress, proxy, CA, and internal repositories | Kubernetes RBAC is misconfigured |
| Dockerfile cannot find JAR | Artifact name, repackage lifecycle, and build context | Need to use a broader wildcard |
| `UnsupportedClassVersionError` | Java used for compilation and JRE inside the image | DiscoveryClient is broken |
| `exec format error` | Image architecture, node, and native executables | Increasing memory limit alone is enough |
| Works locally but Pod fails file permissions | UID/GID, writable paths, and securityContext | Container must be run as root |
| Discovery or config read returns `403` | ServiceAccount, RoleBinding, namespace, and resources | Need to switch from buildpack to Dockerfile |
| Pod `OOMKilled` or JVM lacks startup budget | Limits, heap, off-heap, threads, and JVM logs | Always fixable with a single `-Xmx` value |
| `ImagePullBackOff` | Image reference, registry permissions, connectivity, and imagePullSecrets | The JAR is definitely corrupted |
| ConfigMap edited but app keeps old value | How config is injected and refresh/restart strategy | Must rebuild the image with the new ConfigMap |

If using a minimal image without a shell or `curl`, use logs, events, probes, or debugging tools permitted by the environment. Do not add a full suite of admin tools to every image just for a one-off investigation.

## 13. Hands-on exercise and self-assessment

With the existing `orders-service` application:

1. Create two images from the same commit using the buildpack and Dockerfile approaches; record Java, architecture, and runtime user.
2. Run the same smoke test and one business request, then test stopping the container within the grace period.
3. Deploy each image in turn in the practice namespace with identical requests, limits, and required configuration.
4. Verify a Spring Cloud Kubernetes feature actually in use, such as discovery or reading a ConfigMap. Verify permissions match the actual access pattern.
5. Change only a timeout in the environment configuration. Observe when the application picks up the new value and whether a rollout or refresh is needed, without baking that configuration into the image.
6. Compare the runtime update workflow for both approaches. Write a short decision note covering requirements, evidence, choice, and maintenance owner.

You understand the lesson when you can explain the following questions without answering only with tool names:

- Who manages OS patches, who manages the JRE, and who manages application dependencies?
- Why can an image without a Dockerfile still require a Docker daemon at build time?
- Why does rebase not replace updating Maven dependencies?
- When encountering `403` from the Kubernetes API, what evidence distinguishes a permission error from a packaging error?
- Why can both image creation methods use the same manifest, yet should not be forced to use the same entrypoint?
- When only needing to call a Kubernetes Service via DNS, which Spring Cloud Kubernetes components are actually still necessary?

The desired outcome is a verifiable image running with proper configuration and permissions, along with a decision the team can sustain. Buildpacks fit when shared conventions meet needs; Dockerfiles fit when extra control has a clear rationale and an owner.
