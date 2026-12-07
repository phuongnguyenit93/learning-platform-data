# Autodiscovery with Annotations and DatadogInstrumentation When Supported

## 1. Learning Objectives

Pods can be recreated, change IPs, or move to another node. A check config file with a hardcoded old IP quickly breaks. Autodiscovery attaches observation configuration templates to a workload/container, then resolves real values as the environment changes.

On Kubernetes, annotations are one way to express configuration templates. With supported version combinations, `DatadogInstrumentation` provides a structured custom resource to manage checks and logs by target. Choose between the two alongside ownership, configuration lifecycle, and cluster capabilities.

After this lesson, you will be able to:

- Describe the chain of discovery, template resolution, scheduling, execution, and delivery.
- Write a v2 annotation on the right Pod/container and distinguish it from a logs annotation.
- Use host/port template variables without confusing the Agent's network with the application's.
- Verify CRD/controller prerequisites before using `DatadogInstrumentation`.
- Write a CR for per-workload checks/logs and understand schema differences from annotations.
- Investigate precedence, credentials, network, and cases where config is valid yet data is missing.

Examples are limited to integration checks and logs. The same custom resource may include additional fields for other features in newer versions; do not assume every feature shares the same requirements or application lifecycle.

## 2. What Does Autodiscovery Automate?

Autodiscovery does not automatically know every application protocol. It combines information about a running object with a matching configuration template to generate a concrete check configuration.

Model example:

```text
Container named cache appears.
Config template specifies integration redisdb.
Host variable resolves to the appropriate address.
A check instance is scheduled on the responsible Agent.
Check connects to Redis and collects data.
```

