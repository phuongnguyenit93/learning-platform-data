# Reconciling Operator-Generated Config When Targets or Rules Do Not Appear

## 1. Context: CRDs Exist Yet Prometheus Sees No Target or Rule

A team deploys a `checkout` application in namespace `apps`. `/actuator/prometheus` already serves metrics, and Kubernetes has the Service, ServiceMonitor, and PrometheusRule. Yet the Targets page shows no `checkout`, and a test alert is missing from Rules. Running `kubectl get servicemonitor,prometheusrule -A` shows the resources exist, so the team assumes Prometheus Operator is broken.

In reality, there are at least six independent stages:

1. The Kubernetes API accepts the custom resources.
2. The Prometheus CR selects `ServiceMonitor`, `PodMonitor`, and `PrometheusRule` objects by **metadata labels** and **namespace**.
3. The Operator validates, reconciles, and generates the scrape/rule configuration.
4. Kubernetes mounts the Secret/ConfigMap, and `config-reloader` triggers Prometheus to reload.
5. Prometheus service discovery finds Services/Pods/EndpointSlices and runs target relabeling.
6. Prometheus scrapes, ingests into TSDB, and evaluates recording/alerting rules.

**A CRD existing does not guarantee it was selected; a job appearing in generated config does not guarantee a target exists; a loaded rule does not guarantee firing.**

This lesson belongs to the **Kubernetes** chapter of the **OBSERVABILITY_METRICS_PROMETHEUS** module, connecting scraping, discovery, and relabeling with PromQL, recording/alerting rules, TSDB, Grafana, performance, and cardinality. Its specific focus is **comparing Operator-generated configuration against live running Prometheus configuration** when targets or rules fail to appear.

### After This Lesson, You Will Be Able To

- Read both selector layers: Prometheus **selects monitor/rule CRs**, while monitors **select target Services/Pods**.
- Explain the difference between `null` and `{}` for resource selectors and namespace selectors.
- Reconcile the `prometheus-NAME` Secret, generated `rulefiles` ConfigMaps, and live config/rules/targets APIs.
- Inspect Service port names, EndpointSlices, namespaces, target relabel/drop rules, RBAC, and networking.
- Distinguish admission rejection, reconciliation failures, `config-reloader` errors, and reload failures.
- Recognize when Helm release labels and chart defaults cause monitors or rules to be skipped.
- Distinguish unselected rules, unloaded rules, non-firing rules, and alerts blocked in Alertmanager.
- Follow a runbook, read-only commands, lab experiments, and a checklist before widening selectors.

## 2. Configuration Pipeline and Locating the Failing Layer

~~~mermaid
flowchart TD
    P["Prometheus CR<br/>monitor/rule selectors"] --> O["Prometheus Operator<br/>validate/reconcile"]
    M["ServiceMonitor / PodMonitor<br/>Probe / ScrapeConfig"] --> O
    R["PrometheusRule"] --> O
    O --> S["Generated Secret<br/>prometheus-NAME / prometheus.yaml.gz"]
    O --> C["Generated rulefiles ConfigMaps"]
    S --> V["Mounted config"]
    C --> V
    V --> RE["Config-reloader sidecar"]
    RE --> LP["Prometheus process<br/>live config and rules"]
    LP --> SD["Kubernetes service discovery"]
    SD --> RL["Relabeling<br/>active/dropped targets"]
    RL --> H["HTTP scrape / metrics"]
    H --> T["TSDB / PromQL / Grafana"]
    LP --> EV["Rule evaluation / Alerts"]
~~~

This diagram is logical; exact volume names, ConfigMap counts, and reloader flags depend on the Operator version. The Operator **generates configuration**, whereas Prometheus **discovers targets, scrapes, and evaluates rules**.

### 2.1. Classify the Symptom Before Making Changes

| Group | Symptom | Layer to Inspect |
| --- | --- | --- |
| A | ServiceMonitor job missing from generated Secret | Selector / namespace / Operator rejection |
| B | Job present in Secret yet missing from live config | Mount / config-reloader / reload |
| C | Job present in live config, zero targets in Service Discovery | Service/Pod/namespace/endpoint/RBAC |
| D | Target appears under Dropped targets instead of Active | Target relabel / keep/drop / port |
| E | Target Active, health DOWN and `up=0` | Network, path, scheme, TLS/auth, limits |
| F | PrometheusRule exists yet generated rulefiles miss it | Rule selector / namespace / validation |
| G | Generated rulefiles have it, Rules page misses it | Mount / `rule_files` path / reload |
| H | Rules exist, alerts not firing | PromQL/series/`for`/evaluation |
| I | Prometheus alert firing, on-call receives nothing | Alertmanager routing, silences, receivers |

**Do not use a cluster-wide change to fix every group.** Opening `serviceMonitorSelector: {}` can ingest hundreds of unintended targets, inflate cardinality, and introduce security or quota risks.

### 2.2. Running Example Names

~~~text
Prometheus namespace: monitoring
Prometheus CR:        k8s
Generated Secret:     prometheus-k8s
Application ns:       apps
Service:              checkout
ServiceMonitor:       checkout
PodMonitor (lab):     checkout-direct
PrometheusRule:       checkout-rules
Helm release:         monitoring-stack (optional)
~~~

The name `prometheus-k8s` is illustrative; always check `kubectl get prometheus -A`. A Helm release name often **does not match** the Prometheus CR name. Never run commands that mutate production to test lesson examples.

## 3. Two Selection Layers for ServiceMonitor, PodMonitor, and PrometheusRule

~~~mermaid
flowchart LR
    P["Prometheus CR"] -->|"serviceMonitorNamespaceSelector<br/>namespace holding monitor"| N["Namespace apps"]
    P -->|"serviceMonitorSelector<br/>monitor.metadata.labels"| M["ServiceMonitor"]
    M -->|"spec.namespaceSelector"| SN["Namespace holding Service"]
    M -->|"spec.selector"| S["Service checkout"]
    S -->|"Service.spec.selector"| PD["Pod checkout"]
    S --> EP["EndpointSlice"]
    EP --> X["Scrape target"]
~~~

### 3.1. Prometheus Selects the ServiceMonitor CR

~~~yaml
apiVersion: monitoring.coreos.com/v1
kind: Prometheus
metadata:
  name: k8s
  namespace: monitoring
spec:
  serviceMonitorSelector:
    matchLabels:
      team: payments
  serviceMonitorNamespaceSelector:
    matchLabels:
      observability: enabled
~~~

For ServiceMonitor `apps/checkout` to be selected:

- `ServiceMonitor.metadata.labels.team=payments`.
- **Namespace `apps`** has `Namespace.metadata.labels.observability=enabled`.
- The Operator has matching watch scope and RBAC.
- The CR is not rejected by the Operator for an invalid spec.

Notice that this stage still **has not** checked which Kubernetes Service is the scrape target.

### 3.2. ServiceMonitor Selects a Service, Not a Deployment

~~~yaml
apiVersion: monitoring.coreos.com/v1
kind: ServiceMonitor
metadata:
  name: checkout
  namespace: apps
  labels:
    team: payments
spec:
  namespaceSelector:
    matchNames: [apps]
  selector:
    matchLabels:
      app.kubernetes.io/name: checkout
  endpoints:
    - port: metrics
      path: /actuator/prometheus
      interval: 15s
~~~

Here `spec.selector.matchLabels` matches **`Service.metadata.labels`**, not Deployment or Pod labels. The Service then uses its own `spec.selector` to select Pods and create Endpoints/EndpointSlices.

### 3.3. Selector Matrix

| Field | Object Selected | Must Match |
| --- | --- | --- |
| `Prometheus.spec.serviceMonitorSelector` | ServiceMonitor CR | `ServiceMonitor.metadata.labels` |
| `Prometheus.spec.serviceMonitorNamespaceSelector` | Namespace holding ServiceMonitor | `Namespace.metadata.labels` |
| `ServiceMonitor.spec.selector` | Service | `Service.metadata.labels` |
| `ServiceMonitor.spec.namespaceSelector` | Namespace holding Service | `matchNames/any` |
| `Prometheus.spec.podMonitorSelector` | PodMonitor CR | `PodMonitor.metadata.labels` |
| `Prometheus.spec.podMonitorNamespaceSelector` | Namespace holding PodMonitor | `Namespace.metadata.labels` |
| `PodMonitor.spec.selector` | Pod | `Pod.metadata.labels` |
| `PodMonitor.spec.namespaceSelector` | Namespace holding Pod | `matchNames/any` |
| `Prometheus.spec.ruleSelector` | PrometheusRule CR | `PrometheusRule.metadata.labels` |
| `Prometheus.spec.ruleNamespaceSelector` | Namespace holding PrometheusRule | `Namespace.metadata.labels` |

**Labels inside `PrometheusRule.spec.groups[].rules[].labels` are NOT evaluated by `ruleSelector` when choosing the `PrometheusRule` CR.** Those become labels on the evaluated alert or recorded metric.

## 4. Null, Empty Selectors, and Namespace Scope

The Prometheus Operator API reference distinguishes clearly:

| Prometheus CR Field | Null / Unset | Value `{}` |
| --- | --- | --- |
| `serviceMonitorSelector` | Selects no ServiceMonitors | Selects all ServiceMonitors in namespace scope |
| `podMonitorSelector` | Selects no PodMonitors | Selects all PodMonitors in namespace scope |
| `probeSelector` | Selects no Probes | Selects all Probes in namespace scope |
| `scrapeConfigSelector` | Selects no ScrapeConfigs | Selects all ScrapeConfigs in namespace scope |
| `ruleSelector` | Selects no PrometheusRules | Selects all PrometheusRules in namespace scope |
| `serviceMonitorNamespaceSelector` | Only the Prometheus CR's namespace | Selects all namespaces |
| `podMonitorNamespaceSelector` | Only the Prometheus CR's namespace | Selects all namespaces |
| `ruleNamespaceSelector` | Only the Prometheus CR's namespace | Selects all namespaces |

**A null resource selector and a null namespace selector have completely different meanings.** For example, if Prometheus lives in `monitoring` and the ServiceMonitor lives in `apps`, setting only `serviceMonitorSelector: {}` will still skip the monitor because a null namespace selector restricts discovery to `monitoring`.

### 4.1. `namespaceSelector` Inside ServiceMonitor Is a Different Type

Inside `ServiceMonitor.spec.namespaceSelector`:

