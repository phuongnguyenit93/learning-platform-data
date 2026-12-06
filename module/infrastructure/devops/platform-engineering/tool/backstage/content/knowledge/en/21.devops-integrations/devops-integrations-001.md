# Designing Annotations to Map Entities to External Tool Resources

## 1. Why Is Annotation Mapping Needed?

In the **DEVOPS_BACKSTAGE** module, the Software Catalog holds an inventory of Components, APIs, Resources, Systems, and owners. However, a service's operational lifecycle spans many other tools: source code in GitHub, pipelines in Jenkins or CircleCI, workloads in Kubernetes, code quality in SonarQube, runtime errors in Sentry, and release processes in CI/CD systems.

Users should not have to manually hunt down each resource by guessing repository, job, or project names. Backstage lets you attach metadata referencing external resources to an entity through **annotations**. The corresponding plugin reads the annotation to know which data to query or display on the entity page.

For example:

- The `payment-service` Component maps to the `acme/payment-service` repository.
- That Component maps to the Jenkins job `payments/main`.
- The Kubernetes plugin finds Deployments and Pods with labels matching the entity.
- The SonarQube plugin fetches quality metrics from the service's project key.
- The Sentry plugin displays issues belonging to the service's project.

An annotation is a mapping contract between a Catalog entity and an external resource. It helps the plugin locate the right resource; the annotation itself does not install the plugin, connect to the API, grant credentials, or guarantee that the external resource exists.

This lesson guides you through designing consistent annotations, choosing the right well-known annotations, configuring plugins/integrations, verifying relationships between entities and resources, extending internal annotations, managing changes, and troubleshooting mapping errors in DEVOPS_BACKSTAGE.

## 2. Annotations in a Catalog Entity

Annotations are key-value metadata attached to an entity under `metadata.annotations`. Both key and value are strings. Annotations are commonly used to reference external systems, provide context for plugins, or allow automation to identify entities.

Example:

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: payment-service
  description: Backend service for payment processing
  annotations:
    github.com/project-slug: acme/payment-service
    jenkins.io/job-full-name: payments/main
    sonarqube.org/project-key: payment-service
spec:
  type: service
  lifecycle: production
  owner: group:default/team-payments
~~~

The annotations in the example serve different purposes:

| Annotation | Plugin/system that can use it | Value |
| --- | --- | --- |
| `github.com/project-slug` | GitHub integrations, GitHub Actions, source links | `acme/payment-service` |
| `jenkins.io/job-full-name` | Jenkins plugin | `payments/main` |
| `sonarqube.org/project-key` | SonarQube plugin | `payment-service` |

The corresponding plugin must be installed and configured for the annotation to produce features in the UI.

### 2.1. Key Naming Rules

An annotation key has the form:

~~~text
<prefix>/<name>
~~~

Where:

- The prefix, if present, must be a valid lowercase domain.
- The name is a string of letters, digits, hyphens, underscores, or dots following Catalog rules.
- The name must not exceed 63 characters.
- The prefix has a length limit according to the descriptor format.
- `backstage.io/` is a reserved prefix for Backstage core.

Examples of valid keys:

~~~yaml
metadata:
  annotations:
    github.com/project-slug: acme/payment-service
    jenkins.io/job-full-name: payments/main
    sonarqube.org/project-key: payment-service
    platform.acme.example/deployment-ring: production
~~~

When creating custom annotations, use a domain controlled by your organization, such as `platform.acme.example/`. Do not define custom keys under `backstage.io/` because that prefix is reserved for Backstage-managed annotations.

### 2.2. Value Rules

An annotation value is always a string, even if the underlying data is an ID, slug, list, or path.

~~~yaml
metadata:
  annotations:
    platform.acme.example/change-window: "Sat 22:00-23:00 UTC"
    platform.acme.example/external-project-id: "001284"
    platform.acme.example/monitoring-scope: "payments,checkout"
~~~

Do not write values as YAML arrays or objects:

~~~yaml
# Not valid for an annotation value
metadata:
  annotations:
    platform.acme.example/pipelines:
      - build
      - deploy
~~~

If a plugin's annotation expects a comma-separated list in a single string, follow that plugin's exact format. If data requires complex structure or business relationships, consider separate entities, relations, or custom specs instead of stuffing JSON into an annotation.

