# Detecting the Kubernetes Environment and Activating the Right Profile

A Spring application can run on a developer's machine, in a test container, on Kubernetes, or in another staging environment. Each environment has its own configuration sources, endpoints, authentication mechanisms, and health reporting. If an application selects a profile using an ambiguous condition, it might try calling the Kubernetes API when running locally, use local settings inside a cluster, or accidentally enable unnecessary access permissions.

Spring Boot and Spring Cloud Kubernetes support several ways to distinguish environments. The safest approach is usually to activate profiles explicitly from the deployment, then use environment signals for validation or controlled fallbacks. Auto-detection can be helpful, but should not be treated as the sole proof for every security and connectivity decision.

This lesson belongs to the **Project Setup** chapter of the **SPRING_CLOUD_KUBERNETES** module. Its scope covers Spring profiles, Kubernetes environment variables, the Downward API, ConfigMap/Secret configuration, discovery, RBAC, and how to verify an application is running in the intended environment.

## 1. Spring Profiles Are a Configuration Choice

Profiles allow grouping beans and properties by environment or execution purpose:

| Profile | Purpose | Common Sources |
| --- | --- | --- |
| local | Running on a developer machine | Local files, mocked services, or local dependencies |
| test | Unit/integration tests | Test properties, test containers, or mocks |
| kubernetes | Running in a cluster | Service DNS, ConfigMap/Secret, ServiceAccount |
| staging | Pre-production environment | Staging configuration and staging endpoints |
| production | Live environment | Secret management, network policies, production observability |

A profile does not automatically create namespaces, Services, ConfigMaps, or RBAC permissions. It only affects how Spring selects beans and properties. Kubernetes still requires proper manifests, and the application must validate data once the profile is active.

A good profile describes real environmental differences. Do not create separate profiles per Pod or per replica when Pods share the same logical configuration. Replica identity should come from metadata or runtime when needed rather than multiplying profiles per Pod.

## 2. Three Profile Activation Strategies

Three common strategies exist:

| Strategy | How It Works | Advantages | Risks |
| --- | --- | --- | --- |
| Explicit | Deployment sets SPRING_PROFILES_ACTIVE | Easy to review and reproduce | Manifests must be managed properly |
| External config | ConfigMap or environment supplies the profile value | Decouples image from environment | Misconfiguration can pick the wrong profile |
| Auto-detection | App infers it is on Kubernetes | Reduces repetitive config | Signals may be incomplete or spoofed |
| Controlled hybrid | Explicit is primary; detection is used for checks | Clear and guarded | Must define precedence and failure rules |

In production, explicit activation is usually easiest to operate:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: order-api
  namespace: shop
spec:
  template:
    metadata:
      labels:
        app: order-api
    spec:
      containers:
        - name: order-api
          image: registry.example.com/shop/order-api:1.0.0
          env:
            - name: SPRING_PROFILES_ACTIVE
              value: kubernetes
~~~

The image does not need to know which namespace it runs in to select the primary profile. The Deployment already knows the workload is being deployed to Kubernetes, so it can declare the profile explicitly.

For staging, a value like `kubernetes,staging` can be used if the app needs both shared Kubernetes configuration and staging overrides. Define the order and which property takes higher precedence when multiple profiles are active together.

## 3. Why You Shouldn't Rely Solely on Profile Names

A local process can also be started with `SPRING_PROFILES_ACTIVE=kubernetes`. In that case, the profile name does not prove the process is inside a cluster. Conversely, a Pod might omit the profile even when Kubernetes signals are present.

A profile answers "which configuration group should the application use"; it does not always answer "where is the process running." Check the two questions separately:

- Choosing a profile: determined by deployment or runtime configuration.
- Verifying the environment: confirmed by runtime signals, API connectivity, DNS, and policies.
- Verifying capabilities: determined by which discovery/config/refresh features the application can actually use.

If the `kubernetes` profile requires reading a ConfigMap via the API, the application should fail fast with a clear error when the declared environment is Kubernetes yet the resource or RBAC is missing. Never silently fall back to local settings and keep running with bad data.

