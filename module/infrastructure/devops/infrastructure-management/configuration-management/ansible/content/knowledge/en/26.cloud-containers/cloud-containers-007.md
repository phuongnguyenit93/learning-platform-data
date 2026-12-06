# Applying Kubernetes Resources with Supported Collections

## 1. Why Use Ansible to Manage Kubernetes Resources?

Kubernetes manages applications via declarative resources such as `Namespace`, `ConfigMap`, `Deployment`, `Service`, `Ingress`, and `Secret`. Each resource has `apiVersion`, `kind`, `metadata`, and usually a `spec` describing desired state. Kubernetes continuously reconciles live state toward desired state to perform corresponding changes.

Ansible can act as an orchestration layer outside Kubernetes: preparing per-environment configs, pulling secrets from approved stores, applying manifests, waiting for rollouts, and verifying outcomes. Using the **`kubernetes.core`** collection, we use `kubernetes.core.k8s` to create, update, or delete resources and `kubernetes.core.k8s_info` to read resources from the API server.

Example: a DevOps team deploys the `catalog-demo` web application to a lab cluster, comprising a `ConfigMap`, a two-replica `Deployment`, and a `Service`. When changing the image, Ansible updates the `Deployment`; Kubernetes executes the rollout. Ansible continues checking readiness before reporting success. This workflow combines inventories, playbooks, Jinja2 variables, collections, and pre-change validation, aligning with module `DEVOPS_INFRASTRUCTURE_MANAGEMENT_CONFIGURATION_MANAGEMENT_ANSIBLE`.

After this lesson, you will:

1. Select the right collection and distinguish `kubernetes.core.k8s`, `kubernetes.core.k8s_info`, and related modules.
2. Prepare Python dependencies, kubeconfig, context, and RBAC permissions on the Ansible runner machine.
3. Write playbooks declaring manifests inline in YAML or loading manifests from files/Jinja2 templates.
4. Compare `state: present`, `apply: true`, Server-Side Apply, and conflict handling.
5. Wait for `Deployment` readiness and verify status rather than relying solely on resource creation responses.
6. Run safety checks, restrict scope, and plan rollbacks for incidents.

> **Distinguish the two controllers:** Ansible submits desired state to the Kubernetes API. Kubernetes controllers keep reconciling and adjusting resources after Ansible finishes. A successful `k8s` task does not automatically mean Pods are Ready or the application serves user traffic.

## 2. Collection and Modules to Use

`kubernetes.core` is the Kubernetes automation collection in the Ansible ecosystem. It is **not guaranteed to be pre-installed simply because `ansible-core` is installed**.

| Module | Primary Purpose | When to Choose? |
| --- | --- | --- |
| `kubernetes.core.k8s` | Create, update, patch, or delete resources via Kubernetes API | Applying Deployment, Service, ConfigMap, Namespace, CRDs/Custom Resources |
| `kubernetes.core.k8s_info` | Read one or more resources, returning `resources` | Verifying namespaces, Deployment/Pod/Service status, and rollout conditions |
| `kubernetes.core.k8s_json_patch` | Apply path-specific JSON Patch operations | Precisely modifying part of an existing resource; consider field ownership |
| `kubernetes.core.helm` | Manage Helm chart releases | When application packaging and lifecycle are managed with Helm |

Identification example:

```yaml
- name: Read Deployments in lab namespace
  kubernetes.core.k8s_info:
    api_version: apps/v1
    kind: Deployment
    namespace: ansible-lab
  register: deployments
```

`kubernetes.core.k8s_info` is an **FQCN** (Fully Qualified Collection Name), explicitly identifying which collection owns the module. Module docs on the controller reveal exact options and the installed version:

```bash
ansible --version
ansible-galaxy collection list
ansible-doc -t module kubernetes.core.k8s
ansible-doc -t module kubernetes.core.k8s_info
```

Do not replace modules with `ansible.builtin.command: kubectl apply ...` just to avoid learning the collection API. Shelling out to the CLI can occasionally fit edge cases, yet loses structured return values, check-mode integration, credential handling, and idempotency semantics provided by Ansible modules.

## 3. Flow Diagram of a Resource Apply

```mermaid
flowchart TD
    A["Validated inventory/vars and manifests"] --> B["Ansible playbook on controller"]
    B --> C["kubernetes.core.k8s"]
    C --> D["Kubernetes Python client"]
    D --> E{"API server + TLS + RBAC + admission"}
    E -->|Rejected| X["Stop: analyze permissions/schema/conflicts"]
    E -->|Accepted| F["Persist desired state in cluster"]
    F --> G["Deployment controller creates/updates ReplicaSet"]
    G --> H["Scheduler / kubelet creates Pods"]
    H --> I{"Readiness and rollout passed?"}
    I -->|No| J["Investigate / rollback"]
    I -->|Yes| K["k8s_info and verification checks"]
```

`kubernetes.core.k8s` connects directly to the **Kubernetes API server** via the Python client. The module usually runs on the controller or execution environment, while Kubernetes nodes execute workloads once the API server accepts manifests. Hence, examples here use:

```yaml
hosts: localhost
connection: local
gather_facts: false
```

