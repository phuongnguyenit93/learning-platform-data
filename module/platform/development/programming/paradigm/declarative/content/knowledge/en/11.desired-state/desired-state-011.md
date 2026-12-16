# Examples from Infrastructure Tools to Resource Controllers

## 1. One Goal, Many Ways to Describe It

Suppose a team needs to deploy a web service with three replicas, running a specific image version, exposing an HTTPS port, and having enough resources to serve requests. This goal can be achieved with many tools:

- Infrastructure as Code (IaC) tools describe VMs, networks, disks, and cloud resources to create.
- Configuration management tools describe packages, config files, and services required on machines.
- Container orchestration tools describe desired services, networks, volumes, and container counts.
- Resource control platforms describe Deployments, Services, Secrets, or custom resources; controllers continuously adjust actual state.

All these tools can work declaratively: users describe target resources or states, while the tool decides the operation sequence to reach the goal. Yet they differ in management scope, execution timing, state storage, and how they react when resources change after initial deployment.

One point to keep clear: **declarations describe what to achieve; the engine or controller decides how to execute it**. Being declarative does not mean there are no underlying sequential steps, APIs, loops, or operations with side effects.

## 2. Layer Map of an Infrastructure System

A service typically spans multiple layers:

~~~text
Product goal
  "Checkout service runs stably"
          |
          v
Infrastructure specification (IaC)
  networks, machines, disks, load balancers
          |
          v
Host configuration specification
  packages, users, config files, services
          |
          v
Workload specification
  image, replicas, ports, resources
          |
          v
Resource controllers
  observe -> diff -> act -> observe
          |
          v
Actual resources and processes
  VMs, containers, networks, storage
          |
          v
Readiness and serving capability checks
~~~

Layers can be managed by different tools. IaC may create the cluster; configuration systems install agents; orchestration platforms run workloads; application controllers may provision databases or configure external services. Responsibility boundaries must be defined so tools do not overwrite the same resource.

## 3. Infrastructure as Code: Describing Infrastructure Resources

IaC lets resources be described in files stored in version control, reviewed, and reused. Terraform-style HCL example:

~~~hcl
variable "ami_id" {
  type = string
}

resource "aws_instance" "web" {
  ami           = var.ami_id
  instance_type = "t3.small"

  tags = {
    Name = "checkout-web"
  }
}
~~~

The specification describes an instance with the desired image and machine type. The author does not have to write individual API calls to create the host, attach metadata, and save the ID to a separate file. The provider and IaC engine perform the corresponding steps.

### Plan and Apply

A typical IaC workflow includes:

1. Read configuration and input variables.
2. Load providers along with resource schemas.
3. Read stored state and optionally refresh info from providers.
4. Build a change plan comparing configuration, state, and observed actual state.
5. Display resources to be created, updated, kept unchanged, or deleted.
6. After approval per workflow, apply the plan via API calls.
7. Persist the new state along with attributes returned by providers.

Plan lets operators preview impact. For instance, changing one attribute may update in place; another change may force replacing the resource. Reviewers should inspect destructive actions, dependencies, and blast radius.

Plan is a prediction based on configuration, state, provider data, and planning time. Cloud state can change before or during apply; APIs can fail or complete partially. Therefore, apply must still handle errors, refreshes, and follow-up runs.

### IaC State

State links resource addresses in configuration to actual objects managed by providers. It typically stores IDs and attributes needed to compute changes on future runs.

State serves important roles:

- Identifies which resources fall under configuration management scope.
- Helps detect attributes changed outside the tool.
- Supports computing dependencies and execution order.
- Helps update or delete the exact objects created earlier.

State is not simply a complete, always-fresh copy of the cloud. It can grow stale, go out of sync, or hold sensitive data depending on provider and config. State backends must be protected, access-controlled, backed up, and locked appropriately when multiple operators run operations.

### Dependency Graph

IaC engines typically build dependency graphs from references between resources. For example, a VM needs a subnet and security group; a load balancer needs subnets; a target group needs target instances or services.

~~~text
VPC
 |
+--> Subnet ------+
 |                |
+--> SecurityGroup+--> Instance --> TargetGroup --> Listener
~~~

