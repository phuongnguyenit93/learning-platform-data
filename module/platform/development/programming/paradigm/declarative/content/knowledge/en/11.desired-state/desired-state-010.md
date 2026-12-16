# Distinguishing Declarative Infrastructure from One-Time Initialization Scripts

When creating servers, networks, databases, or deploying applications, two common ways of describing the work exist. We can write a sequence of commands to create and configure each component in order, or declare the state the system needs to reach and let an infrastructure tool execute it. The first approach is imperative; the second is declarative.

A one-time initialization script typically performs bootstrap steps when a new resource is created, such as installing packages, creating directories, writing configuration files, or registering services. Declarative infrastructure describes the desired resources and attributes across their entire lifecycle, such as having two application servers, using a private network, opening the right ports, and attaching an access policy. A declarative tool can compare actual state with desired state and then create, update, or delete resources to bring the system to the described state.

The two approaches can work together. What matters is identifying who owns the state of each component, when an operation gets re-run, and how the system handles changes or failures.

## 1. Two Ways to Describe the Same Goal

Suppose we need to deploy a web service with these requirements:

- A private network for the application.
- Two application servers.
- The service listens on port 8080.
- The service starts automatically when the machine reboots.
- The application runs version 2.4.

With an imperative approach, a script might execute step by step:

~~~bash
#!/usr/bin/env bash
set -euo pipefail

create_network
create_vm app-1
create_vm app-2
install_runtime
write_service_config
enable_service
start_service
~~~

The script describes the actions to invoke in a sequence. The author must decide which command runs first, how to check if resources already exist, how to update configuration, and how to handle a failed step.

With a declarative approach, configuration describes state:

~~~hcl
network "application" {
  private = true
}

service "web" {
  replicas = 2
  port     = 8080
  version  = "2.4"
  enabled  = true
}
~~~

This is a hypothetical example to illustrate the idea, not the syntax of a specific tool. The tool understands that the system needs a private network and a service with two replicas at version 2.4. It determines the necessary actions based on current state and provider capabilities.

| Aspect | Imperative script | Declarative infrastructure |
|---|---|---|
| Description | Steps to execute | State to reach |
| Ordering | Usually written explicitly in the script | Engine infers from dependency relationships |
| Re-running | Depends on script logic | Compares state and applies delta |
| Changes | Author usually adds update steps | Edit desired description and plan changes |
| Drift detection | Must check manually or add extra tooling | Tool can compare actual state against declaration |
| Resource deletion | Must write corresponding delete commands | Tool can infer how to handle resources no longer declared |

Declarative does not mean the engine performs no steps. The engine still must call APIs, run commands, or manipulate providers; the difference lies in users describing the outcome while the engine determines the action sequence to reach it.

## 2. What Is Desired State?

**Desired state** is the description of the state a system or resource should have at a point in time. It can include:

- Service replica counts.
- Image or software package versions.
- Network configuration and access permissions.
- Storage capacity.
- Enabled/disabled state of a component.
- Dependency relationships among resources.
- Security policies and operational limits.

Desired state answers "what should the system look like?". Actual state answers "what state is the system currently in?".

For example:

| Attribute | Desired state | Actual state |
|---|---|---|
| Replica count | 3 | 2 |
| Version | 2.4 | 2.3 |
| Service port | 8080 | 8080 |
| Status | Running | Running |

The system is missing one replica and running the wrong version. The engine can propose or execute changes to bring actual state closer to desired state.

Desired state is typically stored in configuration files, manifests, a control database, or a versioned state store. It should be treated as part of operational configuration, reviewed and change-managed like source code.

## 3. What Is a One-Time Initialization Script?

An initialization script (bootstrap script) is a program that performs tasks needed when an environment, server, or application is first created. For example:

- Installing runtimes and system packages.
- Creating service accounts.
- Creating data directories and setting permissions.
- Generating config files from templates.
- Registering services with monitoring systems.
- Running initial data preparation tasks.

