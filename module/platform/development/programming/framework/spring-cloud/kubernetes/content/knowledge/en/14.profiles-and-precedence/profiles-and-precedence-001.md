# Relationship Between Active Profiles and Kubernetes Configuration

In the **Profiles and Precedence** chapter of the **SPRING_CLOUD_KUBERNETES** module, this lesson explains how Spring active profiles participate in selecting configuration when an application runs on Kubernetes.

A Pod can live in the `production` namespace while the application still runs the `dev` profile. Conversely, an application running on a personal machine can enable the `prod` profile. Therefore, you must separately verify the deployment environment, the set of profiles that are actually active, and the source providing each configuration value.

After this lesson, you will be able to:

- Distinguish Spring profiles from Kubernetes namespaces, labels, and platform detection.
- Select profiles early via the Deployment so Spring loads the right configuration documents.
- Understand the difference between ConfigMaps mounted as files and ConfigMaps read by Spring Cloud Kubernetes via the API.
- Verify the active profiles and an effective property value without exposing Secrets.
- Recognize cases where the profile is right, yet the final value is overridden by another source.

## 1. Four Independent Concepts to Distinguish

| Concept | Example | Role |
| --- | --- | --- |
| Spring active profile | `dev`, `prod`, `metrics` | Selects configuration and profile-conditional beans |
| Spring-detected platform | `kubernetes` | Allows cloud-platform conditions to match |
| Kubernetes namespace | `profile-lab`, `payments-prod` | Defines resource scope and access control boundaries |
| Kubernetes label | `environment: prod` | Attaches metadata for selectors and deployment workflows |

Kubernetes does not automatically convert labels or namespace names into `spring.profiles.active`. If an organization wants the `payments-prod` namespace to correspond to the `prod` profile, the manifest or pipeline must explicitly express that convention.

Example:

```yaml
metadata:
  namespace: profile-lab
  labels:
    environment: lab
spec:
  containers:
    - name: app
      env:
        - name: SPRING_PROFILES_ACTIVE
          value: prod
```

This is an excerpt of a Pod spec: the application is instructed to activate `prod` even though the namespace and label carry lab names. In this lab exercise, `prod` only selects illustrative values and does not connect to a real production system.

Profiles are also not an access control mechanism. Enabling `prod` or `kubernetes` does not grant permission to read ConfigMaps, Secrets, Services, or EndpointSlices.

## 2. Where Do Profiles Participate in Startup?

```mermaid
flowchart TD
    D["Deployment: env and args"] --> P["Spring determines active profiles"]
    P --> L["Select configuration documents by profile"]
    K["ConfigMap or Secret"] --> R["Mount files or read via Kubernetes API"]
    R --> L
    L --> E["Merge sources into Environment"]
    E --> B["Bind properties and create beans"]
    B --> A["Application uses configuration"]
```

This diagram illustrates responsibilities; it does not claim that every configuration source is read in a single pass. The key takeaway is: sources must be loaded, profile conditions must match, and precedence rules must be applied before concluding which value the application uses.

### Selecting Profiles Outside the Image

In a Deployment, you typically set:

```yaml
env:
  - name: SPRING_PROFILES_ACTIVE
    value: "prod"
```

For an application packaged as an executable JAR, another option is:

```shell
java -jar profile-demo.jar --spring.profiles.active=prod
```

Multiple profiles can be enabled as a comma-separated list, such as `prod,metrics`. These are simultaneously active profiles, not a string naming a single environment.

`spring.profiles.active` follows configuration source precedence. If a value is set in an environment variable but the launch command passes `--spring.profiles.active=dev`, the command-line argument can replace that value according to Spring Boot's standard precedence order. [Spring Boot Profiles](https://docs.spring.io/spring-boot/3.5/reference/features/profiles.html).

Do not hardcode `prod` into the image and force building another image just to change environments. Keeping the same image and passing the deployment decision from the manifest makes comparing configurations much clearer.

### Document Activation Conditions vs. Enabling Profiles

A document can apply only when `prod` is active:

```yaml
app:
  marker: common
---
spring:
  config:
    activate:
      on-profile: prod
app:
  marker: selected-for-prod
```

`on-profile: prod` evaluates a condition; it does not enable the `prod` profile itself. Similarly, merely creating an `application-prod.yaml` file does not make that profile active.

Do not place `spring.profiles.active` inside `application-prod.yaml` itself or inside a document activated by `on-profile` in an attempt to retroactively enable profiles. Spring Boot requires this activation property to reside in a profile-independent document.

## 3. Is the `kubernetes` Profile the `prod` Profile?