The Agent watches the dynamic environment, matches, and resolves templates according to source capabilities. As containers change, corresponding configs are managed along that lifecycle. [Basic Agent Autodiscovery](https://docs.datadoghq.com/getting_started/containers/autodiscovery/).

The integration still needs available code, a valid endpoint, and target access permissions. An annotation does not install third-party packages, open firewalls, or make an application expose a metrics endpoint.

## 3. Five Steps Needing Evidence

```mermaid
flowchart LR
    A[Workload and config source] --> B[Discovery or target validation]
    B --> C[Resolve template and metadata]
    C --> D[Scheduling or dispatch to executor]
    D --> E[Integration or log collection executes]
    E --> F[Data reaches Datadog]
```

Distinct states:

| Evidence | What It Confirms | What It Does Not Confirm |
|---|---|---|
| Kubernetes object exists | API accepted manifest | Agent read or applied it |
| Target valid | Mechanism points to workload/container | Target network reachable |
| Config resolved | Template produced concrete config | Check ran successfully |
| Check running | Executor received the job | Metrics/logs reached backend |
| Data received | Pipeline produces output | Tags, units, and coverage are all accurate |

Separating the steps prevents editing JSON when the real issue is a password, or rotating credentials before the Agent has even picked up the config.

## 4. Choosing Annotations or a Custom Resource

| Criterion | Pod Annotations | DatadogInstrumentation for Checks/Logs |
|---|---|---|
| Where config lives | Pod or Pod template metadata | Separate resource pointing to target |
| Representation | JSON embedded in annotation value | Structured YAML spec per CRD |
| Ownership | Usually accompanies application manifests | Can manage observability config separately |
| Changes app template | Yes if editing Pod template | No workload edit needed just to update checks/logs config per supported mechanism |
| Foundation prerequisites | Suitable Agent/provider and syntax | Compatible Agent/Cluster Agent, CRD, controller, RBAC, and versions |
| Verification | Pod annotation → Agent config → execution | CR status → Agent config → execution |

Do not pick the CR simply because its name is newer. If the cluster lacks support or ownership workflows are unclear, annotations may be the appropriate choice within verified scope.

Conversely, if embedded JSON makes checks/logs configs hard to track and infrastructure supports the CR, a separate resource can make review and validation clearer. Either way, maintain a single authoritative config source for the same target.

## 5. Prerequisites Before Configuring

Record:

```text
Kubernetes / Agent / Cluster Agent versions.
Helm chart or Operator and schema in use.
Whether the integration is included in the executor image.
Real workload name, namespace, and container name.
Target endpoint, port, and authentication method.
How the Agent receives metadata and configs.
Whether logs are enabled if configuring logs.
```

Some integrations require specific filesystem or process data, so having a container does not mean every check fits Autodiscovery. Community integrations may require an Agent image with extra code.

Check the integration's setup docs first: some endpoints must be enabled, accounts need read privileges, or certificates must be provided. Autodiscovery resolves dynamic configuration; it does not replace those prerequisites.

Start with a lab workload and mock data. You do not need cluster-wide collection enabled to prove a small config works.

## 6. Annotations v2: Key Points to Container Name

Annotation v2 uses the structure:

```text
ad.datadoghq.com/<CONTAINER_NAME>.checks
```

`<CONTAINER_NAME>` must match `spec.containers[].name`, not the Deployment, Pod, image, or logical service name. Inside the JSON payload, the integration name is the check name, such as `redisdb`.

Pod template fragment for a Deployment with a container named `cache`:

```yaml
spec:
  template:
    metadata:
      annotations:
        ad.datadoghq.com/cache.checks: |
          {
            "redisdb": {
              "init_config": {},
              "instances": [
                {
                  "host": "%%host%%",
                  "port": 6379,
                  "tags": ["env:lab", "service:cache-lab"]
                }
              ]
            }
          }
    spec:
      containers:
        - name: cache
          image: <REDIS_LAB_IMAGE>
          ports:
            - name: redis
              containerPort: 6379
```

Replace the image placeholder and embed into a complete lab workload. The example configures no authentication and is only for a restricted lab target; real environments require proper access controls.

AD annotations v2 are supported from Agent 7.36 per integration docs. On older versions, use a verified compatible method. [Kubernetes and Integrations](https://docs.datadoghq.com/containers/kubernetes/integrations/).

## 7. Direct Pod vs. Pod Template

If the workload is `kind: Pod`, annotations go in the Pod's `metadata.annotations`. If Pods are created by a Deployment or templated workload, config must reach the created Pods' metadata, such as `spec.template.metadata.annotations`.

An annotation placed only on the Deployment's top-level `metadata.annotations` does not automatically give the Pod that annotation. Inspect the live Pod object rather than reading only the parent manifest.

Modifying a Deployment's `spec.template` can trigger a rollout per Kubernetes behavior. Plan changes through the application management source and watch new/old Pods during that window.

If you edit an annotation on a controller-managed Pod directly, the change may be lost when the Pod is replaced. Do not treat a temporary Pod edit as durable configuration without updating the template or appropriate management method.

## 8. Two Syntax Layers

Kubernetes YAML holds an annotation value that is a JSON string. Both layers must be valid.

Common mistakes:

- JSON has trailing commas or single quotes like an object literal.
- YAML indentation puts the annotation at the wrong level.
- Helm templating alters values before reaching Kubernetes.
- Wrong integration name or malformed `instances` structure.
- Container name in key differs from the real name.

Kubernetes can accept an annotation string without knowing whether the embedded JSON is valid for the Agent. API acceptance does not replace checking Agent configuration.

With v1, multi-annotation array structures must match that version's schema. Do not mix part v1 and part v2 for the same config and expect the Agent to merge your intent.

Review values after rendering and on the live Pod. A template file in Git does not prove what the Agent finally sees.

## 9. Template Variables: Whose Host and Port?

| Variable | Meaning to Verify |
|---|---|
| `%%host%%` | Container/target IP per Autodiscovery context |
| `%%port%%` | Port chosen by source rules, not automatically the metrics port |
| `%%port_<NAME>%%` | Port with matching name when supported by platform |
| `%%kube_namespace%%` | Namespace from Kubernetes metadata |
| `%%kube_pod_name%%` | Pod name from source |

Datadog notes `%%port%%` picks the highest port in the numerically sorted list; if an app opens multiple ports, the result may differ from the port you want to collect. Use named ports or explicit values when appropriate and verify resolved config. [Autodiscovery Template Variables](https://docs.datadoghq.com/containers/guide/template_variables/).

`localhost` in a check is usually interpreted from where the check executes. If the Agent runs in another Pod, localhost does not point to the application. Host templating is neither a service-discovery port scanner nor a guarantee that NetworkPolicy allows access.

In a multi-container Pod sharing a network namespace, you still need the right container identity and port for the intended configuration/metadata.

## 10. Logs Annotation Is a Separate Path

Fragment on the same Pod metadata:

```yaml
annotations:
  ad.datadoghq.com/cache.logs: |
    [
      {
        "source": "redis",
        "service": "cache-lab"
      }
    ]
```

The `.logs` key differs from `.checks`; its content is a list of log configurations. It does not make a metrics integration run. The Logs Agent and log read sources must be enabled with appropriate permissions. [Kubernetes Log Collection](https://docs.datadoghq.com/containers/kubernetes/log/).

If using file logs, the configured path must be accessible to the Agent via proper sources/mounts, not merely inside the application's private filesystem. If using stdout/stderr, check how node/runtime collection is configured.

`service` in logs should match the service/env/version contract. Having the right source annotation is not enough for trace correlation if the app lacks trace context and pipelines fail to preserve identifiers.

## 11. When Is DatadogInstrumentation Available?

For checks/logs, Datadog guidance requires Agent and Cluster Agent 7.82+ with the CRD installed via Operator 1.29+ or Helm chart 3.236.0+. The controller is enabled by default in Operator 1.30+ or chart 3.241.0+; earlier combinations within the supported range require explicit enablement config. [Configure Autodiscovery with DatadogInstrumentation CRD](https://docs.datadoghq.com/containers/guide/configure-autodiscovery-with-the-datadoginstrumentation-crd/).

These are documented feature prerequisites, not a substitute for checking the live release. Having the CRD does not prove the controller is running; having the controller while the Agent is older may still fail to execute the flow properly.

Read commands can start with:

```sh
kubectl get crd datadoginstrumentations.datadoghq.com
kubectl explain datadoginstrumentation.spec
```

Do not hand-craft an approximate CRD just so the API accepts the manifest. Use compatible CRDs/controllers from the managed deployment source and verify RBAC plus Agent configuration.

## 12. Equivalent CR Example for a Workload

Suppose Deployment `cache-lab` and container `cache` exist in namespace `lab-observability`. A CR option for the same checks/logs target can be:

```yaml
apiVersion: datadoghq.com/v1alpha1
kind: DatadogInstrumentation
metadata:
  name: cache-lab-observation
  namespace: lab-observability
spec:
  targetRef:
    apiVersion: apps/v1
    kind: Deployment
    name: cache-lab
  config:
    checks:
      - integration: redisdb
        containerName: cache
        initConfig: {}
        checkTagCardinality: low
        instances:
          - host: "%%host%%"
            port: 6379
            tags:
              - env:lab
              - service:cache-lab
    logs:
      - containerName: cache
        source: redis
        service: cache-lab
```

This is an alternative to annotations for the same lab target, not a requirement to enable both simultaneously. Typed CR fields and integration payloads must match the installed schema; see [DatadogInstrumentation API types](https://pkg.go.dev/github.com/DataDog/datadog-operator/api/datadoghq/v1alpha1).

CR name, target workload name, and container name are three different values. Naming them similarly for convenience does not remove the need to target each layer accurately.

## 13. Reading Schemas at the Right Layer

| In Annotations | In Checks/Logs CR | Role |
|---|---|---|
| Container name in annotation key | `containerName` | Select container within target workload |
| Integration name as JSON key | `integration` | Select check code |
| `init_config` | `initConfig` | Initialization config at corresponding layer |
| `instances` | `instances` | Payload of integration instances |
| `.logs` annotation | `config.logs` | Log collection configuration |

Do not convert every snake_case key inside `instances` to camelCase out of habit. `instances` remains an integration-specific payload; the outer CR schema does not rename every field read by the integration.

Conversely, copying the raw annotation JSON as a string under `spec.config` will not create a valid CR either. Translate the structure to the schema and check server-side validation per lab workflow.

If targeting another workload type, verify it is supported in that version. Do not put an arbitrary custom controller kind into `targetRef` and expect the system to infer Pod templates like a Deployment.

## 14. Target Scope and Service Targets

Checks/logs CRs point to targets in the same namespace per feature docs. API version, kind, and name must be accurate. Those requirements distinguish workloads sharing a name across namespaces.

Targeting a Kubernetes Service has different semantics from targeting a workload: it can configure endpoint checks for the Service's endpoints per supported behavior. Do not add `containerName` as with a workload target when the Service target schema does not use that field.

Understand the units:

```text
Workload/container target: configured per matching container.
Service endpoint target: observes each endpoint via endpoint checks.
Cluster check to a shared address: a different logical target.
```

Do not assume a Service target only calls one shared ClusterIP. Nor assume every Service has Pod-backed endpoints; cases without Pod association must be checked under conversion/assignment rules.

Pick the target type matching the measurement question and verify the real executor, not just the easiest address to find.

## 15. Same Instrumentation Name, Different APM Lifecycle

This lesson uses `DatadogInstrumentation` to configure checks/logs. On newer combinations, the CR can also configure APM Single Step Instrumentation through a separate section.

APM features have different requirements and application timing: current docs note configuration applies to newly created Pods, so existing workloads need an appropriate restart to pick up changes. Do not apply "updating checks/logs requires no application rollout" to every APM field. [Single Step APM Instrumentation on Kubernetes](https://docs.datadoghq.com/tracing/trace_collection/single-step-apm/kubernetes/).

Similarly, Autodiscovery running a Redis integration does not automatically produce distributed traces for every application calling Redis. Traces require application instrumentation per runtime and submission path.

The resource name does not dictate what data types you already have. Check the exact spec section used and the actual output of each feature.

## 16. Precedence and Duplicate Config Sources

Per current Autodiscovery guidance, Pod annotations take precedence over `DatadogInstrumentation`; the CR takes precedence over static/auto-configuration within that mechanism's scope. Active annotations are not automatically overridden by a CR just because the CR is newer.

Therefore, when testing a CR and results still reflect old settings, check for remaining annotations on Pods and templates. Also check auto-configuration or mounted configs as applicable.

A migration plan should record:

```text
Current source and target.
Desired config in the CR.
Which annotations still hold precedence.
When to remove old source and rollout impact if editing templates.
Evidence the new source is active.
How to revert via management source.
```

Do not create multiple competing CRs for the same target to split ownership arbitrarily. Check validation/single-resource rules per target in your version. If multiple checks are needed, organize them within supported structures instead of creating conflicts.

## 17. Credentials and Template Environment

Never put real passwords/tokens into annotations or CRs because they are Kubernetes objects readable by multiple roles. Use secret mechanisms supported by the integration and deployment method.

An important detail: `%%env_<ENV_VAR>%%` variables are resolved from the environment seen by the Agent process. Putting a password only in the application container does not prove a check running on an Agent/runner sees that value.

Before using a secret, determine:

- Which component resolves or uses the credential?
- Does the check run on the node Agent or a runner?
- Do secrets/certificates reach the right executor?
- Does template/log output redact data during diagnostics?
- Does changing a secret require reload/restart under that mechanism?

Do not inject all application environment variables into the Agent just to supply one credential. Provide only required data and verify integration query permissions on the target.

## 18. Network and Filesystem Remain Separate Prerequisites

A valid resolved host/port does not guarantee a successful connection. Route, NetworkPolicy, listener, TLS, and authentication per integration are still required.

If an integration requires local files or executables, the executor must see that source with proper permissions. A CR or annotation only describes configuration; it does not mount the application filesystem into the Agent.

For file logs, also verify rotation and symlinks. A path readable initially may no longer point to the same object after the application rotates files.

"Connection refused" differs from "permission denied" and from "invalid configuration." Classify before fixing. Do not change a template host to `localhost` just because `localhost` works from a shell inside the application Pod; the check may execute from elsewhere.

## 19. Verifying Annotations and CR Step by Step

Replace placeholders with real namespace/Pod/container names:

```sh
kubectl -n <WORKLOAD_NS> get pod <APP_POD> -o yaml

kubectl -n <WORKLOAD_NS> describe datadoginstrumentation <CR_NAME>

kubectl -n <AGENT_NS> exec <NODE_AGENT_POD> -c <AGENT_CONTAINER> -- agent configcheck

kubectl -n <AGENT_NS> exec <NODE_AGENT_POD> -c <AGENT_CONTAINER> -- agent status
```

Use the CR command only when the environment has that CRD and resource. Output may include sensitive metadata or config, so retain only needed redacted portions.

CR status reports acceptance by the controller. Continue checking the check on the executor, source/provider, resolved host/port, run counts, and errors. Only then inspect metrics/logs and tags in the backend.

A CR provider/source entry helps prove the Agent is using the intended resource; do not infer solely from matching integration names. Watch for the new source after switching and account for delayed data arrival.

## 20. Extended Example with OpenMetrics

If the lab application has a `/metrics` endpoint, the container declares named port `metrics`, and the integration supports the corresponding config, the instance section can keep a narrow scope:

```yaml
openmetrics_endpoint: "http://%%host%%:%%port_metrics%%/metrics"
namespace: lab.checkout
metrics:
  - lab_queue_depth: queue.depth
```

This is an instance payload for OpenMetrics; place it in the appropriate annotation/CR structure and ensure the source metric actually exists. It does not make the application export metrics on its own.

Metric selection and namespace config must follow integration semantics. Do not start with a regex capturing every metric if you only need one gauge for verification; endpoint labels can create high dimensions and data volume. [Kubernetes Prometheus and OpenMetrics Collection](https://docs.datadoghq.com/containers/kubernetes/prometheus/).

Do not confuse the metrics namespace prefix with a Kubernetes namespace. One prefixes metric names; the other scopes Kubernetes resources.

## 21. Troubleshooting Table

| Symptom | Where to Check |
|---|---|
| Pod has annotation but no config | Right metadata level, container name, JSON, and discovery/provider |
| Integration not found | Check name, package inside executor image, and version |
| Wrong host/port | Template variables, named ports, and resolved config |
| Logs present but no metrics | `.logs` and `.checks` are separate configs/pipelines |
| API rejects CR | CRD, API version, schema, and action permissions |
| CR exists but does not reconcile | Controller, Agent/Cluster Agent version, RBAC, and enable config |
| Invalid CR target | Namespace, kind/apiVersion/name, and target support |
| CR accepted yet check errors | Executor, credentials, network, file access, and integration config |
| Edited CR but config unchanged | Higher-priority annotations, duplicate sources, and unrefreshed config/data |
| Only some replicas report data | Old/new Pods, node coverage, filters, and locality |
| Lost after reschedule | Config attached to ephemeral Pod, missing template, or slow metadata |
| Too many series/logs | Metric scope, labels/tags, auto-config, and duplicate collection |

The table guides investigation rather than giving guaranteed conclusions. Find the first broken step in discovery → resolve → execute → delivery.

## 22. Lab Exercise and Recording Template

Use a lab workload with container `cache` and a known endpoint. Pick one method per phase, taking care that higher-precedence annotations do not silently mask CR results.

1. With annotations, place config on the Pod template and verify live Pods receive the right values.
2. Confirm template resolution, integration execution, and data arriving with the right tags.
3. Deliberately alter the container name in a separate lab copy to observe matching failure, then restore it.
4. If your version stack supports the CR, verify CRD/controller/versions first.
5. Migrate to the CR resource per plan, handle old annotations, and observe the live config source.
6. Change a non-sensitive check setting in the CR, verify new config and data; note whether Pod lifecycle changed.
7. Perform a controlled reschedule/rollout to observe identity and template continuity.
8. Remove unused lab configuration through the management source; check whether any default auto-config reappears.

Recording template:

```text
Integration/logs goal:
Workload namespace / kind / name:
Container name and image:
Agent / Cluster Agent / chart or Operator versions:

Method annotations or CR:
CRD/controller/target support if used:
Config source and precedence:
Template variables and resolved values:
Integration code and executor:
Required credentials/network/filesystem:

Evidence:
Actual Object/Pod metadata:
Controller accepted if applicable:
Agent config source:
Check execution or log tailing:
Backend data and tags:
Resources/cardinality:
Rollout/reschedule and limits:
How to update or remove config:
```

Do not mark complete solely because a manifest applied. Evidence must reach the executor and final data.

## 23. Self-Check Questions

1. What does Autodiscovery automate, and which access prerequisites does it not open on its own?
2. How does the container name in the annotation key differ from the integration name inside JSON?
3. How do Deployment metadata and Pod template metadata differ for Autodiscovery?
4. Why does Kubernetes API accepting an annotation not prove the JSON is valid for the Agent?
5. How does `%%host%%` differ from `localhost` from the executor's perspective?
6. Why might `%%port%%` not pick the metrics port you want?
7. Does `.logs` automatically produce integration metrics or traces?
8. Is having the CRD enough to prove the `DatadogInstrumentation` controller is active?
9. How should CR `initConfig` and annotation `init_config` be translated?
10. When annotations also apply, does a new CR automatically override every old configuration?
11. How does an environment placeholder seen by the Agent differ from the application environment?
12. Does updating checks/logs without modifying the workload mean every APM change also needs no new Pod?

Choose the configuration source suited to cluster capabilities, then verify target, template, executor, and data step by step. Autodiscovery pays off when observability config follows workloads through a dynamic environment while keeping ownership, access rights, and collection limits clear.