A simple script:

~~~bash
#!/usr/bin/env bash
set -euo pipefail

apt-get update
apt-get install -y nginx
install -d -o www-data -g www-data /srv/web
cp /tmp/site.conf /etc/nginx/sites-available/site.conf
systemctl enable nginx
systemctl restart nginx
~~~

This script assumes running on a Linux machine using `apt` and `systemd`, and that `/tmp/site.conf` was already placed on the machine in an earlier step. It describes concrete bootstrap steps. When re-run, installing packages may be safe, yet writing files, changing permissions, or restarting services can produce side effects and must be verified per environment.

The term "one-time" describes the intent to run at a lifecycle milestone, such as the first boot of a new machine. It does not mean the script inherently runs strictly once. The invocation mechanism, machine metadata, orchestrator, or operator decides how many times it gets called.

A script may be invoked again due to machine reboots, redeployments, retries after failure, or manual runs by operators. Thus, if repeated execution can cause harm, explicit safeguards are needed.

## 4. The Reconciliation Loop in Declarative Systems

Many desired-state systems use a controller to continuously or on-demand compare actual state against desired state. This process is typically called **reconciliation**.

A high-level reconciliation loop:

~~~text
Read desired state
       |
       v
Observe actual state
       |
       v
Compute delta (diff)
       |
       v
Plan changes
       |
       v
Apply changes
       |
       v
Check result
       |
       +------> Reached? ------ Yes ------> Wait for event / next check
                  |
                  No
                  |
                  v
             Retry / report error
~~~

For instance, configuration asks for three replicas, yet only two exist in reality. The controller can ask the platform to create one more replica. When a machine fails, actual state diverges from desired state again; the next reconciliation pass can create a replacement machine.

Not every declarative infrastructure tool runs a continuous loop. Some tools like Terraform are typically invoked in explicit plan/apply sessions. Controllers like Kubernetes controllers watch state and continuously reconcile on events or check intervals. Understand a specific tool's operational model before expecting it to fix drift on its own.

### 4.1. Reconciliation Is Not Re-running the Whole Script

A good controller observes state and performs only the necessary changes. If resources are already right, the reconciliation pass may need no action.

For example:

- Desired replicas = 3, actual replicas = 3: no need to create more.
- Desired replicas = 3, actual replicas = 2: create one replica.
- Desired replicas = 3, actual replicas = 4: scale down to three per controller policy.

This allows the system to react to drift and failures occurring after bootstrap. A script running at initialization typically exits after finishing its steps; it does not inherently continue monitoring and repairing state when the system changes later.

## 5. Drift: Actual State Diverges from Declaration

**Configuration drift** occurs when actual state differs from desired state or the approved canonical configuration.

For example:

- Someone manually edits a firewall and opens extra ports.
- A host's runtime version is altered.
- Service replica count is lowered outside the management system.
- A resource is deleted directly in the cloud console.
- Access permissions are granted without updating configuration.

A one-time bootstrap script generally does not detect these changes after exiting. Detecting them requires another inspection job, scheduled script runs, or a configuration management system.

A declarative desired-state tool can detect drift when comparing actual state with configuration. Depending on the tool and operating mode, it can:

- Report the discrepancy only.
- Generate a plan for operators to review.
- Auto-fix back to desired state.
- Ignore attributes configured as managed by another system.

Not all drift should be auto-remediated. A manual change may be an emergency measure under investigation. Drift policies must define who is allowed to alter state and how changes are merged back into the canonical configuration source.

## 6. Idempotence and Convergence

These two concepts are often mentioned together, though they are not synonymous.

### 6.1. Idempotence

An operation is **idempotent** if applying it multiple times with the same input does not alter the outcome after the first run:

\[
f(f(s))=f(s)
\]

For example, the operation "ensure directory `/srv/web` exists" can be idempotent:

~~~bash
install -d /srv/web
~~~