When Spring Cloud Kubernetes awareness is present and the application is detected as running inside a Pod, the library can automatically add the `kubernetes` profile. This mechanism depends on the library on the classpath and platform detection, not on Kubernetes modifying the `SPRING_PROFILES_ACTIVE` variable. [Kubernetes Ecosystem Awareness](https://docs.spring.io/spring-cloud-kubernetes/reference/5.1/kubernetes-awareness.html).

`kubernetes` describes the deployment platform; `prod` describes an application configuration choice. They can be active together. Both development clusters and production clusters are Kubernetes, so having only the `kubernetes` profile is not enough to determine business configuration.

Spring Boot also supports cloud-platform conditions independently of profile names:

```yaml
app:
  marker: common
---
spring:
  config:
    activate:
      on-cloud-platform: kubernetes
      on-profile: prod
app:
  marker: prod-on-kubernetes
```

The second document applies only when both conditions match. This is how you separate "which platform are we running on" from "which configuration variant are we using". [Activation properties](https://docs.spring.io/spring-boot/3.5/reference/features/external-config.html#features.external-config.files.activation-properties).

If you force `spring.main.cloud-platform=KUBERNETES` when running locally to test a condition, doing so still does not create a cluster, provide a namespace, or supply credentials for a Kubernetes client.

## 4. Hands-on: Profiles Selecting Files in a Mounted ConfigMap

This example uses Spring Boot 3.x, Java 17 or later, and the web starter. Configuration is mounted as files by Kubernetes, so the minimal lab does not require a Spring Cloud Kubernetes starter to call the API.

If integrating into an existing project that already includes Spring Cloud Kubernetes, continue using the project's compatible Boot/Cloud version matrix and check which features are enabled. The active profile set may additionally include `kubernetes`; the key outcome in the lab is having `prod` active and the right value selected.

### 4.1. Configuration Packaged Inside the Application

The project needs the web dependency, with the version managed by the Spring Boot parent/BOM:

```xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-web</artifactId>
</dependency>
```

File `src/main/resources/application.yaml`:

```yaml
spring:
  application:
    name: profile-demo

app:
  integration-mode: mock
  marker: packaged-default
```

File `src/main/resources/application-prod.yaml`:

```yaml
app:
  integration-mode: live
  marker: packaged-prod
```

In this sample, `mock` and `live` are simply configuration strings for observation. No client calling external systems is created by these values.

### 4.2. Restricted Inspection Endpoint

Create `ProfileDemoApplication.java`:

```java
package com.example.profiledemo;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;

@SpringBootApplication
public class ProfileDemoApplication {

    public static void main(String[] args) {
        SpringApplication.run(ProfileDemoApplication.class, args);
    }
}
```

Create `ConfigViewController.java` in the same package:

```java
package com.example.profiledemo;

import java.util.Map;

import org.springframework.core.env.Environment;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
public class ConfigViewController {

    private final Environment environment;

    public ConfigViewController(Environment environment) {
        this.environment = environment;
    }

    @GetMapping("/lab/config")
    public Map<String, Object> config() {
        return Map.of(
                "activeProfiles", environment.getActiveProfiles(),
                "integrationMode",
                environment.getRequiredProperty("app.integration-mode"),
                "marker",
                environment.getRequiredProperty("app.marker")
        );
    }
}
```

This endpoint is for lab use only and returns just two properties identified as non-sensitive. It does not expose the entire `Environment`, credentials, or Secret contents.

### 4.3. Namespace and ConfigMap

File `namespace.yaml`:

```yaml
apiVersion: v1
kind: Namespace
metadata:
  name: profile-lab
```

File `configmap.yaml`:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: profile-demo-files
  namespace: profile-lab
data:
  application.yaml: |-
    app:
      marker: mounted-default
  application-prod.yaml: |-
    app:
      marker: mounted-prod
  application-dev.yaml: |-
    app:
      marker: mounted-dev
```

The ConfigMap stores three strings with key names that look like file names. When mounted, the keys become files. Kubernetes places them into the container; Spring Boot is the component that selects the document matching the active profile. [ConfigMaps](https://kubernetes.io/docs/concepts/configuration/configmap/).

Having `application-dev.yaml` in the volume does not activate `dev` and does not cause that file to be selected when only `prod` is active.

### 4.4. Deployment Declaring Both the Profile and Where to Find Configuration

File `deployment.yaml`:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: profile-demo
  namespace: profile-lab
spec:
  replicas: 1
  selector:
    matchLabels:
      app: profile-demo
  template:
    metadata:
      labels:
        app: profile-demo
        environment: lab
    spec:
      automountServiceAccountToken: false
      securityContext:
        runAsNonRoot: true
        runAsUser: 10001
        runAsGroup: 10001
        seccompProfile:
          type: RuntimeDefault
      containers:
        - name: app
          image: registry.example.com/training/profile-demo:1.0
          ports:
            - name: http
              containerPort: 8080
          env:
            - name: SPRING_PROFILES_ACTIVE
              value: prod
            - name: SPRING_CONFIG_ADDITIONAL_LOCATION
              value: "file:/etc/profile-demo/"
          securityContext:
            allowPrivilegeEscalation: false
            capabilities:
              drop:
                - ALL
          volumeMounts:
            - name: config-files
              mountPath: /etc/profile-demo
              readOnly: true
      volumes:
        - name: config-files
          configMap:
            name: profile-demo-files
```

Replace the placeholder image address with a real image containing the application above, able to run as UID 10001 and reachable from the cluster.

The two environment variables have two distinct responsibilities:

- `SPRING_PROFILES_ACTIVE` selects the profile.
- `SPRING_CONFIG_ADDITIONAL_LOCATION` adds a directory where Spring Boot searches for configuration.

`additional-location` keeps the default locations inside the image and adds the mounted directory. It differs from `spring.config.location`, which replaces the default location set. The directory path ends with `/` so Spring Boot searches for configuration files by name. [Config data locations](https://docs.spring.io/spring-boot/3.5/reference/features/external-config.html#features.external-config.files).

In this volume-only lab, Java does not call the Kubernetes API, so there is no need to grant the ServiceAccount permission to read ConfigMaps via the API. Do not mechanically copy the decision to disable the ServiceAccount token to variants that use `DiscoveryClient` or load configuration via the API.

### 4.5. Deploy and Inspect the Output

After building and providing a real image, run on the lab cluster:

```shell
kubectl apply -f namespace.yaml
kubectl apply -f configmap.yaml
kubectl apply -f deployment.yaml
kubectl -n profile-lab rollout status deployment/profile-demo --timeout=180s
kubectl -n profile-lab get pods -l app=profile-demo
```

Open a separate terminal:

```shell
kubectl -n profile-lab port-forward deployment/profile-demo 8080:8080
```

In another terminal:

```shell
curl http://localhost:8080/lab/config
```

With the minimal Spring Boot lab and no other overriding sources, the expected output is:

```json
{
  "activeProfiles": ["prod"],
  "integrationMode": "live",
  "marker": "mounted-prod"
}
```

The JSON field order may differ. If the project includes Spring Cloud Kubernetes awareness, the profiles array may also contain `kubernetes`.

The output reflects two selections:

- `integrationMode = live` comes from the `prod` configuration packaged in the application.
- `marker = mounted-prod` comes from the `prod` configuration file in the additional location directory.

One property's value does not have to come from the same source as another property. Spring merges configuration key by key rather than picking a single file as the entire application configuration.

### 4.6. Switching Profiles While Keeping the Same Image and ConfigMap

To test `dev`:

```shell
kubectl -n profile-lab set env deployment/profile-demo SPRING_PROFILES_ACTIVE=dev
kubectl -n profile-lab rollout status deployment/profile-demo --timeout=180s
```

Changing an env var in the Pod template causes the Deployment to create a new Pod. Restart `port-forward` after the old Pod is replaced, then call the endpoint.

With the exact files declared and no other overriding sources:

| Active profile | `integrationMode` | `marker` |
| --- | --- | --- |
| `prod` | `live` | `mounted-prod` |
| `dev` | `mock` | `mounted-dev` |
| `kubernetes` only | `mock` | `mounted-default` |

The last row is a configuration scenario for comparison, not a recommendation to enable only `kubernetes` in production. It demonstrates that an infrastructure profile does not automatically substitute for a business/environment profile.

### 4.7. Correct Profile, Yet Unexpected Value

While using `dev`, add a business environment variable:

```shell
kubectl -n profile-lab set env deployment/profile-demo APP_MARKER=env-override
kubectl -n profile-lab rollout status deployment/profile-demo --timeout=180s
```

After reconnecting to the new Pod, the expected output is:

```json
{
  "activeProfiles": ["dev"],
  "integrationMode": "mock",
  "marker": "env-override"
}
```

The active profile is still `dev`; only `app.marker` was overridden by a higher-precedence source. If you want to continue testing with file-based configuration, remove the environment variable you just added and wait for the rollout:

```shell
kubectl -n profile-lab set env deployment/profile-demo APP_MARKER-
kubectl -n profile-lab rollout status deployment/profile-demo --timeout=180s
```

These are two separate concerns: **profiles determine which documents are eligible to be loaded**, whereas **precedence determines which value wins when multiple sources define the same key**.

## 5. When Spring Cloud Kubernetes Reads ConfigMaps via the API

This variant uses Spring Cloud Kubernetes Config features, which differs from Kubernetes mounting files for Spring Boot to read. The property example below follows the Spring Cloud Kubernetes 3.3.x line; it requires the appropriate Config starter and a compatible Boot/Cloud version matrix.

An application configuration for a named source:

```yaml
spring:
  application:
    name: profile-demo
  config:
    import: "kubernetes:"
  cloud:
    kubernetes:
      config:
        enabled: true
        namespace: "${POD_NAMESPACE}"
        sources:
          - name: profile-demo-settings
            include-profile-specific-sources: true
      secrets:
        enabled: false
```

The application needs to receive `POD_NAMESPACE`, for example via the Downward API in the Deployment:

```yaml
env:
  - name: POD_NAMESPACE
    valueFrom:
      fieldRef:
        fieldPath: metadata.namespace
  - name: SPRING_PROFILES_ACTIVE
    value: prod
```

Place the source selection, namespace, and import settings where the application can read them at startup. With this pattern, do not expect the target ConfigMap itself to provide the settings required to locate it.

If you test the API variant separately, prepare a ServiceAccount, client authentication, and RBAC for reading ConfigMaps for the release you are using. The minimal lab's volume configuration and `automountServiceAccountToken: false` do not satisfy those requirements out of the box.

### Source Lookup by Active Profile

With the named source `profile-demo-settings` and the `prod` profile, the profile-specific sources mechanism looks up both the base source and the profile-suffixed source:

```text
profile-demo-settings
profile-demo-settings-prod
```

If the active profile set also includes `kubernetes`, the name `profile-demo-settings-kubernetes` can also participate in the lookup. Do not deduce the set of source names solely from `SPRING_PROFILES_ACTIVE`; inspect the actual active profile set after startup components finish processing.

Two illustrative ConfigMaps for the API variant:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: profile-demo-settings
  namespace: profile-lab
data:
  app.marker: api-common
---
apiVersion: v1
kind: ConfigMap
metadata:
  name: profile-demo-settings-prod
  namespace: profile-lab
data:
  app.marker: api-prod
```

The keys in this example are direct properties. This is a different design from the `profile-demo-files` ConfigMap containing multiple files in section 4. You can disable adding profile-specific sources with `include-profile-specific-sources: false` if you prefer to manage the source list explicitly. [Profile-aware ConfigMap sources](https://docs.spring.io/spring-cloud-kubernetes/reference/3.3/property-source-config/configmap-propertysource.html).

A ConfigMap name ending in `-prod` has no special meaning to Kubernetes. That meaning comes from the library's source-selection mechanism or the application's deployment convention.

### Distinguishing Three Types of "Profile-Specific Configuration"

| Storage and loading mechanism | Component performing the selection |
| --- | --- |
| ConfigMap mounted as `application-prod.yaml` in a directory Boot searches | Spring Boot selects files by profile |
| Document with `spring.config.activate.on-profile` | Config loader evaluates the document's condition |
| Named source `profile-demo-settings-prod` via Spring Cloud Kubernetes | Library expands resource lookup by profile |

Do not apply the rules of one row to the other rows. For instance, simply creating a ConfigMap named `profile-demo-settings-prod` will not make it appear in the volume of a Deployment that references `profile-demo-files`.

Spring Cloud Kubernetes uses `spring.config.import: "kubernetes:"` for Config Data. The legacy bootstrap mechanism is a separate option; do not combine both loading mechanisms at the same time. [Kubernetes PropertySource implementations](https://docs.spring.io/spring-cloud-kubernetes/reference/3.3/property-source-config.html).

## 6. Namespace, Source Name, and Secrets Still Require Separate Configuration

Suppose `prod` is enabled, yet the API configuration sets the namespace to `profile-lab`. The library searches for sources in the configured namespace; it does not automatically switch to a namespace named `prod`.

Similarly, `spring.application.name` can be used as the default source name, while an explicit entry under `sources` can choose a different name. To diagnose lookup behavior, consider all of:

```text
namespace + base source name + active profile set + loading mode
```

Namespace resolution rules also include fallback sources from the client configuration or the ServiceAccount namespace, depending on the configuration and client. Therefore, in an error scenario, confirm the effective namespace rather than guessing from the profile. [Namespace resolution](https://docs.spring.io/spring-cloud-kubernetes/reference/3.3/property-source-config/namespace-resolution.html).

For Secrets, enabling a profile does not automatically enable reading Secrets via the API and does not grant additional permissions. Source-selection features must also be evaluated alongside Secret configuration, delivery method, and RBAC. [Secrets PropertySource](https://docs.spring.io/spring-cloud-kubernetes/reference/3.3/property-source-config/secrets-propertysource.html).

Real credentials should be managed through Secrets or an appropriate secret management system. Do not place passwords into `application-prod.yaml` inside a ConfigMap merely because the file carries a production name.

## 7. What Active Profiles Do Not Do Automatically

| Common misconception | What actually needs to be configured |
| --- | --- |
| Enabling `kubernetes` reads every ConfigMap | Requires the loader, import or mount, source names, and matching permissions |
| Enabling `prod` selects the production namespace | Namespace must be selected separately |
| Enabling `prod` creates secure RBAC | ServiceAccount, Role, and RoleBinding must be designed separately |
| Having `application-prod.yaml` activates the profile | Profile must be activated from an appropriate configuration source |
| The last profile always wins over every other value | Both source and precedence rules must be evaluated |
| Enabling a profile turns on DiscoveryClient, LoadBalancer, Watcher | Requires the actual dependencies and feature configuration needed |
| Editing a ConfigMap immediately changes profiles and all beans | Application lifecycle and redeployment mechanics must be considered |

`@Profile` can restrict which beans are created at startup. For applications that use profiles to select beans, changing a regular property and changing the active profile set have different consequences.

Configuration Watcher serves configuration changes within designs that support refresh. Do not assume that refresh rebuilds the entire application context, re-evaluates every `@Profile`, and transitions all beans to a different "environment".

When changing a Deployment's active profiles, the most verifiable approach is to update the Pod template and roll out, then verify both the active profiles and the effective properties on the new Pod. If the profile is supplied from a ConfigMap via env, editing the ConfigMap data also does not automatically update the environment of an already running container.

## 8. How to Verify and Diagnose

Start from evidence of what the application is actually using, then trace back to the declarations:

1. **Identify the right Pod.** During a rollout, old and new Pods can coexist; `port-forward` may also still be attached to an old Pod.
2. **Read the actual active profile set.** Use startup logs or a restricted inspection API like the lab's. If the active set is empty, also check `Environment.getDefaultProfiles()` to see the default profiles.
3. **Identify the loading source.** Is it reading mounted files, environment variables, or the Kubernetes API?
4. **Verify names and scope.** Check directories, namespace, source names, file names, and document activation conditions.
5. **Find overriding sources.** Check environment variables, JVM arguments, command-line flags, and other imports defining the same key.
6. **Confirm lifecycle state.** Has a new Pod been created or has a refresh mechanism appropriate for the change type occurred?

Commands for the lab:

```shell
kubectl -n profile-lab get pods -l app=profile-demo -o wide
kubectl -n profile-lab rollout status deployment/profile-demo --timeout=180s
kubectl -n profile-lab describe pod POD_NAME
kubectl -n profile-lab logs POD_NAME -c app
```

Replace `POD_NAME` with the actual Pod name. Do not log the entire configuration just to locate one key if the application has Secrets.

If using Actuator's `env` or `configprops` endpoints to inspect configuration sources, control exposure, access permissions, and sanitization of sensitive values. The lab endpoint in this lesson returns only selected fields to limit exposed data. [Actuator endpoints](https://docs.spring.io/spring-boot/3.5/reference/actuator/endpoints.html).

| Symptom | First thing to check |
| --- | --- |
| Pod is in `prod` namespace but Spring reports `dev` | Env/args and the source setting `spring.profiles.active` |
| Profile set has `kubernetes` but not `prod` | Whether the business profile decision was passed in |
| `prod` file is mounted but `marker` stays default | Actual active profiles and the config directories Boot searches |
| `prod` profile is correct but `marker` is `env-override` | A higher-precedence business environment variable |
| ConfigMap with `prod` suffix exists but API does not find it | Base named source, namespace, profile-specific sources, and RBAC |
| Changed profile but observed result did not change | Whether the Pod was replaced and `port-forward` reconnected |
| Pod runs but expected bean is missing | Bean profile conditions and related dependencies |

A clear deployment description should answer four questions: which profiles are active, where configuration data comes from, which namespace/resources are selected, and which source determines the final value. When those four answers are kept distinct, combining Spring Profiles with ConfigMaps, Secrets, and Spring Cloud Kubernetes features becomes straightforward to verify.
