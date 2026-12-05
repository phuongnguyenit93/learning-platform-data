# Loading ConfigMaps, Secrets, and Profile-Specific Configuration

## Hands-On Objectives

In the **Comprehensive Hands-On Project** chapter of the **SPRING_CLOUD_KUBERNETES** module, you will create the `warehouse-api` application, load configuration from ConfigMaps and Secrets via the Kubernetes API, and run the same image with `dev` and `prod` profiles. Results are verified using effective configuration values, Pod status, and non-sensitive version markers.

After this lesson, you will be able to:

- Separate business configuration from credentials.
- Declare the proper import source, resource names, and namespace.
- Use ServiceAccount, Role, and RoleBinding for reading configuration.
- Combine base configuration with profile-specific overrides.
- Explain why modifying a resource does not immediately change values in a running process.
- Determine when startup-only loading is sufficient and when Configuration Watcher or other features are needed.

This exercise uses mock credentials. `prod` in this lesson is a simulated profile name inside the lab namespace, not a real production environment. The code snippets and commands are material for you to practice; they have not been run against your cluster.

## 1. Preparation and Lab Architecture

### 1.1. Tools and Version Pins

You need Java 17 or higher, Maven, a container build tool, `kubectl`, a cluster capable of running your image, and permissions to create resources in the lab namespace.

The sample project uses Spring Boot **3.5.16**, Spring Cloud BOM **2025.0.3**, and the Fabric8 Config starter. This BOM manages Spring Cloud Kubernetes **3.3.3**. This is a fixed version set so configurations remain consistent throughout the lesson; when integrating into an existing project, keep that project's compatible Boot/Cloud matrix. [BOM 2025.0.3](https://github.com/spring-cloud/spring-cloud-release/blob/v2025.0.3/spring-cloud-dependencies/pom.xml), [Spring Boot 3.5.16](https://github.com/spring-projects/spring-boot/releases/tag/v3.5.16)