## 3. How Do Annotations, Labels, Relations, and Links Differ?

Different sections of a Catalog descriptor serve different purposes:

| Mechanism | Used for | Example |
| --- | --- | --- |
| `metadata.annotations` | Referencing or providing non-identifying metadata for plugins | `github.com/project-slug` |
| `metadata.labels` | Classifying, filtering, and tagging entities | `environment: production` |
| `spec.owner` | Declaring semantic ownership in the Catalog | `group:default/team-payments` |
| Relations | Describing typed relationships between entities | `dependsOn`, `providesApi` |
| `metadata.links` | Creating navigation links for users | Dashboard, runbook, website |

Do not use annotations instead of relations. For example, if a Component depends on a Resource or consumes another API, declare the relationship in `spec` so the Catalog builds the graph. Annotations should only hold the identifiers a plugin needs to access external systems.

Do not use annotations instead of links if the goal is simply to provide a navigation button to a website. Using `metadata.links` allows the UI to understand the title/icon and render the link directly.

## 4. Architecture for Mapping Entities to DevOps Tools

A common integration flow:

~~~mermaid
flowchart TD
    YAML["catalog-info.yaml<br/>metadata.annotations"] --> CATALOG["Software Catalog"]
    CATALOG --> ENTITY["Catalog Entity"]
    ENTITY --> PLUGIN["Frontend plugin reads annotation"]
    PLUGIN --> API["Plugin backend/API"]
    API --> AUTH["Integration config + credentials"]
    AUTH --> TOOL["Git / CI / Kubernetes / Quality / Monitoring"]
    TOOL --> DATA["Repository, pipeline, workload,<br/>quality metrics, incidents"]
    DATA --> UI["Entity page: tabs, cards, status"]
~~~

Each component has a distinct responsibility:

| Component | Responsibility |
| --- | --- |
| Catalog descriptor | Stores the entity and external resource identifiers |
| Catalog backend | Ingests, validates, and serves the entity to plugins |
| Frontend plugin | Reads annotations and renders relevant information |
| Backend plugin | Calls external system APIs when needed |
| Integration config | Declares hosts, instances, and connection details |
| Credentials | Provides backend access permissions to external systems |
| External tool | Source of data for repositories, builds, deployments, or operations |

Annotations route from the entity to the resource. The backend plugin uses its own configuration and credentials to fetch data. Users do not need—and must not put—tokens into `catalog-info.yaml`.

The Catalog generally keeps identifiers and relationships at an inventory level; build statuses, deployments, alerts, or metrics that change continuously should be queried from specialized tools via plugins. Do not synchronize every log, event, or metric into entity metadata. If you need to sync a list of resources as independent Catalog entities, use an Entity Provider; if you only need to display the latest status for a Component, a plugin can read the annotation and query the external API.

### 4.1. Three Conditions for an Integration to Work

1. The entity has the annotation in the exact format expected by the plugin.
2. The frontend/backend plugin is installed and registered, or enabled via the app's feature discovery mechanism.
3. The backend has the integration config, network access, and credentials required to reach the external system.

If any of these three conditions is missing, the annotation may still appear in the Catalog, but the corresponding feature will not show up or load data.

## 5. Designing Tool-Specific Annotation Mappings

There is no single universal key for mapping every system. Each plugin defines its own annotation key and value format. Use the exact key the plugin reads; self-invented annotation names will not be automatically recognized by plugins.

### 5.1. GitHub Repository

Standard annotation:

~~~yaml
metadata:
  annotations:
    github.com/project-slug: acme/payment-service
~~~

The value is the `owner/repository` slug, corresponding to the repository path on GitHub or GitHub Enterprise. For example, `acme/payment-service` points to the `payment-service` repository under the `acme` organization/owner.

This annotation can be used by GitHub features in Backstage, including CI/CD or GitHub Actions plugins depending on which plugins are installed. It also helps plugins identify the repository associated with a Component.

Rules:

- Use the repository slug, not an arbitrary display name.
- Verify the exact owner and repository.
- For GitHub Enterprise, ensure the integration configures the correct host.
- The backend needs credentials with read access to repositories/workflows if required by the plugin.
- Never embed GitHub tokens in annotations.

