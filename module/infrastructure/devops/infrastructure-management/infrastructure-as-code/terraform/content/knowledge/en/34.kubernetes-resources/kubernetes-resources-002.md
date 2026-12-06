# Choosing the Right Provider to Manage Kubernetes or External Services

Terraform manages infrastructure by describing the desired state in configuration files. To communicate with each platform, Terraform uses **providers**: plugins that understand the APIs, resource types, and authentication workflows of that platform. In a Terraform module, choosing the right provider determines which objects can be managed, how Terraform reads actual state, and how changes are sent to the system.

This module focuses on managing infrastructure with Terraform and HCL, from providers, resources, and modules to plan/apply workflows and the dependency graph. When working with Kubernetes or external services, you must clearly identify which provider is responsible for each resource layer, configure secure access permissions, and control provider versions so changes are repeatable.

## 1. What Does a Provider Do in Terraform?

A provider is the bridge between Terraform and a platform or API. A provider offers three main categories of capabilities:

- **Resource** describes an object Terraform can create, read, update, or delete, such as a namespace, deployment, repository, or DNS record.
- **Data source** queries information about an already existing object so other configurations can use it. A data source does not take lifecycle ownership of that object.
- **Provider configuration** defines how to connect to the platform, such as endpoint, cluster context, region, account, and authentication mechanism.

The two configuration parts often go together but serve different purposes:

| Component | Role | Example |
| --- | --- | --- |
| `required_providers` in the `terraform` block | Declares which source provider to use and constrains versions | `hashicorp/kubernetes`, `hashicorp/helm` |
| `provider` block | Configures connection and identity for the provider to call the API | kubeconfig, context, or token |
| `resource` block | Declares an object whose lifecycle Terraform manages | `kubernetes_namespace_v1`, `helm_release` |
| `data` block | Reads information from an existing object | Pre-created namespace or account information |

The local provider name on the left in `required_providers` is used in HCL configuration. The provider source in the `source` attribute identifies the publisher and provider name on the Terraform Registry. For example, the local name `kubernetes` maps to `hashicorp/kubernetes`.

## 2. Choosing a Provider Based on the Objects to Manage

You should not choose a provider based solely on the platform name. Start with the question: which objects need to be managed by Terraform, and which API is the source of truth for those objects?

| Need | Typically Suitable Provider | Management Scope |
| --- | --- | --- |
| Directly managing Kubernetes objects | Kubernetes provider | Namespaces, Deployments, Services, ConfigMaps, Ingresses, and other Kubernetes objects supported by the provider |
| Installing applications packaged as Helm charts | Helm provider | Lifecycle of a Helm release, configuration values, and chart version |
| Creating clusters and cloud infrastructure resources | Corresponding cloud provider | Networks, virtual machines, cloud-managed Kubernetes clusters, and foundational services |
| Managing APIs of SaaS services or external systems | Provider published or maintained by the service vendor | Repositories, DNS, access policies, monitoring, or service-specific resources |

For example, when deploying an application on a Kubernetes cluster running in the cloud, you may need a cloud provider to create the network and cluster, the Kubernetes provider to create namespaces and deployments, and the Helm provider to install a chart. Each provider manages a different layer of objects.

Typical relationship diagram:

```mermaid
flowchart TD
    A[Cloud provider] --> B[Kubernetes cluster]
    B --> C[Kubernetes provider]
    B --> D[Helm provider]
    C --> E[Namespace, Deployment, Service]
    D --> F[Helm release]
    G[External service provider] --> H[DNS, repository, or SaaS resources]
```

Before deciding, check the following criteria:

1. **API coverage:** Does the provider have resources and data sources for the exact objects you need to manage? Does it support the important attributes and the API version currently in use?
2. **Source and maintenance level:** Does the provider have a clear release source, documentation, version history, and sufficiently reliable bug-handling process?
3. **Authentication:** Does the provider support workload identity, the platform's login mechanism, or token issuance suitable for the environment where Terraform runs?
4. **Lifecycle and state:** Can the resource stably read back actual state? How does the provider handle import, updates, and deletion?
5. **Compatibility:** Is the provider version compatible with the Terraform version, API server, charts, or services currently in use?
6. **Ownership boundaries:** Is another tool managing the same object? Each object should have one clear lifecycle owner so tools do not overwrite each other.

