# Immutable Infrastructure and Mutable Infrastructure

When a server or infrastructure component needs updating, operations teams can either modify the running resource directly or create a new resource carrying the required configuration version and switch the system over to use that resource. These two approaches are commonly called **mutable infrastructure** and **immutable infrastructure**.

These are two ways of managing the resource lifecycle that directly affect how Infrastructure as Code (IaC) is organized, how changes are planned, how data is handled, how configuration drift is controlled, and how recovery works when a deployment fails. Neither model fits every component. What matters is clearly identifying which resources can be replaced, which data must persist long-term, and how to transition safely between versions.

## 1. Mutable infrastructure

Mutable infrastructure is an operational approach in which an existing resource is modified to reach a new configuration or version. The resource typically retains its identity and overall lifecycle, while the operating system, software, dependencies, or configuration files inside it are updated.

For example, an application server is running version 1.4. The operations team connects to the server, upgrades the runtime, installs application version 1.5, updates the configuration file, and restarts the service. The server remains the same virtual machine before and after the update.

Common examples of in-place changes:

- Updating OS packages or security patches on an existing server.
- Changing service configuration, environment variables, or resource limits.
- Upgrading a running runtime, library, or software component.
- Adjusting attributes of a cloud resource if the platform permits direct updates.
- Running a configuration management tool to bring an existing server back to its declared configuration.

### How it works

A mutable workflow typically follows these steps:

1. Identify the machine or resource to update.
2. Connect to the resource or call an API to modify attributes.
3. Install the new version and update configuration.
4. Restart or reload services as needed.
5. Verify health and functionality after the update.
6. Record the version, changes, and results for operations.

These operations can be automated with scripts, configuration management tools, or pipelines. However, if each machine is modified along its own history without synchronization procedures, two machines with the same role can gradually diverge.

### Advantages

- **Reuses existing resources:** no need to spin up completely new machines or environments for every change.
- **Fits hard-to-replace systems:** some legacy servers, specialized appliances, or systems tied to local state may require in-place updates.
- **Can save transition costs:** it is not always necessary to maintain two pools of resources simultaneously.
- **Useful for small changes:** updating a single parameter or patch can be simpler than rebuilding an entire environment, provided the process is well controlled.

### Limitations and risks

**Accumulated configuration drift.** Each machine may undergo a different sequence of operations. One machine gets fully updated, another misses a package or retains an old configuration file. Over time, machines in the same role are no longer uniform.

**Hard to reproduce exact history.** If changes are made directly without being captured in code or logs, teams struggle to know what operations a machine has undergone and how to recreate an identical machine.

**Complex rollback.** Downgrading a software package does not always reverse a change. The new version may have altered data structures, file formats, or database schemas.

**Service disruption.** Updates may require reboots, stopping processes, or changing libraries currently in use. Updating the sole machine serving traffic directly can impact users.

**Unpredictable side effects.** An install command can pull in dependency changes, background services, or other configuration edits. Without testing, a small change can cause unexpected failures.

Mutable infrastructure can still be managed with IaC. The key is clearly describing attributes owned by IaC, automating update operations, and checking for drift. Directly modifying a resource without updating its managed configuration risks putting code and infrastructure out of alignment.

## 2. Immutable infrastructure

Immutable infrastructure is an approach in which a deployed resource is treated as a complete versioned unit. When software or configuration within that resource's scope needs to change, the team creates a new version of the resource, verifies it, and transitions the system to the new version. The old resource is retained during the transition and removed only once safety conditions are met.

For example, instead of logging into a server running version 1.4 to upgrade to 1.5, the pipeline builds a new server image with application 1.5 installed. IaC provisions a new group of servers from the new image, checks health checks, shifts traffic via the load balancer, and then retires the old server group.

The unit treated as immutable can be a VM image, a container image, a server group, a deployment, or a cluster of resources. That depends on architecture and management boundaries. Immutability does not necessarily mean the entire system must be rebuilt when a small attribute changes.

### How it works

A typical immutable lifecycle includes:

1. **Create a version:** package the OS, runtime, application, and non-secret configuration into a versioned image or artifact.
2. **Verify the artifact:** scan for vulnerabilities, run functional tests, verify dependencies, and record version metadata.
3. **Plan with IaC:** update configuration to reference the new version; review resources that will be created, replaced, or deleted.
4. **Create new resources:** provision servers or service groups from the new artifact.
5. **Verify:** check health checks, readiness, dependency connectivity, logs, and operational metrics.
6. **Switch over:** shift traffic or role to the new resources according to a deployment strategy.
7. **Retire:** stop sending requests to old resources, drain remaining connections, and remove them according to retention policy.

The diagram below illustrates replacing a group of application servers:

~~~mermaid
flowchart TD
    A["New version source code and config"] --> B["Build versioned image / artifact"]
    B --> C["Testing and security checks"]
    C --> D["Update IaC configuration"]
    D --> E["Create new resource group"]
    E --> F["Health checks and verification"]
    F --> G{"Meets criteria?"}
    G -- "No" --> H["Halt cutover, investigate failure"]
    G -- "Yes" --> I["Shift traffic to new version"]
    I --> J["Drain old connections"]
    J --> K["Retire old version resources"]
~~~

### Advantages

- **High consistency:** resources in the same release are created from a single defined artifact.
- **Easier pre-release verification:** images or artifacts can be tested before entering production.
- **Fewer manual edits:** running machines are less likely to be modified arbitrarily, reducing accumulated drift.
- **Easy version traceability:** teams can identify which image, commit, or release created a resource.
- **Supports cutover and rollback:** if the new version has not been fully cut over or a compatible old version remains, traffic can be shifted back to the old resources.
- **Suited to automation:** creating and replacing resources integrates naturally into CI/CD pipelines and IaC workflows.

### Limitations and risks

**Requires fast resource creation capability.** If images are large, startup is slow, or external dependencies are unready, deployment duration can increase.

**May require temporary extra capacity.** During transition, old and new versions coexist. Teams need spare capacity and may incur higher costs during that window.

**Data must be decoupled from machine lifecycle.** If critical data resides only on a server's local disk, deleting the old server can cause data loss. Store data in durable storage services or design proper migration and backup mechanisms.

**Does not automatically guarantee zero downtime.** If the application does not support running concurrently, health checks are incomplete, or the database is incompatible, replacing resources can still disrupt the service.

**Requires cross-version compatibility management.** A new application version may require a different schema or API. Rolling back a binary does not restore data transformed in an incompatible way.

**Artifact and config management requires discipline.** If a pipeline always references a mutable image tag, teams may not be able to tell exactly which version created a resource. Use immutable versions or digests, track provenance, and retain artifacts needed for recovery.

## 3. Comparing mutable and immutable

| Criterion | Mutable infrastructure | Immutable infrastructure |
|---|---|---|
| Update method | Modifies an existing resource | Creates a new versioned resource and replaces the old one |
| Resource identity | Usually retained | Usually receives a new identity |
| Configuration history | Accumulates across edits | Tied to artifact version and deployment configuration |
| Drift risk | Easily increases if operations are inconsistent | Reduced at the layer replaced by version |
| Temporary resources | Usually fewer | May require old and new resources to coexist |
| Rollback | May require reversing individual changes | Can switch back to old version if data and dependencies remain compatible |
| Automation requirements | Needs controlled update operations | Needs build, test, and replacement pipelines |
| Durable data | May live on long-lived resources, requiring protection | Must be decoupled from replaceable resource lifecycles |
| Common use cases | Legacy systems, hard-to-replace resources, controlled small changes | Application servers, containers, rebuildable service groups |

The core difference lies in how change is handled. Mutable updates an existing object; immutable creates a newly versioned object and shifts the system to it. Both require configuration code, access control, testing, and operational monitoring.

## 4. Relationship between immutable infrastructure and Infrastructure as Code

IaC describes desired resources and how their lifecycles are managed. With mutable infrastructure, code may describe configurations to apply onto existing resources. With immutable infrastructure, code typically references a specific image or artifact version, replica count, network configuration, target groups, and replacement conditions.

Conceptual configuration example:

~~~yaml
application:
  release: "2.3.1"
  image: "registry.example.invalid/web@sha256:9f86d081884c7d659a2feaa0c55ad015a3bf4f1b2b0b822cd15d6c15b0f00a08"
  replicas: 3
  health_check:
    path: "/health"
    interval_seconds: 10

