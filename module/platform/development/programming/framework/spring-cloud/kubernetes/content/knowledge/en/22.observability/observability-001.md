# Logging Application Name, Namespace, Pod, and Deployment Version

In the **Observability** chapter of the **SPRING_CLOUD_KUBERNETES** module, a log line needs to help operators answer immediately: which application produced the event, in which namespace, from which Pod, and running which deployment version. This information is especially useful when multiple replicas handle requests concurrently or when two versions coexist during a rolling update.

A message like `Cannot discover inventory service` is not enough to determine the scope of an error. Knowing that it came from `order-api`, namespace `shop`, Pod `order-api-7b8c6d9f54-k2m9q`, version `1.4.2`, lets you accurately cross-reference the `DiscoveryClient` configuration, RBAC permissions, and related deployment changes.

This lesson uses **Spring Boot 3.5.x**, Java 17 or later, and Spring Boot's default logging system with Logback. The application can integrate Spring Cloud Kubernetes 3.3.x according to the project's compatible BOM. The approach to obtaining the four identifying fields in this lesson does not require the application to call the Kubernetes API directly.

After this lesson, you will be able to:

- Choose reliable sources for the application name, namespace, Pod, and version.
- Pass Pod metadata into the container using the Downward API.
- Include metadata in each JSON log event through Spring Boot configuration.
- Distinguish between application version, Pod identifier, rollout revision, and configuration revision.
- Inspect logs when multiple replicas or versions are running without exposing Secrets.

## 1. Four Identifying Fields Serving Four Different Questions

Proposed minimal schema for this lesson:

| Log Field | Example | Question Answered | Source Used in This Lesson |
| --- | --- | --- | --- |
| `application_name` | `order-api` | Which logical service generated the event? | `spring.application.name`, passed from the application name label |
| `k8s_namespace` | `shop` | Which deployment scope does the instance belong to? | Downward API: `metadata.namespace` |
| `k8s_pod_name` | `order-api-7b8c6d9f54-k2m9q` | Which replica generated the event? | Downward API: `metadata.name` |
| `app_version` | `1.4.2` | What application version is declared for this Pod? | Label `app.kubernetes.io/version` on the Pod |
| `k8s_pod_uid` | `6e3265db-...` | Is this the exact same Pod object? | Downward API: `metadata.uid`, added when needed |

The first four fields are the core focus of this lesson; the UID is supplementary information to distinguish a Pod that was deleted and recreated with the same name. In systems with multiple clusters or multiple containers in a Pod, `cluster_name` and `container_name` can be added according to your log collection contract.

The underscore field names here are an **illustrative schema for this lesson**, not mandatory Kubernetes or OpenTelemetry names. If your organization already uses ECS or another schema, map once to that schema and use it consistently across the entire pipeline.

### 1.1. Application Name Must Be Stable Across Replicas

`application_name` should be `order-api`, not the Pod name. That way you can search for all events of the same service even when a Deployment replaces Pods or scales the number of replicas.

The Kubernetes Service name, Deployment name, and `spring.application.name` can differ. If you intentionally use the same name, standardize it in your deployment pipeline; do not assume Spring automatically synchronizes all three values.

### 1.2. Namespace Needs to Come from the Running Pod

Do not hardcode `default` for every environment. The same application name can exist across multiple namespaces. Combining the application name with the namespace helps avoid mixing logs between testing, staging, and production environments.

The namespace also does not prove the business environment on its own. If you need a `deployment_environment` field, pass it separately according to your organization's conventions instead of inferring it from the namespace name.

### 1.3. Pod Name Is Not Software Version

The suffix in a Pod name managed by a Deployment is not the application's SemVer. Nor is `pod-template-hash` an application version or Git commit by any default contract.

A container restart within the same Pod can keep the Pod's name and UID unchanged. Therefore, when investigating restarts, combine timestamps, restart count, and previous container logs; do not infer that one UID equals a single JVM execution.

## 2. Keeping the Identity Data Flow Simple

In this lesson, the data sources are arranged as follows:

```text
Release pipeline
  ├─ selects a verified image
  └─ sets application name and version labels in the Pod template
                         │
                         v
                Kubernetes creates Pod
                         │
             Downward API provides metadata
                         │
                         v
       Container environment variables at startup
                         │
                         v
          Spring Boot configures JSON logger
                         │
                         v
       stdout → log collector → query backend
```

