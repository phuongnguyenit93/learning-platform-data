# Roles of Developers, Platform Teams, and Operators

Argo CD automatically reconciles Kubernetes applications with desired configuration, yet humans must still decide which configuration is acceptable, who may change it, and who is accountable when a service has problems. A system can sync very quickly and still be difficult to operate if teams do not know the boundaries of their responsibilities.

In the **Overview** section of the Argo CD module, this lesson focuses on collaboration among developers, platform teams, and operators. Concepts like Application, ApplicationSet, Helm/Kustomize, RBAC, drift, rollback, and upgrades are placed in the context of each role's daily work.

After this lesson, you will be able to:

- Identify owners of application behavior, the delivery platform, and incident response.
- Distinguish technical permissions, approval authority, and accountability for outcomes.
- Design handoffs from Git changes to deployment and service verification.
- Assign handling of drift, rollbacks, access incidents, and Argo CD upgrades.
- Write a responsibility agreement concrete enough for daily operations.

## 1. Roles Are Sets of Responsibilities

The three roles in this lesson do not necessarily correspond to three separate departments:

- **Developers or application teams** own the service and understand the behavior it must provide.
- **Platform teams** build, standardize, and maintain application delivery capabilities using Argo CD and supporting infrastructure.
- **Operators** monitor operations, coordinate operationally impactful changes, and drive recovery during incidents.

A product team may both develop and operate on-call for its service. In a small organization, one person might wear all three hats. What still matters is identifying which responsibility they are exercising, under which permissions, and with what evidence.

The assignments below are **illustrative organizational models**, not mandatory Argo CD rules. Each organization should adapt them to its capabilities, scale, and change-control requirements.

### Three Questions to Audit a Responsibility Split

| Question | What to determine |
|---|---|
| Who understands the right behavior to achieve? | Application behavior, readiness conditions, compatibility, and serving requirements |
| Who maintains the capability to execute? | Argo CD, access permissions, configuration sources, clusters, and supporting tooling |
| Who decides and monitors when risk arises? | Change approvers, incident coordinators, and recovery verifiers |

If the only answer is "DevOps does it," the assignment is insufficient to know who fixes a broken readiness probe, who rotates Git credentials, and who signs off on a rollback outcome.

## 2. What Do Developers Own?

### 2.1. Application Behavior and Operability

The application team understands whether a code change keeps the service working properly. This responsibility continues after the image is built:

- Define ports, startup commands, configuration variables, and required dependencies.
- Design startup, readiness, and liveness probes suited to the application.
- Propose requests/limits grounded in understanding and measurement.
- Provide logs, metrics, and functional verification methods.
- Explain compatibility of new versions with data and related services.
- Maintain troubleshooting guides for service-specific failures.

For instance, if a readiness probe returns success before the application connects to a mandatory dependency, Argo CD may see resource conditions looking fine while users still hit errors. The platform team can supply probe templates; the application team must still verify that those templates accurately express service readiness.

### 2.2. Application Configuration Changes Within Delegated Scope

Developers can propose changes to Helm values, Kustomize overlays, or service manifests via pull requests. Changes should explain:

1. Why the change is needed.
2. Which environments are affected.
3. Which artifacts and configurations will run.
4. How to verify after deployment.
5. How to revert or mitigate if errors occur.

Permission to propose does not imply permission to self-approve every change. A team may self-serve in dev, whereas changes to namespaces, access policies, or shared resources require different reviewers.

The application team also needs to know where configuration is generated from. If an Application is created by an ApplicationSet, editing a field directly on the Application may only create a temporary change before the controller overwrites it. Lasting proposals must go into the appropriate template or source data.

### 2.3. Handoff Evidence

A solid handoff may include:

| Information | Example content |
|---|---|
| Version | Source commit and full image digest |
| Deployment change | Configuration pull request and target environment |
| Verification results | Pipeline, integration tests, and relevant quality gates |
| Compatibility | Any migrations, schema changes, or dependencies needing coordination |
| Validation | Business operations, metrics, or logs to observe |
| Recovery | Previous artifact and conditions to reuse it safely |
| Contacts | Service owning team and on-call support rotation |

This information helps recipients evaluate a release decision without guessing from an image name or a single "CI green" line.

## 3. What Does the Platform Team Own?

### 3.1. Application Delivery Capability

The platform team builds a reliable path for multiple application teams to use Argo CD:

- Install, configure, and maintain Argo CD components.
- Manage identity integration, RBAC, and AppProject scopes.
- Set up repository and cluster access per the chosen model.
- Provide Application/ApplicationSet structures and config organization conventions.
- Standardize Helm/Kustomize rendering and configuration validation.
- Monitor the health of the GitOps system itself.
- Prepare backups, recovery procedures, and upgrade plans.

The practical goal is enabling application teams to deploy within designed guardrails while allowing the platform team to manage changes affecting multiple services.

A good Application template makes repository, revision, path, project, destination, and sync policy easy to read. If users must directly edit platform infrastructure to swap a service image, the self-service experience is missing part of its handoff.

### 3.2. Permitted Scope

AppProject allows restricting source configurations, deployment targets, and resource kinds an Application can use. The platform team must translate organizational boundaries into concrete configurations and verify them alongside Kubernetes and Argo CD RBAC. [Projects](https://argo-cd.readthedocs.io/en/stable/user-guide/projects/)

For example, the `orders` team may deploy Deployments and Services within its own namespace. Adding a ClusterRole or modifying a shared ingress controller must be reviewed as a platform change due to its broader blast radius.

Naming a project after a team helps organize resources, but naming alone does not create isolation. You must review all trusted sources, creatable resource kinds, and the controller's actual permissions.

### 3.3. Standardization with Clear Ownership

Shared conventions need maintainers:

| Convention or component | Questions the platform team must answer |
|---|---|
| Application template | Which fields can application teams change? Which fields are protective boundaries? |
| Shared Helm chart | Who releases versions? Who verifies compatibility? |
| Shared Kustomize base | Which overlays are impacted when the base changes? |
| ApplicationSet | Where do generators pull data from? Who controls that data? |
| RBAC | Which identity groups can act on which scopes? |
| Sync policy | When are auto-sync, prune, or self-heal permitted? |
| Credentials | Who issues, stores, rotates, and revokes them? |
| Argo CD upgrades | Who evaluates changes, tests, and decides rollout? |

A shared template change can impact many applications even with a one-line diff. Therefore, the platform team must identify affected applications and communicate transition paths.

## 4. What Do Operators Own?

### 4.1. Observation and Coordination

Operators must monitor both delivery capability and service quality:

- Can Argo CD access sources and clusters?
- Are Applications Synced, OutOfSync, or hitting comparison errors?
- Are resources Healthy, Progressing, or Degraded?
- Does the service meet real-world serving criteria?
- Are any changes or interventions currently underway?
- Who is investigating, who decides next steps, and when is further escalation needed?

An OutOfSync Application may stem from an unsynced Git change, drift, or other conditions worth checking. It is a signal to investigate, not sufficient to conclude the service is down.

Conversely, Synced status does not guarantee all business functions work. Operators must combine Argo CD information with Kubernetes events, logs, metrics, and service checks.

### 4.2. Organizing Recovery

During a multi-team incident, a coordinator helps maintain a shared picture:

1. Assess impact severity and service scope.
2. Record the currently running version, most recent change, and system state.
3. Assign investigation tracks to domain specialists.
4. Confirm mitigation steps within defined authority.
5. Monitor outcomes after each change.
6. Confirm recovery using agreed criteria.
7. Hand off permanent fixes and restore normal policies.

Coordinating does not mean the on-call engineer must personally fix every bug. For application data-processing errors, the application team provides analysis and remediation. For expired Git credentials, the credential-owning team resolves access. The coordinator ensures actions do not conflict or get missed.

### 4.3. Maintaining On-Call Readiness

Runbooks should specify where to gather evidence, escalation triggers, contacts, and recovery verification methods. A runbook containing only sync or restart commands is insufficient without explaining when to use them, their impact, and what outcomes to observe.

On-call personnel also need an access path when Git or the Argo CD UI has issues. Emergency permissions must have scope, expiration, and auditing defined by the organization beforehand.

## 5. Illustrative Responsibility Matrix

RACI can be used to clarify assignments:

- **R — Responsible:** performs the work.
- **A — Accountable:** holds ultimate accountability for the decision or outcome of that work.
- **C — Consulted:** provides input.
- **I — Informed:** kept updated.

In the table below, `A/R` means the same role both executes and holds ultimate accountability. Each row has one `A` owner; a task can have multiple `R` executors.

| Task | Application team | Platform team | Operations |
|---|---|---|---|
| Design service behavior, probes, and verification methods | A/R | C | C |
| Build, test, and publish application artifacts | A/R | C | I |
| Establish delivery pipeline for a new service | R | A/R | C |
| Maintain AppProjects and shared permission policies | C | A/R | C |
| Propose application releases within delegated scope | A/R | I | C |
| Maintain shared templates or charts | C | A/R | C |
| Maintain service-specific runbooks | A/R | C | C |
| Organize on-call, alert routing, and incident coordination | C | R | A/R |
| Recover multi-team incidents per agreed plan | R | R | A/R |
| Upgrade and verify the Argo CD system | C | A/R | R |
| Decommission a service | A/R | R | C |

Adjust the table when developers also go on-call for their service or when production approvers belong to a different role. RACI does not automatically grant technical permissions and does not replace approval rules.

To make the matrix actionable, every row must map to real teams or contacts. "Platform team" is a role label; in operations you must know which team it is and how to reach them.

## 6. Access Permissions Must Match Responsibilities

### 6.1. Three Layers to Distinguish

~~~mermaid
flowchart TD
    Human["Human or automation identity"]
    Human --> Git["Git permissions: propose, approve, merge"]
    Human --> Argo["Argo CD permissions: view, sync, edit config"]
    Human --> Direct["Direct Kubernetes permissions"]
    Git --> Desired["Source of desired state"]
    Desired --> Controller["Argo CD controller"]
    Argo --> Controller
    Controller --> Kube["Kubernetes API within granted scope"]
    Direct --> Kube
~~~

These three layers serve different purposes:

| Permission layer | Question |
|---|---|
| Git | Who can modify trusted configuration? Who approves those changes? |
| Argo CD | Who can view, sync, or manage delivery system objects? |
| Kubernetes | Which operations can controllers and users run on the cluster API? |

Someone without a sync button can still affect deployments if they can merge configuration for an Application using auto-sync. Git permissions must therefore be evaluated alongside deployment permissions. Argo CD security documentation also notes that write access to trusted repositories can alter deployed resources. [Security Overview](https://argo-cd.readthedocs.io/en/stable/operator-manual/security/)

Conversely, granting view access to an Application does not imply granting access to view all logs or exec into workloads. Operations with different blast radii and data exposure must be evaluated separately.

### 6.2. Example Role-Based Action Policies

The snippet below illustrates lines in `policy.csv`, assuming Applications follow standard namespace organization and objects are identified as `<project>/<application>`:

~~~csv
p, role:orders-dev, applications, get, orders/*, allow
p, role:orders-dev, applications, sync, orders/orders-dev, allow
g, org:orders-developers, role:orders-dev

p, role:orders-oncall, applications, get, orders/*, allow
p, role:orders-oncall, applications, sync, orders/orders-prod, allow
g, org:orders-oncall, role:orders-oncall
~~~

In this example:

- The development group views Applications in project `orders` and can sync the dev Application.
- The on-call group views the same scope and can sync the production Application.
- SSO group names are illustrative; real configs must match identity claims received by the system.

This is an excerpt to explain the concept, not a complete RBAC configuration. When using Applications in any namespace, object structure and policy scopes must be adjusted accordingly.

Argo CD supports mapping users or groups to roles and declaring policies by resource, action, and object. Default permissions from `policy.default` also affect effective permissions, so narrow rules above do not automatically revoke permissions granted elsewhere. Test real policies with representative identities. [RBAC Configuration](https://argo-cd.readthedocs.io/en/stable/operator-manual/rbac/)

`sync` permission also does not replace reviewing merged content. If the source points to an unintended revision, whoever triggers sync needs to know precisely what they are requesting to deploy.

### 6.3. ApplicationSet Management Permissions

An ApplicationSet can impact many Applications, and generator data sources can influence generated outputs. Thus, the organization must control both permissions to edit ApplicationSets and write access to inputs they trust.

ApplicationSet security documentation requires restricting create, update, and delete permissions on ApplicationSets to administrators, while emphasizing control over input sources—especially when the project field is templated. This is why ApplicationSet administration needs tighter boundaries than updating a single service's image reference. [ApplicationSet Security](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Security/)

A self-service model can allow application teams to propose data files conforming to a restricted schema while the platform team controls templates and approval rights. File edit permissions should be assessed based on which Applications they can generate.

## 7. Collaboration During a Normal Change

Consider service `orders` needing an image version bump and a new configuration setting.

### Step 1: Application Team Prepares

The application team provides a tested artifact, explains the new configuration variable, and confirms whether the old version remains compatible. The configuration pull request should specify target environments and post-deployment verification steps.

If the change stays strictly within fields delegated to the team, the process can run self-service. If a new namespace, new access rights, or shared resources are needed, the platform team engages before deployment.

### Step 2: Automated Checks and Scoped Review

Automated checks can render Helm/Kustomize, validate schemas, and enforce policies. Reviewers inspect the diff along with environments depending on shared components.

Approvers must understand their approval authority. Reviewing application behavior, reviewing platform boundaries, and deciding to deploy within an operational window are distinct responsibilities; the same person may perform them if explicitly delegated.

### Step 3: Argo CD Executes Per Policy

Once the change enters the tracked source, Argo CD reconciles. Operators or the application team's on-call observe revision, sync results, and health within their scope of responsibility.

If sync windows are used, teams must explain when and under what conditions they apply. A sync window is a mechanism controlling when syncs are allowed or blocked per configuration; it does not prove release contents were approved. [Sync Windows](https://argo-cd.readthedocs.io/en/stable/user-guide/sync_windows/)

### Step 4: Application Team Verifies Outcomes

The application team validates functionality, dependencies, and relevant metrics. Release trackers record results and sign off per the service's completion criteria.

This collaboration can be represented as follows:

~~~mermaid
sequenceDiagram
    participant App as Application Team
    participant Git as Git and Review Flow
    participant Plat as Platform Team
    participant Argo as Argo CD
    participant Ops as Operations or On-Call
    App->>Git: Propose artifact and configuration
    opt Change touches platform boundaries
        Git->>Plat: Request scope assessment
        Plat-->>Git: Decision and conditions
    end
    Git->>Git: Validate and approve change
    Argo->>Git: Read tracked revision
    Argo-->>Ops: Sync and health status
    Ops->>App: Coordinate service verification
    App-->>Ops: Functional results and serving criteria
~~~

For services operated directly by the development team, App and Ops may be the same team. The diagram remains useful because it keeps change creation, execution, and verification distinct.

## 8. Collaboration During Incidents

### 8.1. Application Fails to Start After Sync

Suppose Argo CD applied the chosen image properly, yet Pods keep restarting:

- On-call records impact severity, config revision, image, and release timestamp.
- Application team reads logs, inspects startup commands, configuration, and version compatibility.
- Platform team assists if there are signs of rendering, admission, permission, node, or connectivity failures in their scope.
- Responsible decision-maker selects mitigation based on evidence.
- Application team and on-call verify outcomes after changes.

This coordination avoids routing every issue to Argo CD just because an incident followed a sync. Argo CD may have faithfully applied a configuration unsuitable for the application.

### 8.2. Repository Unreachable

If multiple Applications fail source retrieval simultaneously after a credential rotation:

- On-call identifies affected Applications and repositories.
- Credential-managing team verifies permissions, expiration, connectivity, and updated config.
- Platform team restores access following procedures.
- Application teams coordinate around delayed releases and service impact.

Source retrieval errors do not prove running workloads have stopped. Separate deployment-capability impact from live-serving impact.

### 8.3. Drift from Direct Intervention

On-call increases replicas to relieve load while Git still declares another value. If self-heal is active and Argo CD manages that field, direct edits may be reverted to the desired value.

Response procedures should establish:

1. Who is authorized to intervene during an incident.
2. Which controller manages the data field.
3. Whether reconciliation needs adjustment under emergency procedures.
4. Who brings the lasting decision back to Git.
5. Who restores normal policies after the incident.

Do not disable broad reconciliation mechanisms just because you haven't found the source of one field yet. In systems with ApplicationSet, HPA, or operators, inspect the complete ownership chain.

### 8.4. Rollback Requires More Than Button-Clicking Rights

Someone authorized to execute a rollback is not necessarily equipped to conclude that rolling back is safe.

The application team must explain whether older artifacts can still be reused, especially when data migrations or protocol changes occurred. On-call coordinates timing and monitors impact. The platform team assists in adjusting sources or reconciliation controls as needed.

A common approach is creating a Git change bringing configuration to the chosen recovery state. Argo CD then executes it as a managed change. If emergency out-of-band action is required, reconcile the managed source after impact is mitigated.

Evidence of complete recovery must include a functioning service and resolved temporary workarounds. Simply seeing the old image in the Deployment is not enough.

## 9. Upgrading Argo CD Is a Joint Effort

The platform team typically leads Argo CD upgrades since it changes shared delivery infrastructure. Application and operations teams provide verification cases.

| Role | Pre-upgrade contribution | Post-upgrade contribution |
|---|---|---|
| Platform team | Read version-path upgrade guides, assess affected configs/features, prepare rollback plan | Verify controllers, sources, auth, permissions, and delivery pipelines |
| Application team | Supply representative apps, custom charts/overlays, and functional criteria | Confirm rendering, deployment, and service behavior match expectations |
| Operations | Agree on timing, monitoring approach, and incident coordinator | Monitor errors, alerts, operational usability, and anomalies |

Consult the upgrade guide matching your exact version path rather than assuming every upgrade shares identical steps. Official documentation organizes overview and version-migration guides for this assessment. [Upgrading Overview](https://argo-cd.readthedocs.io/en/stable/operator-manual/upgrading/overview/)

The representative app suite should cover active deployment methods: Helm, Kustomize, ApplicationSet, and impactful custom integrations. Testing scope should match change scope; avoid turning a minor upgrade into an unwarranted full business regression without basis.

Beyond verifying Argo CD components restart cleanly, confirm user permissions remain intact and teams can still perform their delegated actions.

## 10. Writing a Responsibility Agreement for a Service

A short, actively maintained document is often more practical than a generic org chart. For service `orders`, you might record:

~~~text
Service: orders
Owning team: Orders application team
Platform support team: Platform team
On-call contact: Orders on-call rotation, coordinating with Platform on-call as needed

Deployment sources:
- Configuration repository and paths per environment
- Related Application/ApplicationSet
- Cluster, namespace, and AppProject

Change authority:
- Who proposes, who approves, who can merge
- Who can sync in each environment
- Changes requiring platform review

Completion criteria:
- Expected config revision reconciled
- Workload reaches readiness conditions
- Functional checks and service metrics pass

Incident handling:
- Who coordinates, who decides recovery plan
- Contact channels and escalation criteria
- How to use and revoke emergency permissions
- Who updates Git and restores temporarily altered policies

Maintenance:
- Credential owner and rotation schedule
- Shared chart/base/template owners
- Verification contacts for Argo CD upgrades
~~~

Fill in paths and contacts with real data. For services without a dedicated on-call rotation, explicitly document the agreed support arrangement rather than leaving it blank.

### When Should the Agreement Be Updated?

Update it when a service changes owning teams, moves clusters, changes its ApplicationSet model, adds environments, alters production permissions, or updates on-call mechanics. Revoking stale permissions is part of ownership handoff.

When decommissioning a service, determine who approves deleting workloads, which data must be retained, and which Application/ApplicationSet creates the resources. App deletion behavior may involve finalizers, pruning, and stateful resources; evaluate before executing.

## 11. Signs the Collaboration Model Needs Attention

| Sign | What to review |
|---|---|
| Platform team must manually update every team's image | Self-service scope and automated validation capability |
| Nobody knows who approves production changes | `A` accountability and actual approval workflows |
| Everyone shares an admin account | Individual identities, role-based access, and auditability |
| Post-deploy failures bounce back and forth between teams | Handoff evidence and incident triage criteria |
| On-call sees a failing service without view permissions | Read access to status, logs, and required diagnostic tools |
| Manual fixes keep getting reverted mysteriously | Source of desired state and controller ownership chain |
| Template changes break multiple services simultaneously | Review scope, compatibility checks, and shared rollout practices |
| Recovery finished, yet auto-sync stays disabled for days | Post-incident handoff and owner for restoring policies |

Trackable metrics include lead time from proposal to deployment, review wait time, incident handoff bounces, and unreconciled emergency changes against Git. Use them to uncover workflow bottlenecks, not to mechanically blame a role.

## 12. Hands-On: Assigning Responsibilities Before Granting Access

Pick a dev service or simulated example and carry out these steps:

1. Write down the actual application team, platform team, and operational contact names.
2. List all inputs Argo CD trusts: repositories, charts, bases, templates, and generator data if any.
3. Identify who can edit each input and who approves changes.
4. Build a responsibility matrix for onboarding, releasing, diagnosing, rolling back, upgrading, and decommissioning.
5. Describe Git, Argo CD, and Kubernetes permissions needed per role.
6. Use test identities to verify read and action permissions within permitted boundaries.
7. Run tabletop drills for one failed rollout and one expired source credential incident.
8. Capture missing info, unclear contacts, or misaligned permissions and update the agreement.

You do not need to disrupt live systems to complete this exercise. In a tabletop drill, the expected deliverable is a clear decision chain: who receives the signal, who gathers evidence, who selects remediation, who executes, and who verifies the outcome.

When all three roles answer those questions consistently, Argo CD becomes an understandable piece of operations: application teams know how to ship changes safely, platform teams maintain the delivery path, and operators have the clarity needed to coordinate when outcomes diverge from expectations.