Running it multiple times still ensures the directory exists. Meanwhile, the command "append a line to the end of a file" may not be idempotent:

~~~bash
echo "worker_processes 4;" >> /etc/nginx/nginx.conf
~~~

Each re-run can add a duplicate line.

### 6.2. Convergence

**Convergence** is the ability of a system to progress toward the desired state over one or more adjustment cycles. A controller may need multiple reconciliation passes because resources are provisioned asynchronously, services are not ready yet, or external dependencies have not finished.

Idempotence makes retries safe, whereas convergence describes the whole system progressing toward the target state. An individual operation can be idempotent while the overall system fails to converge if two controllers continuously overwrite each other or a dependency always fails.

### 6.3. Bootstrap Scripts Should Also Be Idempotent When Possible

Even when intended to run once, a bootstrap script can still be invoked again due to retries or recovery. It can be written to check before mutating:

~~~bash
#!/usr/bin/env bash
set -euo pipefail

if ! command -v nginx >/dev/null 2>&1; then
  apt-get update
  apt-get install -y nginx
fi

install -d -o www-data -g www-data /srv/web

install -m 0644 /tmp/site.conf \
  /etc/nginx/sites-available/site.conf

systemctl enable nginx
systemctl reload-or-restart nginx
~~~

This example reduces some repeated impacts, yet does not automatically guarantee safety in every scenario. If the config file changes, decide when to reload; if the package manager is locked or partially installed, a retry policy is needed; if the script stops midway, subsequent runs must check actual state before continuing.

Idempotence must be designed around the semantics of each operation, not just by checking a marker file.

## 7. Lifecycle Comparison: Bootstrap vs. Continuous Management

| Question | One-time initialization script | Desired-state controller / IaC |
|---|---|---|
| When does it run? | Usually at creation or bootstrap milestone | When plan/apply is invoked or when controller receives events/intervals |
| Purpose | Prepare initial environment | Maintain resources per description |
| After completion | Usually exits | May continue watching or be invoked again on subsequent changes |
| Drift | Does not detect automatically without separate check steps | Can detect via comparison |
| Retry | Must be designed inside the script or caller | Engine/controller usually has retry mechanisms, yet error handling is still needed |
| Version changes | Requires adding upgrade logic or running a new script | Edit desired state and apply changes |
| Resource deletion | Requires separate cleanup commands | Can be inferred from removing resource from config, per tool policy |
| State | May rely on logs, markers, or external metadata | May have state/registry and resource lifecycle tracking |

Scripts are not limited strictly to initialization. There can be scheduled scripts, upgrade scripts, or audit scripts. The comparison table focuses on one-time bootstrap scripts versus state-maintaining declarative systems.

## 8. Dependencies and Execution Order

An application may depend on networks, disks, accounts, databases, and secrets. In scripts, authors usually order commands sequentially:

~~~bash
create_network
create_database
create_service_account
deploy_application
~~~

If the order is wrong, the application might be deployed before the database is ready.

In the declarative model, dependencies are represented as a graph. The engine orders resources appropriately:

~~~text
Network
   |
   +------> Database
   |           |
   |           v
   +------> Application
               |
               v
             Service
~~~

The dependency graph tells the engine which resources must exist first. Independent resources can be processed in parallel if the tool and provider permit.

However, resource dependency does not equal business readiness. A database resource being created does not mean the database accepts connections; a running process does not mean the application is ready for requests. Health checks, readiness probes, or meaningful verification steps are needed.

Do not create artificial dependencies solely to force ordering if that relationship does not truly exist. Excessive dependencies reduce parallelism and can mask readiness issues.

## 9. Example: Declaring VMs and Bootstrapping the Application

In practice, a declarative tool can create infrastructure, followed by `cloud-init` or a bootstrap script to install initial software.

Hypothetical infrastructure config example:

~~~hcl
resource "example_instance" "web" {
  count         = 2
  image         = "linux-image-v3"
  instance_type = "small"

  network_id = example_network.app.id
}
~~~