deployment:
  strategy: rolling
  max_unavailable: 1
  max_surge: 1
~~~

This is an illustrative example of deployment intent, not syntax meant directly for a specific tool. The image version is pinned so every resource creation clearly identifies which artifact will run. The rollout parameters express the degree of parallel replacement the platform must support.

When code changes from version 2.3.0 to 2.3.1, the IaC tool or deployment system calculates which resources need updating or replacing. Operators must read the plan to determine:

- Which resources will be newly created?
- Which resources will be replaced or deleted?
- Are any dependent resources also affected?
- Is there enough capacity to run old and new versions concurrently?
- At what point will traffic be shifted?
- Is there any risk of accidentally deleting volumes, databases, or stateful resources?

### State during replacement

State helps the tool track logical resources against physical resources. When a server is replaced, the resource identifier may change even though the logical address in configuration stays the same. The tool must update state to reflect the new mapping.

For a group of resources, replacement can involve multiple steps: creating new machines, registering them with target groups, checking health, shifting traffic, and deleting old machines. During that window, state and infrastructure must be managed consistently. If a step fails, the team must know which resources were created, which are still serving, and from what state it can resume or roll back.

Do not edit state manually just to make a plan look cleaner. When resources are created or replaced out of band, use tool-supported import, reconcile, or state commands after accurately identifying the resources and ownership scope.

### Dependencies and replacement ordering

A new resource can only become ready once required dependencies exist. For example, a new server needs subnets, permissions, secrets, and database connectivity. A load balancer should only send traffic to servers that pass health checks.

During replacement, deletion order also matters. Deleting old servers before new ones are ready can strip the service of capacity. Deleting a volume or database too early can cause data loss. Dependency relationships must therefore express both creation and retirement conditions.

Some tools provide an option to create new resources before destroying old ones. This mechanism is useful when the platform allows two resources to coexist, though it does not automatically solve data migration, static IP addresses, unique names, or quota limits. Inspect the plan and real-world constraints of each resource type.

## 5. Deployment strategies when replacing resources

Immutable infrastructure is typically paired with a rollout strategy. A rollout strategy defines how to transition from the old version to the new version; it is not synonymous with the concept of immutability.

### Recreate

The team stops or deletes the old version and then creates the new version. This is simple and may suit testing environments or services that tolerate downtime. For production services, carefully evaluate downtime tolerance and recovery.

### Rolling replacement

The team replaces resources incrementally. For instance, in a four-server group, remove one server at a time from the traffic pool, create or activate a new-version server, verify health, and continue with the next server.

The advantage is not needing to double the entire environment during the process. However, sufficient available replicas must be maintained and limits on simultaneous unavailability must be enforced.

### Blue-green deployment

The team maintains two equivalent environments: blue serving the old version and green running the new version. After verifying green, the system switches traffic to green. If errors occur and data conditions allow, the team can switch traffic back to blue.

Blue-green requires extra resources while both environments coexist. Shared components such as databases, queues, and storage also require attention: redirecting traffic is much easier than reversing an incompatible data change.

### Canary deployment

The team directs the new version to a small slice of traffic or subset of users first. If error rates, latency, and health signals stay within acceptable thresholds, the traffic percentage is increased gradually. If anomalies appear, the team halts rollout or shifts back to the old version.

Canary limits the blast radius of bugs, but requires strong observability and traffic routing capabilities. It fits when verifying new-version behavior under real load before broad release.

| Strategy | Transition method | Key considerations |
|---|---|---|
| Recreate | Stop old version, then create new version | Can cause downtime |
| Rolling | Replace resources incrementally | Must maintain sufficient serving capacity |
| Blue-green | Run two environments in parallel then redirect | Needs spare capacity and data compatibility |
| Canary | Gradually shift a portion of traffic | Needs metrics, health checks, and clear stop conditions |

## 6. Durable data and stateful resources

A core principle when adopting immutable infrastructure is separating compute lifecycles from data lifecycles.

Application servers can usually be recreated from an image. User data, transactions, uploaded files, and business state usually need to survive across many server replacements. If data sits only on an application server's local disk, deleting the old server can cause data loss.