The `github.com/team-slug` annotation maps a Group entity to a GitHub team:

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: Group
metadata:
  name: team-payments
  annotations:
    github.com/team-slug: acme/payments
spec:
  type: team
  children: []
~~~

The `github.com/user-login` or `github.com/user-id` annotation can link a User entity to a GitHub account. `user-id` is a global node ID that is more stable than a mutable username; use whichever matches your plugin or sign-in resolver.

### 5.2. Jenkins Job

Standard annotation:

~~~yaml
metadata:
  annotations:
    jenkins.io/job-full-name: payments/main
~~~

The value is the job path in Jenkins. For jobs inside folders, use the full path, such as `payments/main` or `folder-a/folder-b/build-service`.

If there are multiple Jenkins instances, the annotation can include the instance name and job path:

~~~yaml
metadata:
  annotations:
    jenkins.io/job-full-name: production:payments/main
~~~

The instance name must match the instance configured in the backend plugin. Do not use the legacy `jenkins.io/github-folder` annotation; well-known annotations now specify `jenkins.io/job-full-name`.

### 5.3. Kubernetes Workload

Commonly used annotations:

~~~yaml
metadata:
  annotations:
    backstage.io/kubernetes-id: payment-service
    backstage.io/kubernetes-namespace: payments
~~~

`backstage.io/kubernetes-id` is the identifier value used by the Kubernetes plugin to locate resources related to the entity. Kubernetes objects must carry the matching label:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: payment-service
  namespace: payments
  labels:
    app.kubernetes.io/name: payment-service
    backstage.io/kubernetes-id: payment-service
spec:
  selector:
    matchLabels:
      app.kubernetes.io/name: payment-service
  template:
    metadata:
      labels:
        app.kubernetes.io/name: payment-service
        backstage.io/kubernetes-id: payment-service
    spec:
      containers:
        - name: payment-service
          image: acme/payment-service:1.4.0
~~~

If the labels on the Deployment/Pod do not match the Catalog entity annotation, the Kubernetes tab may not find the workload.

You can use `backstage.io/kubernetes-label-selector` to query by Kubernetes label selector:

~~~yaml
metadata:
  annotations:
    backstage.io/kubernetes-label-selector: "app=payment-service,environment=production"
~~~

The label selector takes precedence over lookup by ID annotation/service ID. When using a selector, the labels in the query must actually exist on the Kubernetes resources.

`backstage.io/kubernetes-namespace` restricts the namespace being queried. If omitted, behavior depends on the Kubernetes plugin's service locator/config and may query across multiple configured namespaces/clusters.

If the Catalog also models clusters as Resource entities, a Component can declare `dependsOn` to express its dependency on a cluster:

~~~yaml
spec:
  type: service
  lifecycle: production
  owner: group:default/team-payments
  dependsOn:
    - resource:default/payments-cluster
~~~

Declaring the relation helps users understand which cluster the service depends on. Annotations are still used by the plugin to find the specific workload.

### 5.4. SonarQube and SonarCloud

Standard annotation:

~~~yaml
metadata:
  annotations:
    sonarqube.org/project-key: payment-service
~~~

The value is the SonarQube/SonarCloud project key, not necessarily the project display name. Retrieve the project key from the SonarQube URL or Project Settings.

If the backend configures multiple instances, some plugin/community plugin versions support an instance prefix:

~~~yaml
metadata:
  annotations:
    sonarqube.org/project-key: production/payment-service
~~~

`production` must match the instance name declared in the plugin config. When using only a single default instance, you can provide just the project key.

The backend needs the appropriate base URL and API token. The token is stored in the backend's secret configuration, not in annotations or entity metadata.

### 5.5. CircleCI

Annotation:

~~~yaml
metadata:
  annotations:
    circleci.com/project-slug: gh/acme/payment-service
~~~

The value can include the source control manager, organization, and project slug, such as `gh/acme/payment-service`. Some formats allow omitting the SCM prefix, but using the full slug is recommended to avoid incorrect inference when multiple SCM types are present.

Important note: if the same entity declares both `github.com/project-slug` and `circleci.com/project-slug`, CI/CD features may both match the entity and conflict or display unexpected data sources. Choose a primary CI/CD integration for the entity or configure plugins with explicit exclusion filters.