You do not need an inventory listing every Kubernetes worker node to create a `Deployment`. Ansible inventories/variables remain helpful for managing multiple **clusters**, **contexts**, namespaces, and applications.

## 4. Preparing the Controller Environment

### 4.1. Installing the collection and Python dependencies

In a test environment, install the collection:

```bash
ansible-galaxy collection install kubernetes.core
```

Per current `kubernetes.core.k8s` documentation, the Python environment **executing the module** requires packages such as `kubernetes`, `PyYAML`, and `jsonpatch`; minimum versions vary by collection release. Example using a virtual environment with `ansible-core` installed:

```bash
python -m pip install 'kubernetes>=24.2.0' 'PyYAML>=3.11' jsonpatch
python -m pip show kubernetes PyYAML jsonpatch
ansible-doc -t module kubernetes.core.k8s
```

These dependency bounds merely illustrate current `kubernetes.core` collection docs; in production, select a **compatible, tested set of versions** and pin them in your build environment. Newer collection releases may require newer Python versions. When running on Ansible Automation Platform or a containerized execution environment, dependencies must exist **inside the image running the module**, never installed ad-hoc onto Kubernetes hosts.

An Ansible `requirements.yml` can pin the collection:

```yaml
---
collections:
  - name: kubernetes.core
    version: "==6.6.0"  # Example pin of chosen version; verify compatibility before use
```

The version shown illustrates **pinning a release**, not a universal recommendation of 6.6.0 for every environment. `requirements.yml` does not automatically pin Python libraries; track exact versions of `ansible-core`, the Kubernetes Python client, and execution environments together.

### 4.2. Kubeconfig, context, and TLS verification

A Kubernetes `kubeconfig` holds cluster info, server URLs, CAs, contexts, and auth mechanisms. Each **context** binds a cluster/user pair with an optional default namespace. Switching contexts can cause Ansible to apply the exact same playbook to a **different cluster**, so production should specify contexts explicitly.

Terminal example for a lab:

```bash
export KUBECONFIG="$HOME/.kube/lab-config"
kubectl --kubeconfig "$KUBECONFIG" config get-contexts
kubectl --kubeconfig "$KUBECONFIG" config current-context
kubectl --kubeconfig "$KUBECONFIG" cluster-info
```

`kubectl` commands are optional verification steps if the CLI is installed; **`kubernetes.core.k8s` and `k8s_info` do not require calling `kubectl`**. The main pattern below passes `kubeconfig` and `context` explicitly to avoid relying on ambient default contexts.

Kubeconfig files may contain tokens or references to auth plugins (e.g., exec plugins). Protect read permissions, manage token lifetimes, and never commit kubeconfigs containing secrets to Git. For TLS, use the proper CA and keep `validate_certs: true`; never disable certificate verification to bypass errors.

### 4.3. RBAC and the lab namespace

Before running the playbook, operations prepares namespace `ansible-lab` and grants the kubeconfig identity appropriate permissions. Example creating the namespace **once** by a cluster admin:

```bash
kubectl --context lab-k8s create namespace ansible-lab
```

This is an assumed bootstrap step; if the namespace already exists, there is no need to recreate it. In production, namespaces are usually managed through a separate GitOps/platform workflow with approvals and policy controls.

The sample application needs `get`, `list`, `watch`, `create`, `patch`, and `update` on `deployments`, `services`, and `configmaps` inside that namespace. Avoid granting `cluster-admin` just to make a playbook run easily. If creating `Namespace`, `ClusterRole`, CRDs, or cluster-scoped resources is required, evaluate and grant separate permissions **dedicated to that operation**.

To inspect RBAC permissions for the current identity (read-only):

```bash
kubectl --context lab-k8s -n ansible-lab auth can-i create deployments.apps
kubectl --context lab-k8s -n ansible-lab auth can-i patch deployments.apps
kubectl --context lab-k8s -n ansible-lab auth can-i get services
```

If using a `ServiceAccount` in CI, bind `Role`/`RoleBinding` to the target namespace. Confirm the kubeconfig authenticates as the exact principal granted permissions; do not assume the Pod runtime service account is the deployment account.

## 5. Understanding Fields in a Kubernetes Manifest

A resource typically has this structure:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: catalog-demo
  namespace: ansible-lab
  labels:
    app: catalog-demo
spec:
  replicas: 2
  selector:
    matchLabels:
      app: catalog-demo
  template:
    metadata:
      labels:
        app: catalog-demo
    spec:
      containers:
        - name: web
          image: nginx:1.27.5
          ports:
            - name: http
              containerPort: 80
