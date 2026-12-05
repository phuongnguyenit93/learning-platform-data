# Separating configuration from the image and avoiding embedded Secrets

## Lesson objectives

In the **Application Packaging** chapter of **SPRING_CLOUD_KUBERNETES**, a release needs to answer two questions: what does the image contain, and where does the Pod receive configuration at runtime?

After this lesson, you can:

- Keep the exact same image when promoting a Spring application from test environments to production.
- Classify standard configuration, sensitive information, and build-time-only data.
- Load ConfigMaps and Secrets via volumes, environment variables, or Spring Cloud Kubernetes configuration features.
- Avoid putting passwords into JARs, Dockerfiles, image layers, build contexts, and diagnostic outputs.
- Choose a controlled configuration update approach with RBAC permissions matching the mechanism actually used.

The hands-on exercise uses `catalog-service`, a Spring Boot service reading a partner service URL and an access token. All illustrative image names, namespaces, and tokens must be replaced with values from your practice environment. There are no real Secrets in this document.

## 1. The image is a software artifact; configuration is a runtime input

Suppose a team builds three images:

```text
catalog-service:1.8.0-dev
catalog-service:1.8.0-staging
catalog-service:1.8.0-prod
```

If each build copies a different `application-prod.yml` into the JAR, the production image is no longer the exact artifact tested in staging. Changing a URL also requires re-running the build pipeline. If that file contains a token, anyone authorized to pull the image also gains access credentials to the partner system.

Desired design:

```text
                         + ConfigMap dev     + Secret dev
                         |
Same image digest -------+ ConfigMap staging + Secret staging
                         |
                         + ConfigMap prod    + Secret prod
```

A deployment should be identified by the set of metadata:

```text
image digest + configuration version + Secret version reference
```

The image digest precisely describes the image contents. The configuration and Secret version names indicate which input set the Pod receives. Recording only the `1.8.0` tag is insufficient if the tag can be reassigned to another image or a same-named Secret was updated.

Not every piece of configuration must be externalized. Safe defaults like HTTP port, application name, pagination limits, and basic logging choices can reside in the JAR. Production tokens, private keys, and passwords must never be treated as defaults.

## 2. Putting the right data in the right place

| Data category | Example | Appropriate place | What to avoid |
| --- | --- | --- | --- |
| Code and libraries | Controllers, dependencies, password-free migrations | JAR and image | Separate builds just to switch environments |
| Safe defaults | Port 8080, baseline timeouts | `application.yml` inside JAR | Defaults that bypass authentication |
| Environment configuration | Partner URL, log levels, timeouts | ConfigMap or environment variables | Embedding passwords inside URLs |
| Runtime sensitive data | API tokens, DB passwords, private keys | Secret or secret management system | Putting real values in Git, JAR, or image |
| Build-time sensitive data | Token to pull libraries from private repo | CI secrets, BuildKit secret mount | Passing via Docker `ARG` or `ENV` |
| Non-sensitive references | ConfigMap name, Secret name, mount paths | Deployment and deployment config | Confusing a Secret name with the Secret value |

