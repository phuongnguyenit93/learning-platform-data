# Collecting Kubernetes Logs by Workload

In Kubernetes, a single service can replace Pods across rollouts, run multiple replicas, and include sidecars. Selecting logs by fixed Pod names breaks whenever Pods are recreated. Collecting every container indiscriminately inflates volume and pulls in data beyond investigative needs.

Workload-based collection means managing source selection alongside deployment configuration: which containers emit logs to collect, what `service` and `source` apply, where environment identity is defined, and which Agent reads data on each node.

This lesson explains that model and uses a lab Deployment writing JSON logs to stdout. It assumes the Datadog Agent is already deployed using your organization's supported mechanism; it does not provide an over-privileged Agent manifest to replace platform design.

## 1. Learning objectives

After this lesson, you will be able to:

- Describe the path of container stdout/stderr through the Agent to Datadog.
- Choose between broad collection and workload-scoped selection with clear boundaries.
- Place annotations on the Pod template instead of only outer controller metadata.
- Use exact container names in Autodiscovery log annotations.
- Keep `service`, environment, and `version` consistent across rollouts.
- Inspect logs at the Pod, node Agent, and target organization.
- Prevent duplicate collection across stdout, files, and sidecars.

Prepare an authorized lab cluster, `kubectl` pointed at the right context, a dedicated namespace, a Datadog Agent supporting your runtime, permissions to inspect relevant status, and access to view logs in the target organization. Collecting logs can incur usage.

## 2. Log path in a common deployment model

```mermaid
flowchart LR
    A[Application container: stdout / stderr] --> B[Container runtime and node logs]
    B --> C[Node-assigned Agent per deployment]
    D[Pod labels / annotations / metadata] --> C
    C --> E[Source collection and processing]
    E --> F[Target Datadog site and organization]
```

A common pattern is a per-node Agent reading container logs on that node. Specialized or serverless platforms may use different collection paths; follow your environment's supported architecture.

Never assume a single control-plane pod automatically reads container files across every node. Always verify the component actually collecting logs where the workload runs.

### Stdout/stderr vs. files inside containers

Application output to stdout/stderr is handled by the runtime under Kubernetes conventions. Arbitrary files inside a container do not automatically become runtime logs.

If you need file collection, design a supported path for the Agent or forwarding component to read those files. If a sidecar tails a file to stdout, verify you are not simultaneously collecting both the original file and the sidecar's output.

## 3. Enable the pipeline and choose a scoping strategy

The Agent needs log collection enabled through deployment configuration, such as supported environment variables:

```text
DD_LOGS_ENABLED=true
```

You may see broad container log collection enabled:

```text
DD_LOGS_CONFIG_CONTAINER_COLLECT_ALL=true
```

Or leave that false and declare selected sources per workload, depending on deployment design.

These are logical values supplied to the Agent, not instructions to manually edit live Agent Pods. When the Agent is managed via Helm, Operator, or configuration management, update the authoritative source and inspect the active configuration.

### Comparing the two strategies

| Strategy | Benefit | What must be managed |
| --- | --- | --- |
| Broad collection via platform policy | Coverage across many workloads | Unneeded sources, sensitive data, volume, and exclusions |
| Workload-based source selection | Clear scope and config travels with the app | New workloads or renamed containers must stay configured |

Global or log-specific include/exclude filters can affect outcomes. A valid annotation is insufficient if the source is excluded at another layer. Check active rules and precedence for your Agent version.

## 4. Annotations require exact container names

Common Kubernetes annotation shape for Autodiscovery logs:

```yaml
ad.datadoghq.com/app.logs: >-
  [{"source":"python","service":"k8s-log-lab"}]
```

`app` in the key is the target container name inside the Pod, not the Deployment name, image name, or namespace.

If a container is renamed from `app` to `api`, its annotation key must be reviewed and updated as well. Leaving the old key prevents the source from matching by design.

The value is JSON embedded inside YAML. Both YAML and JSON syntax must be valid. Do not put a raw YAML object where the mechanism expects a JSON string and assume they behave identically.

### Multi-container Pods

With source selection, you can configure each container that needs collection. Sidecars do not necessarily share the main application's `service` or `source`.

Do not assign the API's service name to every container simply because they share a Pod. `service` describes the log-emitting component, whereas a Pod is a deployment unit that can host multiple roles.

## 5. Place annotations in the Pod template

For a Deployment, top-level metadata describes the Deployment itself. Metadata inside the Pod template is what gets applied to Pods created by the controller.