```

| Field | Role | Notes |
| --- | --- | --- |
| `apiVersion` | API version for the resource | `Deployment` commonly uses `apps/v1`; do not confuse with image version |
| `kind` | Resource type | `Deployment`, `Service`, `ConfigMap`, `Secret`, etc. |
| `metadata.name` | Resource name within its scope | Combined with `kind`, API group, and namespace to uniquely identify the object |
| `metadata.namespace` | Namespace for namespaced resources | `Namespace`, `ClusterRole`, and others are cluster-scoped and omit namespace |
| `metadata.labels` | Key/value labels for selection/filtering | Pod template labels and `selector` must align |
| `spec` | Operator-declared desired state | Controllers update `status` during reconciliation |
| `status` | Observed state reported by Kubernetes | Generally **omitted** in applied manifests |

For a `Deployment`, `spec.selector.matchLabels` must match `spec.template.metadata.labels`. Once created, many selector fields are immutable; wrong edits can cause API rejection or require resource replacement.

Name resources and namespaces deliberately, such as `catalog-demo` in `ansible-lab`. Never share a single namespace variable carelessly across plays if staging and production could be mixed up.

## 6. Complete Playbook: Creating ConfigMap, Deployment, and Service

This example uses a **lab cluster** with an existing `ansible-lab` namespace and a kubeconfig containing context `lab-k8s`. The sample workload is NGINX serving its default page over HTTP/80. The image tag is for lab use only; production should pin images by verified **digest** with confirmed compatibility.

Create playbook `deploy-catalog.yml`:

```yaml
---
- name: Apply Kubernetes resources for catalog-demo
  hosts: localhost
  connection: local
  gather_facts: false

  vars:
    cluster_kubeconfig: "{{ lookup('ansible.builtin.env', 'KUBECONFIG') }}"
    cluster_context: lab-k8s
    target_namespace: ansible-lab
    app_name: catalog-demo
    app_image: "nginx:1.27.5"
    app_replicas: 2

  pre_tasks:
    - name: Require explicit lab kubeconfig and context
      ansible.builtin.assert:
        that:
          - cluster_kubeconfig | length > 0
          - cluster_context == 'lab-k8s'
          - target_namespace == 'ansible-lab'
          - app_replicas | int > 0
        fail_msg: "Must select valid lab kubeconfig, context, and namespace"

    - name: Check kubeconfig file on Ansible runner
      ansible.builtin.stat:
        path: "{{ cluster_kubeconfig }}"
      register: kubeconfig_file

    - name: Abort if kubeconfig does not exist
      ansible.builtin.assert:
        that:
          - kubeconfig_file.stat.isreg | default(false)
        fail_msg: "Kubeconfig does not exist or is not a regular file"

  tasks:
    - name: Create or update non-secret ConfigMap
      kubernetes.core.k8s:
        kubeconfig: "{{ cluster_kubeconfig }}"
        context: "{{ cluster_context }}"
        validate_certs: true
        state: present
        apply: true
        server_side_apply:
          field_manager: ansible-catalog-lab
          force_conflicts: false
        definition:
          apiVersion: v1
          kind: ConfigMap
          metadata:
            name: "{{ app_name }}-config"
            namespace: "{{ target_namespace }}"
            labels:
              app: "{{ app_name }}"
          data:
            LOG_LEVEL: info
            FEATURE_FLAG: "false"

    - name: Create or update Deployment and wait for rollout
      kubernetes.core.k8s:
        kubeconfig: "{{ cluster_kubeconfig }}"
        context: "{{ cluster_context }}"
        validate_certs: true
        state: present
        apply: true
        server_side_apply:
          field_manager: ansible-catalog-lab
          force_conflicts: false
        wait: true
        wait_timeout: 180
        wait_sleep: 5
        definition:
          apiVersion: apps/v1
          kind: Deployment
          metadata:
            name: "{{ app_name }}"
            namespace: "{{ target_namespace }}"
            labels:
              app: "{{ app_name }}"
          spec:
            replicas: "{{ app_replicas | int }}"
            strategy:
              type: RollingUpdate
              rollingUpdate:
                maxSurge: 1
                maxUnavailable: 0
            selector:
              matchLabels:
                app: "{{ app_name }}"
            template:
              metadata:
                labels:
                  app: "{{ app_name }}"
              spec:
                containers:
                  - name: web
                    image: "{{ app_image }}"
                    imagePullPolicy: IfNotPresent
                    ports:
                      - name: http
                        containerPort: 80
                    readinessProbe:
                      httpGet:
                        path: /
                        port: http
                      initialDelaySeconds: 2
                      periodSeconds: 5
                    resources:
                      requests:
                        cpu: 50m
                        memory: 64Mi
                      limits:
                        cpu: 250m
                        memory: 128Mi

    - name: Create or update Service for Deployment
      kubernetes.core.k8s:
        kubeconfig: "{{ cluster_kubeconfig }}"
        context: "{{ cluster_context }}"
        validate_certs: true
        state: present
        apply: true
        server_side_apply:
          field_manager: ansible-catalog-lab
          force_conflicts: false
        definition:
          apiVersion: v1
          kind: Service
          metadata:
            name: "{{ app_name }}"
            namespace: "{{ target_namespace }}"
          spec:
            type: ClusterIP
            selector:
              app: "{{ app_name }}"
            ports:
              - name: http
                port: 80
                targetPort: http

    - name: Read back Deployment after apply
      kubernetes.core.k8s_info:
        kubeconfig: "{{ cluster_kubeconfig }}"
        context: "{{ cluster_context }}"
        validate_certs: true
        api_version: apps/v1
        kind: Deployment
        name: "{{ app_name }}"
        namespace: "{{ target_namespace }}"
      register: deployed_app

    - name: Confirm exactly one Deployment exists
      ansible.builtin.assert:
        that:
          - deployed_app.resources | length == 1
        fail_msg: "Requested Deployment not found"

    - name: Verify generation and available replicas
      ansible.builtin.assert:
        that:
          - >-
            deployed_app.resources[0].status.observedGeneration | default(0) | int
            >= deployed_app.resources[0].metadata.generation | int
          - >-
            deployed_app.resources[0].status.availableReplicas | default(0) | int
            >= app_replicas | int
        fail_msg: "Deployment not ready per generation and replicas"

    - name: Log non-sensitive verification result
      ansible.builtin.debug:
        msg: >-
          Deployment {{ app_name }} on {{ cluster_context }}/{{ target_namespace }}
          has {{ deployed_app.resources[0].status.availableReplicas | default(0) }}
          available replicas
