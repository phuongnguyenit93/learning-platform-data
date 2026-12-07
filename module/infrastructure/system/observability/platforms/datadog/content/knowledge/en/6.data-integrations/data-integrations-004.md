# Autodiscovery and Container or Workload Configuration

In container environments, IPs and execution locations can change every time a workload is deployed or replaced. An integration configuration that hardcodes a container's address will quickly become stale. Autodiscovery solves this by attaching collection configuration to dynamic objects instead of forcing operators to update individual addresses.

This lesson presents the mechanism for discovering objects, matching templates, and generating executable configuration. The primary example uses an HTTP Check attached to an application container in Kubernetes, followed by a comparison with Docker deployment.

## 1. What work does Autodiscovery perform?

Autodiscovery allows declaring Agent check templates and specifying which containers a template applies to. When container changes occur, the Agent can create or update check configurations by substituting template variables with values from the actual object. [Basic Agent Autodiscovery](https://docs.datadoghq.com/getting_started/containers/autodiscovery/)

Model:

```mermaid
flowchart LR
    EVENT[Container or workload appears] --> DISC[Agent identifies object]
    TEMPLATE[Template and matching rules] --> MATCH[Match template]
    DISC --> MATCH
    MATCH --> RESOLVE[Substitute variables per object]
    RESOLVE --> CHECK[Check runs with resolved config]
    CHECK --> DD[Telemetry sent to Datadog]
```

Autodiscovery does not automatically understand the entire application just by seeing a container. It still needs an appropriate configuration, the required check component, and reachability to the source.

### 1.1. What this mechanism helps maintain

- Configuration travels with a workload or identification rule.
- Addresses are resolved based on the current object.
- When objects change, configuration does not depend on an old IP.
- Multiple replicas can be monitored following the designed model.

### 1.2. What still needs to be done separately

- Install or ensure the check is present in the Agent.
- Grant permissions to read required metadata.
- Set up networking from the Agent to the source.
- Manage credentials.
- Enable the log collection path if used.
- Instrument the application if APM traces are needed.
- Verify final data in Datadog.

Integration Autodiscovery does not mean the application is automatically instrumented with tracing libraries.

## 2. Four components of a template

| Component | Question |
|---|---|
| Target object | Which container or workload needs observation? |
| Check name | Which collection logic should run? |
| Instance configuration | What are the source, port, access details, and options? |
| Template variables | Which values need to be pulled from the object at discovery time? |

Conceptual example:

```text
Object: container learning-api
Check: http_check
Source: http://<CONTAINER_IP>:8080/health
Context: staging, learning-api
```

The container name in metadata is the anchor for matching configuration. The check name is the integration being executed. The two names do not need to match.

If you rename the container without updating the corresponding config key, the template may no longer attach to the intended object.

## 3. Choosing where to manage configuration

You can attach templates directly to workload metadata or supply them through a centralized management source, depending on the platform.

| Management approach | Advantage | What to control |
|---|---|---|
| Pod annotations | Configuration stays close to workload | Correct placement, exact container name, deployment lifecycle |
| Docker labels | Configuration travels with container | Label resides on the right object |
| Template files provided to Agent | Can be centrally managed | Matching rules and how updates reach the Agent |
| Platform-supported specialized workload mechanisms | Can decouple observability config from pod spec | Installation prerequisites and supported versions |
| Other supported config sources | Fits organizational model | Permissions, source precedence, and lifecycle |

Kubernetes supports multiple methods, including annotations, files or ConfigMaps, and other mechanisms depending on the environment. Not every integration is Autodiscovery-compatible; read each integration's specific requirements. [Kubernetes and Integrations](https://docs.datadoghq.com/containers/kubernetes/integrations/)

Do not use multiple sources simultaneously for the same target without knowing how they interact. The existence of a valid template does not prove it is the effective template.

## 4. Template variables to understand

Useful variables:

| Variable | Meaning |
|---|---|
| `%%host%%` | Container network IP per the resolution mechanism |
| `%%host_<NETWORK_NAME>%%` | Selects a specific network when supported |
| `%%port_<NAME>%%` | Port by name when provided by the platform |
| `%%kube_namespace%%` | Kubernetes namespace |
| `%%kube_pod_name%%` | Kubernetes Pod name |
| `%%env_<ENV_VAR>%%` | Environment variable visible from the Agent process |

Support varies by platform. In particular, `%%env_<ENV_VAR>%%` should not be assumed by default to read every secret variable inside the application container. [Autodiscovery Template Variables](https://docs.datadoghq.com/containers/guide/template_variables/)

### 4.1. localhost differs from %%host%%

If the Agent and application are in two separate containers or network namespaces, the Agent's `localhost` does not default to the application.

For example:

```text
http://127.0.0.1:8080/health
```

may point to the Agent container itself.

In a template:

```text
http://%%host%%:8080/health
```

the address is resolved based on the matched object. After resolution, you must still verify the Agent can actually reach that address.

### 4.2. Do not guess ports

A container may declare multiple ports for HTTP, metrics, and administration. A variable retrieving a default port may not choose the intended target.

In the example, `8080` is used because that is the health endpoint contract. If using a port variable, confirm the selection rule and resolved value.

### 4.3. Template variables are not a secret store

Variable referencing is only a rule-based value retrieval mechanism. It does not automatically provide storage, access control, rotation, or output protection.

For secrets, choose a mechanism supported and appropriate for your organization. Inspect configuration output before sharing.

## 5. Kubernetes example with annotations v2

### 5.1. Context

An existing Deployment has a container named `learning-api`, exposing the endpoint:

```text
http://<POD_IP>:8080/health
```

The Agent in the cluster can recognize the Pod and access the endpoint per network policy. HTTP Check is included in the Agent version used.

The example below uses annotations v2, documented for Agent 7.36 and above. For Pods created by a Deployment, annotations are placed under `spec.template.metadata`. [Kubernetes and Integrations](https://docs.datadoghq.com/containers/kubernetes/integrations/)

### 5.2. Configuration snippet merged into an existing Deployment

```yaml
spec:
  template:
    metadata:
      labels:
        tags.datadoghq.com/env: staging
        tags.datadoghq.com/service: learning-api
        tags.datadoghq.com/version: "2026.11.29.1"
      annotations:
        ad.datadoghq.com/learning-api.checks: |
          {
            "http_check": {
              "init_config": {},
              "instances": [
                {
                  "name": "learning-api-health",
                  "url": "http://%%host%%:8080/health",
                  "timeout": 3,
                  "http_response_status_code": 200,
                  "collect_response_time": true,
                  "tags": ["probe:learning-api-ad"]
                }
              ]
            }
          }
```

This is a configuration snippet to merge, not a complete Deployment manifest. It does not declare the image, selector, container spec, or Agent installation.

The key `learning-api.checks` must match the actual name in `spec.containers[].name`. `http_check` options must match the installed integration. [HTTP Check Configuration Example](https://github.com/DataDog/integrations-core/blob/master/http_check/datadog_checks/http_check/data/conf.yaml.example)

### 5.3. Role of each part

- Labels describe workload identity.
- Annotation selects the container and provides the check template.
- `http_check` is the integration name.
- `instances` describes the source to check.
- `%%host%%` is substituted per the matched container.
- `probe` is a custom tag to query this example.

Labels do not automatically install APM libraries. Check annotations also do not automatically enable all log sources.

### 5.4. Multi-container workloads

A Pod can contain an application and a sidecar. You must specify which container, port, and context the template belongs to.

Do not use the Deployment name instead of the container name in the annotation key just because the two names often match in simple examples.

When containers require different identities, use the per-container metadata attachment supported by the platform and Datadog configuration.

## 6. Comparison with Docker

In Docker, configuration can be placed under the label `com.datadoghq.ad.checks` for Agents supporting that format. Docker Compose places labels on the service container to be observed. [Docker and Integrations](https://docs.datadoghq.com/containers/docker/integrations/)

Example container declaration snippet:

```yaml
services:
  learning-api:
    image: registry.example/learning-api:2026.11.29.1
    labels:
      com.datadoghq.ad.checks: |
        {
          "http_check": {
            "init_config": {},
            "instances": [
              {
                "name": "learning-api-health",
                "url": "http://%%host%%:8080/health",
                "tags": ["env:staging", "probe:learning-api-ad"]
              }
            ]
          }
        }
```

The image is only an example; this snippet does not provide the Agent or full service networking and identity.

Configuration must be attached to the application container. Putting the same label on the Agent container does not make it describe the `learning-api` container.

After deploying, inspect the actual labels on the container and resolved configuration in the Agent. Do not just look at the Compose file on a development machine.

## 7. Logs and checks are two configurations to distinguish

In Kubernetes, log configuration for a container can use a separate annotation shaped like:

```yaml
ad.datadoghq.com/learning-api.logs: |
  [{"source":"learning-platform","service":"learning-api"}]
```

This is illustrative metadata for the log pipeline, not a mandatory addition for HTTP Check.

Determine beforehand:

- Has container log collection been enabled on the Agent?
- Is the source `stdout`/`stderr` or a file?
- Which containers and sources are selected?
- Are there exclusion configs applied?
- What are the final `service` and `source`?

A logs annotation does not automatically allow the Agent to read every file inside a container without a corresponding file-access mechanism.

Similarly, a passing `http_check` does not prove application log lines have been sent.

## 8. Verifying at the workload and Agent

### 8.1. Did the workload actually receive the metadata?

Inspect the running Pod or container:

1. Does the container name match the template key?
2. Are labels and annotations actually present?
3. Is the JSON inside the annotation valid?
4. Are you looking at an old Pod that has not received the rollout?
5. Do the port and endpoint match that application version?

With a Deployment, editing the pod template can trigger workload changes per deployment mechanism. Record the timestamp to compare against fresh data.

### 8.2. Pick the right Agent

If the Agent runs per node, identify which Agent is observing the relevant Pod. An Agent on another node will not have the same instance configuration.

Illustrative commands to read status and configuration inside the Agent container:

```text
kubectl exec -n <AGENT_NAMESPACE> <AGENT_POD> -c <AGENT_CONTAINER> -- agent status

kubectl exec -n <AGENT_NAMESPACE> <AGENT_POD> -c <AGENT_CONTAINER> -- agent configcheck
```

Replace placeholders according to the environment. Do not copy a Pod name from an old deployment.

`status` and `configcheck` help cross-check active behavior alongside loaded, resolved configuration. [Agent Commands](https://docs.datadoghq.com/agent/configuration/agent-commands/)

### 8.3. Verify resolved results

For the example instance, confirm:

| Item | Expectation |
|---|---|
| Check | `http_check` |
| Source container | The exact `learning-api` under investigation |
| URL | Has actual address, no unintended unresolved variables |
| Port | Exact `8080` per design |
| Tags | Correct environment and `probe` |
| Execution status | No blocking config or connection errors |
| Instance count | Matches object count and collection model |

Do not just find the string `http_check` and conclude all replicas are being observed.

### 8.4. Run a manual check when needed

You can run a targeted `check` command within your assigned scope. Remember a check can have multiple instances and testing may send network requests to those sources.

After testing, still confirm the scheduled Agent is active and fresh data reaches Datadog.

## 9. Verifying data in Datadog

Select the right site, organization, and time range after deployment.

For HTTP Check, you can query response time:

```text
avg:network.http.response_time{env:staging,probe:learning-api-ad}
```

This metric is in seconds and is created per HTTP Check configuration. [HTTP Check](https://docs.datadoghq.com/integrations/http_check/)

Then:

1. Cross-check tags and actual sources.
2. Verify fresh data points.
3. Identify which replicas or measurement locations contribute.
4. Check the corresponding service check if the goal is endpoint status.
5. Confirm no unintended source is sharing the `probe` tag.

Do not force the number of chart lines to equal the number of replicas if the query aggregates multiple instances into one series. Inspect the grouping and actual tags on the data.

## 10. Common errors

| Symptom | Cause to inspect |
|---|---|
| No instance created | Agent did not receive metadata, template did not match, or invalid JSON |
| Only some Pods have the check | Different labels, container name, rollout state, or observing Agent |
| Template still has old address | Another static config is in effect or update source is wrong |
| Instance exists but connection fails | Resolved IP, port, network policy, application state |
| `localhost` points wrong | Agent network namespace differs from application |
| Failed to get env variable | Assuming variable belongs to application container rather than Agent context |
| One source has unintended multiple checks | Duplicate templates, default configuration, or multiple mechanisms applying |
| Metrics present but no logs | Log pipeline not enabled or no matching source |
| Logs have wrong service | Conflicting metadata, payload, or log config |
| Container gone but dashboard still shows old line | Historical time range and data rendering behavior |

Each error requires its own verification layer. Do not restart an entire cluster to fix an annotation with a misspelled container name.

## 11. Default configuration and multiple template sources

Some integrations have auto-configuration for common technologies. If a custom template also exists, understand the precedence rules of your deployment.

Before adding, record:

- Which default templates currently exist?
- Which objects does the custom template match?
- Is there file-based or centralized configuration?
- Are any exclusion rules applied?
- How many instances does the final configuration have?

Do not assume annotations always override every other source by the same rule. Check documentation on precedence for the exact mechanism and confirm via resolved configuration.

When migrating from static files to workload metadata, plan to retire the old source to avoid unintended duplicate measurement.

## 12. Choosing check granularity

### 12.1. Per container or Pod

Suitable when you need to know whether a specific replica responds. The address is taken per discovered object.

### 12.2. Per Service or stable endpoint

Suitable when the question is whether access through a shared address works. Results do not necessarily represent every individual backend.

### 12.3. Per shared resource

Databases or shared services may need a different check scheduling approach so every node does not unintentionally run the same measurement.

Autodiscovery helps bind configuration to objects, yet you still must decide how often and where a measurement should run.

| Goal | What must remain clear |
|---|---|
| Per-replica health | Per-object identity and coverage |
| Reachability from a location | Collector location and network path |
| Shared service status | Measured endpoint and inference limits |
| Collecting shared-source metrics | Number of collectors, permissions, and aggregation |

## 13. Maintaining alongside the workload lifecycle

When changing container name, port, endpoint, or service identity, update the related observability configuration.

Recommended workflow:

1. Check template at source before deployment.
2. Check actual metadata after deployment.
3. Check resolved Agent configuration.
4. Check fresh data along with context.
5. Check that old sources are no longer running unintentionally.

Do not only validate YAML syntax. YAML can be valid while the annotation sits in the wrong place or the container name does not match.

Similarly, valid JSON does not prove the endpoint is reachable or credentials have appropriate permissions.

## 14. Practice exercise

### Context

A practice workload has a container `learning-api` and a health endpoint on port 8080. You are tasked with configuring the integration via metadata.

### Requirements

1. Record the workload name, container name, and Agent version.
2. Choose the configuration method supported by the environment.
3. Declare a template with a host variable and dedicated `probe` tag.
4. Deploy within the assigned scope.
5. Confirm metadata on the running object.
6. Select the right Agent and inspect resolved configuration.
7. Confirm fresh data in Datadog.
8. If permitted to create a new replica, verify it picks up the configuration as designed.
9. Verify there is no unintended duplicate static source.
10. Document ownership for maintaining the template when the workload changes.

You do not need to deploy both Docker and Kubernetes platforms to complete the exercise; choose the provided environment.

Reports should record the source template, matched object, resolved URL, instance count, fresh data, and observability limits. Strip sensitive information before sharing output.

## 15. Self-check questions

1. How does Autodiscovery differ from a hardcoded-IP configuration?
2. What two roles do container name and check name play?
3. For a Deployment, where are Pod-targeted annotations placed?
4. Why can `localhost` be wrong when the Agent is in another container?
5. In what context must `env` variables in templates be understood?
6. Do Unified Service Tagging labels automatically install APM instrumentation?
7. How do check and log configurations differ in responsibility?
8. Why must you pick the right Agent when verifying a Pod?
9. Why does an aggregated query showing one line not prove there is only one instance?
10. When migrating from static configuration to Autodiscovery, how should the old source be handled?

Autodiscovery lets collection configuration follow dynamic objects. Its reliability is proven through a verification chain: right metadata, right template match, right variable resolution, check execution, and fresh telemetry appearing at the destination.