| Object type | Metadata location to check |
| --- | --- |
| Standalone Pod | Pod `metadata` |
| Deployment, StatefulSet, DaemonSet | `spec.template.metadata` |
| Job | `spec.template.metadata` |
| CronJob | `spec.jobTemplate.spec.template.metadata` |

Placing annotations only in the Deployment's outer `metadata.annotations` does not attach them to Pods.

Updating a Pod template normally triggers new Pod creation per controller mechanics. Inspect live Pods after rollout, not only the saved YAML manifest.

## 6. Labels, service, and environment

Unified Service Tagging labels enrich context:

```yaml
labels:
  tags.datadoghq.com/env: lab
  tags.datadoghq.com/service: k8s-log-lab
  tags.datadoghq.com/version: "1.0.0"
```

Apply them at the right level and verify Agent tag enrichment. Do not assume arbitrary Kubernetes labels automatically become Datadog tags; explicit mapping configuration may be needed.

### Namespace does not automatically equal `env`

A namespace named `staging` organizes cluster resources but does not automatically tag every log with `env:staging`. Configure explicit conventions and verify actual tags.

### Version must track the workload

New Pods may run new versions. The `version` value in metadata and inside application logs should come from the same deployment source or remain aligned.

When a node hosts multiple services or environments, host-level configuration must not stamp a single application identity onto all logs. Keep attributes scoped accurately.

## 7. Lab manifest: an app that logs only on demand

Create a dedicated lab file, such as `lab-workload.yaml`:

```yaml
apiVersion: v1
kind: Namespace
metadata:
  name: datadog-log-lab
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: k8s-log-lab
  namespace: datadog-log-lab
spec:
  replicas: 1
  selector:
    matchLabels:
      app.kubernetes.io/name: k8s-log-lab
  template:
    metadata:
      labels:
        app.kubernetes.io/name: k8s-log-lab
        tags.datadoghq.com/env: lab
        tags.datadoghq.com/service: k8s-log-lab
        tags.datadoghq.com/version: "1.0.0"
      annotations:
        ad.datadoghq.com/app.logs: >-
          [{"source":"python","service":"k8s-log-lab","tags":["project:k8s-log-learning"]}]
    spec:
      containers:
        - name: app
          image: python:3.12-slim
          command: ["python", "-u", "-c"]
          args:
            - |
              import json
              from datetime import datetime, timezone
              from http.server import BaseHTTPRequestHandler, HTTPServer
              from urllib.parse import urlsplit

              class Handler(BaseHTTPRequestHandler):
                  sequence = 0

                  def log_message(self, format, *args):
                      return

                  def do_GET(self):
                      path = urlsplit(self.path).path
                      if path == "/probe":
                          Handler.sequence += 1
                          event = {
                              "timestamp": datetime.now(timezone.utc).isoformat(),
                              "level": "info",
                              "message": "workload log lab probe",
                              "lab_event_id": "k8s-log-probe",
                              "sequence": Handler.sequence,
                              "env": "lab",
                              "version": "1.0.0"
                          }
                          print(json.dumps(event), flush=True)
                          status = 200
                          body = b"probe logged\n"
                      elif path == "/health":
                          status = 200
                          body = b"ok\n"
                      else:
                          status = 404
                          body = b"not found\n"
                      self.send_response(status)
                      self.send_header("Content-Length", str(len(body)))
                      self.end_headers()
                      self.wfile.write(body)

              HTTPServer(("0.0.0.0", 8080), Handler).serve_forever()
          ports:
            - name: http
              containerPort: 8080
          readinessProbe:
            httpGet:
              path: /health
              port: http
            periodSeconds: 5
          resources:
            requests:
              cpu: 25m
              memory: 32Mi
            limits:
              cpu: 200m
              memory: 128Mi
```

The image and resource specs are small lab examples, not production sizing or guaranteed compliant with every cluster policy. Use environment-approved image versions or digests when reproducibility is required.

The app prints one JSON line per `/probe` request without logging query strings or headers. `/health` emits no probe record so readiness checks do not pollute test log counts.

No Datadog API key resides in the application Pod. The separately managed Agent holds forwarding credentials.

## 8. Deploy and identify the Pod and node

Before applying, check target context and namespace per cluster procedures. The commands below apply only to your assigned lab environment.

```bash
kubectl apply -f lab-workload.yaml
kubectl rollout status deployment/k8s-log-lab -n datadog-log-lab
kubectl get pods -n datadog-log-lab -l app.kubernetes.io/name=k8s-log-lab -o wide
```

Note the Pod name and node name. These identify which Agent handles the node running your workload.

