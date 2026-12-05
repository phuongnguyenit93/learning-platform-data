# Reading Secrets from a Volume Mounted into a Container

In the **Secret** chapter of the **SPRING_CLOUD_KUBERNETES** module, this lesson shows how to bring sensitive information into a Spring application via files inside the container. Kubernetes mounts a Secret as a volume; the application reads the files or lets Spring Boot map those files to configuration properties.

The running scenario is a Spring Boot service that needs a token to call a partner. The token is supplied at deployment time and is not in the source code or image. We also use a public version identifier to observe the token change process without printing the token to the screen.

After this lesson, you will be able to:

- Declare a Secret volume and map each key to the path the application needs.
- Use `configtree:` to bind file contents into `@ConfigurationProperties`.
- Coordinate file permissions with the Java process UID/GID.
- Distinguish between updating files on a volume, updating Spring configuration, and changing the credentials the client actively uses.
- Determine when Kubernetes API permissions or Configuration Watcher are needed.

## 1. How a Secret Moves from Kubernetes to Spring

```mermaid
flowchart LR
    S["Secret in namespace"] --> K["kubelet"]
    K --> V["Secret volume in Pod"]
    V --> F["Files in container"]
    F --> B["Spring Boot configtree"]
    B --> P["Configuration bean"]
    P --> C["Client calling partner"]
```