~~~yaml
namespaceSelector:
  matchNames: [apps, payments]
~~~

selects Services in those two namespaces. Whereas:

~~~yaml
namespaceSelector:
  any: true
~~~

selects Services in any namespace, subject to permissions and other settings. If omitted, a ServiceMonitor normally looks for Services in the **monitor's own namespace**.

Do not write `matchLabels` under `ServiceMonitor.spec.namespaceSelector` assuming it works like `Prometheus.spec.serviceMonitorNamespaceSelector`: those two fields use **different schemas and semantics**.

### 4.2. Legacy Case: Unmanaged Prometheus Configuration

When **all four selectors**—`serviceMonitorSelector`, `podMonitorSelector`, `probeSelector`, and `scrapeConfigSelector`—are null, the API reference documents **unmanaged configuration**: the user supplies gzipped config under Secret key `prometheus.yaml.gz`. This mode is **deprecated**. Never leave all four selectors null without understanding this side effect; use managed selectors or supported `additionalScrapeConfigs` when custom scrape jobs are genuinely required.

### 4.3. Widening Selectors Must Pair with Access and Load Controls

~~~yaml
spec:
  serviceMonitorSelector: {}
  serviceMonitorNamespaceSelector: {}
~~~

makes Prometheus select monitors from every namespace. This is not a safe default fix for a single missing label; it can pull in monitors from other teams along with unvetted targets and metric families. In multi-tenant clusters, check RBAC, allow-lists, credentials, ingest rates, and cardinality first.

## 5. Comparing Service, ServiceMonitor, and PrometheusRule Examples

### 5.1. Service Must Have the Right Labels and Port Name

~~~yaml
apiVersion: v1
kind: Service
metadata:
  name: checkout
  namespace: apps
  labels:
    app.kubernetes.io/name: checkout
spec:
  selector:
    app.kubernetes.io/name: checkout
  ports:
    - name: metrics
      port: 8080
      targetPort: http-metrics
      protocol: TCP
~~~

Assume the `checkout` Pod carries label `app.kubernetes.io/name=checkout` and a container port named `http-metrics` on `8080`. Distinguish:

- `Service.metadata.labels`: matched by **ServiceMonitor** to select the Service.
- `Service.spec.selector`: used by **Kubernetes** to select Pods and build EndpointSlices.
- `Service.spec.ports[].name=metrics`: the Service port name that **`ServiceMonitor.endpoints.port`** must reference.
- `targetPort=http-metrics`: the **container port** name inside the Pod.

The Service port name and container port name can **differ**. A ServiceMonitor referencing `port: http-metrics` in this example points to the wrong layer, even though the Pod does have a container port named `http-metrics`.

### 5.2. ServiceMonitor Selecting the Right Service Port

~~~yaml
apiVersion: monitoring.coreos.com/v1
kind: ServiceMonitor
metadata:
  name: checkout
  namespace: apps
  labels:
    team: payments
spec:
  namespaceSelector:
    matchNames: [apps]
  selector:
    matchLabels:
      app.kubernetes.io/name: checkout
  endpoints:
    - port: metrics
      path: /actuator/prometheus
      interval: 15s
      scrapeTimeout: 10s
      scheme: http
~~~

`metadata.labels.team=payments` lets the Prometheus CR select the ServiceMonitor, while `spec.selector` selects the Service. `/actuator/prometheus` must actually exist on the application and is not the default path for every exporter.

### 5.3. Lab PrometheusRule Carrying the Metadata Label for Operator Selection

~~~yaml
apiVersion: monitoring.coreos.com/v1
kind: PrometheusRule
metadata:
  name: checkout-rules
  namespace: apps
  labels:
    team: payments
spec:
  groups:
    - name: checkout.lab.rules
      interval: 30s
      rules:
        - record: checkout:lab:constant
          expr: vector(1)
        - alert: CheckoutLabAlwaysFiring
          expr: vector(1)
          for: 1m
          labels:
            severity: info
          annotations:
            summary: "Test alert, do not use in production"
~~~

This is an always-true **lab** rule designed to separate "not loaded" from "expression returned no series." Never route this rule to production paging.

### 5.4. Prometheus CR Selecting Monitors/Rules by Labels and Namespaces

~~~yaml
apiVersion: monitoring.coreos.com/v1
kind: Prometheus
metadata:
  name: k8s
  namespace: monitoring
spec:
  serviceAccountName: prometheus-k8s
  serviceMonitorSelector:
    matchLabels:
      team: payments
  serviceMonitorNamespaceSelector:
    matchLabels:
      observability: enabled
  ruleSelector:
    matchLabels:
      team: payments
  ruleNamespaceSelector:
    matchLabels:
      observability: enabled
~~~

This snippet illustrates selectors only, not a complete production Prometheus CR. Namespace `apps` must carry the **namespace metadata label** `observability=enabled`. Putting `observability=enabled` on the ServiceMonitor itself does not satisfy a namespace selector matching namespace labels.

### 5.5. Inspecting All Three Live Sources

~~~bash
kubectl get prometheus -A
kubectl -n monitoring get prometheus k8s -o yaml
kubectl get ns apps --show-labels
kubectl -n apps get servicemonitor checkout -o yaml
kubectl -n apps get prometheusrule checkout-rules -o yaml
kubectl -n apps get service checkout -o yaml
kubectl -n apps get pods -l app.kubernetes.io/name=checkout -o wide
kubectl -n apps get endpointslices \
  -l kubernetes.io/service-name=checkout -o wide
~~~

Do not run `kubectl apply` or mutate labels in production to "see if it shows up" before diagnosing the cause. The commands above are read-only; verify your cluster context and permissions first.

## 6. Was the Resource Selected and Reconciled by the Operator?

### 6.1. Inspect the Live Prometheus CR

~~~bash
kubectl -n monitoring get prometheus k8s -o yaml
~~~

Check:

~~~text
spec.serviceMonitorSelector
spec.serviceMonitorNamespaceSelector
spec.podMonitorSelector
spec.podMonitorNamespaceSelector
spec.ruleSelector
spec.ruleNamespaceSelector
spec.paused
spec.ignoreNamespaceSelectors
~~~

`spec.paused=true` can halt Operator reconciliation. `ignoreNamespaceSelectors=true` stops a ServiceMonitor or PodMonitor from expanding discovery across namespaces via its own `spec.namespaceSelector`.

### 6.2. Compare CR Labels Against Namespace Labels

~~~bash
kubectl -n apps get servicemonitor checkout --show-labels
kubectl -n apps get prometheusrule checkout-rules --show-labels
kubectl get ns apps --show-labels
~~~

Example:

~~~text
Prometheus selector: team=payments
ServiceMonitor: team=payments
PrometheusRule: team=checkout
Namespace apps: observability=enabled
~~~

Here the monitor is selected while the rule is ignored. Fix `PrometheusRule.metadata.labels` or the selector policy via your workflow; **do not** edit labels inside `spec.groups[].rules[].labels` expecting the CR to be selected.

### 6.3. Check Rejected Resources and Events

Prometheus Operator can reject an invalid ServiceMonitor, PodMonitor, PrometheusRule, Probe, or ScrapeConfig and emit a Kubernetes Event:

~~~bash
kubectl -n apps get events \
  --field-selector involvedObject.name=checkout
kubectl -n apps get events \
  --field-selector involvedObject.name=checkout-rules
kubectl -n apps describe servicemonitor checkout
kubectl -n apps describe prometheusrule checkout-rules
~~~

Kubernetes Events have a limited TTL, and if an admission webhook blocks creation beforehand, the Operator may emit no Event for that object. Lack of Events does not prove a manifest is valid.

### 6.4. Operator Watch Scope, RBAC, and Logs

If selectors match yet reconciliation does not happen, check:

- Operator Deployment args restricting watched namespaces.
- Operator ServiceAccount permissions to list/watch monitoring CRDs.
- Operator permissions to create/update Secrets and ConfigMaps.
- API server watch/cache health, Prometheus CR status/conditions, and controller reconciliation errors.
- Unmanaged mode or a paused Prometheus CR.

Find the actual Deployment name in the cluster:

~~~bash
kubectl -n monitoring get deployments
kubectl -n monitoring get pods -o wide
kubectl -n monitoring logs deployment/OPERATOR_DEPLOYMENT \
  --since=30m
~~~

Replace `OPERATOR_DEPLOYMENT` with the real name rather than guessing chart defaults. Search for `forbidden`, `InvalidConfiguration`, failed reconciliations, or Secret/ConfigMap generation failures before restarting anything.

## 7. Inspecting Operator-Generated Configuration in the Kubernetes Secret

### 7.1. Where Is the Generated Secret?

For Prometheus CR `k8s` in namespace `monitoring`, the Operator commonly creates:

~~~text
Secret name: prometheus-k8s
Secret namespace: monitoring
Key: prometheus.yaml.gz
~~~

The name comes from the **Prometheus CR name**, not necessarily the Helm release. List live Prometheus CRs first:

~~~bash
kubectl get prometheus -A
kubectl -n monitoring get secret prometheus-k8s
~~~

List keys without dumping contents:

~~~bash
kubectl -n monitoring get secret prometheus-k8s -o json \
  | jq -r '.data | keys[]'
~~~

In legacy unmanaged mode, the Secret may be user-managed instead of Operator-generated; check CR selectors, ownership annotations, and version before drawing conclusions.

### 7.2. Decoding `prometheus.yaml.gz` (Read-Only)

On Linux/macOS with `kubectl`, `jq`, `base64`, and `gzip`:

~~~bash
kubectl -n monitoring get secret prometheus-k8s -o json \
  | jq -r '.data["prometheus.yaml.gz"]' \
  | base64 --decode \
  | gzip --decompress \
  | grep -n 'checkout'
~~~

To inspect the needed section in detail, pipe the decoded output locally in a secure pager/grep rather than pasting the entire config into tickets or chat. The generated config may contain sensitive endpoints or secret material; never publish full payloads in public logs.

Windows shells require equivalent decoding steps or a Unix environment. First verify the `prometheus.yaml.gz` key exists, as a missing key or `null` from `jq` causes `gzip` errors unrelated to scraping.

### 7.3. Recognizing a Selected ServiceMonitor

The Operator usually generates `scrape_configs` entries with job names encoding type, namespace, name, and endpoint index. **Illustrative** example:

~~~yaml
scrape_configs:
  - job_name: serviceMonitor/apps/checkout/0
    kubernetes_sd_configs:
      - role: endpoints
        namespaces:
          names: [apps]
    relabel_configs:
      - source_labels: [__meta_kubernetes_service_label_app_kubernetes_io_name]
        regex: checkout
        action: keep
~~~

Exact job names, `endpoints` vs. `endpointslice` roles, relabel rules, and meta label names vary across Operator and Prometheus versions. Do not treat a specific string format as a permanent contract. Look for the **monitor name, namespace, Service label matcher, and port matcher** to confirm translation occurred.

### 7.4. Interpreting Findings at the Secret Stage

| Generated Secret State | Diagnosis | Next Step |
| --- | --- | --- |
| Secret missing | CR/Operator/RBAC or unmanaged edge unverified | Check Prometheus CR, Operator logs, Events |
| Secret exists, job missing | Resource unselected or rejected | Check selectors, labels, namespace, validation |
| Correct job exists, SD shows no target | Operator translated the monitor | Check live config, Services, EndpointSlices |
| Stale job present, recent CR edit missing | Reconciliation failed or CR paused | Check Events, watch permissions, Operator logs |
| Correct job in Secret, missing in live config | Mount, config-reloader, or reload path failed | Check `config-reloader` and Prometheus logs |

**Never edit the generated Secret directly**: the Operator can overwrite manual edits and leave hard-to-reproduce config drift. Fix the **source CR or Helm values**, wait for reconciliation, and re-verify.

## 8. Comparing the Desired Secret Against Live Running Configuration

### 8.1. Connect Directly to the Specific Prometheus Pod

~~~bash
kubectl -n monitoring get pods -o wide
kubectl -n monitoring port-forward pod/prometheus-k8s-0 9090:9090
~~~

The Pod name is illustrative; StatefulSet replica/shard naming may differ. Port-forward to an explicit Pod rather than a Service/LB so traffic cannot hit a different Prometheus instance.

In another terminal:

~~~bash
curl --silent --show-error \
  'http://127.0.0.1:9090/api/v1/status/config' \
  | jq -r '.data.yaml' \
  | grep -n 'checkout'
~~~

`/api/v1/status/config` returns the configuration **actually loaded by Prometheus**. If the generated Secret has `checkout` yet live config lacks it, the break sits between the volume mount, `config-reloader`, and reload. If both include it, move on to discovery and target relabeling.

### 8.2. Why a Updated Secret Leaves Prometheus on Old Config

- Secret or ConfigMap volume projection has not propagated into the Pod yet.
- The `config-reloader` sidecar is not running, missed file changes, or failed to call the reload endpoint.
- Prometheus rejected the reload because generated config or rules contain syntax errors.
- Prometheus loaded a different file path than the one you inspected.
- You port-forwarded to the wrong Pod/shard/replica or hit stale cached responses through a proxy.
- The Operator wrote the Secret yet controller/volume reconciliation is still pending.

Do not restart the entire monitoring stack as a first step: doing so can destroy diagnostic evidence and cause an unintended outage.

### 8.3. Prometheus Reload Metrics

~~~promql
prometheus_config_last_reload_successful
~~~

~~~promql
prometheus_config_last_reload_success_timestamp_seconds
~~~

If `last_reload_successful=0`, the most recent reload failed. If it equals `1`, **that only proves the last reload succeeded**, not that targets or firing rules exist.

Check flags and runtime info via the API if needed:

~~~bash
curl --silent --show-error \
  'http://127.0.0.1:9090/api/v1/status/flags' | jq '.data'
~~~

Do not infer from the Secret contents that every Prometheus Pod has loaded the same version; in HA/sharded setups, verify each Pod individually.

### 8.4. Inspect `config-reloader` and Prometheus Logs

List actual container names first:

~~~bash
kubectl -n monitoring get pod prometheus-k8s-0 \
  -o jsonpath='{.spec.containers[*].name}'
~~~

Then read logs from the real containers, commonly `config-reloader` and `prometheus`:

~~~bash
kubectl -n monitoring logs pod/prometheus-k8s-0 \
  -c config-reloader --since=30m
kubectl -n monitoring logs pod/prometheus-k8s-0 \
  -c prometheus --since=30m
~~~

Look for reload failures, parse errors, permission issues, missing `rule_files` paths, or reloader failures contacting the reload endpoint. If a Pod restarted, pass `--previous` to inspect the prior container logs while still available.

## 9. Job Exists Yet Service Discovery Finds No Service or Pod

### 9.1. Verify ServiceMonitor Spec and Service Labels

~~~bash
kubectl -n apps get servicemonitor checkout -o yaml
kubectl -n apps get services --show-labels
kubectl -n apps get service checkout -o yaml
~~~

If the monitor uses:

~~~yaml
spec:
  selector:
    matchLabels:
      app.kubernetes.io/name: checkout
~~~

there must be at least one matching **Service** in the selected namespaces. A Deployment or Pod with that label **is not enough** if the Service's metadata lacks it.

If the monitor omits `namespaceSelector`, it typically discovers Services only in the **monitor's namespace**; for cross-namespace Services, configure `matchNames` or `any` consistently with tenant and RBAC policies.

### 9.2. Trace Service Selector -> Pods -> EndpointSlices

~~~bash
kubectl -n apps get service checkout -o yaml
kubectl -n apps get pods \
  -l app.kubernetes.io/name=checkout -o wide
kubectl -n apps get endpointslices \
  -l kubernetes.io/service-name=checkout -o yaml
~~~

A Service with a mismatched `Service.spec.selector` will have empty endpoints. A Pod that is not Ready is excluded from ready endpoints per Kubernetes rules. A selectorless Service can use manually managed Endpoints/EndpointSlices, which have specific ServiceMonitor settings and Operator constraints for non-Pod-backed endpoints.

**Having no endpoints** is distinct from **having an endpoint whose HTTP scrape fails**. First confirm Kubernetes has exposed an address and port for Prometheus discovery.

### 9.3. ServiceMonitor `endpoints.port` References the **Service Port Name**

In our example:

~~~yaml
apiVersion: v1
kind: Service
spec:
  ports:
    - name: metrics
      port: 8080
      targetPort: http-metrics
~~~

Correct ServiceMonitor:

~~~yaml
spec:
  endpoints:
    - port: metrics
~~~

Incorrect ServiceMonitor:

~~~yaml
spec:
  endpoints:
    - port: http-metrics
~~~

`http-metrics` belongs to the Pod/container; that references the wrong layer. A port-name mismatch usually causes the target to be dropped in relabeling or yield zero active endpoints. Check generated relabel rules and **Dropped targets**, not just Active Targets.

### 9.4. Service Endpoint Selection Differs from Direct PodMonitor

With `ServiceMonitor`, a matching Pod whose Service metadata fails to match produces zero targets. With `PodMonitor`, no Service is needed, but **Pod metadata labels and container port names** must match; see Section 11.

### 9.5. Prometheus Performs Discovery Using Its Own ServiceAccount

The Operator selecting a monitor does not guarantee the **Prometheus Pod's ServiceAccount** has RBAC permission to list/watch:

- Services.
- Pods.
- Endpoints and/or EndpointSlices (depending on generated SD role).
- Namespaces and any other objects needed for discovery.

Without permission, Prometheus logs `forbidden` errors during discovery and targets disappear even though generated config is valid. Check the Pod's actual ServiceAccount and its permissions in target namespaces, not your personal `kubectl` privileges.

Check using impersonation if you hold cluster-admin/impersonation rights:

~~~bash
kubectl auth can-i list services -n apps \
  --as=system:serviceaccount:monitoring:prometheus-k8s

kubectl auth can-i watch endpointslices -n apps \
  --as=system:serviceaccount:monitoring:prometheus-k8s
~~~

Impersonation itself can be denied if your user lacks `impersonate` permissions; **your own permission-denied error does not prove the Prometheus ServiceAccount lacks access**. Confirm the real ServiceAccount name from the Pod/CR first.

### 9.6. Check Operator and Prometheus Namespace Restrictions

Even when a ServiceMonitor sets `namespaceSelector.any=true`:

- `Prometheus.spec.ignoreNamespaceSelectors=true` restricts discovery back to the monitor's namespace.
- Kubernetes RBAC can block discovery outside allowed namespaces.
- Operator watch restrictions can prevent selecting monitor CRs in other namespaces.
- NetworkPolicy can permit Kubernetes API discovery while blocking subsequent HTTP scrapes.

So "we enabled `any: true`" does not guarantee all Pods will be scraped.

## 10. Service Discovery: Missing Target, Dropped Target, or DOWN Target?

### 10.1. Use Both the Service Discovery and Targets UIs

After port-forwarding to the specific Prometheus Pod:

~~~text
http://127.0.0.1:9090/service-discovery
http://127.0.0.1:9090/targets
http://127.0.0.1:9090/config
http://127.0.0.1:9090/rules
http://127.0.0.1:9090/alerts
~~~

UI paths may differ if Prometheus uses `--web.external-url` or a route prefix; the HTTP API endpoints are generally more consistent across versions.

**Service Discovery** shows targets before and after target relabeling, notably `__meta_kubernetes_*` meta-labels. **Targets** shows active/down targets, scrape URLs, Last Scrape, and Last Error. The Dropped targets list can be capped by display or configuration limits, so not seeing a target in Dropped targets **does not** prove it was never dropped.

### 10.2. Targets API for Evidence

~~~bash
curl --silent --show-error \
  'http://127.0.0.1:9090/api/v1/targets?state=any' \
  | jq '.data.activeTargets[] |
        {labels,discoveredLabels,scrapeUrl,health,lastError,lastScrape}'
~~~

To inspect dropped targets:

~~~bash
curl --silent --show-error \
  'http://127.0.0.1:9090/api/v1/targets?state=dropped' \
  | jq '.data.droppedTargets[] | {discoveredLabels,labels}'
~~~

Exact API fields vary across Prometheus versions; never confuse `discoveredLabels` (pre-relabel) with `labels` (post-relabel, identifying the series).

### 10.3. Decision Tree at the Target Stage