Independent resources can be created in parallel. Dependent resources must wait for required inputs. If a dependency cycle exists, the engine may be unable to build a valid execution order.

This graph describes creation and update dependencies. It does not necessarily capture every operational dependency, such as an application only becoming Ready after database migrations run.

## 4. Configuration Management: Declaring Package and Service State

Configuration management tools typically describe the state required on a machine. Ansible example:

~~~yaml
- name: Configure web server
  hosts: web
  become: true
  tasks:
    - name: Ensure nginx is installed
      ansible.builtin.package:
        name: nginx
        state: present

    - name: Ensure nginx is enabled and running
      ansible.builtin.service:
        name: nginx
        enabled: true
        state: started
~~~

The first task requires the `nginx` package to be installed. The next task requires the service to be enabled at boot and running. Modules decide how to invoke the package manager or service manager on the target OS.

### Declarative Modules Inside Sequential Playbooks

Playbooks still execute tasks in order: the package install task runs before the service start task. Yet each module can declare the target state of the resource it manages.

This is a hybrid model:

- Playbook structure orchestrates task groups in sequence.
- Modules take desired state and determine required operations themselves.
- Handlers or conditionals may run only when a config file changes.

Thus, do not call an entire playbook a continuous reconciliation model like a Kubernetes controller. Playbooks usually run only when invoked. Once finished, they do not automatically wake up continuously to fix every drift unless another orchestrator or agent re-runs them.

### Idempotent Modules

Good modules check current state and mutate only when needed. Re-running a task asking for a package to be `present` normally skips reinstalling if already installed. Re-running a task asking for a service `started` should not spawn a second service.

Idempotency allows playbooks to be re-run to converge a host to desired state. Still, not every module or arbitrary shell command carries this guarantee. A task running an increment command or appending lines unchecked can produce unintended repeated changes.

## 5. Docker Compose: Describing Related Services

Docker Compose lets you describe containers, networks, volumes, and relationships in one config file. Example:

~~~yaml
services:
  web:
    image: example/checkout:v4
    ports:
      - "8080:8080"
    depends_on:
      - db

  db:
    image: postgres:16
    volumes:
      - database-data:/var/lib/postgresql/data

volumes:
  database-data:
~~~

The file describes two services and a required volume. Compose deployment commands read this model and create or update the corresponding containers, networks, and volumes.

`depends_on` describes startup relationships between services at the Compose level. It does not prove the database is ready to handle queries; applications still need connection retries or appropriate health conditions supported by the Compose version and config.

### Control Scope of Compose

Compose suits describing a multi-container application on a Docker environment. It helps reproduce service configurations and required dependencies. However, Compose's typical deployment model is not like a distributed control plane continuously observing an entire cluster and scheduling across multiple nodes.

Some behaviors like container auto-restart depend on restart policies and the Docker Engine. Distinguish restart policies from a general controller that can recompute desired state, spawn replacements, schedule across multiple nodes, and manage dependencies at cluster scale.

## 6. Kubernetes Manifests: Declaring Desired Workloads

In Kubernetes, users typically declare API objects. Deployment example:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: checkout
spec:
  replicas: 3
  selector:
    matchLabels:
      app: checkout
  template:
    metadata:
      labels:
        app: checkout
    spec:
      containers:
        - name: web
          image: example/checkout:v4
          ports:
            - containerPort: 8080
~~~

The specification states Deployment `checkout` needs three Pod replicas per the given template. Users do not directly create individual Pods via command sequences. The API server persists the desired object; controllers and other control components collaborate to drive the cluster to the corresponding state.

### Multiple Controllers Collaborating

A simplified flow:

1. User submits Deployment to the API server.
2. Deployment controller observes the Deployment and creates or updates the matching ReplicaSet.
3. ReplicaSet controller ensures Pod count matches the replica count.
4. Scheduler assigns unscheduled Pods to suitable nodes.
5. Kubelet on the node instructs the runtime to create containers and reports status.
6. Readiness probes and other conditions reflect whether Pods are ready.
7. Controllers continue observing and acting if replica counts or Pod states change.

