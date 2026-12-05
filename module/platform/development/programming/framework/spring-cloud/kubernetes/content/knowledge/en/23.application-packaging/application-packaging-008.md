# Verifying the image works with selected configuration sources

## Lesson objectives

In the **Application Packaging** chapter of the **SPRING_CLOUD_KUBERNETES** module, a successfully built image only proves that the image creation step finished. Before deploying, you must prove the Spring process inside the image actually reads the chosen configuration sources, receives the right values, and reacts properly when required configuration is missing.

This lesson guides you through designing repeatable tests for environment variables, external YAML files outside the JAR, ConfigMaps, Secrets, and Kubernetes API sources if the application uses Spring Cloud Kubernetes to read the API. The guiding principle is **keep the image unchanged, vary runtime inputs, and assert observable outputs**.

After this lesson, you can:

- Build a test matrix matching the application's exact configuration strategy.
- Detect whether the application uses values from the selected source or silently falls back to defaults.
- Verify the image with Docker and on Kubernetes using the exact same artifact.
- Separate mount errors, Linux permissions, binding, RBAC, and configuration override order.
- Gather sufficient evidence to decide whether an image is ready for a deployment environment.

Examples use Linux containers, Java 21, and a compatible Spring Boot project with a web server, Actuator, and Bean Validation. Local machine commands are written in PowerShell. Choose Spring Boot, Spring Cloud, and Spring Cloud Kubernetes versions compatible with your project; do not upgrade versions solely to copy examples.

## 1. Lock the configuration contract before running the image

### 1.1. Select sources, read mechanisms, and missing-data behavior

For each configuration item, specify three things: supply source, how it enters Spring, and behavior when data is absent.

| Selected source | Read mechanism | What to verify |
| --- | --- | --- |
| Configuration packaged inside JAR | Spring Boot reads classpath | Defaults are present and contain no secrets |
| Environment variables | Spring Environment and binding | Variable names, values, and override order |
| External YAML file outside JAR | External config location or import | File exists, is readable, and is actually loaded |
| ConfigMap via volume | Kubelet mounts file, Spring Boot reads file | Resource name, key, mount path, and file loading mechanism |
| Secret as individual files | Volume and `configtree:` | Filenames map to right properties, proper read permissions |
| ConfigMap/Secret via API | Spring Cloud Kubernetes client | Starter, import, namespace, source name, token, and RBAC |

ConfigMaps and Secrets can also map to environment variables via `configMapKeyRef` or `secretKeyRef`. In that case, Spring receives environment variables; the application does not need to call the Kubernetes API itself to fetch them.

Do not force every application to test every row. If deployment only uses ConfigMap via volume and Secret via files, those are the two mandatory mechanisms for that deployment. API-based reading is a separate choice.

### 1.2. Define required inputs

In this exercise, the application has three properties:

| Property | Meaning | Rule |
| --- | --- | --- |
| `lesson.marker` | Identifier for configuration source | Each test case uses a distinct value |
| `lesson.endpoint` | Mock downstream service address | Must match the test case's expected value |
| `lesson.token` | Dummy token for practice | Required, no default in the JAR |

For example, `env-v1`, `file-v1`, and `k8s-file-v1` are distinct markers. If expecting `file-v1` and receiving `packaged-default`, the process may still be running, yet the test must fail.

In real applications, replace the illustrative property set with the real contract: URLs, timeouts, queue names, connection info, or discovery/load-balancing choices. Prepare these before building the image under test.

## 2. Create a safe observation point in the practice app

### 2.1. Verify configuration bound into a bean

The sample project needs Web MVC, Actuator, and Bean Validation components. For a Spring Boot 3 project using Maven, those are typically `spring-boot-starter-web`, `spring-boot-starter-actuator`, and `spring-boot-starter-validation`; use the corresponding dependencies for your project version.

Create the following classes in the same `example.configprobe` package.

~~~java
package example.configprobe;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.boot.context.properties.EnableConfigurationProperties;

@SpringBootApplication
@EnableConfigurationProperties(LessonSettings.class)
public class ConfigProbeApplication {
    public static void main(String[] args) {
        SpringApplication.run(ConfigProbeApplication.class, args);
    }
}
~~~