The declaration specifies needing two instances with the chosen image and machine type, attached to the application network. The example assumes `example_network.app` is declared elsewhere in configuration. The IaC tool manages the lifecycle of these instances per its config and state.

A bootstrap script passed to new machines:

~~~bash
#!/usr/bin/env bash
set -euo pipefail

apt-get update
apt-get install -y openjdk-21-jre
install -d /opt/web
install -m 0644 /tmp/web-service.jar /opt/web/service.jar
systemctl enable web-service
systemctl start web-service
~~~

The script prepares the runtime and installs the app on each new machine. When changing the image, instance count, or machine type, infrastructure config expresses the new desire. When changing how the app is installed on new machines, the bootstrap script must be updated or moved to a proper configuration management tool.

The example assumes the image or a prior bootstrap step already installed the `web-service.service` unit file so `systemd` knows how to run the app. The script only installs the runtime and artifact, then enables the service. If the unit file does not exist yet, `systemctl enable/start` will fail; the unit file must be created and installed before those commands.

This example also shows a limitation: if the script only runs at instance creation, updating `service.jar` on existing machines may require a separate deployment pipeline. Changing an instance's desired state does not automatically mean re-running the entire bootstrap script, unless the integration mechanism is explicitly designed that way.

## 10. Declarative Infrastructure Does Not Eliminate Scripts

A declarative system can still invoke scripts or provisioners to execute tasks providers do not support directly. However, using scripts for every change can turn the model into an imperative command sequence wrapped inside a declarative tool.

When that happens, the engine struggles to know:

- Which step the script reached.
- Which side effects occurred outside state.
- Whether retrying is safe.
- How to reverse changes.
- How to detect drift created by others.

Therefore, prefer native resources/providers for long-lived resources like networks, VMs, firewalls, database instances, access permissions, and storage. Scripts fit better for bootstrap steps or well-scoped custom tasks that have checks and observability.

This is a design principle, not an absolute ban. Some platforms require scripts for installing agents, registering nodes, or preparing data not covered by declarative APIs.

## 11. State and Source of Truth

IaC tools typically store state to map logical configurations to real resources in providers. State can hold:

- Provider resource identifiers.
- Observed attributes or managed values.
- Relationships among resources.
- Metadata for planning changes.

State is not necessarily the complete current truth. Resources can change outside the tool, provider data can update slowly, or some attributes are not refreshed completely. Tools must refresh or query providers to detect discrepancies.

With Kubernetes-style controllers, the API server stores desired objects and controllers observe related resource states. Controllers typically use metadata, status, and observations from other APIs to decide next actions.

A resource should have a clear owner. If Terraform, a controller, and a manual script all manage the same attribute, they may continually overwrite one another. Clarify:

- Which system is the canonical declarative source?
- Which component has authority to alter the attribute?
- Are manual changes permitted?
- How are valid changes brought back into canonical configuration?

## 12. Retries, Mid-Run Failures, and Safety

No deployment system guarantees every step succeeds on the first try. APIs can time out, hosts may not be ready, package repositories may be temporarily unreachable, or credentials may expire.

For imperative scripts, examine:

- Which commands can be re-run safely?
- If the script stops after step three, where does the next run start?
- Are checkpoints needed?
- Are any steps irreversible?
- How do you determine state after failure?

With declarative tools, the engine typically retains resource tracking and can replan. Yet do not assume every operation rolls back automatically. Some changes already executed by providers cannot be reversed; the next apply must re-read actual state and compute a new plan.

Safer practices:

1. Use idempotent operations whenever possible.
2. Break deployments into small units with observable states.
3. Configure timeouts, bounded retries, and backoff for transient errors.
4. Distinguish transient errors from configuration or business errors.
5. Verify state after mutation operations.
6. Log with correlation IDs and resource details.
7. Have recovery procedures when part of a deployment succeeded.

