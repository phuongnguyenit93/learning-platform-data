# Configuring Annotations, Credentials, and Endpoints per Plugin Documentation

## 1. Plugin Configuration Is an Integration Contract

In the **DEVOPS_BACKSTAGE** module, the plugin ecosystem connects the Software Catalog to Git, CI/CD, Kubernetes, code quality, GitOps, monitoring, and internal tools. A plugin typically requires three groups of information:

1. **Annotations or entity metadata** to identify which external resources belong to the currently open Component/API/Resource.
2. **Endpoint and instance configuration** so the backend knows which system to query, on which host, and via which API path.
3. **Credentials and authentication strategy** so the backend or user has access to the appropriate scope of data.

These three groups are related but do not substitute for one another. A Component with a valid GitHub annotation still cannot load data if the backend lacks a GitHub integration or the token cannot read the repository. Similarly, configuring a Jenkins endpoint and API key will not help the plugin find the right job if the `jenkins.io/job-full-name` annotation is wrong.

This lesson walks through configuring plugins using the documentation for the exact package/version, distinguishing frontend and backend plugins, annotation contracts, endpoints, integrations, credentials, multi-instance setups, configuration validation, and troubleshooting. Examples use GitHub, Jenkins, Kubernetes, SonarQube, and Argo CD in the DEVOPS_BACKSTAGE context.

## 2. Before Configuring: Identify the Plugin and Version

Backstage includes core plugins, community plugins, and organization-developed plugins. They can differ in stability, package names, configuration, and registration methods.

Do not start by copying an arbitrary `app-config.yaml`. First determine:

| Question | What to find |
| --- | --- |
| What capability does the plugin serve? | Entity tab/card, backend API, catalog ingestion, action, or processor |
| Which packages must be installed? | Frontend, backend, backend module, React helper, or common package |
| Which system does the plugin target? | Legacy frontend, new frontend system, legacy backend, or new backend system |
| Which annotations are read? | Exact key, value format, entity kind, and display conditions |
| Which endpoints are called? | Base URL, API URL, public URL, instance name, and path |
| Which authentication is supported? | Token, API key, username/password, GitHub App, OAuth/OIDC, or service account |
| Which permissions are checked? | Read, create, update, delete, or action-specific permissions |
| Does configuration have a schema? | Field names, data types, required/optional, and secret visibility |

### 2.1. Read the Exact Documentation for the Package

For each plugin:

1. Identify the package name in the registry/workspace.
2. Read the README and configuration schema for that exact package.
3. Check the installed version in the application's `package.json` and lockfile.
4. Cross-check the documentation for the corresponding tag/release, especially for community plugins.
5. Review separate installation instructions for frontend and backend.
6. Find the annotation contract and Catalog entity examples.
7. Check any backend modules or extension points that must be registered.
8. Run config validation after finishing.

The `main` branch of a community repository may describe APIs newer than the package you have installed. If the current README mentions a renamed field or a move to alpha/new frontend system, follow the documentation for your installed release instead of guessing.

### 2.2. Distinguish Frontend and Backend Plugins

| Component | Responsibility |
| --- | --- |
| Frontend plugin | Renders entity tabs/cards, calls Backstage backend APIs |
| Backend plugin | Connects to external endpoints, authenticates, fetches data, and normalizes responses |
| Backend module | Extends an existing backend plugin via an extension point |
| Common/React package | Shares types, API clients, or helpers across plugins |
| Catalog annotation | Supplies the external resource ID the plugin uses for lookups |
| Integration | Configures how Backstage reads/publishes data through shared providers |

Some plugins require only a frontend, while others require both frontend and backend. Do not install a backend package just because an entity tab exists, and do not assume installing a frontend package will automatically connect to an external tool.

### 2.3. New Frontend System vs. Legacy Frontend

Newer plugins may support feature discovery or be registered in the `features` array. Legacy plugins typically require importing components and wiring them into `EntityPage.tsx`.

New frontend system example:

~~~tsx
import { createApp } from '@backstage/frontend-defaults';
import argocdPlugin, {
  argocdTranslationsModule,
} from '@backstage-community/plugin-argocd';

export const app = createApp({
  features: [
    argocdPlugin,
    argocdTranslationsModule,
  ],
});
~~~

Legacy frontend system typically attaches components to `EntityPage`:

~~~tsx
import {
  EntityLayout,
  EntitySwitch,
} from '@backstage/plugin-catalog';
import {
  EntityJenkinsContent,
  isJenkinsAvailable,
} from '@backstage-community/plugin-jenkins';

const serviceEntityPage = (
  <EntityLayout>
    <EntityLayout.Route path="/ci-cd" title="CI/CD">
      <EntitySwitch>
        <EntitySwitch.Case if={isJenkinsAvailable}>
          <EntityJenkinsContent />
        </EntitySwitch.Case>
      </EntitySwitch>
    </EntityLayout.Route>
  </EntityLayout>
);
~~~

These illustrate two integration approaches for two different frontend systems. Do not mix alpha imports, legacy wiring, feature discovery, and component registration unless the plugin's README requires it.