For Kubernetes, the Kubernetes provider fits when you want to describe individual objects in HCL. The Helm provider fits when the deployment unit is a chart that already packages multiple resources. If a chart already manages a Deployment and Service, you should not simultaneously declare those objects as standalone Kubernetes resources in Terraform unless a clear ownership handoff has been designed.

## 3. Declaring and Configuring the Kubernetes Provider

Declaring providers in the `terraform` block tells Terraform where to download plugins and which versions are permitted. The following example uses the Kubernetes provider and Helm provider in the 2.x version family:

```hcl
terraform {
  required_version = ">= 1.5.0"

  required_providers {
    kubernetes = {
      source  = "hashicorp/kubernetes"
      version = "~> 2.0"
    }

    helm = {
      source  = "hashicorp/helm"
      version = "~> 2.0"
    }
  }
}

variable "kubeconfig_path" {
  type        = string
  description = "Path to the kubeconfig provided to the Terraform process"
}

variable "kube_context" {
  type        = string
  description = "Context of the cluster to manage"
}

provider "kubernetes" {
  config_path    = var.kubeconfig_path
  config_context = var.kube_context
}

provider "helm" {
  kubernetes {
    config_path    = var.kubeconfig_path
    config_context = var.kube_context
  }
}
```

In this example, `~> 2.0` allows compatible versions within the 2.x branch according to Terraform's version constraint rules. Version constraints should reflect versions tested in the project. For systems with high reproducibility requirements, control constraint changes and commit the `.terraform.lock.hcl` file so initializations use the same locked provider selections.

When running `terraform init`, Terraform downloads the required providers and records the selected versions in the lock file. Only run `terraform init -upgrade` when intentionally upgrading and ready to inspect changes in a plan. Avoid overly broad version constraints without a corresponding testing process.

A kubeconfig allows a Kubernetes client to identify the cluster, user, and context. Context helps select the right cluster when one kubeconfig contains multiple environments. In CI/CD, the kubeconfig path can be generated temporarily from the pipeline's identity or a credential-issuing system. Do not commit kubeconfigs containing credentials to a repository, and do not place tokens directly into source code.

## 4. Managing Kubernetes Objects with Resources

The Kubernetes provider offers resources with version suffixes, such as `kubernetes_namespace_v1` and `kubernetes_deployment_v1`. The suffix helps configuration explicitly show the API version group supported by the resource.

The following example creates a namespace and a Deployment inside that namespace:

```hcl
resource "kubernetes_namespace_v1" "payments" {
  metadata {
    name = "payments"

    labels = {
      "managed-by" = "terraform"
    }
  }
}

resource "kubernetes_deployment_v1" "api" {
  metadata {
    name      = "api"
    namespace = kubernetes_namespace_v1.payments.metadata[0].name

    labels = {
      app = "api"
    }
  }

  spec {
    replicas = 2

    selector {
      match_labels = {
        app = "api"
      }
    }

    template {
      metadata {
        labels = {
          app = "api"
        }
      }

      spec {
        container {
          name  = "api"
          image = "nginx:1.27"

          port {
            container_port = 80
          }
        }
      }
    }
  }
}
```

The Deployment's `namespace` attribute references the output of the namespace resource. This reference creates a dependency edge in the Terraform graph: the namespace is created before the Deployment, and Terraform can determine the reverse order for deletion. Writing references this way also avoids repeating the namespace name in multiple places.

When you need to read an existing object, use a data source if the provider supports it. For example, you can read the metadata of a system namespace to use its name or labels in other configurations. A data source does not mean Terraform will create or delete that namespace. Before using one, verify the data source syntax in the documentation for the exact locked provider version.

