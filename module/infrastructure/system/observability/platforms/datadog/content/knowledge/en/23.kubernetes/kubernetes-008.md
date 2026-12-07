# Admission Controller and Automatic Instrumentation Options

Installing the Datadog Agent on Kubernetes does not automatically guarantee every application emits traces. An application needs the SDK loaded properly, a delivery path to the Trace Agent, and service identity configuration. The Admission Controller can automatically inject part of the pod configuration, while SDK injection or Single Step Instrumentation determines how the tracing library enters the application.

This lesson distinguishes those options and walks through a scoped rollout in a lab namespace. We progress from desired configuration to mutated new pods, active SDK, and real traces—never treating a label or an init container as proof that APM is complete.

## 1. Where Does the Admission Controller Sit During Pod Creation?

Kubernetes provides admission webhooks to inspect or mutate requests before objects are persisted by the API flow. A mutating webhook returns changes to the object; it is not a process running inside each application.

```mermaid
flowchart LR
    D[Deployment creates new pod] --> A[Kubernetes API admission]
    A --> W[Datadog mutating webhook]
    W --> P[Pod spec after mutation]
    P --> K[Scheduler and kubelet]
    K --> R[App starts with injected config]
    R --> T[SDK sends traces to Agent]
    T --> B[Datadog APM]
```

The Datadog Admission Controller is part of the Cluster Agent and can inject SDK/DogStatsD connection settings and standard tags into pods. It is a `MutatingAdmissionWebhook`, which does not mean every application's code already has instrumentation. [Datadog Admission Controller documentation](https://docs.datadoghq.com/containers/cluster_agent/admission_controller/).

Separate the failure layers:

| Layer | Example |
| --- | --- |
| Admission | API server cannot call webhook or object falls outside scope |
| Mutation | New pod lacks the expected injected spec fields |
| Startup/injection | SDK image fails to pull or injector fails during initialization |
| Runtime instrumentation | Process runs yet fails to load the SDK properly |
| Trace transport | SDK cannot connect to Trace Agent |
| Backend/query | Traces go to wrong site/service or wrong timeframe selected |

Investigating in order prevents tuning Agent endpoints before the pod even receives SDK injection.

## 2. Injecting Configuration Is Not Injecting the SDK

A pod may receive `DD_AGENT_HOST` or `DD_TRACE_AGENT_URL` to locate where to send data. If the application lacks a tracing SDK, those variables do not create spans on their own.

Likewise, receiving `DD_SERVICE`, `DD_ENV`, and `DD_VERSION` sets metadata. It does not turn an unsupported process into a fully traced application.

| Automated Task | What It Solves | What Is Still Needed |
| --- | --- | --- |
| Agent endpoint injection | App knows the path to the receiver | SDK/client must exist and speak the right protocol |
| Standard tag injection | Identifies service/env/version | Values must reflect the actual workload |
| SDK/library injection | Places library and loading mechanism into pod | Compatible runtime/framework, process loads it cleanly |
| SSI workload targeting | Centrally selects workloads and instrumentation config | Scope/version/rollout and data verification |
| Custom instrumentation | Adds business spans in code | Context design, attributes, and semantics checks |

A common trap is finding library files on the filesystem while the application process has no mechanism loading them. Evidence must go beyond volumes or init containers: inspect the runtime and a trace of a known request.

## 3. Choosing an Instrumentation Method by Ownership

| Option | Fits When | Primary Responsibility |
| --- | --- | --- |
| SDK packaged in image/code | App team wants to manage version alongside releases | App build/startup, endpoint, and tags |
| Admission injects config only | App already embeds a suitable SDK/client | Endpoint/metadata and verifying SDK load |
| Local SDK Injection | Want direct config on a few pod templates | Labels/annotations and per-workload rollout |
| SSI with Agent-configured targets | Want centralized selection/version in Datadog config | Selectors, SDK policy, and centralized rollout |
| `DatadogInstrumentation` per workload | Environment supports CRD and wants workload-linked resources | Resource ownership, version/schema, and precedence |

No option eliminates the need to check compatibility. SDKs instrument common frameworks, yet do not automatically understand every business transaction or proprietary internal library.