Each component has its own responsibility. The Deployment controller does not directly launch processes inside containers; it manipulates intermediate API objects for other components to act on.

### Services and Target Discovery

A Service can describe how to reach a group of Pods via selectors and ports. `EndpointSlice` or equivalent mechanisms reflect eligible endpoints per platform state and policies.

Hence, creating a Service successfully does not mean ready backends already exist. Without matching Pods or with Pods not yet Ready, clients may have no traffic-capable endpoints yet.

## 7. From Manifests to Custom Resource Controllers

Kubernetes can be extended via Custom Resource Definitions (CRDs). A CRD adds a new API resource type; custom controllers watch objects of that type and execute corresponding business logic.

Example custom resource describing a database:

~~~yaml
apiVersion: platform.example.io/v1
kind: ManagedDatabase
metadata:
  name: orders
spec:
  engine: postgres
  version: "16"
  storage: 100Gi
  replicas: 2
~~~

Users declare database engine, version, storage, and replica count. A custom controller can:

- Validate fields and policies.
- Provision required cloud resources or workloads.
- Create Secrets or connection configurations.
- Monitor provisioning and replication progress.
- Update status to reflect endpoints, readiness, or errors.
- Continue reconciling when configuration or dependency state changes.

This packages a complex operational procedure behind a resource with a declarative API. Users interact with `ManagedDatabase`; the controller coordinates concrete implementation steps.

## 8. Spec/Status Structure of a Resource

A desired-state API typically separates what users request from what controllers observe and report:

~~~yaml
spec:
  replicas: 3
  image: example/checkout:v4

status:
  observedGeneration: 7
  readyReplicas: 2
  conditions:
    - type: Ready
      status: "False"
      reason: ReplicaNotReady
~~~

This is a conceptual example. In Kubernetes APIs, `spec` describes desired state; `status` reflects observed results and processing progress. Users typically mutate `spec`, while controllers update `status` per permissions and API contracts.

Separating `spec` and `status` avoids confusing request with result. If `spec` requests three replicas while `status` reports only two Ready, the system is still converging or blocked.

### Generation and `observedGeneration`

When `spec` changes, `generation` can increment. The controller records `observedGeneration` to indicate up to which desired version it has processed. If current generation is 8 while `observedGeneration` remains 7, old status does not yet prove the new configuration was applied.

APIs should clearly define which conditions apply to which generation. Otherwise, UIs might display stale Ready status before the controller processes the new request.

## 9. Reconciliation Loop of a Custom Controller

A controller is typically woken up when create, update, or delete events occur on objects, or when a dependent resource changes. Events usually enqueue resource keys into a work queue; reconciliation reads the latest state for that key.

Pseudocode:

~~~text
reconcile(key):
    desired = read_custom_resource(key)
    if desired does not exist:
        handle_deletion_or_cleanup(key)
        return

    observed = observe_managed_resources(key)
    validation = validate(desired.spec)
    if validation failed:
        update_status(condition = InvalidSpec)
        return

    plan = calculate_difference(desired.spec, observed)
    apply_required_changes(plan)

    latest = observe_managed_resources(key)
    update_status_from(latest)

    if not satisfies_desired_state(desired.spec, latest):
        requeue_with_policy(key)
~~~

A controller should not assume the state observed before acting remains valid after calling APIs. Resources may be modified concurrently or update slowly; thus, re-observe and handle conflicts.

### One Reconciliation Pass Need Not Finish Everything

Reconciliation may only create an intermediate resource and return. Subsequent events trigger a new pass as state changes. For instance, the controller creates a database instance; the provider takes minutes to provision; later events or polls show the instance is ready so the controller configures replication.

Designing controllers in small steps aids retries and recovery after process restarts. Progress state should be derived from actual resources and controlled status, rather than relying solely on in-memory variables of a single process.

## 10. Comparing Tools by Scope and Lifecycle

