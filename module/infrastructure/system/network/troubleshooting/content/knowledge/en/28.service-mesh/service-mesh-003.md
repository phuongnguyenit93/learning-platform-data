# Verifying Whether a Workload Is Enrolled in the Mesh as Expected

An application team reports an error: the `checkout` service calling `payments` in Kubernetes gets `503` after enabling an mTLS policy. The `shop` namespace has the label `istio-injection=enabled`, so the engineer concludes every Pod in the namespace belongs to the service mesh and the error can only be a certificate issue. However, the `checkout` Deployment still has two Pods created **before** the namespace was labeled; those two Pods lack a sidecar proxy. A third Pod created later was injected. The Service selects all three Pods as endpoints, causing errors to appear **intermittently depending on the chosen backend**. Looking only at namespace labels without checking **running Pods, admission events, and the actual traffic path** leads to the wrong conclusion.

In another cluster, workloads run in **Istio ambient mesh**: Pods have no `istio-proxy` container yet can still be enrolled into the mesh via CNI and node-level `ztunnel`. In that case, the rule "no sidecar seen = not in mesh" is also wrong. With Linkerd, label and proxy names differ again. Therefore, verifying whether a workload joined the mesh as expected requires knowing **which mesh architecture is used, the source of inclusion decisions, runtime health, and the path of an actual connection**.

This lesson belongs to the **Service mesh** chapter in module `NETWORK_TROUBLESHOOTING`. As described by the module, we progress from symptoms/impact scope through DNS, IP, routing, TCP, TLS, and HTTP, using measurement tools, packets, and logs to isolate root causes instead of changing configs by guesswork. This lesson focuses on **verifying whether a workload is enrolled in the mesh as expected**, without turning every mTLS/503 error into an excuse to alter policies or restart proxies.

## 1. Learning Objectives

Upon completing this lesson, you can:

1. Distinguish **intended mesh enrollment** (intent), **data plane inclusion** (enrollment), **proxy/ztunnel operation** (runtime health), and **actual traffic handled by the mesh** (effective interception).
2. Identify the mesh product/mode/revision, namespace, workload, Pods, and related Service endpoints without guessing from labels.
3. Read Kubernetes namespace labels, Pod labels/annotations, Deployment Pod templates, PodSpec, and PodStatus to reconcile running Pods.
4. Recognize Istio **sidecar injection**, namespace/revision/pod opt-in/opt-out cases, and the limitations of injection labels.
5. Understand that the admission webhook mutates Pods only at **creation time**, and does not automatically update Pods already running before labels changed.
6. Distinguish sidecar container presence from an actually Ready proxy, synchronized xDS config, installed traffic redirection, and valid workload identity.
7. Inspect Istio **ambient mode** with `istio.io/dataplane-mode=ambient`, ztunnel/CNI, and design-dependent waypoints without expecting a sidecar in the Pod.
8. Recognize Linkerd injection, `linkerd-proxy`, injection skip cases, and appropriate runtime diagnostics.
9. Use **read-only** `kubectl get/describe/logs` and mesh CLI commands within granted permissions, without modifying workloads to "test".
10. Diagnose mixed rollouts, webhook fail-open, excluded Pods, hostNetwork, jobs/init containers, excluded ports, unready proxies, and unreachable control planes.
11. Separate ordinary DNS/Service/EndpointSlice/TCP/TLS/HTTP errors from enrollment or mesh policy errors.
12. Build a comparison matrix and report with evidence, uncertainties, remediation owner, and post-change verification plan.

> **Safety Scope:** Names like `checkout`, `payments`, `shop`, `istio-system`, `linkerd`, documentation-range IPs, and sample outputs are illustrative, **not** the state of a real cluster. Kubernetes admission/mesh dataplanes and CLIs vary by version, distribution, revision, and CNI. Run only read commands within approved scope/permissions; `kubectl exec` and TCP/HTTP probes still have runtime access impact. **Do not** label/annotate namespaces, patch Deployments, rollout restart, install proxies, switch to ambient mode, remove sidecars, disable PeerAuthentication/AuthorizationPolicy, edit webhooks/CNI, or disable mTLS in production just to verify a hypothesis. Many inspect commands may expose secrets, workload identities, or internal addresses: restrict output storage and sharing.

---

## 2. "The Workload Is in the Mesh" Is a Multi-Layered Conclusion

A reliable check distinguishes four layers:

| Layer | Question | Typical evidence |
|---|---|---|
| **Intent** | Which workloads are *designed* to belong to the mesh and in what mode? | Platform policy, namespace/workload labels/annotations, revision design |
| **Admission/enrollment** | Have running Pods received sidecar/config or been registered for ambient? | PodSpec/annotations, CNI/ztunnel state, admission behavior |
| **Data plane health** | Is the proxy/ztunnel running, receiving config, holding identity, and ready for traffic? | Pod container status, proxy logs/status, control-plane sync, ztunnel logs |
| **Effective traffic** | Is an actual flow intercepted by the mesh with the right routing/mTLS/authz applied? | Proxy metrics/access logs, connection path, policy verdict, packet trace |

**Do not** collapse everything into a single boolean from a namespace label.

For example:

- Namespace labeled yet old Pod uninjected: **intent exists**, runtime sidecar **absent**.
- Pod has `istio-proxy` yet sidecar is CrashLooping: **enrollment exists**, dataplane **unhealthy**.
- Sidecar Ready yet outbound port is excluded or flow uses a special hostNetwork path: **proxy exists**, specific traffic **may not traverse proxy**.
- Ambient Pod has no sidecar yet ztunnel captures traffic: **mesh active** even though sidecar count is 0.
- Proxy is xDS SYNCED yet app calls the wrong DNS name: mesh may be healthy while requests fail at the DNS/Service layer.

### 2.1. Minimum Verification Rule

To say "workload X is enrolled in the mesh as expected", you need **the right mode**, **the right Pods**, **the right revision/control plane**, **healthy data plane**, and **a representative traffic flow**; if observation at any layer is missing, state the limitation in the conclusion. You might only confirm "Pod injected per spec" without yet confirming mTLS on live flows.

## 3. Path Model in a Service Mesh

A typical service-to-service call adds mesh layers alongside Kubernetes networking:

```text
Source Pod / checkout
   |
   | Application -> payments.shop.svc.cluster.local:8443
   v
Source proxy (sidecar or ambient ztunnel/waypoint path)
   |
   | Mesh identity, route policy, mTLS when applicable
   v
Kubernetes Service / CNI dataplane / selected endpoint
   |
   v
Destination proxy (sidecar or ambient ztunnel/waypoint path)
   |
   | Authorization, telemetry, TLS termination when applicable
   v
Destination application / payments container
   |
   v
HTTP/gRPC response
```

This is a generalized diagram; within each mode:

- Istio sidecar: Envoy sidecar can intercept inbound/outbound inside the Pod network namespace via iptables/CNI/redirect and bootstrap config.
- Istio ambient: ztunnel on the node handles the L4 secure overlay; waypoint is an L7 proxy **used depending on workload/policy/route**, so not every ambient Pod has a waypoint.
- Linkerd: sidecar proxy inside the Pod (typically `linkerd-proxy`), with injection and redirection per Linkerd/CNI design.
- Workloads with excluded ports, direct routing, host network, or service mesh gateways may take different paths.

An mTLS handshake may occur **between proxies** while the application still sees internal TCP/HTTP. Not seeing TLS libraries in the application container does not prove traffic between Pods is unencrypted.

## 4. First Step: Which Mesh, Which Mode, Which Cluster?

Do not assume seeing namespace `istio-system` means all Pods use sidecars, or seeing `istio-proxy` means the cluster has only one control-plane revision.

Kubernetes observations:

```bash
# Active kubectl context/namespace; do not switch context
kubectl config current-context
kubectl config get-contexts

# Specific workload
kubectl get deployment checkout -n shop -o wide
kubectl get pods -n shop -o wide

# Relevant namespaces (count may be large)
kubectl get namespace shop --show-labels

# Mesh platform Pods within granted permissions
kubectl get pods -n istio-system -o wide
```

If namespace `istio-system` does not exist, **do not** automatically conclude the cluster has no mesh; namespace/vendor names can vary, Linkerd commonly uses namespace `linkerd`, and ambient control planes can be customized. Obtain architecture details confirmed by the owner, control plane objects, and Pod annotations. Product/version names in this lesson are examples only.

### 4.1. A kubectl Command May Be Pointing at Another Cluster

`kubectl` context may point to staging instead of production. Finding "no sidecar" in the wrong cluster is worthless. Record context, cluster/environment, namespace, workload UID/Pod name, and timestamp before comparing.

### 4.2. Workload Object Is Not the Same as a Pod

Deployments, StatefulSets, Jobs/CronJobs, DaemonSets, or custom controllers create Pods from a template. Labels on the **Deployment object** are not automatically the Pod labels evaluated by the webhook; the Pod template and live Pods determine admission/Pod configuration.

## 5. Locking Scope: Which Pods Does the Service Point To?

To verify actual traffic enrollment, do not inspect just one random Pod. A Service can select multiple Pods via labels, some of which may not be in the mesh.

```bash
# Service called by the client
kubectl get service payments -n shop -o yaml

# Exact EndpointSlices of the Service
kubectl get endpointslice -n shop \
  -l kubernetes.io/service-name=payments -o wide

# Inspect targetRefs/conditions/backend addresses
kubectl get endpointslice -n shop \
  -l kubernetes.io/service-name=payments -o yaml

# Deployment Pods (only when selector is confirmed)
kubectl get pods -n shop -l app=payments -o wide
```

**Distinguish** app selectors from Service selectors: `app=payments` in the example is not an invariant rule. Read the actual selector from the Service/Deployment. Canary v1/v2 Pods, Pods from old ReplicaSets, or manually created Pods may all match the Service selector.

### 5.1. A Per-Pod Table Matters More Than One Namespace Label

| Pod endpoint | Created before/after mesh enabled | Proxy/ambient membership | Ready | Can receive traffic? |
|---|---|---|---|---|
| `payments-6c7-old-a` | Before | No sidecar, ambient unverified | Yes | Yes, if EndpointSlice ready |
| `payments-6c7-old-b` | Before | No sidecar, ambient unverified | Yes | Yes |
| `payments-9d2-new` | After | Has sidecar and Ready | Yes | Yes |
| `payments-canary` | After | Has sidecar yet proxy NotReady | No/unknown | Depends on endpoint conditions |

This table is illustrative. Use actual Pod UIDs/creation times, labels, status, and EndpointSlices rather than inferring from names containing `old` or `new`.

### 5.2. Why Can Errors Occur Proportionally?

