# Distinguishing Explicit Configuration from Platform Defaults

When declaring a workload, a manifest usually contains only the fields the author actively chose. Many other fields may be automatically populated or have default behaviors applied by the platform when the workload is created and run. Thus, even a short manifest can produce a workload with numerous operational decisions that the author did not see directly.

**Explicit configuration** consists of values stated directly by the designer or deployer in the manifest or in a deployment tool's configuration layer. **Platform defaults** are values or behaviors automatically applied by a component when the configuration omits the corresponding choice. Together, both combine to form the effective configuration of the workload.

In the **DEVOPS_ORCHESTRATION_FUNDAMENTALS** module, learners need to understand how the cluster maintains desired state across scheduling, discovery, storage, and workload lifecycles. Distinguishing explicit configuration from defaults explains why the same manifest can behave differently across clusters, Kubernetes versions, namespaces, or deployment environments. This is also the basis for controlling rollouts, self-healing, autoscaling, authorization, and incident diagnosis.

## 1. Explicit Configuration and Default Values

### Explicit Configuration

A value is explicitly declared when the author specifies it directly in the configuration. For example:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: web
spec:
  replicas: 3
  selector:
    matchLabels:
      app: web
  template:
    metadata:
      labels:
        app: web
    spec:
      containers:
        - name: web
          image: registry.example.com/web:2.4.1
          imagePullPolicy: IfNotPresent
          resources:
            requests:
              cpu: 250m
              memory: 256Mi
            limits:
              cpu: "1"
              memory: 512Mi
~~~

This manifest clearly states the replica count, image, image pull policy, and container resource budget. Readers can see critical choices right in the file and review them alongside code changes.

### Default Values

Defaults are applied when the corresponding field is omitted or left in a state the API treats as unspecified. For example, a Pod without `restartPolicy` usually receives the default `Always`. A Service without `type` usually receives `ClusterIP`.

Defaults reduce repetitive configuration and establish standard behavior for common cases. However, if deployers do not know which defaults are applied, a manifest can hide decisions impacting resources, security, traffic, or application lifecycles.

### Effective Configuration Is the Result of Multiple Layers

Not all defaults originate in the same place. A workload typically passes through several layers:

1. **Packaging and deployment tools:** a Helm chart can declare defaults in `values.yaml`; templates render manifests using those values. A pipeline or internal tool may also inject values before submitting manifests.
2. **Kubernetes API server:** the API server validates objects and applies schema/API defaulting for fields with defaults.
3. **Admission:** admission plugins or mutating webhooks can add or modify fields before the object is persisted. For instance, a LimitRange in a namespace can populate default container requests/limits.
4. **Controllers and control plane:** controllers can create child objects or execute behaviors per default rules of the workload type. The scheduler uses `schedulerName` and placement rules to choose nodes.
5. **Nodes and execution environment:** kubelet, the container runtime, CNI, CSI, or networking/storage components can apply their own behaviors when executing the workload.

Therefore, clearly ask "whose default is this?". A default in a Helm chart is not the same as a Kubernetes API default. Values stored by the API server also do not necessarily describe the full runtime or node-plugin behavior.

## 2. Common Defaulting Layers in Kubernetes

### API and Workload Object Defaults

Several common fields have defaults defined by the Kubernetes API. The table below lists frequent examples; exact behavior should be verified against your running cluster version.