Inspect the live Pod to verify labels, annotations, and container name `app`. If they differ from the template, check rollout progress or mutating cluster policies.

### Readiness does not verify telemetry

Application readiness only confirms the probed HTTP endpoint responds as expected. It does not confirm the Agent discovered the source or shipped logs successfully.

Before generating probe evidence, check the node Agent and source configuration as supported by your deployment.

## 9. Emit three logs once the source is ready

Start a loopback-only port-forward:

```bash
kubectl port-forward -n datadog-log-lab deployment/k8s-log-lab 18083:8080 --address 127.0.0.1
```

Keep that session running. In another terminal, e.g., PowerShell:

```powershell
Get-Date -Format o
1..3 | ForEach-Object {
    Invoke-WebRequest 'http://127.0.0.1:18083/probe' | Out-Null
}
Get-Date -Format o
```

Record the timeframe. Three requests generate three records sharing the `k8s-log-probe` marker and incrementing sequences within that process lifecycle.

Inspect logs at the workload:

```bash
kubectl logs -n datadog-log-lab deployment/k8s-log-lab -c app --tail=20
```

This lab uses one replica so targeting via Deployment is unambiguous. With multiple Pods, select a specific Pod or use an appropriately scoped query; never treat one replica's logs as proof for all replicas.

### `kubectl exec` does not write to the app's main stdout

Output from commands executed inside a `kubectl exec` session should not be assumed to enter the main process stdout captured by the runtime for that container. That is why this lab sends HTTP requests so the main process itself writes to stdout.

There is no need to write to filesystem paths or manipulate streams otherwise to generate probes.

## 10. Check the Agent on the exact node

Based on your deployment model, locate the Agent responsible for the recorded node. Verify:

- Is the Agent running and scheduled properly on that node?
- Is the logs pipeline enabled?
- Can it read runtime log sources per platform requirements?
- Are Pod metadata and annotations recognized?
- Do any filters exclude the namespace or container?
- Are there read, processing, or forwarding errors?

Typical status command shape when an Agent Pod is accessible:

```bash
kubectl exec -n <agent-namespace> <agent-pod> -c <agent-container> -- agent status
```

Substitute placeholders with actual objects using authorized permissions only. Container and binary names depend on the deployment.

Never pick a random Agent on a different node and conclude the lab source is missing. Similarly, never treat node CPU metrics as proof that container log collection works.

### Metadata permissions differ from node log read permissions

The Agent may need Kubernetes API access to discover Pods and read metadata, while also needing access to runtime logs on the node per supported architecture. Having metadata does not guarantee file read access, and vice versa.

If permissions are missing, isolate the exact operation or source before adjusting roles. Never grant `cluster-admin` as a blanket fix for an undiagnosed collection issue.

## 11. Verify data in Datadog

Open the right organization, site, and timeframe covering your probes. Start with:

```text
service:k8s-log-lab env:lab
```

Search for the `k8s-log-probe` string. If JSON fields were parsed into attributes, filter by those attributes too; first, raw messages remain primary content evidence.

Check:

- Are all three test records from the known lifecycle present?
- Do timestamps and sequences match?
- Are `service` and `source` accurate?
- Are namespace, Pod, container, and node attached as expected?
- Does `version` match the workload?

Exact tag or metadata field names depend on pipelines and configuration. Inspect live ingested records rather than assuming names from manifest labels alone.

Seeing a record arrive proves the path worked at that moment. After rollouts or rescheduling, confirm newly created Pods continue to be collected under workload policies.

## 12. Check rollouts, replicas, and Pod lifecycles

Replacing Pods is normal in Kubernetes. Placing config on the Pod template keeps collection settings across new Pods, though node and runtime prerequisites still need checking.

Scenarios to verify:

- Are new replicas scheduled on nodes with a healthy Agent?
- Did container names change in the new release?
- Were annotations and `service` preserved accurately?
- Is the new `version` emitted consistently in both metadata and logs?
- Do stopped old Pods still have historical logs that must be distinguished?

The lab's sequence resets whenever the process restarts. Never rely on `sequence` alone as a global identifier across multiple Pods. Combine metadata and timestamps when tracing specific records.

Never embed fast-changing Pod names inside `service` just to tell replicas apart. Keep service identity stable and use metadata facets to drill down.

## 13. Avoid duplicate collection across stdout, files, and sidecars

An application might write both to stdout and to a file. A sidecar might also tail that file to stdout. Collecting all paths duplicates events.

Map the real paths:

```text
Application event
├─ stdout → runtime → Agent
└─ file → sidecar stdout → runtime → Agent
```