## 4. Common Kubernetes Signals Inside a Pod

Kubernetes can expose several signals inside a container:

- The `KUBERNETES_SERVICE_HOST` and `KUBERNETES_SERVICE_PORT` environment variables are typically created by service environment injection for the API server.
- A ServiceAccount token and CA certificate can be mounted if the Pod enables automounting.
- The current namespace file can typically be provided via the Downward API or the service account volume depending on the manifest.
- Pod metadata, namespace, name, and IP can be injected into environment variables using `fieldRef`.
- In-cluster DNS can resolve internal Services.
- The API server can respond if network policies, tokens, and RBAC allow it.

No single signal proves all Kubernetes features are ready. For instance, having `KUBERNETES_SERVICE_HOST` only indicates the container received an environment variable; it does not prove the token is valid or that the ServiceAccount has permission to read ConfigMaps.

You can pass the namespace and Pod name into the container via the Downward API:

~~~yaml
env:
  - name: POD_NAME
    valueFrom:
      fieldRef:
        fieldPath: metadata.name
  - name: POD_NAMESPACE
    valueFrom:
      fieldRef:
        fieldPath: metadata.namespace
  - name: POD_IP
    valueFrom:
      fieldRef:
        fieldPath: status.podIP
  - name: POD_NODE_NAME
    valueFrom:
      fieldRef:
        fieldPath: spec.nodeName
~~~

These variables are useful for logs, metrics, instance names, or scoping configuration. Do not use Pod IPs as long-lived target addresses; Service DNS remains the stable access point for internal traffic.

## 5. ServiceAccount Signals and Their Limits

A Pod can be attached to a ServiceAccount:

~~~yaml
spec:
  serviceAccountName: order-api
  automountServiceAccountToken: true
~~~

The mounted token lets an in-cluster client authenticate with the Kubernetes API according to the cluster's mechanism. However, having a token does not mean the application has permission to perform every action. RBAC still determines which verbs and resources are allowed.

Conversely, a Pod can disable `automountServiceAccountToken`:

~~~yaml
spec:
  automountServiceAccountToken: false
~~~

This is appropriate when the application only calls Services via DNS or receives configuration via environment variables/volumes without calling the API itself. If you disable the token and then enable a Spring Cloud Kubernetes integration that reads ConfigMaps directly, the application may fail to start or fail to read data.

Do not use the mere presence of the token file as the sole condition for enabling every Kubernetes feature. A shared image might run in a Pod with the token disabled, a token delivered via another mechanism, or a different filesystem layout. Separate environment detection from permission and feature decisions.

## 6. Explicit Profiles and ConfigMaps

You can pass the profile via a ConfigMap, but avoid circular dependencies. If the application needs the profile to know how to read ConfigMaps, while the profile itself is only read from that ConfigMap, startup becomes confusing.

A simpler approach is setting the profile in the Deployment or a Helm/Kustomize overlay, while the ConfigMap provides properties for the selected profile:

~~~yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: order-kubernetes-settings
  namespace: shop
data:
  ORDER_CATALOG_BASE_URL: http://catalog-api
  ORDER_CATALOG_TIMEOUT: 2s
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: order-api
  namespace: shop
spec:
  template:
    spec:
      containers:
        - name: order-api
          image: registry.example.com/shop/order-api:1.0.0
          env:
            - name: SPRING_PROFILES_ACTIVE
              value: kubernetes
            - name: ORDER_CATALOG_BASE_URL
              valueFrom:
                configMapKeyRef:
                  name: order-kubernetes-settings
                  key: ORDER_CATALOG_BASE_URL
            - name: ORDER_CATALOG_TIMEOUT
              valueFrom:
                configMapKeyRef:
                  name: order-kubernetes-settings
                  key: ORDER_CATALOG_TIMEOUT
~~~