If a Service has 3 endpoints—two non-mesh and one meshed—incompatible mTLS or routing policies can cause failures for only a subset of requests. However, **do not automatically assign a 2/3 failure probability**: load balancing, stickiness, retries, readiness, traffic shifting, weights, and connection reuse change ratios. Gather request IDs and the actual destination Pod/endpoint.

## 6. Sidecar Mode: When Does Admission Injection Happen?

With Istio sidecar auto-injection, the admission webhook typically mutates a **Pod when it is created** based on labels/annotations and the corresponding revision/webhook config.

```text
Platform/namespace injection intent
            |
            v
Workload PodTemplate (labels, annotations, containers)
            |
            v
Deployment/ReplicaSet creates Pod
            |
            v
Kubernetes mutating admission webhook
            |
            +-- Inject sidecar/config into PodSpec
            +-- Or skip injection under selector/opt-out/policy
            +-- Or fail admission, depending availability/failurePolicy
            |
            v
Pod scheduled and started
            |
            v
Network interception + proxy ready + config sync
```

**Key takeaway:** Adding a label to a namespace **does not** reach back in time and inject running Pods. For old Pods to get the new configuration, new Pods normally must be created through an approved rollout. During an investigation, **do not run `kubectl rollout restart`** just because you noticed a namespace label changed.

### 6.1. Admission Reality Differs from Runtime

- The webhook evaluates Pods at creation time; it does not continuously mutate the spec of running Pods.
- Pods created before injection was enabled typically keep their old spec.
- A new Pod may receive a sidecar yet fail proxy startup, fail to connect to the control plane, or fail to intercept.
- A Pod may have **manual injection** in its manifest/template rather than automatic admission.
- Some revision tags/canary designs intentionally keep old Pods on a different revision as a deliberate transition state.

## 7. Istio Sidecar Labels: Namespace and Revision

Common examples in Istio sidecar installations:

```yaml
apiVersion: v1
kind: Namespace
metadata:
  name: shop
  labels:
    istio-injection: enabled
```

Or selecting a platform-managed revision/tag:

```yaml
apiVersion: v1
kind: Namespace
metadata:
  name: shop
  labels:
    istio.io/rev: stable
```

These are **design examples**, not commands to apply. Revision name `stable` is an illustrative tag and must map to an actual deployed revision/control plane.

### 7.1. Questions to Cross-Check

- Does the namespace have `istio-injection=enabled/disabled` or `istio.io/rev=...`?
- Do multiple selector labels coexist and conflict? Exact precedence depends on the Istio admission config/revision.
- Does the workload/Pod template have `sidecar.istio.io/inject` annotation or overrides?
- Does the namespace have `istio.io/dataplane-mode=ambient`? If so, that is a **different mode**.
- Was the Pod created before or after the label changed?
- Do the actual webhook selectors match the Pod's namespace/objectSelector?
- Is the deployed control-plane revision/tag Ready?
- Is the Pod excluded/opted out by system/platform policy?

**Do not** treat a namespace label as sufficient proof that current Pods have sidecars.

### 7.2. Limitations of Grepping Labels

```bash
kubectl get namespace shop --show-labels
kubectl get namespace shop -o yaml
```

Grepping `istio-injection=enabled` only shows the **current metadata of the namespace**, not how the webhook processed a Pod when created, and does not distinguish Istio ambient. Record Pod UID/creation timestamp, template, and admission evidence.

## 8. Separating Deployment Metadata from Pod Template

Example Deployment with the label in the wrong place:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: checkout
  labels:
    sidecar.istio.io/inject: "true"
spec:
  template:
    metadata:
      labels:
        app: checkout
    spec:
      containers:
        - name: app
          image: example.invalid/checkout:v1
```

A label in `Deployment.metadata.labels` **does not automatically propagate into the Pod template**. Furthermore, `sidecar.istio.io/inject` is typically used as a version-appropriate annotation/selector rather than placing an arbitrary key on Deployment metadata.

When investigating, check both:

```bash
# Pod template and runtime metadata, read-only
kubectl get deployment checkout -n shop -o yaml
kubectl get pod checkout-7d9 -n shop -o yaml

# Specific Pod labels/annotations
kubectl get pod checkout-7d9 -n shop --show-labels
kubectl get pod checkout-7d9 -n shop -o jsonpath='{.metadata.annotations}{"\n"}'
```

Workloads can be created by Operators/Argo Rollouts/StatefulSets/Jobs instead of Deployments. Pick the **right controller** and inspect the actual template spec and running Pods.

### 8.1. Template Edit Time Differs from Pod Creation Time

An old Pod may not reflect a newer template even if `kubectl get deploy -o yaml` already shows the injection annotation. Compare Pod `metadata.creationTimestamp`, ReplicaSet owner, and template revision; do not conclude the webhook "is broken" when the Pod has not been recreated.

## 9. Identifying Spec-Level Sidecar Injection on a Pod

In Istio sidecar mode, many Istio versions create a container named `istio-proxy` and injection metadata such as `sidecar.istio.io/status`. However, names/formats can vary by vendor/version or manual injection. Use multiple signals:

```bash
# Container list in PodSpec (does not run commands inside the Pod)
kubectl get pod checkout-7d9 -n shop \
  -o jsonpath='{.spec.containers[*].name}{"\n"}'

# Init containers (istio-init may be absent when using Istio CNI)
kubectl get pod checkout-7d9 -n shop \
  -o jsonpath='{.spec.initContainers[*].name}{"\n"}'

# Sidecar status annotation if used by deployment
kubectl get pod checkout-7d9 -n shop \
  -o jsonpath='{.metadata.annotations.sidecar\.istio\.io/status}{"\n"}'

# Full Pod configuration from API
kubectl get pod checkout-7d9 -n shop -o yaml
```

**Do not** make a rule that "only `istio-init` means mesh": Istio CNI or other implementations set up redirection without needing that init container. A sidecar may also run using Kubernetes native sidecar/init container semantics in some deployments; inspect the actual PodSpec/Status rather than requiring a fixed container list.

### 9.1. Seeing istio-proxy Does Not Prove the Proxy Is Ready

If `.spec.containers` contains `istio-proxy`, that is **spec-level injection**. Continue checking:

- `.status.containerStatuses`, `ready`, `restartCount`.
- Pod events if init/sidecar fails to start.
- Proxy bootstrap/logs/control-plane connection.
- Readiness gates/Pod readiness and EndpointSlice conditions.
- Traffic captures, mTLS/authorization logs, and policies.

Hence "proxy container present" is no substitute for "effective traffic is meshed".

## 10. PodStatus and Sidecar Readiness

```bash
# Observe Pod ready/restarts and container state details
kubectl get pod checkout-7d9 -n shop -o wide
kubectl describe pod checkout-7d9 -n shop

kubectl get pod checkout-7d9 -n shop \
  -o jsonpath='{range .status.containerStatuses[*]}{.name}{" ready="}{.ready}{" restarts="}{.restartCount}{"\n"}{end}'
```

Example:

```text
app          ready=true  restarts=0
istio-proxy  ready=false restarts=7
```

Here the Pod was injected yet the proxy is not ready. Check **why**: sidecar image pull, resource pressure, certificate/SDS, xDS control-plane connectivity, readiness probe, bootstrap env, CPU/memory/cgroup, incompatibility, or CNI/redirect setup.

### 10.1. Ready Does Not Mean All Policies Are Active

A Ready proxy can still:

- Have not synced a route/cluster/listener relevant to a specific flow.
- Have route config pointing to the wrong destination host/port.
- Not intercept a port excluded by configuration.
- Connect to a different upstream DNS or backend than expected.
- Deny an identity via authz policy even though the data plane is healthy.

Check config/control-plane sync, traffic, and policy logs for the flow. **Do not equate** readiness Probe PASS with "all requests go through the mesh and succeed".

## 11. Admission Webhook: Why Is a Pod Missing a Sidecar When Injection Was Expected?

Typical cause groups:

| Group | Example | Required evidence |
|---|---|---|
| Namespace not selected | Wrong label/revision or selector | Namespace labels, webhook selectors |
| Pod opt-out | Annotation/label disabling injection | Pod template and Pod annotations |
| Pod created before enabling | Running Pod has old spec | CreationTimestamp, rollout history |
| Webhook selector mismatch | ObjectSelector/NamespaceSelector does not match | MutatingWebhookConfiguration |
| Webhook unavailable | Service/endpoint/certificate/API reachability | Webhook config, events/admission errors |
| failurePolicy/timeout | May fail admission or skip mutation per policy | Actual FailurePolicy and Pod creation events |
| Manual injection | Pod has proxy even without namespace label | Manifest/template/revision metadata |
| Ambient mesh mode | Sidecar not expected | Ambient labels, ztunnel/CNI enrollment |
| Host networking/exception | Workload excluded by mesh constraints | hostNetwork, webhook templates, platform config |
| Wrong Pod/cluster selected | Checking canary/old/different namespace Pod | Context, ownerRef, UID, EndpointSlice |

### 11.1. Reading Webhook Configuration (If Authorized)

```bash
# Cluster-scoped resource: requires appropriate RBAC permissions
kubectl get mutatingwebhookconfigurations

# Inspect only owner-confirmed webhooks; name is illustrative
kubectl get mutatingwebhookconfiguration istio-sidecar-injector -o yaml

# Pod creation/admission events
kubectl describe pod checkout-7d9 -n shop
kubectl get events -n shop --sort-by=.lastTimestamp
```

Depending on revision, webhooks have different names or multiple entries. Do not assume `istio-sidecar-injector` must exist; not finding a guessed object name does not prove Istio admission is broken.

### 11.2. failurePolicy Is Not a Runtime Test Toggle

A webhook with `failurePolicy: Fail` can reject Pod admission when the webhook is unresponsive (under given conditions); `Ignore` can allow Pod creation without mutation on failure. However, you cannot infer a missing sidecar came from webhook fail-open solely from `failurePolicy`: selectors, explicit opt-out, mode, templates, and timing also matter. You need admission events/control-plane logs/timestamps.

**Do not change failurePolicy to Ignore** to force Pods to start at all costs: that can create workloads lacking mesh security controls. All changes must go through platform/security owners.

## 12. Revisions and Canary Control Planes: Pod May Enter Mesh on the Wrong Revision

An Istio cluster may run multiple revisions for gradual upgrades. Namespaces or Pods can select a revision/tag. Proper checking asks not just "is `istio-proxy` present?" but also "which **control-plane revision** is the proxy connected to?"

```text
Namespace shop:
  istio.io/rev=stable

Actual Pods:
  checkout-old-a -> revision=1-21  (older)
  checkout-new-b -> revision=1-22  (target)
  checkout-new-c -> revision=1-22