This lesson chooses **Config Data import** without simultaneously adding `spring-cloud-starter-bootstrap`. Spring Cloud Kubernetes requires selecting one of these two loading mechanisms. [Kubernetes PropertySource implementations](https://docs.spring.io/spring-cloud-kubernetes/reference/3.3/property-source-config.html)

### 1.2. Configuration Flow

```mermaid
flowchart TD
    A[Deployment selects dev or prod profile] --> B[Application starts]
    C[ServiceAccount and RBAC] --> D[Kubernetes API]
    B --> D
    D --> E[Base ConfigMap and profile-specific ConfigMap]
    D --> F[Base Secret and profile-specific Secret]
    E --> G[Spring Environment]
    F --> G
    G --> H[ConfigurationProperties and validation]
    H --> I[Lab endpoint returns only selected data]
```

DiscoveryClient, Spring Cloud LoadBalancer, and Configuration Watcher are not needed to complete this startup configuration loading flow. We will disable discovery and reload in the sample configuration so that enabled features match the granted API permissions.

### 1.3. Resource Conventions

| Component | Name or Value |
| --- | --- |
| Namespace | `config-lab` |
| Spring application | `warehouse-api` |
| Deployment and Service | `warehouse-api` |
| ServiceAccount | `warehouse-api` |
| Base ConfigMap | `warehouse-api` |
| Profile-specific ConfigMaps | `warehouse-api-dev`, `warehouse-api-prod` |
| Base Secret | `warehouse-api` |
| Profile-specific Secrets | `warehouse-api-dev`, `warehouse-api-prod` |
| Application port | `8080` |

A ConfigMap and a Secret can share the same name because they are different resource types. A Spring profile is a configuration selection condition, not a Kubernetes authorization layer. In this lab, the ServiceAccount has read permissions for resources in the same namespace, including Secrets for both profiles.

## 2. Creating the Spring Boot Application

Paths in this section are relative paths inside **the lab project you create**:

```text
warehouse-api/
  pom.xml
  Dockerfile
  src/main/java/example/warehouse/WarehouseApplication.java
  src/main/java/example/warehouse/DemoProperties.java
  src/main/java/example/warehouse/PartnerCredentials.java
  src/main/java/example/warehouse/LabConfigController.java
  src/main/resources/application.yaml
  k8s/00-namespace-rbac.yaml
  k8s/10-configmaps.yaml
  k8s/20-secrets.yaml
  k8s/30-app.yaml
```

### 2.1. Dependencies

Contents of `pom.xml`:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0 https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <parent>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-parent</artifactId>
        <version>3.5.16</version>
        <relativePath/>
    </parent>

    <groupId>example</groupId>
    <artifactId>warehouse-api</artifactId>
    <version>0.0.1-SNAPSHOT</version>

    <properties>
        <java.version>17</java.version>
        <spring-cloud.version>2025.0.3</spring-cloud.version>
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
            <artifactId>spring-boot-starter-web</artifactId>
        </dependency>
        <dependency>
            <groupId>org.springframework.boot</groupId>
            <artifactId>spring-boot-starter-actuator</artifactId>
        </dependency>
        <dependency>
            <groupId>org.springframework.boot</groupId>
            <artifactId>spring-boot-starter-validation</artifactId>
        </dependency>
        <dependency>
            <groupId>org.springframework.cloud</groupId>
            <artifactId>spring-cloud-starter-kubernetes-fabric8-config</artifactId>
        </dependency>
    </dependencies>

    <build>
        <plugins>
            <plugin>
                <groupId>org.springframework.boot</groupId>
                <artifactId>spring-boot-maven-plugin</artifactId>
            </plugin>
        </plugins>
    </build>
</project>
```

Choose only one Kubernetes client family for the lab. The `...-fabric8-config` starter provides the configuration integration; you do not need discovery or loadbalancer starters to read ConfigMaps.

### 2.2. Import Configuration and Target Sources

Contents of `src/main/resources/application.yaml`:

```yaml
server:
  port: 8080

spring:
  application:
    name: warehouse-api
  config:
    import: "kubernetes:"
  cloud:
    kubernetes:
      discovery:
        enabled: false
      config:
        enabled: true
        enable-api: true
        name: warehouse-api
        namespace: "${POD_NAMESPACE:config-lab}"
        include-profile-specific-sources: true
        fail-fast: true
      secrets:
        enabled: true
        enable-api: true
        name: warehouse-api
        namespace: "${POD_NAMESPACE:config-lab}"
        include-profile-specific-sources: true
        fail-fast: true
      reload:
        enabled: false
      sanitize:
        secrets: true

management:
  endpoints:
    web:
      exposure:
        include: health
  endpoint:
    health:
      probes:
        enabled: true
  health:
    kubernetes:
      enabled: false
  info:
    kubernetes:
      enabled: false

demo:
  banner: "Default message inside JAR"
  batch-size: 10
  audit-enabled: false
  config-version: jar-v1
  region: local
```

The name, namespace, and access permissions must be known **before** reading external sources. Here, the name lives in the JAR; the namespace comes from the Pod's Downward API environment variable, with a fallback value dedicated to the lab. Do not put all source-location metadata inside the very external source the application does not yet know how to locate.

`secrets.enabled` and `secrets.enable-api` play different roles. Enabling Secret integration does not automatically allow reading through the API; the lab declares both explicitly. [Secrets PropertySource](https://docs.spring.io/spring-cloud-kubernetes/reference/3.3/property-source-config/secrets-propertysource.html)

Both config and secrets branches enable profile-specific sources. With profile `dev`, the sources to observe are the base name plus the `-dev` suffixed resource. The corresponding Secret properties are declared in [SecretsConfigProperties v3.3.3](https://github.com/spring-cloud/spring-cloud-kubernetes/blob/v3.3.3/spring-cloud-kubernetes-commons/src/main/java/org/springframework/cloud/kubernetes/commons/config/SecretsConfigProperties.java).

`management.health.kubernetes.enabled=false` disables the health contributor dedicated to exposing Kubernetes metadata in this lab; Spring Boot's readiness and liveness probes remain enabled. We do not need to grant Pod read permissions just for that contributor. [Pod Health Indicator](https://docs.spring.io/spring-cloud-kubernetes/reference/pod-health-indicator.html)

### 2.3. Registering Configuration Classes

`WarehouseApplication.java`:

```java
package example.warehouse;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.boot.context.properties.EnableConfigurationProperties;

@SpringBootApplication
@EnableConfigurationProperties({
        DemoProperties.class,
        PartnerCredentials.class
})
public class WarehouseApplication {

    public static void main(String[] args) {
        SpringApplication.run(WarehouseApplication.class, args);
    }
}
```

`DemoProperties.java` holds only non-sensitive configuration:

```java
package example.warehouse;

import jakarta.validation.constraints.Max;
import jakarta.validation.constraints.Min;
import jakarta.validation.constraints.NotBlank;

import org.springframework.boot.context.properties.ConfigurationProperties;
import org.springframework.validation.annotation.Validated;

@Validated
@ConfigurationProperties(prefix = "demo")
public record DemoProperties(
        @NotBlank String banner,
        @Min(1) @Max(500) int batchSize,
        boolean auditEnabled,
        @NotBlank String configVersion,
        @NotBlank String region) {
}
```

`PartnerCredentials.java` holds credentials. The class does not generate a `toString()` method that prints its fields:

```java
package example.warehouse;

import jakarta.validation.constraints.NotBlank;

import org.springframework.boot.context.properties.ConfigurationProperties;
import org.springframework.validation.annotation.Validated;

@Validated
@ConfigurationProperties(prefix = "demo.partner")
public class PartnerCredentials {

    @NotBlank
    private String username;

    @NotBlank
    private String token;

    @NotBlank
    private String credentialSet;

    public String getUsername() {
        return username;
    }

    public void setUsername(String username) {
        this.username = username;
    }

    public String getToken() {
        return token;
    }

    public void setToken(String token) {
        this.token = token;
    }

    public String getCredentialSet() {
        return credentialSet;
    }

    public void setCredentialSet(String credentialSet) {
        this.credentialSet = credentialSet;
    }

    public boolean isConfigured() {
        return username != null && !username.isBlank()
                && token != null && !token.isBlank();
    }
}
```

There is no default username or token in the JAR. Validation catches missing or blank required fields; it does not prove that the token is accepted by an external service.

### 2.4. Verification Endpoint Without Returning Credentials

`LabConfigController.java`:

```java
package example.warehouse;

import java.util.Arrays;
import java.util.List;

import org.springframework.core.env.Environment;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
public class LabConfigController {

    private final DemoProperties demo;
    private final PartnerCredentials partner;
    private final Environment environment;

    public LabConfigController(
            DemoProperties demo,
            PartnerCredentials partner,
            Environment environment) {
        this.demo = demo;
        this.partner = partner;
        this.environment = environment;
    }

    @GetMapping("/lab/config")
    public ConfigView configuration() {
        return new ConfigView(
                System.getenv().getOrDefault("HOSTNAME", "local"),
                environment.getProperty("POD_NAMESPACE", "unknown"),
                environment.getProperty("spring.application.name", "unknown"),
                Arrays.asList(environment.getActiveProfiles()),
                demo.banner(),
                demo.batchSize(),
                demo.auditEnabled(),
                demo.configVersion(),
                demo.region(),
                partner.getCredentialSet(),
                partner.isConfigured());
    }

    public record ConfigView(
            String pod,
            String namespace,
            String application,
            List<String> profiles,
            String banner,
            int batchSize,
            boolean auditEnabled,
            String configVersion,
            String region,
            String credentialSet,
            boolean credentialsConfigured) {
    }
}
```

`credentialSet` is a version marker intentionally designed to be non-sensitive, such as `dev-v1`. The endpoint does not return username, token, token length, or a hash of the token. Only include explicitly selected fields in the DTO; never return the `PartnerCredentials` object directly.

## 3. Creating Namespace and Configuration Read Permissions

Save the following as `k8s/00-namespace-rbac.yaml` in the lab project:

```yaml
apiVersion: v1
kind: Namespace
metadata:
  name: config-lab
---
apiVersion: v1
kind: ServiceAccount
metadata:
  name: warehouse-api
  namespace: config-lab
---
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: warehouse-config-reader
  namespace: config-lab
rules:
  - apiGroups: [""]
    resources: ["configmaps", "secrets"]
    verbs: ["get", "list"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: warehouse-config-reader
  namespace: config-lab
subjects:
  - kind: ServiceAccount
    name: warehouse-api
    namespace: config-lab
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: Role
  name: warehouse-config-reader
```

Because the lab only loads at startup, it does not grant `watch`, does not grant write permissions, and does not use a ClusterRole. The `list` permission on Secrets allows reading Secret data within the namespace; configuring a single source name does not by itself narrow that RBAC permission.

Role of each component:

| Component | Responsibility |
| --- | --- |
| ServiceAccount | Identifies the application when calling the API |
| Role | Allows reading configuration resource types in `config-lab` |
| RoleBinding | Binds the Role to the right ServiceAccount |
| Deployment | Specifies that Pods run with this ServiceAccount |

Subsequent hands-on commands use PowerShell at the lab project root:

```powershell
kubectl config current-context
kubectl apply -f k8s/00-namespace-rbac.yaml
kubectl auth can-i get configmaps -n config-lab --as=system:serviceaccount:config-lab:warehouse-api
kubectl auth can-i list configmaps -n config-lab --as=system:serviceaccount:config-lab:warehouse-api
kubectl auth can-i get secrets -n config-lab --as=system:serviceaccount:config-lab:warehouse-api
kubectl auth can-i list secrets -n config-lab --as=system:serviceaccount:config-lab:warehouse-api
```

Expect all four permission checks to return `yes`. `--as` checks require impersonation permissions for the investigator. If the current account is not allowed to impersonate, ask an administrator to check instead; do not mistake that error for the Pod's permissions.

## 4. Creating Base ConfigMap and Profile Overrides

Save to `k8s/10-configmaps.yaml`:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: warehouse-api
  namespace: config-lab
data:
  demo.banner: "Warehouse using base configuration"
  demo.batch-size: "20"
  demo.audit-enabled: "false"
  demo.config-version: "base-v1"
  demo.region: "ap-southeast-1"
---
apiVersion: v1
kind: ConfigMap
metadata:
  name: warehouse-api-dev
  namespace: config-lab
data:
  demo.banner: "Test warehouse"
  demo.batch-size: "8"
  demo.audit-enabled: "true"
  demo.config-version: "dev-v1"
---
apiVersion: v1
kind: ConfigMap
metadata:
  name: warehouse-api-prod
  namespace: config-lab
data:
  demo.banner: "Production simulation warehouse"
  demo.batch-size: "100"
  demo.audit-enabled: "true"
  demo.config-version: "prod-v1"
```

All values in `ConfigMap.data` are strings; Spring's binder converts them to `int` or `boolean` in `DemoProperties`. Therefore, quote `"20"` and `"true"` in the manifest rather than expecting Kubernetes to accept arbitrary YAML scalar types.

In the 3.3 branch, profile-specific sources can supplement and override the base source. With `dev`, fields in `warehouse-api-dev` replace the corresponding values from `warehouse-api`; `demo.region` is still inherited because the dev source does not define that key. [ConfigMap PropertySource](https://docs.spring.io/spring-cloud-kubernetes/reference/3.3/property-source-config/configmap-propertysource.html)

You do not need to attach Configuration Watcher labels to load these sources by name at startup. Labels used by Watcher to select sources are a separate feature.

### 4.1. Do Not Confuse Resource Names with Embedded File Names

This lab uses flat configuration keys to make overrides clearly visible. If embedded YAML is used, `data` can contain a file key such as `application.yaml`, with the configuration document underneath.

Example **alternative representation of the base source**—do not create a second base source alongside the first:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: warehouse-api
  namespace: config-lab
data:
  application.yaml: |
    demo:
      banner: "Warehouse using base configuration"
      batch-size: 20
      audit-enabled: false
      config-version: base-v1
      region: ap-southeast-1
```

`metadata.name: warehouse-api-dev` selects a Kubernetes resource by profile; `application-dev.yaml` inside `data` is a file-content key. These are two related ways of organizing data, not the same name. When starting out, keep a consistent convention such as this lab's separate resources.

Do not keep a flat key `demo.banner` while simultaneously adding the same property in embedded YAML and guessing by display order. The loader processes data formats in a defined order; duplicate keys make the effective source harder to identify.

## 5. Creating Secrets with Mock Data

Save to `k8s/20-secrets.yaml`:

```yaml
apiVersion: v1
kind: Secret
metadata:
  name: warehouse-api
  namespace: config-lab
type: Opaque
stringData:
  demo.partner.username: "workshop-user"
  demo.partner.token: "fake-base-token-for-workshop"
  demo.partner.credential-set: "base-v1"
---
apiVersion: v1
kind: Secret
metadata:
  name: warehouse-api-dev
  namespace: config-lab
type: Opaque
stringData:
  demo.partner.token: "fake-dev-token-for-workshop"
  demo.partner.credential-set: "dev-v1"
---
apiVersion: v1
kind: Secret
metadata:
  name: warehouse-api-prod
  namespace: config-lab
type: Opaque
stringData:
  demo.partner.token: "fake-prod-token-for-workshop"
  demo.partner.credential-set: "prod-v1"
```

`stringData` allows writing plain strings in manifests; the API converts them to Secret data. `data` normally displays Base64-encoded values, but Base64 is not a security encryption mechanism. All sample values here are mock data. [Kubernetes Secrets](https://kubernetes.io/docs/concepts/configuration/secret/)

In the dev profile, username is inherited from the base Secret, while token and marker come from the profile-specific Secret. Do not place the same `demo.partner.*` keys in ConfigMaps.

When a key exists in both a ConfigMap and a Secret, the 3.3 documentation specifies that the ConfigMap value takes higher priority. Do not assume Secrets always win just because they hold sensitive data. The lab intentionally uses distinct key groups to avoid that conflict. [Order of ConfigMaps and Secrets](https://docs.spring.io/spring-cloud-kubernetes/reference/3.3/property-source-config/order_of_configMaps_and_secrets.html)

Apply and verify that the sources exist:

```powershell
kubectl apply -f k8s/10-configmaps.yaml
kubectl apply -f k8s/20-secrets.yaml
kubectl -n config-lab get configmaps
kubectl -n config-lab get secrets
```

The Secret list shows names and key counts without decoding values. When testing the application flow, rely on `credentialSet` and validation results instead of printing tokens.

## 6. Building the Image and Deploying the Application

### 6.1. Packaging One Image for Both Profiles

Contents of `Dockerfile`:

```dockerfile
FROM eclipse-temurin:17-jre
WORKDIR /opt/app
COPY target/warehouse-api-0.0.1-SNAPSHOT.jar app.jar
USER 10001:10001
EXPOSE 8080
ENTRYPOINT ["java", "-jar", "/opt/app/app.jar"]
```

In the lab project directory:

```powershell
mvn package
$LabImage = 'registry.example.com/training/warehouse-api:config-lab-v1'
docker build -t $LabImage .
docker push $LabImage
```

Replace `registry.example.com/training` with a registry readable by your cluster. If using a local cluster with direct image loading, load the image using the tool configured for that cluster. Use the exact corresponding image name in the manifest; the example registry name is not a pre-hosted application address.

Profiles are selected at deployment time, so do not build separate dev and prod images just to change configuration values.

### 6.2. Deployment and Service

Save to `k8s/30-app.yaml`, replacing the image with the one you built:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: warehouse-api
  namespace: config-lab
spec:
  replicas: 2
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 0
  selector:
    matchLabels:
      app: warehouse-api
  template:
    metadata:
      labels:
        app: warehouse-api
    spec:
      serviceAccountName: warehouse-api
      automountServiceAccountToken: true
      containers:
        - name: app
          image: registry.example.com/training/warehouse-api:config-lab-v1
          imagePullPolicy: IfNotPresent
          ports:
            - name: http
              containerPort: 8080
          env:
            - name: POD_NAMESPACE
              valueFrom:
                fieldRef:
                  fieldPath: metadata.namespace
            - name: SPRING_PROFILES_ACTIVE
              value: dev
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
---
apiVersion: v1
kind: Service
metadata:
  name: warehouse-api
  namespace: config-lab
spec:
  selector:
    app: warehouse-api
  ports:
    - name: http
      port: 8080
      targetPort: http
  type: ClusterIP
```

The Pod needs the ServiceAccount token because the application calls the Kubernetes API. There is no `envFrom` or config volume in this Deployment: ConfigMaps and Secrets are injected into the Spring Environment via the declared starter and import.

Activate the profile via `SPRING_PROFILES_ACTIVE` so this information is available before profile-specific source selection runs. Do not put `spring.profiles.active=prod` inside a source that itself waits for the prod profile to be chosen. Spring Boot also enforces restrictions on declaring active profiles inside profile-specific configuration documents. [Spring Boot Profiles](https://docs.spring.io/spring-boot/3.5/reference/features/profiles.html)

Deploy:

```powershell
kubectl apply -f k8s/30-app.yaml
kubectl -n config-lab rollout status deployment/warehouse-api --timeout=180s
kubectl -n config-lab get pods -l app=warehouse-api -o wide
kubectl -n config-lab logs deployment/warehouse-api --since=10m --timestamps=true
```

Expect the rollout to complete and two Pods to be Ready. If the rollout does not complete, inspect the new Pod's logs before concluding the configuration has taken effect.

## 7. Verifying the dev Profile

### 7.1. Reading the Effective Configuration

Open a terminal to forward the port:

```powershell
kubectl -n config-lab port-forward service/warehouse-api 18080:8080
```

In another PowerShell terminal:

```powershell
$Dev = Invoke-RestMethod -Uri 'http://localhost:18080/lab/config'
$Dev | ConvertTo-Json -Depth 4
```

Example output, where Pod name and profile order may vary:

```json
{
  "pod": "warehouse-api-7c8d9f-example",
  "namespace": "config-lab",
  "application": "warehouse-api",
  "profiles": ["dev", "kubernetes"],
  "banner": "Test warehouse",
  "batchSize": 8,
  "auditEnabled": true,
  "configVersion": "dev-v1",
  "region": "ap-southeast-1",
  "credentialSet": "dev-v1",
  "credentialsConfigured": true
}
```

Spring Cloud Kubernetes may also activate the `kubernetes` platform profile. Therefore, check that the list **contains** `dev` and **does not contain** `prod`, rather than requiring a single-element array or a fixed order.

A PowerShell check:

```powershell
if ($Dev.profiles -notcontains 'dev' -or
    $Dev.profiles -contains 'prod' -or
    $Dev.configVersion -ne 'dev-v1' -or
    $Dev.credentialSet -ne 'dev-v1' -or
    $Dev.batchSize -ne 8 -or
    $Dev.region -ne 'ap-southeast-1' -or
    $Dev.credentialsConfigured -ne $true) {
    throw 'Dev configuration does not yet meet lab expectations.'
}
```

The output reflects three layers:

| Value | Expected Source |
| --- | --- |
| `banner`, `batchSize`, `configVersion` | ConfigMap `warehouse-api-dev` |
| `region` | Base ConfigMap `warehouse-api` |
| `credentialSet` | Secret `warehouse-api-dev` |
| Credentials completeness status | Binding and validation of `PartnerCredentials` |

The marker confirms that the versioned field was loaded, not that the token authenticates against a partner service. When integrating a real service, also test functional usage of the credentials as required by that service.

### 7.2. Verifying Both Replicas

Port-forwarding to a Service selects one Pod when established; calling multiple times through that tunnel does not prove both replicas are configured properly.

List the Pods, then forward to each Pod one at a time:

```powershell
kubectl -n config-lab get pods -l app=warehouse-api -o wide
$LabPod = 'REPLACE_WITH_ACTUAL_POD_NAME'
kubectl -n config-lab port-forward pod/$LabPod 18081:8080
```

In another terminal:

```powershell
Invoke-RestMethod -Uri 'http://localhost:18081/lab/config'
```

Stop port-forward and repeat with the second Pod. Expect a different Pod name with the exact same set of dev configuration values.

After each rollout in the following sections, close the old port-forward and reopen it against a currently running Pod. A tunnel attached to an old Pod does not serve as evidence for a new Pod.

## 8. Switching to the prod Profile While Keeping the Same Image

```powershell
kubectl -n config-lab set env deployment/warehouse-api SPRING_PROFILES_ACTIVE=prod
kubectl -n config-lab rollout status deployment/warehouse-api --timeout=180s
kubectl -n config-lab get deployment warehouse-api -o 'jsonpath={.spec.template.spec.containers[0].image}'
```

Changing an environment variable in the Pod template triggers a new rollout; there is no need to rebuild the image. Reopen port-forward as in the previous section, then run:

```powershell
$Prod = Invoke-RestMethod -Uri 'http://localhost:18080/lab/config'

if ($Prod.profiles -notcontains 'prod' -or
    $Prod.profiles -contains 'dev' -or
    $Prod.configVersion -ne 'prod-v1' -or
    $Prod.credentialSet -ne 'prod-v1' -or
    $Prod.batchSize -ne 100 -or
    $Prod.credentialsConfigured -ne $true) {
    throw 'Simulated prod configuration does not yet meet expectations.'
}
```

Initial expectations table:

| Item | Neither dev nor prod | dev Profile | prod Profile |
| --- | --- | --- | --- |
| Additional ConfigMap | No dev/prod source | `warehouse-api-dev` | `warehouse-api-prod` |
| `batchSize` | 20 | 8 | 100 |
| `auditEnabled` | false | true | true |
| `configVersion` | base-v1 | dev-v1 | prod-v1 |
| `credentialSet` | base-v1 | dev-v1 | prod-v1 |
| `region` | ap-southeast-1 | ap-southeast-1 | ap-southeast-1 |

If you want to verify the base column, remove only the active profile environment variable:

```powershell
kubectl -n config-lab set env deployment/warehouse-api SPRING_PROFILES_ACTIVE-
kubectl -n config-lab rollout status deployment/warehouse-api --timeout=180s
```

The application may still have platform profiles active. What to verify is that neither dev nor prod is present and markers revert to `base-v1`.

Before proceeding to the next section, switch back to dev and wait for rollout:

```powershell
kubectl -n config-lab set env deployment/warehouse-api SPRING_PROFILES_ACTIVE=dev
kubectl -n config-lab rollout status deployment/warehouse-api --timeout=180s
```

`set env` commands modify the live Deployment, not the lab manifest file. When persisting deployment state long-term, update the corresponding value in the source manifest. Re-applying the original manifest will return the profile to `dev`.

## 9. Experimenting with Precedence Using a Non-Sensitive Key

In this lesson's Config Data flow, environment variables can override configuration from files/imports. We test with the banner so we do not touch credentials. [Spring Boot Externalized Configuration](https://docs.spring.io/spring-boot/3.5/reference/features/external-config.html)

Ensure the application is on the dev profile, then run:

```powershell
kubectl -n config-lab set env deployment/warehouse-api DEMO_BANNER=BannerFromEnvironment
kubectl -n config-lab rollout status deployment/warehouse-api --timeout=180s
```

After reopening port-forward, read:

```powershell
$Override = Invoke-RestMethod -Uri 'http://localhost:18080/lab/config'
$Override | Select-Object banner, batchSize, configVersion, credentialSet
```

Expected output:

```text
banner        : BannerFromEnvironment
batchSize     : 8
configVersion : dev-v1
credentialSet : dev-v1
```

Only one key was overridden; the entire ConfigMap was not ignored. Looking solely at banner could lead you to mistakenly conclude that the application is not reading the ConfigMap.

Remove the override to restore lab state:

```powershell
kubectl -n config-lab set env deployment/warehouse-api DEMO_BANNER-
kubectl -n config-lab rollout status deployment/warehouse-api --timeout=180s
```

Summary of observed precedence relationships:

| Scope | Relationship in This Lesson |
| --- | --- |
| Same source family | Profile-specific source supplements/overrides base source |
| Between ConfigMap and Secret with the same key | ConfigMap takes precedence per SCK 3.3 |
| Config Data flow and env vars | Env values can override imported data |
| Validation | Checks final result after sources are combined |

Do not infer precedence order from the listing order in `kubectl get`. Also do not enable both dev and prod simultaneously to simulate two environments; sources from multiple profiles can participate together and create a hard-to-explain configuration set.

If you need to combine multiple profiles for independent concerns, such as `dev` and `metrics`, identify which keys belong to each profile and verify the final set of values. This lab keeps one environment profile active at a time.

## 10. Modifying ConfigMaps or Secrets and Observing When Changes Take Effect

### 10.1. ConfigMap Changes Without Pod Replacement

While in dev, edit **only the `warehouse-api-dev` resource** in `k8s/10-configmaps.yaml`:

```yaml
data:
  demo.banner: "Updated test warehouse"
  demo.batch-size: "12"
  demo.audit-enabled: "true"
  demo.config-version: "dev-v2"
```

The snippet above is the replacement `data` block for the dev ConfigMap; keep metadata and the other two resources in the file unchanged.

Apply:

```powershell
kubectl apply -f k8s/10-configmaps.yaml
```

Query `/lab/config` on a running Pod again. The lab does not enable reload mechanisms or deploy Watcher, so bound beans retain their startup values, such as `batchSize=8` and `configVersion=dev-v1`.

The API receiving new data does not mean Java objects have been rebound. `kubectl apply` on a ConfigMap also does not alter the Deployment's Pod template to trigger a rollout.

Have the application reload through startup:

```powershell
kubectl -n config-lab rollout restart deployment/warehouse-api
kubectl -n config-lab rollout status deployment/warehouse-api --timeout=180s
kubectl -n config-lab get pods -l app=warehouse-api
```

Reopen port-forward, then verify both replicas. Expect `batchSize=12` and `configVersion=dev-v2`, while `credentialSet` remains `dev-v1` since the Secret has not changed.

### 10.2. Secrets Have Their Own Update Lifecycle

In the `warehouse-api-dev` Secret resource of `k8s/20-secrets.yaml`, replace the corresponding section with:

```yaml
stringData:
  demo.partner.token: "fake-dev-token-v2-for-workshop"
  demo.partner.credential-set: "dev-v2"
```

This is still mock data. Apply the file, observe the marker before rollout, then restart:

```powershell
kubectl apply -f k8s/20-secrets.yaml
kubectl -n config-lab rollout restart deployment/warehouse-api
kubectl -n config-lab rollout status deployment/warehouse-api --timeout=180s
```

After reopening port-forward to a new Pod, expect `credentialSet=dev-v2` and `credentialsConfigured=true`. There is no need to decode or print the token to observe the configuration-loading lifecycle.

ConfigMap and Secret are distinct resources; updating both resources is not an atomic transaction. If they must move together, use versioning conventions and check compatibility before replacing workloads. The two markers in this lab help reveal a mixed dataset such as `configVersion=dev-v2`, `credentialSet=dev-v1` instead of vaguely calling it "config updated".

With real credential rotation, you also need to account for when the partner accepts or revokes credentials. This lesson's markers only confirm data was loaded, and do not substitute for that business verification.

### 10.3. When Is Configuration Watcher Needed?

If a system accepts loading configuration at Pod creation time, an apply-then-rollout workflow can satisfy requirements. If updates must take effect without replacing Pods, you must additionally design:

- A notification channel to the right instances.
- How to re-read new sources.
- Which bean types and components can be hot-reloaded.
- How to verify effectiveness across replicas.

Do not merely add a refresh endpoint and assume every object in this lesson will update automatically. The `DemoProperties` pattern here is designed for startup loading, not as a guarantee of refreshability for immutable beans.

DiscoveryClient and Spring Cloud LoadBalancer do not determine which ConfigMap/Secret sources this lab reads. Only add those features when the application actually needs them.

## 11. Diagnosing Errors by Stage

### 11.1. Kubernetes Rejects the Manifest

**Symptom:** `kubectl apply` fails before the application starts.

Check schema, namespace, and data types. For instance, `ConfigMap.data.demo.batch-size` must be a string, whereas `spec.replicas` on a Deployment is an integer. Distinguish manifest YAML errors from YAML errors inside embedded file strings.

If using embedded YAML, distinguish the two indentation levels: the outer ConfigMap structure and the application document inside the block scalar. Use UTF-8 for files containing Vietnamese text.

### 11.2. Application Does Not Load Kubernetes Sources

**Symptom:** banner and version remain `jar-v1`, or required Secret fields fail to bind.

Check in order:

1. Is the config starter included in the built artifact?
2. Is `spring.config.import: "kubernetes:"` present in the effective configuration?
3. Are legacy bootstrap and Config Data import being mixed?
4. Are `config.enabled`, `config.enable-api`, `secrets.enabled`, and `secrets.enable-api` set properly?
5. Does the namespace for both source families match the resources?
6. Were source names changed by `config.name`, `secrets.name`, or the `sources` list?

In this lab, both source names are explicitly set to `warehouse-api`. Changing only `spring.application.name` does not automatically update those two explicitly configured properties.

Do not switch to `optional:` or bake default credentials into the JAR just to get the Pod running. First determine why the required source was not loaded.

### 11.3. Forbidden When Calling the Kubernetes API

**Symptom:** logs record 403 errors related to `configmaps` or `secrets`.

```powershell
kubectl -n config-lab get deployment warehouse-api -o 'jsonpath={.spec.template.spec.serviceAccountName}'
kubectl -n config-lab get role warehouse-config-reader -o yaml
kubectl -n config-lab get rolebinding warehouse-config-reader -o yaml
kubectl -n config-lab get pods -l app=warehouse-api
```

Cross-check the actual ServiceAccount, the RoleBinding's namespace, `subjects[].namespace`, and the denied resource. If you need logs from a failing new Pod, choose the exact name:

```powershell
$LabPod = 'REPLACE_WITH_FAILING_NEW_POD_NAME'
kubectl -n config-lab logs $LabPod -c app --timestamps=true
kubectl -n config-lab logs $LabPod -c app --previous --timestamps=true
```

`--previous` only has data when the container had a prior run. API connection, CA, or token errors must also be distinguished from Forbidden; do not disable TLS verification instead of fixing the access path.

The lab enables fail-fast for source-loading failures. Do not treat fail-fast as proof that all desired profile-specific resources were selected; source selection and whether values meet requirements still need markers and output checks.

### 11.4. Wrong Profile or Profile-Specific Source Does Not Participate

**Symptom:** active profiles do not contain dev/prod as expected, or markers revert to base.

Check the env of the **Deployment/Pod actually serving**, the suffixed resource names, the namespace, and `include-profile-specific-sources` for both config and secrets.

Common mismatches:

| Mismatch | Consequence to Check |
| --- | --- |
| Misnaming as `warehouse-dev` | Does not match the base source `warehouse-api` |
| Selecting profile `production` while only creating `-prod` | Profile names do not match |
| ConfigMap in another namespace | Outside the configured lookup scope |
| Disabling profile sources only on secrets | ConfigMap and Secret may come from two different layers |
| Deployment updated but tunnel still attached to old Pod | Observed results do not represent the new Pod |

Existing resources and a running application do not prove dev or prod configuration was selected. Inherited values can mask a missing profile source.

### 11.5. Source Is Read but Binding or Validation Fails

**Symptom:** logs report failure converting `batch-size` to a number, or validation fails.

The lab requires `batch-size` between 1 and 500. The value `"many"` is a type conversion error; `"0"` converts to a number but fails the constraint. Distinguish both root causes to fix the right layer.

If enabling `use-name-as-prefix` or setting `explicit-prefix` in an extended multi-source setup, resulting key names may change. You must then adjust the binding prefix accordingly or remove prefixing per the intended contract.

Startup validation catches missing/blank values and certain out-of-range values. It does not know you intended `dev-v1` rather than `base-v1`; environment expectations still require explicit verification.

### 11.6. Rollout Fails While Service Still Returns HTTP 200

With `maxUnavailable: 0`, old Pods can keep serving while new Pods fail to start. Therefore HTTP 200 from the Service does not replace `rollout status`.

Read the Pod name in the DTO, compare against new Pods, and inspect logs for that exact revision. After restoring valid configuration sources, wait for rollout completion and reopen the tunnel to re-verify.

## 12. Comparing API, Volume, and Environment Variables

| Configuration Delivery Method | Who Reads Kubernetes Data? | Key Point to Understand |
| --- | --- | --- |
| SCK PropertySource via API as in lab | Application process via ServiceAccount | Must enable the right branch and RBAC; sources are bound at startup |
| Mount file then import file/config tree | Kubernetes populates volume; application reads file | No application API permissions needed solely to read volumes |
| `env` or `envFrom` | Kubernetes sets container environment | Running process values do not change automatically with the resource |

With a ConfigMap volume, files receive updates over time, whereas `subPath` mounts do not receive ConfigMap updates like normal volume mounts. Environment data from a ConfigMap requires a Pod restart to receive new values. [Kubernetes ConfigMaps](https://kubernetes.io/docs/concepts/configuration/configmap/#mounted-configmaps-are-updated-automatically)

If migrating the lab to volumes, update import settings, Pod volumes/mounts, and environment-based resource selection together. A Spring profile does not automatically change `secretName` or `configMap.name` in a Pod spec. If you stop reading configuration via the API, you can narrow permissions and disable the corresponding API branches.

Feature selection must align with deployment requirements. The API approach clearly illustrates Spring Cloud Kubernetes PropertySource and RBAC mechanics; volumes leverage Kubernetes's native file delivery. Both still require an explicit decision on when the application reloads data.

## 13. Hands-On Acceptance Checklist

Complete the lab with the following evidence:

| Verification Check | Expectation |
| --- | --- |
| Start dev | Two Pods Ready, configVersion and credentialSet match dev |
| Inherit base config | Region still comes from the base source |
| Switch to prod | Same image, values and markers change according to profile |
| Remove dev/prod | Values revert to base layer; empty profile array is not required |
| Override banner via env | Banner changes; other fields remain from their sources |
| Apply ConfigMap/Secret without changing Pods | Running beans do not pick up new values in this lab |
| Rollout after update | New Pods load the expected set of values |
| Data exposure | Never returns username/token or credential-holding object |
| Authorization | Only has read permissions for config in the lab namespace |
| Incident investigation | Able to pinpoint errors in manifest, API access, profile selection, binding, or rollout |

A result record can be concise like this:

```text
Application / namespace: warehouse-api / config-lab
Image: <actual tag or digest>
Version matrix: Boot 3.5.16 / Cloud 2025.0.3 / SCK 3.3.3
Sources: ConfigMap + Secret, read via API
ServiceAccount: warehouse-api
Profile under test: <dev or prod>
configVersion / credentialSet: <two non-sensitive markers>
Inherited region: <observed value>
Checked replicas: <Pod count>
Update mechanism: Pod startup via rollout
Result: <pass or fail with concrete evidence>
```

The application meets its goal when you can explain which source each observed value came from and why it is effective at that moment. This lays the foundation for subsequently choosing DiscoveryClient, LoadBalancer, or Configuration Watcher for genuine deployment needs.