### 5.6. Sentry

Annotation:

~~~yaml
metadata:
  annotations:
    sentry.io/project-slug: acme/payment-service
~~~

The value is typically `[organization]/[project-slug]`. If the organization is omitted, the plugin may use `sentry.organization` from the backend configuration as the default.

This annotation enables the Sentry plugin to identify the project to fetch issue/error data. The backend still requires the Sentry base URL and a token with read access to the appropriate project.

### 5.7. Argo CD

The Backstage Community Argo CD plugin (frontend package `@backstage-community/plugin-argocd`) uses annotations to map an entity to one or more Argo CD Applications. This is a community plugin, not a built-in Catalog core feature. There are two ways to select applications; use only one of them on the same entity:

Select a single application by name:

~~~yaml
metadata:
  annotations:
    argocd/app-name: payment-service
    argocd/project-name: payments
    argocd/app-namespace: argocd
    argocd/instance-name: production-argo
~~~

Or select multiple applications by label selector:

~~~yaml
metadata:
  annotations:
    argocd/app-selector: "app.kubernetes.io/part-of=payment-platform"
    argocd/project-name: payments
    argocd/app-namespace: argocd
    argocd/instance-name: production-argo
~~~

Do not declare both `argocd/app-name` and `argocd/app-selector` on the same entity; the plugin will report an error. Use the selector when a Component needs to display multiple Argo CD Applications. You can use `argocd/instance-name` to select an instance; some versions support a comma-separated list of instances. The plugin must be installed and configured with the Argo CD endpoint/credentials and appropriate permissions.

### 5.8. GoCD

Annotation:

~~~yaml
metadata:
  annotations:
    gocd.org/pipelines: payment-build,payment-deploy
~~~

The value is a comma-separated list of pipeline names. Pipeline names are typically defined in GoCD's pipeline configuration files. Do not use a display name if the plugin requires the exact pipeline identifier.

### 5.9. Rollbar and Other Tools

Rollbar uses:

~~~yaml
metadata:
  annotations:
    rollbar.com/project-slug: acme/payment-service
~~~

Other well-known annotations:

| System | Annotation | Meaning |
| --- | --- | --- |
| Periskop | `periskop.io/service-name` | Project/service name |
| Vault | `vault.io/secrets-path` | Path to the entity's secrets in Vault |
| Code coverage | `backstage.io/code-coverage` | Controls how the plugin calculates coverage |
| TechDocs | `backstage.io/techdocs-ref` | TechDocs source location |

Only add an annotation when the corresponding plugin actually uses it. For example, `vault.io/secrets-path` is a reference path to a secret in Vault; never put secret values into the Catalog.

## 6. Combined `catalog-info.yaml` Example

A Component can map to multiple systems simultaneously:

~~~yaml
apiVersion: backstage.io/v1alpha1
kind: Component
metadata:
  name: payment-service
  namespace: default
  title: Payment Service
  description: Backend processing payment transactions
  tags:
    - java
    - spring-boot
    - payments
  annotations:
    github.com/project-slug: acme/payment-service
    jenkins.io/job-full-name: production:payments/main
    sonarqube.org/project-key: production/payment-service
    backstage.io/kubernetes-id: payment-service
    backstage.io/kubernetes-namespace: payments
    sentry.io/project-slug: acme/payment-service
    platform.acme.example/service-tier: tier-1
spec:
  type: service
  lifecycle: production
  owner: group:default/team-payments
  system: payment-platform
  providesApis:
    - api:default/payments-api
  dependsOn:
    - resource:default/payments-cluster
~~~

This is an illustrative descriptor. Only keep annotations for plugins that are installed and configured. If an entity does not use Jenkins or Sentry, omit the corresponding annotations to avoid stale metadata.

## 7. Configuring Integrations and Plugins

Annotations do not replace plugin setup. Each integration requires a frontend extension/tab or card, a backend plugin/API, and connection configuration according to the package in use.

### 7.1. GitHub

GitHub integration typically requires declaring the host in app config:

~~~yaml
integrations:
  github:
    - host: github.com
      token: ${GITHUB_TOKEN}
~~~

