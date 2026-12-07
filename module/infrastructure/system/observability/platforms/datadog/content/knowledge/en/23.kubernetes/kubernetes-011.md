# RBAC Permissions, Security Context, and Agent Resource Limits

## 1. Learning Objectives

The Datadog Agent needs sufficient permissions to read its assigned data sources and sufficient resources to handle its observation workload. Insufficient permissions can cause missing metadata, checks, or logs. Insufficient resources can delay checks, cause telemetry rejections, or restart containers. Yet granting every permission and raising every limit is poor troubleshooting.

Three layers must be separated cleanly: permissions to call the Kubernetes API, permissions to execute/read host resources, and CPU/memory/storage budgets. Each layer has its own configuration, failure evidence, and verification method.

After this lesson, you will be able to:

- Read RBAC by principal, resource, verb, and scope.
- Distinguish permissions of the node Agent, Cluster Agent, and Cluster Check Runner.
- Explain Pod/container security contexts, host access, and writable paths.
- Choose requests/limits based on workload and each Agent container's role.
- Recognize CPU throttling, OOM, eviction, rate limiting, and delayed data.
- Make scoped configuration changes, then verify both required data and ungranted excess permissions.

Examples are lab models or fragments for reading config. Permissions, paths, and sizing must match features, Agent/chart/Operator versions, OS, and actual platforms. Do not treat a condensed manifest as a complete RBAC spec for every Datadog deployment.

## 2. Three Independent Layers That All Affect Data

```mermaid
flowchart LR
    A[Required features] --> B[Necessary API operations]
    A --> C[Host runtime file socket sources]
    A --> D[Data processing volume]
    B --> R[RBAC and API identity]
    C --> S[Mounts namespaces security context and policy]
    D --> L[Requests limits and internal throttling]
    R --> V[Verify data and scope]
    S --> V
    L --> V
```

Examples:

| Error | Layer to Check First |
|---|---|
| API returns `Forbidden` listing Pods | Caller's identity/RBAC |
| `Permission denied` opening log file | Mount, UID/GID, and filesystem policy |
| Cannot connect to runtime socket | Path, listener, socket permissions, and endpoint |
| Checks delayed when CPU throttled | Limits, workload, and execution scheduling |
| Container `OOMKilled` | Memory usage/limit and termination reason |
| Data rejected by internal limiter | Internal protection mechanisms and pipeline path |

Do not grant `cluster-admin` to fix a file-read error. Do not set `privileged` to fix a wrong Cluster Agent token. Do not raise memory just because network traffic to intake is blocked.

## 3. Defining Scope by Component

| Component | Needs to Evaluate | Should Not Assume |
|---|---|---|
| Node Agent | Kubelet/runtime/node data, logs, and feature integrations | Needs every cluster-wide API permission |
| Cluster Agent | Metadata, coordination, and enabled cluster-level features | Needs every node Agent host permission |
| Cluster Check Runner | Received configs, integration code, target network/credentials | Needs full host mounts for remote checks |
| Trace/process/system-probe or auxiliary components | Feature-specific sources and capabilities | One shared security context and resource budget suffices |

One Agent Pod can hold multiple containers with different roles. Configuring the right container matters more than seeing "Agent" in the Pod name.

The Cluster Agent can reduce the need for node Agents to interact directly with certain cluster-level APIs under the configured architecture. That does not eliminate every local node access requirement.

Start from supported installation manifests, list enabled features, and review diffs. Do not strip permissions by guesswork before knowing which data will be impacted.

## 4. RBAC Consists of Identity, Rules, and Bindings

Core elements:

- `ServiceAccount` defines workload identity under Kubernetes mechanisms.
- `Role` describes permissions within a single namespace.
- `ClusterRole` describes permission sets usable cluster-wide or bound within a namespace as appropriate.
- `RoleBinding`/`ClusterRoleBinding` attach rules to subjects within the binding's scope.