~~~java
package example.configprobe;

import jakarta.validation.constraints.NotBlank;
import org.springframework.boot.context.properties.ConfigurationProperties;
import org.springframework.validation.annotation.Validated;

@Validated
@ConfigurationProperties(prefix = "lesson")
public record LessonSettings(
        @NotBlank String marker,
        @NotBlank String endpoint,
        @NotBlank String token) {

    @Override
    public String toString() {
        return "LessonSettings[marker=" + marker
                + ", endpoint=" + endpoint
                + ", token=<redacted>]";
    }
}
~~~

~~~java
package example.configprobe;

import java.util.Map;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
public class ConfigCheckController {
    private final LessonSettings settings;

    public ConfigCheckController(LessonSettings settings) {
        this.settings = settings;
    }

    @GetMapping("/internal/config-check")
    public Map<String, Object> check() {
        return Map.of(
                "marker", settings.marker(),
                "endpoint", settings.endpoint(),
                "secretConfigured", !settings.token().isBlank());
    }
}
~~~

The endpoint returns non-sensitive values and a boolean flag; it does not return the token, token length, or a token hash. Overriding `toString()` also prevents the record's default method from exposing the token in a string if the object is accidentally logged.

This is an endpoint for the **practice application**. In production, expose similar diagnostics only over a protected internal channel. Do not open all of `/actuator/env` or `/actuator/configprops` externally just to run checks.

The `secretConfigured` flag only proves a value bound and is non-blank. If you need to prove the token has valid content accepted by the target system, add an integration call against a stub or test service that verifies authentication. Do not treat non-empty configuration as proof of a successful downstream service call.

### 2.2. Packaged configuration containing no token

Prepare `application.yaml` in the application's resources before building:

~~~yaml
spring:
  application:
    name: config-probe
  cloud:
    kubernetes:
      config:
        enabled: false
      secrets:
        enabled: false
server:
  port: 8080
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
lesson:
  marker: packaged-default
  endpoint: https://inventory.example.test
~~~

The two `spring.cloud.kubernetes.*.enabled` flags here disable the corresponding PropertySources during env/file testing mode. They are not a switch disabling every Spring Cloud Kubernetes feature. Do not enable DiscoveryClient, discovery-based LoadBalancer, or watcher if the test does not need them.

Do not declare a fallback token, and do not copy a token into the image. Missing `lesson.token` must make validation prevent the application from starting successfully.