```

Version strings are illustrative; actual labels/tags and control-plane revisions must come from platform config. Old Pods do not automatically switch revisions when the namespace tag changes; a controlled rollout is needed to create new Pods.

When `istioctl` of the matching version and permissions is available:

```bash
# Read-only status of proxies registered/synced with control plane
istioctl proxy-status

# If supported, scope to a specific proxy by Pod and namespace
istioctl proxy-status checkout-7d9.shop
```

Output/flags vary by Istio/CLI version; do not treat tool errors (version mismatch/RBAC) as proxy faults. Compare proxy ID, control-plane instance/revision, sync state, and timestamps.

### 12.1. Revision Tags Can Remap

The `stable` tag may be repointed by the platform from an old revision to a new revision. Previously injected Pods retain their existing proxy image/bootstrap/config until replaced by a rollout. Conclusions must therefore rest on Pod runtime and proxy control-plane state, **not** just the current meaning of the tag.

## 13. Proxy Present Yet Config May Not Be Synced from Control Plane

With Istio sidecars, Envoy receives multiple config types via xDS, typically listener (LDS), route (RDS), cluster (CDS), and endpoint (EDS). A proxy may be running while one resource type is unsynced, endpoints are stale, or it receives config from the wrong revision's control plane.

Read-only commands when `istioctl` and permissions allow:

```bash
# Overall status of proxies registered with Istio control plane
istioctl proxy-status

# Inspect listeners of a Pod (depends on CLI version)
istioctl proxy-config listeners checkout-7d9 -n shop

# Routes, clusters, and endpoints; output can be large, scope it
istioctl proxy-config routes checkout-7d9 -n shop
istioctl proxy-config clusters checkout-7d9 -n shop
istioctl proxy-config endpoints checkout-7d9 -n shop
```

**Read accurately:**

- `SYNCED` in `proxy-status` supports that certain resource types were ACKed; it does not guarantee a **specific route** or mTLS identity matches design.
- `NOT SENT`, `STALE`, or abnormal states require checking the exact version/control plane/revision and timestamp.
- A proxy may be absent from the list because it has not bootstrapped/connected to the control plane, uses another mode, or falls outside visibility permissions; do not assert "no mesh" from absence in a single command.
- `proxy-config` reads the effective Envoy config of the chosen Pod; that differs from desired Kubernetes CRDs and from live traffic.
- CLI commands may query Envoy/admin or kube-apiserver and require RBAC; Forbidden/proxy-not-found errors are **measurement or scope failures** before being root-cause evidence.

### 13.1. Do Not Dump Secrets Indiscriminately

Proxies hold certificates/keys, tokens, or trust-domain and endpoint metadata. Avoid dumping `proxy-config secret`/admin config dumps containing sensitive data when unnecessary; if mTLS investigation is required, follow security authorization, select specific fields, and redact sensitive values. Do not post full Envoy config dumps publicly to "make debugging easier".

## 14. Sidecar Present, Yet Traffic Redirection May Be Missing

A sidecar in PodSpec does not prove traffic passes through it. Istio sidecar mode typically redirects app traffic to Envoy via:

- An init container configuring iptables inside the Pod network namespace (in setups that use it).
- Istio CNI performing interception setup instead of a Pod init container.
- eBPF/CNI variants, capture modes, or environment-specific exclusions.

Diagnostic questions:

1. Does the Pod actually use **Istio CNI** or `istio-init`/another method to install redirects?
2. Is container `istio-proxy` Ready?
3. If an init container exists, did it succeed or fail on permissions/capabilities?
4. Is the CNI DaemonSet healthy on the exact node running the Pod?
5. Is the Pod excluded from interception due to port/IP configs or UID/GID?
6. Does outbound traffic follow the designed egress gateway/sidecar/ambient path?
7. Does real traffic appear in proxy metrics/access logs/flow logs with matching source/destination/time?

**Forbidden inference:** "No `istio-init` seen = sidecar is inactive" when Istio CNI is in use. Conversely, "CNI DaemonSet Ready" does not guarantee every Pod is captured correctly.

### 14.1. Read-Only Kubernetes Commands to Check CNI

```bash
# Exact node of the workload
kubectl get pod checkout-7d9 -n shop -o wide

# List permitted DaemonSets in the control plane namespace
kubectl get daemonsets -n istio-system
kubectl get pods -n istio-system -o wide

# Events of the failing Pod to spot failed sandbox/init if any
kubectl describe pod checkout-7d9 -n shop
```

The Istio CNI DaemonSet name is not fixed across distributions. If the host network dataplane is managed by another CNI, inspect that product's logs/controllers; do not delete iptables rules or restart CNI on nodes to test.

## 15. Capture Configuration Annotations: Excluded Ports

In Istio sidecar mode, some setups allow configuring per-port/IP capture via annotations on the **Pod template** or injection metadata. Common names in some versions:

```yaml
metadata:
  annotations:
    traffic.sidecar.istio.io/excludeInboundPorts: "15020,15021"
    traffic.sidecar.istio.io/excludeOutboundPorts: "5432"
    traffic.sidecar.istio.io/excludeOutboundIPRanges: "198.51.100.0/24"
```

Examples are **for recognition only**, not recommended production configs. Management/probe ports and exact annotation keys/behavior depend on version and injection templates. Fields like `includeInboundPorts`, `includeOutboundPorts`, `includeOutboundIPRanges`, or other capture exclusion mechanisms may also exist.

If a Pod has a sidecar and healthy HTTP metrics to some services, yet TCP/5432 traffic does not show up in proxy telemetry:

- Traffic may be excluded by design.
- Telemetry may not be enabled or may not support the protocol/tags you are querying.
- The app may be using a different IP/port/proxy than assumed.
- A hidden policy, egress gateway, or alternate path may apply.
- The flow may have completed outside the log window.

**Do not conclude bypass solely from a missing access-log line.** Inspect effective capture config, flow 5-tuple, and actual packet/connection points.

### 15.1. Application Listener and Proxy Listener Are Two Distinct Objects

For inbound traffic, the proxy may listen on an intercepted port configured by the mesh, then forward to the application listening on the service port. The service also still needs:

- Correct Kubernetes Service port/targetPort.
- EndpointSlice pointing to the right Pod.
- Application bound to the right container IP/port.
- NetworkPolicy permitting the relevant path.
- Matching TLS mode/HTTP protocol classification.

Sidecar injection does not automatically fix an application listening only on loopback or a wrong Service targetPort.

## 16. Reading Proxy Logs Without Over-Inferring

When a sidecar exists in the Pod:

```bash
# Read only recent logs, bounded, from the right container
kubectl logs -n shop checkout-7d9 -c istio-proxy \
  --since=10m --tail=200

# App container logs to correlate request IDs
kubectl logs -n shop checkout-7d9 -c app \
  --since=10m --tail=200

# Events/Pod status over time
kubectl describe pod checkout-7d9 -n shop
```

Useful fields depending on access-log format:

- Timestamp/request ID or trace ID, direction (inbound/outbound).
- Downstream/upstream local/remote addresses/ports.
- `response_code` and `response_flags` (e.g., no healthy upstream, local reset, route not found) when using Envoy.
- Selected upstream cluster/host; L7 route/vhost if access logging is enabled.
- Peer identity/TLS mode or connection security metadata if logged.
- Proxy xDS/connectivity errors, cert/SDS errors, or resource pressure.

**Pitfalls:**

- Access logs may be **disabled**, sampled, or HTTP-only rather than logging all TCP requests.
- An HTTP `503` generated by Envoy differs from a 503 returned by the app; inspect response flags/upstream logs.
- App logs not mentioning "mTLS" do not mean proxy-to-proxy traffic is plaintext.
- A proxy log showing 200 only proves **the logged flow**, not other endpoints on the same revision.
- A different namespace/canary Pod has different logs than the Pod running the failing request.

Extract only minimal log snippets, avoiding tokens/cookies/PII and sensitive private IPs.

## 17. Ambient Mesh: Still a Mesh Member Without a Sidecar

In Istio **ambient** mode, workload Pods typically do not carry an `istio-proxy` container. L4 traffic is captured in the node-level dataplane by **ztunnel** with corresponding CNI configuration. A **waypoint** proxy (usually Envoy) can provide L7 policies/telemetry for services/workloads configured to use it; waypoints are not enabled by default for every ambient flow.

Overview:

```text
Source Pod (no Envoy sidecar)
       |
       | CNI marks/redirects traffic according to ambient enrollment
       v
Source-node ztunnel
       |
       | secure HBONE overlay when applicable
       v
Destination-node ztunnel
       |
       v
Destination Pod (may have no sidecar)

Optional: waypoint proxy in supported traffic path
          for selected L7 authorization/routing/telemetry
```

**Do not use "container count in Pod = 1" to assert it is not in the mesh.** With ambient, verify enrollment labels, ztunnel/CNI health, workload table, waypoint usage per architecture, and flows.

### 17.1. Ambient Opt-In Label

A common pattern:

```yaml
apiVersion: v1
kind: Namespace
metadata:
  name: shop
  labels:
    istio.io/dataplane-mode: ambient
```

Pod-level overrides/exclusions may exist depending on config/version. The label only indicates platform **intent**, not that CNI/ztunnel has accepted the actual workload and L4 security succeeded.

### 17.2. Enrollment and Waypoint Are Two Different Questions

- "Is the workload in the ambient mesh?": check labels, ztunnel/CNI enrollment, L4 capture, identity, and policy.
- "Does traffic traverse a waypoint for L7 policies?": check waypoint config/attachment, Gateway API resources, routes/policies, and actual path.
- "Is mTLS used?": both ends must be in-mesh/compatible mode with ztunnel HBONE and policy; observe identity/session rather than inferring from a label.
- "Is an HTTP authorization policy enforced?": determine the L7 enforcement path and attachment; **ambient L4 does not automatically enforce all L7 policies**.

An ambient workload can be **L4-protected** yet lack a required waypoint for an L7 feature—that is an **attachment/policy scope error**, not "not enrolled in mesh".

## 18. Inspecting Istio Ambient via Kubernetes and ztunnel

Read-only Kubernetes commands:

```bash
# Namespace and Pod labels/annotations, check each level
kubectl get namespace shop --show-labels
kubectl get pods -n shop --show-labels
kubectl get pod checkout-7d9 -n shop -o yaml

# Node where the Pod runs
kubectl get pod checkout-7d9 -n shop -o wide

# Node-level dataplane pods/daemonsets (verify actual names)
kubectl get daemonsets -n istio-system
kubectl get pods -n istio-system -o wide
```

With an Istio CLI whose version supports the subcommand, commands may exist to view ztunnel workload/connection state:

```bash
# Check help of your istioctl version before choosing syntax
istioctl ztunnel-config --help

