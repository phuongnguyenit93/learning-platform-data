# Managing Connection Details, Identities, and API Access Permissions

In the **Kubernetes and Services** chapter of the **DEVOPS_INFRASTRUCTURE_MANAGEMENT_INFRASTRUCTURE_AS_CODE_TERRAFORM** module, this lesson covers how Terraform connects to the Kubernetes API, how to define identities for the deployment process and workloads, and how to grant access permissions following the principle of least privilege. These configurations should be managed alongside Terraform's plan/apply workflow, state, backend, and locking so that every permission change can be reviewed, traced, and restored.

A system can run Kubernetes stably yet still fail deployments if Terraform uses the wrong cluster context, credentials expire, or the deployment identity lacks required permissions. Conversely, granting overly broad permissions just to make deployment commands succeed can allow a single pipeline mistake to impact the entire cluster. Therefore, separate three questions clearly: which API does Terraform connect to, under which identity are requests sent, and which actions is that identity permitted to perform?

## Learning Objectives

After this lesson, learners will be able to:

- Configure the Kubernetes provider to target the right cluster and context.
- Distinguish the identity used by Terraform from the ServiceAccount used by applications inside Pods.
- Use ServiceAccount, Role, ClusterRole, RoleBinding, and ClusterRoleBinding to grant clearly scoped permissions.
- Choose ConfigMap or Secret appropriately based on the type of data to store and understand the risks of sensitive data in Terraform state.
- Verify permissions prior to deployment, interpret authentication and authorization errors, and manage permission changes through plan/apply.

## 1. Connection Flow and Access Control

The Kubernetes API is the entry point for creating, reading, updating, and deleting resources. Terraform uses the Kubernetes provider to send those requests. The API server authenticates the request's identity, then checks authorization before accepting the operation.

```mermaid
flowchart TD
    A[Terraform runner] --> B[Kubernetes provider]
    B --> C[Kubernetes API server]
    C --> D[Authenticate identity]
    D --> E[Check RBAC permissions]
    E --> F[Read or modify resources]
    G[Pod / application] --> H[ServiceAccount token]
    H --> C
```

There are two common groups of identities:

| Identity | Used By | Purpose |
|---|---|---|
| Terraform runner identity | Developer workstation, CI runner, or automation system running Terraform | Create and manage Kubernetes resources via the API |
| Workload ServiceAccount | Pod or component running inside the cluster | Call the Kubernetes API when the application genuinely needs to access cluster resources |

These two identities are independent. Permissions held by the Terraform runner are not automatically transferred to Pods. Likewise, an application's ServiceAccount should not be used as the default credential for a deployment pipeline. Separating them limits blast radius if one component's credentials are leaked or misconfigured.

A request only succeeds when the network path to the API server works, credentials are valid, and the identity holds the corresponding permissions. You can picture the processing sequence as: network connectivity and TLS, authentication, authorization, and then the API server's subsequent processing and validation steps. Therefore, connection errors, certificate errors, authentication errors, and RBAC errors must be diagnosed separately.

## 2. Configuring Connection for the Kubernetes Provider

The Kubernetes provider needs to know the cluster address and how to obtain authentication credentials. In development environments, a common approach is using a kubeconfig set up by a cluster management tool. You can specify both the kubeconfig path and context to avoid accidentally deploying to whichever cluster is currently selected as default on the machine.

```hcl
terraform {
  required_providers {
    kubernetes = {
      source = "hashicorp/kubernetes"
    }
  }
}

variable "kubeconfig_path" {
  description = "Path to the authorized kubeconfig"
  type        = string
}

variable "kube_context" {
  description = "Context name of the target cluster"
  type        = string
}

provider "kubernetes" {
  config_path    = var.kubeconfig_path
  config_context = var.kube_context
}
```

The `config_context` value must match a context present in the kubeconfig. A kubeconfig typically contains cluster info, user info or token-retrieval mechanisms, and contexts tying them together. Do not place kubeconfigs containing credentials into Git, container images, or pipeline artifacts. Supply this file via the runtime environment's secret management mechanism and restrict file read permissions.

In CI/CD, use machine or workload identities provided by the platform, such as short-lived login mechanisms via `exec` plugins in kubeconfig or cloud-provider identity integrations. The specific implementation depends on the cluster and platform. Avoid writing static tokens, private keys, or passwords directly in the `provider` block, variable defaults, committed `.tfvars` files, or CLI flags that could appear in logs.