| Object or Field | When Omitted | Operational Meaning |
|---|---|---|
| Deployment.spec.replicas | Defaults to 1 replica | The workload may run only one Pod even if the author thought the platform auto-scales replicas |
| Deployment.spec.strategy | RollingUpdate; maxSurge and maxUnavailable default to 25% | Replaces Pods via rolling updates with default surge/unavailability caps |
| Deployment.spec.revisionHistoryLimit | Defaults to 10 revisions | Limits how many old revisions are retained to support rollback |
| Deployment.spec.progressDeadlineSeconds | Defaults to 600 seconds | Duration to monitor rollout progress before reporting `ProgressDeadlineExceeded` |
| Pod.spec.restartPolicy | Always | Kubelet continues restarting containers according to policy when processes exit |
| Pod.spec.dnsPolicy | ClusterFirst in standard setups | Pod uses cluster DNS configuration unless another option or special network mode is set |
| Pod.spec.schedulerName | default-scheduler | Pod is processed by the default scheduler unless another scheduler is specified |
| Pod.spec.terminationGracePeriodSeconds | 30 seconds | Processes get a default grace period to terminate before forced kill |
| Service.spec.type | ClusterIP | Service is exposed internally within the cluster via ClusterIP |
| Service.spec.sessionAffinity | None | Does not enforce client-IP session affinity at the Service level |
| ServicePort.protocol | TCP | Service port uses TCP if no other protocol is specified |
| ServicePort.targetPort | Uses the same value as `port` if omitted | Service forwards to the matching port on endpoints |
| ContainerPort.protocol | TCP | Container port protocol is assumed to be TCP |

Some fields are generated or computed during processing. For instance, `ClusterIP` can be auto-allocated when creating a ClusterIP Service; this is a cluster-assigned value, not an address manifest authors should guess beforehand.

Read these defaults alongside the workload type. A standard Pod defaults `restartPolicy` to `Always`, whereas Job and CronJob only allow `Never` or `OnFailure` in their Pod templates; when declaring batch tasks, set an appropriate `restartPolicy` explicitly.

### Defaults Dependent on Other Values

Some defaults are not independent constants, but are determined from other provided configuration. Image pull policy is a key example:

- If an image has no tag or uses the `latest` tag, `imagePullPolicy` defaults to `Always`.
- If an image has a tag other than `latest` and `imagePullPolicy` is omitted, it defaults to `IfNotPresent`.
- `imagePullPolicy` is set when the object is created. If only the image tag is changed later, Kubernetes does not automatically recalculate this policy.

For example, a Pod initially created with image `web:1.0` may be stored with `imagePullPolicy: IfNotPresent`. When the manifest updates the image to `web:latest` while leaving `imagePullPolicy` blank, the existing object may keep `IfNotPresent`. Therefore, when changing tagging conventions, check both the image and the effective `imagePullPolicy`.

### Defaults from Namespace or Admission Policies

Kubernetes allows administrators to set namespace-level defaults. LimitRange can fill default requests or limits for containers if the manifest omits them. ResourceQuota can restrict total usage or resource requirements for the namespace.

This means two namespaces can process the exact same Pod manifest yet produce different effective configurations due to different admission policies. Mutating webhooks can also inject labels, annotations, sidecars, security contexts, or other configuration fields.

Do not assume a value populated by a LimitRange or webhook is a cluster-wide default. Check the policies active in that namespace and the relevant webhook configurations.

### Defaults in Charts, Templates, and Deployment Tools

A Helm chart might set `replicaCount` to 1, an image tag to a specific version, or `service.type` to `ClusterIP` in `values.yaml`. These are chart defaults. Users can override them with environment-specific values files or deployment flags.

Kustomize can apply environment-specific patches and overlays. A CI/CD system may also render templates or substitute variables before sending manifests to the API server. These values appear in the rendered YAML, yet are not necessarily Kubernetes defaults.

When reviewing changes, distinguish three artifacts:

- Source configuration maintained by the development team.
- Manifest after chart/template/overlay rendering.
- Object accepted and stored by the API server after defaulting and admission.

Reading only `values.yaml` does not guarantee an operator knows every field present in the final manifest.

## 3. Example: A Short Manifest with Hidden Behavior

Consider the following manifest:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: catalog
spec:
  selector:
    matchLabels:
      app: catalog
  template:
    metadata:
      labels:
        app: catalog
    spec:
      containers:
        - name: catalog
          image: example/catalog:1.2
~~~

The author declared only the Deployment name, selector, label, and image. When the API server processes it, several default fields may be applied, such as Deployment replicas, rollout strategy, and Pod defaults. Yet the manifest does not specify:

- How many replicas are desired.
- What CPU and memory requests/limits are needed.
- Which readiness probe the application needs before receiving traffic.
- How long graceful shutdown should take.
- Whether the Pod needs access to the Kubernetes API.
- How a Service exposes it.
- Which node group the workload is allowed to run on.

Some have API defaults; others lack defaults tailored to application needs. A manifest being accepted does not prove operational decisions have been properly designed.

For example, if requests are omitted and there is no LimitRange or corresponding limit for the API to derive requests from, the scheduler has no deployer-specified CPU/memory budget to schedule against. When a container has limits but lacks requests, Kubernetes may default requests to equal limits under defaulting rules. If a readiness probe is omitted, Kubernetes does not automatically infer business logic to decide when the application is ready for requests. If both resource limits and corresponding default policies are omitted, the container may consume resources constrained only by actual node conditions and other node/namespace policies.

## 4. Why Distinguish Between the Two Types of Configuration?

### Reproducibility and Cross-Environment Consistency

The same manifest deployed to cluster A and cluster B can yield different results if:

- Kubernetes or API versions differ.
- Helm charts have different versions or default values.
- Namespaces have different LimitRanges or ResourceQuotas.
- Mutating webhooks differ.
- CNI, CSI, ingress controllers, or runtimes are configured differently.
- Cluster security policies differ.

Declaring critical decisions explicitly reduces reliance on unintended differences. Still, you cannot make everything identical through manifests alone: tool versions, policies, and cluster configuration must also be managed.

### Review and Change Control

When a change is declared explicitly, reviewers can see intent directly in the diff. If behavior relies on defaults, a diff may look tiny even when operational behavior changes due to upgrading Kubernetes or a chart.

For instance, upgrading a chart version may change default resource requests or probes. If the operations team only bumps the chart version without inspecting the rendered manifest, the workload may receive different settings even though no field changed directly in the team's own values file.

### Resources and Scheduling

CPU/memory requests influence scheduling decisions and how resource usage is accounted. Limits affect resource capping while containers run. If these values are omitted, workloads may be scheduled and consume resources in ways the author did not anticipate.

LimitRange can supply defaults, but it is a namespace policy. Moving a workload to another namespace can alter the outcome. For critical workloads, explicitly set requests/limits based on load and SLOs, and verify corresponding quotas.

### Security and Access Permissions

Some defaults directly affect permissions and attack surface. For example, Pods are usually assigned the default ServiceAccount if `serviceAccountName` is omitted. Whether a token is auto-mounted also depends on ServiceAccount, Pod, and cluster settings.

If a workload does not need to call the Kubernetes API, deployment teams should consider disabling `automountServiceAccountToken` on the Pod or appropriate ServiceAccount. If API access is required, assign a dedicated ServiceAccount with least-privilege RBAC. Do not rely on the default ServiceAccount name as an intentional authorization mechanism.

### Lifecycle, Rollouts, and Resilience

Default `restartPolicy`, Deployment strategy, or Pod termination grace period affect how a workload responds to failures and updates. Default values may fit generic applications, yet fail applications with long shutdown times, transaction processing, or strict rollout requirements.

Explicitly configure fields that impact availability, rollback capability, and acceptable downtime.

## 5. When Should Configuration Be Explicit?

There is no need to repeat every default in every manifest. Overly verbose configs make reviews harder and accidentally lock workloads into behaviors the platform may later improve. Explicitly declare decisions critical to correctness, security, performance, and reproducibility.