In this pattern, the profile is decided by the Deployment; business values come from the ConfigMap. Updating the ConfigMap does not automatically alter environment variables in running containers. To update properties passed via `env`, create new Pods through a rollout or equivalent deployment mechanism.

If using volumes or Spring Cloud Kubernetes to read ConfigMaps via the API, the update workflow differs, yet you must still verify that beans and clients adopt the new values.

## 7. Spring Boot Profile Files and Configuration Precedence

A project usually has a default file and profile-specific files:

~~~text
src/main/resources/
  application.yaml
  application-local.yaml
  application-kubernetes.yaml
~~~

`application.yaml` should contain safe shared defaults. `application-local.yaml` can point to local services; `application-kubernetes.yaml` can use Service DNS, appropriate Actuator endpoints, and properties for Kubernetes integrations.

Do not put real Secrets in `application-kubernetes.yaml`. That file can contain key names or placeholders, while Secrets arrive via environment variables, volumes, or a secret management source.

Spring Boot merges properties from multiple sources according to the precedence rules of your version and startup mode. Common sources include command-line arguments, system properties, environment variables, config files, and external config. Therefore:

- Explicitly document which source is authoritative for each property.
- Avoid declaring the same property in multiple places with conflicting values.
- Do not use a profile to mask a bad value in the environment.
- When debugging, print source names or masked values—never Secrets.
- Verify effective configuration safely instead of dumping the entire `Environment`.

If using `SPRING_PROFILES_ACTIVE` from the Deployment, treat it as part of the deployment contract. Renaming a profile must be reviewed alongside related configuration files and auto-configurations.

## 8. Spring Boot Auto-Detection

Some Spring Boot versions support cloud-platform conditions, including Kubernetes. A profile configuration file can use a cloud-platform activation condition if supported by your version:

~~~yaml
spring:
  config:
    activate:
      on-cloud-platform: kubernetes
~~~

This mechanism can be useful when you want a configuration document activated only when Spring detects the corresponding cloud platform. However, exact properties, supported values, and detection behavior depend on the Spring Boot version. Confirm against your chosen Boot line's documentation before using it in production.

Auto-detection should not be used to obscure deployment intent. If an application can run on multiple platforms, define:

- If detection does not recognize Kubernetes, which profile does the app use?
- If `SPRING_PROFILES_ACTIVE` conflicts with detection, which takes precedence?
- If the Kubernetes API is unreachable, does the app fail or fall back?
- If tests run in a container with some Kubernetes variables yet no API, will results be wrong?
- Are there safe logs showing the selected profile and cloud platform?

A conservative strategy uses an explicit profile as the primary source, while cloud detection only supplies conditional beans or consistency checks. For example, the `kubernetes` profile is declared in the Deployment; inside `application-kubernetes.yaml`, the application verifies that mandatory properties exist and never silently falls back to `local`.

## 9. Detecting the Environment in Application Code

Occasionally code needs to know the cloud platform to pick an implementation. You can use Spring Boot's conditional abstractions or a bean exposing environment info, depending on version. Avoid scattering ad-hoc checks like "if a variable exists, call the Kubernetes API" across multiple services.

A clean approach is isolating detection behind a configuration boundary:

~~~text
Runtime signals
  |
  v
EnvironmentClassifier
  |
  +--> profile/config validation
  +--> Kubernetes client configuration
  +--> permitted local fallback for tests
  +--> safe metrics and logs
~~~

This boundary should answer clear questions:

- Is a Kubernetes profile declared?
- Are minimal cluster signals present?
- Is the requested feature DNS, API discovery, or config API?
- Are the corresponding credentials and permissions available?
- Is fallback allowed in the current environment?

Never enable local fallback in production just so the application "keeps running." If a mandatory ConfigMap cannot be read, running on defaults can create corrupt orders, call the wrong service, or bypass security policies.

If code needs the namespace to scope queries, read the namespace from configuration or the Downward API via a consistent convention. Never infer the namespace by splitting hostnames or guessing from Service names.