```

**Playbook assumptions:** The namespace already exists; `kubeconfig` is **a single file** explicitly selected; context genuinely points to the lab cluster; the Ansible identity holds namespace permissions. The controller can reach the API server and the cluster can pull images per policy.

### 6.1. Explaining the deployment flow

1. **Preflight:** checks kubeconfig path, expected context, and namespace. Fails early if basic conditions are missing.
2. **ConfigMap:** creates or updates non-sensitive config data. In this example, NGINX does not read `LOG_LEVEL` or `FEATURE_FLAG`; the ConfigMap illustrates the resource type without claiming it configures NGINX.
3. **Deployment:** declares 2 replicas, probes, and resource limits. `wait: true` waits until the Deployment reaches the module-supported ready condition within `wait_timeout`.
4. **Service:** creates a ClusterIP Service selecting Pods via label `app: catalog-demo`. It is reachable only inside the cluster network or through an appropriately configured path.
5. **Verification:** queries back the resource via `k8s_info`, asserting `observedGeneration` and `availableReplicas`, instead of relying solely on API manifest acceptance.

During any apply, Kubernetes controllers may continue reconciling, or admission controllers may mutate manifests per policy. Inspect `status`, Events, logs, and perform end-to-end checks for production workloads.

**`Deployment` nuance:** `maxUnavailable: 0` attempts to keep existing replicas available during rollouts, yet cannot guarantee zero downtime if the cluster runs out of capacity, images fail, `readinessProbe` is wrong, or external dependencies fail.

## 7. Testing and Observing Results

From the control machine with Ansible and lab cluster permissions:

```bash
export KUBECONFIG="$HOME/.kube/lab-config"

# Check syntax before calling Kubernetes API.
ansible-playbook deploy-catalog.yml --syntax-check

# Inspect Ansible target host scope (localhost).
ansible-playbook deploy-catalog.yml --list-hosts

# Preview check/diff within module-supported limits.
ansible-playbook deploy-catalog.yml --check --diff

# Apply to lab cluster after verifying context and permissions.
ansible-playbook deploy-catalog.yml

# Inspect live status via Kubernetes CLI if kubectl is installed.
kubectl --context lab-k8s -n ansible-lab get deployments,services,configmaps
kubectl --context lab-k8s -n ansible-lab rollout status deployment/catalog-demo
```

**Do not confuse `--syntax-check` with permission verification**: valid syntax does not prove the API server is reachable, certificates are trusted, the namespace exists, or RBAC allows creation.

**Do not treat `--check --diff` as a full rollout simulation**: the module supports check mode, yet check mode does not actually spin up Deployments/Pods to evaluate readiness. Subsequent read-back steps may encounter old or empty data; this example playbook can fail assertions in check mode if the resource does not yet exist. For previews, run `k8s` tasks in check mode while skipping post-deploy assertions using tags or a dedicated verification play. Only live runs in staging/lab prove deployment and health checks work end-to-end.

### Why not probe the HTTP Service from localhost?

A `ClusterIP` `Service` is normally routable only **inside the cluster network**. On an external controller, `http://catalog-demo.ansible-lab.svc.cluster.local` will not resolve DNS or connect, even when the app runs fine. End-to-end HTTP checks must originate from **an appropriate Pod inside the cluster**, an Ingress/gateway, or an authorized network path; never probe ClusterIP from an arbitrary external machine and conclude the Deployment failed.

## 8. `state: present`, `apply: true`, Patch, and Server-Side Apply

This choice determines whether a playbook merely "runs" or maintains stable state with drift control.

| Invocation | Core Behavior | Key Considerations |
| --- | --- | --- |
| `state: present`, without `apply` | Creates resource if absent; updates/patches declared fields when differing from live state | Patching, defaults, and merge types affect behavior |
| `state: present`, `apply: true` | Applies desired declaration, tracking against previously applied config | Client-side apply by default; manage owned fields carefully |
| `apply: true` + `server_side_apply` | Kubernetes API server tracks field ownership per `field_manager` | Can raise conflicts if another tool manages the same field |
| `state: patched` | Patches resource **only if it already exists** | If absent, module may skip without failing |
| `state: absent` | Deletes identified resource | High workload impact; specify kind, name, namespace, and require approval |
| `force: true` with `state: present` | Replaces resource when needed | Can cause disruptive recreation; do not substitute for planned conflict resolution |