Tokens should be injected via environment variables or a secret manager with least-privilege permissions. For GitHub Enterprise, declare the exact host and use corresponding credentials. GitHub Actions, Pull Requests, or repository view plugins may have separate packages and backend requirements.

### 7.2. Jenkins

The Jenkins plugin needs the instance URL and credentials to read job/build data. The configured instance name must match the prefix if the annotation uses the `instanceName:job-path` format.

~~~yaml
jenkins:
  instances:
    - name: production
      baseUrl: https://jenkins.acme.example
      username: ${JENKINS_USERNAME}
      apiKey: ${JENKINS_API_KEY}
~~~

This is a general configuration example; the exact config schema depends on the Jenkins plugin version. Check the installed package's README to determine field names, authentication modes, and backend modules to register.

### 7.3. Kubernetes

The Kubernetes plugin typically requires the frontend package `@backstage/plugin-kubernetes` and backend package `@backstage/plugin-kubernetes-backend`, plus cluster configuration:

~~~yaml
kubernetes:
  serviceLocatorMethod:
    type: multiTenant
  clusters:
    - name: production
      url: https://kubernetes-api.acme.example
      authProvider: serviceAccount
      serviceAccountToken: ${KUBERNETES_SERVICE_ACCOUNT_TOKEN}
      skipTLSVerify: false
~~~

This illustrates the configuration structure; auth providers and cluster fields must match your actual deployment environment. Do not enable `skipTLSVerify` in production without a specific reason and controls.

If using `backstage.io/kubernetes-cluster` with the `singleTenant` service locator, the value must match a configured cluster name. With `multiTenant`, cluster selection is determined by the service locator and related annotations/selectors.

### 7.4. SonarQube

Example instance configuration:

~~~yaml
sonarqube:
  instances:
    - name: production
      baseUrl: https://sonarqube.acme.example
      apiKey: ${SONARQUBE_TOKEN}
~~~

The project key annotation can include the `production/` prefix if the plugin supports selecting instances by name. Actual configuration depends on the plugin version; check the README and config examples of the installed package.

### 7.5. Configurations Are Not Always Identical

Never copy configuration verbatim from one plugin version to another. Before taking an integration to production:

1. Identify the exact package/plugin and version in use.
2. Read the config schema or README for that exact version.
3. Install the required frontend and backend packages.
4. Register the backend plugin/module if required by the plugin.
5. Place credentials in a secret store.
6. Verify annotation keys/values against the plugin documentation.
7. Open the entity page and verify that data loads properly.

## 8. Creating Custom Annotations for Internal Tools

If your organization has internal build, deployment, or change management systems, you can create annotations under a domain controlled by your organization.

Example:

~~~yaml
metadata:
  annotations:
    platform.acme.example/pipeline-id: payments-release
    platform.acme.example/deployment-dashboard: production-payments
    platform.acme.example/change-service-id: CHG-001284
~~~

Key names should clearly express the domain and meaning. Values should be stable IDs or slugs that the external system's API understands.

### 8.1. Reading Annotations in a Custom Frontend Plugin

A frontend plugin can use `useEntity` to retrieve the current entity and read an annotation:

~~~tsx
import { useEntity } from '@backstage/plugin-catalog-react';

export const DeploymentCard = () => {
  const { entity } = useEntity();
  const deploymentId =
    entity.metadata.annotations?.[
      'platform.acme.example/deployment-dashboard'
    ];

  if (!deploymentId) {
    return <p>Entity is not linked to a deployment dashboard yet.</p>;
  }

  return <DeploymentStatusCard deploymentId={deploymentId} />;
};
~~~

The `DeploymentStatusCard` component belongs to the internal plugin's UI. If it needs to call an external system, call the plugin's backend API rather than calling directly from the browser with secrets.

### 8.2. Designing the Backend API

The backend plugin should:

- Accept a validated entity ref or external resource ID.
- Validate the annotation and value format.
- Use server-side credentials.
- Check the caller's permissions before returning data.
- Call the external API through a client with timeouts and bounded retries.
- Return a normalized response to the frontend.
- Log with a correlation ID without logging tokens.

Do not treat an annotation as proof that a user is authorized to access a resource. An annotation only indicates which resource is linked to an entity; authorization must still be enforced through Backstage permissions and permissions on the target system.