# Example on supported Istio versions to view workload list
istioctl ztunnel-config workloads
```

**Caveat:** subcommand/option names vary across Istio versions and ambient implementations. An unknown-subcommand CLI error is a tool/version limitation, not proof ambient is inactive. Use APIs/logs/metrics approved by the platform owner to verify ztunnel knows the workload IP/namespace/service account/ambient mode.

### 18.1. ztunnel Must Be Healthy on the Relevant Nodes

Some faults appear only on Pods on a specific node due to node-specific CNI capture or ztunnel node agent issues. Compare source/destination nodes, ztunnel Pods on those exact nodes, readiness, restartCount, logs, and metrics. A Ready ztunnel Pod on another node **does not** prove the failing node enrolled properly.

### 18.2. HBONE Does Not Automatically Guarantee Every Flow Traverses the Tunnel

Istio ambient can use HBONE (HTTP-based overlay network encapsulation) between ztunnels/waypoints for eligible traffic. However, a direct connection to an out-of-mesh Pod, excluded port, hostNetwork path, or special node configuration may differ. Do not assert *every IP packet* from an ambient-labeled Pod is HBONE-encrypted; observe the flow and policy.

## 19. Waypoints in Ambient: Separating L4 Enrollment from L7 Attachment

An ambient workload may need a waypoint proxy for L7 HTTP routing/authorization/telemetry. Depending on version, waypoints are commonly managed via Gateway API/mesh-specific resources and involve labels such as `istio.io/use-waypoint` on a namespace/Service/Pod.

Example **for recognizing intent only**:

```yaml
metadata:
  labels:
    istio.io/use-waypoint: shop-waypoint
```

What to investigate:

1. Does the design require an L7 waypoint for this flow?
2. Is waypoint `shop-waypoint` deployed and Ready?
3. Is the actual label/attachment scope on the namespace, Service, or workload?
4. Do traffic direction and flow type traverse the waypoint in this mode/version?
5. Are `AuthorizationPolicy`/routing policies attached to the right target and layer?
6. Is the proxy receiving config and logging/metering traffic?
7. If L4 ztunnel PASSES yet L7 rules are not enforced, is it due to missing/misattached waypoint?

**Do not create waypoints or patch labels** during diagnosis. That can shift an entire group of traffic onto a new dataplane and change HTTP behavior.

## 20. Sidecar and Ambient Coexisting: Do Not Infer One Model for All Pods

During transitions, a cluster may contain:

| Workload | Actual mesh type | Appropriate evidence |
|---|---|---|
| `checkout-v1` | Sidecar | `istio-proxy`, status, xDS, redirect |
| `checkout-v2` | Ambient | Namespace/Pod enrollment, ztunnel on node |
| `legacy-db` | Non-mesh or opt-out | Platform intent, no capture, policy approval |
| `gateway` | Dedicated gateway proxy | Gateway deployment/connection logs |
| `job-migrate` | Ephemeral job with own injection | Job PodSpec at creation and policy |
| `metrics-scraper` | Excluded/hostNetwork | Host networking/data-plane route |

A namespace with conflicting positive/negative labels or mixed ambient and sidecar configs must be evaluated according to the **platform's actual admission/CNI configuration**, without assuming two stacked protection layers or a fixed precedence.

**Mistake:** running `kubectl get pods -o jsonpath='{.spec.containers[*].name}'` on an ambient Pod, seeing no `istio-proxy`, and deciding to restart it. A healthy ambient Pod may never have a sidecar by design.

## 21. Linkerd: Proxy Names and Injection Mechanisms Differ from Istio

In many Linkerd installations, workloads opt into injection via an annotation like:

```yaml
metadata:
  annotations:
    linkerd.io/inject: enabled
```

The annotation may live on the namespace or workload Pod template depending on Linkerd logic/version. Injected Pods usually have a `linkerd-proxy` container and may have `linkerd-init`, except in setups using Linkerd CNI.

Read-only:

```bash
kubectl get namespace shop -o yaml
kubectl get deployment checkout -n shop -o yaml
kubectl get pod checkout-7d9 -n shop -o yaml

kubectl get pod checkout-7d9 -n shop \
  -o jsonpath='{.spec.containers[*].name}{"\n"}'
```

If version-compatible Linkerd CLI and permissions are available:

```bash
# Control plane/data plane health; does not modify resources
linkerd check
linkerd check --proxy

# If Linkerd Viz is installed, dedicated metrics tools may exist
linkerd viz stat deploy -n shop
```

CLI syntax/features vary by version; Linkerd Viz is not installed by default and missing metrics do not prove no-injection. Also check workload Pod creation time, init/CNI intercept, sidecar Ready state, identity issuer/control plane, and live traffic.

### 21.1. Do Not Apply Istio-Specific Labels to Linkerd

- `istio-injection=enabled` is not a Linkerd opt-in label.
- `istio-proxy` is not the usual Linkerd proxy container.
- `istioctl proxy-status` is not a tool for inspecting Linkerd sidecars.
- Linkerd has its own opaque ports, protocol detection, skips, and injection exclusion policies.

If a cluster runs multiple meshes, determine which mesh each workload actually belongs to and avoid double injection/capture conflicts. Do not attach labels from two vendors simultaneously to "increase protection".

## 22. Special Workloads: Jobs, Init Containers, and hostNetwork

Not every Pod has a long-lived Deployment lifecycle.

### 22.1. Short-Lived CronJobs/Jobs

A Job may finish before an operator checks `kubectl get pods`. If a Job needs the mesh, sidecar lifecycle/termination and proxy readiness can affect completion time or Terminated conditions. Record Pod UID, ownerRef, creation timestamp, termination state, and events; do not infer from `Completed` that all outbound flows traversed the mesh.

### 22.2. Init Containers Can Run Before the Dataplane Is Ready

An init container running DB migrations may send network requests before the app/proxy/capture path is ready, depending on setup. With Kubernetes native sidecar/mesh injection, startup ordering varies by version. If only an init container fails DNS/mTLS, inspect startup sequence and container logs rather than conflating it with app traffic after Pod Ready.

### 22.3. hostNetwork and Privileged Workloads

Pods using `hostNetwork: true`, special networking, or elevated capabilities may be skipped by injectors or have non-standard interception behavior. Read the spec and platform policy; **do not** remove security by changing hostNetwork when the app needs host networking, or force injection without a test plan.

### 22.4. Resources Excluded for Operational Reasons

System components, CNI agents, mesh control planes, bootstrap jobs, workloads manipulating host networking directly, or health probe ports may be intentionally excluded by platform owners. If a Pod lacks a proxy, the first question is **was it supposed to be in the mesh?** A workload outside the mesh by design is expected state, not an incident.

## 23. mTLS and Workload Identity: Proxy Presence Alone Does Not Prove a Secure Flow

A mesh can use certificates and identities tied to ServiceAccounts/trust domains. In Istio, identities commonly take SPIFFE form such as:

```text
spiffe://cluster.local/ns/shop/sa/checkout
```

This is an **illustrative pattern**; trust domain and naming semantics can be customized. Distinguish:

- Do Pods in the mesh have proxies/ztunnels, and are identities issued and rotated properly?
- Do source and destination have compatible mTLS modes/capabilities?
- Does PeerAuthentication/mesh policy enforce strict mTLS or allow a compatible mode for legacy endpoints?
- Does AuthorizationPolicy allow the right source identity/service account?
- Are peers connecting through sidecars, ambient ztunnel, or a gateway?
- Is NetworkPolicy/CNI blocking control-plane/certificate-issuance channels?
- Does a DNS/backend identity mismatch cause certificate/SNI verification failures?

An Envoy access log with matching peer identity/certificate context supports mTLS verification; a capture showing only ciphertext does not prove **the right identity**, and an HTTP 200 request does not prove mTLS is required. Conversely, `403` may come from mesh AuthorizationPolicy or the application; identify the responder.

### 23.1. PeerAuthentication STRICT and Non-Mesh Workloads

If the destination requires strict mesh mTLS in Istio sidecar mode, a source without mesh interception or compatible mTLS capability may fail to establish a connection. However, actual behavior depends on mode/version/policy scope and port. Do not conclude "STRICT mTLS definitely blocked it" from a namespace label alone—correlate effective policy, endpoint/proxy identity, and connection error.

**Do not disable STRICT/AuthorizationPolicy as a default test.** Doing so weakens security and can mask a rollout missing sidecars.

## 24. AuthorizationPolicy and Routing Rules Are Not Proof of Enrollment

The mesh control plane may hold:

- Istio `PeerAuthentication`, `AuthorizationPolicy`, `DestinationRule`, `VirtualService`.
- `Gateway`/HTTPRoute or corresponding policy resources.
- Linkerd `Server`/authorization/identity policies, depending on release.
- CNI network policies, ingress/egress gateways.

Having a policy object does not mean every Pod has a proxy/ztunnel enforcing it; many policies have target selectors/references and mode-specific behavior. Before blaming "authz policy isn't working", verify:

1. Does the workload belong to the mesh mode where that policy applies?
2. Do target selection labels/Service/namespace match properly?
3. Does the policy apply at source, destination, gateway, waypoint, or ztunnel?
4. Has the data plane received the policy/config?
5. Does the specific request traverse the enforcement point?
6. Which identity was denied by the policy, and at what timestamp?
7. Did the app or WAF return 403 independently of the mesh?

**Do not jump to conclusions** from the existence of a policy CRD or a right-looking namespace label. Policy intent, dataplane delivery, and actual enforcement are three distinct layers.

## 25. DNS, Service, and EndpointSlice Remain the Foundation of Any Meshed Flow

A Pod with a Ready proxy can still fail due to Service DNS, endpoints, routing, or the app.

```text
App -> name payments.shop.svc.cluster.local
  |
  +-- DNS error -> no valid IP
  |
  v
Service virtual IP / address resolution
  |
  +-- EndpointSlice no ready backend -> no healthy upstream
  |
  v
Mesh proxy/ztunnel path
  |
  +-- Bad route/cluster/authz/mTLS -> mesh-specific error
  |
  v
Destination Pod listener / application
  |
  +-- TCP RST, TLS fail, HTTP 503, gRPC UNAVAILABLE
```

Read-only Kubernetes commands:

```bash
kubectl get svc payments -n shop -o yaml
kubectl get endpointslice -n shop \
  -l kubernetes.io/service-name=payments -o yaml