`apply` and `merge_type` cannot be used together. With `server_side_apply`, **`apply: true` is required** for server-side mode to take effect.

### 8.1. Standalone Server-Side Apply (SSA) example

```yaml
- name: Apply ConfigMap using Server-Side Apply
  kubernetes.core.k8s:
    kubeconfig: "{{ cluster_kubeconfig }}"
    context: "{{ cluster_context }}"
    state: present
    apply: true
    server_side_apply:
      field_manager: ansible-catalog-lab
      force_conflicts: false
    definition:
      apiVersion: v1
      kind: ConfigMap
      metadata:
        name: catalog-demo-config
        namespace: ansible-lab
      data:
        LOG_LEVEL: info
```

`field_manager` is a stable name Kubernetes uses to record **who owns which fields**. Use a consistent name per application or controller instead of changing it randomly across pipelines. If another manager already owns a field and Ansible tries to modify it, the API can return a conflict error.

`force_conflicts: false` surfaces conflicts for investigation. Resist immediately setting `true`, as that forcibly overrides another tool's field ownership (such as a GitOps controller). First determine which system owns the resource and coordinate ownership handoff.

### 8.2. Scenarios causing drift

- An Ansible pipeline sets `spec.replicas: 2`, while HPA or another autoscaler alters `replicas`. If Ansible continues declaring that field, tug-of-war or conflicts occur; when HPA handles scaling, omit `replicas` from Ansible manifests or coordinate ownership deliberately.
- An administrator runs `kubectl edit` to change an image directly, while Git/playbooks still declare the old image. The next apply either reverts the image or reports a conflict, depending on apply/field ownership settings.
- An admission webhook injects labels, annotations, or sidecars. Do not strip those fields if they belong to another controller.

In production, establish **one source of truth** per field group, document ownership, and review changes via Git/CI. When running GitOps tools like Argo CD or Flux, avoid having both Ansible and GitOps enforce conflicting manifests on the same resources.

## 9. Splitting Manifests into Files and Using Jinja2

When applications span multiple resources, keeping every `definition` inline makes playbooks hard to maintain. `kubernetes.core.k8s` supports `src`, `definition`/`resource_definition`, and `template`.

| Manifest Supply Method | When to Use | Notes |
| --- | --- | --- |
| `definition:` with inline YAML dict | Short manifests, lessons, or vars-built structures | Readable, but playbooks grow fast with many objects |
| `src: /path/to/file.yml` | Manifest already sits on the module execution filesystem | `src` reads from the **module execution machine**; on `hosts: localhost`, that is the controller |
| `definition: "{{ lookup('file', ...) | from_yaml }}"` | Read controller file via lookup | Useful when tasks might run from another host; file lookup runs on the controller |
| `template: path/to/resource.yml.j2` | Manifests needing Jinja2 variable substitution | Template must reside on the controller; protect sensitive values |
| `definition: "{{ lookup('file', ...) | from_yaml_all | list }}"` | Multi-document YAML file separated by `---` | Watch ordering for Namespaces/CRDs before dependent resources |

Example project structure:

```text
k8s-ansible/
├── deploy.yml
├── inventories/
│   ├── staging/
│   │   └── group_vars/
│   │       └── all.yml
│   └── production/
│       └── group_vars/
│           └── all.yml
└── manifests/
    ├── deployment.yml.j2
    ├── service.yml
    └── configmap.yml
```

Example task applying a template file:

```yaml
- name: Apply Deployment from Jinja2 manifest on controller
  kubernetes.core.k8s:
    kubeconfig: "{{ cluster_kubeconfig }}"
    context: "{{ cluster_context }}"
    state: present
    apply: true
    template: manifests/deployment.yml.j2
    wait: true
    wait_timeout: 180
```

Inside `manifests/deployment.yml.j2`, you can use `{{ app_image }}`, `{{ app_name }}`, and `{{ target_namespace }}`. For variables holding complex YAML structures, consider `to_nice_yaml`, `to_json`, or passing dictionaries via `definition` to avoid emitting broken YAML or coercing strings into unexpected types.

**Note on multi-resource files:** Kubernetes CRDs must be registered and recognized by API discovery before applying Custom Resources of that CRD. Do not assume a single multi-document apply automatically resolves all ordering dependencies. Apply CRDs, wait for `Established`, and then apply Custom Resources in a subsequent step.

## 10. Reading and Filtering Resources with `kubernetes.core.k8s_info`

`k8s_info` uses parameters such as `api_version`, `kind`, `name`, `namespace`, and `label_selectors` to query the API server.

### 10.1. Read a specific Deployment by name

```yaml
- name: Read specific Deployment
  kubernetes.core.k8s_info:
    kubeconfig: "{{ cluster_kubeconfig }}"
    context: "{{ cluster_context }}"
    api_version: apps/v1
    kind: Deployment
    name: catalog-demo
    namespace: ansible-lab
  register: deployment_info

- name: Verify Deployment exists
  ansible.builtin.assert:
    that:
      - deployment_info.resources | length == 1
```

`resources` is always a **list**, even when `name` is specified. Check length before indexing `resources[0]`. A non-empty result alone does not mean "Deployment is Ready."

### 10.2. Filter Pods by label