In this flow, kubelet handles delivering Secret data to the volume. The Java process only needs read permission on the corresponding files; it does not need to call the API to fetch the Secret itself. Spring Cloud Kubernetes also recommends sharing Secrets via volumes when the deployment model allows it. [Secrets PropertySource reference](https://docs.spring.io/spring-cloud-kubernetes/reference/property-source-config/secrets-propertysource.html).

Three concepts are often confused:

| Component | Role in Example |
| --- | --- |
| `volumes[].secret.secretName` | Selects the Secret object in the same namespace as the Pod |
| `volumeMounts[].mountPath` | Chooses where the container sees the data |
| `spring.config.import` | Instructs Spring Boot to load configuration from the mounted path |

A directory appearing in the container is not enough for Spring to automatically know which properties live inside it. Conversely, declaring `configtree:` does not create a volume; Kubernetes still needs the mount configuration.

## 2. Scope and Practice Prerequisites

The Java sample below uses Java 17 or higher and Spring Boot 3.x. The project needs three starters, with versions managed by the project's Spring Boot parent/BOM:

```xml
<dependencies>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-web</artifactId>
    </dependency>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-validation</artifactId>
    </dependency>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-actuator</artifactId>
    </dependency>
</dependencies>
```

This example reads volumes using Spring Boot's built-in capability, so no Spring Cloud Kubernetes starter is needed just to load the Secret. When integrating into a project that uses Spring Cloud, continue using the compatible Boot/Cloud version set already chosen by the project.

You need a Kubernetes cluster running Linux containers, `kubectl` pointing to the lab environment, and permission to create Namespaces, Secrets, ServiceAccounts, and Deployments. The deployer's permissions differ from the permissions of the ServiceAccount used by the application.

The filenames in the hands-on section are files the learner will create when deploying the example. The image `registry.example.com/training/partner-service:secret-volume-v1` is an illustrative address and must be replaced with an actual image containing the application below that can run as UID 10001.

## 3. Creating the Secret and Designing Filenames

Create `namespace.yaml`:

```yaml
apiVersion: v1
kind: Namespace
metadata:
  name: secret-volume-lab
```

Create `partner-secret.yaml`:

```yaml
apiVersion: v1
kind: Secret
metadata:
  name: partner-credentials
  namespace: secret-volume-lab
type: Opaque
stringData:
  api-token: "DEMO_ONLY_TOKEN_V1"
  credential-version: "v1"
```

The token above is completely dummy data, for lab use only. For real credentials, use an organization-approved Secret provisioning process instead of putting values in repositories or command history.

We deliberately decouple storage key names from Spring property names:

| Key in Secret | Expected File in Container | Spring Property |
| --- | --- | --- |
| `api-token` | `/etc/partner-secrets/app.partner.token` | `app.partner.token` |
| `credential-version` | `/etc/partner-secrets/app.partner.credential-version` | `app.partner.credential-version` |

The path column will be realized via `items[].path` in the Deployment. `credential-version` is a public label for the credential set, not a token, and must not be used as proof that the partner accepted the token.

## 4. Mounting the Volume into the Container

Create `deployment.yaml`:

```yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: partner-service
  namespace: secret-volume-lab
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: partner-service
  namespace: secret-volume-lab
spec:
  replicas: 1
  selector:
    matchLabels:
      app: partner-service
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 0
  template:
    metadata:
      labels:
        app: partner-service
    spec:
      serviceAccountName: partner-service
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
          image: registry.example.com/training/partner-service:secret-volume-v1
          ports:
            - name: http
              containerPort: 8080
          securityContext:
            allowPrivilegeEscalation: false
            capabilities:
              drop:
                - ALL
          volumeMounts:
            - name: partner-secret-volume
              mountPath: /etc/partner-secrets
              readOnly: true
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
        - name: partner-secret-volume
          secret:
            secretName: partner-credentials
            optional: false
            defaultMode: 288
            items:
              - key: api-token
                path: app.partner.token
              - key: credential-version
                path: app.partner.credential-version
```

Design decisions in the manifest:

- `name: partner-secret-volume` links the volume declaration to the mount; this name is not the Secret name.
- `items` projects only the two needed keys and renames the files according to the application's configuration contract.
- `optional: false` expresses that the Secret is required. A missing Secret or a missing listed key will prevent the volume from being set up successfully.
- `readOnly: true` expresses that the application only consumes the data.
- Mounting a dedicated directory avoids shadowing other files in the image and avoids needing `subPath`.

Kubernetes supports setting permissions for the entire Secret volume via `defaultMode`, or per entry in `items`. [Guide to projecting keys and access permissions](https://kubernetes.io/docs/tasks/inject-data-application/distribute-credentials-secure/).

### Read Permissions of the Java Process

`288` above is the decimal equivalent of octal `0440`: owner and group have read access. Using decimal avoids numeric representation confusion when manifests pass through JSON/YAML conversion tools.

`runAsUser` and `runAsGroup` specify the account running the application; `fsGroup` grants volume access through the group. In this Linux lab environment, group 10001 must be able to read the Secret files. Always verify actual permissions inside the container after admission policies and the runtime apply. [Security context and volume permissions](https://kubernetes.io/docs/tasks/configure-pod-container/security-context/).

Do not change this to `0400` and assume a non-root process can read it: if the file is owned by root and only the owner has read permission, UID 10001 can receive `Permission denied`. Nor should you run the application as root to bypass permission errors.

### Why Is There No Role or RoleBinding?

The example only uses files mounted by Kubernetes, so no `get/list/watch` Secret permissions are granted to the application's ServiceAccount. `automountServiceAccountToken: false` fits this example that does not call the Kubernetes API.

When adding DiscoveryClient, loading ConfigMap/Secret via API, or other Spring Cloud Kubernetes features that call the API, design credentials and RBAC separately for those operations. Being able to read a volume does not prove those features have sufficient permissions to operate.

## 5. Loading Files with Spring Boot `configtree`

Place the following configuration in the application's `application.yaml`:

```yaml
spring:
  application:
    name: partner-service
  config:
    import: "configtree:/etc/partner-secrets/"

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

With `configtree:`, file and directory names form the property name; file contents form the value. Thus, the file `app.partner.token` is used as property `app.partner.token`. A file containing a complete YAML configuration should be imported with `file:`, rather than treating the entire YAML as the value of a single configtree key. [Spring Boot: configuration trees](https://docs.spring.io/spring-boot/3.5/reference/features/external-config.html#features.external-config.files.configtrees).

The example uses a mandatory import. `optional:configtree:/etc/partner-secrets/` is only suitable when the application is designed to tolerate a missing directory; it does not replace validating required properties.

### Binding and Validating Values at Startup

Create `PartnerProperties.java`:

```java
package com.example.partner;

import jakarta.validation.constraints.NotBlank;
import org.springframework.boot.context.properties.ConfigurationProperties;
import org.springframework.validation.annotation.Validated;

@Validated
@ConfigurationProperties(prefix = "app.partner")
public record PartnerProperties(
        @NotBlank String token,
        @NotBlank String credentialVersion
) {
    @Override
    public String toString() {
        return "PartnerProperties[token=<redacted>, credentialVersion="
                + credentialVersion + "]";
    }
}
```

Register the configuration bean in `PartnerApplication.java`:

```java
package com.example.partner;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.boot.context.properties.EnableConfigurationProperties;

@SpringBootApplication
@EnableConfigurationProperties(PartnerProperties.class)
public class PartnerApplication {

    public static void main(String[] args) {
        SpringApplication.run(PartnerApplication.class, args);
    }
}
```

The `@NotBlank` constraints stop application startup if the token or version identifier is missing. `toString()` is overridden because the default record implementation would include the token field; even so, the application must avoid logging the token via its accessor or HTTP client.

Add a lab-only endpoint to observe the bound value, in `CredentialVersionController.java`:

```java
package com.example.partner;

import java.util.Map;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
public class CredentialVersionController {

    private final PartnerProperties properties;

    public CredentialVersionController(PartnerProperties properties) {
        this.properties = properties;
    }

    @GetMapping("/lab/credential-version")
    public Map<String, String> credentialVersion() {
        return Map.of("boundVersion", properties.credentialVersion());
    }
}
```

The endpoint returns only the public version identifier. For the business flow, the client calling the partner obtains the token from this bean to set up the authentication mechanism required by the partner API. Do not add an endpoint that returns the token to test whether the Secret was loaded.

The health probes in the sample tell kubelet whether the application is running and ready to serve according to Spring Boot's state. They do not verify whether the token is valid at the partner system. A real authentication check must be designed separately; avoid tying partner outages to liveness so the Pod does not restart continuously. [Spring Boot: Kubernetes probes](https://docs.spring.io/spring-boot/3.5/reference/actuator/endpoints.html#actuator.endpoints.kubernetes-probes).

### Choosing One Clear Configuration Loading Path

This lesson imports only `configtree:`, without simultaneously adding `kubernetes:` to reload the same Secret. If a project already has Kubernetes starters and imports, inspect existing configuration before combining examples.

Older examples may use `spring.cloud.kubernetes.secrets.paths` and the bootstrap mechanism. Do not assume those properties apply to every version. Consult documentation for your project's exact release; for this lesson, the contract to maintain is the mount path and Spring Boot's `configtree` import.

If you also pass the token via environment variables or JVM arguments, the application may choose the higher-precedence source. In that case, the file is right, yet the credential the application uses differs from what you expected.

## 6. Deploying and Verifying Without Printing the Token

After building and providing the actual image, run the following commands in the lab environment:

```shell
kubectl apply -f namespace.yaml
kubectl apply -f partner-secret.yaml
kubectl apply -f deployment.yaml
kubectl -n secret-volume-lab rollout status deployment/partner-service --timeout=180s
kubectl -n secret-volume-lab get pods -l app=partner-service
```

These are hands-on steps for learners to run on their own cluster. Startup time also depends on image pull speed and cluster resources.

If the image includes the corresponding inspection utilities:

```shell
kubectl -n secret-volume-lab exec deployment/partner-service -c app -- id
kubectl -n secret-volume-lab exec deployment/partner-service -c app -- ls -lnL /etc/partner-secrets
kubectl -n secret-volume-lab exec deployment/partner-service -c app -- test -r /etc/partner-secrets/app.partner.token
kubectl -n secret-volume-lab exec deployment/partner-service -c app -- test -s /etc/partner-secrets/app.partner.token
kubectl -n secret-volume-lab exec deployment/partner-service -c app -- cat /etc/partner-secrets/app.partner.credential-version
```

`test -r` checks read permission and `test -s` checks that the file is non-empty; success is indicated by exit code 0 without printing token contents. The version identifier read in the final step is expected to be `v1`.

`ls -lnL` lets you inspect the UID/GID and permissions of the target file when the mount uses symbolic links. Do not alter the symlink structure managed by kubelet. If a minimal image lacks `ls`, `test`, or `cat`, a command-not-found error is not a Secret error; use authorized diagnostic tools or verify through the application.

Open a separate terminal:

```shell
kubectl -n secret-volume-lab port-forward deployment/partner-service 8080:8080
```

From another terminal, call:

```shell
curl http://localhost:8080/lab/credential-version
```

Expected output:

```json
{"boundVersion":"v1"}
```

This evidence confirms the mapping flow of the version identifier from the Secret to the bean. It is not a test of a successful partner call, and it does not require outputting the token to the terminal.

## 7. Updating the Secret: A New File Does Not Mean a New Bean

Kubernetes updates Secret volumes with eventual consistency. There is no guarantee that every Pod sees the change the instant `kubectl apply` returns. In particular, mounting a Secret via `subPath` does not receive automatic updates the way regular directory mounts do. [Kubernetes: updating Secret volumes](https://kubernetes.io/docs/concepts/configuration/secret/#using-secrets-as-files-from-a-pod).

### Observing the Two Update Layers

Change the two values in the lab `partner-secret.yaml`:

```yaml
stringData:
  api-token: "DEMO_ONLY_TOKEN_V2"
  credential-version: "v2"
```

This replaces the `stringData` section of the full manifest in section 3, not a standalone manifest. Keep the same Secret name and namespace, then reapply:

```shell
kubectl apply -f partner-secret.yaml
kubectl -n secret-volume-lab exec deployment/partner-service -c app -- cat /etc/partner-secrets/app.partner.credential-version
```

Re-read the version identifier until you see `v2`; do not conclude failure from a single read that still shows `v1`. Then call the running Pod's endpoint again.

With this exact application sample and no additional refresh mechanism:

| Observation Point | After the File Has Received the Update |
| --- | --- |
| File `app.partner.credential-version` | `v2` |
| Endpoint returning value from the bound record | Still `v1` |
| Client storing token in memory since initialization | May still use the old token |

The configuration record in the sample is created at application startup. Modifying the file does not automatically recreate the record or clients depending on that record.

For this example, use a rollout so the application reloads configuration:

```shell
kubectl -n secret-volume-lab rollout restart deployment/partner-service
kubectl -n secret-volume-lab rollout status deployment/partner-service --timeout=180s
```

When the old Pod is replaced, the port-forward session may terminate. Reopen port-forward and call the endpoint to verify `boundVersion` has become `v2`.

### If Changes Are Needed Without a Rollout

Spring Cloud Kubernetes Configuration Watcher can help trigger refreshes in an appropriate design. You must configure Secret watching, watcher RBAC, the event delivery route, and enough delay for the volume to receive data. Refreshability of beans/clients must also be verified separately; you cannot just add `@RefreshScope` and consider the entire credential-swap flow complete. [Configuration Watcher](https://docs.spring.io/spring-cloud-kubernetes/reference/spring-cloud-kubernetes-configuration-watcher.html).

In real deployments, plan an overlap window when both old and new credentials remain valid, if the partner supports it. Confirm instances are already using the new credential before revoking the old one. `maxUnavailable: 0` helps keep Pods available during rollout, but does not by itself create a token validity overlap window.

## 8. Reading the File Directly When a Library Needs a Path or Bytes

Not every value should become a Spring property. A TLS library may accept a certificate or private key path; another client may need the raw credential bytes.

Example reading the token file directly:

```java
package com.example.partner;

import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

public final class PartnerTokenFileReader {

    private static final Path TOKEN_PATH =
            Path.of("/etc/partner-secrets/app.partner.token");

    private PartnerTokenFileReader() {
    }

    public static String readToken() throws IOException {
        return Files.readString(TOKEN_PATH, StandardCharsets.UTF_8);
    }
}
```

This snippet preserves text content verbatim. For binary data, use `Files.readAllBytes`. Do not automatically `trim()` every Secret: whitespace or newlines may be part of the data, depending on the credential type and the issuer's contract.

Each call to the method reopens the path. If it is only called when constructing a client and the client keeps the token in memory, the application still retains that credential until a replacement action occurs. Reading the file directly does not automatically solve caching, client lifecycle, or connection pools.

When a credential consists of multiple parts that must match, design consistent reading and switching of the value set, avoiding updating individual fields independently while the client is using them. This is the application's responsibility, independent of Kubernetes having delivered the new files into the container.

## 9. Diagnosing by Where the Data Flow Breaks

| Symptom | What to Check | How to Resolve |
| --- | --- | --- |
| Pod stuck in `ContainerCreating` with `FailedMount` event | Secret, namespace, and keys in `items` | Verify exact names; create all required resources |
| Container has directory but is missing expected file | `items[].path`, `mountPath`, volume name | Use the mapping table in section 3 to cross-check |
| Java throws `AccessDeniedException` | UID/GID, mode, and parent directory permissions | Check as the exact user running the app; adjust security context accordingly |
| Boot reports configuration location not found | `spring.config.import` and actual mount | Check absolute path, directory, and trailing `/` in import |
| Binding reports missing `app.partner.token` | Mapped filename, content, and prefix | Cross-check `app.partner.token` against `@ConfigurationProperties` |
| File changed, bean still old | Bean/client lifecycle | Rollout or implement a verified refresh mechanism |
| Mount does not update as expected | `subPath`, immutable Secret, propagation delay | Check mount type and replacement strategy; do not expect in-place updates for immutable Secrets |
| File is right but application uses a different value | Higher-precedence configuration source | Check environment variables, JVM properties, and overlapping imports |

Common commands:

```shell
kubectl -n secret-volume-lab describe pod <pod-name>
kubectl -n secret-volume-lab get events --sort-by=.lastTimestamp
kubectl -n secret-volume-lab logs <pod-name> -c app
```

Replace `<pod-name>` with the actual Pod name. When viewing error logs, avoid enabling debug modes that could print full configuration or authorization headers. Also do not use `kubectl get secret ... -o yaml` as a default step to prove a mount works, as that outputs Secret data in decodable form.

## 10. Protection Limits and Choosing the Features You Need

Volumes help distribute credentials without packaging them inside images. However, a process with file read permissions still reads the real value. Base64 in the Secret object is not security encryption; access permissions, encryption-at-rest policies, and data output paths must still be protected. [Kubernetes Secrets good practices](https://kubernetes.io/docs/concepts/security/secrets-good-practices/).

In the example, only the `app` container declares the mount. When adding a sidecar, share the volume only if the sidecar genuinely needs the credential. Do not copy Secrets to log directories, shared working directories, or image layers for convenience.

Choosing a mechanism based on need:

| Need | Approach to Apply |
| --- | --- |
| Load credentials as properties at startup | Secret volume and Spring Boot `configtree` |
| Library requires key/certificate file path | Secret volume and pass the path to the library |
| Credentials change infrequently, Pod replacement acceptable | Volume and controlled rollout |
| Need changes inside a running process | Design refresh/reload, client lifecycle, and rotation verification |
| Need to query Secrets via Kubernetes API | Evaluate the appropriate Spring Cloud Kubernetes feature and corresponding RBAC |

A complete deployment configuration needs evidence for all three things: the container can read the right files; Spring/the client consumes the right data; and the credential-change procedure moves all instances to the new value. Simply checking that the Pod is `Running` does not prove those three things.