kubectl get pod checkout-7d9 -n shop -o yaml
kubectl get pods -n shop -o wide
```

If the Service has no ready endpoints, a mesh gateway/sidecar can report `503 no healthy upstream` even when membership and xDS are healthy. The next verification step is not adding injection labels, but checking readiness/selectors/ports and backend logs.

## 26. Proxy 503 Does Not Always Mean a Mesh Membership Error

To isolate:

| Symptom | Plausible hypotheses | Evidence |
|---|---|---|
| `no such host` before TCP | Pod DNS search/CoreDNS/sidecar DNS capture | Actual resolver/IP, query/logs |
| `connection refused` | Listener/port, proxy/local RST, backend NotReady | 5-tuple, packet RST origin, endpoint |
| `503 no healthy upstream` | Empty EndpointSlice, Envoy endpoints/health | proxy-config endpoints, Service backends |
| `503 no route` | Route config, Host/SNI/authority, control-plane delivery | Proxy route table, request headers/logs |
| `403 forbidden` | Mesh authz, WAF, app authorization | Response origin, policy verdict, request ID |
| TLS handshake fail | Identity/cert/mTLS policy, wrong endpoint/SNI | TLS/proxy logs, peer identity |
| TCP timeout | CNI/NetworkPolicy/routing/proxy startup/return path | Two-sided packet path, counters |
| Only one Pod fails | Stale Pod, injection mode/revision, node dataplane | Per-Pod spec/status, node logs |
| Only gRPC fails | HTTP/2, ALPN, route/protocol detection, app | gRPC status, proxy classification |
| Unusually long duration | Retries/circuit breaker/outlier detection/app queue | Envoy/app metrics, traces, timings |

**A passing `curl` command** from a debug Pod with different labels/namespace/ServiceAccount does not prove the real workload is handled the same way by the mesh; match identity/policy/context or document comparison limits.

## 27. Verifying Live Traffic: Do Not Stop at PodSpec

Four types of evidence carry different weight:

1. **Control intent:** namespace/workload labels, mesh policies, and revisions only state expected configuration.
2. **Kubernetes runtime:** PodSpec has a sidecar or ambient enrollment is recorded by the dataplane.
3. **Data plane state:** proxy/ztunnel is Ready, received config, holds identity/cert, and has listeners/routes/connection state.
4. **Flow-level evidence:** a request with specific source/destination/timestamp/port appears in matching dataplane logs/metrics/traces or packet captures; security/policy verdicts match expectations.

A conclusion reaching only levels 1–2 must not claim "mTLS is enabled for all connections".

### 27.1. Correlating Client, Backend, and Timestamp

Example flow `checkout.shop → payments.shop.svc.cluster.local:8443`:

```text
Client Pod:         checkout-7d9 / node-A / serviceAccount checkout
Destination:        payments.shop.svc.cluster.local:8443
Service Endpoint:   payments-6c8-xyz / node-B / serviceAccount payments
Time:               2026-12-08T10:20:00+07:00
Request ID:         order-req-1842
Expected mesh path: Istio sidecar -> Istio sidecar, mTLS STRICT
```

This is an **illustrative example**. For ambient mode, replace the path description with ztunnel/waypoint accordingly. Verify **both endpoints**; source mesh does not prove destination mesh.

### 27.2. A Connection Can Be Retried to Another Endpoint

Proxies can retry HTTP/gRPC, switch upstream host/port, or route by headers. The client sees one request while the data plane makes multiple upstream attempts. If one backend Pod is uninjected, failures can look intermittent. Log upstream endpoint, retry count/flags, and request ID rather than overall success rate alone.

## 28. Baseline Read-Only Kubernetes Commands

Commands solely to inspect workload `checkout` in namespace `shop`:

```bash
# Confirm context and namespace
kubectl config current-context
kubectl get namespace shop --show-labels

# Workload controller and effective Pod templates
kubectl get deployment checkout -n shop -o yaml
kubectl get replicasets -n shop -o wide

# Individual Pods and running containers
kubectl get pods -n shop -o wide
kubectl get pods -n shop --show-labels

kubectl get pod checkout-7d9 -n shop \
  -o jsonpath='{.spec.containers[*].name}{"\n"}'

kubectl get pod checkout-7d9 -n shop \
  -o jsonpath='{range .status.containerStatuses[*]}{.name}{": "}{.ready}{"\n"}{end}'

# Pod creation time and owner UID
kubectl get pod checkout-7d9 -n shop \
  -o jsonpath='{.metadata.creationTimestamp}{"\n"}{.metadata.ownerReferences}{"\n"}'

# Authorized Pod events/logs
kubectl describe pod checkout-7d9 -n shop
```

These are observation commands; outputs contain image names, internal IPs, annotations, and environment references that must be protected. `kubectl get ... -o yaml` may expose sensitive metadata/PodSpecs; share only relevant fields. If `checkout-7d9` was deleted/recreated, use the **actual Pod UID/timestamp from the incident**, rather than substituting a new Pod as historical evidence.

### 28.1. Separating Deployment Config, ReplicaSet History, and Current Pods

Read in order:

```text
Namespace labels now
        |
Deployment Pod template now
        |
ReplicaSet template that created each Pod
        |
Current PodSpec + creationTimestamp
        |
Current PodStatus/data plane
```

A new label on the namespace or Deployment template may **not yet be applied to live Pods**. PodStatus reflects a point in time, and container restarts may happen after a failing request; align timelines carefully.

## 29. Per-Pod Matrix: Detecting Mixed Rollouts

Build an observation table instead of merely noting "namespace enabled":

| Pod UID/name | Node | Creation time | Mesh mode | Proxy/ztunnel evidence | Ready | Revision | Endpoint ready |
|---|---|---|---|---|---|---|---|
| A/`checkout-old-1` | node-A | T-2 days | Sidecar expected | No proxy | Yes | Unknown | Yes |
| B/`checkout-new-1` | node-A | T-10 mins | Sidecar | Envoy Ready | Yes | rev-current | Yes |
| C/`checkout-new-2` | node-B | T-10 mins | Sidecar | Envoy NotReady | No | rev-current | No |
| D/`checkout-ambient-1` | node-C | T-1 hour | Ambient | ztunnel recognizes workload | Yes | ambient | Yes |

This table only illustrates **that modes can coexist**. When gathering real data:

- Do not assign ambient mode just because a sidecar is missing: you need intent and dataplane evidence.
- Do not assign `rev-current` just because the namespace tag currently points to it.
- Do not equate Pod Ready = endpoint ready unconditionally: check actual EndpointSlice conditions.
- Record Pod UID, because container names can collide between old and new Pods.
- If backends show heterogeneous modes/revisions, ask the platform owner whether that rollout/transition state is intentional.

### 29.1. Why Counting Containers in a Deployment Spec Can Mislead

The current Deployment template may have been updated while rollout is incomplete; the Service may still select Pods from the previous ReplicaSet. Thus "template has proxy" does not prove **all backends** serving current requests have proxies.

## 30. Test Environments Must Match Runtime Identity

A newly created "debug Pod" in another namespace or with different labels can:

- Not be injected even when the failing workload is injected.
- Have a different sidecar/ambient mode than the workload.
- Have a different Kubernetes ServiceAccount → different mesh identity/mTLS AuthorizationPolicy.
- Have different NetworkPolicy ingress/egress rules.
- Have a different DNS policy or different init containers.
- Schedule onto a different node → different CNI/ztunnel.
- Traverse a different proxy/egress gateway.
- Lack app retries/headers/ALPN affecting HTTP routing.

If a debug Pod is needed because the production image is minimal, obtain approval and document **context differences**. Do not use a PASS from a debug Pod to dismiss failing workload hypotheses without evidence that it hits the same interception and policy.

### 30.1. Commands Inside a Pod Are Not Strictly "Read-Only"

`kubectl exec -- cat /etc/resolv.conf` reads a file yet still interacts with the Pod. `kubectl exec -- curl ...` emits traffic and can generate logs/side effects at the endpoint. Probe only approved health endpoints, limiting frequency, timeout, and sensitive data. Do not generate test load or send business POST requests in production without approval.

## 31. Packets and Sockets: Where to Observe?

In Istio sidecar mode, packets go from the app to Envoy via local redirect, and the proxy opens an upstream connection. With ambient, node-level ztunnel and optional waypoints create different boundaries. Network captures must choose the right point:

```text
Sidecar:
 app socket -> local redirect -> Envoy inbound/outbound
            -> node CNI -> destination proxy -> destination app

Ambient:
 app socket -> node CNI capture -> source ztunnel
            -> (HBONE / waypoint if applicable)
            -> destination ztunnel -> destination app