Guidelines when configuring the provider:

- Explicitly specify the cluster context in multi-cluster environments; a Terraform workspace name does not replace identifying the target cluster.
- Use provider versions with constraints suited to the project and store the `.terraform.lock.hcl` lockfile so initializations use the same selected providers.
- Ensure the runner can resolve DNS, reach the API endpoint, and trust the cluster CA.
- Grant the runner permissions matching only the resources Terraform configuration needs to manage. Do not use a cluster-admin account just to avoid `Forbidden` errors.
- Do not let multiple processes modify the same set of resources concurrently without clear ownership conventions.

## 3. Managing Application Configuration and Sensitive Data

Kubernetes provides ConfigMaps and Secrets for two different types of data. ConfigMaps are suitable for non-secret configuration such as environment names, log levels, or service addresses. Secrets are intended for sensitive data such as passwords, tokens, or API keys. Choosing the right resource type helps applications and operators understand the required level of protection.

### ConfigMap for Standard Configuration

The following example creates a namespace and a ConfigMap containing non-sensitive configuration:

```hcl
resource "kubernetes_namespace_v1" "orders" {
  metadata {
    name = "orders"
  }
}

resource "kubernetes_config_map_v1" "orders_settings" {
  metadata {
    name      = "orders-settings"
    namespace = kubernetes_namespace_v1.orders.metadata[0].name
  }

  data = {
    APP_ENV   = "production"
    LOG_LEVEL = "info"
    API_URL   = "https://orders.internal.example"
  }
}
```

A ConfigMap is not a place to store passwords or tokens. Data in a ConfigMap can be read by any identity granted permission to read ConfigMaps in that namespace. If an application consumes configuration via environment variables, updating a ConfigMap usually does not automatically update values already loaded into a running process; design a reload mechanism or trigger a Pod rollout when appropriate.

### Secret for Sensitive Data

If you need to create a Secret using Terraform, you can declare the input as sensitive:

```hcl
variable "orders_api_key" {
  description = "API key issued by the secret management system"
  type        = string
  sensitive   = true
}

resource "kubernetes_secret_v1" "orders_api_credentials" {
  metadata {
    name      = "orders-api-credentials"
    namespace = kubernetes_namespace_v1.orders.metadata[0].name
  }

  type = "Opaque"

  data = {
    "api-key" = var.orders_api_key
  }
}
```

The `sensitive = true` attribute instructs Terraform to redact the value in certain CLI and UI outputs, but it does not mean the value is excluded from state. When Terraform manages a Secret this way, sensitive data can be stored in state and in state backups. Therefore, if you must manage Secrets directly with Terraform, use a remote backend with encryption at rest and in transit, enable state locking, strictly limit read access to state, protect backups, and avoid printing values in outputs or logs.

Base64 in Kubernetes Secret representations is merely encoding for representation, not security encryption. Whether Secret data is encrypted when stored in etcd depends on cluster configuration. Operators must verify encryption-at-rest policies and RBAC permissions to read Secrets.

For secrets whose lifecycle is independent of infrastructure, a better choice is usually storing values in a dedicated secret management system. Terraform can create the necessary resources or reference secret names, while a mechanism such as External Secrets or Secrets Store CSI syncs secrets into workloads per organizational policy. As a result, secret values rarely pass through source code, Terraform variables, and state. Never expose a Secret in outputs simply for inspection convenience.

## 4. ServiceAccounts and RBAC Permissions

A ServiceAccount represents a workload when the workload calls the Kubernetes API. A ServiceAccount alone only provides an identity; it does not automatically grant read or write permissions on resources. Permissions are granted via RBAC.

RBAC uses the following primary components:

| Component | Scope and Function |
|---|---|
| ServiceAccount | Identity for a Pod or process running in the cluster; belongs to a namespace |
| Role | Set of permission rules within a single namespace |
| RoleBinding | Binds a Role or ClusterRole to one or more subjects within a namespace |
| ClusterRole | Set of rules usable at cluster scope or referenced within a namespace |
| ClusterRoleBinding | Binds a ClusterRole across the entire cluster |

### Example: Read-Only Pods and ConfigMaps in One Namespace

Suppose a component in the `orders` application needs to read the list of Pods and ConfigMap configuration in the `orders` namespace to display status. This component does not need to create Pods, delete resources, or read Secrets. We create a ServiceAccount, Role, and RoleBinding as follows:

```hcl
resource "kubernetes_service_account_v1" "orders_observer" {
  metadata {
    name      = "orders-observer"
    namespace = kubernetes_namespace_v1.orders.metadata[0].name
  }
}

resource "kubernetes_role_v1" "orders_observer" {
  metadata {
    name      = "orders-observer"
    namespace = kubernetes_namespace_v1.orders.metadata[0].name
  }

  rule {
    api_groups = [""]
    resources  = ["pods", "configmaps"]
    verbs      = ["get", "list", "watch"]
  }
}

resource "kubernetes_role_binding_v1" "orders_observer" {
  metadata {
    name      = "orders-observer"
    namespace = kubernetes_namespace_v1.orders.metadata[0].name
  }

  subject {
    kind      = "ServiceAccount"
    name      = kubernetes_service_account_v1.orders_observer.metadata[0].name
    namespace = kubernetes_namespace_v1.orders.metadata[0].name
  }

  role_ref {
    api_group = "rbac.authorization.k8s.io"
    kind      = "Role"
    name      = kubernetes_role_v1.orders_observer.metadata[0].name
  }
}
```

In the rule above, `api_groups = [""]` refers to the core API group, where Pods and ConfigMaps reside. The verbs `get`, `list`, and `watch` allow reading an individual resource, listing resources, and watching for changes. The RoleBinding attaches those permissions to the exact ServiceAccount in the `orders` namespace.

If a workload does not need to call the Kubernetes API, disable automatic mounting of the ServiceAccount token into Pods using `automount_service_account_token = false` on the ServiceAccount or corresponding Pod configuration. If the workload needs to call the API, only enable or mount tokens as needed and use short-lived tokens managed by Kubernetes. Do not create long-lived tokens shared across multiple applications.

### When Is a ClusterRole Needed?

Role and RoleBinding are the default choice when a workload only needs permissions within a single namespace. ClusterRole and ClusterRoleBinding fit administrative components that need to act on cluster-wide resources, such as a controller watching Pods across multiple namespaces or a cluster operations tool. Before granting cluster-wide permissions, clarify why namespace-scoped permissions are insufficient.

A ClusterRole can be referenced by a RoleBinding to apply its rules within a specific namespace. If a ClusterRoleBinding is used, permissions are granted cluster-wide to the bound subjects. These two binding approaches have different blast radii, so inspect the binding's `kind` and subjects carefully before applying.

### Applying the Principle of Least Privilege

- Grant only the API groups, resources, and verbs that the application genuinely needs.
- Avoid using the wildcard `*` for API groups, resources, or verbs in production environments.
- Do not grant permission to read Secrets if the application only needs to read Pods or ConfigMaps.
- Do not use the `default` ServiceAccount as a shared identity across multiple workloads.
- Separate ServiceAccounts per application or operational role so permissions can be revoked independently.
- Only grant permissions to create or modify RBAC to pipelines or operators responsible for permission management.
- Evaluate the impact of deleting a ServiceAccount or RoleBinding: Pods can lose their identity or lose API call permissions even while the process continues running.

## 5. Managing Changes with Terraform

Connection, identity, and RBAC resources should be managed as part of a controlled infrastructure configuration. A deployment workflow can follow these steps:

1. **Confirm the target cluster.** Verify kubeconfig, context, endpoint, and the Terraform execution environment. Ensure the pipeline is using the intended identity.
2. **Check runner permissions.** Confirm the runner can read and manage the exact resource types declared in the configuration. If RBAC administration permissions must be granted, separate that step according to the organization's access approval workflow.
3. **Initialize and plan.** Run `terraform init`, then `terraform plan`. Carefully review changes to Roles, RoleBindings, ServiceAccounts, ConfigMaps, and Secrets; pay special attention to deletions or permission expansions.
4. **Apply reviewed changes.** Run `terraform apply` according to the team's deployment workflow. For production environments, use a reviewed plan and control apply execution permissions.
5. **Verify after deployment.** Confirm resources exist in the right namespace and verify the actual permissions of the workload identity.

You can check permissions using `kubectl auth can-i`. The following example checks whether the `orders-observer` ServiceAccount is permitted to list Pods in the `orders` namespace:

```bash
kubectl auth can-i list pods \
  --as=system:serviceaccount:orders:orders-observer \
  --namespace=orders
```