A rough classification:

| Component | Replaceability | Handling approach |
|---|---|---|
| Web servers without local data | Usually high | Launch new machines from image and shift traffic |
| Stateless application containers | Usually high | Replace containers with new image version |
| Databases | Lower, requires separate plan | Backups, replication, migrations, and controlled cutover |
| Volumes holding application data | Depends on platform and design | Decouple from machine lifecycle, back up, and manage attachments |
| Queues or caches | Depends on persistence requirements | Determine whether data is rebuildable or must be preserved |

### Database migrations and rollback capability

Replacing application servers is usually simpler than changing a database schema. If the new version adds a column or table, the old version may continue working. But if the new version drops a column needed by the old version, rolling back the application can fail.

One way to reduce risk is the **expand and contract** strategy:

1. **Expand:** add new structures in a way that remains compatible with the running application version.
2. **Migrate:** migrate data or update the application to use the new structures.
3. **Verify:** verify data, queries, and behavior across versions.
4. **Contract:** remove old structures only once no version still depends on them.

This workflow allows two application versions to coexist during the transition. However, backups, migration testing, and a separate data recovery plan are still required. Rolling back the application cannot substitute for restoring a database if a migration caused irreversible data loss or transformation.

### Secrets and runtime configuration

Do not package passwords, tokens, or private keys into images. Artifacts may be stored in registries, shared across environments, or retained for recovery; containing secrets widens the exposure scope.

Secrets should be supplied at runtime from a secret manager or appropriate secrets management mechanism. Parameters that vary by environment such as endpoints, domain names, and resource limits should also be passed via controlled configuration. This allows the same artifact to deploy across multiple environments without building images holding environment-specific data.

## 7. Choosing the right model

Decisions should be based on resource characteristics, how the application stores state, availability requirements, and automation capabilities.

**Mutable may fit when:**

- Resources are difficult to replace or carry local state that must remain intact.
- The platform does not support creating new copies easily.
- Changes are small, with clear testing and recording procedures.
- Legacy systems have licensing, hardware, or integration constraints.
- Cost or quota limits make running old and new versions in parallel infeasible.

**Immutable may fit when:**

- The application can boot from a packaged image or artifact.
- Data is stored in durable systems independent of application machines.
- The team deploys frequently and wants exact version traceability.
- Automated build, test, scan, and release pipelines exist.
- The system supports health checks, traffic shifting, and replacement resource creation.

Many real-world architectures combine both. Teams may use immutable application servers while upgrading databases via separate procedures and tuning some foundational resources in place. What matters is that ownership boundaries and change workflows for each resource type are explicit.

## 8. Safe immutable deployment practices with IaC

When organizing resource replacement workflows with IaC, apply the following steps:

1. **Define replacement boundaries.** Decide which components are rebuilt, which retain state, and which data must survive replacement.
2. **Package versions explicitly.** Use images or artifacts with fixed versions/digests; record commit, build source, and dependencies.
3. **Test before deployment.** Run functional, compatibility, security, and configuration checks before using an artifact in production.
4. **Manage configuration with code.** Update the desired version in IaC, review diffs and plans—especially replace or delete actions.
5. **Check dependencies and capacity.** Verify subnets, permissions, secrets, databases, quotas, and capacity to run old and new versions concurrently.
6. **Deploy in stages.** Use rolling, blue-green, or canary as supported by the system; proceed only when health conditions pass.
7. **Monitor after cutover.** Observe error rates, latency, throughput, logs, and business signals. Process-level health checks passing are not enough to prove full functional correctness.
8. **Maintain a recovery option.** Define how long old resources are kept, how traffic rolls back, and data recovery conditions.
9. **Retire under control.** Delete old resources only after confirming no traffic, active connections, data, or required dependencies remain.
10. **Sync state and documentation.** Verify state reflects new resources, record the release version, and address drift introduced during deployment.

### What to inspect in the plan

Before applying a change that may replace resources, check:

- Are there any destroy actions outside the expected scope?
- Which resources will receive new identifiers after replacement?
- Are there names, IP addresses, or endpoints that must stay stable?
- Can new resources coexist with old resources?
- Is there any risk of deleting volumes, snapshots, databases, or secrets?
- Which dependencies must be ready before shifting traffic?
- If health checks fail, what state will the system be in?
- If the pipeline stops midway, can already-created resources be identified and resumed from?