## 9. Choosing Annotations vs. an Entity Provider

Annotations are suited for linking an existing entity to an external resource. When you need to sync a large inventory from an external system into Catalog entities, consider an Entity Provider or Processor.

| Need | Suitable mechanism |
| --- | --- |
| A Component pointing to a GitHub repository | Annotation |
| A Component pointing to a Jenkins job | Annotation |
| A Component querying Kubernetes workloads by label | Annotation + Kubernetes labels |
| Syncing all cloud resources into Resource entities | Entity Provider |
| Syncing a list of pipelines or projects into standalone entities | Entity Provider |
| Enriching metadata during Catalog processing | Processor |
| Displaying a custom dashboard based on an external ID | Annotation + custom plugin |

The Catalog entity model should retain key concepts needed to understand software architecture. Do not turn the Catalog into a full replica of every table, log, deployment event, or metric in external systems.

## 10. Governing Annotation Mappings

When multiple teams and tools are involved, annotations must be governed like an interface contract.

### 10.1. Defining Owners and Data Sources

Each critical annotation should have:

- An owner responsible for keeping it updated.
- An external system as the source of truth.
- Valid formats and examples.
- Rules for verifying that the resource exists.
- A process for updating IDs when resources are renamed or migrated.
- A policy for handling deleted resources.

Example:

| Annotation | Owner | Source of truth | On change |
| --- | --- | --- | --- |
| `github.com/project-slug` | Repository owner | GitHub | Update after moving repository/organization |
| `jenkins.io/job-full-name` | CI owner | Jenkins | Update after changing folder/job |
| `sonarqube.org/project-key` | Code quality owner | SonarQube | Update after changing project key |
| `backstage.io/kubernetes-id` | Service/platform owner | Kubernetes manifests | Keep annotation and labels in sync |

### 10.2. Using Stable Identifiers

Prefer official project keys, repository slugs, resource IDs, or pipeline IDs used by the external system. Avoid mutable display names or abbreviations meaningful only to one individual.

If a system has multiple instances, distinguish the instance in the annotation when supported by the plugin. Never allow the same ID to point ambiguously to two different instances.

### 10.3. Avoiding Stale Annotations

Stale annotations can cause plugins to query nonexistent resources or display incorrect data:

1. When a repository, job, or project is renamed, update the Catalog descriptor in the same pull request.
2. When a resource is deleted, remove the corresponding annotation.
3. When switching instances, update the prefix and plugin config at the same time.
4. When retiring a plugin, audit annotations that no longer have a consumer.
5. Periodically check for IDs that fail to resolve.

### 10.4. Automating Validation

Annotations can be validated in CI before merging:

- Required annotations exist for the appropriate entity type.
- Values match the expected slug/ID format.
- No arbitrary URLs or credentials are included unless required by the plugin.
- Kubernetes IDs match labels in manifests.
- Jenkins instance prefixes belong to the allowlisted instances.
- Custom annotation keys do not use the reserved `backstage.io/` prefix.
- Annotations do not duplicate or conflict with other plugins.

Example internal convention:

~~~yaml
metadata:
  annotations:
    platform.acme.example/pipeline-id: payments-release
    platform.acme.example/deployment-dashboard: production-payments
~~~

You can use JSON Schema, YAML linting, or custom validation scripts. If validation needs to call external APIs to verify resource existence, run it in a pipeline with read-only credentials and handle rate limits.

## 11. Automatic vs. Human-Managed Annotations

Not all annotations should be written manually in `catalog-info.yaml`.

Some annotations are automatically added by the Catalog during processing:

| Annotation | Meaning | Should you write it manually? |
| --- | --- | --- |
| `backstage.io/managed-by-location` | Location from which the entity was ingested | No; added automatically by Catalog |
| `backstage.io/managed-by-origin-location` | Root location that led to registering the entity | No; added automatically by Catalog |
| `backstage.io/orphan` | Entity no longer has an active location/config keeping it alive | No; added automatically by Catalog |
| `backstage.io/source-location` | Location referencing the entity's source code | Can be declared when needed |
| `backstage.io/view-url` | Canonical URL to view metadata | Can be declared when needed |
| `backstage.io/edit-url` | URL to edit the metadata file | Can be declared when needed |

