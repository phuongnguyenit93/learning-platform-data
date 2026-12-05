# Reading Manifests and Inspecting Resources with kubectl

## Lesson Objectives

A Kubernetes manifest is a declaration of a resource's desired state. The `kubectl` command is the tool used to send requests to the API Server, inspect recorded state, read events, and collect evidence when a Spring application runs into issues. Reading both manifests and actual state accurately helps distinguish "declared" from "running."

This lesson belongs to the **Kubernetes Foundations** chapter of the **SPRING_CLOUD_KUBERNETES** module. The module covers integrating Spring applications with Kubernetes via `DiscoveryClient`, `ConfigMap`, `Secret`, Spring Cloud LoadBalancer, and Configuration Watcher; while practicing RBAC, configuration updates, Pod health monitoring, and selecting only the Spring Cloud Kubernetes features truly needed for deployment.

After this lesson, you will be able to:

- Read the primary fields of a Kubernetes manifest.
- Trace relationships among `Deployment`, `ReplicaSet`, `Pod`, and `Service`.
- Use `kubectl` to inspect status, describe resources, and read logs and events.
- Verify labels, selectors, endpoints, probes, and Pod configuration.
- Avoid confusing context, namespace, or declared state with observed state.
- Gather an ordered set of evidence when a Spring application fails to receive traffic or read configuration.

## 1. Manifests and Actual State

A manifest typically has four primary top-level fields:

    apiVersion
    kind
    metadata
    spec

Kubernetes stores additional observed state in the object's `status` field. You can picture it as:

    manifest
      → desired state in spec
      → executed by controllers and kubelet
      → status, conditions, events, and logs

For example, a Deployment having `spec.replicas` equal to three means three replicas are desired. It does not prove three `Ready` Pods already exist. To know the outcome, inspect the `status` of the `Deployment`, `ReplicaSet`, and `Pod`s.

| Section | Meaning | Example question |
| --- | --- | --- |
| `apiVersion` | API group and schema version | Which API does this resource belong to? |
| `kind` | Resource type | Is this a `Deployment`, `Service`, or `ConfigMap`? |
| `metadata` | Name, namespace, labels, annotations | What is the object named and which namespace is it in? |
| `spec` | Desired state | Which image, how many replicas, which selector? |
| `status` | Controller-observed state | How many replicas are updated and ready? |

A manifest is input to the API Server, whereas `kubectl get`, `describe`, `logs`, and `events` provide different views of the result. Do not draw conclusions about the whole system from a single command.

## 2. kubectl Working Context

### 2.1. Context, Cluster, User, and Namespace

`kubectl` uses kubeconfig to pick a context. A context typically links a cluster, a user, and optionally a default namespace. A syntactically valid command run against the wrong context can return valid data from a different cluster.

Before inspecting resources, verify:

- current context;
- connected cluster;
- user or credentials in use;
- default namespace;
- the workload's namespace;
- permissions of the identity running `kubectl`.

Common check commands:

    kubectl config current-context
    kubectl config get-contexts
    kubectl config view --minify

Never paste a kubeconfig containing credentials into logs or share the raw file. When working in production, follow your organization's access procedures and confirm context before any mutating command.

### 2.2. Specify Namespace Explicitly When Needed

Without a namespace flag, `kubectl` may use the context's default namespace. Resources in other namespaces will not appear in output, making them look "nonexistent."

Examples:

    kubectl get pods -n team-a
    kubectl get deployment order-service -n team-a
    kubectl get service inventory -n team-a

To avoid repetition, a context's namespace can be set through a controlled workflow. Even so, when writing runbooks or diagnostic commands, include `-n` explicitly so readers see the scope clearly.

## 3. Reading a Manifest in Order

### 3.1. Identify `kind` and `apiVersion`

`apiVersion` determines the schema and API group. `kind` determines which controller or API resource processes the object. The same field name does not imply identical behavior across every `kind`.

Example:

    apiVersion: apps/v1
    kind: Deployment

`Deployment` belongs to the `apps` group and is used by controllers to maintain ReplicaSets. A `Service` has a different API version and spec:

    apiVersion: v1
    kind: Service

