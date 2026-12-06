# The Role of the API Server and the UI, CLI, and API Interfaces

In Argo CD, `argocd-server` is the entry point for most user interactions and external integrations. The Web UI provides visual observability, the CLI supports command-line operations, and the API enables other software to interact with Argo CD. All of these interfaces go through the management, authentication, and authorization service layer of the API server in a full installation model.

The API server operates within the GitOps delivery system, while continuous reconciliation and rollout execution also involve the application controller, repository server, and Kubernetes. Understanding this boundary helps you choose the right interface and locate the right component when errors occur.

After this lesson, you will be able to:

- Distinguish the Argo CD API server from the Kubernetes API server.
- Explain how the UI, CLI, and HTTP API interact with the same system.
- Trace status inspection requests and sync requests.
- Identify the roles of TLS, tokens, SSO, and RBAC.
- Diagnose interface, protocol, and permission errors without confusing them with application reconciliation errors.

## 1. Two Different API Servers

The phrase "API server" can refer to two components at two different layers:

| Component | Common Name | Managed Objects | Example Callers |
|---|---|---|---|
| Argo CD API server | `argocd-server` | Argo CD management and operational capabilities | Web UI, `argocd` CLI, integration software |
| Kubernetes API server | `kube-apiserver` | Kubernetes resources, including Argo CD custom resources | `kubectl`, controllers, and Kubernetes clients |

An Argo CD `Application` is a custom resource stored by Kubernetes. Users can interact with an `Application` via the Argo CD API or via the Kubernetes API if they have the corresponding permissions, but the two access paths use different authorization mechanisms.

For example:

~~~sh
argocd app get orders-dev
~~~

In standard mode, the CLI sends the request to the Argo CD API server.

~~~sh
kubectl -n argocd get application orders-dev
~~~

This command sends the request to the Kubernetes API using the current kubeconfig.

Both can observe the same `Application` object, but the displayed output, how information is aggregated, and the required permissions are not identical. The fact that one command succeeds does not guarantee the other is also permitted.

### Position in the Architecture

~~~mermaid
flowchart LR
    UI["Web UI"] --> Server["Argo CD API server"]
    CLI["Standard argocd CLI"] --> Server
    Integration["HTTP API client"] --> Server
    Server --> Kube["Kubernetes API"]
    Server --> Repo["Repository server"]
    Controller["Application controller"] --> Kube
    Controller --> Repo
    Repo --> Git["Git and manifest sources"]
    Kube --> Work["Workload"]
    Kubectl["kubectl"] --> Kube
~~~

This diagram illustrates conceptual relationships and does not list every connection or component. Some data and manifest generation results are cached; not every application view operation triggers a fresh Git clone or re-reads the entire cluster.

## 2. What Does the API Server Do?