ConfigMaps are for non-secret data. For sensitive data, use Secrets and set up proper access control; renaming a key to `password` inside a ConfigMap adds no protection. See [Kubernetes ConfigMap concepts](https://kubernetes.io/docs/concepts/configuration/configmap/).

Secrets may encode data in Base64; Base64 is not security encryption. Protecting stored data, access permissions, and backups remains the platform's responsibility. See [Kubernetes Secret mechanism](https://kubernetes.io/docs/concepts/configuration/secret/).

## 3. Choosing how configuration enters the application

| Mechanism | Suitable when | App needs to call Kubernetes API? | How changes are picked up in this lesson |
| --- | --- | --- | --- |
| `configMapKeyRef`, `secretKeyRef` | Few keys, explicit mapping | No | Create new Pod |
| ConfigMap volume with YAML | Many structured settings | No | Create new Pod so Spring reloads |
| Secret volume and `configtree:` | Want each key provided as a file | No | Create new Pod or design custom reload |
| Spring Cloud Kubernetes Config/Secrets via API | Need Kubernetes config sources in Spring | Yes, for the API read path | Depends on configured refresh mechanism |
| Configuration Watcher | Need updates without restarting | Watcher needs API permissions | Must design both notification and refresh behavior |

In the practice below, choose **ConfigMap volume + Secret volume + Spring Boot Config Data**. This approach lets you observe the image/configuration boundary without granting extra API permissions to the application process.

Spring Cloud Kubernetes also provides DiscoveryClient, Spring Cloud LoadBalancer, and Configuration Watcher. Those features address different needs; running on Kubernetes or using a ConfigMap does not automatically create a need to enable all of them.

## 4. Preparing the Spring Boot application

### 4.1. Example assumptions

The application has:

- Java 21 and a compatible Spring Boot version; Config Data and `configtree:` are supported since Spring Boot 2.4.
- Web starter, Actuator, and validation starter.
- A `@SpringBootApplication` class in package `com.example.catalog` or a parent package of the classes below.
- An executable JAR after packaging at `target/catalog-service.jar`.

The example does not need a starter that reads Kubernetes configuration via the API. If the application currently has Spring Cloud Kubernetes starters, review and disable or remove unused API integrations according to the version running. Do not assume removing a RoleBinding automatically disables auto-configuration.

In `application.yml` packaged with the application, keep only safe defaults:

```yaml
spring:
  application:
    name: catalog-service

server:
  port: 8080

partner:
  timeout: 2s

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

Do not declare a default token and do not add a dummy token to a production profile just so the application "starts cleanly."

### 4.2. Binding and validating required configuration

Create a class in a package scanned by the application:

```java
package com.example.catalog;

import java.net.URI;
import java.time.Duration;

import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotNull;

import org.springframework.boot.context.properties.ConfigurationProperties;
import org.springframework.validation.annotation.Validated;

@ConfigurationProperties(prefix = "partner")
@Validated
public class PartnerProperties {

    @NotNull
    private URI baseUrl;

    @NotNull
    private Duration timeout = Duration.ofSeconds(2);

    @NotBlank
    private String apiToken;

    public URI getBaseUrl() {
        return baseUrl;
    }

    public void setBaseUrl(URI baseUrl) {
        this.baseUrl = baseUrl;
    }

    public Duration getTimeout() {
        return timeout;
    }

    public void setTimeout(Duration timeout) {
        this.timeout = timeout;
    }

    public String getApiToken() {
        return apiToken;
    }

    public void setApiToken(String apiToken) {
        this.apiToken = apiToken;
    }
}
```

Register it with a configuration class:

```java
package com.example.catalog;

import org.springframework.boot.context.properties.EnableConfigurationProperties;
import org.springframework.context.annotation.Configuration;

@Configuration(proxyBeanMethods = false)
@EnableConfigurationProperties(PartnerProperties.class)
public class PartnerConfiguration {
}
```

Missing `partner.api-token` or an empty value causes validation to fail. This is a configuration error to fix before receiving traffic.

The example uses a regular class and does not generate a `toString()` containing all properties. Do not log this object or the token value. For sensitive information, also review binding/validation error messages to avoid logging rejected values; error messages should state only the property name and reason.

### 4.3. Importing YAML files and configuration trees

The Deployment will pass:

```text
SPRING_CONFIG_IMPORT=file:/etc/catalog/config/application.yml,configtree:/etc/catalog/secrets/
```

The two sources have different structures:

```text
/etc/catalog/config/application.yml
    -> a YAML document

/etc/catalog/secrets/partner.api-token
    -> file content becomes the value of partner.api-token
```

Spring Boot supports file imports and `configtree:`; filenames containing dots map to property names. Keep the trailing `/` on the configuration tree path. The example intentionally omits `optional:` because required configuration must exist. See [Spring Boot Externalized Configuration](https://docs.spring.io/spring-boot/reference/features/external-config.html#features.external-config.files.configtree).

Note override precedence: environment variables and command-line arguments can override config data. If `PARTNER_APITOKEN` or `--partner.api-token=...` exists, the value received by the bean might not come from the Secret volume. Under Spring Boot's environment variable binding rules, dashes are stripped: `partner.api-token` maps to `PARTNER_APITOKEN`.

## 5. Building the image without carrying environment configuration

### 5.1. Dockerfile copying only the required artifact

An illustrative Dockerfile:

```dockerfile
FROM eclipse-temurin:21-jre
 
WORKDIR /app
COPY --chown=10001:10001 target/catalog-service.jar /app/app.jar
 
USER 10001:10001
EXPOSE 8080
ENTRYPOINT ["java", "-jar", "/app/app.jar"]
```

The base image tag is used for readability; release pipelines should pin the digest of a base image verified by the team. The application image should also be deployed by its actual digest.

The Dockerfile has no passwords, `SPRING_PROFILES_ACTIVE=prod`, copies of `.env`, or commands copying production config folders. The application runs under a non-root UID; `/app` only needs read access to the JAR, not write permission.

An allowlist-style `.dockerignore` for this example:

```dockerignore
**
!Dockerfile
!.dockerignore
!target/
target/**
!target/catalog-service.jar
```

Only the JAR is allowed into the build context for `COPY`. When other files are needed, add them deliberately. The `.dockerignore` mechanism is explained in [Docker build context documentation](https://docs.docker.com/build/concepts/context/#dockerignore-files).

**Important limitation:** if the JAR already contains `BOOT-INF/classes/application-prod.yml` with a password, `.dockerignore` cannot remove a password inside the JAR. Inspect application resources before packaging and scan artifacts after packaging.

### 5.2. Why "copy then delete" is still dangerous

This is a pattern you must not use:

```dockerfile
# Wrong: sensitive content already entered a layer.
COPY production.env /app/production.env
RUN rm /app/production.env
```

Deleting a file in a later layer does not erase content already present in an earlier layer. Similarly, using a multi-stage build does not automatically make everything in the builder safe: caches, logs, build outputs, or artifacts copied to the final stage can still carry sensitive data.

Prevent Secrets from entering unnecessary inputs from the start. If a real credential has already appeared in an image or Git, deleting the file in a new commit is not enough; revoke or rotate that credential and handle retained copies according to your team's procedure.

### 5.3. Distinguishing build-time Secrets from runtime Secrets

A token to download dependencies from a private Maven repository is only for building. A token to call a partner service is only for the running application. Do not share them and do not inject runtime tokens into the image packaging pipeline.

When authentication is required during a Docker build, use a BuildKit secret mount. The snippet below belongs to a separate Maven builder stage, not an addition to the runtime Dockerfile above:

```dockerfile
# syntax=docker/dockerfile:1
# Assumes the builder stage already has Maven, pom.xml, and source code.
RUN --mount=type=secret,id=maven_settings,required=true \
    mvn -s /run/secrets/maven_settings -B -DskipTests package
```

Command supplying the file from CI's secret store:

```bash
docker build --secret id=maven_settings,src=/secure/ci/maven-settings.xml .
```

The path above is an example; do not commit that file to the repository. A secret mount only exposes data to the build step that needs it, though the build command can still leak it if it prints it or copies content into an artifact. Docker recommends secret mounts over `ARG`/`ENV` containing sensitive data in [Build secrets](https://docs.docker.com/build/building/secrets/).

## 6. Deploying ConfigMap and Secret outside the image

### 6.1. Creating the namespace and ConfigMap

Save the following manifest as `catalog-config.yml` in the practice environment:

```yaml
apiVersion: v1
kind: Namespace
metadata:
  name: catalog-lab
---
apiVersion: v1
kind: ConfigMap
metadata:
  name: catalog-config-v1
  namespace: catalog-lab
immutable: true
data:
  application.yml: |
    partner:
      base-url: https://partner.sandbox.example
      timeout: 3s
```

The `example` domain is an illustrative address, not a service for sending real requests. If implementing a live partner call flow, replace it with a test endpoint you control.

`immutable: true` is chosen so v1 configuration does not change unintentionally. When a new timeout is needed, create `catalog-config-v2` and update the reference in the Deployment.

Apply:

```bash
kubectl apply -f catalog-config.yml
```

### 6.2. Providing a Secret without putting real values in Git manifests

In a real environment, a secret management system or an authorized pipeline should create the Secret. In the lab, the example assumes `/secure/lab/partner-token` was provisioned outside the source directory, with proper read permissions and outside the build context.

The file contains a single token with no trailing newline. Do not pass real tokens via `--from-literal=...` in shells that store command history or CI logs.

```bash
kubectl -n catalog-lab create secret generic catalog-partner-v1 \
  --from-file=partner.api-token=/secure/lab/partner-token
```

The command creates a new Secret; if the name already exists, use a new versioned name per your deployment workflow. Do not use `-o yaml` to output Secret values into logs.

Using `--from-file` reduces the chance of putting tokens on the command line, but does not replace controls over the source file, permissions of the Secret creator, and protection of the host running the command. The example file must be managed and cleaned up per the environment's secret storage policy.

### 6.3. Mounting into the Deployment

Save the following manifest as `catalog-deployment.yml`. Before applying, replace `registry.example.com/catalog-service@sha256:REPLACE_WITH_REAL_DIGEST` with your built and pushed image; this is a placeholder, not a runnable image.

```yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: catalog-runtime
  namespace: catalog-lab
automountServiceAccountToken: false
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: catalog-service
  namespace: catalog-lab
spec:
  replicas: 2
  selector:
    matchLabels:
      app: catalog-service
  template:
    metadata:
      labels:
        app: catalog-service
      annotations:
        example.com/config-version: "v1"
        example.com/secret-version: "v1"
    spec:
      serviceAccountName: catalog-runtime
      automountServiceAccountToken: false
      securityContext:
        runAsNonRoot: true
        runAsUser: 10001
        runAsGroup: 10001
        fsGroup: 10001
      containers:
        - name: app
          image: registry.example.com/catalog-service@sha256:REPLACE_WITH_REAL_DIGEST
          ports:
            - name: http
              containerPort: 8080
          env:
            - name: SPRING_CONFIG_IMPORT
              value: "file:/etc/catalog/config/application.yml,configtree:/etc/catalog/secrets/"
          securityContext:
            allowPrivilegeEscalation: false
            readOnlyRootFilesystem: true
            capabilities:
              drop: ["ALL"]
          volumeMounts:
            - name: app-config
              mountPath: /etc/catalog/config
              readOnly: true
            - name: partner-secret
              mountPath: /etc/catalog/secrets
              readOnly: true
            - name: app-tmp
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
          resources:
            requests:
              cpu: 100m
              memory: 256Mi
            limits:
              memory: 512Mi
      volumes:
        - name: app-config
          configMap:
            name: catalog-config-v1
            items:
              - key: application.yml
                path: application.yml
        - name: partner-secret
          secret:
            secretName: catalog-partner-v1
            defaultMode: 0440
            items:
              - key: partner.api-token
                path: partner.api-token
        - name: app-tmp
          emptyDir:
            sizeLimit: 128Mi
```

Both data volumes are read-only. `/tmp` has a dedicated volume so the application still has temporary write space when the root filesystem is read-only. `fsGroup` lets the non-root UID read the Secret by group; verify file permission policies with your deployment environment.

Mount the whole directory rather than using `subPath`. Kubernetes can update volume contents over time when using mutable resources, whereas `subPath` mounts do not receive automatic Secret updates. See [Secrets as files in a Pod](https://kubernetes.io/docs/concepts/configuration/secret/#using-secrets-as-files-from-a-pod).

Probes use Actuator health endpoints. If using Spring Security, configure permissions so kubelet can access the exact probe endpoints; do not open all of Actuator. See [Actuator endpoints](https://docs.spring.io/spring-boot/reference/actuator/endpoints.html).

```bash
kubectl apply -f catalog-deployment.yml
kubectl -n catalog-lab rollout status deployment/catalog-service --timeout=180s
kubectl -n catalog-lab get pods -l app=catalog-service
```

If the image lives in a private registry, configure `imagePullSecrets` appropriately. A Secret used by kubelet to pull images is a different concern from the application's runtime token.

## 7. Secret read permissions: distinguishing application process from platform

The Deployment above creates no Role or RoleBinding for `catalog-runtime`. The Spring process only reads mounted files and receives no ServiceAccount token. Having kubelet prepare the volume does not require granting `get secrets` permission to the application's ServiceAccount.

That does not mean the Secret has no risk. Anyone authorized to create Pods in the namespace may be able to create a Pod that mounts Secrets in that namespace. Therefore, workload creation permissions, container exec permissions, and Secret read permissions must be evaluated together. See [Kubernetes Secrets good practices](https://kubernetes.io/docs/concepts/security/secrets-good-practices/).

When choosing **Spring Cloud Kubernetes reading via API**, the design changes:

1. Identify which application or controller makes the call.
2. Select the exact namespace and resource names to read.
3. Grant permissions matching actual operations, checking whether the client uses `get`, `list`, or `watch`.
4. Grant Secret permissions only if this feature is genuinely required.
5. Do not use `cluster-admin` to work around configuration errors.

Spring Cloud Kubernetes has `ConfigMap PropertySource` and `Secrets PropertySource`. The API-based Secret reading path must be actively enabled; the documentation also recommends using volumes and restricting permissions when the API is needed. See [ConfigMap PropertySource](https://docs.spring.io/spring-cloud-kubernetes/reference/property-source-config/configmap-propertysource.html) and [Secrets PropertySource](https://docs.spring.io/spring-cloud-kubernetes/reference/property-source-config/secrets-propertysource.html).

For the API path, use documentation matching the exact Spring Boot, Spring Cloud release train, and Spring Cloud Kubernetes versions you selected. Do not copy bootstrap or reload configs from an arbitrary version and assume identical behavior.

An operator permitted to impersonate can test ServiceAccount permissions:

```bash
kubectl auth can-i get secrets \
  --as=system:serviceaccount:catalog-lab:catalog-runtime \
  -n catalog-lab
```

With the lab design, the expected result is `no`. An impersonation-denied error reflects the permissions of the user running the command, not whether the ServiceAccount can read Secrets.

## 8. Changing configuration or rotating Secrets without rebuilding the image

### 8.1. Data changing does not mean beans change

Distinguish four moments:

```text
Kubernetes resource changes
        |
        v
File inside Pod is updated
        |
        v
Spring reloads values into Environment/beans
        |
        v
Running client actually uses the new value
```

Environment variables already passed to a container do not update when the ConfigMap/Secret source changes. Volumes can receive changes after a delay; Spring Boot still does not automatically refresh beans just because a file changed.

Even after properties are refreshed, an HTTP client that copied the token into an interceptor or an already-open connection pool may continue holding stale state. Therefore, verify the behavior of the component using the configuration, not just the file.

### 8.2. Primary strategy of this lesson: new versions and rollout

Example changing timeout from `3s` to `5s`:

1. Create `catalog-config-v2` with the new YAML; you can continue using `immutable: true`.
2. Change `volumes[].configMap.name` in the Deployment to `catalog-config-v2`.
3. Update annotation `example.com/config-version` to `"v2"`.
4. Apply the Deployment and wait for rollout; keep the same image digest.
5. Confirm new Pods are healthy and behavior uses the new timeout.

Modifying the Pod template triggers a rollout. Annotations only record the version; Kubernetes does not automatically compute a checksum for ConfigMap contents. If a pipeline uses a checksum annotation, the pipeline or templating tool must compute and update it itself.

Rotate tokens by the same principle: create `catalog-partner-v2`, update the Secret reference and annotation, roll out, confirm connections use the new token, and only then revoke the old token. If the partner system supports two concurrently valid tokens, use an overlap window so old and new Pods both work during the rolling update.

Rollback must re-select **the entire compatible reference set**. Reverting the Deployment to the old Secret will not work if the old token was already revoked; in that case, restore access using still-valid credentials. Retain old ConfigMap/Secret versions during the rollback window per policy instead of deleting them immediately after rollout.

If forced to edit a resource in place with the same name, actively recreate Pods, such as via `kubectl rollout restart`. With the immutable `catalog-config-v1` in the lab, you must create a newly named resource; `data` cannot be edited directly.

### 8.3. When to use Configuration Watcher?

Configuration Watcher can help send refresh signals to Spring Cloud applications. It does not turn every bean or client into a self-updating object; you must still design permissions, how refresh or Bus is invoked, and test post-refresh behavior. See [Configuration Watcher](https://docs.spring.io/spring-cloud-kubernetes/reference/spring-cloud-kubernetes-configuration-watcher.html).

Consider Watcher when configuration change latency is a specific operational requirement, rollouts carry significant cost, and the team has tested refresh across every property type. Protect the refresh endpoint as an administrative operation. A model with a controller watching resources also needs its own RBAC for the controller; do not copy those permissions to every application.

For tokens or client-initialization configs, versioning and rollout are usually easier to reason about. Base the final decision on update requirements and application behavior, not on the fact that a library includes a reload feature.

## 9. Verifying without printing Secrets

### 9.1. Checking image and deployment state

The following commands read only necessary information:

```bash
kubectl -n catalog-lab get deployment catalog-service \
  -o jsonpath='{.spec.template.spec.containers[0].image}'

kubectl -n catalog-lab get deployment catalog-service \
  -o jsonpath='{.spec.template.spec.volumes[?(@.name=="partner-secret")].secret.secretName}'

kubectl -n catalog-lab get secret catalog-partner-v1 \
  -o custom-columns=NAME:.metadata.name,TYPE:.type

kubectl -n catalog-lab rollout status deployment/catalog-service --timeout=180s
```

Compare the image digest before and after changing configuration: the digest must stay the same if only changing the ConfigMap or Secret. Match resource names against approved versions, then test non-sensitive behavior such as timeouts or authentication outcome via an authorized test request.

To inspect probes in the lab:

```bash
kubectl -n catalog-lab port-forward deployment/catalog-service 8080:8080
```

In another terminal:

```bash
curl -fsS http://localhost:8080/actuator/health/readiness
```

A successful health check proves the application satisfies probes, not that the token is valid at the partner service. Only a suitable interactive test verifies that.

### 9.2. Inspecting artifacts and leak paths

During the packaging process, check:

- Resource listings inside the JAR, especially `application-*.yml`, `.env`, keystores, and private keys that must not be released.
- Secret scanning across source, artifacts, and image layers using tools selected by the team.
- Build logs and startup logs to avoid config contents, `Authorization` headers, or responses containing tokens.
- Build contexts, caches, and intermediate artifacts per retention policy.

`docker history` and `docker inspect` can help spot abnormal build commands or environment variables, but do not prove an image is clean of Secrets. When investigating an image suspected of leaks, their output can also contain sensitive data; do not paste it verbatim into shared logging systems.

Do not use `printenv`, `cat /etc/catalog/secrets/partner.api-token`, `kubectl get secret -o yaml`, or expose `/actuator/env` to prove the application "received the token." If diagnostic logs are needed, log only the pipeline-assigned Secret version identifier, missing property name, or sanitized authentication outcome.

## 10. Common errors and troubleshooting

| Symptom | Cause to check | Resolution |
| --- | --- | --- |
| Pod fails to create container due to volume | Wrong Secret/ConfigMap name, different namespace, or missing key in `items` | Verify references and key names; view events within permitted scope |
| App reports missing `partner.api-token` | Wrong import, missing file, or empty content | Check mount path, filename, and Secret source; do not print contents |
| File exists but Java cannot read it | Mismatched UID/GID and mode | Check `runAsUser`, `fsGroup`, mode, and volume policy |
| External configuration has no effect | Property overridden by environment/command line | Find duplicate declarations; standardize one owner per key |
| File changed but app uses old value | Spring not reloaded or client caches a copy | Rollout or use a verified refresh design |
| App reports 403 reading Kubernetes API | Active starter/API loader lacks permission | Decide whether API is needed, then disable excess integration or grant narrow permissions |
| Rollout finishes but partner calls fail | Wrong/expired token, wrong endpoint, or unreachable network | Check input versions and controlled connectivity test |
| Readiness succeeds despite expired token | Default probe does not check partner authentication | Separate process health from integration health; add appropriate observability |
| Token discovered in old image | Baked into JAR, layer, or metadata | Revoke token, rebuild from clean inputs, and purge affected images/caches |

Do not mechanically put partner service status into liveness: external outages can restart all Pods without fixing the root cause. Choose readiness signals and alerts based on actual serving requirements.

## 11. Reinforcement exercise

Perform in the lab namespace using test data only:

1. Build an image without any token; record the digest.
2. Provide `catalog-config-v1` and `catalog-partner-v1` outside the image; deploy using that digest.
3. Confirm rollout and probes, then verify the app can call a test endpoint if an integration flow is implemented.
4. Create ConfigMap v2 with a different timeout, update the Deployment, and prove the image digest does not change.
5. Create Secret v2 and practice a token rotation workflow with an overlap window before revoking v1.
6. Try referencing a non-existent Secret; identify the error at volume preparation rather than editing the Dockerfile.
7. Try an existing Secret with an empty token; observe the Spring startup validation error without printing the value.
8. Record the version set used for rollback and explain what happens if the old token was already revoked.

The exercise is complete when you can demonstrate configuration changes independently of the image, the application fails fast when required data is missing, and the Secret delivery path never passes through packaged artifacts or diagnostic logs.