Plans are the basis for predicting impact, yet actual post-apply results still require monitoring. If infrastructure changes out of band during deployment, re-observe and compute a new plan before continuing.

## 9. Example: replacing a web application version

Suppose a web application is running on three servers at version 2.3.0. The team wants to release version 2.3.1. User data is stored in a shared database, while application servers store no durable local data.

### Mutable approach

1. Select each server running version 2.3.0 one by one.
2. Remove the server from the traffic pool or mark it not to accept new connections.
3. Update the application package to 2.3.1, apply required config changes, and restart the service.
4. Run health checks and inspect logs.
5. Return the server to the serving pool and repeat for the next server.

This keeps existing servers and reduces extra provisioning needs. However, if machines are updated unevenly, the team may end up with a cluster running mixed configurations. If an update fails midway, you must determine which machines are on the new version and which remain on the old version.

### Immutable approach

1. The pipeline builds application image 2.3.1 and tests the artifact.
2. IaC code is updated to reference the new image.
3. The tool generates a plan for the new-version server group and related dependencies.
4. The team launches three new servers, connecting them to the database and load balancer.
5. Health checks, smoke tests, and operational metrics are verified.
6. The load balancer shifts traffic to the new group using a rolling or blue-green strategy.
7. The old group has connections drained and is kept for the defined recovery window.
8. Once stability is confirmed, the team retires old servers and verifies state.

The immutable approach requires temporary extra capacity, yet delivers a uniform, traceable server version. Because the database is shared, the team must still verify that application 2.3.1 is compatible with the current schema and can run alongside version 2.3.0 during transition.

### Comparing failure scenarios

| Scenario | Mutable | Immutable |
|---|---|---|
| One machine fails to update | That machine may sit in a half-old, half-new state; requires in-place repair or recovery | The new group may fail health checks; halt traffic shift and keep the old group |
| Need to roll back the application | Must reinstall old version or reverse changes | Can shift traffic back to old resources if still compatible |
| One machine becomes misconfigured | Must detect and resynchronize that machine | Can recreate from verified artifact and configuration |
| Incompatible database migration | Old version may fail after migration | Switching back to old image may also fail; requires compatibility and data recovery plan |

The example shows that immutable helps control application server versions, yet does not replace data compatibility design, testing, and system observability.

## 10. Common misconceptions

**"Immutable means never changing."** Infrastructure still changes when releasing new versions. The difference is that changes happen by creating and replacing defined resource units rather than arbitrarily editing running units.

**"Using immutable guarantees zero downtime."** Availability still depends on rollout strategy, health checks, spare capacity, routing, and data compatibility.

**"Old machines can be deleted as soon as new ones are created."** New machines must pass readiness criteria, traffic must be shifted, and old connections must drain. Data resources must be handled separately.

**"Immutable applies only to containers."** This approach can apply to VM images, server groups, application clusters, or other rebuildable deployment units.

**"Using IaC automatically makes infrastructure immutable."** IaC can update in place or replace resources depending on configuration, resource type, and platform behavior. Authors must understand the actual lifecycle shown in the plan.

**"Application rollback reverts every change."** Returning to an old binary does not automatically reverse database migrations, written data, or changes in dependent systems.

## 11. Self-check questions

When reviewing a system or an IaC plan involving resource replacement, try answering:

- Which components are updated in place and which are newly created?
- Is the immutable unit boundary a VM, image, container, server group, or entire environment?
- Which data outlives servers and where is it stored?
- Do images or artifacts have fixed versions traceable to build sources?
- Can old and new versions run concurrently? Which APIs or schemas must stay compatible?
- Which resources will the plan create, replace, and delete?
- Which dependencies must be ready before shifting traffic?
- Which health checks and metrics determine whether rollout continues?
- If the new version fails, can the team shift traffic back to the old version?
- When are old resources retired and who verifies data safety?

Answering these questions enables learners to evaluate how an IaC tool manages in-place updates versus resource replacement. This forms the foundation for designing consistent deployment workflows, controlling state, and reducing risk during infrastructure changes.