## 13. Resource Deletion and Lifecycles

Declarative infrastructure typically manages creation, updates, and deletion of resources. If a resource is removed from the desired description, the tool may propose deleting it if within managed scope and permitted by policy.

This requires caution for stateful resources:

- Databases may hold irreplaceable data.
- Storage volumes may need to be retained after deleting hosts.
- IPs or DNS records may still be used by other systems.
- Secrets may need rotation rather than immediate deletion.

Tools usually offer protection policies, lifecycle rules, or retain/destroy options. Operators must read plans before applying destructive changes.

Bootstrap scripts generally do not manage the entire cloud resource lifecycle. If cleanup is needed, a separate teardown script or workflow is required. Deleting a host also does not necessarily delete previously created databases, volumes, or DNS entries.

## 14. Secrets and Sensitive Information

Desired-state files are usually stored in Git, so passwords, private keys, tokens, or credentials should not be written directly into config files.

Reference secrets from a secret management system or use platform secret references. Additionally:

- Restrict state read access since state may hold sensitive values.
- Do not print secrets to logs when scripts fail.
- Avoid passing secrets on command lines if process lists can expose them.
- Rotate credentials per policy.
- Separate infrastructure deployment permissions from application data read permissions where possible.

Bootstrap scripts should receive secrets through protected channels, write them to locations with restricted permissions, and avoid leaving unnecessary temporary copies.

## 15. When to Use Which Approach?

| Need | Typically fitting approach | Reason |
|---|---|---|
| Create networks, subnets, firewalls, VMs | Declarative infrastructure | Long-lived, needs review and drift detection |
| Maintain service replica counts | Desired-state controller | Can auto-adjust when actual state diverges |
| Install initial agent on new machine | Bootstrap script or golden image | Preparation step at initialization milestone |
| Create initial directory structure | Idempotent script or config management | Specific OS-level task |
| Update application version | Deployment pipeline or controller | Needs rollout, health, and rollback management |
| Run data migrations | Versioned migration tool | Needs ordering, history, and once-per-version control |
| Rotate secrets | Secret manager and deployment workflow | Needs lifecycle and access control |
| Fix firewall drift | Desired-state reconciliation | Needs comparison against canonical config |

Mature systems typically combine multiple tools. IaC creates resources, bootstrap prepares new machines, pipelines deploy app versions, controllers maintain replica counts, and migration tools manage data schema changes.

## 16. Data Migrations Are a Special Case

Database migrations are usually not like ensuring a configuration attribute holds a desired value. A migration can alter structure or data by version:

- Adding new columns.
- Transforming legacy data.
- Creating indexes.
- Renaming tables.
- Dropping deprecated columns.

Migrations typically need version history to know which steps have already been applied. Blindly re-running migrations can cause errors or unintended data modifications.

A migration tool ensures each version is marked and applied in sequence. This manages historical transitions, unlike continuously forcing an infrastructure attribute to a current target value.

Do not use a bootstrap script without version tracking to manage long-term schema changes. Use migration tools, transactions, and compatibility strategies between old and new application versions.

## 17. Kubernetes and Terraform Illustrate Two Declarative Operation Styles

### 17.1. Kubernetes Controllers

A manifest can declare desired replica counts:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: web
spec:
  replicas: 3
  selector:
    matchLabels:
      app: web
  template:
    metadata:
      labels:
        app: web
    spec:
      containers:
        - name: web
          image: example/web:2.4
~~~

The manifest states the Deployment needs three Pods running the chosen image. The Deployment controller manages the ReplicaSet matching the template; the ReplicaSet controller maintains Pod count per `replicas`. If a Pod is deleted, the ReplicaSet controller can create a replacement Pod.

The controller does not necessarily mutate old Pods in place. It can create new Pods from the template and replace old Pods per rollout strategy.

### 17.2. Terraform