| Tool / model | What is described | Typical execution | Post-run mechanism |
| --- | --- | --- | --- |
| Terraform / IaC | Infrastructure resources and dependencies | Plan then apply | State and subsequent plan/apply detect changes |
| Ansible / configuration management | Packages, files, users, services on hosts | Run playbooks or jobs | Can re-run to converge; not a continuous controller by default |
| Docker Compose | Groups of containers, networks, volumes on Docker | Compose up/down | Docker Engine handles some runtime behaviors; Compose is usually re-invoked for config updates |
| Kubernetes built-in controllers | Deployments, ReplicaSets, Services, and API resources | Continuous controller loops | Watch/events, queues, and reconciliation |
| Custom resource controller | Extended business resources | Event- and retry-driven reconcile | Continuous monitoring of controller-managed resources |
| SQL query engine | Datasets to query | Parse, plan, execute when query arrives | Returns query results; does not maintain desired infrastructure |

Tools can be combined in one workflow. For instance, IaC provisions clusters, Ansible prepares certain hosts, Kubernetes runs workloads, and custom controllers manage databases. Avoid letting multiple tools co-own a config field or delete each other's resources.

## 11. How Do Plan/Apply and Continuous Reconciliation Differ?

`Plan/apply` usually has a clear boundary: an operator or pipeline generates a plan, reviews it, and applies it once. State is then updated. Detecting and fixing drift requires re-running plan/apply or an automated scheduler invoking it.

Continuous reconciliation works like an always-on control loop. Controllers wake up on events or retry schedules, observe state, and compute next actions. If a resource is deleted or drifts after becoming Ready, the controller can detect and restore it.

| Aspect | Plan/apply | Continuous reconciliation |
| --- | --- | --- |
| Decision timing | Before each apply | Repeated via events/polling/retries |
| Change review | Usually has a plan for pre-review | Can use admission/policy and audit; not always a per-run human-approved plan |
| Post-deploy drift | Detected on next run or refresh | Can be detected on the next observation cycle |
| Intermediate state | Tracked during apply and tool output | Typically expressed via continuous conditions/status |
| Recovery | Re-run plan/apply or workflow | Re-reconcile on events or retries |
| Main risks | Stale plans, drifted state, destructive operations | Oscillation, excessive retries, multiple writers, repeated actions |

Neither model automatically suits every resource. Some infrastructure changes require human review and approval before execution; some runtime states need rapid automated repair to keep services healthy.

## 12. The Same Goal Described Across Layers

Requirement: the `checkout` service must run three replicas with image version `v4`.

**At the infrastructure layer**, IaC describes node pools, networks, and load balancers. It ensures the cluster or hosts have capacity to run workloads.

**At the host configuration layer**, configuration management tools may install runtimes, monitoring agents, and OS settings on nodes.

**At the workload layer**, a Kubernetes Deployment declares `replicas` equal to 3 and image `v4`. The Deployment controller manages ReplicaSets and Pods.

**At the application layer**, a custom controller can ensure the database schema is compatible with `v4`, create credentials, and update database status.

Layers may have dependencies:

~~~text
Network + Node Pool
        |
        v
Kubernetes Cluster
        |
        +------------------+
        |                  |
        v                  v
Node Configuration    Managed Database
        |                  |
        +--------+---------+
                 |
                 v
          Checkout Workload
                 |
                 v
             Ready
~~~

Real graphs must distinguish hard dependencies from readiness conditions. Workloads may be created before the database is Ready, yet should not receive traffic if the app requires database connectivity.

## 13. Dependencies and Execution Order

Declarative specifications typically describe data relationships or dependencies rather than command sequences. Engines derive appropriate ordering from those relationships.

For example:

- Instances reference subnets, so subnets must exist first.
- Workloads reference Secrets, so Secrets must exist before containers start successfully.
- Service selectors must match Pod labels to discover backends.
- A custom database resource needs storage before initializing the database engine.

However, not every dependency is automatically inferred by tools. Explicit references help IaC build dependency graphs; controllers must watch and check dependent resources; playbooks may need explicit task ordering.

### Distinguishing Dependency from Readiness

Dependency may only require an object to exist. Readiness typically requires the object to achieve serving capability. A database Pod that exists yet is still completing recovery may not be ready for applications.

When designing, specify whether the dependency must be:

- Declared.
- Created.
- Populated with endpoints or credentials.
- Ready to process requests.
- Verified by business checks.

Checking existence alone can cause the system to advance too early and trigger cascading errors.