The provider only manages fields that are declared or returned by the API in the manner supported by the provider. Some fields are auto-populated, normalized, or modified by Kubernetes when admission controllers run. Therefore, inspect the plan carefully if the provider proposes repeated changes on system-controlled fields. Only use `ignore_changes` for fields whose owner and reason for ignoring drift are clearly defined.

## 5. Using the Helm Provider for Packaged Applications

A Helm chart typically contains multiple manifests and allows configuring the application using values. When you want to manage a chart's lifecycle as a single unit, the Helm provider and the `helm_release` resource are usually more suitable than splitting every manifest into separate resources.

```hcl
resource "helm_release" "metrics_server" {
  name       = "metrics-server"
  repository = "https://kubernetes-sigs.github.io/metrics-server/"
  chart      = "metrics-server"
  namespace  = "kube-system"

  # In a real environment, pin a tested chart version.
  values = [
    yamlencode({
      replicas = 1
    })
  ]
}
```

The Helm provider uses the nested `kubernetes` configuration to connect to the cluster. The `helm_release` resource represents a Helm release; the chart may create Deployments, Services, ServiceAccounts, and many other objects. Terraform tracks the release through the Helm provider, so avoid re-declaring objects owned by the chart using the Kubernetes provider.

Pin the chart version and inspect values before applying. Charts can change resource names, selectors, security defaults, or values structure between versions. A plan that only shows a release change does not mean every change inside the chart is immediately obvious; review the values diff, chart version, and chart release notes.

## 6. Managing Services Outside Kubernetes

Providers are not limited to Kubernetes. Many external services offer providers so Terraform can manage resources through their own APIs. For example, the GitHub provider can manage repositories, access permissions, and certain organization settings.

The standalone example below illustrates how to declare the GitHub provider. In a real project, merge this declaration into the existing `required_providers` block rather than creating duplicate blocks:

```hcl
terraform {
  required_providers {
    github = {
      source  = "integrations/github"
      version = "~> 6.0"
    }
  }
}

variable "github_token" {
  type        = string
  sensitive   = true
  description = "Token granted appropriate permissions for Terraform to manage repositories"
}

variable "github_owner" {
  type        = string
  description = "Organization or account owning the repository"
}

provider "github" {
  token = var.github_token
  owner = var.github_owner
}

resource "github_repository" "platform_docs" {
  name        = "platform-docs"
  description = "Platform operations documentation"
  visibility  = "private"
}
```

This example shows that the same configuration pattern applies to external APIs: declare the provider source, constrain the version, supply an identity, and create the corresponding resources. Before using a specific provider, check the source name, authentication attributes, and resource schema in that version's documentation; different providers may use different attribute names or token mechanisms.

When a change spans multiple systems, divide boundaries by ownership. For instance, Terraform might create a DNS record with a DNS provider and deploy the application with the Kubernetes provider. Creating DNS does not automatically guarantee the application is ready to receive traffic; add endpoint verification or health checks appropriate to the architecture.

## 7. Using Multiple Provider Configurations with `alias`

A single default provider configuration may not suffice when managing multiple clusters, accounts, or regions. Terraform allows declaring multiple configurations for the same provider using the `alias` attribute.

```hcl
provider "kubernetes" {
  alias          = "production"
  config_path    = var.production_kubeconfig_path
  config_context = var.production_kube_context
}

resource "kubernetes_namespace_v1" "platform" {
  provider = kubernetes.production

  metadata {
    name = "platform"
  }
}
```

The `provider` attribute on a resource specifies which configuration will perform the operation. This is useful when a single repository manages staging and production environments, or when a module deploys workloads onto an externally selected cluster.

When calling a child module, you can pass configured providers via the `providers` attribute:

```hcl
module "production_workloads" {
  source = "./modules/workloads"

  providers = {
    kubernetes = kubernetes.production
  }
}
```

The child module must declare its corresponding provider requirements and use the local name passed in. If a module only receives its provider from the caller, it should not construct a separate authentication configuration inside the module. This makes it clear where the target cluster is decided and improves module reusability.

When only aliased configurations are declared, Terraform may synthesize a default configuration with no configuration attributes. A resource that does not specify an alias will use that default configuration and may fail to connect. Therefore, verify that every resource and module uses the intended provider alias.