## 3. Configuration Layers and Endpoints in Backstage

Backstage uses YAML configuration merged across multiple files and environments. A plugin can only read values permitted by the appropriate schema and config visibility.

### 3.1. Common Configuration Files

| File | Purpose |
| --- | --- |
| `app-config.yaml` | Shared base configuration |
| `app-config.local.yaml` | Local overrides, typically uncommitted |
| `app-config.production.yaml` | Production environment overrides |
| `app-config.production.local.yaml` | Local production overrides if used by deployment |

You can select an environment with `BACKSTAGE_ENV`. For example, `BACKSTAGE_ENV=staging` loads the base configuration and the staging file in the order defined by Backstage. Local overrides take precedence over their corresponding environment files.

Never place real tokens into committed config files. For local development, `app-config.local.yaml` should be excluded from version control; for production, pull secrets from a secret manager or deployment environment injection.

### 3.2. Three URL Types to Distinguish

| Configuration | Meaning |
| --- | --- |
| `app.baseUrl` | URL the browser uses to open the Backstage frontend |
| `backend.baseUrl` | URL the frontend and clients use to call the Backstage backend |
| Plugin `baseUrl`/`url` | Endpoint of an external system such as Jenkins, SonarQube, Argo CD, or Kubernetes API |

Example:

~~~yaml
app:
  baseUrl: https://portal.acme.example

backend:
  baseUrl: https://portal-api.acme.example

jenkins:
  baseUrl: https://jenkins.acme.example

sonarqube:
  baseUrl: https://sonarqube.acme.example
~~~

`app.baseUrl` and `backend.baseUrl` are not the endpoints of Jenkins or SonarQube. Each plugin's endpoint is configured under the dedicated key defined by that package.

### 3.3. Integration Config vs. Plugin Config

`integrations` holds shared provider configuration for capabilities like reading repositories, publishing source code, or handling locations. For instance, a GitHub integration can be shared by Catalog, Scaffolder, and other plugins.

~~~yaml
integrations:
  github:
    - host: github.com
      token: ${GITHUB_TOKEN}
~~~

Plugin config holds plugin-specific settings, typically including endpoints, instances, authentication, and query limits:

~~~yaml
jenkins:
  instances:
    - name: production
      baseUrl: https://jenkins.acme.example
      username: ${JENKINS_USERNAME}
      apiKey: ${JENKINS_API_KEY}
~~~

Do not place every endpoint/token under `integrations`. Use the exact root key required by the plugin's README/schema.

### 3.4. Frontend Visibility and Backend-Only Secrets

Backstage configuration schemas mark which values are allowed to be exposed to the frontend. By default, backend-only plugin configuration is not sent to the browser.

Credentials, API keys, private keys, service account tokens, and passwords must remain backend-only. Never enable frontend visibility for secrets. The frontend should only receive public URLs or data authorized and normalized by the backend.

### 3.5. Environment Variables and Secret Injection

Example using environment variables:

~~~yaml
sonarqube:
  apiKey: ${SONARQUBE_TOKEN}

argocd:
  appLocatorMethods:
    - type: config
      instances:
        - name: production
          url: https://argocd.acme.example
          token: ${ARGOCD_PROD_TOKEN}
~~~

Backstage also supports loading configuration values from sources such as `$env` or `$file`, depending on the config loader and deployment. For production, prefer a secret manager, Kubernetes Secrets, or the deployment platform's secret injection. Never write secrets into logs, pipeline outputs, or generated catalog descriptors.

## 4. Endpoints, Hosts, and Networking

Endpoints must be evaluated from the perspective of the process calling them. If the Backstage backend runs in Kubernetes, `localhost` refers to the backend's own container/pod, not the developer's laptop or the Jenkins host.

### 4.1. Endpoint Checklist

- Use URLs with an explicit scheme, typically HTTPS in production.
- Hostnames must resolve from the backend runtime.
- Ports and paths must match the product's API base URL.
- If an endpoint sits behind a reverse proxy, check path prefixes and rewrite rules.
- TLS certificates must be trusted by the backend.
- Firewalls/network policies must allow outbound connections.
- DNS, proxies, and service meshes must not misroute traffic.
- Never accept arbitrary endpoints from Catalog annotations unless the plugin enforces an allowlist.

### 4.2. Internal Endpoints vs. User-Facing Endpoints

Some plugins support two URLs:

- An internal URL called by the backend to fetch data.
- A public URL used by the browser to open detail pages in the external system.

For example, the SonarQube plugin can support `baseUrl` for the backend and `externalBaseUrl` for displayed links. This is useful when the backend reaches a private host while developers access SonarQube via a public domain.

~~~yaml
sonarqube:
  baseUrl: https://sonarqube-internal.acme.example
  externalBaseUrl: https://sonarqube.acme.example
  apiKey: ${SONARQUBE_TOKEN}
~~~

Only use `externalBaseUrl` if your installed plugin/version supports it. Do not invent the same field name for other plugins.

### 4.3. TLS, CORS, and Proxies