A team may choose different options for different services. What to avoid is multiple sources with unclear precedence controlling the same process: an SDK baked into the image, manual Java agent flags, local annotations, and SSI rules all mutating it without a clear owner.

Before rollout, inventory the test workload: runtime/framework version, existing SDK/tracer, startup command, existing instrumentation variables/flags, and who manages them.

## 4. Compatibility Is an Entry Prerequisite

Cross-check these layers:

```text
Kubernetes and distribution
Agent, Cluster Agent, Operator, or Helm chart
SDK language/runtime/framework
OS, architecture, and libc/container base image
Chosen injection mode
Admission/security policies and volume/image constraints
Existing instrumentation inside the application
```

SSI compatibility varies by environment and language. Consult the current support matrix before picking a workload, especially for minimal base images, different architectures, or newer runtimes. [SSI Compatibility documentation](https://docs.datadoghq.com/tracing/trace_collection/single-step-apm/compatibility/).

This lesson's examples use a compatible Java lab app and a deployment supporting `targets` and `injectionMode`. Newer fields do not exist in every older Agent/chart/Operator release. Pin chosen versions and follow the schema for that exact version.

Do not upgrade an entire cluster just to test an annotation from newer docs. Establish current capabilities first, then choose a matching option or a verified upgrade plan.

Keep the lab application's namespace separate from Datadog's namespace. SSI excludes certain namespaces by design; do not place the app in the Agent's namespace and expect standard injection behavior.

## 5. Enabling Admission Controller in the Right Management Source

With Operator, fragment to merge into the active `DatadogAgent`:

```yaml
spec:
  features:
    admissionController:
      enabled: true
      mutateUnlabelled: false
```

With Helm, matching values fragment:

```yaml
clusterAgent:
  enabled: true
  admissionController:
    enabled: true
    mutateUnlabelled: false
```

Preserve existing credentials, site, cluster, RBAC, and other deployment features. This is not a complete manifest/values file to overwrite managed sources.

`mutateUnlabelled` governs Admission Controller mutation scope. In the corresponding opt-in flow, `admission.datadoghq.com/enabled: "true"` on a pod permits mutation; `false` opts out per supported mechanics. Do not treat this toggle as a replacement for all SSI targeting rules.

Workload selection paths vary by version and precedence. Inspect the live effect on real pods rather than assuming one flag alone guarantees no other workload is affected.

After making changes, check Operator/Helm and Cluster Agent status. API acceptance of a resource does not prove the webhook service has endpoints or the API server can reach it.

## 6. Checking the Admission Path Before Rolling Out the App

Start with read-only diagnostics:

```bash
kubectl config current-context
kubectl -n datadog get deployment,pod,service
kubectl -n datadog get endpointslices
kubectl get mutatingwebhookconfigurations
```

Identify the exact webhook belonging to your deployment rather than acting on a fixed name from another example. Check related configuration:

| Component | What to Know |
| --- | --- |
| Webhook rules/selectors | Which requests/resources/namespaces/objects trigger it? |
| Service and endpoints | Does the webhook have ready backends? |
| TLS/CA | Does the API server trust the webhook certificate? |
| Network | Can the control plane reach the required service/port? |
| Timeout/failure policy | How do webhook errors affect pod creation? |
| Owner | Which Helm/Operator creates and reconciles the config? |

Kubernetes distinguishes policies that ignore webhook call errors from policies that reject requests when the webhook fails. Inspect the real `failurePolicy` and timeout; do not assume it always fails open or always blocks rollouts. [Dynamic Admission Control documentation](https://kubernetes.io/docs/reference/access-authn-authz/extensible-admission-controllers/).

Ignoring webhook errors may allow pods to start without expected instrumentation. Conversely, a failing-closed policy can impact application rollouts. Both behaviors belong in monitoring and runbooks.

Do not delete all cluster webhooks to cure an injection error. Other webhooks may manage security, networking, or independent application features.

## 7. Centralized Option: SSI with Narrow Targets

SSI can select workloads by namespace/pod selectors and specify SDKs by language/version. Do not enable cluster-wide scope in a first test merely because the config is shorter. [SSI on Kubernetes documentation](https://docs.datadoghq.com/tracing/trace_collection/single-step-apm/kubernetes/).

Operator fragment example, for versions supporting these fields:

```yaml
spec:
  features:
    admissionController:
      enabled: true
      mutateUnlabelled: false
    apm:
      enabled: true
      instrumentation:
        enabled: true
        injectionMode: init_container
        targets:
          - name: java-lab-opt-in
            namespaceSelector:
              matchNames:
                - instrumentation-lab
            podSelector:
              matchLabels:
                observability.example.com/apm: enabled
            ddTraceVersions:
              java: default
```

Corresponding Helm fragment under values:

```yaml
datadog:
  apm:
    socketEnabled: true
    instrumentation:
      enabled: true
      injectionMode: init_container
      targets:
        - name: java-lab-opt-in
          namespaceSelector:
            matchNames:
              - instrumentation-lab
          podSelector:
            matchLabels:
              observability.example.com/apm: enabled
          ddTraceVersions:
            java: default

clusterAgent:
  enabled: true
  admissionController:
    enabled: true
    mutateUnlabelled: false
```

Both selectors in the example constrain the target: the pod must belong to the lab namespace and carry the team-chosen opt-in label. `observability.example.com/apm` is an illustrative convention, not a tag created by Datadog.

`default` selects the system's default SDK version, not an immutable pin. When reproducibility matters, replace it with a supported, verified SDK version and record the exact version in the rollout log.

Check existing rules/annotations/remote configuration before applying the fragment. A higher-precedence source can alter what you infer from this single target alone.

## 8. Local SDK Injection for Pod-Template Selection

To manage directly on workloads rather than central targets, Local SDK Injection uses pod-level labels and language annotations. It is an alternative, not something required alongside the SSI target above. [Local SDK Injection documentation](https://docs.datadoghq.com/tracing/guide/local_sdk_injection/).

Fragment for a Java workload:

```yaml
spec:
  template:
    metadata:
      labels:
        admission.datadoghq.com/enabled: "true"
        tags.datadoghq.com/env: lab
        tags.datadoghq.com/service: orders-api-lab
        tags.datadoghq.com/version: "1.0"
      annotations:
        admission.datadoghq.com/java-lib.version: "<JAVA_LIBRARY_IMAGE_TAG>"
```

Replace the placeholder with a suitable SDK image tag before deploying. Do not treat an old tag in an example as a current version recommendation; this annotation and `ddTraceVersions` may represent versions differently depending on mechanism.

Labels/annotations must live in `spec.template.metadata` to reach pods created by a Deployment. Top-level Deployment metadata does not automatically propagate all labels/annotations to the pod template.

Pick one management source for the test workload. When migrating from local annotations to an SSI target, remove conflicting config per plan and create new pods to verify. Do not assume keeping both "just to be safe" shares identical precedence across all versions.

## 9. `DatadogInstrumentation` and Datadog Rules Are Version-Dependent Options

Newer deployments add per-workload management via `DatadogInstrumentation`, or instrumentation rules via Datadog/Remote Configuration where supported. These require matching CRDs, permissions, and Agent/Cluster Agent and Operator/chart versions.

Per current docs, the SSI path via `DatadogInstrumentation` requires Agent/Cluster Agent 7.85+ and CRDs installed by a sufficiently recent Operator/chart. The resource binds to workloads in the same namespace; precedence may differ from Agent targets. Do not assume every cluster with `DatadogAgent` automatically supports this capability.

Practical selection guide:

| Context | Option to Consider |
| --- | --- |
| Want app teams to own per-workload config | Local injection or DDI per environment capabilities |
| Want platform team to manage selectors/versions centrally | Agent-configured targets |
| Want to manage selection from Datadog | Check Remote Configuration, permissions, and feature status |
| Older cluster with only legacy targeting | Follow version-matched docs or plan an upgrade |

If rules already exist, record default behavior, cluster scope, and precedence before making changes. "Target exists in YAML" does not prove that target is the final deciding source.

The lab continues with the narrow Agent-configured target from the previous section to keep one traceable deployment path. Do not add a DDI/rule from another system for the same workload during this exercise.

## 10. The Lab Needs a Compatible App with Known Behavior

Prepare a team-controlled Java lab image with no other active tracer/injection that has:

```text
Runtime/framework supported by the SDK
GET /health for readiness check
GET /demo to emit test requests without real data
HTTP port 8080
Normal application startup command
No Datadog API key needed inside the application container
```

This lesson does not assume a specific private registry exists. Replace `REPLACE_WITH_JAVA_APP_IMAGE` with an image satisfying the contract above and pin your chosen tag/digest. If the app uses a different path/port, adjust probe, Service, and test commands together.

Illustrative manifest for the SSI target path:

```yaml
apiVersion: v1
kind: Namespace
metadata:
  name: instrumentation-lab
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-api-lab
  namespace: instrumentation-lab
spec:
  replicas: 1
  selector:
    matchLabels:
      app: orders-api-lab
  template:
    metadata:
      labels:
        app: orders-api-lab
        observability.example.com/apm: enabled
        tags.datadoghq.com/env: lab
        tags.datadoghq.com/service: orders-api-lab
        tags.datadoghq.com/version: "1.0"
    spec:
      containers:
        - name: app
          image: REPLACE_WITH_JAVA_APP_IMAGE
          ports:
            - containerPort: 8080
          readinessProbe:
            httpGet:
              path: /health
              port: 8080
            initialDelaySeconds: 10
            periodSeconds: 5
---
apiVersion: v1
kind: Service
metadata:
  name: orders-api-lab
  namespace: instrumentation-lab
spec:
  selector:
    app: orders-api-lab
  ports:
    - port: 8080
      targetPort: 8080
```

This is a single-replica lab workload; do not copy these replica/probe settings as production policy. The goal is proving the right pod gets selected and the right requests are observed.

## 11. Running Pods Do Not Reload New Instrumentation Automatically

Admission/injection normally takes effect when new pods are created. Changing a rule or annotation in the source does not immediately swap the loaded SDK in an already running process.

After merging configs and replacing placeholders, validate the manifest and deploy:

```bash
kubectl apply --dry-run=server -f orders-api-lab.yaml
kubectl apply -f orders-api-lab.yaml
kubectl -n instrumentation-lab rollout status deployment/orders-api-lab
kubectl -n instrumentation-lab get pods -o wide
```

Deployment dry-run mainly validates that resource; it does not launch child pods to prove the injector/runtime succeeded. Inspect the actual pod created by the rollout.

If the lab app was already running before injection config took effect, trigger a controlled rollout:

```bash
kubectl -n instrumentation-lab rollout restart deployment/orders-api-lab
kubectl -n instrumentation-lab rollout status deployment/orders-api-lab
```

Use this only on the designated test workload. For multi-replica or stateful services, plan rollouts, readiness, capacity, and disruption budgets properly.

Record pod UID, creation time, app image, and instrumentation version. Two pods of the same Deployment may be created at different times and carry different injection configs during a rollout.

## 12. Inspecting How the Pod Was Mutated

Pick the real pod and inspect the required fields:

```bash
kubectl -n instrumentation-lab get pod <APP_POD> \
  -o jsonpath='{.spec.initContainers[*].name}'

kubectl -n instrumentation-lab describe pod <APP_POD>
```

In the lab's `init_container` mode, check init containers/images, init outcomes, volumes/mounts, and SDK loading config. Exact names vary by version; do not treat one legacy name as the pass/fail criterion.

Cross-check:

| What to Prove | Evidence |
| --- | --- |
| Pod matches target | Namespace and labels on the live pod |
| Mutation occurred | Expected spec additions per chosen mechanism |
| SDK version | Image/runtime version matches config |
| Init succeeded | No stuck pull/copy/setup |
| App still starts | Readiness, startup logs, and responses |
| Endpoint/tags | Effective final config seen by application runtime matches |

Do not dump full environments or Secret contents just to verify a few variables. Read selectively and handle output within environment boundaries.

Variables already defined in the application may follow specific precedence rules. When a service tag or endpoint differs from intent, locate which source set that value before adding another override layer.

## 13. Injected SDK, Trace Agent, and Backend Are Three Stages

An application with a loaded SDK must send data to an active receiver. Kubernetes APM can use a Unix Domain Socket, TCP, or a Service depending on supported configuration; socket path/port/mount must match between app and Agent. [Kubernetes APM Trace Collection documentation](https://docs.datadoghq.com/containers/kubernetes/apm/).

Three stages to verify:

```text
Application process loads SDK
→ SDK sends traces to actual endpoint
→ Agent receives and forwards to right Datadog site
```

With UDS, having the URL variable without the mount/socket fails to connect. With TCP, `localhost` inside an application container usually means that container itself. With a Service, DNS/Service endpoints and network paths must align with design.

Check the Node Agent on the relevant node:

```bash
kubectl -n datadog exec <NODE_AGENT_POD> -c agent -- agent status
```

Inspect the APM/Trace Agent section and submission errors. A Cluster Agent managing admission does not replace the Node Agent/receiver accepting traces in this architecture.

Do not put the API key into every application pod to work around apps failing to reach the Agent. In the standard Agent flow, the Agent holds backend credentials; apps need the SDK and a valid endpoint.

## 14. Generating Requests and Locating Scoped Traces

Open port-forwarding to the lab Service in one terminal:

```bash
kubectl -n instrumentation-lab port-forward service/orders-api-lab 18080:8080
```

From another terminal, send known test requests:

```bash
curl -fsS http://127.0.0.1:18080/demo
```

Record timestamps and responses. Do not test tracing against endpoints that mutate real data; `/demo` in the lab contract must be a clearly scoped test operation.

In Datadog, select the right organization/site, a fresh timeframe, and search:

```text
env:lab
service:orders-api-lab
version:1.0 if version propagated as intended
```

Inspect a specific trace:

| Component | Question |
| --- | --- |
| Service/resource | Does it match the test request and newly rolled-out service? |
| Timestamp | Is it after creation/startup of the mutated pod? |
| SDK/runtime metadata | Does it match the selected version? |
| Kubernetes identity | Does it link to the right workload/pod/cluster? |
| Span tree | Are framework-supported operations present without abnormal duplicates? |
| Error/status | Does it reflect observed responses/exceptions? |

Sampling and ingest latency may apply. Do not claim every single curl call must turn into a retained, searchable trace. If traces are missing, trace each stage; do not raise organization-wide sampling to mask an unloaded SDK or wrong endpoint.

## 15. Comparing Injection Modes Before Choosing

Supported deployments may use init containers or CSI-based injection; `auto` mode picks based on capabilities/versions. They differ in how the injector/library enters the pod, without changing the requirement to prove the SDK works.

| How SDK Enters Pod | What to Evaluate |
| --- | --- |
| Init container | Image pull, startup/copy time, volumes, and init resources |
| CSI driver | Driver installed and active on nodes, environment support, and mounts |
| Auto | Actual selection may shift across version upgrades or cluster changes |
| SDK in image | Image/build size, version coupling, and app-managed startup command |

The lab chose `init_container` for straightforward startup observation. If moving to CSI, satisfy documented driver prerequisites and checks first; do not change one string in values and assume every node supports it.

With `auto` mode, record the actual mode used in rollout notes. An Agent upgrade changing part of the pod spec may reflect a change in selection mechanics rather than a webhook bug.

Do not manually strip generated volumes or init containers to "make the pod cleaner." Change the configuration source and test the full startup/trace path.

## 16. Evaluating Application Impact and Cost

Instrumentation executes inside the application runtime, so measure impact even when no code changes. Compare on a test workload or canary carrying representative traffic.

Aspects to measure:

```text
Pod startup time and time to Ready
Image pull/init time
Application CPU/memory after instrumentation
Latency/errors of test requests or canary workload
Span count/trace volume within selected scope
Quality of service/env/version and resource naming
SDK errors or interactions with other libraries
```

Do not run a before/after comparison while simultaneously changing app version, resource limits, SDK version, and traffic, then blame every difference on injection. Keep a change log so results can be explained.

Automatic instrumentation does not automatically tune sampling, retention, or every SDK feature to your budget. Before expanding, decide what data is needed for troubleshooting, avoid high cardinality, and verify which products are enabled by existing SDK settings.

Even a complete trace may lack key business spans. When custom spans are needed, collaborate with app teams under the active SDK/context conventions instead of adding a second tracer just because an internal operation is missing in the UI.

## 17. Avoiding Multiple Tracers and Conflicting Config Sources

Scenarios to inventory:

| Scenario | Risk to Review |
| --- | --- |
| Image already includes Datadog SDK plus injection | Runtime version/entrypoint may differ from intent |
| JVM has multiple `-javaagent` flags | Instrumentation conflicts, startup, and span semantics |
| OTel auto-instrumentation and Datadog injection in one process | Who creates spans, who exports, and does context collide? |
| Local annotations alongside SSI/DDI/rules | Unclear precedence and management source |
| App-set env/tags differ from platform values | Queries/correlation land in wrong scope |

Do not assume every conflict causes duplicates, or that systems always resolve them automatically. Verify loading mechanics and actual runtime versions.

Pick one authoritative owner for SDK/version per workload. Document intentional overrides in team-managed manifests/values. If a service ends up with two unintended tracer versions, investigate before expanding rollout.

When migrating between OTel and Datadog or changing injection modes, design data paths and propagation explicitly. Adding labels does not substitute for an instrumentation migration plan.

## 18. Rolling Back via the Right Source

Rollback involves at least two parts: the source controlling mutation for new pods and running pods already carrying a loaded SDK.

Example for the lab using an SSI target:

```text
Stop expanding rollout
Restore prior target/SDK version/config in management source
Confirm Cluster Agent picks up updated configuration
Roll out the target lab workload again when runtime instrumentation must change
Verify readiness, app responses, and trace behavior
```

Disabling an instrumentation rule does not unload an SDK from an already running process. Deleting an opt-in label in the wrong place on a Deployment also does not update pod template metadata.

If using local injection, remove/adjust annotations and labels in the template as intended and create new pods to verify. If using DDI/rules, apply changes at the right source respecting precedence; do not leave a high-precedence annotation behind and expect a lower-precedence rule to win.

A `rollout undo` only reverts the Deployment's pod template history; if a central policy still injects new pods, it may not return instrumentation to the old state. That is why both application revisions and platform instrumentation configs must be tracked.

Do not delete a cluster-wide webhook to roll back one service. If the lab touched shared configuration, revert carefully and confirm unrelated workloads remain unaffected.

## 19. Troubleshooting by Symptom

| Symptom | Check First |
| --- | --- |
| Pod not mutated | Scope/labels/namespace, API rules, config version, and webhook reachability |
| Deployment has label yet pod lacks it | Is the label inside `spec.template.metadata`? |
| Endpoint env present yet no SDK | Was only config injection enabled, or library/SSI too? |
| SDK files present yet no traces | Runtime loading, framework support, traffic, and endpoint |
| Pod stuck in init | Image pull, permissions, volumes, and injector logs |
| Pod startup slow after rollout | Image/init/runtime overhead and readiness policy |
| Traces present yet wrong service/env | Pre-existing env, labels, overrides, and precedence |
| Changed target yet old pods unchanged | Pod lifecycle and already-loaded runtime |
| Disabled one rule yet still injected | Higher-priority source, annotations, DDI, or lingering policy |
| Rollout fails on webhook error | Failure policy, service endpoints, TLS, and network |
| Non-lab workload gets injected | Target/default behavior and existing config sources |
| Span tree shows duplicates | Pre-installed tracer, multiple startup hooks, and exporters |

Record component/version, pod UID, creation time, source config, and redacted errors. Inspect live pods rather than taking a screenshot of a values snippet.

A negative test is also valuable: a lab workload without the opt-in label should not be targeted in this example. If it still gets instrumented, investigate other selection sources before expanding rollout. This tests scope, not just whether one service emits traces.

## 20. Exercise Completion Criteria

The exercise is complete when you can prove:

- You chose an instrumentation management method aligned with versions and ownership.
- Webhook operation, scope, and failure behavior are understood.
- New pods of the opt-in workload receive the right config/SDK per chosen method.
- The app remains Ready and serves test requests.
- Fresh traces appear with the right service/env/version and lab workload.
- Workloads outside scope are not instrumented by this target.
- SDK version, startup behavior, and rollback steps are documented.

After finishing, stop port-forwarding and clean up the lab Deployment/Service if no longer needed. Delete the namespace only when certain it is dedicated to testing and holds no other resources to keep. Revert any temporary Datadog config changes through the management source.

What matters most to explain is the chain of evidence: which config selects which workload, how admission mutates the pod, which SDK the runtime loads, and where traces travel. Separating those four links lets you use automatic instrumentation while keeping scope controlled and rollout failures diagnosable.