```

Running `ss` inside the application container can show the local app→service socket; node captures can show proxy-to-proxy/ztunnel connections rather than the original app 5-tuple. Running `tcpdump` inside the Pod network namespace can record loopback traffic while missing the host/ztunnel HBONE path.

**Note:** Encryption/TLS, packet offloads, eBPF CNI, network namespaces, and sidecar redirection mean a capture on one interface represents only one segment. Do not "prove no mTLS" because capture on the application → local proxy socket is unencrypted; mTLS can apply on the proxy-to-proxy segment.

### 31.1. When Are Proxy Metrics/Logs Sufficient?

A flow whose request ID and upstream Pod/IP are recorded in proxy access logs with matching timestamps shows the proxy handled that flow. To assert policy/mTLS enforcement, inspect the corresponding metadata or targeted dataplane metrics/config, not just increasing request counts. Access logs can be disabled/sampled; missing logs do not prove bypass.

## 32. Separating Mesh Issues from DNS, Routing, TCP, TLS, and HTTP

Before touching injection, classify the failure point:

| Evidence | Prioritized suspect layer | Do not infer |
|---|---|---|
| `no such host` or NXDOMAIN | DNS, namespace, search path | Necessarily missing sidecar |
| DNS returns right Service IP, TCP timeout | Routing, NetworkPolicy, mesh intercept, backend | CoreDNS is broken |
| TCP RST before TLS | Listener, proxy reset, network policy reject | Definitely a cert error |
| Envoy upstream cluster empty | Endpoint/config sync/backend readiness | Need to enable namespace injection |
| TLS cert unknown/identity deny | Mesh mTLS trust/cert or app TLS | Mesh enrollment is definitely wrong |
| Proxy 503 with UF/NR flags | Upstream connect/config, endpoint, policy | Restarting Pod fixes root cause |
| HTTP 401/403 from app | Application authn/authz | Blocked by mesh AuthorizationPolicy |
| HTTP 403 from Envoy policy | Mesh authz effective target/identity | App business logic is wrong |
| Only old Pods fail | Stale injection/template/revision | Cluster-wide mesh is down |
| Only Pods on one node fail | CNI/ztunnel/node-level path | Namespace label is wrong |
| gRPC UNAVAILABLE | Transport, L7 route, timeout, identity | DNS is always broken |

To distinguish **proxy-generated** from **application-generated** 503/403, compare headers/log response flags/traces and backend request IDs, not HTTP status alone.

### 32.1. HTTP/2, gRPC, and QUIC Have Different Proxy Paths

Envoy/gateways classify and route HTTP/1.1, HTTP/2/gRPC based on service port naming, appProtocol annotations, and ALPN. UDP/QUIC support/capture varies across mesh products/modes/versions. A passing TCP health check does not prove UDP/443/QUIC is in the mesh, and an HTTP/1.1 request does not test gRPC streaming. This lesson prioritizes **confirming enrollment and path** before diving into protocol-specific failures.

## 33. Hypothesis Matrix — Falsifying Tests

| Hypothesis | Prediction if true | Evidence that could falsify |
|---|---|---|
| Namespace labeled yet old Pod uninjected | Old Pod created before label, no proxy | Old Pod has effective proxy/ambient enrollment |
| Pod opted out of injection | Template annotation/label specifies skip | Admission/webhook explicitly shows Pod was selected |
| Wrong revision | Pod proxy connects to unexpected control plane | Proxy/revision state matches target |
| Webhook fail-open | Some Pods created unmutated during webhook timeout | Logs/events show intentional skip or ambient mode |
| Sidecar present yet proxy NotReady | Container status false/restarts, init errors | Proxy Ready and handling flows |
| Istio CNI broken on one node | Pods on that node lack capture, other nodes healthy | Capture and proxy path work properly on that node |
| Outbound port excluded | Effective capture config contains matching exclusion | Flows on that port show proxy evidence |
| Ambient Pod misclassified as no-mesh | Has ambient label + ztunnel workload entry | Lacks actual enrollment/config |
| Ambient L7 not applied | Waypoint unattached/not handling flow | Waypoint receives traffic and enforces policy |
| Linkerd injection broken | Pod lacks `linkerd-proxy` despite confirmed intent | Using another mesh or valid Pod opt-out |
| DNS failure, not mesh | QNAME fails to resolve before TCP | App has remote IP and proxy refused |
| Endpoints NotReady | Service EndpointSlices empty/stale | Backends ready, upstream config right |
| Mesh identity mismatch | mTLS peer identity/policy denies | Identity and policy match; app auth failed |
| Proxy enrolled yet sidecar logs empty | Access logging disabled/sampled | Bounded flow evidence shows bypass |
| Mixed upgrade state | Proxy versions/revisions differ across Pods | All Pod UIDs on the same target revision |
| HostNetwork intentionally excluded | Policy design excludes that workload | Intent requires mesh for hostNetwork and dataplane supports it |

A good test has predictions and **a way to falsify**; do not merely collect more logs and then change configs.

## 34. 14-Step Diagnostic Procedure

### Step 1 — Define the Actual Flow

Record source/destination Service, namespace, Pods, port/protocol, timestamp, request ID, and error. Scope to one representative flow within permissions.

### Step 2 — Verify Kubernetes Context and Mesh Platform

Confirm the right cluster, revision, product/version, and sidecar/ambient/Linkerd mode. Do not look at `istio-system` and assume everything uses Istio.

### Step 3 — Determine Workload Intent

Read platform policy confirmed by owners along with namespace/workload labels/annotations. Distinguish opt-in, opt-out, mode, and revision.

### Step 4 — List All Pod Endpoints

Read Service selector/EndpointSlices and Deployment/ReplicaSets; do not sample just one Pod. Record Pod UID, node, and creation timestamp.

### Step 5 — Reconcile Admission Against Runtime PodSpec

In sidecar mode, inspect containers/init/annotations, templates, and webhook selectors. In ambient, inspect enrollment labels/CNI/ztunnel. Do not treat missing init containers as automatic failure.

### Step 6 — Check Readiness and Events

Verify Ready status, restarts, bootstrap/init errors, image pulls/resource pressure for sidecar/ztunnel/node agents on both source and destination.

### Step 7 — Verify Revision/Control Plane

For sidecars use `istioctl proxy-status`/proxy-config when authorized; for ambient inspect ztunnel state; for Linkerd use the matching CLI/certificate health checks. Record version/revision.

### Step 8 — Verify Interception Capture Config

Read exclusions, CNI setup, port/protocol, hostNetwork, and traffic direction. Sidecar presence does not mean every flow is captured.

### Step 9 — Verify Service Discovery and Endpoints

Verify DNS FQDN/ClusterIP, Service ports, EndpointSlices Ready, and app listeners. The mesh does not fix wrong DNS or wrong targetPort.

### Step 10 — Check NetworkPolicy and Network Path

Inspect CNI, namespace/Pod labels, service dataplane, return routes, DNS, TCP, and HBONE/waypoint or mTLS ports per architecture; do not open all ports to test.

### Step 11 — Correlate Proxy/ztunnel Logs with One Request

Bound the time window; read source/dest flows, response flags, upstream hosts, retry counts, policy/identity verdicts, and mesh metrics. Lack of access logs does not prove lack of traffic.

### Step 12 — Separate Mesh Errors from Application Errors

Separate DNS errors, TCP connect, proxy upstream, mTLS, HTTP/gRPC status, and app handler logs. For a 503, identify the emitter and reason.

### Step 13 — Conclude Across Four Layers

Intent → enrollment → dataplane health → effective traffic. State "observed / not observed / unmeasured" and the Pod/flow scope; do not generalize from one Pod to the whole fleet.

### Step 14 — Hand Over to Owner and Post-Check

If rollout/relabeling/policy/revision updates are needed, platform/security owners approve with rollback. Afterward, verify **all relevant endpoint Pods**, mesh identity/config sync, TCP/TLS/HTTP flows, and out-of-mesh services per design.

## 35. Practice Building a Verification Sheet Before Concluding

Short template:

```text
Cluster / context:
Namespace / workload:
Expected mesh product:
Expected mode: sidecar | ambient | Linkerd | exempt
Expected revision:
Policy owner/source:
Service endpoint Pods (UID, node, age):
Pod template labels/annotations:
Running Pod labels/annotations:
Injection/admission observed:
Data plane status (per-Pod or per-node):
CNI/iptables/redirect status:
Control-plane connection and sync:
Traffic sample (timestamp, request ID, tuple):
Policy/mTLS verdict:
Application/TCP/TLS/HTTP result:
Unverified items:
Remediation owner:
Change ticket and rollback:
Post-change validation:
```

Do not write "PASS" without an actual measurement. If a rollout intentionally has mixed modes, document **allowed exceptions** and acceptance criteria for each Pod group.

## 36. Case Study A — Namespace Label Enabled, Yet Old Pod Uninjected

**Symptom:** After enabling `istio-injection=enabled` on namespace `shop`, only a portion of `checkout → payments` traffic fails when policy switches to STRICT.

**Hypothetical data:**

```text
Namespace labels now:
  istio-injection=enabled

payments-old-a created 2 days ago:
  containers: app
  ready: true

payments-new-b created 10 minutes ago:
  containers: app, istio-proxy
  proxy ready: true

Service EndpointSlice:
  both Pods are still eligible endpoints
```

**Analysis:** Injection occurs at Pod creation; current labels do not modify old Pods. There may be a mixed endpoint set with differing mTLS behavior. Still, HTTP errors must be tied to actual endpoints and policies rather than immediately blaming STRICT.

**Test:** Compare Pod creation/UID, owner ReplicaSet, EndpointSlice, actual flow logs, proxy identity, and policy. Owner prepares a controlled rollout if design requires all backends meshed; do not restart the whole namespace unilaterally.

## 37. Case Study B — Deployment Metadata Has Label, Pod Template Does Not

**Evidence:** `kubectl get deployment checkout -o yaml` shows the injection label in Deployment `metadata.labels`; `spec.template.metadata.labels/annotations` lacks the platform-required injection label/annotation. Namespace has no default injection.

**Analysis:** Deployment metadata is not automatically copied into the Pod template. Automatic injection evaluates created Pods against namespace/Pod selectors; labels on the parent Deployment do not necessarily take effect.

**Test:** Read actual PodSpec/annotations, template, mutating webhook selectors, and admission events. To fix, update the proper template field via owner/release pipeline rather than patching live production Pods.

## 38. Case Study C — Proxy Container Present Yet NotReady

**Data:**

```text
spec.containers: app istio-proxy
status:
  app ready=true
  istio-proxy ready=false restarts=7
events:
  readiness probe failed
```

**Analysis:** Spec-level enrollment succeeded yet the data plane is unhealthy. Causes could be control-plane connection, cert/SDS, image/resource/bootstrap, or readiness probe. Do not blame missing proxy injection since the proxy is present.

**Test:** Inspect exact Pod events, bounded proxy logs, proxy-status by revision, and kubelet/resource pressure; identify the failure before altering resources or restarting.

## 39. Case Study D — Pod Injected with the Wrong Revision

**Context:** Namespace switched tag `stable` to the new control plane, yet some older Pods still keep pre-migration proxy bootstrap/revision.

**Analysis:** Updating a namespace tag does not change the sidecar image/config of running Pods. Proxy versions/control planes can differ across endpoints, causing discrepancies in routes/mTLS/security configs.

**Test:** Check Pod creation timestamps, images/annotations, `istioctl proxy-status`, and endpoints per UID; compare expected version/revision with runtime. Owner decides rollout staging/rollback; do not arbitrarily edit webhook/revision labels.

## 40. Case Study E — Webhook Fail-Open Creates Uninjected Pod

**Context:** A new Pod created in a sidecar-enabled namespace lacks `istio-proxy`. At the same time, Kubernetes events/admission logs show webhook timeouts; the webhook has `failurePolicy: Ignore` in live config.

**Hypothesis:** Pod was admitted without mutation because the webhook was unavailable. However, you must still rule out selector/opt-out/mode differences and verify events match the exact Pod UID/time.

**Test:** Inspect mutating webhook config, selectors, CABundle/service availability with owner, admission logs, Pod creation time, and template. Do not change failurePolicy or trigger rolling restarts before the platform team confirms the cause; fail-open can be a security risk requiring escalated review.

## 41. Case Study F — Sidecar Lacks istio-init Because Istio CNI Is Used

**Data:** Pod has `istio-proxy` Ready, no `istio-init` init container; node has a matching Istio CNI DaemonSet and flow metrics prove traffic traverses the proxy.

**Analysis:** This can be normal Istio CNI design. Checking solely for `istio-init` creates false negatives.

**Test:** PodSpec, CNI owner/node readiness, redirect config, and proxy flow logs. Do not manually add init containers or alter Pod security context without evidence.

## 42. Case Study G — Outbound Port Excluded

**Symptom:** HTTP to Service A has proxy telemetry, yet TCP/5432 traffic to database B has none and an expected mesh policy for the database does not apply.

**Evidence:** Pod template or effective redirection config has `excludeOutboundPorts: "5432"` per deployment/version.

**Analysis:** This may be an intentional opt-out for database/probes, or a misconfiguration causing bypass. Missing TCP access logs could also mean telemetry is disabled, so check flows/tuples/captures before concluding.

**Test:** Inspect annotated template, actual Pod intercept, source socket port, proxy L4 metrics, and network traces. Owner decides whether capturing that port suits protocol/security requirements; do not remove exclusions blindly.

## 43. Case Study H — Ambient Workload Without Sidecar Is Already in Mesh

**Data:**

```text
Namespace shop:
  istio.io/dataplane-mode=ambient