The frontend typically calls the Backstage backend, while the backend calls external APIs. Thus, most credentials stay on the backend and the browser does not need to contact Jenkins/Kubernetes/SonarQube directly.

- Keep TLS verification enabled; install required CA certificates in the backend runtime when using an internal CA.
- CORS must permit only the appropriate frontend origin, never wildcards with credentials.
- If using a reverse proxy, configure `app.baseUrl`, `backend.baseUrl`, forwarded headers, and path routing consistently.
- Do not use a proxy to mask an incorrect endpoint or bypass TLS verification.
- When a plugin allows URL overrides from entities, restrict them via an allowlist/regex; if no control exists, do not allow Catalog entities to dictate connection hosts.

## 5. Annotations Must Match Plugin Configuration

Annotations are external resource identifiers, not endpoints or credentials. Plugins usually perform exact key/value lookups.

Example:

~~~yaml
metadata:
  annotations:
    github.com/project-slug: acme/payment-service
    jenkins.io/job-full-name: production:payments/main
    sonarqube.org/project-key: production/payment-service
    backstage.io/kubernetes-id: payment-service
    backstage.io/kubernetes-namespace: payments
    argocd/instance-name: production
    argocd/app-name: payment-service
~~~

| Plugin | Annotation | Value must match |
| --- | --- | --- |
| GitHub | `github.com/project-slug` | `owner/repository` |
| Jenkins | `jenkins.io/job-full-name` | `instance:folder/job` or `folder/job` |
| SonarQube | `sonarqube.org/project-key` | `instance/project-key` or default project key |
| Kubernetes | `backstage.io/kubernetes-id` | Label on Kubernetes resources |
| Kubernetes | `backstage.io/kubernetes-namespace` | Namespace containing the workload |
| Argo CD | `argocd/app-name` or `argocd/app-selector` | Application name or label selector |
| Argo CD | `argocd/instance-name` | Instance name in backend config |

Never place API tokens or passwords in annotations. If a key/value is not read by a plugin, the Catalog may still store the annotation, yet the plugin will ignore it.

## 6. GitHub Integration: Hosts, API Endpoints, and Credentials

Backstage's GitHub integration is declared under `integrations.github`. This supports shared capabilities such as reading repositories/locations and publishing data.

### 6.1. GitHub.com

~~~yaml
integrations:
  github:
    - host: github.com
      token: ${GITHUB_TOKEN}
~~~

For public repositories, some operations may work anonymously. For private repositories or organization data, the token must hold appropriate permissions.

### 6.2. GitHub Enterprise

~~~yaml
integrations:
  github:
    - host: ghe.acme.example
      apiBaseUrl: https://ghe.acme.example/api/v3
      rawBaseUrl: https://ghe.acme.example/raw
      token: ${GHE_TOKEN}
~~~

`apiBaseUrl` and `rawBaseUrl` are endpoints matching how GitHub Enterprise is deployed. Do not assume every enterprise instance uses the same paths; verify the instance's API and raw content URLs.

### 6.3. Token Scopes and GitHub Apps

Required permissions depend on usage:

| Need | Typical permissions needed |
| --- | --- |
| Read private repositories | `repo` or equivalent GitHub App permissions |
| Read organization/team data | `read:org`, `read:user`, `user:email` per use case |
| Scaffolder publish repo/workflow | `repo`, plus `workflow` if templates create GitHub Actions workflows |

For large organizations, a GitHub App typically provides cleaner permission models and better rate limits than personal tokens. GitHub App credentials include App ID, client ID/secret, private key, and installation context; credential files must stay out of version control.

Example configuring an included GitHub App credential file:

~~~yaml
integrations:
  github:
    - host: github.com
      apps:
        - $include: ./secrets/github-app-credentials.yaml
~~~

The included file contains sensitive information, must be mounted/injected securely into the backend runtime, and must not be committed to the repository. For GitHub Enterprise, the host and API endpoints in the integration must point to the exact instance.

### 6.4. GitHub Integration Is Different from GitHub Sign-In

Two configurations are often confused:

- `integrations.github`: used by the backend to read/publish GitHub content.
- `auth.providers.github`: configures the sign-in/OAuth provider so users can log into Backstage.

Adding a token to `integrations.github` does not enable a GitHub login button. Conversely, enabling GitHub sign-in does not grant Catalog/Scaffolder permission to read all private repositories.

### 6.5. Repository Annotation

~~~yaml
metadata:
  annotations:
    github.com/project-slug: acme/payment-service
~~~

The slug must match the actual owner and repository. When using GitHub Enterprise, the integration host must also match the host in the repository URL.

## 7. Jenkins Plugin: Job Paths, Instances, and API Keys

The Jenkins community plugin has separate frontend and backend packages. The backend plugin locates instances/jobs and calls the Jenkins API; the frontend plugin displays build/run data.

Community documentation currently marks the Jenkins backend/frontend plugins as Alpha. Before production deployment, check the installed release, API stability, and upgrade path of the packages; do not assume community plugins carry the same stability guarantees as core plugins.

### 7.1. Installing the Backend Plugin