## 10. Enabling Spring Cloud Kubernetes Integrations

When the `kubernetes` profile is selected, the application can enable the needed integrations. Illustrative property example:

~~~yaml
spring:
  application:
    name: order-api
  cloud:
    kubernetes:
      discovery:
        enabled: false
      config:
        enabled: true
        namespace: shop
~~~

Property names and enable/disable toggles depend on the module and release train. Use properties from your actual version's documentation rather than copying verbatim across versions.

If the application only calls `catalog-api` via DNS, discovery integration may not need to be enabled. If the application reads ConfigMaps via the API, config integration needs a ServiceAccount and RBAC. If using a watcher or refresh, add an event-receiving mechanism and verify refresh-capable beans.

Profiles can be separated:

~~~yaml
# application-local.yaml
spring:
  cloud:
    kubernetes:
      discovery:
        enabled: false
      config:
        enabled: false

# application-kubernetes.yaml
spring:
  cloud:
    kubernetes:
      discovery:
        enabled: false
      config:
        enabled: true
        namespace: shop
~~~

This is only an illustrative structure. Exact properties must match your chosen Spring Cloud Kubernetes line. What matters is that the `local` profile does not attempt to call the API server and the `kubernetes` profile does not enable unused integrations.

## 11. Config Import and Optional Fallbacks

Modern Spring Cloud Kubernetes lines can support importing ConfigMaps or Secrets into Config Data via `spring.config.import`. Conceptual example:

~~~yaml
spring:
  config:
    import: optional:kubernetes:
~~~

Exact syntax and resource specification depend on the version. The `optional` keyword carries major implications: if the Kubernetes source is missing, the app can continue using other sources. This helps locally yet is dangerous in production if a required ConfigMap is absent and the app silently uses defaults.

Define optionality per environment:

- Local: `optional` can speed up runs with local files.
- Test: use explicit test properties or mocked resources.
- Staging/production: missing or unreachable mandatory resources should fail startup unless an approved default exists.
- Credentials: never fall back to empty values or default secrets.

A common mistake is leaving `optional` enabled across all environments and only discovering a ConfigMap was never loaded after business traffic starts. For mandatory data, validate at startup and emit an error that never reveals Secrets.

## 12. Downward API, Profiles, and Pod Metadata

The Downward API supplies Pod metadata without requiring the application to call the Kubernetes API:

~~~yaml
env:
  - name: APP_POD_NAME
    valueFrom:
      fieldRef:
        fieldPath: metadata.name
  - name: APP_NAMESPACE
    valueFrom:
      fieldRef:
        fieldPath: metadata.namespace
  - name: APP_POD_UID
    valueFrom:
      fieldRef:
        fieldPath: metadata.uid
  - name: APP_NODE_NAME
    valueFrom:
      fieldRef:
        fieldPath: spec.nodeName
~~~

You can use `APP_POD_NAME` for logs or instance IDs, but do not use it to decide the `kubernetes` profile when the deployment already knows the environment. Metadata describes the Pod; it does not guarantee that the Kubernetes API, discovery, or ConfigMap integration is authorized.

Specific labels or annotations can be exposed to the environment via `fieldRef` where supported by Kubernetes. Only expose non-sensitive metadata. Never put tokens or Secrets into labels/annotations because they can surface in APIs, events, logs, or admin UIs.

## 13. Local Fallback and Test Environments

A shared image often needs to run locally and on Kubernetes. Fallbacks should be explicitly designed around startup mode:

| Environment | Profile | Service Source | Configuration Source | Kubernetes API Permissions |
| --- | --- | --- | --- | --- |
| Local | local | localhost or container network | local files/env | Not needed |
| Test | test | mocks, test containers, or test services | test properties | Only when tests actually test the API |
| Kubernetes | kubernetes | Service DNS or discovery integration | ConfigMap/Secret | Per integration |
| Production-like | kubernetes,staging | DNS and staging policies | Staging secrets/config | Per workload |