When reading a multi-document file, triple-dash separators indicate multiple objects. Read every object and the relationships between them, not just the first document.

### 3.2. Read `metadata`

Important fields:

- `name`: object name within the namespace;
- `namespace`: naming scope of the object;
- `labels`: key-value pairs for categorizing and selecting resources;
- `annotations`: metadata for tools or controllers, not normal selectors;
- `ownerReferences`: ownership links established by controllers.

Labels can be used by Service selectors, Deployment selectors, or observability tools. A typo in a label can leave a Service with no backends even while Pods remain `Running`.

### 3.3. Read `spec` and Find Connecting Links

When reading `spec`, look for:

1. `selector`;
2. Pod template;
3. container `image`;
4. `ports`;
5. `env`, `envFrom`, and `volumeMounts`;
6. `resources`;
7. startup, readiness, and liveness probes;
8. `serviceAccountName`;
9. `strategy`;
10. policies or affinity rules affecting scheduling.

A manifest can be valid YAML yet contain broken relationships. For example, a Deployment selector that does not match labels in its Pod template will be rejected by API validation or produce unexpected behavior depending on resource kind. A Service selector not matching Pod labels usually leaves endpoints empty.

## 4. Deployment, ReplicaSet, and Pod

### 4.1. Controller Relationships

Typical hierarchy:

    Deployment
        ↓ owns
    ReplicaSet
        ↓ owns
    Pod
        ↓ runs
    Spring Boot container

`Deployment` describes rollouts and desired replica counts. `ReplicaSet` maintains the matching number of Pods. `Pod` is the object assigned to a node by the scheduler and turned into containers by the kubelet.

Inspection commands:

    kubectl get deployment order-service -n team-a
    kubectl get replicaset -n team-a
    kubectl get pods -l app=order-service -n team-a
    kubectl get pods -o wide -l app=order-service -n team-a

The `-o wide` flag adds node, IP, and placement details. A Pod IP is only valid for that Pod's lifetime; do not use it as a durable configuration address for clients.

### 4.2. Reading READY, STATUS, and RESTARTS Columns

`kubectl get pods` output has columns that are easy to misinterpret:

| Column | General meaning | Limitation |
| --- | --- | --- |
| `READY` | Ready containers out of total containers | Does not explain why a container is unready |
| `STATUS` | Condensed display status | Must check container state and events for cause |
| `RESTARTS` | Number of container restarts | Does not say whether caused by OOM, probes, or process exit |
| `AGE` | Object age | Not how long the application has been `Ready` |

A `1/1 Running` Pod may be serving, yet you still must check `Ready` conditions, Service endpoints, and logs. `0/1 Running` usually means the container is running while failing readiness or health checks.

### 4.3. Reading Rollouts

Deployment status fields help compare:

- desired replicas;
- updated replicas;
- available replicas;
- ready replicas;
- `Progressing` and `Available` conditions.

Commands:

    kubectl rollout status deployment/order-service -n team-a
    kubectl rollout history deployment/order-service -n team-a

A progressing rollout does not mean all traffic is reaching the new version. Check `Ready` Pods and Service backends.

## 5. Service and Endpoints

### 5.1. Reading a Service Manifest

A Service typically contains:

    apiVersion: v1
    kind: Service
    metadata:
      name: inventory
      namespace: team-a
    spec:
      selector:
        app: inventory
      ports:
        - name: http
          port: 80
          targetPort: http

Meaning:

- `port` is the port exposed by the Service;
- `targetPort` is the port forwarded to the Pod;
- `selector` identifies backend Pods;
- port `name` supports consistent references across configurations.

If the container listens on `8080` while `targetPort` points to `8081`, DNS can still resolve and the Service still exists, yet requests may be refused or time out.

### 5.2. Inspecting Endpoints

Inspection commands:

    kubectl get service inventory -n team-a
    kubectl describe service inventory -n team-a
    kubectl get endpoints inventory -n team-a
    kubectl get endpointslice -l kubernetes.io/service-name=inventory -n team-a

Empty endpoints can result from:

- selector not matching labels;
- Pods not `Ready`;
- Pods in another namespace;
- wrong Service `port` or `targetPort`;
- `EndpointSlice` not yet updated;
- workload failing to create Pods.

Therefore, when a service receives no requests, check selectors and endpoints before concluding DNS is broken.

### 5.3. Checking DNS and Call Paths

A client in the same namespace can typically call the short Service name:

    http://inventory

When calling across namespaces, use the namespace-qualified name or full DNS name per cluster configuration. DNS names do not replace checking endpoints. DNS can return a Service address even when the Service has zero `Ready` backends.

## 6. ConfigMap and Secret in Manifests

### 6.1. ConfigMap

`ConfigMap` stores non-sensitive configuration data. It can enter containers via environment variables or volumes:

    apiVersion: v1
    kind: ConfigMap
    metadata:
      name: order-service-config
      namespace: team-a
    data:
      application.yaml: |
        orders:
          max-items: 20

When reading the manifest, check:

- `ConfigMap` name and namespace;
- whether referenced keys exist;
- whether the application reads keys as properties or files;
- whether the Deployment mounts the right path or defines the right env var name;
- whether `ConfigMap` changes require a rollout or refresh.

A `ConfigMap` existing does not prove the application uses it. Trace from the resource to the Pod spec and then to Spring properties.

### 6.2. Secret

`Secret` is for data requiring access control, such as tokens or passwords. Never print full Secret payloads in terminals, logs, or diagnostic documents.

Safe inspection should focus on:

- whether the `Secret` exists in the namespace;
- whether expected keys are declared;
- whether the Pod spec references the exact `Secret` name;
- whether the `ServiceAccount` has required permissions;
- whether the application reports properties loaded without exposing values.

Metadata inspection commands:

    kubectl get secret order-service-secret -n team-a
    kubectl describe secret order-service-secret -n team-a

Handle `describe` output carefully because metadata details can still hint at credential structure. Do not use flags that dump decoded payloads into shared chats or logs.

### 6.3. When Configuration Changes

Reading manifests must go alongside understanding update mechanics:

| Delivery into Pod | What to observe |
| --- | --- |
| Environment variable | Whether new Pods or a rollout picked up the values |
| Volume file | Whether the file inside the container updated and the app re-read it |
| Spring Cloud Kubernetes config client | API permissions, sources, refresh, and whether beans applied updates |
| Configuration Watcher | Which resources are watched and which replicas receive notifications |

Do not conclude "the ConfigMap was edited, so the application changed." Verify source, load time, and effective values via a safe indicator.

## 7. ServiceAccount and RBAC

### 7.1. Reading Pod Identity

In the Pod template:

    spec:
      serviceAccountName: order-service

If this field is omitted, the Pod can use the namespace's default `ServiceAccount` per cluster policy. That can cause failures when reading Services, ConfigMaps, Secrets, or Endpoints.

Inspect with:

    kubectl get pod order-service-abcde -n team-a -o yaml
    kubectl get serviceaccount order-service -n team-a
    kubectl describe serviceaccount order-service -n team-a

When inspecting Pod YAML, focus on `serviceAccountName` and do not share tokens or sensitive data if referenced.

### 7.2. Reading Role and RoleBinding

A `Role` describes resources and verbs in a namespace. A `RoleBinding` assigns a `Role` to subjects:

    apiVersion: rbac.authorization.k8s.io/v1
    kind: Role
    metadata:
      name: order-config-reader
      namespace: team-a
    rules:
      - apiGroups: [""]
        resources: ["configmaps"]
        verbs: ["get"]

When reading, verify four points:

1. `apiGroups`;
2. `resources`;
3. `verbs`;
4. namespace and subject.

Discovery or watchers may need `get`, `list`, or `watch` on other resources. Do not extrapolate that `get` on ConfigMaps suffices for every Spring Cloud Kubernetes feature.

### 7.3. Checking Permissions with `auth can-i`

If permission-checking commands are permitted:

    kubectl auth can-i get configmaps \
      --as=system:serviceaccount:team-a:order-service \
      -n team-a