~~~bash
yarn --cwd packages/backend add @backstage-community/plugin-jenkins-backend
~~~

In `packages/backend/src/index.ts` of the new backend system:

~~~ts
import { createBackend } from '@backstage/backend-defaults';

const backend = createBackend();
backend.add(import('@backstage-community/plugin-jenkins-backend'));
backend.start();
~~~

### 7.2. Configuring a Single Jenkins Instance

~~~yaml
jenkins:
  baseUrl: https://jenkins.acme.example
  username: backstage-bot
  apiKey: ${JENKINS_API_KEY}
  projectCountLimit: 100
~~~

`baseUrl` is the Jenkins root URL reachable from the backend. Use a dedicated username/service account for Backstage and an API key/token scoped to reading the required jobs/builds.

### 7.3. Configuring Multiple Instances

~~~yaml
jenkins:
  instances:
    - name: default
      baseUrl: https://jenkins.acme.example
      username: backstage-bot
      apiKey: ${JENKINS_PROD_API_KEY}
      projectCountLimit: 100
    - name: staging
      baseUrl: https://jenkins-staging.acme.example
      username: backstage-bot
      apiKey: ${JENKINS_STAGING_API_KEY}
      projectCountLimit: 100
~~~

Annotation:

~~~yaml
metadata:
  annotations:
    jenkins.io/job-full-name: staging:payments/main
~~~

Without an instance prefix, the plugin may use the default instance. The folder/job path must match the exact name in Jenkins; for example, `payments/main` corresponds to folder `payments` containing job `main`.

### 7.4. Frontend Plugin

Install the frontend package:

~~~bash
yarn --cwd packages/app add @backstage-community/plugin-jenkins
~~~

In a legacy `EntityPage`, add `EntityJenkinsContent` to the CI/CD route and the nearest card if needed. In the new frontend system, check package exports/feature discovery for your exact version. The frontend package does not hold Jenkins API keys; the backend retains credentials and returns processed data.

### 7.5. Overriding Base URL from Entities

Some versions of the Jenkins plugin support the `jenkins.io/override-base-url` annotation and `allowedBaseUrlOverrideRegex`. This is a sensitive capability because entity metadata can influence which host the backend connects to.

Enable this only when multiple Jenkins endpoints legitimately share credentials, and restrict the regex to controlled domains. Never allow arbitrary URLs or hosts entered by untrusted Catalog contributors.

## 8. Kubernetes Plugin: Cluster Endpoints, Locators, and Auth

The Kubernetes integration consists of two parts:

- `@backstage/plugin-kubernetes`: displays deployments/pods/resources on the frontend.
- `@backstage/plugin-kubernetes-backend`: backend that connects to clusters and fetches data.

The backend requires API server endpoints, a cluster locator, a service locator, and an authentication strategy.

Install both packages:

~~~bash
yarn --cwd packages/app add @backstage/plugin-kubernetes
yarn --cwd packages/backend add @backstage/plugin-kubernetes-backend
~~~

Register the backend plugin in the new backend:

~~~ts
backend.add(import('@backstage/plugin-kubernetes-backend'));
~~~

### 8.1. Static Cluster Configuration

Example using the `config` cluster locator:

~~~yaml
kubernetes:
  serviceLocatorMethod:
    type: multiTenant
  clusterLocatorMethods:
    - type: config
      clusters:
        - name: production
          title: Production Kubernetes
          url: https://k8s-api.acme.example
          authProvider: serviceAccount
          skipTLSVerify: false
          skipMetricsLookup: false
          serviceAccountToken: ${K8S_PRODUCTION_TOKEN}
~~~

Key fields:

| Field | Meaning |
| --- | --- |
| `name` | Unique cluster identifier in configuration |
| `url` | Kubernetes API server endpoint |
| `authProvider` | Authentication mechanism for the cluster |
| `serviceAccountToken` | Token for the `serviceAccount` auth provider |
| `skipTLSVerify` | Whether to skip TLS verification; should default to `false` |
| `skipMetricsLookup` | Skip querying CPU/memory metrics if needed |
| `title` | Friendly display name |

### 8.2. Choosing a Service Locator

| Type | How a Component's clusters are determined |
| --- | --- |
| `multiTenant` | Assumes the Component may run across all configured clusters |
| `singleTenant` | Component runs on a single cluster chosen via config/annotation |
| `catalogRelation` | Relies on a `dependsOn` relation to a Resource representing the cluster |

Do not choose `multiTenant` solely for convenience. If a service only runs in a production cluster and a staging cluster, model the relation or pick the appropriate locator so data is not mixed.

### 8.3. Choosing a Cluster Locator

Common locators:

- `config`: declare clusters directly in app config.
- `catalog`: fetch clusters from Resource entities of type `kubernetes-cluster`.
- `gke`: discover GKE clusters in a Google Cloud project.
- `localKubectlProxy`: used for local development.
- Custom supplier: integrate an internal cluster management system.

With the `catalog` locator, cluster Resource entities require annotations such as `kubernetes.io/api-server`, `kubernetes.io/api-server-certificate-authority`, and `kubernetes.io/auth-provider`. Components pulling data from that cluster need a `dependsOn` relation to the Resource.