Tests should never accidentally read a developer machine's token or call a real cluster simply because an environment variable is set. Set the `test` profile explicitly and disable Kubernetes integration in unit tests. Kubernetes integration tests must form a separate suite with controlled resources and permissions.

Local fallback must not activate when `SPRING_PROFILES_ACTIVE=kubernetes` and Kubernetes configuration fails. In that case, failing fast catches broken manifests, RBAC, or network policies before serving traffic.

## 14. Readiness and the Selected Profile

The active profile affects endpoints, dependencies, and initialization. The readiness probe should only succeed when the application is ready according to the running profile's contract.

Example Pod with the `kubernetes` profile and readiness endpoint:

~~~yaml
env:
  - name: SPRING_PROFILES_ACTIVE
    value: kubernetes
readinessProbe:
  httpGet:
    path: /actuator/health/readiness
    port: http
  periodSeconds: 5
startupProbe:
  httpGet:
    path: /actuator/health/liveness
    port: http
  periodSeconds: 5
  failureThreshold: 30
~~~

If the `kubernetes` profile requires a mandatory ConfigMap, readiness must not report success when minimal configuration is missing. However, do not wire every external dependency into liveness, because Kubernetes might restart the entire Pod during a transient API server or database outage.

If the `local` profile accidentally runs inside a cluster, the readiness endpoint might report healthy even while calling `localhost` instead of Service DNS. Therefore, profile validation and deployment verification matter just as much as probes.

## 15. RBAC by Profile

Activating the `kubernetes` profile may require permissions that the `local` profile does not need. If discovery or config integration calls the API directly, map dependencies to RBAC:

| Feature in Profile | API-Calling Component | Permissions to Review |
| --- | --- | --- |
| Calling Service via DNS only | HTTP client and DNS | Usually no API reads needed |
| Direct discovery | Discovery client in JVM | Service, EndpointSlice, or implementation resources |
| ConfigMap via API | Config client in JVM | get/list/watch ConfigMaps depending on read mode |
| Secret via API | Config client in JVM | Least-privilege Secret permissions, separated from ConfigMaps if possible |
| Dedicated watcher | Watcher workload | watch/list resources and app targeting permissions per mechanism |
| Downward API | Kubelet injects metadata | No API reads required from application |

If the same image runs locally and on Kubernetes, RBAC is not granted for local runs; RBAC is bound to the workload in the cluster. If the `kubernetes` profile is off yet the ServiceAccount still holds broad permissions, that remains a deployment-level risk.

Profiles are also not a security boundary. Anyone able to alter `SPRING_PROFILES_ACTIVE` in a manifest could activate a different code path unless deployment policies guard against it. Combine image controls, manifest review, admission policies, RBAC, and network policies.

## 16. Observing Profiles and Environments Without Leaking Secrets

At startup, logs should emit diagnostic information:

- Application name.
- Active profile(s).
- Detected cloud platform, if any.
- Selected logical namespace.
- Primary configuration source, without printing Secret values.
- Whether discovery/config features are enabled.
- Pod name and revision if needed.

Never log:

- The entire environment.
- Tokens or passwords.
- Secret contents.
- Authorization headers.
- Sensitive property values inside a configuration object.

You can use metrics or redacted health details to confirm configuration resources loaded. A log saying "profile kubernetes active" does not prove a ConfigMap was read successfully; a log saying "config source connected" must also avoid containing credentials.

## 17. Diagnosing Wrong Profile Selection

| Symptom | Possible Cause | Check |
| --- | --- | --- |
| Local tries calling Kubernetes API | `kubernetes` profile active or overly broad auto-detection | Environment, command line, config import |
| Pod uses localhost URL | `local` profile selected in cluster | `SPRING_PROFILES_ACTIVE`, profile files, env precedence |
| App starts yet misses properties | Kubernetes source is optional or ConfigMap has wrong key | Import source, namespace, key, and validation |
| App receives 403 | Profile enables integration yet RBAC is missing | ServiceAccount, Role, RoleBinding, resource/verb |
| Readiness fails repeatedly | Profile requires unready dependency | Actuator, ConfigMap/Secret, DNS, API server |
| Tests hit real cluster | Tests inherit unintended environment or token | Test profile, environment cleanup, test configuration |
| Discovery returns empty | Wrong namespace, selector, RBAC, or integration | Service, EndpointSlice, profile properties |
| Stale configuration still used | Env doesn't auto-update or bean hasn't refreshed | Injection mode, rollout, reload, and read timing |