You can test each required resource and verb. A `yes` result proves the identity holds that specific permission, not that the entire integration works.

Do not use `cluster-admin` to bypass `Forbidden` errors. Record the resource, verb, namespace, and `ServiceAccount` failing, then adjust the minimal rule.

## 8. `kubectl get`: Listing Resources and Status

### 8.1. Basic `get`

Basic commands:

    kubectl get pods -n team-a
    kubectl get deployments -n team-a
    kubectl get services -n team-a
    kubectl get configmaps -n team-a

Add `-o wide` when node or IP details are needed:

    kubectl get pods -o wide -n team-a

Use a label selector to narrow scope:

    kubectl get pods -l app=order-service -n team-a

Use `-o yaml` or `-o json` to view the full object:

    kubectl get deployment order-service -o yaml -n team-a

YAML output includes both `spec` and `status`. When comparing against a source manifest, separate declared fields from server- or controller-added fields.

### 8.2. `custom-columns` and `jsonpath`

When you want a quick view of specific fields:

    kubectl get pods -n team-a \
      -o custom-columns=NAME:.metadata.name,READY:.status.containerStatuses[*].ready,NODE:.spec.nodeName

Example extracting Pod names:

    kubectl get pods -n team-a -o jsonpath='{.items[*].metadata.name}'

`jsonpath` expressions can be hard to read with nested arrays or missing fields. Use them for repeatable reports after checking output in a readable format. Do not rely on a complex `jsonpath` command as sole evidence if teammates cannot easily verify which field it extracts.

### 8.3. `watch`

You can watch changes live:

    kubectl get pods -w -n team-a

This helps observe Pods transitioning from `Pending` to `Running` and `Ready`. When investigating root causes, stop watching and switch to `describe` and `logs` for details. A changing status line does not show underlying events or internal logs.

## 9. `kubectl describe`: Reading Conditions and Events

`describe` is a consolidated operator view:

    kubectl describe pod order-service-abcde -n team-a
    kubectl describe deployment order-service -n team-a
    kubectl describe service inventory -n team-a

For a Pod, pay attention to:

- Node;
- Labels;
- Service Account;
- Containers;
- Image;
- Ports;
- Environment;
- Mounts;
- Requests and limits;
- Liveness, readiness, startup;
- Conditions;
- State and Last State;
- Exit Code;
- Events.

Events commonly show steps such as `FailedScheduling`, `Pulling`, `Pulled`, `Created`, `Started`, `Unhealthy`, `BackOff`, or mount errors. Events have a limited retention window and can be garbage-collected, so collect them early during an incident.

`describe` can show more infrastructure context than application logs, yet it does not replace logs. It tells you what Kubernetes observed about the Pod; logs tell you what the process wrote.

## 10. `kubectl logs`: Reading the Process Inside the Container

### 10.1. Basic Logs

    kubectl logs pod/order-service-abcde -n team-a

For a Deployment:

    kubectl logs deployment/order-service -n team-a

If a Pod has multiple containers, specify the container:

    kubectl logs pod/order-service-abcde -c app -n team-a

Follow new logs:

    kubectl logs pod/order-service-abcde -c app -f -n team-a

Limit logs by time or line count to keep output manageable:

    kubectl logs pod/order-service-abcde -c app --since=10m -n team-a
    kubectl logs pod/order-service-abcde -c app --tail=200 -n team-a

### 10.2. Previous Container Logs

If the container restarted:

    kubectl logs pod/order-service-abcde -c app --previous -n team-a

Current logs may only show a new process starting up. Previous logs often contain the stack trace or startup error that caused the prior run to terminate.

### 10.3. Reading Logs Safely

Logs can contain request data, headers, or sensitive properties. When sharing evidence:

- redact tokens, passwords, and Secrets;
- bound the time window;
- preserve timestamps, error types, and correlation IDs;
- note the Pod name, container, and namespace;
- avoid sending entire logs when a few lines prove the error.

For Spring applications, look for these signal groups:

- property binding errors;
- failures connecting to `ConfigMap` or `Secret`;
- `401` or `403` errors against the API Server;
- discovery errors showing zero instances;
- downstream timeouts;
- startup or health indicator failures;
- `OutOfMemoryError` or abnormal shutdowns.

## 11. `kubectl get events`: Reading Short-Term History

Command:

    kubectl get events -n team-a --sort-by=.lastTimestamp

Filter with field selectors if needed, noting that supported syntax and fields depend on the resource API. When output is noisy, prioritize events attached to the relevant Pod, ReplicaSet, Deployment, or node.

Events answer questions such as:

- why the scheduler could not place a Pod;
- where an image pull failed;
- what failed during a volume mount;
- when probes failed;
- how controllers created or deleted Pods.

Events are not a long-term audit system. For significant incidents, archive timestamps, resource names, namespaces, and event excerpts per organizational procedures.

## 12. Inspecting Probes and Conditions

### 12.1. Conditions

A Pod can have conditions such as `PodScheduled`, `Initialized`, `ContainersReady`, and `Ready`. Each condition has `status`, `reason`, `message`, and timestamps.

Observe:

- whether the Pod has been scheduled;
- whether init containers finished;
- whether all required containers are `Ready`;
- whether `Ready` failed due to a probe or another condition;
- whether state transitions coincide with a rollout or config change.

### 12.2. Failing Probes

When seeing `Unhealthy` in events:

1. Identify which probe failed.
2. Check path, port, scheme, and HTTP headers if any.
3. Verify the application actually listens on that port.
4. Read logs from the same time window.
5. Check whether startup, readiness, and liveness probes start at the right times.
6. Inspect dependencies included by health indicators.

An HTTP probe can get `404` due to a wrong context path, `401` because the endpoint is secured, or timeout because the application has not finished starting. Each cause requires a different fix.

### 12.3. Do Not Fix Probes by Making Them Meaningless

Overly permissive or always-passing probes defeat controller safety checks. Overly strict probes or probes tied to too many external systems destabilize rollouts and traffic. Aim for the smallest signal that accurately measures the decision at hand.

## 13. Comparing Manifests Against Running Resources

### 13.1. `get -o yaml` Is Not the Original Manifest

Output from:

    kubectl get deployment order-service -n team-a -o yaml

typically contains server-side metadata, `status`, `uid`, `resourceVersion`, and controller-added fields. Do not copy this output verbatim as a new deployment manifest without understanding each field.

When comparing, focus on:

- `image`;
- `replicas`;
- `selector`;
- `labels`;
- `env` and `envFrom`;
- `volume`s;
- `resources`;
- probes;
- `serviceAccount`;
- `strategy`.

### 13.2. `diff` Before `apply`

If you have permissions and a valid local manifest file, preview expected changes:

    kubectl diff -f deployment.yaml -n team-a

`diff` helps catch unintended changes to image, port, selector, probes, or config sources. Confirm context and namespace before reading the diff.

### 13.3. `apply` and Post-Change Observation

After a manifest is applied through an authorized process:

    kubectl apply -f deployment.yaml -n team-a
    kubectl rollout status deployment/order-service -n team-a
    kubectl get pods -l app=order-service -n team-a

Post-apply observation must check both desired state and observed state. "Apply configured" only means the API Server accepted the request; it does not mean new Pods are `Ready` or requests succeed.

In this lesson, apply commands are purely educational examples. In production, follow your system's review, approval, and change-management processes.

## 14. Layered Diagnostic Workflow

When clients cannot call `order-service` or Spring cannot read configuration, work from the outside in:

### Layer 1: Context and Namespace

    kubectl config current-context
    kubectl get namespace team-a

Confirm commands target the right cluster and objects live in the right namespace.

### Layer 2: Deployment and Replicas

    kubectl get deployment order-service -n team-a
    kubectl get replicaset -n team-a
    kubectl get pods -l app=order-service -n team-a

Determine desired, ready, updated, and available replicas.

### Layer 3: Pod and Container

    kubectl describe pod order-service-abcde -n team-a
    kubectl logs pod/order-service-abcde -c app -n team-a

Read state, probes, events, exit codes, and application logs.