```yaml
- name: List application Pods
  kubernetes.core.k8s_info:
    kubeconfig: "{{ cluster_kubeconfig }}"
    context: "{{ cluster_context }}"
    api_version: v1
    kind: Pod
    namespace: ansible-lab
    label_selectors:
      - app=catalog-demo
  register: app_pods

- name: Display count of matching Pods
  ansible.builtin.debug:
    msg: "Found {{ app_pods.resources | length }} Pods"
```

During a rollout, old Pods, new Pods, and terminating Pods can coexist; never count `Pods` alone to conclude all replicas of the new version are ready. Rely on `Deployment.status`, rollout conditions, and, when necessary, verify specific Pod images.

### 10.3. Waiting for a specific condition

`k8s` and `k8s_info` support `wait` for certain resource types. Example:

```yaml
- name: Wait for Deployment to reach desired state
  kubernetes.core.k8s_info:
    kubeconfig: "{{ cluster_kubeconfig }}"
    context: "{{ cluster_context }}"
    api_version: apps/v1
    kind: Deployment
    name: catalog-demo
    namespace: ansible-lab
    wait: true
    wait_timeout: 180
    wait_sleep: 5
  register: rollout_info
```

Per collection documentation, `wait: true` has built-in wait logic for kinds like `Deployment`, `DaemonSet`, `Pod` under `state: present`, and many deletions; other kinds may return immediately unless an appropriate `wait_condition` is provided. Never assume `wait: true` automatically waits for application readiness on every Kubernetes object.

When waiting on a specific condition (e.g., Pod `Ready`), `wait_condition` only takes effect when `wait` is enabled:

```yaml
- name: Wait for lab Pod to reach Ready condition
  kubernetes.core.k8s_info:
    kubeconfig: "{{ cluster_kubeconfig }}"
    context: "{{ cluster_context }}"
    kind: Pod
    namespace: ansible-lab
    name: example-pod
    wait: true
    wait_condition:
      type: Ready
      status: "True"
    wait_timeout: 180
```

`example-pod` is a hypothetical Pod: use only when an exact Pod name is known. Never hardcode Deployment-generated Pod names in production, as names change on every rollout.

## 11. Organizing Multiple Clusters and Environments

In this model, Ansible inventory does not list worker nodes; it organizes **cluster targets** and deployment variables. The simplest pattern is a single playbook running on localhost while consuming reviewed per-environment context and namespace variables.

| Environment | Kubeconfig | Context | Namespace | Replicas |
| --- | --- | --- | --- | ---: |
| Lab | Lab kubeconfig | `lab-k8s` | `ansible-lab` | 2 |
| Staging | Dedicated staging kubeconfig | `staging-k8s` | `catalog-staging` | 2 |
| Production | Dedicated production kubeconfig | `prod-k8s` | `catalog-prod` | 4 |

These are **illustrative names**, not real clusters. In production, jobs must not pick arbitrary unreviewed contexts. Manage mappings between environments, kubeconfigs, contexts, namespaces, and RBAC identities in a single peer-reviewed location.

Example variable layer:

```yaml
# Values passed per environment when running the playbook
cluster_context: staging-k8s
target_namespace: catalog-staging
app_replicas: 2
app_image: "registry.example.invalid/catalog@sha256:<verified-digest>"
```

`<verified-digest>` is a placeholder, **not a runnable image reference**. For real deployments, substitute the full SHA-256 digest built and verified by your pipeline. Pinning by digest ensures identical contents even if registry tags mutate.

When iterating across multiple namespaces or clusters in one run, you can use `loop` over a curated list, but never assume `loop` grants authorization or isolates blast radius. Operations that delete resources or modify RBAC, Secrets, and cluster-scoped objects belong in separate workflows with dedicated approvals.

## 12. Safety Checks and Rollback

### 12.1. Three verification gates

| Gate | Examples | What Does It Prove? |
| --- | --- | --- |
| Before apply | `ansible-playbook --syntax-check`, manifest review, kubeconfig/context check, RBAC | Declared structure and scope appear sound; does not prove rollout |
| After API acceptance | `kubernetes.core.k8s` returns success; `k8s_info` reads back `metadata`/`spec` | Resource exists and API stored state; does not prove app serves traffic |
| After workload runs | `wait: true`, `availableReplicas`, Pod conditions, HTTP check via right network path, error/latency metrics | Workload is ready per measurable probes within tested boundaries |

A readiness probe only proves the configured endpoint satisfied its probe condition; it may not exercise every downstream dependency or Ingress path. For critical services, add smoke tests from real entry points, review resource limits, and monitor post-rollout metrics.

### 12.2. When a new version fails readiness

Suppose `app_image` was updated to a broken version. A clean rollback path is **restoring the previously tested manifest** (prior image digest and matching variables), re-applying with `k8s`, and waiting for Deployment recovery. The example below assumes `manifests/deployment-previous.yml` was archived and approved in release storage and contains a **complete Deployment manifest**, including `selector`, Pod template, readiness probe, and critical settings:

```yaml
- name: Revert Deployment to approved image
  kubernetes.core.k8s:
    kubeconfig: "{{ cluster_kubeconfig }}"
    context: "{{ cluster_context }}"
    state: present
    apply: true
    server_side_apply:
      field_manager: ansible-catalog-lab
      force_conflicts: false
    wait: true
    wait_timeout: 180
    definition: >-
      {{ lookup('ansible.builtin.file',
                'manifests/deployment-previous.yml') | from_yaml }}
```

**Important note:** Illustrative file `manifests/deployment-previous.yml` must exist on the controller and target the exact context/namespace. Under Server-Side Apply, rollback manifests must respect field ownership and fields managed by that manager. Applying a partial spec that omits fields previously owned by the manager may cause the API to delete or reset those fields to defaults. **For reliable production rollbacks, apply the complete approved manifest of the prior version**, rather than assuming a minimal patch is always safe. Beyond images, rollbacks can affect ConfigMaps, Secrets, CRDs, database schemas, and cross-version compatibility during rolling transitions.

If rollouts are managed by Helm, manage rollbacks via Helm revisions and corresponding modules/workflows rather than overwriting parts of Helm-managed objects with raw Ansible `k8s` tasks without unified ownership.

### 12.3. Deleting specific resources

In a lab confirmed to no longer need a resource:

```yaml
- name: Delete explicitly named demo ConfigMap
  kubernetes.core.k8s:
    kubeconfig: "{{ cluster_kubeconfig }}"
    context: "{{ cluster_context }}"
    state: absent
    api_version: v1
    kind: ConfigMap
    name: catalog-demo-config
    namespace: ansible-lab
```

Never run deletion tasks in production just to "clean up." Deleting a ConfigMap, Secret, Service, or Deployment can break applications or hinder recovery. Avoid `delete_all: true` without an explicit requirement, and always verify context, namespace, kind, and name before deleting.

## 13. Security When Ansible Accesses Kubernetes

- **Kubeconfig and tokens:** store in secret stores or access-controlled paths; enforce least privilege, avoid printing file contents, and never commit tokens to Git.
- **RBAC:** use Roles/RoleBindings scoped to namespaces and required API verbs. Separate app deployment accounts from accounts creating CRDs or cluster-level RBAC.
- **TLS:** validate API server certificates with the right CA. Never use `validate_certs: false` to bypass warnings in production.
- **Secrets:** `data` in Kubernetes Secrets uses Base64 encoding, **not cryptographic encryption**. Pair Ansible Vault/secret managers when storing manifests, and protect Secrets in the cluster via RBAC and encryption at rest where required.
- **`no_log`:** enable on tasks that could leak tokens or secret data in parameters/results. Avoid `debug: var=...` on Secret objects or objects carrying sensitive annotations.
- **CI access:** pin versions of `kubernetes.core` and dependencies, run inside controlled execution environments, bind per-environment identities, and retain audit trails per apply.
- **Admission policies:** Pod Security Admission, policy engines, quotas, and webhooks can reject or mutate manifests. When the API rejects a resource, investigate the policy rather than escalating privileges or disabling safeguards.

A playbook may succeed in lab yet fail in production due to differing API versions, resource quotas, storage classes, registry access, or RBAC. Those are environment properties—do not "fix" them by granting `cluster-admin` to every pipeline.

## 14. Common Errors and Diagnostics

| Symptom | Common Cause | Remediation |
| --- | --- | --- |
| `couldn't resolve module/action 'kubernetes.core.k8s'` | Missing collection or wrong execution environment | Check `ansible-galaxy collection list`, `ansible-doc`, and active EE image |
| `No module named 'kubernetes'` or `jsonpatch` | Python package missing in module's interpreter | Verify Python interpreter and pip dependencies in controller/EE |
| Kubeconfig or context not found | Wrong path, missing `KUBECONFIG`, renamed context | Check path, `kubectl config get-contexts`, explicit `context` param |
| TLS certificate verify failed | Missing CA, hostname mismatch, expired cert | Fix CA chain/kubeconfig, keep `validate_certs: true` |
| HTTP 401 Unauthorized | Invalid/expired token or broken auth mechanism | Refresh credentials, inspect exec auth plugin and secret read access |
| HTTP 403 Forbidden | RBAC lacks verb/kind/namespace permission | `kubectl auth can-i` as exact identity, add minimal missing permissions |
| HTTP 404 / no matches for kind | Missing namespace, wrong `apiVersion`/`kind`, unregistered CRD | Verify API discovery, namespace, and apply CRDs before Custom Resources |
| HTTP 409 conflict on SSA | Field owned by another manager | Inspect `managedFields` and active controllers; align ownership instead of forcing |
| HTTP 422 Unprocessable Entity | Invalid manifest, mismatched selector, immutable field, or bad schema | Read API error message, fix schema, and test in lab |
| Pod `ImagePullBackOff` | Wrong registry, nonexistent image, or missing `imagePullSecret` | Inspect Pod events, verify digest and registry credentials |
| Pod `CrashLoopBackOff` | Container repeatedly exits, bad command/config | Check logs and events; verify ConfigMaps, Secrets, and probes |
| Deployment hits `wait_timeout` and fails | Readiness unmet, insufficient CPU/memory, pending PVC, quota/affinity | Inspect Deployment conditions, events, ReplicaSet, and Pods |
| Continuous `changed` across runs | Overlap with HPA/GitOps, defaults, or mutable fields | Check field managers, live state, and exclude externally owned fields |
| `--check` fails assertions before apply | Resource does not exist yet so post-checks get empty results | Separate preview checks from post-deploy assertions; test in real staging |