Terraform uses declarative config to describe resources. Running `plan` compares configuration, state, and provider info to propose changes. Running `apply` executes the selected plan.

Terraform is not by default a continuously running background controller fixing every drift. Operators or pipelines must re-run the `plan/apply` workflow on schedule or on change. State backends and locking coordinate runs, especially when multiple people collaborate.

Both examples declare state, yet their control models differ: Kubernetes controllers continuously reconcile across controller lifecycles; Terraform typically operates in deliberate `plan/apply` sessions.

## 18. Designing a Clear Boundary Between Infrastructure and Bootstrap

To avoid multiple systems managing the same state, partition responsibilities:

~~~text
Configuration Repository
       |
       v
IaC / Infrastructure Controller
       |
       +--> Network, VM, Storage, Firewall
       |
       v
Bootstrap / Image Build
       |
       +--> Runtime, Agent, directories, host config
       |
       v
Application Deployment
       |
       +--> Artifact, version, rollout
       |
       v
Runtime Controller / Monitoring
       |
       +--> Desired replicas, health, alerts
~~~

A reasonable split:

- IaC manages infrastructure resources and long-lived attributes.
- Image builds or bootstrap manage OS preparation.
- Pipelines or app deployers manage artifacts and versions.
- Controllers manage the runtime state they own.
- Migration tools manage schema change history.

This is just one organizational pattern. Real boundaries depend on the platform, yet every attribute needs one primary managing source to prevent conflicts.

## 19. Checklist Before Choosing Script vs. Desired State

Before implementing, answer:

1. Is this a long-lived resource or a task occurring only at initialization?
2. Who is the source of truth for current state?
3. If someone edits manually, must the system detect or revert that change?
4. Is the operation safe to retry or re-run?
5. If progress stops midway, how do we tell which steps completed?
6. Are there ordering or readiness dependencies among resources?
7. Can changes cause data loss or downtime?
8. Is plan review required before applying?
9. How are secrets and state protected?
10. Who is responsible for handling drift and post-deployment incidents?

If the central question is "which resources and attributes must the environment always have?", the desired-state model usually fits. If the question is "at creation time, what preparation steps must run?", a bootstrap script may fit. If a task must run strictly once per version, like data migrations, use a dedicated history-tracking mechanism.

## 20. Common Misconceptions

**Assuming declarative infrastructure performs no actions.** The engine still calls APIs or runs operations; users just avoid writing out the entire command order manually.

**Assuming every declarative tool continuously auto-fixes drift.** Some tools only compare and mutate when `plan/apply` is invoked; other controllers reconcile continuously.

**Assuming an initialization script runs strictly once.** It may be retried, re-run on host reboot, or invoked manually. Design proper guards and idempotence.

**Assuming idempotent equals convergent.** Idempotence concerns repeating one operation; convergence concerns the entire system reaching target state.

**Assuming bootstrap scripts replace long-term configuration management.** Scripts that exit after running usually do not watch and fix drift later.

**Assuming removing a resource from a declarative file is always safe.** Tools may propose destroy; check data, dependencies, and lifecycle policies.

**Assuming resource creation order guarantees service readiness.** Creating a database does not mean the database accepts connections; check readiness.

**Assuming scripts invoked from IaC have all their effects tracked in state.** Tools may not fully track changes made outside providers by scripts.

## 21. Conclusion

Declarative infrastructure describes resources and desired state so an engine compares against actual state, plans, and executes needed changes. A controller may keep reconciling to fix drift; a session-based IaC tool using `plan/apply` may require re-running as needed. Bootstrap scripts describe preparation steps at a lifecycle milestone and usually exit once complete.

Scripts remain useful for initial setup, custom tasks, and steps not covered by providers. Still, account for retries, partial states, side effects, and repeatability. Idempotence makes operations safer; convergence drives the system to desired state. When ownership is clearly divided among IaC, bootstrap, app pipelines, controllers, and migration tools, systems become easier to review, recover, and operate.