A result of `yes` indicates the request is permitted under effective policy; `no` indicates the permission has not been granted or is restricted by another authorization mechanism. The user running impersonation commands must hold permission to impersonate the target subject. You can also test a sensitive action the workload should not have, such as reading Secrets:

```bash
kubectl auth can-i get secrets \
  --as=system:serviceaccount:orders:orders-observer \
  --namespace=orders
```

With the configuration in the example above, the expected result is `no`. Testing both allowed and denied actions helps detect excessive permissions.

Terraform state is also part of access control. Use an appropriate remote backend, enable encryption and state locking, restrict which users or pipelines can read state, and retain backups per policy. Do not let two pipelines modify the same state concurrently if the backend lacks locking. If resources already exist outside Terraform, determine ownership and an import procedure before bringing them under management to avoid creating duplicates or overwriting configuration controlled by another system.

When permissions change outside Terraform, a plan can detect drift if the provider can read actual state. Investigate the root cause before applying: a manual change could be an emergency fix, a change managed by another controller, or a sign of an unauthorized out-of-band action. Pick one clear management source for each resource to prevent Terraform and other tools from repeatedly overwriting each other.

## 6. Diagnosing Common Errors

| Symptom | Common Cause | How to Check |
|---|---|---|
| Cannot connect to API server or timeout | Wrong endpoint, DNS or network blocked, cluster not ready | Check endpoint, network connectivity from runner, and cluster status |
| TLS or `x509` error | Incorrect CA, untrusted certificate, or mismatched endpoint | Check CA in kubeconfig and cluster TLS configuration |
| `Unauthorized` or HTTP 401 | Missing credentials, expired token, or login mechanism not working | Check user/context and kubeconfig login plugin |
| `Forbidden` or HTTP 403 | Identity authenticated successfully but lacks required RBAC permissions | Check Role, ClusterRole, binding, namespace, resource, and verb |
| Resources created in wrong cluster or namespace | Incorrect context or namespace value | Confirm provider context and namespace references in HCL |
| Terraform repeatedly proposes permission changes | Out-of-band changes, mismatch between config and live state, or multiple tools managing | Inspect plan, change history, and resource ownership |

Do not resolve `Forbidden` errors by immediately granting `cluster-admin`. Identify the exact missing API group, resource, namespace, and verb, then add only the minimum required permission. If the error is `Unauthorized`, modifying a RoleBinding will not fix it because the identity has not authenticated successfully yet.

## 7. Integrated Scenario

An operations team deploys the `orders` application using Terraform. The pipeline needs permission to create namespaces, ConfigMaps, Secrets, ServiceAccounts, and RBAC objects in the cluster. The application only needs to read Pods and ConfigMaps in its own namespace.

An appropriate design uses two separate identities. The pipeline logs in with a machine identity granted permissions to manage the assigned resources. The application runs under the `orders-observer` ServiceAccount, bound to a Role allowing only `get`, `list`, and `watch` on Pods and ConfigMaps. The pipeline does not need to use the application's token; the application likewise does not need cluster admin permissions. Non-sensitive configuration is placed in a ConfigMap. The API key is retrieved from a secret management system and synced into a Kubernetes Secret according to environment policy.

Before applying, the team verifies the context, runner permissions, and plan. After deployment, the team confirms the workload can read Pods and ConfigMaps while being unable to read Secrets. State is stored in a remote backend with encryption, locking, and restricted access. When permissions need to change, the team updates HCL, reviews the plan, applies through the pipeline, and re-verifies both allowed and denied permissions.

## 8. Self-Check

1. Why should the identity used by the Terraform runner be separated from the application's ServiceAccount?
2. When should Role/RoleBinding be used instead of ClusterRole/ClusterRoleBinding?
3. Why is `sensitive = true` insufficient to protect a Secret value managed by Terraform?
4. How does a request returning HTTP 401 differ from HTTP 403?
5. For a workload that only needs to read Pods and ConfigMaps in a single namespace, which RBAC resources and verbs are needed? Why should permission to read Secrets not be granted?

When designing Kubernetes connectivity and access permissions with Terraform, clearly identify the target cluster, each component's identity, and the required permission scope. Managing these configurations in HCL, reviewing changes via plan/apply, and protecting state makes the deployment workflow more controllable, auditable, and safely repeatable.