Never put service account tokens in Catalog annotations. Catalog entities are returned via the Catalog API; storing tokens there can leak credentials. The `catalog` locator provides no way to pass `serviceAccountToken` from an entity.

With the `catalog` locator, Backstage currently validates API server URLs under a security policy: endpoints must use HTTPS and must not point to private, link-local, loopback, or cloud metadata addresses. URLs failing validation are skipped and the backend logs a warning. Only enable exceptions for trusted hostnames in local development using the dangerous configuration described in plugin docs; never enable this exception in production.

### 8.4. Authentication Providers

Supported providers depend on cluster/provider and runtime:

| Provider | Usage |
| --- | --- |
| `aws` | IAM credentials/assume role for EKS |
| `azure` | Azure identity for AKS |
| `google` | Google user credentials for GKE |
| `googleServiceAccount` | Google Cloud service account/ADC |
| `oidc` | OIDC token provider configured in Backstage auth |
| `serviceAccount` | Kubernetes service account token or in-cluster client |
| `localKubectlProxy` | Local development |

Distinguish server-side providers from client-side providers. With server-side providers, Backstage users can see the same dataset that the backend service account is allowed to read. With client-side providers, each user authenticates to the cluster using their own identity; unauthorized users will not see resources.

### 8.5. RBAC and TLS

Service accounts should hold a Role/ClusterRole with read-only permissions to the resources being displayed, such as Deployments, Pods, Services, ReplicaSets, Events, and metrics if enabled. Never grant `cluster-admin` just to enable the Kubernetes tab.

Keep TLS verification enabled. If clusters use a private CA, install the CA properly. Never use `skipTLSVerify: true` to work around certificate errors in production.

### 8.6. Mapping Components to Workloads

Component:

~~~yaml
metadata:
  annotations:
    backstage.io/kubernetes-id: payment-service
    backstage.io/kubernetes-namespace: payments
~~~

Deployments and Pod templates must carry the label:

~~~yaml
metadata:
  labels:
    backstage.io/kubernetes-id: payment-service
~~~

If using `backstage.io/kubernetes-label-selector`, the selector must match actual labels on resources. Catalog annotations and Kubernetes labels are two sides of the same mapping contract.

## 9. SonarQube Plugin: Project Keys, Tokens, and External URLs

The SonarQube community plugin consists of frontend and backend packages. The backend reads metrics/quality data; the frontend renders cards and related entities.

### 9.1. Installing Packages

Backend:

~~~bash
yarn --cwd packages/backend add @backstage-community/plugin-sonarqube-backend
~~~

Register in the new backend:

~~~ts
backend.add(import('@backstage-community/plugin-sonarqube-backend'));
~~~

Frontend:

~~~bash
yarn --cwd packages/app add @backstage-community/plugin-sonarqube @backstage-community/plugin-sonarqube-react
~~~

In the legacy frontend, add `EntitySonarQubeCard` to `EntityPage`. In the new frontend, the plugin can be enabled via feature discovery or alpha exports per the README of your installed version.

### 9.2. Single Instance

~~~yaml
sonarqube:
  baseUrl: https://sonarqube.acme.example
  apiKey: ${SONARQUBE_TOKEN}
  authType: Bearer
~~~

`baseUrl` is the endpoint called by the backend. The current community plugin README states that `authType` defaults to `Basic` and can be set to `Bearer`. Verify the default for your installed version before changing authentication mode.

Annotation:

~~~yaml
metadata:
  annotations:
    sonarqube.org/project-key: payment-service
~~~

The value is the project key, not the project's display name.

### 9.3. Multiple Instances

~~~yaml
sonarqube:
  instances:
    - name: default
      baseUrl: https://sonarqube.acme.example
      apiKey: ${SONARQUBE_PROD_TOKEN}
    - name: staging
      baseUrl: https://sonarqube-staging.acme.example
      apiKey: ${SONARQUBE_STAGING_TOKEN}
~~~

Annotation:

~~~yaml
metadata:
  annotations:
    sonarqube.org/project-key: staging/payment-service
~~~

The part before `/` is the instance name, and the part after is the project key. If the instance prefix is omitted, the plugin uses the configured default instance.

### 9.4. Internal URL and External URL

When the backend can only reach an internal host while browsers need public links, current plugin versions may support:

~~~yaml
sonarqube:
  baseUrl: https://sonarqube-internal.acme.example
  externalBaseUrl: https://sonarqube.acme.example
  apiKey: ${SONARQUBE_TOKEN}
~~~

Verify this field in the README/schema for your exact version before using it.

## 10. Argo CD Plugin: Instance URLs, Tokens, and Application Selectors

The Argo CD plugin is a community plugin. The frontend displays deployment lifecycle/summary; the backend calls the Argo CD API.

### 10.1. Installing Backend and Frontend

Backend:

~~~bash
yarn --cwd packages/backend add @backstage-community/plugin-argocd-backend
~~~

In the new backend:

~~~ts
backend.add(import('@backstage-community/plugin-argocd-backend'));
~~~

Frontend:

~~~bash
yarn workspace app add @backstage-community/plugin-argocd
~~~

In the new frontend system, the current README instructs adding the plugin and translation module to `features`. In the legacy frontend, use legacy exports and wire Argo CD components into `EntityPage`. Entity tabs are only shown to users with the `argocd.view.read` permission; configure permission policies for groups permitted to view deployment data.

### 10.2. Single Instance and Token

~~~yaml
argocd:
  appLocatorMethods:
    - type: config
      instances:
        - name: production
          url: https://argocd.acme.example
          token: ${ARGOCD_PRODUCTION_TOKEN}
~~~

Per-instance access tokens are recommended by the plugin README. The plugin also supports username/password at the instance level or as default credentials:

~~~yaml
argocd:
  username: ${ARGOCD_USERNAME}
  password: ${ARGOCD_PASSWORD}
  appLocatorMethods:
    - type: config
      instances:
        - name: staging
          url: https://argocd-staging.acme.example
          username: ${ARGOCD_STAGING_USERNAME}
          password: ${ARGOCD_STAGING_PASSWORD}
~~~

Never declare real tokens or passwords in the repository. Use dedicated tokens, minimal scopes, and a rotation procedure.

### 10.3. Multiple Instances

~~~yaml
argocd:
  appLocatorMethods:
    - type: config
      instances:
        - name: production
          url: https://argocd-prod.acme.example
          token: ${ARGOCD_PROD_TOKEN}
        - name: staging
          url: https://argocd-staging.acme.example
          token: ${ARGOCD_STAGING_TOKEN}
~~~

Entities can select an instance:

~~~yaml
metadata:
  annotations:
    argocd/instance-name: production
    argocd/app-name: payment-service
    argocd/project-name: payments
~~~

If you need to display multiple applications for one entity, use `argocd/app-selector`:

~~~yaml
metadata:
  annotations:
    argocd/instance-name: production
    argocd/app-selector: "app.kubernetes.io/part-of=payment-platform"
    argocd/project-name: payments
~~~

Do not declare both `argocd/app-name` and `argocd/app-selector` on the same entity. `argocd/app-name` fits a one-to-one mapping; the selector fits when a Component corresponds to multiple applications.

Some versions of the Argo CD plugin only display entity tabs to users holding the `argocd.view.read` permission. If tabs do not appear, check the permission policy alongside annotations and backend endpoints.

## 11. Credential Lifecycle and Least Privilege

Each plugin should use dedicated credentials. Avoid sharing a single administrative token across GitHub, Jenkins, Kubernetes, and SonarQube.

### 11.1. Credential Matrix

| System | Credential | Permissions to grant |
| --- | --- | --- |
| GitHub | GitHub App or PAT/token | Only repository/org data needed by Backstage |
| Jenkins | Service account + API token | Read job/build metadata; never grant admin |
| Kubernetes | Service account, cloud identity, or OIDC | Read required resources/metrics |
| SonarQube | Appropriate project/global token | Read project analysis/quality metrics |
| Argo CD | Project-scoped token if feasible | Read applications/project data to display |

### 11.2. Secret Management Rules

- Store secrets in a secret manager or inject them into the backend runtime.
- Use environment variable placeholders in YAML instead of literal secrets.
- Never commit `app-config.local.yaml` containing tokens.
- Never put secrets in `metadata.annotations`, `spec`, `labels`, template outputs, or frontend config.
- Never log `Authorization` headers, API keys, passwords, or tokens.
- Maintain a rotation schedule and revocation process when personnel or service accounts change.
- Use separate credentials for staging and production.
- Monitor provider expiration and rate limits.

### 11.3. Rotating Credentials

Recommended procedure:

1. Create a new credential with equivalent least-privilege permissions.
2. Update the backend secret manager/environment.
3. Deploy/restart the backend per environment procedures.
4. Verify API calls and the plugin UI.
5. Revoke the old credential after confirmation.
6. Record the owner, rotation date, and next expiration date.

Never rotate credentials by changing tokens in Catalog annotations; the Catalog only holds external resource identifiers.

## 12. Endpoint Security and Permissions

Plugin backends typically act as an application-wide service account. This means Backstage users may see any data the backend credential can read unless the plugin applies separate permissions or user-scoped access.

Before enabling a plugin:

- Identify which data is visible to anyone viewing an entity.
- Check Backstage permission policies and plugin-specific permissions.
- If user-specific access is required, use the appropriate auth flow instead of a global credential.
- Restrict outbound network traffic to required hosts.
- Never let entity metadata dictate arbitrary endpoints.
- Check for SSRF risks if a plugin supports URL overrides.
- Keep TLS verification enabled and validate certificates.
- Use official API endpoints, avoiding unsupported internal endpoints.
- Configure rate limiting/caching if supported by the plugin.

### 12.1. Do Not Confuse Integrations with User Authorization

Integration credentials answer: What data can the Backstage backend read from the provider?

Backstage permissions answer: Which actions or views is the current user allowed to access in the portal?