Assign clear ownership per requirement. If two routes are intentionally kept for distinct purposes, document how to distinguish them and how queries count events.

Adding extra tags does not deduplicate records. Two records with identical payloads and differing metadata will not automatically merge into a single event across pipelines.

Audit `container_collect_all`, annotations, and manual file configs together to prevent unintended overlaps.

## 14. Record boundaries and sensitive data

Single-line JSON gives the lab clean boundaries. Java applications or frameworks with multiline stack traces need appropriate multiline configs on the collection source.

Runtimes can also chunk or wrap records per their own rules. Distinguish runtime framing from application multiline rules before adding processing rules.

Never log secrets, auth headers, tokens, or unnecessary user data. Using an isolated namespace does not exempt telemetry sent to an observability platform from data protection policies.

Metadata like Pod UID or container ID helps investigate lifecycles, though turning high-cardinality IDs into custom log-based metric tags requires separate cardinality review. Just because a field appears in a log does not mean it belongs as a metric tag.

## 15. Volume and workload policies

Volume scales with replica count, log level, record size, and traffic. A small lab manifest does not reflect usage across hundreds of Pods.

Before scaling up:

- Identify which containers and record types truly require collection.
- Check whether debug or access logs generate excessive volume.
- Standardize `service`, `source`, and ownership definitions.
- Review filtering, retention, and searchability policies.
- Monitor sources dropped by filters or missing an Agent.

Policies reducing indexing or retention differ from dropping data at the source. Check product billing models rather than estimating costs from Pod count or raw lines alone.

## 16. Troubleshooting table

| Symptom | What to check next |
| --- | --- |
| Pod has logs, Datadog is empty | Node Agent, logs pipeline, runtime source, and forwarding |
| Annotation in manifest, missing on Pod | Pod template placement, rollout, and admission/mutation policies |
| Container renamed, logs vanish | Does `ad.datadoghq.com/<container>.logs` match the new name? |
| Only some replicas report logs | Node placement, Agent scheduling, and source filters |
| Agent has metadata, cannot read logs | Runtime log access path or permissions |
| Records arrive with wrong `service` | Active annotations, labels, and pipeline remappers |
| Missing expected `env` | Mapping or Unified Service Tagging; was namespace mistaken for `env`? |
| Probe appears multiple times | Overlapping stdout/file/sidecar, `collect_all`, or static file rules |
| JSON or stack traces split badly | App boundaries, runtime wrapping, and multiline config |
| Agent shipped logs, search returns nothing | Organization, time window, permissions, and data policies |

Each row points to an investigation direction, not an automatic conclusion. Record the last verified hop with evidence before widening permissions or collection scopes.

## 17. Workload documentation template

```text
Cluster / namespace / workload:
Containers to collect:
Agent and deployment model:
Node / Pod in test run:

Strategy: collect-all or source-selected
Annotation and placement:
Effective filters:
Service / source / env / version:
How the app emits logs:
Any overlapping file or sidecar sources?

Timeframe and probe marker:
kubectl logs evidence:
Agent source-discovery evidence:
Datadog search evidence:
Post-rollout or reschedule test result (if tested):
Known limitations:
```

Never record API keys, Kubernetes tokens, or credentials in reports. Include enough metadata for authorized engineers to trace the exact source.

## 18. Stop and clean up the lab

Stop the port-forward session when finished. Delete only the lab Deployment:

```bash
kubectl delete deployment k8s-log-lab -n datadog-log-lab
```

The namespace may remain. Delete the namespace only after confirming it is dedicated to this lesson and holds no resources that must be kept.

Logs already shipped to Datadog remain governed by organization retention policies. Never alter or delete a shared Agent just to clean up a lab workload.

## 19. Self-check

1. What layers do stdout/stderr logs traverse before reaching Datadog?
2. Do arbitrary files inside a container automatically become runtime logs?
3. Which object must match the name inside an Autodiscovery annotation key?
4. Why is placing an annotation on the outer Deployment metadata insufficient for Pods?
5. How do Kubernetes namespaces differ from `env`?
6. Which hops remain unproven even when readiness and `kubectl logs` succeed?
7. Why must you inspect the Agent on the exact node hosting the Pod?
8. How can stdout, files, and sidecars cause duplicate collection?
9. What must be verified after a rollout to ensure workload collection rules still hold?

Answer in terms of Pod templates, containers, node Agents, and a timestamped record. This approach keeps log collection aligned with workload lifecycles and preserves diagnostic visibility as Kubernetes replaces underlying instances.