# Checking Application Compatibility and Extension Dependencies

When choosing a container orchestration platform, the key question is not merely whether the platform can run Kubernetes. You must determine whether applications can operate reliably on the target cluster version, consume required platform services, and identify which extension components they depend on. An application may deploy successfully yet still malfunction if it lacks a storage controller, network plugin, extended API, or authentication mechanism it expects.

This lesson belongs to the **Platform Selection** chapter of the **DEVOPS_ORCHESTRATION_FUNDAMENTALS** module. The module helps learners grasp container orchestration principles—desired state, scheduling, discovery, storage, and workload lifecycles on a cluster—and practice rollouts, self-healing, autoscaling, access control, and troubleshooting based on common Kubernetes concepts. Within platform selection, compatibility checking verifies whether those technical assumptions hold true in the target environment.

## 1. What Does Application Compatibility Mean?

An application is compatible with a platform when all of its components can be deployed, connected, secured, scaled, monitored, and upgraded on that platform under defined conditions. A Pod reaching `Running` status only proves the container started; it does not prove the application can accept traffic, access data, satisfy security policies, or recover from failures.

Check compatibility across multiple layers:

| Check layer | Question to answer | Example issues |
|---|---|---|
| OS and architecture | Does the image run on the node's OS and CPU architecture? | Image only provides `linux/amd64`, while nodes use ARM64 or Windows. |
| Runtime and resources | Do the runtime, system libraries, and resource limits meet requirements? | Image depends on native libraries missing from the base image; application needs more memory than quotas allow. |
| Kubernetes API | Are manifests and controllers compatible with the target Kubernetes version? | Manifests use removed APIs or unsupported fields. |
| Networking and service discovery | Can the application communicate inside and outside the cluster as needed? | CNI, DNS, NetworkPolicy, or Ingress/Gateway fail to support required connection flows. |
| Storage and data | Do volumes have the right access modes, performance, and data lifecycle? | Application needs a shared volume, while the StorageClass only provisions single-node volumes. |
| Security | Do cluster policies allow the workload to run properly? | Container requires root or privileged mode, which admission policies reject. |
| Extension components | Are the APIs, controllers, and plugins required by the app installed and supported? | Missing CRDs, CSI driver, External Secrets Operator, or metrics adapter. |
| Operations | Can the app be deployed, observed, upgraded, and recovered per organizational workflows? | Lacking metric collection or safe CRD upgrade procedures. |

Compatibility is therefore a property of both the application system and its runtime environment, not just a container image. Evaluation scope must cover workloads, supporting services, configuration, data, network flows, and operational integrations.

## 2. Inventorying Application Requirements

Before comparing platforms, translate application requirements into verifiable conditions. Deployment docs, Dockerfiles, Helm charts, manifests, source code, and operational experience are sources for building this inventory. For each requirement, specify whether it is mandatory or optional, how to verify it, and the impact if unmet.

### 2.1. Image, OS, and Node Requirements

Check whether images include manifests for the node CPU architectures. Multi-architecture images often ship multiple variants, yet do not infer support from tag names; inspect actual image manifests and test launching on target node types. Determine whether the app supports Linux only or also needs Windows nodes, and whether it depends on kernel features, native libraries, hardware devices, or specialized acceleration.

Constraints such as `nodeSelector`, node affinity, tolerations, and GPU requests can leave Pods unschedulable if the cluster lacks matching nodes. An application running fine on an `amd64` dev machine can still fail on `arm64` nodes if the image or native libraries lack support for that architecture.

### 2.2. Kubernetes Version and API Requirements

Record the minimum and maximum Kubernetes versions tested by the application vendor, along with APIs used in manifests. Kubernetes APIs follow a lifecycle: an API may be marked deprecated before being removed in a later release. Once an API is removed, old manifests may be rejected by the API server even though the container itself did not change.