These two layers must be designed together. Having a backend token does not mean every user should be allowed to read everything that token can access.

## 13. Validating Configuration Before Running

Backstage aggregates configuration schemas from installed packages. Use the CLI to catch misspelled fields, missing required properties, or invalid data types:

~~~bash
yarn backstage-cli config:check
~~~

Some workspaces expose commands through package scripts; check existing scripts if CLI commands are invoked differently in your project.

Additional checks:

1. Packages are present in the right workspace (`packages/app` or `packages/backend`).
2. Backend plugins/modules are added with `backend.add(...)`.
3. Frontend plugins are registered via feature discovery or `EntityPage`.
4. Root config keys and field names match the schema.
5. Environment variables are present in the backend runtime.
6. Endpoints resolve DNS and are reachable from the backend.
7. TLS certificates are trusted.
8. Credentials are valid and hold sufficient scopes.
9. Annotations match external IDs.
10. The entity page renders the plugin and expected data.

Do not test internal endpoints solely from your laptop if Backstage runs in a different container/cluster. Test from the same network namespace or runtime equivalent to the backend.

## 14. Environment-by-Environment Plugin Rollout Flow

~~~mermaid
flowchart TD
    A["Select plugin and version"] --> B["Read README/config schema"]
    B --> C["Install frontend/backend packages"]
    C --> D["Register plugin/module"]
    D --> E["Declare endpoints and instances"]
    E --> F["Inject credentials from secret store"]
    F --> G["Add annotations to test entity"]
    G --> H["Run config:check"]
    H --> I{"Config valid?"}
    I -->|No| J["Fix field, type, or secret"]
    J --> H
    I -->|Yes| K["Start backend and frontend"]
    K --> L["Verify endpoint, permissions, and entity tab"]
    L --> M{"Data accurate?"}
    M -->|No| N["Inspect logs, HTTP status, and mapping"]
    N --> E
    M -->|Yes| O["Expand to staging/production"]
~~~

### 14.1. Local Development

- Use sandbox instances or test tenants.
- Use read-scoped, short-lived credentials.
- Use an ignored `app-config.local.yaml`.
- Expose local endpoints only when needed.
- Never use production admin tokens to test plugins.

### 14.2. Staging

- Use dedicated staging endpoints.
- Use dedicated credentials and service accounts.
- Test with representative entities/components.
- Verify permissions, networking, TLS, and rate limits.
- Practice credential rotation and backend restarts.

### 14.3. Production

- Use a secret manager and rotation workflow.
- Enable TLS verification.
- Restrict egress/network policies.
- Use least-privilege service accounts.
- Monitor plugin errors, latency, rate limits, and credential expiration.
- Document an owner and incident procedure for each integration.

## 15. Troubleshooting

| Symptom | Common cause | Resolution |
| --- | --- | --- |
| Plugin tab/card does not appear | Frontend package uninstalled or unregistered | Check feature discovery, `EntityPage`, and entity filters |
| Tab appears but is empty | Missing/incorrect annotation | Compare annotation key/value against plugin README |
| Backend reports invalid config key | Config copied from another version | Check config schema for exact package/version |
| Backend fails to start | Missing required field or empty environment variable | Run `config:check`, inspect runtime env |
| HTTP 401 | Invalid or expired token/password | Check secret injection and authentication type |
| HTTP 403 | Credential lacks permissions or user lacks plugin permission | Check provider scopes, Backstage permissions, and RBAC |
| HTTP 404 | Wrong base URL/path or nonexistent resource ID | Check endpoint and annotations |
| `ECONNREFUSED` | Backend cannot reach host/port | Check DNS, network policies, services, and ports |
| TLS certificate error | CA untrusted or wrong endpoint certificate | Install proper CA; keep TLS verification enabled |
| Frontend opens link to wrong host | Missing external/public URL or misconfigured reverse proxy | Check plugin external URL and app/backend base URLs |
| Jenkins cannot find job | Wrong full folder path or instance prefix | Check `jenkins.io/job-full-name` |
| Kubernetes shows no workloads | Mismatched locator/service locator or labels | Check cluster config, `dependsOn`, namespaces, and labels |
| SonarQube shows no project | Using project display name instead of project key | Retrieve project key from SonarQube |
| Argo CD shows no application | Wrong instance or app name/selector | Check `argocd/instance-name` and selector annotations |
| Some instances work, others fail | Per-instance credentials/CA/endpoints differ | Inspect each instance independently |
| Data gets rate-limited | Shared token or excessive requests | Use GitHub App, caching, query limits, and dedicated credentials |
| Secret not updated after deploy | Backend hasn't reloaded config or deployment secret wasn't updated | Restart/redeploy per procedure and verify runtime environment |

### 15.1. Layered Fault Inspection

1. **Catalog layer:** does the entity carry the annotation in its final entity state?
2. **Frontend layer:** is the plugin mounted and do visibility predicates match?
3. **Backstage backend layer:** did the route/plugin/module start cleanly?
4. **Configuration layer:** are endpoints, instances, and config schemas valid?
5. **Network layer:** can the backend resolve DNS, connect to the port, and trust TLS?
6. **Authentication layer:** are tokens/username/password valid?
7. **Authorization layer:** do both the provider and Backstage permissions allow reads?
8. **External resource layer:** does the repository/job/project/cluster/application exist?