The Argo CD architecture documentation describes the API server as a gRPC/REST server serving the UI, CLI, and CI/CD systems. Its primary responsibilities include application management and status reporting, accepting application operations, managing repository/cluster credentials and connections, authentication, enforcing RBAC, and receiving/forwarding Git webhook events. [Architectural Overview](https://argo-cd.readthedocs.io/en/stable/operator-manual/architecture/)

These responsibilities can be grouped as follows.

### 2.1. Providing Management and Status Data

Users need to inspect:

- Which repository, revision, and path an `Application` pulls its configuration from.
- Which cluster and namespace are the deployment destination.
- Current sync status, health, and error conditions.
- Resources belonging to the application and diffs that need investigation.
- The most recent operation result and related information.

The API server provides query capabilities so the UI or CLI can present this data. The interface may aggregate multiple calls, so a single application page does not necessarily correspond to exactly one HTTP request.

### 2.2. Accepting Change Requests

Users can request to create or modify an `Application`, sync, delete an application, or execute supported actions within their permitted scope.

Two things must be distinguished:

1. The system has accepted a valid request.
2. All downstream work has completed and the workload is functioning properly.

A sync request may be accepted before new Pods become ready. Clients must monitor operation results and resource states according to their required conditions.

### 2.3. Authentication and Authorization

The API server identifies the caller, evaluates that identity's permissions, and decides whether the request is allowed to execute.

An account that logs in successfully might only be permitted to view applications. Permissions to view, sync, manage projects, manage repositories, view logs, or perform other actions must be configured per role.

### 2.4. Managing Integration Connections

Access configurations for Git, chart repositories, and clusters are critical inputs to the delivery system. The API server provides a management interface for them within its supported scope, while related sensitive data is managed using Kubernetes Secrets and system configuration.

An error adding a repository may lie in credentials or source connectivity. Another sync error may lie in Kubernetes permissions. Even though both surface through the UI, they belong to different parts of the path.

## 3. Boundaries with the Controller and Repository Server

The API server focuses on management interactions. Understanding a sync operation requires two additional components:

| Component | Core Question |
|---|---|
| Repository server | Given the selected source and parameters, what are the desired manifests? |
| Application controller | Where does the cluster differ from the desired state, and what needs to be done? |
| API server | What does the caller want to view or request, and are they authorized to do so? |

The repository server can generate manifests from YAML, Helm, or Kustomize according to source configuration. The application controller monitors state, compares, and coordinates synchronization. Kubernetes receives the resources, and Kubernetes controllers continue executing their work.

Therefore:

- A sync button in the UI is only the starting point of a request.
- Manifest rendering does not run inside the browser.
- Pod creation is Kubernetes' job after resources are applied.
- Closing the browser does not stop reconciliation.
- CI does not need to keep a CLI window open for auto-sync to continue operating.

If the API server or ingress fails, users may lose access to the UI/CLI/API while the controller continues reconciling, provided the controller and required dependencies remain operational. This is a consequence inferred from component separation, not a guarantee that every `argocd-server` failure leaves the rest unaffected.

Similarly, running workloads do not automatically stop just because the Argo CD management interface is unreachable. Cluster and application conditions must be evaluated separately.

## 4. Web UI: Visual Observation and Interaction

The Web UI is well suited when you need to:

- View the list of applications and spot anomalies.
- Read an `Application`'s source, destination, and settings.
- Inspect relationships between resources.
- Review diffs before deciding to sync.
- Track operations, resource states, and related errors.
- Perform authorized manual actions.

The UI's strength is placing related information close together. An on-call engineer can drill down from a `Degraded` `Application` to a `Deployment` and then to the specific `Pod` requiring investigation.

However, status colors are only a starting point. When evaluating a release, you must check the actual revision, observation timestamp, error messages, and serving behavior.

### Loading the Page Does Not Prove the System Works

You may encounter situations where the HTML page and static assets load, but API calls fail. The interface might render the page shell or login screen while failing to fetch application data.

In such cases, distinguish:

1. Can the browser load the UI content?
2. Are API calls reaching the right backend?
3. Is the identity valid?
4. Does the user have read permissions for the open scope?
5. Can the backend retrieve the required data and dependencies?

In environments using a reverse proxy or subpath, the URL configuration for the UI and API must be consistent. Redirect, path, or asset errors do not automatically mean the `Application` is broken.

## 5. CLI: Same Management Capabilities via Commands

The `argocd` CLI is suitable when users need repeatable actions, data filtering, structured output, or to embed inspection steps into scripts.

### 5.1. Connecting and Logging In

The example below uses an illustrative address and assumes the environment already has valid TLS and SSO configured:

~~~sh
argocd login argocd.example.com --sso
~~~

The CLI runs the corresponding login flow and then uses the saved context for subsequent commands. If the environment uses a local account permitted to log in, you can use:

~~~sh
argocd login argocd.example.com
~~~

Credentials are entered interactively; you do not need to hardcode passwords into scripts.

### 5.2. Inspecting an Application

~~~sh
argocd app list
argocd app get orders-dev
argocd app get orders-dev -o json
argocd app diff orders-dev
~~~

These commands let you move from an overview to detailed data and diffs. With multiple environments, verify the CLI context before running impactful operations to confirm which instance you are connected to.

Fetching JSON is better suited for scripts than parsing terminal table columns. Human-readable table layouts can change depending on display options.

### 5.3. Refresh and Sync Are Different

~~~sh
argocd app get orders-dev --refresh
~~~

This command requests refreshing application data when querying. `--hard-refresh` also involves refreshing the target manifest cache. Both should be used with an understanding of processing cost, rather than repeatedly calling hard refresh to mask a source or permission error. [argocd app get](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_app_get/)

Refresh requests re-evaluating information; sync requests bringing resources to the selected state. However, when auto-sync is enabled, re-evaluation may detect changes and trigger a sync according to policy. Therefore, refresh should not be described as a mechanism guaranteeing no downstream changes will occur.

### 5.4. Waiting for a Specific Condition

~~~sh
argocd app wait orders-dev --sync --health --timeout 180
~~~

This command illustrates waiting for an application to reach synced and healthy states within a finite timeout. You should also verify the expected revision if the source tracks a branch that continues receiving commits. [argocd app wait](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_app_wait/)

A `Healthy` status based on resource evaluation still does not replace business logic checks or service-level quality criteria.

### 5.5. Standard CLI vs. Core Mode

In standard mode, the CLI communicates with the Argo CD API server. The `--core` flag switches to using Kubernetes directly instead of the Argo CD API server path; Kubernetes permissions and context thus become the deciding factors.

This is an intentional mode, not a trick for bypassing login errors. Understand that switching the access path also changes the authentication model, authorization model, and supported operations. The CLI reference documents `--core` separately along with other connection options. [argocd Command Reference](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd/)

## 6. HTTP API: For Integration Systems

The API is appropriate when a program needs to retrieve status, display data in an internal tool, or execute an authorized operation.

In a full installation, API documentation can be viewed at `/swagger-ui` on the instance when that endpoint is enabled and accessible. Read the schema for the exact version in operation rather than guessing requests from the UI.

### 6.1. PowerShell Status Read Example

Assumptions:

- `https://argocd.example.com` is the real base URL of the environment.
- The `Application` named `orders-dev` belongs to project `orders`.
- The `ARGOCD_AUTH_TOKEN` environment variable is supplied via a proper secret management mechanism.
- The token has read permissions for this `Application`.
- The TLS certificate is trusted by the machine running the script.

~~~powershell
$argoBaseUrl = 'https://argocd.example.com'

$argoHeaders = @{
    Authorization = "Bearer $env:ARGOCD_AUTH_TOKEN"
}

$application = Invoke-RestMethod -Method Get -Uri "$argoBaseUrl/api/v1/applications/orders-dev?project=orders" -Headers $argoHeaders

[pscustomobject]@{
    Name = $application.metadata.name
    Project = $application.spec.project
    TargetRevision = $application.spec.source.targetRevision
    ComparedRevision = $application.status.sync.revision
    Sync = $application.status.sync.status
    Health = $application.status.health.status
}
~~~

This snippet targets a single-source `Application` in the standard model. For multiple sources or Applications in any namespace, use the appropriate data fields and API parameters.

Logging in with the CLI does not automatically populate the `ARGOCD_AUTH_TOKEN` environment variable for this script. How tokens are issued, stored, and revoked must be decided separately by the organization.

The API documentation describes sending a bearer token via the `Authorization` header and the project parameter of the Applications API. The session creation endpoint using username/password is for local accounts allowed to log in; SSO accounts require an authentication flow appropriate to the identity provider, rather than sending SSO passwords to the local session endpoint. [API Docs](https://argo-cd.readthedocs.io/en/stable/developer-guide/api-docs/)

### 6.2. What Does the Data Mean?

Part of the response can be illustrated as follows:

~~~json
{
  "metadata": {
    "name": "orders-dev",
    "namespace": "argocd"
  },
  "spec": {
    "project": "orders",
    "source": {
      "targetRevision": "main"
    }
  },
  "status": {
    "sync": {
      "status": "Synced",
      "revision": "<resolved-git-commit-sha>"
    },
    "health": {
      "status": "Healthy"
    }
  }
}
~~~

This is abridged data for explanation, not the full response.

- `spec.source.targetRevision` is the tracking directive, such as the `main` branch.
- `status.sync.revision` indicates the resolved revision in the comparison state.
- `status.sync.status` describes the state comparison result.
- `status.health.status` reflects the application's health evaluation.

You must not look only at `targetRevision: main` and conclude the environment is already running the latest commit. The branch can move while the system is still rendering, reconciling, or updating status.

### 6.3. Designing Integration Clients

Clients need explicit handling for:

| Scenario | Appropriate Behavior |
|---|---|
| Token expired or invalid | Refresh or reissue per identity mechanism; do not retry infinitely |
| Insufficient permissions | Report the exact scope and operation denied |
| Network timeout | Limit retries and log the interrupted request |
| Change request sent but response lost | Check state before resending |
| Operation still running | Monitor the operation and completion conditions |
| Source revision keeps changing | Compare against the specific revision the job intends to verify |

A successful HTTP response only carries meaning according to the endpoint contract. Do not treat every success status code as proof that the workload is running properly.

## 7. Status Inspection Flow and Sync Flow

### 7.1. Inspecting Status

~~~mermaid
sequenceDiagram
    participant User as UI, CLI, or API client
    participant Server as Argo CD API server
    participant State as Application data and cache
    User->>Server: Request to view orders-dev
    Server->>Server: Authenticate and check permissions
    Server->>State: Retrieve required data
    State-->>Server: Spec, status, and related info
    Server-->>User: Result or contextual error
~~~

This is a simplified flow. A diff query, log view, or refresh request may require additional interactions with other components.

The key point to remember is that data has an observation timestamp. When investigating a release, record both the revision and the timestamp rather than just screenshotting a colored status box in the UI.

### 7.2. Sync Request

~~~mermaid
sequenceDiagram
    participant User as User
    participant Server as API server
    participant Controller as Application controller
    participant Repo as Repository server
    participant Kube as Kubernetes API
    User->>Server: Request Application sync
    Server->>Server: Authenticate, RBAC, and validate request
    Server->>Kube: Record operation request
    Controller->>Kube: Watch request and state
    Controller->>Repo: Fetch manifests for selected source
    Repo-->>Controller: Manifests or generation error
    Controller->>Kube: Execute synchronization steps
    Kube-->>Controller: Result and resource state
    Controller->>Kube: Update operation status
    User->>Server: Monitor result
    Server-->>User: Operation, sync, and health
~~~

The diagram shows primary roles and does not depict every execution detail or cache interaction.

A sync can fail at different stages: permission to submit the request, manifest generation, apply rejected by admission, incomplete hook, or workload failing to meet conditions. Selecting logs and error messages matching that stage reduces investigation time.

## 8. TLS, Ingress, and gRPC

### 8.1. Why Does the UI Work While the CLI Fails?

The Web UI and CLI may traverse the same hostname while using different communication protocols. The CLI uses gRPC in standard connection mode, whereas a proxy or ingress might only be configured properly for web traffic.

The `--grpc-web` flag supports gRPC-web communication in proxy environments that do not properly support HTTP/2. With a subpath, configuring `--grpc-web-root-path` accordingly may also be required. Choosing these options must match the actual ingress and server design. [Ingress Configuration](https://argo-cd.readthedocs.io/en/stable/operator-manual/ingress/)

Example when the environment is configured for gRPC-web:

~~~sh
argocd login argocd.example.com --sso --grpc-web
~~~

This is not a mandatory command for every installation. If the root cause is DNS, certificates, tokens, or RBAC, switching protocols will not resolve that underlying cause.

### 8.2. Where Can TLS Terminate?

Possible models include:

- TLS terminates at the API server.
- TLS terminates at the ingress or gateway and connects to the backend per design.
- TLS terminates at the ingress and is re-encrypted to the backend.

Client, proxy, and server configurations must align. If one layer speaks HTTPS to a backend expecting HTTP, or vice versa, the result can be handshake errors, gateway errors, or improper redirects.

Do not infer the TLS model solely from service port numbers. Inspect the actual protocol and configuration of every layer along the path.

### 8.3. Two Flags with Different Meanings

In the CLI:

- `--insecure` skips certificate and hostname verification.
- `--plaintext` disables TLS for the client connection.

They address two different situations and alter the protection of the connection path. For production/operational systems, provide proper certificates and trust configuration.

Additionally, `--insecure` on the `argocd-server` process is a server-side setting for serving without TLS. Having the same flag name does not mean the effect is identical across two different programs.

## 9. Permissions at the API Server vs. Permissions in Kubernetes

A request can pass one permission layer and then fail at another.

For example:

1. The user has `applications, sync` permission in Argo CD.
2. The API server accepts the request.
3. The controller attempts to apply the resources.
4. Kubernetes rejects it because the controller's credentials are not allowed to create that resource.

Distinguish between:

| Layer | What Does It Protect? | Typical Error Clues to Inspect |
|---|---|---|
| Argo CD authentication | Identity of the API caller | Token, session, issuer, or SSO flow |
| Argo CD RBAC | Which Argo CD capabilities the caller can invoke | Project, Application, resource/action/object |
| AppProject and application policies | Which sources and destinations are allowed | Repository, destination, resource types |
| Kubernetes RBAC and admission | Whether cluster API operations are accepted | Forbidden, policy denial, namespace, or CRD |
| Git permissions | Who can modify trusted configuration sources | Branch permissions, review, merge, and bot permissions |

Having direct permission to write an `Application` via the Kubernetes API does not mean the user went through Argo CD RBAC. Therefore, both paths must be examined when evaluating access boundaries.

Default permissions, group mappings, and combined policies all affect effective permissions. Verify using a representative identity rather than looking at a single allow line in the configuration. [RBAC Configuration](https://argo-cd.readthedocs.io/en/stable/operator-manual/rbac/)

## 10. Is the API Server a Persistent State Store?

`Application` objects and many Argo CD configurations are represented as Kubernetes resources. Git stores declarative inputs when an organization manages configuration via GitOps. Caches and in-memory copies help the system perform efficiently, but they do not replace all durable data sources.

Therefore, when assessing the loss of an `argocd-server` Pod, distinguish:

- Whether the process accepting requests is disrupted.
- Whether Kubernetes resources and configurations still exist.
- Whether caches or other dependencies are still operating.
- Whether controllers continue working.
- Whether sessions and token signing/verification mechanisms remain valid per configuration.

Files inside the API server container should not be treated as the place to edit long-term operational configuration. Configuration must be changed via the appropriate source and management mechanism.

Argo CD Core illustrates that the GitOps engine can be deployed with a smaller set of components relying on Kubernetes API/RBAC instead of the full Argo CD API, RBAC, and OIDC stack. This is a different installation model that requires separate evaluation for UI/CLI usage and administration. [Argo CD Core](https://argo-cd.readthedocs.io/en/stable/operator-manual/core/)

## 11. Path-Based Fault Diagnosis

| Symptom | Path Segment to Check First | Useful Information |
|---|---|---|
| Hostname unreachable | Client → DNS/network/ingress | DNS, TCP connectivity, VPN, routes |
| Certificate error | TLS between layers | Certificate subject, CA, chain, and expiration |
| UI loads but data is missing | UI → API and session | Network requests, redirects, API status codes |
| UI works, CLI reports protocol error | CLI → proxy → API server | HTTP/2, gRPC-web, root path |
| Logged in but cannot see Applications | API server and permissions | Identity, groups, project, Application namespace |
| Sync rejected immediately | Permissions or operation submission conditions | Required action, policy, and error message |
| Sync accepted but apply fails | Controller → Kubernetes | Operation message, RBAC/admission/CRD |
| Many apps fail to render | Controller → repository server → source | Manifest generation logs, source connectivity, and dependencies |
| CLI can view but `kubectl` gets Forbidden | Kubernetes API and kubeconfig | Context, namespace, and Kubernetes permissions |
| API server fails while app Pods still run | Management path vs. serving path | Controller, cluster, and workload health |

HTTP status codes must be read alongside the endpoint and response body. A system may restrict disclosing an `Application`'s existence to unauthorized users; do not conclude from a status code alone that data has definitely been deleted.

### Practical Investigation Order

1. Identify which instance, hostname, context, and `Application` are being used.
2. Verify whether requests are reaching the right API server.
3. Check authentication and permissions before investigating rollout.
4. If the request succeeded, read the controller-side operation and errors.
5. Check source/rendering or Kubernetes depending on the failing stage.
6. After resolving the issue, re-verify the revision and workload results.

When collecting logs, preserve timestamps, `Application` name, operation, and error messages; redact tokens, authorization headers, and sensitive information.

## 12. Practice: Inspecting the Same Application Across Three Interfaces

Practice with an existing dev `Application` using an identity granted read/observability permissions. The exercises in this lesson do not require deploying to production.

### Part A: Web UI

Open the `Application` and record:

- `Application` name, project, and namespace.
- Repository, target revision, and source path.
- Destination cluster and namespace.
- Compared revision, sync status, and health.
- Most recent operation, if present.

### Part B: CLI

Log in to the correct instance and run:

~~~sh
argocd app get orders-dev -o json
argocd app diff orders-dev
~~~

Cross-check the data with the UI. If results differ, check observation timing, context, permissions, and whether the UI and CLI are viewing the same `Application`.

### Part C: HTTP API

Use the PowerShell snippet above with a token that has appropriate read permissions. Display only the status fields needed for comparison; do not print the token to the terminal or include it in reports.

If granted corresponding Kubernetes permissions, also inspect:

~~~sh
kubectl -n argocd get application orders-dev -o yaml
~~~

Document clearly which path uses the Argo CD API server, which path uses the Kubernetes API server, and which type of permissions applies to each.

### Part D: Tracking an Authorized Dev Change

After a dev configuration change following your team's workflow:

1. Record the expected configuration commit.
2. Observe the revision and status from the UI.
3. Use the CLI to fetch JSON and wait for the required conditions.
4. Use the API to retrieve the same data fields.
5. Verify the workload and service functionality with appropriate checks.
6. Record which stage shows the request was accepted, which stage shows resources were synchronized, and which stage proves the service meets requirements.

The practice result should explain the full path from interface to API server and on to reconciliation, while distinguishing tool access errors from application deployment errors.