## 14. Drift and Resource Ownership

Drift occurs when actual state differs from declared configuration. For example:

- An operator edits instance size directly in the cloud console.
- A script modifies a config file on a host after Ansible ran.
- A user edits replica count directly on the cluster.
- Another controller updates the same field.

Before auto-remediating drift, clarify who owns that field or resource. Options include:

- Revert to declared configuration.
- Adopt the change and update the declarative source.
- Alert only.
- Require approval or manual handling.

IaC usually relies on state and provider refreshes to spot discrepancies. Kubernetes uses `spec`/`status` and field-management mechanisms; multiple controllers can co-manage an object provided ownership is clear. Configuration tools can detect drift when re-running playbooks or through a dedicated audit system.

## 15. Resource Deletion and Lifecycles

A declarative specification must define creation, updates, and deletion. Removing a resource from configuration may mean:

- Stop managing that resource.
- Delete the actual resource.
- Transfer management authority to another system.
- Keep the resource while stopping management of certain fields.

Tools do not necessarily share the same policy. IaC may propose destroying a resource when removed from configuration, governed by state and lifecycle settings. Kubernetes can delete objects and garbage collection handles dependent objects via owner references and propagation policies. Custom controllers may need finalizers to finish external cleanup before the object is fully deleted.

For databases, volumes, or user data, deleting resources can cause irrecoverable data loss. Clear retention policies, snapshots, backups, destroy-protection guards, and reviews are needed.

### Finalizers in Custom Controllers

Finalizers let controllers perform cleanup before an object is completely deleted. For example, when `ManagedDatabase` is deleted, the controller can:

1. Set status to `Deleting`.
2. Stop creating new connections or stop reconciling dependent workloads.
3. Delete endpoints, credentials, or cloud resources per policy.
4. Retain databases or snapshots if retention requires.
5. Remove the finalizer only after cleanup completes or an explicit error decision is made.

If cleanup fails, the object may remain in a deleting state. Status should explain the reason so operators do not mistake it for the system hanging arbitrarily.

## 16. Policies and Pre-Execution Checks

Declarative specifications can be validated at multiple layers:

- Schema validation: required fields, data types, enums, and structure.
- Semantic validation: meaningful values and compatibility with other fields.
- Policy: compliance with security, cost, and operational rules.
- Admission: whether the request is authorized to be written to the API.
- Runtime validation: whether actual state satisfies conditions after applying.

Example policies:

- Disallow creating public volumes.
- Disallow using the `latest` image tag in production.
- Minimum two replicas for critical services.
- Resources must carry owner, cost center, and environment tags.
- Disallow deleting databases with retention locks.

Early checks reject invalid requests before causing side effects. Even so, policies and runtime state can change after validation; systems still must verify permissions and preconditions at action time.

## 17. GitOps: Git as a Controlled Declarative Source

GitOps is an operational practice where declarative configuration is stored in Git, changes go through review, and systems automatically synchronize state from the repository to target environments.

A typical flow:

1. Developers edit manifests or IaC.
2. Pull requests run formatting, linting, schema validation, policy checks, and plans if applicable.
3. Authorized reviewers inspect diffs, especially destructive operations.
4. After merging, deployment systems or GitOps controllers observe the new commit.
5. Controllers synchronize configuration to clusters.
6. Status and health reflect convergence progress.

Git stores desired change history and supports reviews. It does not by itself guarantee the environment converged; controllers still need appropriate permissions, dependencies, resources, and observability.

### Pull vs. Push

In the pull model, an agent/controller inside the target environment actively fetches configuration from Git and applies it. In the push model, an external pipeline sends changes to the environment. Each has distinct networking, access permission, audit, and trust-boundary properties.

Do not grant overly broad privileges to pipelines or controllers merely for deployment convenience. Credentials should be scoped by environment, resource boundary, and validity duration.

## 18. When Is Declarative Not Enough?

A declarative specification may still need underlying imperative code or an external orchestration workflow. Some situations:

- Data migrations needing strict ordering and transactional conditions.
- Operations requiring human approval or manual confirmation.
- External services without idempotent APIs or observable state.
- Workflows needing compensation across multi-step non-rollbackable actions.
- Algorithms requiring custom computation the current DSL cannot express.