Investigate in order: **correct cluster/context → correct namespace & RBAC → API version/kind → resource status → Pod/ReplicaSet/events → network/Ingress and health checks**. Collect logs selectively to avoid leaking Secrets.

## 15. Hands-On Exercises

### Exercise 1 — Choose the right module

Given three requirements: create a new Deployment, read an existing Service, and update a single value at a JSON path in a ConfigMap. Assign `kubernetes.core.k8s`, `kubernetes.core.k8s_info`, and `kubernetes.core.k8s_json_patch` respectively, and explain the benefit of each choice.

### Exercise 2 — Run on a lab cluster

Prepare namespace `ansible-lab` using an authorized account, configure a dedicated lab kubeconfig, verify RBAC, then run `deploy-catalog.yml`. Record the context and created resource names, and confirm `availableReplicas` and `observedGeneration` via `k8s_info`. Do not run on production.

### Exercise 3 — Verify idempotence and drift

Re-run the playbook without changing manifests and observe `changed`. Next, in an isolated lab, change the image to another version and watch Kubernetes roll out. Deliberately trigger a controlled field-ownership conflict with a separate manager to observe the SSA error; **do not** use `force_conflicts: true` as a default workaround.

### Exercise 4 — Readiness failure

In the lab, set a broken image or a nonexistent readiness path. Observe `wait: true` with `wait_timeout`, and use `k8s_info` and Events to pinpoint the cause. Restore the previously approved manifest and confirm readiness recovers.

### Exercise 5 — Move from inline YAML to files

Extract the Deployment to `manifests/deployment.yml.j2`, parameterizing `app_name`, `app_image`, and `target_namespace` with Jinja2. Compare `definition`, `src`, and `template`. Explain when to use `from_yaml_all | list` and why CRDs must wait for API discovery before Custom Resources.

### Exercise 6 — Design CI authorization

Draft a `Role` and `RoleBinding` granting a deployment account only the required permissions on `Deployment`, `Service`, and `ConfigMap` in `catalog-staging`. List operations (creating namespaces, CRDs, ClusterRoles) that remain denied to that account.

### Self-Assessment Questions

1. Why does Ansible run `k8s` on `localhost` without SSHing into Kubernetes worker nodes?
2. Why specify `context` and `namespace` explicitly even when kubeconfig has a default context?
3. How do `state: present` and `apply: true` differ in desired-state behavior?
4. Why does `server_side_apply` require a `field_manager`, and when is a 409 error an important signal?
5. Does an API response saying "resource created" prove the Deployment has ready replicas?
6. Why cannot `--check --diff` completely replace staging rollout testing?
7. When rolling back a Deployment, why must ConfigMaps, Secrets, databases, and other components also be considered?

## 16. Operational Takeaways

To manage Kubernetes reliably with Ansible, use `kubernetes.core.k8s` for desired state, `kubernetes.core.k8s_info` for state verification, and keep API server access scoped by namespace. Apply manifests with clear provenance, pinned image versions, and explicit field ownership; combine `wait` with readiness verification rather than trusting API submission responses alone. Pin versions of collections, Python clients, and execution environments, validate in staging before production, and maintain rollback procedures and change controls for CRDs, RBAC, and critical infrastructure.

### Official References

- [Ansible: `kubernetes.core.k8s` — manage Kubernetes objects](https://docs.ansible.com/projects/ansible/latest/collections/kubernetes/core/k8s_module.html)
- [Ansible: `kubernetes.core.k8s_info` — query resources and wait](https://docs.ansible.com/projects/ansible/latest/collections/kubernetes/core/k8s_info_module.html)
- [Ansible: `kubernetes.core.k8s_json_patch` — JSON patch](https://docs.ansible.com/projects/ansible/latest/collections/kubernetes/core/k8s_json_patch_module.html)
- [Ansible: `kubernetes.core.helm` — manage Helm releases](https://docs.ansible.com/projects/ansible/latest/collections/kubernetes/core/helm_module.html)
- [Kubernetes: Declarative Object Management](https://kubernetes.io/docs/tasks/manage-kubernetes-objects/declarative-config/)
- [Kubernetes: Server-Side Apply and field ownership](https://kubernetes.io/docs/reference/using-api/server-side-apply/)
- [Kubernetes: Deployment status and rolling updates](https://kubernetes.io/docs/concepts/workloads/controllers/deployment/)
- [Kubernetes: Configure Liveness, Readiness and Startup Probes](https://kubernetes.io/docs/tasks/configure-pod-container/configure-liveness-readiness-startup-probes/)
- [Kubernetes: RBAC Authorization](https://kubernetes.io/docs/reference/access-authn-authz/rbac/)
- [Kubernetes: Organizing Cluster Access Using kubeconfig Files](https://kubernetes.io/docs/concepts/configuration/organize-cluster-access-kubeconfig/)