~~~mermaid
flowchart TD
    J{"Is the job in live config?"} -->|"No"| A["Inspect Secret/reload"]
    J -->|"Yes"| D{"Does Discovery find targets?"}
    D -->|"No"| B["Service/Pod/EndpointSlice/namespace/RBAC"]
    D -->|"Yes"| DR{"Was target dropped?"}
    DR -->|"Yes"| C["Relabel keep/drop, port/labels"]
    DR -->|"No"| T{"Health UP?"}
    T -->|"No"| E["HTTP path/TLS/auth/network/limits"]
    T -->|"Yes"| F["Scrape OK; check metric labels/TSDB"]
~~~

### 10.4. Why Was a Target Dropped?

Generated `relabel_configs` may:

- Keep only Services matching exact metadata labels.
- Keep only the **named Service port** specified on the ServiceMonitor.
- Filter by namespaces or pod readiness/state.
- Filter via `matchExpressions`, `jobLabel`, or custom relabel rules.
- Drop targets via user-supplied `relabelings`.

Read the **generated config** to see the actual rule chain rather than reading only the source manifest. Relabeling executes in order. When a `keep`/`drop` rule drops a target, it disappears from Active Targets completely, so no `up=0` series is emitted for it.

### 10.5. Target Exists Yet Health Is DOWN

Example:

~~~text
Endpoint: http://10.1.2.3:8080/actuator/prometheus
Health: DOWN
Last error: context deadline exceeded
~~~

This is a **post-discovery scrape failure**, not a selector mismatch. Check:

- Are `scheme` (`http`/`https`) and port right?
- Does `/actuator/prometheus` or `/metrics` exist and return valid Prometheus text format?
- Do NetworkPolicies, firewalls, or service mesh mTLS/sidecars allow traffic from the Prometheus Pod to the target Pod IP?
- Are HTTP auth tokens/TLS certs stored in a Secret in the right namespace?
- Is `scrapeTimeout` <= `scrapeInterval` and sufficient for the endpoint?
- Are body, sample, target, or label limits causing the whole scrape to fail?
- Is the exporter returning non-200 HTTP status or malformed response bodies?

Running `kubectl port-forward svc/checkout` from a laptop proves **the Service responds via your local path**, not that the **network path from the Prometheus Pod** to the Pod endpoint works; verify Pod networking and policies directly.

### 10.6. `up=0`, Missing `up`, and Dropped Metric Are All Distinct

| Status | Query Result | Diagnosis |
| --- | --- | --- |
| Active target scraped cleanly | `up=1` | Connection and parse succeeded on last scrape |
| Active target scrape failed | `up=0` | Target discovered, scrape failed |
| Target absent after discovery/relabel | No `up` series exists | Target undiscovered, dropped, or removed |
| Scrape OK yet app metric missing | `up=1`, app metric empty | Instrumentation, path, `metricRelabelings`, metric name/labels |
| Wrong labels in PromQL query | Empty vector | Do not assume target is down |

Use expected-target inventory monitoring to catch "unselected monitor" failures, because `up==0` **never fires** for targets absent from configuration/discovery.

### 10.7. Checking Post-Scrape Metric Names

When the target is `UP` yet Grafana shows No data:

~~~promql
up
~~~

~~~promql
scrape_samples_scraped
~~~

~~~promql
scrape_samples_post_metric_relabeling
~~~

~~~promql
count({__name__=~"http_server_requests_.*"})
~~~

Those two scrape counters reveal sample counts **before** and **after** metric relabeling. If post-relabel drops sharply, inspect `metricRelabelings` on the ServiceMonitor; do not assume the application failed to emit the metric just because TSDB lacks it.

## 11. PodMonitor: Similar Failures, Directly Selecting Pods

### 11.1. PodMonitor Requires No Service

~~~yaml
apiVersion: monitoring.coreos.com/v1
kind: PodMonitor
metadata:
  name: checkout-direct
  namespace: apps
  labels:
    team: payments
spec:
  namespaceSelector:
    matchNames: [apps]
  selector:
    matchLabels:
      app.kubernetes.io/name: checkout
  podMetricsEndpoints:
    - port: http-metrics
      path: /actuator/prometheus
      interval: 15s
~~~

Here `podMetricsEndpoints.port=http-metrics` references the **Pod/container port name** seen by Kubernetes discovery, not the Service port name `metrics`.

`Prometheus.spec.podMonitorSelector` and `podMonitorNamespaceSelector` must select the `PodMonitor`; they behave like ServiceMonitor selectors, yet **the two selector sets are independent**.

### 11.2. PodMonitor Exists in Cluster Yet Generated Config Misses It

Common causes:

- Prometheus CR enables ServiceMonitors only and has not enabled PodMonitors.
- `PodMonitor.metadata.labels` does not match `podMonitorSelector`.
- The PodMonitor's namespace does not match `podMonitorNamespaceSelector`.
- Operator does not watch that namespace or rejected the PodMonitor.
- Helm chart rendered a selector matching only a `release` label.

Never modify ServiceMonitor selectors trying to fix an unselected PodMonitor.

### 11.3. PodMonitor Job Exists Yet Zero Targets Appear

Check:

~~~bash
kubectl -n apps get podmonitor checkout-direct -o yaml
kubectl -n apps get pods --show-labels
kubectl -n apps get pod -l app.kubernetes.io/name=checkout -o yaml
~~~

Confirm the named container port `http-metrics` is defined in the Pod spec; PodMonitor selects Pod labels directly without needing Service labels. Also inspect Pod phase, readiness, namespace scope, generated relabel rules, and SD roles.

### 11.4. Probe and ScrapeConfig Also Have Independent Selectors

- **Probe** CR handles blackbox-style probing; `Prometheus.spec.probeSelector` and `probeNamespaceSelector` gate CR selection independently of ServiceMonitor.
- **ScrapeConfig** CR defines custom scrape jobs; `scrapeConfigSelector` and `scrapeConfigNamespaceSelector` determine selection, with support depending on Operator version.
- **PrometheusAgent** CR shares similar scrape configuration, yet has no local PromQL or rule evaluation like Prometheus Server.
- **AlertmanagerConfig** CR configures routing, inhibition, and receivers in Alertmanager; it **does not create** a PrometheusRule and never adds rules to the Rules page.

Identify the exact resource type before modifying selectors.

## 12. PrometheusRule Missing: Inspect the Separate Rule Pipeline

### 12.1. An Existing PrometheusRule CR Does Not Mean Rules Loaded

Core pipeline:

~~~mermaid
flowchart LR
    P["Prometheus CR<br/>ruleSelector / namespace"] --> O["Operator selects rules"]
    R["PrometheusRule CR"] --> O
    O --> V["Validation"]
    V --> C["Generated rulefiles ConfigMaps"]
    C --> M["Mounted /etc/prometheus/rules/..."]
    M --> RL["config-reloader"]
    RL --> E["Prometheus active rule groups"]
    E --> A["Rules / Alerts UI"]
~~~

**Rule files and scrape configs do not live in the same file.** The generated `prometheus.yaml.gz` Secret typically lists `rule_files` globs pointing to mounted ConfigMap directories, while `PrometheusRule.spec.groups` contents are written by the Operator into rulefile ConfigMaps.

### 12.2. Gate 1: Match `ruleSelector` and `ruleNamespaceSelector`

~~~bash
kubectl -n monitoring get prometheus k8s -o yaml
kubectl -n apps get prometheusrule checkout-rules -o yaml
kubectl get ns apps --show-labels
~~~

In Prometheus:

~~~yaml
ruleSelector:
  matchLabels:
    team: payments
ruleNamespaceSelector:
  matchLabels:
    observability: enabled
~~~

In PrometheusRule:

~~~yaml
metadata:
  labels:
    team: payments
~~~

Namespace `apps` carries `observability=enabled`. If `ruleSelector` is null, **no rule CRs are selected** by default; if `ruleNamespaceSelector` is null, only the Prometheus CR's own namespace is searched.

### 12.3. Gate 2: Rejection and Admission Webhooks

Inspect:

~~~bash
kubectl -n apps get events \
  --field-selector involvedObject.name=checkout-rules

kubectl -n apps describe prometheusrule checkout-rules
kubectl -n monitoring logs deployment/OPERATOR_DEPLOYMENT \
  --since=30m
~~~

A CR blocked by an admission webhook may **not exist in the cluster at all**. Where webhooks are absent or validation differs, the Operator may reject a rule during reconciliation and emit an Event. Typical issues include PromQL syntax errors, invalid recording rule names, malformed group/rule specs, or version-specific Operator constraints.

### 12.4. Gate 3: Generated `rulefiles` ConfigMaps

Operator deployments typically generate ConfigMaps named like:

~~~text
prometheus-k8s-rulefiles-0
prometheus-k8s-rulefiles-1
...
~~~

Exact counts, prefixes, key names, and mount paths depend on Operator version. **Do not assume `rulefiles-0` always exists** when zero rules have been selected. List them:

~~~bash
kubectl -n monitoring get configmaps \
  | grep 'prometheus-k8s-rulefiles'

kubectl -n monitoring get configmap \
  prometheus-k8s-rulefiles-0 -o json \
  | jq -r '.data | keys[]'
~~~

Once located, inspect the key names matching namespace, CR name, and rule groups without dumping entire payloads if sensitive annotations exist. If selectors match yet ConfigMaps are missing, check Operator Events, logs, and generated volume references.

### 12.5. Gate 4: `rule_files` in Generated Config

~~~bash
kubectl -n monitoring get secret prometheus-k8s -o json \
  | jq -r '.data["prometheus.yaml.gz"]' \
  | base64 --decode \
  | gzip --decompress \
  | grep -A 12 '^rule_files:'
~~~

Illustrative output:

~~~yaml
rule_files:
  - /etc/prometheus/rules/prometheus-k8s-rulefiles-0/*.yaml
~~~

If the ConfigMap contains the rule yet `rule_files` omits that mounted path, Prometheus will not load it. Never hand-create or edit generated rulefiles; inspect Operator reconciliation and Pod volume mounts/config.

### 12.6. Gate 5: Is the Rule Active Inside Prometheus?

After port-forwarding to the right Pod:

~~~bash
curl --silent --show-error \
  'http://127.0.0.1:9090/api/v1/rules' \
  | jq -r '.data.groups[].name'

curl --silent --show-error \
  'http://127.0.0.1:9090/api/v1/alerts' \
  | jq '.data.alerts'
~~~

The `/rules` page displays loaded rule groups, recording rules, and alerting rules; `/alerts` shows alerting state (Inactive/Pending/Firing). If a rule appears yet stays **Inactive**, the issue is typically not rule selection.

### 12.7. Do Not Run `promtool` Directly Against the CR Wrapper

`promtool check rules` expects standard Prometheus rule file format starting with top-level `groups:`, whereas a Kubernetes `PrometheusRule` manifest wraps it in `apiVersion/kind/metadata/spec.groups`.

To validate with `promtool`, extract **`spec.groups`** into a standard rule file or validate the generated rulefile safely. Running:

~~~bash
promtool check rules prometheusrule-kubernetes-cr.yaml
~~~

directly can fail with format errors even when the CR itself is valid. Always align PromQL functions and fields with your running Prometheus and Operator versions.

## 13. Rule Loaded Yet Misbehaving: Separate Evaluation from Notification

### 13.1. Recording Rule vs. Alerting Rule

Using the lab rule:

~~~yaml
groups:
  - name: checkout.lab.rules
    rules:
      - record: checkout:lab:constant
        expr: vector(1)
      - alert: CheckoutLabAlwaysFiring
        expr: vector(1)
        for: 1m
~~~

Query on the Prometheus instance that loaded it:

~~~promql
checkout:lab:constant
~~~

and:

~~~promql
ALERTS{alertname="CheckoutLabAlwaysFiring"}
~~~

A recording rule writes a **new time series** after its first evaluation. An alerting rule stays **Pending** for the `for: 1m` duration before transitioning to **Firing** if the expression remains continuously true. Querying `ALERTS` alone is inconclusive if the rule never transitioned, carries different labels, or misses the query window/retention; the Rules/Alerts UI and API are more direct checks.

### 13.2. Rule Visible on Rules Page Yet Not Firing

Inspect in order:

1. Run the raw `expr` expression in the **exact Prometheus instance** evaluating the rule.
2. Check label matchers (a ServiceMonitor's `job` does not always equal the Service or app name).
3. Check range windows, lookback, staleness, and whether `up` has series.
4. Check `for`: an expression true for only a few seconds stays Pending.
5. Check evaluation interval, group timing, and rule evaluation failure metrics.
6. Check enforced namespace labels or recording-rule outputs differing from expectations.
7. Ensure the rule defines `alert` or `record` properly rather than mixing in Alertmanager config.

Seeing a rule listed only proves **it was loaded**, not that its expression returns series or that an alert will notify.

### 13.3. Rule Evaluation Metrics

~~~promql
rate(prometheus_rule_evaluation_failures_total[5m])
~~~

~~~promql
prometheus_rule_group_last_evaluation_timestamp_seconds
~~~

~~~promql
prometheus_rule_group_last_duration_seconds
~~~

Compare `last_duration_seconds` against `prometheus_rule_group_interval_seconds` if those metrics/labels exist in your version. If evaluation duration approaches or exceeds the interval, rules lag behind; evaluate CPU, query cost, and cardinality.

### 13.4. Firing Yet Receiving No Notification

If Prometheus's Alerts page shows Firing yet Alertmanager does not send notifications:

- Check `Prometheus.spec.alerting.alertmanagers` / configured Alertmanager targets.
- Inspect Alertmanager active alerts, receivers, routing, grouping, silences, and inhibition rules.
- Check HTTP, TLS, auth, and network connectivity to Alertmanager.
- In HA deployments, replica labels can differentiate identical alerts from two Prometheus servers; verify `alert_relabel_configs`.
- Never tweak `ruleSelector` to fix Alertmanager routing. That is a separate pipeline.

**Agent Mode has no local alerting or recording-rule evaluation**, so do not look for a Rules page or expect `PrometheusRule` objects to evaluate on an Agent.

## 14. `kube-prometheus-stack` Helm: The Live CR Is the Source of Truth

### 14.1. Common Case: Missing `release` Label

Certain versions and defaults of `kube-prometheus-stack` render the Prometheus CR like this:

~~~yaml
spec:
  serviceMonitorSelector:
    matchLabels:
      release: monitoring-stack
~~~

In that setup, a ServiceMonitor needs:

~~~yaml
metadata:
  labels:
    release: monitoring-stack
~~~

If it has `metadata.labels.team=payments` without `release=monitoring-stack`, it **will not be selected**. Still, never add a `release` label blindly: your Prometheus CR may use custom `team` selectors or a newer chart default.

**Read the rendered/live Prometheus CR** to confirm the exact labels required.

### 14.2. Helm Values Are Not the Final Rendered Output

Read-only commands:

~~~bash
helm list -n monitoring
helm get values monitoring-stack -n monitoring --all
helm get manifest monitoring-stack -n monitoring
kubectl -n monitoring get prometheus k8s -o yaml
~~~

Compare all five layers:

~~~text
Helm values            -> user inputs / chart defaults
Helm rendered manifest -> intended Prometheus CR manifest
Kubernetes live CR     -> actual object currently in cluster
Generated Secret       -> config reconciled by Operator
Prometheus status API  -> config loaded by Prometheus
~~~

These five layers can diverge due to Helm templates, release revisions, admission/defaulting webhooks, manual patches/drift, Operator validation, or reload failures. Any claim of "I set that in values" must be verified against at least the **live CR + generated Secret**.

### 14.3. Legacy Helm Flags: `*SelectorNilUsesHelmValues`

Older chart versions used:

~~~yaml
prometheus:
  prometheusSpec:
    serviceMonitorSelectorNilUsesHelmValues: false
    podMonitorSelectorNilUsesHelmValues: false
    ruleSelectorNilUsesHelmValues: false
~~~

to disable implicit Helm release label matching and widen selectors. However, the **`kube-prometheus-stack` 62.x to 63.x upgrade guide** deprecated `*SelectorNilUsesHelmValues` properties and introduced updated chart value syntax:

~~~yaml
prometheus:
  prometheusSpec:
    serviceMonitorSelector:
      matchLabels: null
    podMonitorSelector:
      matchLabels: null
    ruleSelector:
      matchLabels: null
~~~

In applicable chart versions, `matchLabels: null` in **Helm values** renders an empty selector `{}`. That is **not the same** as setting `serviceMonitorSelector: null` in the **live Prometheus CR**: `null` on the live CR means "select nothing" (and triggers deprecated unmanaged mode if all four scrape selectors are null).

Because defaults change across chart releases, verify **your chart version and rendered Prometheus spec**. A blog post written for chart 55.x does not automatically apply to chart 94.x; never upgrade Helm charts or alter production selectors blindly from examples.

### 14.4. Matching a Specific Release Label vs. Selecting Everything

Both approaches have valid uses:

- **Curated selection of monitors/rules:** specify explicit `matchLabels` and enforce corresponding metadata labels on resources.
- **Select all resources in namespace scope:** use empty selector `{}` only after reviewing RBAC, tenancy, and cardinality limits.

Neither is universally "always right." In multi-team environments, prefer scoped selectors, pin chart/Operator versions, and verify generated ConfigMaps/Secrets.

### 14.5. Operator, Prometheus, and Chart Versions Can Differ

If the Operator or CRD schema is older, a new field in a monitor or rule may:

- Be rejected by an admission webhook.
- Be rejected by the Operator with an Event.
- Fail Prometheus config/rule parsing during reload because the server binary is older.
- Behave differently between `Endpoints` and `EndpointSlice` discovery.
- Lack self-metrics or flags documented in newer guides.

Before altering schemas, record `Prometheus version`, `Operator image/version`, `Helm chart version`, and `CRD generation`. Do not upgrade the entire stack hastily just to fix a mismatched label.

## 15. RBAC and API Discovery: Separate the Two ServiceAccounts

### 15.1. Can the Operator Read CRs and Write Config?

The Operator typically needs permission to:

- List/watch `Prometheus`, `ServiceMonitor`, `PodMonitor`, `PrometheusRule`, and other CRDs in use.
- Get/list/watch Namespaces as required by watch/selector scope.
- Create/update/get Secrets and ConfigMaps storing generated configs and rulefiles.
- Reconcile StatefulSets, Services, and related objects.

Missing RBAC here prevents **generating configs or rulefiles**. Operator logs usually show RBAC `forbidden` or reconciliation errors.

### 15.2. Does the Prometheus Pod Have Kubernetes Service Discovery Rights?

Prometheus is **separate from** the Operator: Prometheus itself needs list/watch permissions on Services, Pods, Endpoints or EndpointSlices, and Namespaces matching the Operator-generated SD roles.

If the Secret has the job and live config loaded it yet SD finds zero endpoints, inspect the Prometheus Pod's ServiceAccount:

~~~bash
kubectl -n monitoring get pod prometheus-k8s-0 \
  -o jsonpath='{.spec.serviceAccountName}'
~~~

Then a cluster admin with impersonation rights can test:

~~~bash
kubectl auth can-i list services -n apps \
  --as=system:serviceaccount:monitoring:prometheus-k8s

kubectl auth can-i watch endpointslices -n apps \
  --as=system:serviceaccount:monitoring:prometheus-k8s

kubectl auth can-i list pods -n apps \
  --as=system:serviceaccount:monitoring:prometheus-k8s
~~~

Replace the example SA name with actual output. If the tester **lacks impersonation rights**, `kubectl auth can-i --as` fails on impersonation itself; do not mistake that error for proof that Prometheus's ServiceAccount lacks list/watch permissions. Have an admin verify RBAC on the exact cluster and namespace.

### 15.3. Valid RBAC Does Not Prove Scrape Network Reachability

If Kubernetes discovery finds the target yet `up=0`, actual HTTP traffic may be blocked by NetworkPolicy, Service Mesh, mTLS, firewalls, or proxies.

A ServiceAccount authorized to list/watch the **Kubernetes API** does not imply TCP reachability to Pod IPs and ports. Inspect target health / Last Error, NetworkPolicies in `monitoring` and `apps`, security contexts, TLS, and metrics endpoints.

### 15.4. Watch Out for Managed Namespace Boundaries

- Operator watch namespaces differ from Prometheus target scrape namespaces.
- Prometheus CR namespace selectors pick **where monitor CRs live**, not necessarily where exporters run.
- A monitor's `namespaceSelector` picks where **target Services/Pods live**.
- `ignoreNamespaceSelectors` and cluster-admin RBAC can block cross-namespace scraping even if the monitor asks for `any: true`.
- Multi-tenancy policies restrict monitor CRs to prevent one team from making Prometheus read unauthorized secrets or scrape prohibited endpoints.

Document security and tenant boundaries in your runbook; never advise disabling cross-namespace controls as a default troubleshooting step.

## 16. Quick Diagnostic Runbook for Missing Targets or Rules

### 16.1. Record Scope and Avoid Destroying Evidence

Before editing configs, capture:

~~~text
Cluster/context:
Prometheus namespace:
Prometheus CR name:
Prometheus Pod/replica/shard:
Operator Deployment/version:
Helm release/chart version (if any):
Resource kind (ServiceMonitor/PodMonitor/PrometheusRule):
Resource namespace/name:
Time resource was created/edited:
Expected job/rule name:
Actual generated config:
Actual live config:
Service Discovery/Targets/Rules state:
Operator events / reloader error:
Owner and canary/rollback plan:
~~~

Do not paste raw generated Secrets into public tickets; redact sensitive values and copy only relevant non-secret snippets. With multiple shards or replicas, investigate the exact instance feeding Grafana or alerting.

### 16.2. Branch A — ServiceMonitor Missing from Generated Config

**Read order:**

~~~bash
kubectl get prometheus -A
kubectl -n monitoring get prometheus k8s -o yaml
kubectl -n apps get servicemonitor checkout -o yaml
kubectl get ns apps --show-labels
kubectl -n apps get events \
  --field-selector involvedObject.name=checkout
~~~

Ask:

1. Does `serviceMonitorSelector` match the ServiceMonitor's metadata labels?
2. Does `serviceMonitorNamespaceSelector` allow the ServiceMonitor's namespace?
3. Does the Operator watch and have RBAC permissions in this namespace?
4. Was the resource rejected or does it have an invalid spec?
5. Is Prometheus paused or running in unmanaged config mode?
6. Did Helm render a different selector than expected from values?

Once a selector mismatch is proven, update the **owned source manifest or Helm values**, not the generated Secret.

### 16.3. Branch B — Job Exists in Secret Yet Missing from Live Config

Check:

~~~bash
kubectl -n monitoring get pods
kubectl -n monitoring logs pod/prometheus-k8s-0 \
  -c config-reloader --since=30m
kubectl -n monitoring logs pod/prometheus-k8s-0 \
  -c prometheus --since=30m
~~~

And the live API:

~~~bash
curl --silent --show-error \
  'http://127.0.0.1:9090/api/v1/status/config' \
  | jq -r '.data.yaml' \
  | grep 'checkout'
~~~

If reload failed, fix the invalid config/rule or volume/mount/reloader root cause. Restart a Pod only under an approved change procedure after preserving evidence; never delete Operator-managed Secrets.

### 16.4. Branch C — Job Exists in Live Config, No Targets Discovered

~~~bash
kubectl -n apps get service checkout --show-labels
kubectl -n apps get service checkout -o yaml
kubectl -n apps get pods -l app.kubernetes.io/name=checkout -o wide
kubectl -n apps get endpointslices \
  -l kubernetes.io/service-name=checkout -o yaml
~~~

Cross-check Service labels against `ServiceMonitor.spec.selector`, target namespace against `ServiceMonitor.spec.namespaceSelector`, and Service port name against `endpoints[].port`. Verify the Prometheus ServiceAccount's API permissions and check Prometheus Service Discovery for candidates.

### 16.5. Branch D — Target Dropped During Relabeling

Open Prometheus Service Discovery or run:

~~~bash
curl --silent --show-error \
  'http://127.0.0.1:9090/api/v1/targets?state=dropped' \
  | jq '.data.droppedTargets'
~~~

Inspect `discoveredLabels` and the generated relabel chain:

- Does the keep label match `__meta_kubernetes_service_*`?
- Is the port name matched and kept?
- Are namespace and SD role correct?
- Is a custom `relabelings` rule dropping it?

Do not add an `up==0` alert expecting to catch a dropped target: while inactive, no `up` series exists.

### 16.6. Branch E — Target Active Yet DOWN

Check Last Error and Last Scrape:

- `connection refused`: port/listener closed or Pod listening on wrong interface.
- `context deadline exceeded`: timeout, network blockage, or slow endpoint.
- `404`: wrong `metrics_path`.
- `401/403`: auth, tenant header, token, or mTLS failure.
- `x509`: CA, hostname, or TLS verification mismatch.
- `server returned HTTP status 500`: exporter internal error.
- `body size/sample limit exceeded`: scrape limit triggered, failing the entire scrape.

Fix target, scheme, path, auth, network, or limits accordingly. If `up=1` yet the application metric is missing, check `metricRelabelings`, exact metric name, and exporter output.

### 16.7. Branch F — PrometheusRule Missing from Generated Rulefiles

~~~bash
kubectl -n monitoring get prometheus k8s -o yaml
kubectl -n apps get prometheusrule checkout-rules -o yaml
kubectl -n apps get events \
  --field-selector involvedObject.name=checkout-rules
kubectl -n monitoring get configmaps \
  | grep 'prometheus-k8s-rulefiles'
~~~

Check `ruleSelector`, `ruleNamespaceSelector`, metadata labels, Operator watch scope, and admission/validation errors. If the ConfigMap entry is missing, do not touch ServiceMonitor ports or scrape jobs; rules follow a separate selection pipeline.

### 16.8. Branch G — Rulefiles Exist Yet Rules Page Misses Them

Check generated `rule_files` globs, Pod volume mounts, `config-reloader` logs, Prometheus logs, `prometheus_config_last_reload_successful`, and `/api/v1/rules`.

If the rule group appears yet the alert is not firing, evaluate the expression directly inside **that Prometheus Pod**, checking `for`, evaluation interval, labels, and source metrics. If already Firing yet not paging, inspect Alertmanager routing, silences, and receivers.

### 16.9. Criteria for Closing the Incident

A "fixed ServiceMonitor/rule" incident is only resolved when:

1. Source CR has correct selectors, namespaces, and ports.
2. Generated Secret contains the job (or ConfigMap contains the rule).
3. Live `/api/v1/status/config` or `/api/v1/rules` shows it loaded.
4. Targets reach expected state in SD/Targets, or rule groups reach expected state in Rules.
5. For scrape targets, `up=1` and key application metrics return samples.
6. For rules, recording series or Pending/Firing alerts evaluate accurately, and Alertmanager notifications are verified if in scope.
7. No unintended targets or rules were added by overly broad selectors.
8. Changes are committed cleanly to Git/Helm source with a rollback path.

## 17. Common Failure Reference Table

| Symptom | Likely Cause | Decisive Evidence |
| --- | --- | --- |
| CR exists, Secret lacks job | Prometheus CR selector mismatches metadata labels | Compare CR selector vs. monitor labels |
| Monitor in `apps`, CR in `monitoring` | Namespace selector limited to `monitoring` | Live CR `serviceMonitorNamespaceSelector` |
| ServiceMonitor has `team`, chart requires `release` | Helm chart rendered a `release` selector | `kubectl get prometheus -o yaml` |
| Helm values specify all, live CR uses `matchLabels` | Chart version/template mismatch or drift | `helm get manifest` vs. live CR |
| Selector set to `null` expecting "select all" | Null resource selector selects nothing | Operator API reference and live CR |
| Empty `{}` selector sees only one namespace | Namespace selector is `null` | Live namespace selector |
| Job exists, SD finds zero targets | Service metadata labels mismatch | `ServiceMonitor.spec.selector` vs. `Service.metadata.labels` |
| Service exists, EndpointSlice empty | Wrong `Service.spec.selector` or unready Pods | Inspect Service, Pods, EndpointSlices |
| Discovered candidate gets dropped | Wrong Service port name or keep/drop relabel | `discoveredLabels` + dropped targets + generated config |
| Job finds no cross-namespace targets | `namespaceSelector`, `ignoreNamespaceSelectors`, or RBAC | CR + monitor + Prometheus SD logs |
| Target active yet `up=0` | HTTP, network, auth, path, or timeout failure | Targets Last Error |
| Target `up=1`, app metric missing | Metric absent, relabel drop, or label/name mismatch | Exporter output + post-relabel samples |
| PodMonitor has no job | `podMonitorSelector`/namespace mismatch | Prometheus CR and PodMonitor labels |
| PodMonitor job exists, zero targets | Wrong Pod labels or container port name | Pod spec and `podMetricsEndpoints` |
| PrometheusRule CR exists, rulefiles empty | `ruleSelector`, namespace, or rejection | CR selectors, Events, generated ConfigMaps |
| Rule ConfigMap exists, Prometheus Rules empty | Mount, `config-reloader`, or reload failure | Generated `rule_files` + live rules API |
| Rule listed under Rules yet Inactive | Expression false or source series absent | Direct PromQL evaluation result |
| Rule stuck Pending | Expression not continuously true for `for` | Rule state / time series history |
| Alert Firing yet no notification | Alertmanager route, silence, or network issue | Prometheus Alerts and Alertmanager UI |
| Repeated reconciliation failures | Operator RBAC, invalid CR, or API error | Operator logs and Events |
| Reload failed | Config/rule parse, reloader, or mount issue | Prometheus + reloader logs, reload metric |
| Flood of unexpected targets after `{}` | Selector matched monitors cluster-wide | Compare job count/cardinality before vs. after |

Remember one root cause can trigger multiple symptoms; follow the **pipeline of the exact resource** instead of changing multiple selectors at once.

## 18. Non-Disruptive Lab Exercises

**Create, edit, or delete resources only in an authorized lab or staging environment.** Never break production Services, monitors, or rules to test a hypothesis.

### Lab A — Unselected ServiceMonitor

1. Deploy a Service, exporter, and ServiceMonitor with `metadata.labels.team=checkout`.
2. Set Prometheus CR `serviceMonitorSelector.matchLabels.team=payments`.
3. Inspect the generated Secret: the ServiceMonitor job is absent.
4. Update the lab label to match.
5. Verify the job appears in the Secret and then in live config.
6. Check SD, Targets, and `up`.
7. Record evidence at each stage and revert the test config.

**Pass criterion:** Trainee identifies the selector error on **`ServiceMonitor.metadata.labels`**, not on the Service or Pod.

### Lab B — Two Distinct Namespace Selectors

1. Keep Prometheus in `monitoring`, ServiceMonitor in `apps`, and Service in `apps`.
2. Leave `serviceMonitorNamespaceSelector` null while setting `serviceMonitorSelector: {}`.
3. Verify the monitor is skipped due to namespace scope.
4. Set a matching namespace selector (or `{}` in lab) and wait for reconciliation.
5. Independently change `ServiceMonitor.spec.namespaceSelector` to verify it selects **Service namespaces**, not where Prometheus looks for monitor CRs.

**Pass criterion:** Trainee clearly separates the namespace selectors at both layers.

### Lab C — Service Port Name vs. Container Port Name

1. Configure Service port name `metrics` with `targetPort: http-metrics`.
2. Misconfigure ServiceMonitor `endpoints.port` as `http-metrics`.
3. Observe the job appearing in config while targets are dropped/missing.
4. Change `endpoints.port` back to `metrics`.
5. Confirm Active Targets, Last Scrape, and `up`.

**Pass criterion:** Trainee understands ServiceMonitor's `port` field references the **Service port name**.

### Lab D — PodMonitor vs. ServiceMonitor

1. Create a PodMonitor selecting Pods labeled `app.kubernetes.io/name=checkout`.
2. Set `podMetricsEndpoints.port=http-metrics`.
3. Verify `Prometheus.spec.podMonitorSelector` and `podMonitorNamespaceSelector`.
4. Contrast PodMonitor matching Pods directly with ServiceMonitor matching Services.
5. Change Service metadata labels in the lab: PodMonitor continues matching the Pod while Pod labels remain unchanged.

**Pass criterion:** Trainee does not edit ServiceMonitor selectors to debug a PodMonitor job.

### Lab E — Loaded Rule That Does Not Fire

1. Create a lab `PrometheusRule` with recording rule `checkout:lab:constant=vector(1)`.
2. Configure matching rule selectors.
3. Inspect the rulefiles ConfigMap, generated `rule_files`, and Rules API.
4. Test alert `expr: vector(0) == 1`: the rule appears under Rules without firing.
5. Change to `expr: vector(1)` in lab and observe Pending transitioning to Firing after `for`.
6. Never route lab test alerts to production paging.

**Pass criterion:** Trainee distinguishes "rule not loaded" from "rule active whose condition evaluates false."

### Lab F — Config-Reloader and Rollback

1. Record baseline generated Secret and live config hash/timestamp without printing secrets.
2. Make a valid ServiceMonitor change in staging and time how long reconciliation takes from CR update to Secret update and live config update.
3. Inspect `config-reloader` and Prometheus logs plus the reload metric.
4. Introduce a deliberate invalid test config **in lab** through an allowed mechanism and observe admission/reconcile/reload errors.
5. Restore the valid version and verify Targets/Rules recover without unintended growth.
6. Never delete generated Secrets or ConfigMaps to force Operator updates.

**Pass criterion:** Trainee knows who owns each config layer and rolls back at source instead of patching generated artifacts.

## 19. Practice Questions with Answers

### Question 1 — Does Creating a ServiceMonitor Immediately Create Targets?

A ServiceMonitor appears in `kubectl get servicemonitor -A`. Can we conclude Prometheus is scraping the app?

**Answer:** Not yet. The Prometheus CR must select the monitor and namespace; the Operator must generate config; Prometheus must reload; and Kubernetes discovery, relabeling, and HTTP scraping must all succeed.

### Question 2 — ServiceMonitor and Pod Labels

ServiceMonitor uses `spec.selector.matchLabels.app=checkout`, Pods carry `app=checkout`, yet the Service metadata lacks that label. Can the job end up with zero targets?

**Answer:** Yes. ServiceMonitor matches **`Service.metadata.labels`**, not Pod labels directly. Add the label to Service metadata per policy or switch to a PodMonitor to target Pods directly.

### Question 3 — Service Selector

A Service has `metadata.labels.app=checkout` yet `spec.selector.app=wrong`, resulting in empty ready EndpointSlice addresses. Why can Prometheus fail to scrape it?

**Answer:** The ServiceMonitor matches the Service, yet Kubernetes cannot attach Pods to the Service; fix `Service.spec.selector`/Pod labels and inspect EndpointSlices and readiness.

### Question 4 — ServiceMonitor Port

Service port name is `metrics` and container port name is `http-metrics`. ServiceMonitor sets `endpoints.port=http-metrics`. What should it be changed to?

**Answer:** `endpoints.port=metrics`, because ServiceMonitor references the **Service port name**, not the container port name.

### Question 5 — PodMonitor Port

Pod port name is `http-metrics` and Service port name is `metrics`. What should `PodMonitor.spec.podMetricsEndpoints.port` be?

**Answer:** `http-metrics`, because PodMonitor references the Pod/container port name.

### Question 6 — Two Namespace Layers

Prometheus is in `monitoring`, ServiceMonitor is in `apps`, and the Service is in `apps`. The Prometheus CR sets `serviceMonitorSelector: {}` without setting `serviceMonitorNamespaceSelector`. Why can the monitor still go unselected?

**Answer:** A null namespace selector restricts CR selection to **namespace `monitoring`**; `{}` in the resource selector only selects everything **within that scope**.

### Question 7 — Difference Between Null and Empty `{}`

On a Prometheus CR, are `serviceMonitorSelector: null` and `serviceMonitorSelector: {}` equivalent?

**Answer:** No. A null resource selector selects zero objects; `{}` selects all matching objects inside the namespace scope. When all four scrape selectors are null, legacy deprecated unmanaged-config mode also triggers.

### Question 8 — ServiceMonitor `namespaceSelector`

If a ServiceMonitor resides in `monitoring` and needs to scrape Services in `apps`, which field controls that?

**Answer:** `ServiceMonitor.spec.namespaceSelector.matchNames: [apps]` (if permitted), while the Service selector matches the Service in `apps`. Additionally, the Prometheus CR must select the ServiceMonitor CR in `monitoring`.

### Question 9 — Helm Release Label

Helm renders the Prometheus CR with `serviceMonitorSelector.matchLabels.release=monitoring-stack`, while the ServiceMonitor only carries `team=payments`. Why is there no job?

**Answer:** The CR skips the monitor because `metadata.labels.release=monitoring-stack` is missing; align the label/selector via Helm source. Do not switch the chart selector to global `{}` for one monitor without evaluating scope.

### Question 10 — Values vs. Rendered CR

Helm values show an empty selector yet the live Prometheus CR still matches a `release` label. Which source explains what the Operator actually selects?

**Answer:** The **live Prometheus CR** is what the Operator acts on; also inspect `helm get manifest` and chart version to trace template transformation or drift.

### Question 11 — Which Secret?

Prometheus CR `k8s` resides in namespace `monitoring`. Under standard Operator behavior, what are the generated config Secret name and key?

**Answer:** Secret `prometheus-k8s` in `monitoring`, key `prometheus.yaml.gz`. Always check live state since unmanaged config or resource naming differences can apply.

### Question 12 — Job in Secret Yet Missing from Targets

The generated Secret contains job `serviceMonitor/apps/checkout/0`, yet Targets lacks `checkout`. Can we conclude the Prometheus CR selector failed to pick up the monitor?

**Answer:** No. The Operator already generated the job; investigate live config, Service Discovery, Service labels, named ports, EndpointSlices, target relabeling, and Prometheus RBAC.

### Question 13 — New Secret, Stale Live Config

The Operator generated the new job yet `/api/v1/status/config` lacks it. What should you inspect?

**Answer:** Volume projection, `config-reloader` logs, Prometheus reload logs/metrics, and whether you connected to the exact Pod/shard. Never hand-edit the generated Secret.

### Question 14 — Job Exists Yet Dropped by Relabeling

A target appears under Dropped targets with expected `discoveredLabels`. Will an `up=0` series be created for it?

**Answer:** No, not if it is inactive and never scraped. Fix the keep/drop relabel condition and target selection rather than alerting on `up==0`.

### Question 15 — Active Target Marked DOWN

Targets displays `checkout` with health DOWN and `lastError: context deadline exceeded`. Is this a selector bug or a scrape error?

**Answer:** It is a post-discovery scrape/connectivity error; inspect timeouts, NetworkPolicies, application metrics endpoints, service mesh policies, and resource pressure.

### Question 16 — `up=1` Yet Application Metric Missing

`up=1`, `scrape_samples_scraped` is much larger than `scrape_samples_post_metric_relabeling`, and the app metric is empty. Likely cause?

**Answer:** `metricRelabelings` dropped samples before local ingestion, or metric names/labels differ. It is not a ServiceMonitor selection failure if the target is UP.

### Question 17 — PodMonitor in Another Namespace

Prometheus CR has `podMonitorSelector: {}` and `podMonitorNamespaceSelector: null`. PodMonitor is in `apps` while Prometheus is in `monitoring`. Will it be selected?

**Answer:** No under default namespace scoping. Allow the PodMonitor's namespace and match its metadata labels.

### Question 18 — Rule Metadata Labels

Prometheus CR sets `ruleSelector.matchLabels.team=payments`; the PrometheusRule has metadata `team=checkout` while `spec.groups[].rules[].labels` has `team=payments`. Is the rule selected?

**Answer:** No. The Operator matches **`PrometheusRule.metadata.labels`**, not individual alert labels.

### Question 19 — Rulefiles ConfigMap

Once a `PrometheusRule` is selected, where does the Operator store its rendered rule content?

**Answer:** Typically in generated rulefiles **ConfigMaps** named `prometheus-NAME-rulefiles-N`, referenced by `rule_files` globs in the generated Secret. Exact naming and ConfigMap count depend on Operator version.

### Question 20 — Rulefiles Present Yet Rules Missing

The rule ConfigMap contains the rules yet Prometheus's Rules API omits the group. What should you check?

**Answer:** `rule_files` globs, Pod volume mounts, `config-reloader`, Prometheus reload/parse errors, and the target Pod. Do not rewrite alert PromQL yet.

### Question 21 — Loaded Rule Not Firing

The rule appears on the Rules page with its alert listed under Inactive. Does this prove the Operator ignored the `PrometheusRule`?

**Answer:** No. The rule is loaded; the expression may return no series, evaluate false, or have not satisfied `for`. Query the expression directly on that Prometheus instance.

### Question 22 — Alert Firing Without Paging

Prometheus's Alerts page shows Firing, yet Alertmanager sends no notification. Should you check ServiceMonitor selectors or Alertmanager first?

**Answer:** Check Alertmanager routing, silences, inhibition, receiver auth/network, and alert labels first. Do not touch scrape selectors once an alert is already Firing.

### Question 23 — `promtool check rules`

Can you pass a raw Kubernetes `kind: PrometheusRule` manifest directly into `promtool check rules` just like a Prometheus rule file?

**Answer:** Not directly. `promtool` expects top-level `groups:`; extract/convert `spec.groups` or check the Operator-generated rulefile.

### Question 24 — Two Separate RBAC ServiceAccounts

The Operator can list ServiceMonitors and write Secrets, while the Prometheus Pod lacks permission to watch EndpointSlices in `apps`. Can the generated config exist while targets still stay empty?

**Answer:** Yes. The Operator and Prometheus are **separate components with separate permissions**. Prometheus Kubernetes SD failing authorization prevents target discovery even with valid config.

### Question 25 — Outdated Chart Syntax

A guide tells you to set `serviceMonitorSelectorNilUsesHelmValues: false`, yet the chart has been upgraded past 63.x. What should you do?

**Answer:** Read the chart version's upgrade guide, inspect the rendered Prometheus CR, and use the matching values schema. Never assume legacy flags still work.

### Question 26 — Invalid CR Rejected

A `PrometheusRule` is rejected by a validating webhook during apply. Can you inspect it afterwards with `kubectl get prometheusrule`?

**Answer:** No if the API server never persisted the object. Inspect the apply output, admission webhook logs, and Operator logs; per-object Events may not exist.

### Question 27 — Missing Operator Event

No Kubernetes Event shows a rejection. Does that prove the Operator never rejected the resource?

**Answer:** No. Events expire after their TTL and may not be emitted if a webhook blocked creation before persistence. Check Operator logs, metrics, and live configuration.

### Question 28 — Switching Helm Selectors to Select All

Is changing `serviceMonitorSelector: {}` and `serviceMonitorNamespaceSelector: {}` always the best fix?

**Answer:** No. It can pull in unrelated monitors across the cluster, inflating targets/cardinality and breaking tenant boundaries. Fix the specific label/namespace match according to ownership.

### Question 29 — Reload Success Equals 1

`prometheus_config_last_reload_successful=1`. Does that mean every ServiceMonitor was selected and every rule is firing?

**Answer:** No. It only indicates the last reload was valid. Verify selectors, generated config, targets/rules APIs, and actual evaluation state.

### Question 30 — When Can You Close the Incident?

An operator sees the monitor job in the Secret and the rule name in the rulefiles ConfigMap. Is that enough to close the incident?

**Answer:** Not yet. Verify live config/rules actually loaded, targets are active/UP or rules evaluate cleanly, downstream metrics/alerts arrive where expected, and scope did not expand unintentionally.

## 20. Practical Checklist When Targets or Rules Fail to Appear

### Scope the Right Resource and Selectors

- [ ] Identified the exact cluster, context, namespace, Prometheus CR, and Pod/shard/replica.
- [ ] Identified whether the object is `ServiceMonitor`, `PodMonitor`, `Probe`, `ScrapeConfig`, or `PrometheusRule`.
- [ ] Verified the object exists via `kubectl get` rather than assuming a Helm template created it.
- [ ] Read the **live Prometheus CR**, not just Helm values.
- [ ] Distinguished a `null` resource selector from an empty `{}` selector.
- [ ] Remembered a `null` namespace selector restricts scope to the Prometheus CR's namespace.
- [ ] Avoided accidentally triggering legacy unmanaged mode by leaving all four scrape selectors `null`.
- [ ] Matched `serviceMonitorSelector` against `ServiceMonitor.metadata.labels`.
- [ ] Matched `serviceMonitorNamespaceSelector` against namespace metadata labels.
- [ ] Checked `podMonitorSelector` and its corresponding namespace selector.
- [ ] Matched `ruleSelector` and `ruleNamespaceSelector` against the `PrometheusRule` CR.
- [ ] Avoided mistaking alert labels for `PrometheusRule` CR selection labels.
- [ ] Checked `spec.paused` and `ignoreNamespaceSelectors` if configured.
- [ ] Verified Operator watch scope, RBAC, Events, and rejected resources.

### Operator-Generated Config and Live Config

- [ ] Verified Secret `prometheus-CRNAME` and key `prometheus.yaml.gz`.
- [ ] Decoded only the relevant scrape job snippet without exposing secrets.
- [ ] Located monitor/namespace/job inside generated `scrape_configs`.
- [ ] Compared generated Secret against `/api/v1/status/config` on the specific Pod.
- [ ] Checked `config-reloader` and Prometheus container logs when live config lagged behind Secret.
- [ ] Checked `prometheus_config_last_reload_successful` and its timestamp.
- [ ] Never hand-edited the generated Secret as a temporary workaround.
- [ ] Verified generated `rulefiles` ConfigMaps when a `PrometheusRule` was selected.
- [ ] Inspected `rule_files` paths and Pod volume mounts in generated config.
- [ ] Cross-checked generated rulefiles against `/api/v1/rules` and the Rules page.
- [ ] Avoided running `promtool check rules` directly on the Kubernetes CR wrapper.

### Service Discovery, Ports, and Scraping

- [ ] Verified `ServiceMonitor.spec.selector` matches **`Service.metadata.labels`**, not Pod labels.
- [ ] Verified `ServiceMonitor.spec.namespaceSelector` matches the Service's namespace.
- [ ] Verified `Service.spec.selector` matches Pod labels.
- [ ] Confirmed the Service has EndpointSlices with ready addresses and ports.
- [ ] Confirmed `ServiceMonitor.endpoints.port` matches the **Service port name**.
- [ ] Confirmed `PodMonitor.podMetricsEndpoints.port` matches the named Pod/container port.
- [ ] Checked Service Discovery and Dropped targets, not only Active Targets.
- [ ] Compared `discoveredLabels` and post-relabel `labels`.
- [ ] Remembered dropped targets produce no `up=0` series.
- [ ] For Active DOWN targets, inspected Last Error, scheme, path, TLS, NetworkPolicies, and scrape limits.
- [ ] Verified Kubernetes SD list/watch RBAC for the **Prometheus ServiceAccount**.
- [ ] Kept Operator RBAC and Prometheus Pod RBAC clearly separated.
- [ ] When `up=1` yet business metrics are missing, checked `metricRelabelings` and exact metric names.

### Rules and Helm Charts

- [ ] Distinguished unselected rule CRs, unloaded rules, false evaluations, and firing alerts blocked from notifying.
- [ ] Verified `PrometheusRule` metadata labels, group structure, and PromQL syntax.
- [ ] Used Events and Operator logs to diagnose rejected rules.
- [ ] Checked rule group evaluation metrics when rules run slowly or error out.
- [ ] Checked Alertmanager routes and silences when an alert is already Firing.
- [ ] Checked Helm chart version and release instead of assuming a default `release` label selector.
- [ ] Checked for deprecated Helm selector flags after chart upgrades.
- [ ] Traced Helm values -> rendered manifest -> live CR -> generated config -> active config.
- [ ] Avoided widening selectors cluster-wide to fix a narrow mismatch.

### Verification Before Closing the Incident

- [ ] Verified job/rule presence in both generated output and live Prometheus.
- [ ] Verified target is active/UP or rule is loaded/evaluated as intended.
- [ ] Verified application metrics and rule outputs appear with expected labels in PromQL.
- [ ] Confirmed no out-of-scope targets or rules were pulled in by widened selectors.
- [ ] Confirmed no explosion in cardinality, scrape samples, or rule evaluation cost.
- [ ] Assigned ownership, updated Git/Helm source, tested canary, documented rollback, and reviewed before/after diffs.
- [ ] Replicated significant production changes in a lab or staging environment first.

**Core takeaway:** Trace the pipeline strictly in order—**Prometheus CR selects resource -> Operator generates Secret/ConfigMap -> `config-reloader` reloads Prometheus -> service discovery/relabeling or rule evaluation**. The same "missing target/rule" symptom can stem from any layer. Comparing **generated config against live config** cleanly separates "Operator did not select it" from "Prometheus has not loaded it" and "Prometheus loaded it yet discovery or rule expressions produce nothing." Never hand-edit Operator-managed outputs; fix the source manifest or Helm values with proper namespaces, labels, and ports, and verify with live data.

## References

- [Prometheus Operator — Troubleshooting: ServiceMonitor selection, generated Secret, Events, and targets](https://prometheus-operator.dev/docs/platform/troubleshooting/)
- [Prometheus Operator — API Reference: Prometheus, ServiceMonitor, PodMonitor, PrometheusRule, and selectors](https://prometheus-operator.dev/docs/api-reference/api/)
- [Prometheus Operator — Design: reconciliation, resource selectors, null and empty selectors](https://prometheus-operator.dev/docs/getting-started/design/)
- [Prometheus Operator — Getting Started: ServiceMonitor and PodMonitor](https://prometheus-operator.dev/docs/developer/getting-started/)
- [Prometheus Operator — Alerting Routes: ruleSelector and ruleNamespaceSelector](https://prometheus-operator.dev/docs/developer/alerting/)
- [Prometheus Operator — RBAC requirements](https://prometheus-operator.dev/docs/platform/rbac/)
- [Prometheus Operator — Custom configuration, unmanaged mode, and additional scrape configs](https://github.com/prometheus-operator/prometheus-operator/blob/main/Documentation/custom-configuration.md)
- [kube-prometheus-stack — UPGRADE.md: changes to SelectorNilUsesHelmValues in chart 63.x](https://github.com/prometheus-community/helm-charts/blob/main/charts/kube-prometheus-stack/UPGRADE.md)
- [kube-prometheus-stack — README and chart values](https://github.com/prometheus-community/helm-charts/tree/main/charts/kube-prometheus-stack)
- [Prometheus — HTTP API: Targets, Status Config, Rules, and Alerts](https://prometheus.io/docs/prometheus/latest/querying/api/)
- [Prometheus — Configuration and rule files](https://prometheus.io/docs/prometheus/latest/configuration/configuration/)
- [Prometheus — Alerting rules and recording rules](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/)
- [Prometheus — PromQL functions and absent](https://prometheus.io/docs/prometheus/latest/querying/functions/)
- [Kubernetes — Service](https://kubernetes.io/docs/concepts/services-networking/service/)
- [Kubernetes — EndpointSlices](https://kubernetes.io/docs/concepts/services-networking/endpoint-slices/)
- [Kubernetes — Authorization overview and RBAC](https://kubernetes.io/docs/reference/access-authn-authz/rbac/)