Do not inspect only Deployment files. Helm charts, custom resources, admission webhooks, operators, and bundled controllers can also depend on specific API versions. Cross-check each component's compatibility matrix against the target cluster version, especially when managed platforms automatically upgrade the control plane.

### 2.3. Networking and Service Requirements

Diagram the communication paths the application requires: users to application, service-to-service, Pod to external systems, and external systems back into the cluster. Document protocols, ports, DNS, IP addressing requirements, bidirectional connectivity, timeouts, and encryption policies.

Verify whether the CNI meets Pod addressing, routing, NetworkPolicy, and performance needs. If the app exposes HTTP/HTTPS endpoints, check whether the platform supplies an Ingress controller, Gateway API controller, or another mechanism. `Ingress` or `Gateway` resources merely declare configuration; a matching controller must exist to implement that configuration.

### 2.4. Storage and Data Requirements

Determine which data is ephemeral and which must survive Pod replacement. For each volume, record capacity, read/write throughput, latency, access mode, topology, expansion capability, and snapshot or backup needs. Check the platform's StorageClasses, CSI drivers, and reclaim policies.

Do not treat volume access modes as interchangeable. For instance, `ReadWriteOnce` typically allows read-write mounting by a single node at a time; it does not mean multiple Pods across multiple nodes can write concurrently. If the application needs a shared filesystem, verify that the driver and storage service genuinely support that model.

### 2.5. Security and Operational Requirements

Document UID/GID, Linux capabilities, filesystem write permissions, `privileged` needs, host network, host path, seccomp, secrets, certificates, and workload identity. Compare these against the platform's Pod Security, admission policies, RBAC, and secret management mechanisms.

Also specify requirements for readiness/liveness/startup probes, graceful shutdown, logs, metrics, traces, autoscaling, and alerting. An application may run without full observability, yet during incidents, operations teams will struggle to find root causes and assess impact.

## 3. Identifying Extension Dependencies

Kubernetes provides core APIs and mechanisms, while many practical platform capabilities come from controllers, drivers, plugins, or integrated services. These components are commonly called add-ons or extensions. They may be pre-installed by the platform provider, managed by the operations team, or installed by application teams themselves.

What must be identified is which **capability** the application depends on, which component delivers it, who operates it, and which versions are compatible. Do not list only an add-on name while overlooking the underlying APIs, controllers, and services.

### 3.1. Common Extension Categories

| Category | Capability provided | Signs an application depends on it |
|---|---|---|
| CNI plugin | Pod networking, routing, NetworkPolicy, and sometimes network observability | App requires network policies, routable Pod IPs, or specialized network features. |
| CSI driver | Volume provisioning, attaching, detaching, and management | Workloads declare PVCs or require snapshots, volume expansion, filesystem or block volumes. |
| Ingress/Gateway controller | Receiving and routing traffic into the cluster | App declares Ingress, Gateway, or HTTPRoute to expose endpoints. |
| DNS and service discovery | Resolving service names and domains | App calls services via internal DNS or needs dynamic endpoint updates. |
| Metrics server/metrics adapter | Supplying resource metrics or custom metrics for autoscaling | HPA uses CPU, memory, or metrics from queues or monitoring systems. |
| Operators and CRDs | Extending the Kubernetes API and automating a system's lifecycle | Manifests create custom resources such as database clusters, message brokers, or secret stores. |
| Admission controller/policy engine | Validating or mutating resource creation requests | Workloads rely on specific labels, security settings, or admission rules. |
| Secret/certificate controller | Syncing secrets, issuing and renewing certificates | App references externally synced secrets or automated certificates. |
| Service mesh | Managing service-to-service traffic, mTLS, and telemetry | App relies on sidecars, ambient proxies, policies, or mesh resources. |
| Observability agent/operator | Collecting logs, metrics, traces, and configuring alerts | App expects platform dashboards, custom metrics, or telemetry conventions. |