`backstage.io/source-location` is useful when the Catalog file is managed in a different repository from the source code. If the URL points to a folder, end it with `/` so relative path resolution works reliably.

Do not overwrite Catalog-managed annotations. If you need to customize source or edit links, use `source-location`, `view-url`, or `edit-url` with their proper semantics.

## 12. Troubleshooting Annotation Mappings

| Symptom | Common cause | How to check |
| --- | --- | --- |
| Entity page has no tab/plugin card | Frontend plugin not installed or filter does not match | Check plugin registration and entity extension filter |
| Tab appears but has no data | Missing/incorrect annotation or resource does not exist | Compare key/value with plugin docs and external system |
| Wrong GitHub repository link | Wrong owner/repository slug or wrong host | Compare repository URL and integration host |
| Jenkins cannot find job | Missing folder path or wrong instance prefix | Check `job-full-name` and instance config |
| Kubernetes cannot find workload | Annotation ID does not match resource label | Check Deployment/Pod labels and namespace |
| Kubernetes selector does not match | Wrong label selector or resource missing label | Test querying the selector directly on the cluster |
| SonarQube project does not appear | Display name used instead of project key | Get project key from URL/Project Settings |
| Sentry has no issues | Wrong organization/project slug or missing API permissions | Check annotation and backend token scope |
| CircleCI displays wrong project | Wrong project slug or unclear SCM prefix | Use full slug and check plugin config |
| Data comes from another instance | Missing or wrong instance prefix in annotation | Check instance name and config |
| Plugin returns 401/403 | Expired credential or missing scope | Check backend secret and API permissions |
| Plugin returns 404 | External resource was renamed/deleted | Update annotation or restore resource |
| Catalog entity has annotation but UI does not use it | Plugin does not read that key or plugin is not configured | Check annotation contract for the exact plugin/version |
| Custom annotation does not work | No custom plugin/backend consumer yet | Implement a consumer reading the key and calling the API |
| Annotation not saved as expected | Invalid key/value or entity modified by a processor | Inspect final entity and processing errors |
| Two plugins use CI/CD data simultaneously | Both GitHub and CircleCI annotations trigger features | Choose a primary CI/CD source or configure filters |

### 12.1. Investigation Procedure

1. Open the Catalog entity and inspect the final `metadata.annotations`.
2. Identify which annotation key the plugin expects.
3. Compare the value with the actual external resource ID.
4. Verify the frontend plugin is loaded and the entity filter matches.
5. Verify the backend plugin, integration host, and credentials.
6. Read backend logs and API response codes.
7. Verify the resource exists and the caller has read permission.
8. Update the annotation in the source of truth and refresh the Catalog location.

Inspect the final entity in the Catalog, not just the YAML file in the repository. Processors or providers may enrich or modify metadata during ingestion.

## 13. Security When Mapping External Systems

Annotations are metadata that can be viewed in the Catalog UI and read by plugins. Therefore:

- Never store API keys, passwords, bearer tokens, cookies, or private keys in annotations.
- Do not use annotations to store secret references unless the plugin is specifically designed to handle such references securely.
- Use a backend credential store/secret manager for tokens.
- Grant only the minimum read scopes required for plugins to display data.
- Enforce access control in the backend and target system.
- Do not trust arbitrary user-supplied external IDs; validate formats and allowlist instances.
- If a plugin fetches a URL from an annotation, enforce a host allowlist to prevent SSRF.
- Avoid exposing sensitive data from a backend plugin to everyone who can view the entity.
- Do not use annotations to bypass permission policies.

Insecure example:

~~~yaml
metadata:
  annotations:
    platform.acme.example/jenkins-token: ghp_example_secret
    platform.acme.example/deploy-url: https://internal.example/run?token=secret
~~~

Instead, store only the resource identifier:

~~~yaml
metadata:
  annotations:
    jenkins.io/job-full-name: production:payments/main
~~~

The token is stored in backend secret config and used by the plugin according to granted permissions.

## 14. Recommended Workflow for DEVOPS_BACKSTAGE