Checking layer by layer separates mapping mistakes from endpoint, credential, or permission issues.

## 16. Pre-Release Integration Checklist

### Packages and Versions

- [ ] Identified plugin, frontend/backend packages, and versions.
- [ ] Read version-matched README/config schema.
- [ ] Identified new/legacy frontend and backend systems.
- [ ] Installed all packages and registered modules/plugins.

### Annotations and Endpoints

- [ ] Annotation keys match plugin documentation.
- [ ] Values point to existing external resources.
- [ ] Instance names match between annotations and config.
- [ ] Base URL is the proper API endpoint, not confused with a portal URL.
- [ ] Internal URLs and display URLs are separated if supported by the plugin.
- [ ] Endpoints have DNS/network/TLS reachability from the backend.

### Credentials and Permissions

- [ ] Secrets are injected from a secret store/environment.
- [ ] No secrets appear in Catalog YAML or frontend config.
- [ ] Credentials hold least-privilege permissions.
- [ ] Backstage permission policies are properly configured.
- [ ] Owners, expiration dates, and rotate/revoke workflows exist.
- [ ] Entities cannot arbitrarily dictate connection URLs.

### Validation and Operations

- [ ] `yarn backstage-cli config:check` passes.
- [ ] Backend logs show no config/module errors.
- [ ] Frontend tabs/cards render properly.
- [ ] Plugin reads the right resources and displays accurate data.
- [ ] HTTP 401/403/404 and network errors have been tested.
- [ ] Dashboards/logs/alerts cover critical integration failures.
- [ ] Troubleshooting docs and accountable owners are in place.

## 17. Guided Practice

Integrate GitHub, Jenkins, Kubernetes, SonarQube, and Argo CD for the `payment-service` Component in DEVOPS_BACKSTAGE.

1. Select plugin versions and read the corresponding READMEs/config schemas.
2. Install frontend/backend packages for each plugin.
3. Register backend plugins/modules in `packages/backend/src/index.ts`.
4. Add frontend plugins to the feature list or `EntityPage` per your frontend system.
5. Configure the GitHub integration with host and token/App credentials holding only required permissions.
6. Configure Jenkins endpoints, instances, and API keys.
7. Configure Kubernetes cluster locators, service locators, auth providers, and read-only RBAC.
8. Configure SonarQube base URL, project key, auth type, and token.
9. Configure Argo CD endpoints, instance names, and access tokens.
10. Add corresponding annotations to `catalog-info.yaml`.
11. Inject all credentials via environment variables/secret manager.
12. Run config schema validation and start the backend.
13. Verify DNS/TLS/networking from the backend runtime.
14. Open the entity page and verify each plugin reads the right resource.
15. Test expired tokens, wrong project keys, wrong job paths, and mismatched Kubernetes labels to practice troubleshooting.
16. Rotate one credential in staging and verify the plugin recovers.
17. Test permissions to confirm unauthorized users cannot view sensitive data.

**Expected outcome:** learners can read version-specific documentation, configure annotations/endpoints/credentials according to each plugin's contract, distinguish frontend and backend setups, verify connectivity from the actual runtime, and operate integrations securely in DEVOPS_BACKSTAGE.

## References

- [Backstage – Static Configuration](https://backstage.io/docs/conf/)
- [Backstage – Writing Configuration Files](https://backstage.io/docs/conf/writing/)
- [Backstage – Integrations](https://backstage.io/docs/integrations/)
- [Backstage – GitHub Integration](https://backstage.io/docs/integrations/github/locations/)
- [Backstage – GitHub Apps](https://backstage.io/docs/integrations/github/github-apps/)
- [Backstage – Kubernetes Configuration](https://backstage.io/docs/features/kubernetes/configuration/)
- [Backstage – Kubernetes Authentication](https://backstage.io/docs/features/kubernetes/authentication/)
- [Backstage Community – Jenkins Backend Plugin](https://github.com/backstage/community-plugins/tree/main/workspaces/jenkins/plugins/jenkins-backend)
- [Backstage Community – Jenkins Frontend Plugin](https://github.com/backstage/community-plugins/tree/main/workspaces/jenkins/plugins/jenkins)
- [Backstage Community – SonarQube Backend Plugin](https://github.com/backstage/community-plugins/tree/main/workspaces/sonarqube/plugins/sonarqube-backend)
- [Backstage Community – SonarQube Frontend Plugin](https://github.com/backstage/community-plugins/tree/main/workspaces/sonarqube/plugins/sonarqube)
- [Backstage Community – Argo CD Backend Plugin](https://github.com/backstage/community-plugins/tree/main/workspaces/argocd/plugins/argocd-backend)
- [Backstage Community – Argo CD Frontend Plugin](https://github.com/backstage/community-plugins/tree/main/workspaces/argocd/plugins/argocd)