Pod containers:
  app only
Node dataplane:
  ztunnel on node is Ready
Workload table:
  pod IP/service account enrolled (verified)
Flow:
  ztunnel logs/metrics show secure path for representative request
```

**Analysis:** Not seeing `istio-proxy` inside the Pod is **normal** in ambient mode. Confirm enrollment/ztunnel + actual traffic; do not enable sidecar injection to "add the mesh".

**Pitfall:** Ready ztunnel and a workload entry do not prove an L7 waypoint is attached; that is a separate check.

## 44. Case Study I — Ambient L4 Works, Yet L7 Waypoint Is Unattached

**Symptom:** Ambient Pods communicate over TCP with ztunnel flows, yet an HTTP AuthorizationPolicy expected to block a path does not apply. Operator assumes ambient enrollment is broken.

**Control data:** ztunnel recognizes the workload/service account and L4 protection works. However, no waypoint deployment/attachment exists for Service `payments`, or label `istio.io/use-waypoint` does not select the right waypoint per current architecture.

**Analysis:** Ambient L4 ztunnel and L7 waypoint are **two functional layers**. A workload can be properly enrolled in ambient mesh while lacking the enforcement point for L7 policies. Verify policy target, mode, and traffic direction for the Istio version.

**Test:** Read namespace/Service/workload waypoint labels, platform-created Gateway API resources, waypoint Ready status, route/policy config, and actual waypoint logs. Do not create waypoints or label production traffic without change control.

## 45. Case Study J — Node-A ztunnel Fails, Node-B Pods Healthy

**Symptom:** Ambient-labeled Pods on node-A cannot establish a secure path to the Service; Pods in the same namespace with equivalent labels on node-B work fine.

**Hypothesis:** node-A ztunnel, CNI redirection/node networking, or node resource pressure is affecting capture. Alternatively, node-A Pods may have different configs or node-topology-dependent NetworkPolicies.

**Test:** Verify ztunnel DaemonSet Pod on node-A specifically, restarts/readiness/logs, workload enrollment, source/dest Pod IPs, routes/NetworkPolicies, and a bounded traffic test. Compare against node-B with identical qname, port, policy, and time.

**Do not:** Blindly restart the entire ztunnel DaemonSet or disable Istio CNI; these components protect multiple workloads.

## 46. Case Study K — Linkerd Namespace Opt-In, Yet Pod Uninjected

**Context:** Namespace `shop` has annotation `linkerd.io/inject: enabled`; an old Pod lacks `linkerd-proxy` while a new Pod has it.

**Analysis:** Linkerd proxy injection also depends on admission and Pod creation time. Linkerd's container name **differs from `istio-proxy`**, so scripts grepping `istio-proxy` report wrongly. With Linkerd CNI, `linkerd-init` may not appear.

**Test:** Compare current namespace annotations, Pod template, Pod creationTimestamp, actual `spec.containers`, status, injection logs, and Linkerd CLI `check --proxy` if supported. If the Pod has an opt-out annotation or is in an excluded scope, it may be intentional. Do not force double injection with Istio.

## 47. Case Study L — hostNetwork Workload Outside Mesh by Design

**Context:** A network agent DaemonSet uses `hostNetwork: true`, privileged permissions, and needs direct node networking. The namespace has the sidecar injection label, yet the Pod has no sidecar.

**Analysis:** Injection may be excluded by platform policy to avoid breaking networking or because the mode is unsupported; lacking a proxy is not automatically a fault. Know **this workload's intent** and exceptions approved by security owners.

**Test:** Read PodSpec/hostNetwork, admission selectors/annotations, platform exception policies, and node/network requirements. Do not disable hostNetwork or force a proxy into the agent just to reach "100% containers have proxies", as that can cause a node outage.

## 48. Case Study M — Authorization Deny Due to Service Account Identity

**Symptom:** Pod has Ready Envoy sidecar, xDS SYNCED; TCP/mTLS to destination is established, yet requests return 403 from the mesh authorization layer.

**Hypothetical evidence:** Source Pod uses ServiceAccount `checkout-debug` while policy only allows `checkout`; proxy logs/identity metadata match the denial. A debug Pod in the same namespace with a different SA behaves differently from the production workload.

**Analysis:** The workload **is enrolled in the mesh**; the fault is identity/policy scope, not missing injection. A right namespace label does not grant access to the Service by itself.

**Test:** Verify Pod serviceAccountName, peer identity, policy selectors/targetRefs, traffic path, and 403 origin. Owner adjusts identity/policy following least privilege if design requires it; do not disable AuthorizationPolicy as a "quick fix".

## 49. Case Study N — Envoy 503 Because EndpointSlice Has No Ready Backends

**Data:**

```text
Pod checkout:
  app Ready; istio-proxy Ready
istioctl proxy-status:
  proxy SYNCED
payments Service:
  port 8443 -> targetPort 9090
EndpointSlice:
  no ready backend endpoint
checkout request:
  503 no healthy upstream
```

**Analysis:** Control plane and sidecar may be healthy, yet the downstream Service has no backends. Check selector, Pod readiness/ports, EndpointSlice, and backend Deployment; 503 does not prove a proxy lacks injection.

**Test:** Compare Service/EndpointSlice, Envoy cluster/endpoints, and backend logs at the same timestamp. Do not restart CoreDNS or toggle namespace injection just because the Service returned 503.

## 50. Case Study O — Wrong DNS Namespace Before Reaching Mesh

**Context:** Pod `checkout` in namespace `shop` calls `http://billing:8080`, yet Service `billing` lives in namespace `finance`. DNS for short name `billing` returns NXDOMAIN; the sidecar is present and Ready.

**Analysis:** The resolver likely tries `billing.shop.svc.cluster.local`, not the Service in `finance`. The primary issue is name/namespace/search path, not injection.

**Test:** Read `/etc/resolv.conf` inside the exact Pod, query FQDN `billing.finance.svc.cluster.local.` (matching actual cluster domain), inspect the Service object and actual app DNS error. Once name resolution works, continue checking mesh routing/mTLS/TCP per policy.

**Conclusion:** A Ready proxy does not make a wrong-namespace hostname valid.

## 51. Case Study P — Mesh Present, Yet Connection Uses Excluded Path or Another Proxy

**Context:** Pod is sidecar-injected with normal HTTP/gRPC metrics, yet requests to an external address never appear in access logs; network capture shows traffic taking a corporate proxy or unexpected direct egress.

**Competing hypotheses:**

- Destination port/IP is excluded from interception.
- App uses an explicit HTTP forward proxy, so DNS and actual destination differ from the origin.
- App uses hostNetwork/capabilities/special socket options.
- Access logging is disabled or sampled, not bypass.
- Ambient/sidecar mode/path differs from the diagram the team is using.
- An egress gateway applies at another hop, and the operator is reading the wrong proxy's logs.

**Test:** Record URL/proxy mode, local/remote socket IPs, effective capture config, Pod/netns node mode, Envoy/ztunnel metrics, and packet captures at the right boundaries. Do not conclude "mesh is unprotected" simply because the app proxy log lacks one request.

## 52. Self-Practice Exercises with Answers

### Exercise 1 — Namespace Has istio-injection=enabled: Enough to Conclude All Pods Are Meshed?

**Answer:** No. The current label represents intent/selector; injection happens at Pod creation. Old Pods, opt-outs, ambient mode, webhook failures, or different templates can produce different runtime states. Verify **each Pod UID, spec/status, and flow**.

### Exercise 2 — Pod Has istio-proxy with Status ready=false: Call It Unenrolled?

**Answer:** Describe precisely: the Pod **is spec-injected** yet the dataplane is NotReady; you cannot conclude traffic is secured and functional. Inspect proxy logs, events, xDS/cert/CNI, and timestamps.

### Exercise 3 — Is Missing Sidecar in an Ambient Pod a Fault?

**Answer:** Not by default. Ambient mesh primarily uses node-level ztunnel and optional L7 waypoints. Verify `istio.io/dataplane-mode=ambient`, workload enrollment, CNI/ztunnel, and flows; do not expect `istio-proxy` in the Pod.

### Exercise 4 — Namespace Changes istio.io/rev=stable: Do Old Pods Automatically Switch Proxy Revision?

**Answer:** No. Running Pods keep their PodSpec/bootstrap and proxy version from creation time unless a specialized mechanism exists. Check runtime and rollout/Pod creation; changing the revision label does not re-inject old Pods.

### Exercise 5 — Do Labels on Deployment Metadata Automatically Enter the Pod Template?

**Answer:** No. Inspect `spec.template.metadata` and actual Pod metadata, because webhooks/admission evaluate created Pods rather than Deployment top-level labels.

### Exercise 6 — istio-proxy Present Without istio-init: Proof of Broken Injection?

**Answer:** No. Istio CNI can configure traffic redirection instead of an init container. Check CNI mode/health/flows; do not treat `istio-init` as mandatory.

### Exercise 7 — How to Verify Which Workload Actually Receives Service Requests?

**Answer:** Read Service selectors and EndpointSlices (targetRefs/ready), and correlate proxy upstream host/IP/request ID. Do not pick one Pod at random and conclude for the whole Service.

### Exercise 8 — Does Pod Ready Prove mTLS Applies to Every Flow?

**Answer:** No. Proxy/ztunnel readiness is only a health signal. You need identity/certs, policies, interception, actual connections, and telemetry or packet evidence on the relevant leg.

### Exercise 9 — Does Istio proxy-status SYNCED Prove HTTP Routes Are Right?

**Answer:** Not enough. It reports sync status of certain xDS resources, not that a specific route/endpoint/mTLS/authz matches or that the app used that path. Use proxy-config and flow logs.

### Exercise 10 — Does Absence of a Request in One Proxy Access Log Prove Bypass?

**Answer:** No. Access logging may be disabled/sampled, TCP logs differ from HTTP, the operator may be inspecting the wrong Pod/time/mesh mode, or traffic traversed another proxy/gateway. Gather dataplane metrics/captures and the exact 5-tuple.

### Exercise 11 — Why Might failurePolicy: Ignore Require Security Review?

**Answer:** If the admission webhook fails, Ignore can allow Pods to be created unmutated under certain conditions, leaving workloads without expected controls. Still, that is only a hypothesis; prove selectors, admission events, and actual Pods before blaming it. Do not change failurePolicy arbitrarily.