## 8. Handling Dependencies Between the Cluster and Kubernetes Resources

A common scenario is using a cloud provider to create a cluster, then using the Kubernetes provider to deploy workloads. These two layers have operational dependencies:

1. The cloud provider creates the network, identity, and cluster.
2. The cluster finishes initializing, the API endpoint is reachable, and the deployment identity has appropriate permissions.
3. The Kubernetes provider connects to the cluster to create namespaces, workloads, and services.
4. The Helm provider installs charts once the cluster is ready and required namespaces exist.

Provider configurations typically require connection details right when Terraform plans and initializes operations. If the cluster does not yet exist or the endpoint is not ready, merely adding `depends_on` to a Kubernetes resource does not always solve the provider connection issue.

For critical environments, separate cluster creation and workload deployment into distinct root modules or states, with clear outputs such as endpoint, certificate authority, and necessary identity details. The pipeline executes the cluster creation stage first, verifies the cluster is operational, and only then runs Terraform for workloads. This also limits the plan scope and access permissions of each stage.

If two resources have a dependency that Terraform cannot infer from attribute references, you can use `depends_on` to declare ordering. Only add explicit dependencies when there is a real operational reason; overly broad dependencies make the graph harder to understand and reduce parallelism.

## 9. Protecting Credentials and State

A provider requires an identity with permission to access the API. Grant least-privilege permissions tailored to what Terraform does, separate identities across environments, and prefer short-lived authentication mechanisms or workload identities supported by the platform.

Practical guidelines:

- Retrieve tokens or credentials from environment variables, a secret manager, or CI/CD identity mechanisms. Do not write secrets into HCL files, committed variable files, or commands visible in logs.
- Mark sensitive variables with `sensitive = true` so Terraform suppresses displaying the value in certain outputs. This attribute does not encrypt or remove the value from state.
- Use a remote backend with encryption at rest, control read/write permissions, enable state locking if supported by the backend, and restrict who can access state.
- Treat state as sensitive data. Kubernetes Secret resources or attributes returned by an API can expose sensitive data in state, even when outputs are marked sensitive.
- Consider using a dedicated secret management system and a mechanism to sync secrets into the cluster. Only pass secret values directly through Terraform when you clearly understand where they are stored, who has access, and their retention period.
- Do not share production kubeconfigs or tokens across users and pipelines unnecessarily. Explicitly record the identity, cluster, and target environment in the deployment workflow.

The `github_token` example above is marked sensitive to limit display in plans and logs. However, the token must still be passed from a secure secret source and state must still be protected. Do not treat `sensitive` as a substitute for secret management.

## 10. Working Workflow with Providers

A controlled workflow helps detect authentication errors, wrong clusters, or unexpected changes before impacting the system:

1. **Identify objects and owners.** List the objects to manage, the APIs that create them, and the tools currently managing them. Choose one provider responsible for each lifecycle.
2. **Inspect the provider.** Confirm the release source, resources/data sources, compatible Terraform version, authentication method, and API limits.
3. **Declare versions.** Set source and version constraints in `required_providers`; run `terraform init` to create or update the lock file per the project's process.
4. **Configure identity and connection target.** Confirm the account, region, cluster context, namespace, and permissions of the identity running Terraform.
5. **Format and validate configuration.** Run `terraform fmt -check` and `terraform validate` in code check workflows.
6. **Review the plan.** Run `terraform plan`, inspecting resources created, updated, replaced, or destroyed. Confirm all changes belong to the right environment and provider.
7. **Apply under control.** Only apply plans reviewed and approved by responsible team members per team process.
8. **Verify post-deployment state.** Re-read state with Terraform and verify objects via platform tools, such as the Kubernetes API or the external service interface.
9. **Manage existing objects.** If you need to bring an existing object into Terraform, follow the import workflow appropriate to the resource and Terraform version, then reconcile the configuration with actual state before applying.
10. **Upgrade on schedule.** When changing provider or chart versions, read release notes, update the lock file intentionally, generate a plan, and test in an appropriate environment.