| Decision Group | Consider Declaring Explicitly | Reason |
|---|---|---|
| Image | Registry, immutable tag or digest; appropriate `imagePullPolicy` | Avoids mutable tag dependencies and unintended pull rules |
| Replicas and rollout | `replicas` or autoscaling mechanism; `strategy`, `maxSurge`, `maxUnavailable` when control is needed | Clarifies serving capacity and allowable disruption |
| Resources | CPU/memory requests and limits tailored to application behavior | Gives scheduler and enforcement layers accurate data |
| Readiness and startup | Probes with appropriate thresholds, periods, and timeouts | Determines when workload is eligible for traffic |
| Shutdown | `terminationGracePeriodSeconds` and application SIGTERM handling | Allows in-flight work to finish |
| Security | `serviceAccountName`, `automountServiceAccountToken`, `securityContext`, and required permissions | Prevents overly broad permissions or unclear defaults |
| Storage | StorageClass, access mode, and capacity requests where appropriate | Clarifies storage tier and data lifecycle |
| Scheduling | `nodeSelector`, affinity, tolerations, or topology spread when required | Ensures workload runs on suitable nodes |
| Discovery | Service type, port, targetPort, and selector | Clarifies how the workload is exposed and connected |

Conversely, you can keep certain defaults when they are stable, align with organizational standards, and do not impact key application decisions. For example, if TCP is the desired protocol for every Service port in the system, repeating `protocol: TCP` may add little value for reviewers. What matters is that the team knows it is an intentional choice.

## 6. How to Inspect Effective Configuration

To know what values a workload actually receives, inspect layer by layer rather than reading only the source manifest.

### Read Rendered Manifests

With Helm, render the chart with the environment's values file to see the final YAML before sending it to the cluster:

~~~bash
helm template catalog ./chart -f values-prod.yaml
~~~

Compare outputs across environments or chart versions to detect changes introduced by templates and chart defaults.

For plain manifests, review files after overlays or pipeline generation. If a pipeline performs variable substitution, inspect the final YAML artifact it prepares to apply.

### Ask the API Server to Apply Defaulting via Server-Side Dry Run

You can use server-side dry run to have the API server validate, default, and run admission according to each component's dry-run support:

~~~bash
kubectl apply --dry-run=server -f workload.yaml -o yaml
~~~

The output shows the object after API server processing without persisting changes. Mutating webhooks are only invoked during dry-run if the webhook permits dry-run operations with an appropriate `sideEffects` configuration. If a webhook does not support it, the command may return an error or skip full admission flow.

Server-side dry run does not simulate controllers, the scheduler, kubelet, container runtime, CNI, or CSI executing the workload. It shows results at the API/admission layer at inspection time.

### Read Stored Objects from the Cluster

After applying for real, read the object back from the API:

~~~bash
kubectl get deployment catalog -o yaml
kubectl get pod <pod-name> -o yaml
kubectl get service catalog -o yaml
~~~

This gives a helpful view of stored fields and current status. Distinguish `spec` from `status`, API-defaulted fields from controller- or cluster-allocated fields, and stored values from runtime behavior.

### Check API Documentation and Namespace Policies

~~~bash
kubectl explain deployment.spec
kubectl explain pod.spec.containers.resources
kubectl get limitrange
kubectl describe limitrange
kubectl get resourcequota
~~~

`kubectl explain` looks up API schemas and field descriptions published by the cluster. LimitRange and ResourceQuota show part of the namespace's resource policies. To understand all admission mutations, inspect webhooks and policies installed by administrators.

### Use Diff to Review Before Applying

~~~bash
kubectl diff -f workload.yaml
~~~

Diff compares the source configuration with the current object as supported by `kubectl`. It does not replace rendering charts or checking admission. When unexplained differences appear, compare the rendered manifest, server-side dry-run output, and stored object.

## 7. A Repeatable Workflow

When preparing a workload declaration, you can follow this workflow:

1. **Define operational intent.** Specify how many replicas the workload needs, traffic type, resources, storage, permissions, and recovery requirements.
2. **Choose fields to pin.** Explicitly declare decisions impacting security, availability, scheduling, and reproducibility.
3. **Document accepted defaults.** When keeping defaults, identify whether they come from the API, chart, admission, or execution environment; record important assumptions in docs or reviews.
4. **Render configuration.** Render charts/templates/overlays using the target environment's exact values.
5. **Run server-side dry run.** Check whether defaulting and admission add or alter any fields.
6. **Review diff and policies.** Check resource requests/limits, RBAC, ServiceAccount, storage, rollout, and quotas.
7. **Deploy and observe.** Inspect stored objects, conditions, events, Pods, endpoints, and metrics to verify actual behavior.
8. **Re-verify after upgrades.** When upgrading Kubernetes, charts, or admission policies, re-render and compare because defaults can change across versions.