~~~mermaid
flowchart TD
    A["Service owner creates/updates catalog-info.yaml"] --> B["Select annotation contract"]
    B --> C["CI validates key/value and manifest labels"]
    C --> D{"Mapping valid?"}
    D -->|No| E["Fix slug, ID, namespace, or labels"]
    E --> C
    D -->|Yes| F["Pull request review"]
    F --> G["Merge descriptor"]
    G --> H["Catalog ingests and processes entity"]
    H --> I["Plugin reads annotation"]
    I --> J["Backend authenticates and calls external API"]
    J --> K["Entity page displays data"]
    K --> L["Periodically verify mapping validity"]
~~~

Role assignments:

| Role | Responsibility |
| --- | --- |
| Service owner | Maintains annotations for the service's repository, workload, and projects |
| Platform Engineering | Defines naming conventions and plugin integrations |
| CI/CD owner | Maintains job/pipeline identifiers and credentials |
| SRE/Operations | Maintains Kubernetes labels, cluster config, and monitoring mappings |
| Security | Reviews credential scopes, permissions, and external URL allowlists |

### 14.1. Implementation Checklist

- [ ] Entity has a clear owner and source of truth.
- [ ] Every annotation uses the exact key supported by its plugin.
- [ ] Values are strings and match the required format.
- [ ] Custom annotations use the organization's domain prefix.
- [ ] Catalog-managed annotations are not overwritten.
- [ ] Frontend plugin and backend plugin/module are installed.
- [ ] Integration hosts/instances are configured.
- [ ] Credentials are stored on the backend with least-privilege scope.
- [ ] Kubernetes annotations match labels on resources.
- [ ] No unexpected conflicting GitHub/CircleCI annotations exist.
- [ ] Entity page displays the correct resources.
- [ ] CI validates mappings and periodic checks detect stale annotations.
- [ ] Permissions and logs do not leak sensitive data.

## 15. Guided Lab Exercise

Map the `payment-service` Component in DEVOPS_BACKSTAGE to GitHub, Jenkins, Kubernetes, and SonarQube.

1. Create a Component entity with owner, lifecycle, and system.
2. Add `github.com/project-slug` with the exact repository slug.
3. Add `jenkins.io/job-full-name` with the full folder/job path.
4. Add `backstage.io/kubernetes-id` and namespace.
5. Attach the `backstage.io/kubernetes-id` label to the Deployment and Pod template.
6. Add `sonarqube.org/project-key` with the actual project key.
7. Install the frontend/backend plugins and configure integrations in a test environment.
8. Put tokens into secret config, not in Catalog YAML.
9. Open the entity page and verify that each plugin finds the correct resource.
10. Intentionally break a slug, job path, or Kubernetes label; observe the error and fix it.
11. Create a custom annotation `platform.acme.example/deployment-dashboard` and read it in a custom plugin.
12. Write CI validation for annotation keys/values and Kubernetes labels.
13. Change a repository/job/project ID and update the Catalog descriptor.
14. Audit for stale annotations, plugin permissions, and secret leakage.

**Expected outcome:** learners can design clear annotation contracts, map a Catalog entity to the right resources across DevOps tools, configure required plugins/integrations, build a custom annotation consumer, and maintain secure mappings in DEVOPS_BACKSTAGE.

## References

- [Backstage – Descriptor Format of Catalog Entities](https://backstage.io/docs/features/software-catalog/descriptor-format/)
- [Backstage – Well-known Annotations](https://backstage.io/docs/features/software-catalog/well-known-annotations/)
- [Backstage – Creating the Catalog Graph](https://backstage.io/docs/features/software-catalog/creating-the-catalog-graph/)
- [Backstage – Extending the Catalog Model](https://backstage.io/docs/features/software-catalog/extending-the-model/)
- [Backstage – External Integrations](https://backstage.io/docs/features/software-catalog/external-integrations/)
- [Backstage – Kubernetes Configuration](https://backstage.io/docs/features/kubernetes/configuration/)
- [Backstage – Kubernetes Installation](https://backstage.io/docs/features/kubernetes/installation/)
- [Backstage Community – SonarQube Plugin](https://github.com/backstage/community-plugins/tree/main/workspaces/sonarqube)
- [Backstage Community – Jenkins Plugin](https://github.com/backstage/community-plugins/tree/main/workspaces/jenkins)
- [Backstage Community – Argo CD Plugin](https://github.com/backstage/community-plugins/tree/main/workspaces/argocd)