Never run a plan using one kubeconfig and apply with a different context. The same resource address in state could point to different clusters depending on provider configuration. Therefore, pin and record the target environment in the pipeline, and avoid altering provider aliases between apply runs.

## 11. Common Errors and Troubleshooting

| Symptom | Common Cause | How to Check and Resolve |
| --- | --- | --- |
| Provider fails to download or is not found | Wrong source, incompatible version constraint, or unreachable registry | Check `required_providers`, lock file, network, and release source |
| Kubernetes API returns authentication error | Expired kubeconfig, wrong context, or identity lacks permissions | Verify context, token issuance mechanism, and pipeline identity RBAC |
| Resource created in the wrong cluster | Provider alias or context variable pointing to the wrong environment | Cross-check the provider attached to the resource, context, and endpoint before planning |
| Plan repeatedly proposes unnecessary changes | API server normalizes values, a controller modifies fields, or provider handles defaults differently | Inspect the detailed diff, determine field ownership, and check provider documentation |
| Helm release fails to install | Wrong repository/chart/version, missing namespace, or cluster not ready | Check chart details, access permissions, namespace, and API server status |
| External provider returns limit or permission error | Token lacks scope, expired, or API applies rate limiting | Narrow permissions appropriately, re-issue identity per process, and adjust operation rate |
| Deleting a resource impacts workloads | Terraform owns a critical object or chart is being replaced | Read the plan, check dependency relationships, and apply protection policies before applying |

When encountering errors, classify them first: plugin download error, provider configuration error, authentication error, API/schema error, or dependency error. Proper classification prevents modifying resources when the actual issue lies in connectivity or identity.

## 12. Practical Scenario

A platform team needs to deploy a payments application to a production cluster and create a repository containing operational documentation/configuration. The team decides:

- The cloud team has created the cluster and manages the cluster lifecycle using the cloud provider.
- The Terraform workload stack uses the Kubernetes provider to create the namespace and Deployment.
- A monitoring chart is installed using the Helm provider.
- The GitHub provider creates a dedicated repository for operational documentation.

Before writing HCL, the team builds an ownership table:

| Object | Provider | Lifecycle Owner |
| --- | --- | --- |
| Production cluster | Cloud provider | Cloud infrastructure stack |
| Application Namespace and Deployment | Kubernetes provider | Workload stack |
| Monitoring chart release | Helm provider | Workload stack |
| Operational documentation repository | GitHub provider | Repository stack |

The team configures separate identities for the production pipeline and the repository pipeline. The workload stack only runs after cluster health checks pass. Resources created by the Helm chart must not be re-declared as standalone Kubernetes resources. State is stored in a backend with access controls and locking.

When reviewing the plan, operators must verify that the Kubernetes provider points to the production context, the Deployment only changes replica count or image as requested, the Helm release uses the tested chart version, and the GitHub provider only modifies repositories within the specified organization. After apply, the team verifies the Deployment rollout, Helm release status, and repository access permissions.

If an existing Deployment needs to move from manual management to Terraform, the team must identify the resource address, import the object according to provider instructions, and compare the HCL configuration against current state. Importing only brings the object into state; it does not automatically generate exact configuration and does not guarantee the next plan will make zero changes to the object. Only apply after the plan has been thoroughly reviewed.

## 13. Self-Check Questions

1. What two distinct tasks do `required_providers` and the `provider` block solve?
2. Under what circumstances is the Kubernetes provider more suitable than the Helm provider, and vice versa?
3. Why should the cluster creation stage be separated from the workload deployment stage in certain architectures?
4. When using provider aliases for multiple clusters, which attribute on a resource specifies the provider configuration to use?
5. Why is `sensitive = true` insufficient to protect a token or Kubernetes Secret?
6. If a Helm chart creates a Deployment, what can happen if Terraform simultaneously manages that Deployment with the Kubernetes provider?

When answering, connect each provider choice to the managed objects, access identity, state, and change workflow. A sound configuration enables reviewers to determine which APIs Terraform will call, which environment will be impacted, and who is responsible for the lifecycle of each object.