RBAC evaluates API group, resource/subresource, verb, and scope. Permissions are additive; a narrow binding never revokes a broader permission a principal already receives from another binding. [Using RBAC Authorization](https://kubernetes.io/docs/reference/access-authn-authz/rbac/).

Thus, reviewing a single Role is not enough to prove a ServiceAccount holds least privilege. Inspect all applicable bindings, including via groups or other management sources.

Kubernetes API permissions also do not grant host file access or database connections. Those are separate layers.

## 5. Choosing Verbs by Actual Operations

Metadata discovery typically involves `get`, `list`, or `watch` on resources used by features. However, do not label every observability component "read-only" and overlook functions that write state or coordinate.

For instance, a feature may manage leader-election objects or update custom resource status per supported mechanics. Those permissions must tie to specific resources/verbs rather than wildcard write permissions.

An RBAC contract should include:

```text
Component and ServiceAccount:
Feature:
API group:
Resource/subresource:
Verb:
Namespace or cluster scope:
Reason needed:
Functional evidence:
```

Avoid granting `*` or `cluster-admin` just to make errors disappear. Read access to Secrets warrants separate scrutiny due to sensitive contents; never treat it as equivalent to reading Pod names. Review least-privilege principles in [Kubernetes RBAC Good Practices](https://kubernetes.io/docs/concepts/security/rbac-good-practices/).

## 6. Example Metadata Role in a Single Namespace

This example illustrates reading lab metadata only, not a complete permission set for the Agent:

```yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: metadata-lab-reader
  namespace: lab-observability
rules:
  - apiGroups: [""]
    resources: ["pods", "services"]
    verbs: ["get", "list", "watch"]
  - apiGroups: ["discovery.k8s.io"]
    resources: ["endpointslices"]
    verbs: ["get", "list", "watch"]
```

A Role without a binding grants no permissions to any workload. The subject must reference the exact ServiceAccount and that account's namespace. Both the Role's namespace and the ServiceAccount's namespace must be checked accurately rather than assumed from matching names.

If a component observes resources across multiple namespaces or nodes, a narrow lab Role does not suffice. Pick scope per feature and architecture instead of duplicating or expanding haphazardly.

Do not replace chart/Operator-managed RBAC with this Role in production. Use the example to understand rule review and permission verification for your real deployment.

## 7. Verifying Permissions of the Exact ServiceAccount

Read command for a Pod's identity:

```sh
kubectl -n <AGENT_NS> get pod <POD> \
  -o jsonpath='{.spec.serviceAccountName}'
```

Permission check example, replacing the illustrative name with the real account:

```sh
kubectl auth can-i list pods \
  --all-namespaces \
  --as=system:serviceaccount:observability:dd-cluster-agent-lab
```

The operator running `--as` needs appropriate impersonation permissions. If impersonation itself is denied, that result does not prove the target ServiceAccount lacks `list pods`. If the environment uses group bindings, account for identity/groups in the test.

Test the exact verb/resource/scope from the actual error. A `yes` for listing Pods does not prove watching namespaces, reading kubelet endpoints, or updating CR status is allowed too.

Also test permissions that should not exist in lab scope to spot over-granting. Do not create/edit/delete resources solely to test permissions when an authorization query answers the question.

## 8. ServiceAccount Tokens Are Not Every Credential

Distinguish:

| Credential | Used For |
|---|---|
| ServiceAccount token | Authenticating to the Kubernetes API per config |
| Agent ↔ Cluster Agent token | Internal component communication |
| Datadog API key | Sending telemetry to organization/site per deployment path |
| Integration password/certificate | Connecting to targets like databases or HTTPS endpoints |

Disabling automount of ServiceAccount tokens fits workloads needing no API access, yet should not be applied blindly to components needing a Kubernetes client without an alternative token mechanism.

A Secret referenced for Pod config does not mean the Pod's ServiceAccount needs API permissions to read all Secrets. Identify the injection mechanism and the component actually reading it.

Do not dump tokens, Secrets, or environments while troubleshooting a permission error. Record the reference source, expiration/rotation when relevant, and redacted error messages.

## 9. Pod-Level and Container-Level Security Contexts

Security contexts describe execution settings such as UID/GID, supplementary groups, privilege escalation, capabilities, seccomp, or filesystem permissions via platform-supported fields.

Pod-level and container-level scopes differ. When a valid setting exists at both levels with override semantics, the container value governs that container; not every field exists at both levels. [Configure a Security Context](https://kubernetes.io/docs/tasks/configure-pod-container/security-context/).

| Field or Group | Review Question |
|---|---|
| `runAsUser`, `runAsGroup` | Which identity does the real process run under? |
| `supplementalGroups`, `fsGroup` | Do group/volume behaviors satisfy readable sources? |
| `runAsNonRoot` | Can the image and features actually run under it? |
| `allowPrivilegeEscalation` | Are privilege escalation settings compatible with features? |
| `capabilities` | Which container needs which capability, and why? |
| `readOnlyRootFilesystem` | Which paths still require writes? |
| `seccompProfile` and other policies | Are required syscalls/operations permitted? |

Do not copy a typical web-app security context verbatim onto every Agent container. Components reading host sources or using kernel features need tailored design rather than giving every container one broad exception.

## 10. Host Access Is a Separate Layer from RBAC

The Node Agent may need `hostPath`, runtime sockets, or `proc`/cgroup views depending on features. Those sources are governed by filesystem permissions, namespaces, and host/runtime policies.

Distinguish:

```text
Does the mount exist?
Are source and target paths accurate?
Is the mount read-only or read-write?
Does the process have the right UID/GID?
Is a listener active on the socket?
Is a platform policy blocking the operation?
```

`fsGroup` does not magically fix every `hostPath`/socket permission on every runtime. Verify volume type and enforcement mechanics; do not assume adding a GID makes every host file readable.

A read-only runtime socket mount also does not turn the runtime API protocol into a read-only API. Anyone permitted to connect remains bound by whatever API capabilities that architecture exposes.

If only one log file is missing, do not mount the entire host root or add `privileged` before identifying the actual source and required permissions.

## 11. Read-Only Root Filesystem Needs Writable Paths

The Agent uses runtime state, sockets, and certain config/diagnostic paths. Enabling `readOnlyRootFilesystem` without providing required writable paths can prevent components from starting or creating receivers.

Datadog documents ROFS using paths such as `/etc/datadog-agent`, `/opt/datadog-agent/run`, `/var/run/datadog`, plus additional paths as needed. Use a compatible layout instead of opening full host writes. [Agent with Read-Only Root Filesystem](https://docs.datadoghq.com/containers/guide/readonly-root-filesystem/).

Avoid mounting an empty directory over config paths that masks image contents. Check default checks, initialized files, and retained state.

If using memory-backed temporary volumes, stored data may count toward memory accounting depending on platform. Writable storage also needs bounds and lifecycle; a writable tmp path must not accumulate unbounded data.

## 12. Admission Policy, Privileged, and Managed Platforms

Pod Security Admission or other policies can reject manifests before containers start. A configuration valid under the API schema can still be blocked by platform policy.

Investigate rejections by specific field and reason. Do not disable cluster-wide policies just to get an Agent install accepted. Pick configurations supported for your distribution and enabled features.

Datadog provides guidance across Kubernetes distributions, including managed environments with specific requirements or limits. [Kubernetes Distributions](https://docs.datadoghq.com/containers/kubernetes/distributions/).

`privileged: true` is not a universal fix for collection failures. It will not repair a wrong endpoint, API token, integration package, or network route. If a feature genuinely needs special privileges, document component, reason, scope, and evidence instead of granting them to the entire Pod or all workloads.

Platforms restricting host access may impose different coverage boundaries. Document those limits explicitly instead of faking data with inaccurate metadata.

## 13. Requests and Limits Are Two Decisions

Requests help the scheduler evaluate placement capacity; containers can use more than requests when permitted. Limits enforce ceilings via resource/runtime mechanisms. CPU can be throttled when hitting limits, while exceeding memory limits can trigger OOM kills. [Resource Management for Pods and Containers](https://kubernetes.io/docs/concepts/configuration/manage-resources-containers/).

Therefore:

```text
Requests are not usage ceilings.
Limits are not actual consumption.
Usage below requests does not prove requests are wasted.
Usage near limits must be read alongside bursts and data quality.
```

No single CPU/memory pair fits every Agent. Workloads vary with container count, checks, logs, traces, tag contexts, and enabled features.

CPU limits should follow per-component recommendations and platform policy. A ceiling set too close to the average can delay or drop telemetry bursts; do not replace measurement with a "same small limit for every component" rule.

## 14. Setting Resources on the Right Container

Lab Helm fragment for the core Agent, illustrating placement only:

```yaml
agents:
  containers:
    agent:
      resources:
        requests:
          cpu: 200m
          memory: 256Mi
        limits:
          cpu: "1"
          memory: 768Mi
```

These numbers are not production sizing recommendations. Test against your workload, matching chart schema, and an evidence-backed baseline.

The Operator uses different configuration paths per version, such as overrides under `nodeAgent` and container `agent`. Do not paste Helm keys into the CRD and assume they take effect.

Trace Agent, process agent, system-probe, or data plane components when deployed each carry separate resource settings. Raising core Agent memory does not raise memory for an OOMing container in another role.

Inspect rendered manifests and effective Pod specs. `LimitRange` or platform mutating webhooks may inject defaults differing from the fragment you wrote.

## 15. Budgeting at Node and Cluster Scale

Suppose only the core Agent requests 200m CPU and 256Mi memory across 80 eligible nodes:

```text
CPU requests: 80 × 0.2 = 16 cores
Memory requests: 80 × 256Mi = 20Gi
```

This sums only the assumed component's requests, not real CPU/RAM usage, and excludes sibling containers, Cluster Agent, runners, init/Pod overhead, or Pod-level resource settings if any.

Small nodes experience different overhead ratios than large nodes. In heterogeneous fleets, use policies or per-node-group configs supported by your deployment system.

Oversized requests can leave Agents Pending on nodes needing observation. Undersized requests can cause poor placement and resource contention misaligned with real needs. Both require data alongside coverage goals.

Do not optimize cluster totals while ignoring nodes missing an Agent. Node-local observation needs full coverage across eligible nodes, especially when critical workloads land on them.

## 16. CPU Throttling and Telemetry Latency

The Agent can remain `Running` while CPU-throttled, yet process work more slowly. Cross-check:

- CPU usage against quota/limit and throttling metrics.
- Check duration, delayed checks, or timeout errors.
- Queues/backlogs, log/trace latency, and export errors.
- Inbound data rate and active tag contexts.
- Node contention with co-located workloads.

Do not convert throttled time directly into a percentage of affected user requests. It is a CPU/cgroup measurement; inspect its units and metric type.

If raising CPU limits improves things, still confirm it wasn't merely lower traffic or dropped checks. Evaluate telemetry throughput, completeness, and node resources.

Redundant work can be reduced by fixing duplicate collection, unnecessary intervals, or overly broad dimensions. Cutting data must explicitly note changes to observability coverage rather than simply making CPU graphs look lower.

## 17. Memory, OOM, and Eviction

`OOMKilled`, eviction, and internal out-of-memory errors are not the same event. Inspect termination reasons, node pressure, and container/process-scoped metrics.

A container restart dropping memory back down does not prove the problem is gone. Data can be lost across the restart gap and counters reset.

When memory climbs, ask:

```text
Did traffic/log volume or cardinality increase?
Are queues holding data because backend/network slowed down?
Did checks/contexts grow with rollouts or endpoints?
Which component is actually consuming memory?
Do usage/working set/RSS/heap share the same definition?
Was a new version or feature introduced?
```

Do not assume every memory increase is a leak. Buffers and contexts have lifecycles, and runtimes retain arenas. Still, unstable trends under constant load require investigation rather than endlessly raising limits.

CPU/memory also need headroom for bursts and startup. Inspect peaks over time; avoid sizing solely from quiet-period averages.

## 18. Kubernetes Limits and Internal Limiters

The Agent may enforce internal component protection or rate limiting beyond Kubernetes cgroup limits. Traces or payloads can be rejected before the container touches its limit, depending on config.

Datadog documents Trace Agent resource limits and payload intake behavior separately. Know which mechanism is active instead of only raising Kubernetes limits. [Agent Rate Limits](https://docs.datadoghq.com/tracing/troubleshooting/agent_rate_limits/).

Do not blindly disable internal limiters just because an example lets the orchestrator manage limits. Decide based on architecture, component/version, and overload behavior.

Enabling Agent Data Plane or offloading functions to separate components shifts where CPU/memory is consumed. Old core Agent sizing does not automatically represent the new total. [Agent Data Plane](https://docs.datadoghq.com/agent/configuration/agent-data-plane/).

Check data quality: a container that has not OOMed may still drop payloads; accepted payloads still must be verified at query time.

## 19. Collector Coverage and Health

Monitor the Agent as an operational workload:

| Perspective | Required Evidence |
|---|---|
| Coverage | Expected nodes/workloads have collectors in the right roles |
| Kubernetes lifecycle | Ready, restarts, Pending, terminations, and scheduling events |
| Component health | API connectivity, checks, receivers, and exporters |
| Resources | CPU, memory, ephemeral storage if relevant, limits, and pressure |
| Data freshness | Latency and missing-data signals at backend |
| Data completeness | Known test samples/requests/logs arrive within scope |

An Agent suffering submission failures may be unable to report full health across the broken path. Combine Kubernetes status with receiver-side no-data/freshness checks.

Do not treat missing data as zero by default. A node missing metrics differs from a node at zero usage. Agent Pods vanishing during rollouts must also be distinguished from unintended coverage gaps.

## 20. Scoped Change Workflow

A permission or resource change should start with a clear question:

1. Record the specific component, error, or resource symptom.
2. Check feature/version and chart/Operator management source.
3. Inspect rendered manifests and expected diffs.
4. Test in a lab or suitable canary group per operational process.
5. Confirm required functions work and unneeded permissions remain closed.
6. Monitor data, resources, and lifecycle over a representative window.
7. Expand based on evidence or revert if criteria fail.

Do not change RBAC, UID, mounts, image, and limits together and only write "Agent is running." That obscures what actually fixed the issue and which extra permissions remain.

A chart/Agent upgrade can alter default components, permissions, or resources. Review the newly rendered output rather than diffing only the few values you wrote directly.

## 21. Troubleshooting Scenarios

| Symptom | Layer to Check |
|---|---|
| `Forbidden` reading resources | Actual ServiceAccount, verb/resource/subresource, and bindings |
| `Unauthorized` or token errors | Authentication, token source/rotation, and endpoint |
| `Permission denied` on logs/sockets | Mounts, UID/GID, parent directories, host/runtime policy |
| Pod rejected by admission | Pod security policy/fields and platform rules |
| Agent Pending | Requests, capacity, selectors, taints/tolerations, and policies |
| One container OOMs while siblings stay healthy | Resources and workload of that exact container |
| Low CPU yet telemetry dropped | Internal limiters, network/export, or backlogs |
| Metadata missing while usage arrives | API/Cluster Agent path may differ from usage source |
| No OOM yet delayed data | CPU throttling, check load, queues, and export |
| Checks missing after hardening | Writable paths, capability/volume requirements, and masked configs |
| Raising resources yields no improvement | Bottleneck may be target, credentials, or network path |
| Narrowed Role yet access stays overly broad | Other bindings still granting additive permissions |

An error in one layer never justifies widening another layer with excessive permissions. Gather discriminating evidence before changing configs.

## 22. Practice Exercise and Recording Template

Use a lab cluster, mock data, and an Agent install with a clear management source:

1. List node Agent, Cluster Agent, runner/auxiliary components, and their ServiceAccounts.
2. Pick one small feature and list the API/host access it requires per your install.
3. Use read-only authorization checks to confirm specific permissions; do not run destructive actions to test permissions.
4. Confirm effective mounts/security context and data sources.
5. Record per-container requests/limits against usage and data freshness under light load.
6. If adjusting a lab setting, keep other variables explicit and evaluate outcomes.
7. Test both what should work and permissions that must stay denied.
8. Document exercise limits and revert unused lab edits via the management workflow.

You do not need to trigger OOMs, exhaust nodes, or enable `privileged` to make the exercise meaningful. The goal is understanding evidence and configuration scope.

Recording template:

```text
Cluster/distribution and versions:
Feature and data criteria:
Component/container:
ServiceAccount:
Chart/Operator/config source:

RBAC:
API group/resource/subresource/verb/scope:
Binding sources:
can-i test and tested identity:
Denied excess permissions verified:

Runtime access:
Pod/container security context:
UID/GID/groups:
Required mounts/namespaces/capabilities:
Writable paths and platform policies:

Resources:
Per-container requests/limits:
Representative workload and bursts:
CPU/throttling/memory/restarts:
Queues/drops/freshness:
Node/cluster budget:

Outcome:
Change and evidence:
Coverage after rollout:
Trade-offs/limitations:
Rollback path and owner:
```

## 23. Self-Check Questions

1. How does RBAC differ from filesystem/socket permissions?
2. Does a narrow Role revoke permissions granted by a broad ClusterRoleBinding?
3. Why must you check the actual ServiceAccount instead of assuming from the Agent Deployment name?
4. Does a `can-i --as` command denied for impersonation prove the target account lacks permissions?
5. Do the Datadog API key, ServiceAccount token, and Cluster Agent token serve the same role?
6. Why cannot a standard application security context be copied verbatim onto every Agent container?
7. How does `readOnlyRootFilesystem` coordinate with writable paths?
8. Are CPU/memory requests usage ceilings?
9. Does raising core Agent memory automatically fix OOMs in the Trace Agent container?
10. Why does a container not OOMing fail to prove telemetry isn't being dropped?
11. If CPU drops after a rollout while logs are filtered more aggressively, can you conclude the Agent became more efficient?
12. Which pieces of evidence confirm a change has just enough permissions, sufficient resources, and complete data?

Tie every permission to an operation, every security setting to a required source, and every resource budget to measurable workload demand. When the three layers are verified independently and then connected, the Datadog Agent can observe Kubernetes reliably with clear scope and straightforward troubleshooting.