### Layer 4: Service and Endpoints

    kubectl get service order-service -n team-a
    kubectl get endpointslice -l kubernetes.io/service-name=order-service -n team-a

Check selectors, ports, and `Ready` backends.

### Layer 5: Configuration and Permissions

    kubectl get configmap order-service-config -n team-a
    kubectl get serviceaccount order-service -n team-a
    kubectl auth can-i get configmaps --as=system:serviceaccount:team-a:order-service -n team-a

Do not print Secret values; only verify objects, keys, references, and required permissions.

### Layer 6: Safe Request Check

Once the layers above look sound, run a side-effect-free smoke test or use test data. Record timestamp, logical URL, response status, Pod version, and correlation ID to correlate with logs.

## 15. Example: Reading a Manifest Set

Suppose there are three objects:

    apiVersion: apps/v1
    kind: Deployment
    metadata:
      name: order-service
      namespace: team-a
    spec:
      replicas: 2
      selector:
        matchLabels:
          app: order-service
      template:
        metadata:
          labels:
            app: order-service
        spec:
          serviceAccountName: order-service
          containers:
            - name: app
              image: registry.example/order-service:1.4.0
              ports:
                - name: http
                  containerPort: 8080

    ---

    apiVersion: v1
    kind: Service
    metadata:
      name: order-service
      namespace: team-a
    spec:
      selector:
        app: order-service
      ports:
        - name: http
          port: 80
          targetPort: http

    ---

    apiVersion: v1
    kind: ConfigMap
    metadata:
      name: order-service-config
      namespace: team-a
    data:
      application.yaml: |
        orders:
          max-items: 20

How to read this:

1. The Deployment desires two Pods.
2. The Pod template carries label `app=order-service`.
3. The Service selector matches that label, so it can select those Pods.
4. Service port `80` forwards to the container port named `http`.
5. `serviceAccountName` is specified for RBAC verification.
6. The `ConfigMap` exists, yet you cannot conclude Pods mount it or Spring reads it, because the template shows neither a volume nor an API config source.

The accurate conclusion here is "the manifest defines potential relationships among resources," not "the application is definitely receiving traffic and using the ConfigMap."

## 16. Observing Spring Cloud Kubernetes with kubectl

Spring Cloud Kubernetes features leave signals across multiple resources:

| Feature | Resources or signals to inspect |
| --- | --- |
| `DiscoveryClient` | Pod logs, Service/Endpoint read permissions, effective instance list |
| `ConfigMap` integration | `ConfigMap`, Pod spec, property-loading logs, API permissions |
| `Secret` integration | `Secret` metadata, RBAC, safe loading status logs |
| Spring Cloud LoadBalancer | Instance selection logs, timeouts, and downstream errors |
| Configuration Watcher | watcher Pod, events, notification logs, refresh outcomes |
| Health and probes | Pod conditions, events, Actuator endpoints, and restart count |

`kubectl` cannot directly prove which property value every JVM bean currently holds. It provides Kubernetes context and logs. To confirm effective values, the application needs metrics, a version identifier, or a safely designed diagnostic endpoint.

## 17. Inspection Commands Recommended for Runbooks

A minimal runbook for a Spring workload can include:

    kubectl config current-context
    kubectl get deployment order-service -n team-a
    kubectl rollout status deployment/order-service -n team-a
    kubectl get pods -l app=order-service -o wide -n team-a
    kubectl describe pod <pod-name> -n team-a
    kubectl logs pod/<pod-name> -c app --since=10m -n team-a
    kubectl get service order-service -n team-a
    kubectl get endpointslice -l kubernetes.io/service-name=order-service -n team-a
    kubectl get events -n team-a --sort-by=.lastTimestamp

In real documentation, replace placeholders with concrete names and mark which commands are read-only versus which can mutate resources. Do not put delete or restart commands into basic verification steps without an approval step.

## 18. Operations Requiring Extra Caution

### Deleting a Pod

Deleting a Pod can trigger a controller to create a replacement. While useful in certain tests, this still mutates state. Do not use deletion as a default diagnostic step.