A Kubernetes resource can exist without its underlying capability working. For instance, the API server may accept an `Ingress` object, yet if no Ingress controller watches that object, no router is configured to serve the application. Similarly, a PVC can remain `Pending` if the required StorageClass or CSI provisioner is unavailable.

### 3.2. Classifying Dependency Criticality

Classify each dependency into three tiers:

- **Mandatory:** the application cannot start or deliver core functionality without the component. Example: a CSI driver for required data volumes, or CRDs and an operator managing a required database.
- **Conditional:** required only under specific configurations, environments, or scales. Example: a service mesh is mandatory only when mTLS between services is enabled; a GPU plugin is needed only for model-serving workloads.
- **Optional:** without the component, the application still runs, though an auxiliary capability is lost. Example: specialized dashboards or advanced tracing.

For each dependency, note fallback alternatives. An application expecting a specific Ingress controller may move to another Gateway controller if features, annotations, TLS, and routing behaviors match. Substitutions must be tested; two components implementing the same API do not necessarily support identical features.

## 4. Checking Extension Lifecycles and Compatibility

Extensions have their own release, upgrade, and support lifecycles. When choosing a platform, verify at least the following:

1. **Version compatibility:** does the extension version support the target Kubernetes version? Are there constraints on kernel version, node OS, runtime, or cloud services?
2. **Support scope:** is the component managed by the platform provider or self-installed by users? When incidents happen, which party triages and resolves them?
3. **APIs and CRDs:** does the extension install CRDs, which API version do custom resources use, and is there a conversion webhook? Do CRDs and controllers require a specific upgrade order?
4. **Availability:** do controllers run multiple replicas with leader election, disruption budgets, and recovery mechanisms? Could an admission webhook block resource creation if the webhook service becomes unavailable?
5. **Upgrades and rollbacks:** can it upgrade independently of the cluster? Are there one-way data or API migrations? How long are older versions supported?
6. **Resources and permissions:** what RBAC permissions, host access, kernel modules, node-wide daemons, or special resources does the extension need? Do those permissions comply with security policy?
7. **Operational integration:** are logs, metrics, alerts, backups, and troubleshooting guides available? Can configuration and versions be controlled through the organization's deployment pipeline?

CRDs require special attention. A CRD extends the cluster API schema, while the controller/operator watches custom resources and executes corresponding actions. Installing only a CRD without its controller usually delivers none of the intended behavior. Conversely, upgrading a controller without upgrading required CRDs can prevent custom resources from being read or reconciled properly. Deleting a CRD can also delete all custom resources of that kind; understand data impact before removing an extension.

Admission webhooks represent another operational dependency. The API server can call webhooks to validate or mutate resources before saving them. If a webhook is unreachable, API requests may be rejected or stall depending on the configured failure policy. An extension intercepting every Pod creation can therefore have blast radius far beyond a single application.

## 5. Building a Compatibility Matrix

Once applications and extensions are inventoried, map them against each candidate platform. Use explicit statuses to avoid turning assumptions into conclusions:

- **Pass:** supported in documentation and tested on the target configuration.
- **Conditional Pass:** achievable with specific additional configuration, extensions, or identified application changes.
- **Fail:** technical conflict or requirement cannot be met within platform boundaries.
- **Unverified:** lacking evidence, documentation, or test results. This status must not be treated as a pass.

Example matrix for a web application with an API, worker, and database:

| Requirement | Platform A | Platform B | Evidence to collect |
|---|---|---|---|
| Image supports `linux/amd64` and `linux/arm64` | Pass | Conditional Pass | Image manifests and execution tests on real nodes. |
| Kubernetes APIs used by app remain supported | Pass | Unverified | Cluster-version API matrix and manifest check results. |
| Ingress with TLS and host/path routing | Pass | Conditional Pass | Provided controller, TLS config, and access tests. |
| PVCs support snapshots and expansion | Pass | Fail | StorageClass, CSI driver, snapshot controller, and restore test. |
| HPA using CPU and queue metrics | Pass | Unverified | Metrics server, adapter, and scaling results in testing. |
| Policies allow non-root, read-only root filesystem | Pass | Pass | Admission policy and test Pod with real security context. |
| Database management operator supported | Pass | Conditional Pass | Operator version, CRDs, support matrix, and upgrade process. |