This workflow creates a clear path from initial intent to final configuration and cluster behavior.

## 8. Real-World Scenario: Same Manifest, Two Different Outcomes

A development team has a Deployment manifest that omits `replicas`, `resources`, and `imagePullPolicy`. The team deploys the manifest into two namespaces:

- Namespace `dev` has no LimitRange and uses chart version A.
- Namespace `prod` has a LimitRange that fills default requests/limits and uses chart version B.

In `dev`, the Deployment may receive the API's default replicas, while containers receive no requests/limits from manifests or policies. In `prod`, the chart may render a different replica count and admission may populate container resources. Both workloads come from the same source file yet have different effective configurations.

When the `prod` workload fails to schedule, the cause may involve requests filled by LimitRange combined with ResourceQuota or node capacity. When the `dev` workload consumes more resources than expected, the cause may be missing requests/limits. If the team only inspects the source manifest, they may miss this divergence.

Investigation steps:

1. Render charts A and B with actual values to compare manifests.
2. Run server-side dry run in the right namespace if permissions and policies allow.
3. Read stored Deployments and Pods to confirm `replicas`, `imagePullPolicy`, and `resources`.
4. Inspect LimitRanges, ResourceQuotas, and admission policies.
5. Check Events, node capacity, and scheduling status.
6. Standardize which values belong in source config to avoid unintended divergence.

The solution is not necessarily declaring every field in the manifest. The team should decide clearly which fields are shared standards, which are allowed to vary by environment, and who is responsible for maintaining those defaults.

## 9. Common Misconceptions

**"A field absent from the manifest means it has no value."** The field may be populated by API server defaulting, admission, charts, or runtime components. Check which layer produced the value.

**"Values seen in `values.yaml` are what Kubernetes will run."** Helm templates or pipelines can transform values before sending them to the API. Admission can further modify objects.

**"`kubectl get -o yaml` shows who set each value."** That command shows the API object stored at read time, but generally does not tell you whether a value came from the manifest, API defaulting, a webhook, or a controller. To trace origin, compare against rendered manifests and dry-run output.

**"Explicitly declaring every default is always better."** Repeating all defaults makes manifests verbose, increases maintenance cost, and locks configs into current version behavior. Prioritize critical decisions and document accepted defaults clearly.

**"Defaults are identical across every cluster."** Kubernetes versions, charts, admission policies, namespaces, and plugins can vary. Do not extrapolate from one cluster to another without verifying configuration.

**"API defaulting fully describes runtime behavior."** The API object is only part of the system. The scheduler, kubelet, runtime, CNI, and CSI still make decisions in subsequent steps.

## 10. Self-Check

1. A Deployment omits `replicas`. What value can the API apply, and why does a production deployment team still need to define a replica strategy?
2. A Helm chart sets `service.type` to `ClusterIP` in `values.yaml`. Which component's default is this? How do you inspect the actual rendered manifest?
3. A namespace has a LimitRange while the manifest omits CPU requests. Why might the workload receive different requests than the same manifest in another namespace?
4. A Pod is created with image `web:1.0` and omits `imagePullPolicy`. Later the image is changed to `web:latest`. Why do you need to re-check the stored `imagePullPolicy`?
5. What changes can server-side dry run detect? Which parts of workload execution does it fail to simulate?
6. Pick three fields in one of your Deployments that should be explicitly declared because they impact availability, security, or scheduling. Explain why, and identify which defaults can still be kept.

Once learners can distinguish explicit configuration from default values, they can review manifests deliberately, predict effective configuration, spot cross-environment differences, and trace workload behavior across the API server, admission, controllers, and nodes. This is an essential skill for declaring Kubernetes workloads that are stable, secure, and operable.