The health endpoint verifies serving readiness; the marker verifies configuration values. Both checks serve different purposes. See [Spring Boot Actuator endpoints](https://docs.spring.io/spring-boot/reference/actuator/endpoints.html).

## 3. Keep one image for the entire chosen matrix

After completing the code and packaged config, build the executable JAR using your project's build workflow. The example below assumes the artifact is at `target/config-probe.jar`:

~~~dockerfile
# syntax=docker/dockerfile:1
FROM eclipse-temurin:21-jre-jammy
WORKDIR /app
COPY --chown=0:0 --chmod=0444 target/config-probe.jar /app/app.jar
USER 10001:10001
EXPOSE 8080
ENTRYPOINT ["java", "-Djava.io.tmpdir=/tmp", "-jar", "/app/app.jar"]
~~~

Use a numeric UID/GID and read-only root filesystem so the test mirrors restricted deployment conditions. This image creates no named account in `/etc/passwd`; the runtime uses numeric UID/GID. If the application needs account entries or a home directory, prepare them properly in your project's image.

~~~powershell
$TestImage = "config-probe:config-test"
docker build -t $TestImage .
docker image inspect $TestImage --format '{{.Id}}'
~~~

Record the local test build's image ID. Once the image is pushed to a registry, deploy using the published image's digest and record the `imageID` reported by the runtime. Local image ID and registry manifest digest are different concepts; do not conclude they must have identical strings.

Do not rebuild per marker or per environment. If you modify dependencies, the JAR, or the Dockerfile, that is a new image and relevant cases must be re-run.

If choosing a source via the Kubernetes API, add the right config starter, such as `spring-cloud-starter-kubernetes-fabric8-config` or `spring-cloud-starter-kubernetes-client-config`, **before this build**. Do not add both clients simultaneously just to test. If not choosing the API path, do not add a config starter solely to read environment variables or mounted files.

## 4. Test matrix and PASS rules

| Case | Input | Expected marker | Additional condition |
| --- | --- | --- | --- |
| ENV | Three `LESSON_*` variables | `env-v1` | Token bound, readiness succeeds |
| FILE | External YAML and file-based Secret | `file-v1` | No marker/token env vars shadowing files |
| OVERRIDE | Same files as FILE plus one marker var | `env-override` | Proves chosen override precedence |
| PROFILE | Profile-specific `staging` file | `file-staging` | Both profile and filename are right |
| K8S-VOLUME | ConfigMap and Secret via volumes | `k8s-file-v1` | Pod Ready, non-root can read files |
| K8S-API, if chosen | ConfigMap via API, Secret via volume | `k8s-api-v1` | Right client, token, and RBAC |
| MISSING-TOKEN | No token supplied from any source | No valid HTTP result | Process exits due to missing config |
| MISSING-SOURCE | Required declared source missing | Must not count as PASS | Exact failure class identified |

A positive case only PASSes when the process runs, readiness passes, and the endpoint returns the expected marker/endpoint. HTTP `200` with the wrong marker is still a FAIL.

The following PowerShell function polls the application for a bounded duration:

~~~powershell
function Wait-ConfigCheck {
    param(
        [string]$BaseUri,
        [string]$ExpectedMarker,
        [string]$ExpectedEndpoint = "https://inventory.example.test",
        [int]$TimeoutSeconds = 90
    )

    $deadline = [DateTime]::UtcNow.AddSeconds($TimeoutSeconds)
    do {
        try {
            $config = Invoke-RestMethod -Uri "$BaseUri/internal/config-check" -TimeoutSec 2
            $health = Invoke-RestMethod -Uri "$BaseUri/actuator/health/readiness" -TimeoutSec 2
            if ($config.marker -eq $ExpectedMarker -and
                $config.endpoint -eq $ExpectedEndpoint -and
                $config.secretConfigured -eq $true -and
                $health.status -eq "UP") {
                return $config
            }
        } catch {
            # Application may still be starting up.
        }
        Start-Sleep -Milliseconds 500
    } while ([DateTime]::UtcNow -lt $deadline)

    throw "Did not reach expected configuration and readiness within timeout."
}
~~~

If the application has Spring Security, adjust access permissions or the test client accordingly. Do not disable production application security just to make the sample function return PASS.

## 5. Running the image with environment variables

In the PowerShell terminal where `$TestImage` and the check function are defined:

~~~powershell
docker run -d --name config-env --read-only --tmpfs /tmp:rw,nosuid,nodev,size=64m,mode=1777 -p 127.0.0.1:18080:8080 -e LESSON_MARKER=env-v1 -e LESSON_ENDPOINT=https://inventory.example.test -e LESSON_TOKEN=lab-only-env-token $TestImage
Wait-ConfigCheck -BaseUri http://127.0.0.1:18080 -ExpectedMarker env-v1
docker logs config-env
~~~

All tokens in this lesson are dummy data. For real credentials, use your deployment environment's secret delivery mechanism; environment variables and run commands may appear in admin tools or command history.

Observed output should look like:

~~~json
{
  "marker": "env-v1",
  "endpoint": "https://inventory.example.test",
  "secretConfigured": true
}
~~~

`LESSON_MARKER` maps to `lesson.marker`. For other properties containing dashes or nested structure, check your Spring Boot version's binding rules rather than guessing variable names.

## 6. Running the image with external YAML and file-based Secret

### 6.1. Preparing test data on the host

Create directories and BOM-free UTF-8 files for the lab:

~~~powershell
$LabRoot = Join-Path (Get-Location) ".config-image-lab"
$ConfigDir = Join-Path $LabRoot "config"
$SecretDir = Join-Path $LabRoot "secrets"
New-Item -ItemType Directory -Force -Path $ConfigDir, $SecretDir | Out-Null
$Utf8 = [System.Text.UTF8Encoding]::new($false)

$FileConfig = @'
lesson:
  marker: file-v1
  endpoint: https://inventory.example.test
'@

[System.IO.File]::WriteAllText((Join-Path $ConfigDir "application.yaml"), $FileConfig, $Utf8)
[System.IO.File]::WriteAllText((Join-Path $SecretDir "lesson.token"), "lab-only-file-token", $Utf8)
~~~

These commands are for learners to create fixtures in the practice environment. Do not copy the test Secret directory into the release image's build context.

### 6.2. Mounting and loading via the right mechanism

~~~powershell
docker run -d --name config-file --read-only --tmpfs /tmp:rw,nosuid,nodev,size=64m,mode=1777 -p 127.0.0.1:18081:8080 --mount "type=bind,source=$ConfigDir,target=/etc/app-config,readonly" --mount "type=bind,source=$SecretDir,target=/run/secrets/app,readonly" -e SPRING_CONFIG_ADDITIONAL_LOCATION=file:/etc/app-config/ -e SPRING_CONFIG_IMPORT=configtree:/run/secrets/app/ $TestImage
Wait-ConfigCheck -BaseUri http://127.0.0.1:18081 -ExpectedMarker file-v1
~~~

The two paths play different roles:

- `/etc/app-config/` holds `application.yaml`, loaded as a configuration document.
- `/run/secrets/app/` holds `lesson.token`, converted by `configtree:` into a property of the same name.

Do not also declare `LESSON_MARKER` or `LESSON_TOKEN` in this case. Since the token has no default, the application can only bind the token if the file source is read successfully.

Use absolute host paths. With a remote Docker daemon, bind mounts reference the daemon host's filesystem; directories on the client machine are not automatically transferred there. Docker Desktop has its own path-sharing mechanism. See [Docker bind mounts](https://docs.docker.com/engine/storage/bind-mounts/).

### 6.3. Testing overrides and profiles

Run a new container with the same two mounts and add just one marker variable:

~~~powershell
docker run -d --name config-override --read-only --tmpfs /tmp:rw,nosuid,nodev,size=64m,mode=1777 -p 127.0.0.1:18082:8080 --mount "type=bind,source=$ConfigDir,target=/etc/app-config,readonly" --mount "type=bind,source=$SecretDir,target=/run/secrets/app,readonly" -e SPRING_CONFIG_ADDITIONAL_LOCATION=file:/etc/app-config/ -e SPRING_CONFIG_IMPORT=configtree:/run/secrets/app/ -e LESSON_MARKER=env-override $TestImage
Wait-ConfigCheck -BaseUri http://127.0.0.1:18082 -ExpectedMarker env-override
~~~

To test profiles, create an additional external file:

~~~powershell
$StagingConfig = @'
lesson:
  marker: file-staging
'@

[System.IO.File]::WriteAllText((Join-Path $ConfigDir "application-staging.yaml"), $StagingConfig, $Utf8)

docker run -d --name config-profile --read-only --tmpfs /tmp:rw,nosuid,nodev,size=64m,mode=1777 -p 127.0.0.1:18084:8080 --mount "type=bind,source=$ConfigDir,target=/etc/app-config,readonly" --mount "type=bind,source=$SecretDir,target=/run/secrets/app,readonly" -e SPRING_CONFIG_ADDITIONAL_LOCATION=file:/etc/app-config/ -e SPRING_CONFIG_IMPORT=configtree:/run/secrets/app/ -e SPRING_PROFILES_ACTIVE=staging $TestImage
Wait-ConfigCheck -BaseUri http://127.0.0.1:18084 -ExpectedMarker file-staging
~~~

An already-running container does not re-bind `LessonSettings` just because you created a staging file. The PROFILE case verifies a fresh startup with the corresponding profile.

In the example's Config Data setup, environment variables can override file data. `spring.config.additional-location` adds search locations; `spring.config.location` replaces default locations. Directories used as search locations require a trailing `/`. Use `optional:` only for sources genuinely allowed to be absent. Search, import, and binding rules are documented in [Spring Boot Externalized Configuration](https://docs.spring.io/spring-boot/reference/features/external-config.html).

## 7. Verifying ConfigMap and Secret on Kubernetes

Docker bind mounts test how Spring reads files, yet do not prove kubelet mounts the right ConfigMap/Secret or that the container's UID can read them. Therefore, if Kubernetes is the deployment target, a cluster test case is needed.

### 7.1. Manifest for volume-based reading

Save the following manifest as `config-probe-volume.yaml` in the practice environment:

~~~yaml
apiVersion: v1
kind: Namespace
metadata:
  name: config-image-lab
---
apiVersion: v1
kind: ServiceAccount
metadata:
  name: config-probe
  namespace: config-image-lab
automountServiceAccountToken: false
---
apiVersion: v1
kind: ConfigMap
metadata:
  name: config-probe-file
  namespace: config-image-lab
data:
  application.yaml: |
    lesson:
      marker: k8s-file-v1
      endpoint: https://inventory.example.test
---
apiVersion: v1
kind: Secret
metadata:
  name: config-probe-secret
  namespace: config-image-lab
type: Opaque
stringData:
  lesson.token: lab-only-kubernetes-token
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: config-probe
  namespace: config-image-lab
spec:
  replicas: 1
  selector:
    matchLabels:
      app: config-probe
  template:
    metadata:
      labels:
        app: config-probe
    spec:
      serviceAccountName: config-probe
      automountServiceAccountToken: false
      securityContext:
        runAsNonRoot: true
        runAsUser: 10001
        runAsGroup: 10001
        fsGroup: 10001
        seccompProfile:
          type: RuntimeDefault
      containers:
        - name: app
          image: config-probe:config-test
          imagePullPolicy: IfNotPresent
          ports:
            - name: http
              containerPort: 8080
          env:
            - name: SPRING_CONFIG_ADDITIONAL_LOCATION
              value: file:/etc/app-config/
            - name: SPRING_CONFIG_IMPORT
              value: configtree:/run/secrets/app/
          securityContext:
            allowPrivilegeEscalation: false
            readOnlyRootFilesystem: true
            capabilities:
              drop: ["ALL"]
          resources:
            requests:
              cpu: 100m
              memory: 256Mi
            limits:
              cpu: "1"
              memory: 512Mi
          startupProbe:
            httpGet:
              path: /actuator/health/liveness
              port: http
            periodSeconds: 5
            timeoutSeconds: 2
            failureThreshold: 30
          readinessProbe:
            httpGet:
              path: /actuator/health/readiness
              port: http
            periodSeconds: 5
            timeoutSeconds: 2
          livenessProbe:
            httpGet:
              path: /actuator/health/liveness
              port: http
            periodSeconds: 10
            timeoutSeconds: 2
          volumeMounts:
            - name: config
              mountPath: /etc/app-config
              readOnly: true
            - name: credentials
              mountPath: /run/secrets/app
              readOnly: true
            - name: tmp
              mountPath: /tmp
      volumes:
        - name: config
          configMap:
            name: config-probe-file
            defaultMode: 0444
        - name: credentials
          secret:
            secretName: config-probe-secret
            defaultMode: 0440
        - name: tmp
          emptyDir:
            sizeLimit: 128Mi
~~~

The image must be loaded onto the local cluster node or pushed to a registry. With a registry, replace `image` with the address and digest of the exact tested image. Building only on the host does not guarantee the node has that image.

The Secret in the manifest contains only dummy data. CPU, RAM, storage, and probe threshold values are illustrative numbers; adjust per application and environment.

### 7.2. Confirm at both Pod layer and application layer

~~~powershell
kubectl apply -f config-probe-volume.yaml
kubectl rollout status deployment/config-probe -n config-image-lab --timeout=180s
kubectl get pods -n config-image-lab -l app=config-probe
kubectl logs -n config-image-lab deployment/config-probe
kubectl exec -n config-image-lab deployment/config-probe -- id
kubectl exec -n config-image-lab deployment/config-probe -- ls -ln /etc/app-config/application.yaml /run/secrets/app/lesson.token
kubectl exec -n config-image-lab deployment/config-probe -- sh -c 'test -r /run/secrets/app/lesson.token && echo readable'
~~~

Do not run `cat` on a Secret to prove the file is readable. If the image lacks `sh`, `id`, or `ls`, use diagnostic tools permitted by the platform and inspect the application's actual context.

Open port-forward in one terminal:

~~~powershell
kubectl port-forward -n config-image-lab deployment/config-probe 18083:8080
~~~

In the PowerShell terminal with the check function:

~~~powershell
Wait-ConfigCheck -BaseUri http://127.0.0.1:18083 -ExpectedMarker k8s-file-v1
~~~

For volume-based reading, no Role is needed on the app's ServiceAccount to `get` ConfigMaps/Secrets itself. Kubelet provisions volumes per the Pod spec using infrastructure permissions. Do not infer that anyone should be allowed to create Pods referencing Secrets; workload deployment permissions must still be controlled.

`fsGroup` and file permissions must match the volume type and storage driver. Check post-mount metadata and actual UID rather than looking only at modes written in YAML.

If production uses `configMapKeyRef` or `secretKeyRef` instead of volumes, add a corresponding test case explicitly mapping each key to `LESSON_*` variables. Do not use the volume test result as proof for the environment-variable approach.

## 8. Verifying Kubernetes API sources if selected

### 8.1. Prerequisites before running

Perform this section only when the image already includes the matching config starter from before the build in section 3. If the current image lacks the starter and deployment does not need API reads, mark the API case as **not applicable** with a reason.

If deployment requires API reads yet the image lacks the starter, that is an omission to fix by building a new image. Do not mark that case PASS using volume-reading results.

Spring Cloud Kubernetes supports importing Kubernetes sources via `spring.config.import: "kubernetes:"`. Config Data mode and legacy bootstrap mode are two different options; do not enable both simultaneously to work around errors. See [Kubernetes PropertySource implementations](https://docs.spring.io/spring-cloud-kubernetes/reference/property-source-config.html).

API configuration must be provided early enough via environment or packaged configuration. Do not put the namespace, import, or access identity exclusively inside the very ConfigMap the client does not yet know how to load.

### 8.2. Create sources and permissions dedicated to the API case

Save the following resources as `config-probe-api-resources.yaml`:

~~~yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: config-probe-api
  namespace: config-image-lab
data:
  application.yaml: |
    lesson:
      marker: k8s-api-v1
      endpoint: https://inventory.example.test
---
apiVersion: v1
kind: ServiceAccount
metadata:
  name: config-probe-api
  namespace: config-image-lab
---
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: config-probe-api-reader
  namespace: config-image-lab
rules:
  - apiGroups: [""]
    resources: ["configmaps"]
    verbs: ["get", "list"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: config-probe-api-reader
  namespace: config-image-lab
subjects:
  - kind: ServiceAccount
    name: config-probe-api
    namespace: config-image-lab
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: Role
  name: config-probe-api-reader
~~~

The Role supports reading ConfigMaps at startup; it does not grant Secret read permissions or discovery resource permissions. If your chosen version/client/feature needs extra verbs such as watch, inspect actual requests and scope permissions accurately.

The ConfigMap name must match client configuration, not just the Deployment name. Spring Cloud Kubernetes has properties to select name, namespace, and source; see [Using a ConfigMap PropertySource](https://docs.spring.io/spring-cloud-kubernetes/reference/property-source-config/configmap-propertysource.html). Batch vs. named reads can affect RBAC; do not add `resourceNames` and assume all `list` operations still work.

### 8.3. Switch mechanisms while keeping the exact same image

This is a strategic merge patch for the Deployment in section 7. Save as `config-probe-api-patch.yaml`:

~~~yaml
spec:
  template:
    spec:
      serviceAccountName: config-probe-api
      automountServiceAccountToken: true
      containers:
        - name: app
          env:
            - name: SPRING_CONFIG_ADDITIONAL_LOCATION
              $patch: delete
            - name: SPRING_CONFIG_IMPORT
              value: "kubernetes:,configtree:/run/secrets/app/"
            - name: SPRING_CLOUD_KUBERNETES_CONFIG_ENABLED
              value: "true"
            - name: SPRING_CLOUD_KUBERNETES_CONFIG_NAME
              value: config-probe-api
            - name: SPRING_CLOUD_KUBERNETES_CONFIG_NAMESPACE
              value: config-image-lab
            - name: SPRING_CLOUD_KUBERNETES_CONFIG_FAILFAST
              value: "true"
            - name: SPRING_CLOUD_KUBERNETES_CONFIG_RETRY_ENABLED
              value: "false"
            - name: SPRING_CLOUD_KUBERNETES_SECRETS_ENABLED
              value: "false"
          volumeMounts:
            - mountPath: /etc/app-config
              $patch: delete
      volumes:
        - name: config
          $patch: delete
~~~

The patch preserves the image, Secret volume, and container security settings. It removes the volume-based YAML source so the marker cannot come from the old path, while enabling the Pod token so the client authenticates to the API.

Run:

~~~powershell
kubectl apply -f config-probe-api-resources.yaml
kubectl patch deployment config-probe -n config-image-lab --type=strategic --patch-file config-probe-api-patch.yaml
kubectl rollout status deployment/config-probe -n config-image-lab --timeout=180s
kubectl logs -n config-image-lab deployment/config-probe
~~~

After rollout, reopen port-forward to the Deployment if the old connection closed, then check:

~~~powershell
Wait-ConfigCheck -BaseUri http://127.0.0.1:18083 -ExpectedMarker k8s-api-v1
~~~

The client must reach the Kubernetes API, verify the CA, and read the token. A non-root Linux UID does not replace these conditions. ServiceAccount permissions must match client functionality; see [Security Configurations Inside Kubernetes](https://docs.spring.io/spring-cloud-kubernetes/reference/security-service-accounts.html).

This case proves **ConfigMap via API combined with Secret via volume**. It does not prove Secrets are read via API. If deployment chooses Secrets via API, run an independent case: enable the corresponding Secret mechanism for your version, remove alternative Secret sources, and grant needed RBAC for the exact namespace. Do not open Secret permissions just to make the ConfigMap case pass.

DiscoveryClient, Spring Cloud LoadBalancer, and Configuration Watcher also require separate verification if they are in deployment scope. An image loading a ConfigMap does not prove discovery finds the right instances, LoadBalancer selects the right target, or watcher updates beans successfully.

## 9. Negative cases: proving the system does not mask configuration errors

### 9.1. Missing required token

Run a container with no token, no Secret mount, and no import declared:

~~~powershell
docker run --name config-missing-token --read-only --tmpfs /tmp:rw,nosuid,nodev,size=64m,mode=1777 -e LESSON_MARKER=missing-token -e LESSON_ENDPOINT=https://inventory.example.test $TestImage
docker inspect config-missing-token --format '{{.State.ExitCode}}'
docker logs config-missing-token
~~~

The expectation is that Java exits with a non-zero code and logs show validation of `lesson.token` failed. Distinguish this error from Docker failing to create the container, a missing image, or other runtime failures. Do not just check "non-zero exit code" and conclude missing-config testing succeeded.

If the application still starts, search for a default token, an indirectly passed variable, a config source outside the contract, or a missing validation provider.

### 9.2. Missing source or wrong key

Perform the following tests on separate fixtures and lab resources:

| Intentionally induced fault | Signal to identify |
| --- | --- |
| `--mount` points to non-existent host directory | Docker refuses mount before Java runs |
| Required import points to missing directory inside container | Config Data loading error at startup |
| Secret volume lacks `lesson.token` key | Directory mounts yet binding lacks token |
| Required ConfigMap/Secret in Pod does not exist | Pod shows mount or container config failure events |
| Token file unreadable by application UID | Linux permission error, not API RBAC |
| ServiceAccount lacks API read permission | Resource access error, typically HTTP `403` |
| API unreachable or invalid CA | Timeout, DNS/connection error, or TLS error |
| Marker overridden by stale env var | App may become Ready yet returns wrong marker |

For API sources, `fail-fast` helps surface config loading failures depending on version/client support. However, a missing ConfigMap may be handled differently from an API access error. If a default still remains in the JAR, the application might start with the default marker; the marker assertion must catch that situation.

`optional:` allows skipping absent config locations; it does not make a missing required property valid, nor is it a mechanism to bypass parser, binding, TLS, or RBAC errors.

Do not fix negative cases by granting `cluster-admin`, switching the process to root, or adding fallback secrets into the JAR. Preserve the original contract and fix the missing condition.

## 10. Updating configuration differs from starting with configuration

Separate two questions:

1. Does the image start cleanly with the supplied configuration?
2. Does the running process receive configuration changes per the designed mechanism?

ConfigMaps injected as environment variables do not live-update variables already set in the process; Pods generally must be recreated to receive new values. ConfigMap volumes can be updated by kubelet after a sync interval, though `subPath` mounts do not receive automatic updates. See [Kubernetes ConfigMaps](https://kubernetes.io/docs/concepts/configuration/configmap/).

Even when a file on a volume changes, the example's `LessonSettings` bean does not rebind automatically solely from a filesystem change. With a rollout strategy, update the resource, re-run the Deployment, and verify the marker on the new Pod. With a refresh or Configuration Watcher strategy, test the entire flow end-to-end from change event to the value actually used by business beans.

The immutable record in the example is for startup verification; do not assume it supports every refresh mechanism. If in-place updates are required, choose bean types and update mechanisms supported by your library version.

When testing a config change, set a new marker and record Pod UID or restart count. That lets you distinguish an in-place update from a restarted process.

## 11. Collecting evidence and isolating failures

### 11.1. Minimum information per case

Record in the project's test results:

- Image reference, actual digest/image ID, and relevant CPU architecture.
- Test case, config source, profile, expected marker, and expected endpoint.
- Non-sensitive values actually returned by the application.
- Container/Pod status, readiness, and startup errors if any.
- PASS/FAIL or not applicable result with clear rationale.
- For Secrets, record only read/bind or successful auth evidence; never record contents.

Cross-check Docker container images without printing the entire environment:

~~~powershell
docker inspect config-env config-file config-override config-profile --format '{{.Name}} {{.Image}}'
~~~

On Kubernetes, extract image fields instead of dumping Secrets:

~~~powershell
$PodSnapshot = kubectl get pods -n config-image-lab -l app=config-probe -o json | ConvertFrom-Json
$PodSnapshot.items | ForEach-Object {
    $_.status.containerStatuses | Select-Object name, image, imageID
}
~~~

If using overwritable tags, before-and-after runs are not guaranteed to be the same image. Prefer digests in release steps.

### 11.2. Diagnostic sequence

1. **Could the runtime create the container?** Check image pull errors, mounts, and Pod events.
2. **Did Java start?** Inspect logs, exit code, and Config Data loading errors.
3. **Did configuration bind properly?** Check key names, profiles, paths, and validation.
4. **Did the application use the right values?** Compare actual marker and endpoint.
5. **Do API sources meet requirements?** Check namespace, identity, RBAC, connectivity, and CA.
6. **If dynamic updates are needed, did business beans receive new values?** Do not stop at observing the file or watcher events.

When a container ran and exited, inspect that run's logs; for Pods with restarts, you may need `kubectl logs --previous` for that Pod/container. When the container failed to be created, `kubectl describe pod` is usually more helpful than waiting for app logs.

After practicing, clean up the lab containers and workloads you created per your environment's procedure. Do not use broad name-based cleanup commands that could affect unrelated resources.

## 12. Completion criteria

An image is confirmed runnable with the selected configuration sources when:

- The same artifact passes all positive cases in the deployment contract.
- Markers and non-sensitive settings match expectations, unshadowed by defaults or other sources.
- Secrets are supplied through the exact intended mechanism and never exposed in test outputs.
- Missing required configuration or required sources are caught per contract.
- Kubernetes tests cover the target environment's actual mount or API call mechanisms.
- Discovery, load balancing, and config update features are evaluated separately when the application uses them.

The goal is concrete evidence that the image works with deployment inputs, from loading configuration through values used by the application. Select and authorize only the Spring Cloud Kubernetes features that actually participate in that flow.