In those cases, workflows or operators can orchestrate steps while keeping inputs and outcome states structured. The goal is clarifying contracts and recoverability, not forcing every operation into a single declarative file.

## 19. Testing Specifications and Deployment Tools

A testing suite should cover:

1. **Parse/schema:** is the config file valid?
2. **Semantic validation:** are references, types, values, and dependencies valid?
3. **Policy tests:** does config violate security or cost rules?
4. **Plan/dry-run:** what does the tool intend to create, update, or delete?
5. **Integration tests:** do providers, APIs, or clusters execute properly?
6. **Convergence tests:** after apply, does actual state meet desired conditions?
7. **Drift tests:** are out-of-tool changes detected and handled per policy?
8. **Failure tests:** are timeouts, disconnects, controller restarts, or partial operations recovered?
9. **Deletion tests:** are stateful resources protected per retention policies?

Plans or dry-runs are valuable, yet do not replace runtime testing. A valid plan can fail when providers reject quotas, registries are unreachable, or workloads fail readiness.

## 20. Observability and Operations

A declarative system should emit enough signals to answer:

- Which specification is currently applied? Which version or commit?
- What did the tool plan?
- Which resources were created, updated, or deleted?
- Which states are waiting or blocked?
- Did errors occur at validation, provider, controller, or runtime?
- When was the last reconciliation?
- How long from request acceptance until Ready?
- What drift was detected and under which policy was it handled?

Logs, metrics, and traces should correlate with resource ID, request ID, generation, or commit SHA. Avoid generic messages like "apply failed" or "reconcile error"; record reason, error type, affected resource, and retryability.

## 21. Choosing Tools by Requirement

| Need | Suitable tool/model to consider | Reason |
| --- | --- | --- |
| Create networks, VMs, managed databases | IaC | Describes cloud resources and dependencies with plan/state |
| Configure packages and services on hosts | Configuration management | Modules can converge packages, files, and services |
| Run multi-container app on one host | Docker Compose | Concise description of services, volumes, and networks |
| Orchestrate workloads on a cluster | Kubernetes | Declarative API and controller loops |
| Manage custom business resources | Custom resource/controller | Encapsulates operational logic behind a schema-backed API |
| Compute datasets and relations | SQL/query engine | Describes query outcomes |
| Infer relationships from facts | Logic/rule engine | Declares facts and inference rules |
| Find configurations satisfying constraints | Constraint solver | Describes domains and constraints for solver resolution |

Choose by lifecycle and management boundaries. Do not use a continuous controller for changes needing per-instance human approval without an approval gate. Conversely, do not run a one-shot script when state must be maintained against continuous drift.

## 22. Checklist for Designing a Declarative Resource

When designing a new API or configuration, clarify:

1. At which resource granularity do users describe goals?
2. How are schemas and defaults defined?
3. Which fields are inputs; which are outputs/status?
4. Which tool owns the resource and each field?
5. Which dependencies are inferred automatically, and which must be declared?
6. Does the system run once via plan/apply or continuously reconcile?
7. How are drift detected and multiple writers handled?
8. What conditions count as Ready or converged?
9. Which errors retry, and which require human fixes?
10. Are actions idempotent and recoverable after restarts?
11. Does resource deletion involve retention, finalizers, or approvals?
12. Are dry-run, policy tests, integration tests, and convergence tests present?
13. Do logs, metrics, and status show progress alongside error causes?

## Conclusion

From IaC, configuration management, and Docker Compose to Kubernetes and custom resource controllers, declarative programming appears at many layers. IaC describes infrastructure resources and typically uses `plan/apply` with state; configuration tools describe required packages, files, and services; Compose describes container groups; controllers continuously coordinate observation and adjustment according to specs.

What they share is that users state the target state or relationship, while tools implement how to get there. Where they differ is management scope, execution timing, state, drift handling, lifecycles, and degree of automated convergence. By picking the right tool layer and clearly defining ownership, dependencies, policies, deletion, and operational observability, declarative specifications become contracts that can be reviewed, tested, and maintained in practice.