The advantage of this flow is that identifying metadata does not have to wait for the `ApplicationContext` to finish initializing, does not need to query the API server on every log event, and does not depend on whether discovery is working.

The Downward API allows injecting Pod fields such as name, namespace, UID, and a specific label into the container. This is a built-in Kubernetes capability; the application does not need a Kubernetes Java client just to read injected values. See [Kubernetes: Downward API](https://kubernetes.io/docs/concepts/workloads/pods/downward-api/).

Because the application makes no API requests to fetch those fields, you do not need to grant `get/list/watch pods` permissions for this log identification purpose. Other features such as `DiscoveryClient`, loading ConfigMaps/Secrets via the API, or Configuration Watcher still require RBAC evaluation based on their actual functionality and client.

## 3. Declaring Labels Properly on the Pod Template

Kubernetes has a set of recommended labels, where `app.kubernetes.io/name` represents the application name and `app.kubernetes.io/version` represents the application version. Labels are values supplied by the deployer; Kubernetes does not automatically verify that they match the image contents. See [Kubernetes: Recommended Labels](https://kubernetes.io/docs/concepts/overview/working-with-objects/common-labels/).

The Deployment example below uses labels as the source for name and version:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: order-api
  namespace: shop
  labels:
    app.kubernetes.io/name: order-api
    app.kubernetes.io/version: "1.4.2"
spec:
  replicas: 2
  selector:
    matchLabels:
      app.kubernetes.io/name: order-api
  template:
    metadata:
      labels:
        app.kubernetes.io/name: order-api
        app.kubernetes.io/version: "1.4.2"
    spec:
      containers:
        - name: app
          image: registry.example.com/learning/order-api:1.4.2
          ports:
            - name: http
              containerPort: 8080
          env:
            - name: SPRING_APPLICATION_NAME
              valueFrom:
                fieldRef:
                  fieldPath: metadata.labels['app.kubernetes.io/name']
            - name: APP_VERSION
              valueFrom:
                fieldRef:
                  fieldPath: metadata.labels['app.kubernetes.io/version']
            - name: K8S_NAMESPACE
              valueFrom:
                fieldRef:
                  fieldPath: metadata.namespace
            - name: K8S_POD_NAME
              valueFrom:
                fieldRef:
                  fieldPath: metadata.name
            - name: K8S_POD_UID
              valueFrom:
                fieldRef:
                  fieldPath: metadata.uid
```

This is an illustrative example; replace the image with a real application image and prepare the `shop` namespace before applying. Workload resource, probe, and security configurations must follow your project's deployment requirements.

Points to read carefully:

- `fieldRef` references **Pod** metadata, not Deployment metadata.
- Placing labels only in the Deployment's `metadata.labels` will not suffice for this example. The labels must be present in `spec.template.metadata.labels` so that the Pod receives them.
- `SPRING_APPLICATION_NAME` is the environment variable name that Spring Boot maps to `spring.application.name`.
- `APP_VERSION`, `K8S_NAMESPACE`, `K8S_POD_NAME`, and `K8S_POD_UID` are names defined by convention in this lesson. Kubernetes does not create them automatically if you have not declared them.
- The selector keeps the application name stable; the version is placed on the Pod template but is not included in the example's selector.

Exposing name and namespace via `env.valueFrom.fieldRef` is illustrated in [Kubernetes: Expose Pod Information Through Environment Variables](https://kubernetes.io/docs/tasks/inject-data-application/environment-variable-expose-pod-information/).

Do not construct a Pod name by concatenating the Deployment name with a guessed suffix. Also do not rely on assuming `HOSTNAME` always equals the Pod name across every configuration style. The Downward API directly expresses the intent to read `metadata.name`.

## 4. Adding Metadata to Spring Boot JSON Logs

With Spring Boot 3.5 and the default Logback configuration, you can use `application.yml` as follows:

```yaml
spring:
  application:
    name: "${SPRING_APPLICATION_NAME:order-api}"
  main:
    banner-mode: "off"

logging:
  structured:
    format:
      console: logstash
    json:
      add:
        "[application_name]": "${spring.application.name}"
        "[k8s_namespace]": "${K8S_NAMESPACE:local}"
        "[k8s_pod_name]": "${K8S_POD_NAME:local-process}"
        "[app_version]": "${APP_VERSION:local}"
        "[k8s_pod_uid]": "${K8S_POD_UID:local}"
```

`logging.structured.format.console=logstash` selects JSON for the console. The `logging.structured.json.add` group appends static fields to events written by this formatter. The corresponding properties are documented in [Spring Boot: Common Application Properties](https://docs.spring.io/spring-boot/3.5/appendix/application-properties/index.html).

Map keys are written as `"[application_name]"` instead of `application_name` to preserve underscores when Spring Boot binds the configuration. The square brackets belong to the configuration syntax and do not appear in the output JSON field names. In YAML, keep the quotes around bracketed keys. Map key preservation rules are described in [Spring Boot: Binding Maps](https://docs.spring.io/spring-boot/3.5/reference/features/external-config.html#features.external-config.typesafe-configuration-properties.relaxed-binding.maps).

The example intentionally uses flat field names so learners can easily inspect the output and avoid confusing dots in field names with nested JSON objects. `logstash` here is a format; the application does not need to connect directly to a Logstash process to write JSON.

The `local` and `local-process` values allow running on a developer machine when Kubernetes environment variables are absent. In a real Kubernetes environment, seeing these values should be treated as a signal to inspect the manifest or pipeline. Do not let default values mask missing production metadata.

Disabling the banner keeps the console output managed by Spring Boot focused on log events. It does not convert arbitrary `System.out.println` calls, entrypoint script output, or JVM errors occurring before logging initializes into JSON.

### 4.1. Place Configuration Where the Logger Reads It at Startup

Place foundational logging configuration in configuration loaded early, such as `application.yml` packaged with the application, and read identifying values from environment variables. Do not wait until `@PostConstruct` to modify the pattern or add metadata for events that have already occurred.

If the application uses a custom `logback-spring.xml`, simply adding the properties above does not guarantee that a custom appender will switch its encoder. You must verify that the appender uses Spring Boot's corresponding structured formatter/encoder. This guidance and limitation are noted in [Spring Boot: Structured Logging](https://docs.spring.io/spring-boot/3.5/reference/features/logging.html#features.logging.structured).

Do not assemble JSON manually via string concatenation like `"{\"message\":\"" + message + "\"}"`. Quotes, newlines, or exceptions can corrupt the record. Let the JSON formatter handle escaping and serialization.

### 4.2. An Expected Log Record

The output below is abbreviated and line-wrapped for readability. In the real console, each JSON event should be emitted as a single-line record:

```json
{
  "@timestamp": "2026-11-24T03:15:20.104Z",
  "level": "INFO",
  "logger_name": "example.observability.DeploymentIdentityLog",
  "thread_name": "main",
  "message": "Deployment identity is available",
  "event": "deployment_identity",
  "application_name": "order-api",
  "k8s_namespace": "shop",
  "k8s_pod_name": "order-api-7b8c6d9f54-k2m9q",
  "app_version": "1.4.2",
  "k8s_pod_uid": "6e3265db-731d-4e99-a30e-4f7ff7be5a83"
}
```

Several other formatter fields may appear beyond the abbreviated fields above. In particular, `@version` from the Logstash format, if present, is log format metadata; do not confuse it with the application's `app_version`.

## 5. Logging Business Events Without Repeating Metadata Everywhere

Once the formatter adds static metadata, Java code only needs to log the event content. Example of a component emitting an identity event when Spring executes its runners:

```java
package example.observability;

import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.boot.ApplicationArguments;
import org.springframework.boot.ApplicationRunner;
import org.springframework.stereotype.Component;

@Component
public final class DeploymentIdentityLog implements ApplicationRunner {

    private static final Logger log =
            LoggerFactory.getLogger(DeploymentIdentityLog.class);

    @Override
    public void run(ApplicationArguments args) {
        log.atInfo()
                .addKeyValue("event", "deployment_identity")
                .log("Deployment identity is available");
    }
}
```

This class is placed within the application's component scan scope. The event indicates that the runner executed and helps verify metadata; it is not proof that every dependency is healthy or that all other runners have completed.

SLF4J 2 supports the fluent API and key-value pairs for events, as described in the [SLF4J User Manual](https://www.slf4j.org/manual.html). With a compatible JSON formatter, using a stable `event` field makes querying easier than parsing message sentences again.

HTTP, scheduler, or listener logs going through the same appender also receive static metadata from the configuration. There is no need to manually add `application_name` and `k8s_pod_name` to every `log.info(...)` call.

Avoid using fixed identifying field names as arbitrary key-values from user input. For example, request headers must never be allowed to overwrite `k8s_namespace` or `app_version`; their source must be controlled deployment metadata.

## 6. Why Not Put Static Metadata into MDC Once on the Main Thread?

An error-prone approach is calling:

```java
MDC.put("k8s_pod_name", podName);
```

once when the application starts and expecting every thread to have that value. With Logback, MDC is bound to thread context; HTTP handler threads, thread pools, schedulers, or asynchronous tasks do not automatically share the entire MDC of the main thread. See [Logback: Mapped Diagnostic Context](https://logback.qos.ch/manual/mdc.html).

Therefore, this lesson divides context into two categories:

| Context Type | Examples | How to Include in Logs |
| --- | --- | --- |
| Fixed for a process/container | Application name, namespace, Pod, version | Formatter configuration or static enrichment mechanism |
| Per request or task | Request ID, trace ID, operation code | Context propagation/MDC mechanism matching the execution model |

If using MDC for requests, establish and clean up the context according to the request lifecycle, and propagate context across asynchronous boundaries according to the framework in use. In reactive applications, do not assume a request is tied to a single thread.

This lesson does not ask you to write a filter just to repeat static metadata. Nor does a trace ID replace the Pod name or version: a trace describes the path of work, whereas deployment fields identify which instance handled it.

## 7. Deployment Version Must Have a Clear Source and Meaning

In the example, `app_version` is understood as **the application version declared by the pipeline for the Pod**, taken from the label. For this field to be reliable, the pipeline must ensure the label and artifact are released together.

| Value | How Should It Be Understood? | What Should Not Be Inferred |
| --- | --- | --- |
| `app.kubernetes.io/version` | Application version declared by the deployer | That Kubernetes verified the code inside the image |
| Image tag `1.4.2` | Image reference name by registry/pipeline convention | That tag contents are immutable in every registry |
| Image digest | Content identifier of the image by digest | That it is automatically available via every Downward API field |
| Build version or Git commit | Artifact trace generated at build time | That it always matches the label if the pipeline is misconfigured |
| Deployment revision | Change milestone managed by the Deployment mechanism | That it is the software version or Git commit |
| `config_revision` | Applied application configuration revision | That it is the running image version |

### 7.1. Synchronizing Versions in the Pipeline

A release process should take a single determined release source and produce both the image reference and the version label consistently. In deployments requiring exact reproducibility, referencing images by digest reduces the ambiguity of mutable tags.

If you need to log both the actual build version and the declared version, use two different fields, such as `build_version` and `app_version`. When they do not match, investigate the pipeline or artifact; do not silently overwrite one value with the other.

Do not read the version from the Pod name, PID, or startup time. Those data describe the instance and runtime moment, not the software contents.

### 7.2. Do Not Turn Version into a Fixed Selector

In the example, `spec.selector.matchLabels` contains only the application name; the Pod template adds the version for querying and identification. Each time the version changes, you do not need to modify the Deployment's fixed selector.

Rolling updates are triggered by changes to the Pod template, not merely by editing labels on the Deployment's outermost metadata. Update the image and Pod template metadata together in the same release change. You can verify this mechanism in [Kubernetes: Deployments](https://kubernetes.io/docs/concepts/workloads/controllers/deployment/).

### 7.3. Environment Variables Are Not Continuously Updated Metadata

Values injected into a container's environment are not a subscription watching label changes. Editing a running Pod's label does not cause the JVM to pick up a new `APP_VERSION`. For release identity, keeping the value fixed per process is the appropriate choice.

If you want to run a new version, release a new image and new Pods through the rollout flow. Changing the version label on a Pod still running old code can falsify information in the log collection system, especially when the collector also reads the Pod's current labels.

## 8. Connection to Spring Cloud Kubernetes Features

### 8.1. DiscoveryClient and Spring Cloud LoadBalancer

When `DiscoveryClient` cannot find a service or a call via LoadBalancer fails, the log should identify the **calling application and Pod** using the four foundational fields. The target service name should be in a separate field such as `target_service`.

Illustrative convention for an error event:

```json
{
  "event": "downstream_call_failed",
  "application_name": "order-api",
  "k8s_namespace": "shop",
  "k8s_pod_name": "order-api-7b8c6d9f54-k2m9q",
  "app_version": "1.4.2",
  "target_service": "inventory-service",
  "failure_kind": "NO_AVAILABLE_INSTANCE"
}
```

This is an illustrative set of business fields, not an error schema automatically generated by every client. Avoid changing `application_name` to the downstream service name, as doing so loses which application actually emitted the log.

### 8.2. ConfigMap, Secret, and Configuration Watcher

An application can keep the same `1.4.2` image while applying a new configuration. Do not change `app_version` to the ConfigMap version. When you need to track reloads, log a separate event after applying successfully:

```java
log.atInfo()
        .addKeyValue("event", "config_applied")
        .addKeyValue("config_revision", "rules-2026-11-24-02")
        .log("Validated configuration was applied");
```

This snippet belongs in the application's configuration-handling code, at the point where the data has been validated and applied. `config_revision` is a configuration version identifier managed by the application's workflow; the example does not treat it as an automatic feature of Configuration Watcher.

Logs from the watcher and logs from the notified application are two different sources. The watcher's metadata must identify the watcher itself. To know whether target instances have updated their configuration, look for the successful application event from the specific application Pod; a successfully sent notification does not prove every Pod is using the new version.

Do not use the `config_applied` event to print Secret values, tokens, passwords, or the entire Spring Environment. What needs to be recorded is which configuration was applied, the outcome, and on which instance.

### 8.3. Pod Information in Actuator Does Not Automatically Become Log Metadata

Spring Cloud Kubernetes can provide Pod information for its own features, but that does not mean the console appender automatically gets all fields according to this lesson's schema. Log enrichment still needs explicit configuration in the application or collector.

Do not enable discovery, the watcher, or grant Pod read permissions via the API solely to add the namespace to logs. Choose Spring Cloud Kubernetes features according to business and deployment needs; use the Downward API for this simple identification requirement.

## 9. Responsibilities of the Application and the Log Collection System

The application in this lesson writes JSON to the console. The container runtime and Kubernetes logging mechanism handle the `stdout`/`stderr` streams; the collection system can read and forward them to centralized storage. The architecture and how to view logs are described in [Kubernetes: Logging Architecture](https://kubernetes.io/docs/concepts/cluster-administration/logging/).

A collection pipeline should clearly specify:

1. Does it parse the application's JSON into queryable fields or store the raw string in `message`?
2. Do the collector's metadata and the application's metadata use the same field names or is there a mapping step?
3. When two sources have different values, which value is kept and are conflicts detected?
4. Is the application's event timestamp preserved, or only the log ingestion timestamp?
5. Are logs retained long enough after a Pod is deleted to investigate rollouts or restarts?

For example, the application writes `k8s_pod_name`, while the collector writes `kubernetes.pod.name`. The two fields may represent the same fact and should not be interpreted as two different Pods. Choose a target schema and map deliberately.

Keep the JSON payload valid before the collector receives it. Do not prepend a text prefix before the JSON object in the appender and expect the parser to still treat the whole line as JSON. If a log-viewing tool adds a prefix to distinguish sources, that is a display format of the tool; distinguish it from the container's original payload.

Pod names and Pod UIDs take on many distinct values over time. You can store them for investigation, but do not automatically turn every field into an indexed label or time-series label. Indexing, cardinality, and retention policies must fit the backend in use.

## 10. Verifying Metadata Locally and in Kubernetes

The commands below are hands-on guidance for the learner's environment. Replace `POD_NAME` with a real Pod name; no additional write permissions are required for the application's service account.

### 10.1. Checking Formatting on a Developer Machine

When running locally without Kubernetes environment variables, an event passing through the formatter should contain:

```text
application_name = order-api
k8s_namespace    = local
k8s_pod_name     = local-process
app_version     = local
```

If you see the literal `${K8S_NAMESPACE:local}` in the logs, check the configuration loading path and placeholders. If the logs are still plain text, check the Spring Boot version, property keys, and any custom appender; do not merely conclude that the JSON collector is broken.

### 10.2. Cross-Checking Logs Against the Pod Itself

In PowerShell or a terminal with `kubectl`, run:

```powershell
kubectl -n shop get pods -l app.kubernetes.io/name=order-api --show-labels

kubectl -n shop get pod POD_NAME -o yaml

kubectl -n shop logs POD_NAME -c app --tail=50
```

From the Pod information, cross-check `metadata.name`, `metadata.namespace`, `metadata.uid`, and the `app.kubernetes.io/version` label against the JSON. When you only need to read metadata, avoid copying the entire YAML containing unnecessary details into reports or public channels.

If a previous container has terminated and its logs are still retained, check:

```powershell
kubectl -n shop logs POD_NAME -c app --previous --tail=50
```

`--previous` retrieves logs from the previous container run in that Pod, not a command to view the entire history of all Pods ever replaced by the Deployment. Centralized logging is still needed to trace events after a Pod has been deleted.

### 10.3. Verifying Rolling Updates and Multiple Replicas

In a test environment, deploy version `1.4.3` by updating the image along with the version label in the Pod template according to the release workflow. During the transition, the expected state is:

| Pod Group | `application_name` | `k8s_namespace` | `k8s_pod_name` | `app_version` |
| --- | --- | --- | --- | --- |
| Old Pod | `order-api` | `shop` | Old Pod name | `1.4.2` |
| New Pod | `order-api` | `shop` | New Pod name | `1.4.3` |

Having two versions appear together in logs during this phase is normal. Querying by application name alone will mix both groups; to find new post-release errors, filter by time range, namespace, and `app_version`.

You can view logs of Pods currently matching the label:

```powershell
kubectl -n shop logs -l app.kubernetes.io/name=order-api -c app --since=10m --tail=100
```

Combined output does not replace inspecting individual Pods when suspecting a faulty replica. Log retention time and currently existing Pods limit the results of `kubectl logs`.

### 10.4. Output Verification Matrix

| Scenario | Expected Result |
| --- | --- |
| Two replicas on the same version | Same application name, namespace, version; different Pod name/UID |
| Same application in two namespaces | Same `application_name`; `k8s_namespace` clearly distinguishes them |
| Logs from requests or schedulers | Still have complete static metadata even though the thread is not `main` |
| Rolling update | Each Pod retains the exact version declared for the release it runs |
| Missing version label in Pod template | Detect missing/empty or incorrect metadata; fix the pipeline |
| Container restart in the same Pod | May keep Pod name and UID; distinguish via timestamps and `--previous` logs |
| Successful ConfigMap reload | `app_version` stays unchanged; separate `config_revision` reflects the applied revision |
| Collector adds metadata | No conflicts or mutual overwrites outside defined policy |

Default placeholders handle cases where a property is not found; do not assume they validate against empty strings, malformed formats, or wrong content. The pipeline and deployment checks need to catch those cases.

## 11. Common Pitfalls and How to Fix Them

| Symptom | Possible Cause | How to Fix |
| --- | --- | --- |
| Namespace is always `default` | Value is hardcoded instead of read from the Pod | Use `metadata.namespace` and cross-check against the real Pod |
| Missing or wrong `APP_VERSION` | Label is only on the Deployment, not on the Pod template | Put the label in `spec.template.metadata.labels` |
| Main logs have metadata but HTTP logs lack it | MDC was only set on the startup thread | Move static metadata into the formatter or shared enrichment mechanism |
| Logged version differs from artifact | Pipeline updates label and image inconsistently | Check the release source, actual image, and build metadata |
| Every Pod has the same name in logs | Pod name was hardcoded or confused with Deployment name | Read `metadata.name` via the Downward API |
| Editing label does not change process logs | Confusing container environment with a live-update mechanism | Keep release metadata immutable; roll out new Pods on release |
| Seeing `@version=1` and thinking version 1 is running | Confusing Logstash format version with application version | Query the separate `app_version` field |
| Each line is a JSON string nested inside another JSON | Collector or formatter serialized an extra time | Identify where parsing and serialization happen, remove duplicate wrapping |
| JSON log breaks on messages with quotes | Manual string concatenation to build JSON | Use a JSON formatter/encoder |
| Seeing watcher Pod in logs and mistaking it for app Pod | Not distinguishing emitter from notification target | Keep emitter's application/Pod name, use a separate target field |

An identifying metadata set is only useful when the data source is trustworthy, field names are consistent, and values travel with the right events. For Spring applications on Kubernetes, obtaining information from the Pod via the Downward API and adding it to the formatter from startup establishes a clear foundation for investigating discovery, RBAC, configuration updates, and issues across deployment versions.