### Rollout Restart

A rollout restart creates new Pods and can spike load, drop caches, or cause disruption if the workload lacks sufficient replicas. Use it only after understanding the cause and having authorization.

### Exec into a Container

`kubectl exec` helps inspect the filesystem, DNS, or processes inside a container:

    kubectl exec -it pod/order-service-abcde -c app -n team-a -- sh

`exec` is interactive, can expose data, and can mutate state if the wrong command runs. Prefer read-only commands, avoid entering Secrets into shell history, and record the reason for access.

### Port-Forward

Port-forward helps inspect endpoints within a diagnostic scope:

    kubectl port-forward pod/order-service-abcde 18080:8080 -n team-a

Port-forward does not simulate the full path through Services, `NetworkPolicy`, or load balancers. Use it to check the process and endpoint directly, without concluding in-cluster clients will observe the same result.

## 19. Common Misconceptions

**"kubectl apply succeeded means the application is running."** Apply only confirms the API Server accepted the object. Check rollout, Pods, readiness, endpoints, and requests.

**"A Pod is not listed because it does not exist."** You might be looking at the wrong context or namespace. Confirm scope first.

**"A Running Pod automatically gives the Service an endpoint."** The Service needs a matching selector, and the Pod usually must be `Ready` to serve as a backend.

**"get -o yaml gives a clean manifest to re-apply."** Output includes `status`, `uid`, `resourceVersion`, and server-side metadata. Clean and understand every field before reusing it.

**"describe shows no errors means the application has no errors."** `describe` reflects resources and events; business errors or JVM exceptions may appear only in logs and metrics.

**"Having a ConfigMap means Spring already read the configuration."** Verify the wiring from the `ConfigMap` to the Pod and the application's configuration sources.

**"Inspecting a Secret for debugging means decoding its payload."** Usually you only need to check existence, keys, references, and permissions. Never include sensitive values in evidence.

**"Port-forward proves the Service works."** Port-forward bypasses Service selectors and real network paths. It only tests one Pod directly.

## 20. Self-Check Questions

**Question 1: Why check context before running kubectl get pods?**

Because context determines which cluster and credentials `kubectl` uses. Running valid syntax against the wrong cluster or namespace can return valid output unrelated to the workload under investigation.

**Question 2: A Deployment has replicas set to two, yet only one Pod is Ready. What should you inspect?**

Inspect Deployment status, `ReplicaSet`, the other Pod, `describe`, events, logs, resource scheduling, and readiness. `spec` is only the desired count; `status` reveals actual replica progress.

**Question 3: A Service exists, yet its endpoints are empty. What are common causes?**

Selector mismatch with Pod labels, Pods not `Ready`, wrong namespace, or the workload failing to create Pods. Inspect both the Service and Pods instead of testing DNS alone.

**Question 4: When do you use kubectl logs --previous?**

When a container has restarted and you need logs from the previous run—typically to find the stack trace, exit reason, or startup error that terminated the process.

**Question 5: How do kubectl describe and kubectl logs complement each other?**

`describe` reports resources, conditions, events, probes, and container states as observed by Kubernetes. `logs` reports what the application process wrote. Both should be correlated by timestamp.

**Question 6: How do you check whether an application has permission to read a ConfigMap without exposing Secrets?**

Run `auth can-i` impersonating the right `ServiceAccount` for the required resource and verb, and inspect `ConfigMap` references and metadata. There is no need to print Secret values.

## Conclusion

Reading manifests means reading desired state and resource relationships. Inspecting with `kubectl` means reading observed state via `status`, conditions, events, logs, and endpoints. Both perspectives must be combined to tell whether a Spring application has truly started, become `Ready`, received traffic, and loaded the right configuration.

A safe workflow starts with context and namespace, moves through `Deployment`, `ReplicaSet`, `Pod`, `Service`, endpoints, configuration, and RBAC, and concludes with logs and controlled smoke tests. Once layered inspection becomes a habit, issues with discovery, `ConfigMap`, `Secret`, LoadBalancer, watchers, and probes are isolated with concrete evidence instead of guesses from a single status line.