The matrix must record the exact versions and configurations evaluated. "Platform A supports CSI" is too vague; specify which driver, which version, which volume types, which deployment zones, and whether snapshot/restore is supported. Similarly, "has autoscaling" is insufficient if the application relies on custom metrics while the platform only provides CPU and memory metrics.

## 6. Verification Process on the Target Environment

### Step 1: Lock Down the Platform Configuration Under Evaluation

Record Kubernetes version, node types, OS, CPU architecture, deployment zones, CNI, CSI, Ingress/Gateway, identity mechanisms, policies, and provider-managed add-ons. For managed Kubernetes platforms, check release calendars, upgrade windows, and the provider's supported extension list.

### Step 2: Inspect Manifests and Charts

Render Helm charts to inspect actual generated resources; check API versions, configuration fields, images, security contexts, affinities, tolerations, volumes, and service accounts. The following commands aid inspection:

```bash
# Client and control-plane versions
kubectl version

# Node OS and architectures
kubectl get nodes -L kubernetes.io/os,kubernetes.io/arch

# Available API resources and CRDs
kubectl api-resources
kubectl get crd

# Available StorageClasses
kubectl get storageclass

# Render and validate Helm chart
helm lint ./chart
helm template sample ./chart --values values-target.yaml
```

Inspection commands only reflect the currently accessed cluster and active configuration. They do not replace the provider's version support documentation, nor do they prove the full application flow works.

### Step 3: Validate Against the API Server

Once manifests are ready, ask the API server to validate schemas and admission via server-side dry run:

```bash
kubectl apply --dry-run=server -f rendered-manifests/
```

A successful result shows the current API server accepts those resources during that check. It does not prove controllers reconcile successfully, volumes can mount, DNS works, or the application handles traffic. Custom resources can also only be validated when the corresponding CRD is present with a matching schema.

### Step 4: Verify Each Extension

For each dependency, check release notes and runtime status. For example: confirm the Ingress/Gateway controller is ready; create a test PVC to verify provisioning and mounting; create a test custom resource to verify operator reconciliation; confirm metrics actually appear before configuring HPA to consume them.

Do not rely solely on an extension Pod being `Running`. Verify the function the extension delivers. A CSI controller may be running yet fail to provision volumes due to missing permissions in the storage backend; a metrics adapter may be running yet fail to query source metrics.

### Step 5: Run Integration Tests

Deploy a small slice of the application in a production-like environment. Verify external-to-service flows, service-to-service calls, data access, secret rotation, TLS, probes, autoscaling, and graceful shutdown. Also test failure scenarios such as deleted Pods, drained nodes, re-attached volumes, and temporarily restarted controllers.

### Step 6: Practice Upgrades

Evaluate Kubernetes and extension upgrade scenarios in the sequence required by the provider. Check deprecated APIs, CRDs, conversion webhooks, charts, images, and custom resources. Test restoring data from backups, check rollback capabilities, and note irreversible changes.

### Step 7: Finalize Decisions and Operational Conditions

Link each result to reviewable evidence: support docs, tested configs, logs, command outputs, or test records. For "Conditional Pass" and "Unverified" items, assign an owner, required action, and completion deadline before moving the system into production.

## 7. Example: Evaluating a Web Application with Multiple Integrations

Suppose an application comprises an API, a worker, and PostgreSQL. The API accepts HTTPS from users; the worker pulls jobs from a queue; both access secrets stored outside the cluster. PostgreSQL needs persistent volumes, periodic snapshots, and recoverability. The system uses HPA to scale workers by queue length.

The dependency inventory can be structured as follows:

| Dependency | Criticality | Verification method | Fallback when unmet |
|---|---|---|---|
| Ingress or Gateway controller | Mandatory | Test TLS, host/path routing, and external health checks. | Use another controller after retesting annotations and routing behavior. |
| CSI driver and StorageClass | Mandatory | Create PVC, mount into Pod, read/write data, test expansion and snapshot/restore. | Choose another driver or storage service; re-evaluate performance and consistency. |
| Secret controller | Mandatory if using external secrets | Test syncing, access permissions, updates, and behavior during transient secret-source outages. | Integrate a platform-supported secret mechanism and update app config if needed. |
| Metrics adapter | Mandatory for queue-based autoscaling | Verify metrics appear via API and HPA actually scales replicas up/down. | Use another compatible adapter or adjust scaling design. |
| PostgreSQL management operator | Conditional | Verify CRDs, operator version, backups, restores, failover, and upgrades. | Self-manage database via other workflows or use an external managed database service. |
| Observability agent | Optional for startup, mandatory for operations | Verify logs, metrics, traces, and alerts reach the right systems. | Use another organization-supported observability pipeline. |

In this example, the platform is deemed production-ready only once mandatory dependencies are verified and operational conditions are accepted. If queue metrics do not work yet, the API can still serve users, but workers will not autoscale with load as designed. If snapshots can be created yet have never been restore-tested, data recoverability remains unproven.

## 8. Common Mistakes

**Checking only whether Pods reach `Running`.** This status does not fully reflect serving readiness, data connectivity, security policies, or behavior under load. Test along business flows and failure conditions.

**Assuming Kubernetes APIs behave identically across distributions.** Core APIs may look similar, yet versions, default settings, permissions, and supported add-ons can differ. Evaluate the exact distribution and configuration.

**Treating a CRD as the entire extension.** A CRD only defines an API; the controller/operator implements the desired behavior. Verify both, plus any webhooks and supporting services.

**Using add-on names instead of compatibility evidence.** Two platforms both offering "Ingress," "CSI," or "autoscaling" can still differ in features, versions, limits, and support ownership. Document exact tested implementations and capabilities.

**Ignoring upgrade lifecycles.** An extension working fine today can become a bottleneck during cluster upgrades. Check synchronized upgrade plans, removed APIs, CRD conversions, and recoverability before choosing a platform.

**Equating "unknown" with "pass."** Missing documentation or lack of a test environment is an open risk. Keep the status as "Unverified," assign an owner, and set clear completion criteria.

## 9. Pre-Selection Checklist

- [ ] Recorded target Kubernetes version and provider support/upgrade timelines.
- [ ] Verified workload images, OS, CPU architecture, and hardware requirements.
- [ ] Reviewed Kubernetes APIs, Helm charts, manifests, and custom resources.
- [ ] Inventoried required CNI, CSI, Ingress/Gateway, DNS, metrics, secrets, policies, operators, and observability.
- [ ] Each extension has a compatible version, operational owner, and clear support guidance.
- [ ] Checked extension CRDs, controllers, webhooks, RBAC, and upgrade order.
- [ ] Verified networking, storage, snapshot/restore, security, and autoscaling via real tests.
- [ ] Tested behavior when Pods, nodes, or controllers fail.
- [ ] Practiced upgrades and defined recovery paths if changes fail.
- [ ] All unverified or conditional-pass items have an owner and due date.

## 10. Conclusion

Application compatibility checking turns deployment requirements into concrete evidence for comparing platforms. Evaluate Kubernetes version, images and nodes, APIs, networking, storage, security, observability, and application extensions together. For each extension, identify its capability, version, related CRDs/controllers, support ownership, and upgrade path.

A trustworthy platform choice is one where mandatory dependencies are verified on the target configuration, remaining conditions are transparently documented, and the operations team can sustain them across the entire cluster lifecycle. This forms the foundation for deploying workloads, self-healing, scaling, and upgrading in a controlled manner.