Start by safely printing the active profiles and configuration sources. Then inspect the corresponding path. Do not tweak RBAC when the `local` profile is calling `localhost`, and do not add a ConfigMap when the app is actually reading a higher-precedence environment variable.

## 18. Profile Setup Workflow

A workflow for Spring Cloud Kubernetes workloads:

1. List real differences between local, test, and Kubernetes.
2. Set the profile explicitly at the deployment layer.
3. Put shared properties in the default file and environment properties in matching profile files/sources.
4. Choose how ConfigMaps/Secrets are delivered: env, volume, or API.
5. Enable only the required Spring Cloud Kubernetes integrations.
6. Attach ServiceAccount and RBAC tailored to components actually calling the API.
7. Configure Downward API for metadata needed in logs or identification.
8. Design separate local/test fallbacks; disallow silent fallbacks in production.
9. Configure startup, readiness, and liveness probes according to profile behavior.
10. Inspect safe logs, dependency graph, and configuration sources.
11. Deploy to canary or test environments before production.
12. Confirm every replica uses the expected profile and configuration.

Having the right profile selected is only the first step. Verify profiles, properties, connectivity, permissions, readiness, and business behavior together.

## 19. Design Checklist

Before deploying, verify:

- Profile is explicitly set in the Deployment or deployment configuration layer.
- Local/test runs do not accidentally use real tokens or a live Kubernetes API.
- The `kubernetes` profile does not silently fall back to local configuration when a mandatory resource fails.
- ConfigMap/Secret names and namespaces are explicitly identified.
- Delivery method is env, volume, or API, with documented update semantics.
- Auto-detection is used only when behavior of the exact Spring Boot version is confirmed.
- Kubernetes signals are never treated as sole security proof.
- Downward API supplies only necessary metadata and contains no secrets.
- ServiceAccount token automount is disabled if the app does not need to call the API.
- RBAC belongs to the right workload and includes only needed resources/verbs.
- Discovery, config, and LoadBalancer are enabled only when actually used.
- Readiness reflects readiness of the active profile.
- Liveness does not turn transient dependency errors into a restart storm.
- Logs state only safe profile and config source details.
- Local, unit, and Kubernetes tests are cleanly separated.
- Post-rollout checks confirm every replica adopted the new profile.

## 20. Self-Check

1. Why does `SPRING_PROFILES_ACTIVE=kubernetes` not prove by itself that a process is inside a cluster?
2. Which signals suggest a Pod is running on Kubernetes, and what are each signal's limitations?
3. When should the Deployment set the profile explicitly instead of letting the app guess?
4. Why can a Pod have a ServiceAccount token yet still receive a `403` error?
5. Why can an `optional` ConfigMap be dangerous in production?
6. If the Kubernetes profile enables ConfigMap API integration, which permissions should be reviewed?
7. What metadata does the Downward API provide and why does it not replace discovery?
8. When is local fallback reasonable, and when does it mask deployment errors?
9. What should readiness reflect if the `kubernetes` profile requires mandatory configuration?
10. What evidence shows that an application both selected the right profile and read from the right configuration source?

Environment detection and profile activation should be designed as a contract across the image, manifests, and application. Use explicit profiles to clarify deployment intent, use controlled auto-detection to support rather than replace that decision, and verify configuration, RBAC, DNS, discovery, and Pod health independently. When the `kubernetes` profile enables only genuinely needed integrations, Spring Cloud Kubernetes applications are easier to run locally, easier to diagnose, and safer in clusters.