### Exercise 12 — Proxy Ready Yet One TCP Port Skips the Mesh?

**Answer:** May be due to excludeInbound/OutboundPorts, IP ranges, capture mode/hostNetwork, or missing telemetry. Inspect effective config, actual source/dest/port, and flow path. Ready does not guarantee every port is intercepted.

### Exercise 13 — Is Ambient Enrollment Enough to Enforce All HTTP AuthorizationPolicies?

**Answer:** No. Certain L7 policies/routes require waypoint attachment depending on mode/version. Verify waypoint, attachment, and actual L7 enforcement point; ztunnel L4 enrollment is a separate layer.

### Exercise 14 — Does Linkerd Use an istio-proxy Container?

**Answer:** Not by default. Linkerd typically uses `linkerd-proxy`, the `linkerd.io/inject` annotation, and may use Linkerd CNI instead of an init container. Use the right mesh tooling/implementation.

### Exercise 15 — Debug Pod Calling Service PASSES: Proves Source App Pod Is Properly Meshed?

**Answer:** No. A debug Pod can differ in namespace, node, labels, ServiceAccount, dnsPolicy, CNI/sidecar, and egress/AuthorizationPolicy. Test in the same workload context or document limitations.

### Exercise 16 — Must a hostNetwork Pod Without a Sidecar Be Injected at All Costs?

**Answer:** No. It may be an intentional exclusion because the Pod requires node networking or the platform does not support that mode. Check intent with security/platform owners; do not force injection and cause an outage.

### Exercise 17 — What Happens with PeerAuthentication STRICT and an Uninjected Backend?

**Answer:** It can cause incompatible connections if the flow requires mesh mTLS, though behavior depends on policy scope, mode, and dataplane. Verify backend Pods/endpoints, actual connection errors, peer identities, and policies before finalizing the cause.

### Exercise 18 — Is 503 no healthy upstream an Injection Error?

**Answer:** Not automatically. The Service may lack ready EndpointSlices, Envoy clusters/endpoints may be stale, or backend readiness/app may be down. Check backend readiness, proxy-config endpoints, request IDs, and status flags.

### Exercise 19 — How Does HTTP 403 from Istio AuthorizationPolicy Differ from App HTTP 403?

**Answer:** Determine the **response-generating component** via proxy access logs, response flags, policy verdicts, and application logs/request IDs. Identical 403 status does not indicate a single source.

### Exercise 20 — Istio Ambient Workload on node-A Fails, node-B Healthy: What to Check?

**Answer:** node-A ztunnel/CNI capture, workload enrollment, DaemonSet Pod readiness/logs, node routing/NetworkPolicy, actual flow/identity. Do not conclude cluster-wide control plane outage from one node.

### Exercise 21 — Service Has Three Endpoints, One Lacks Proxy: Will Exactly 1/3 of Requests Fail?

**Answer:** No. Endpoint readiness, retries, connection reuse, traffic splits, load balancers, locality, or sticky sessions alter the ratio. Log the chosen endpoint for both passing and failing requests.

### Exercise 22 — If a DNS Name Fails to Resolve While Proxy Is Ready, Fix the Mesh First?

**Answer:** No. Check DNS queries, namespace, Pod resolver config, and Service FQDN/CoreDNS; failure may happen before TCP/mesh routing starts. Once DNS works, verify TLS/HTTP/policy.

### Exercise 23 — Should You Rollout Restart a Deployment to Test Auto-Injection?

**Answer:** Not during a read-only task. Rollouts create new Pods, can disrupt traffic, and destroy evidence; they require owner/change control, backup/rollback, and acceptance criteria. Inspect admission events and current spec/status first.

### Exercise 24 — Once a Pod Is in the Mesh, Is Its Revision and Security Identity Guaranteed Right?

**Answer:** No. The Pod may be on an old revision, have unsynced proxy xDS, or hold a different ServiceAccount/trust domain identity than expected. Verify runtime proxy/control plane, peer identity, and per-flow policy verdicts.

### Exercise 25 — When Is There Enough Basis to Conclude a Workload Is "Enrolled in Mesh as Expected"?

**Answer:** When consistent evidence spans platform intent/mode/revision down to Pod runtime (sidecar or ambient), dataplane Ready with appropriate config/identity; real Service endpoints are verified; a representative flow crosses the right interception/enforcement point; mTLS/authz/routing or L7 policies are confirmed as needed; and no unhandled exceptions remain. If effective flow has not been measured, report only the verified level (e.g., "injected and Ready") rather than claiming all traffic is meshed.

## 53. Workload Mesh Diagnostic Report Template

```text
Incident:
  Intermittent checkout -> payments 503 after mTLS policy rollout
Window:
  2026-12-08T10:20:00+07:00 to 10:30:00+07:00
Cluster/context:
  cluster-staging-01 (verified)
Service mesh:
  Istio sidecar mode; expected revision stable
  Version/revision mapping verified by platform owner
Source:
  namespace=shop, Deployment=checkout
  Pod UID/name, ServiceAccount, node and creation time recorded
Destination:
  Service=payments.shop.svc.cluster.local
  TCP port=8443; EndpointSlice targetRef and ready conditions recorded
Expected enrollment:
  source and destination Pods must have Ready sidecars
  PeerAuthentication and authorization policy scope recorded
Namespace intent:
  istio-injection=enabled (observed now)
Pod-level evidence:
  payments-old-a: app only, created before labeling
  payments-new-b: app + istio-proxy, proxy Ready
  webhook selection and revision comparison recorded
Actual traffic:
  request ID and selected destination Pod logged when available
  flow-level proxy/mTLS telemetry still partially unverified
DNS/network:
  Service FQDN/port and EndpointSlices checked
  TCP failures correlated with one backend subset (hypothesis)
Assessment:
  Mixed Pod enrollment is confirmed
  Contribution to mTLS/503 is plausible, not yet fully proven
Gaps:
  Need per-request peer identity, upstream endpoint and proxy response flags
Remediation owner:
  Platform/application/security teams; controlled rollout plan
Safety:
  No restart, relabel, webhook, CNI or mTLS policy change during diagnosis
After approved change:
  Check all endpoint Pod UIDs/revisions/Ready states
  Verify representative mesh flow and request identity/policy
  Verify application TCP/TLS/HTTP and negative tests for unauthorized callers
  Check rollback/readiness and metrics across nodes
```

All outputs are **hypothetical exercises**. One Pod with a proxy and one Pod without a proxy proves **heterogeneous enrollment**, yet does not prove the **final cause** of every 503 error. Reports must distinguish real evidence, hypotheses, and missing measurements.

### 53.1. Phrasing a Properly Scoped Conclusion

> "Namespace shop currently has the sidecar injection label. Two older payments Pods were created before the label changed and lack proxy containers; the newer Pod has a Ready sidecar. EndpointSlice still selects both groups, so mesh enrollment is inconsistent across backends. We have not yet verified enough peer identity/flow-level logs to assert this is the sole source of HTTP 503s. Requesting the platform owner to review the rollout plan and request traces before altering configuration."

A conclusion like this is far more useful than "Istio is broken, just restart" because it states precisely **what was observed** and **what evidence is still missing**.

## 54. Checklist Before Declaring a Workload Enrolled in the Mesh as Expected

- [ ] Correct cluster/context, namespace, workload controller, Pod UIDs, and incident window.
- [ ] Platform owner confirmed **mesh product, version, mode, intended revision**, and exceptions.
- [ ] Did not treat a namespace injection label as proof all current Pods were mutated.
- [ ] Inspected Service selectors/EndpointSlices to identify **exact backend Pods receiving traffic**.
- [ ] Compared Deployment/StatefulSet/Job Pod template with actual PodSpec and ReplicaSet history.
- [ ] Recorded creationTimestamp of each Pod relative to namespace label/revision changes.
- [ ] For Istio sidecar, checked `istio-proxy` container and injection metadata at live runtime.
- [ ] For CNI mode, did not require `istio-init`; checked CNI/node health.
- [ ] For ambient, verified `istio.io/dataplane-mode=ambient`, ztunnel on node, and workload enrollment.
- [ ] Did not use sidecar absence to declare an ambient workload "out of mesh".
- [ ] If L7 policy is needed on ambient, verified actual waypoint/attachment/routes.
- [ ] For Linkerd, used `linkerd.io/inject`, `linkerd-proxy`, and Linkerd-specific diagnostics.
- [ ] Read namespace labels and workload/Pod opt-out/injection annotations per version.
- [ ] Checked webhook selectors, failurePolicy, and events when a new Pod failed to inject.
- [ ] Did not guess failurePolicy as root cause without admission logs and selector evidence.
- [ ] Verified proxy/ztunnel Ready, restart count, control-plane connection, and config sync.
- [ ] Compared current control-plane revision/tag against each Pod's **runtime revision**.
- [ ] Checked effective capture exclusions, ports, IP ranges, hostNetwork, and traffic direction.
- [ ] Concluded valid mTLS/identity only with matching flow/cert/policy evidence.
- [ ] Did not treat empty proxy access logs as bypass proof if logging is disabled/sampled.
- [ ] Correlated live flows with source/destination/ServiceAccount, request ID, and time.
- [ ] Separated DNS/service EndpointSlice/TCP/TLS/HTTP failures from injection/mesh failures.
- [ ] Separated proxy-generated 503/403 from app/WAF-generated status codes.
- [ ] Checked for single-Pod/node/revision faults and mixed rollout states.
- [ ] Documented differences in labels, SA, node, policy, and dnsPolicy for any debug-Pod tests.
- [ ] Did not rollout restart, edit injection labels, Corefile/webhooks, CNI, or disable security policies during diagnosis.
- [ ] All remediation requires owner, change control, blast radius, rollback, and post-change tests.
- [ ] Post-change, verified all endpoint Pod UIDs and flow-level telemetry in the right mode.
- [ ] Report only claims the proven level: intent / enrollment / data plane health / effective traffic.

**Conclusion:** "Workload is enrolled in the service mesh" is not a single check of a namespace label or container count. For sidecars, reconcile Pod creation-time admission, template, revision, proxy Ready state, redirection, and xDS; for ambient, verify ztunnel/CNI enrollment and waypoints when L7 policy requires them; for Linkerd, use the corresponding labels and proxies. Then correlate **every Pod actually serving as a Service endpoint** against a TCP/TLS/HTTP flow with known timestamp and identity, separating DNS/Service/NetworkPolicy/application issues from mesh issues. Only when *intent → enrollment → healthy dataplane → live traffic handled properly* are all backed by evidence can we confirm a workload is enrolled in the mesh as expected, in keeping with the `NETWORK_TROUBLESHOOTING` mindset.
