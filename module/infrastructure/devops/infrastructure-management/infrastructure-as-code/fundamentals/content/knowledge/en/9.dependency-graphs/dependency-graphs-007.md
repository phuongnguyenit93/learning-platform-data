# A Created Resource Is Different from a Service Ready for Use

When deploying infrastructure with Infrastructure as Code (IaC), a command creating a virtual machine or database may succeed while the application is still unusable. The virtual machine already reports `running` while the OS is still initializing; the SSH port is open yet the web service has not finished loading its configuration; the database has been provisioned yet data restoration is not complete; the load balancer exists yet has no healthy backends.

**Successfully creating a resource does not mean the service is ready to serve requests.** Resource creation is one step in the infrastructure lifecycle. Readiness also depends on OS boot, software installation and configuration, network connectivity, data dependencies, health checks, and the ability to handle real requests.

In IaC, the dependency graph arranges the order of operations across resources. However, a dependency edge only guarantees that the tool executes operations in the order it understands; that edge does not itself prove the service at the application layer is ready. To orchestrate properly, teams must define completion criteria at each layer and verify readiness using appropriate signals.

## Distinguishing Resource Creation from Readiness

A deployment typically passes through several states. Platforms may label these states differently, yet operationally they can be distinguished as follows:

| Stage | What has happened? | What may still not be ready? |
|---|---|---|
| Request accepted | API accepts the resource creation or update request | Resource may not exist or be provisioned yet |
| Resource provisioned | Platform has created the object and assigned an identifier | Resource may still be in provisioning or pending state |
| Control plane reports ready | Platform API reports the resource reached its target state, e.g., `available` or `active` | OS, agent, or data plane may not be operational yet |
| Operating system reachable | Machine responds over SSH, WinRM, or management protocol | Cloud-init, packages, configuration, and application may still be starting |
| Application process running | Service or container has started | Application may not yet connect to database, cache, or external services |
| Readiness satisfied | Health check confirms the application can receive expected traffic | Other features or optional dependencies may still be inactive |

For example, a cloud API may return virtual machine details with status `running`. That status usually indicates the machine has started at the platform layer. It does not confirm that cloud-init has finished, packages are installed, application configuration is valid, or the HTTP endpoint returns the right response.

Similarly, a managed database service reported as `available` by the provider may be ready at the managed service layer. Even so, the application may still fail to connect due to security groups, DNS, routes, accounts, database permissions, or connection limits. You must check the conditions the application actually needs.

## Readiness Layers to Consider

Readiness is not a single state applicable to every system. Depending on the resource and intended purpose, teams may need to verify one or more layers:

1. **Control-plane readiness:** the provider's management API reports that resource provisioning is complete and ready for further configuration.
2. **Network readiness:** DNS resolves properly, routes exist, firewalls permit traffic, and endpoints are reachable from where the application runs.
3. **Machine readiness:** the host has booted, the OS is operational, and management protocols like SSH or WinRM respond.
4. **Bootstrap readiness:** cloud-init, startup scripts, agents, or initial setup steps have completed.
5. **Process readiness:** the application process is running and does not exit immediately after startup.
6. **Dependency readiness:** the application can connect to the database, cache, message broker, DNS, secret manager, or services it requires.
7. **Application readiness:** an endpoint or business check confirms the application can process requests under defined conditions.
8. **Traffic readiness:** the load balancer, ingress, or service discovery recognizes the instance as healthy and can route traffic to it.

Not every deployment needs to wait for every layer. For instance, a module that only creates a storage bucket may only need API and access verification. A web application cluster may need to wait for nodes, network plugins, DNS, storage, workloads, and ingress to all become operational. Wait conditions should match the purpose of the next step.

## The Dependency Graph Controls Order, Not Service Health

A dependency graph models relationships between resources or operations. In Terraform, an attribute reference between resources typically creates an implicit dependency. `depends_on` can declare an explicit dependency when a relationship cannot be expressed through data references.

For example, a subnet references a VPC ID, so Terraform knows the VPC must be created before the subnet. An instance references a subnet and security group, so those resources are created before the instance is configured. The graph also helps Terraform determine update and destruction ordering.

```mermaid
flowchart TD
    A[VPC] --> B[Subnet]
    A --> C[Security group]
    B --> D[Virtual machine]
    C --> D
    D --> E[Operating system bootstrap]
    E --> F[Application process]
    F --> G[Application readiness check]
    G --> H[Load balancer traffic]
```

Edges from VPC to subnet and from subnet/security group to virtual machine can be represented directly by resource references in IaC. Steps such as OS bootstrap, application startup, and endpoint verification usually belong to a separate configuration or deployment workflow. Not all of these steps exist as resources in the Terraform graph.

A successful `terraform apply` usually means the provider completed the operations requested for those resources and Terraform updated state. Providers may run polling or waiters to wait for the platform API to report a target status. However, how long and how deeply they wait varies by provider and resource. Even when a provider waits until `running` or `available`, that is still typically a lifecycle state reported by the control plane—not the result of an application business-logic check.

Therefore, distinguish between:

- **Resource dependency:** resource A must exist or be configured before operating on B.
- **Service readiness condition:** a specific endpoint or check must succeed before proceeding to the next step.
- **Deployment acceptance criteria:** the system must meet functional, performance, or availability standards before receiving production traffic.

An accurate resource graph is a necessary foundation, yet readiness must be verified at its corresponding layer.

## Implicit References and `depends_on` in Terraform

Prefer expressing dependencies via attribute references. Example:

```hcl
resource "aws_vpc" "application" {
  cidr_block = "10.40.0.0/16"
}

resource "aws_subnet" "application" {
  vpc_id     = aws_vpc.application.id
  cidr_block = "10.40.1.0/24"
}
```

Terraform infers that the subnet depends on the VPC through `aws_vpc.application.id`. During creation, the VPC is processed before the subnet; during destruction, the order reverses so the subnet is destroyed before the VPC.

`depends_on` is meant for real dependencies that cannot be expressed through attribute references. For example, an instance needs a policy attachment applied before booting so the workload has permission to fetch data from another service:

```hcl
resource "aws_iam_role_policy_attachment" "application_access" {
  role       = aws_iam_role.application.name
  policy_arn = aws_iam_policy.application_access.arn
}

resource "aws_instance" "application" {
  ami                  = var.application_ami_id
  instance_type        = var.instance_type
  iam_instance_profile = aws_iam_instance_profile.application.name

  depends_on = [
    aws_iam_role_policy_attachment.application_access
  ]
}
```

This snippet illustrates the ordering relationship between the attachment and the instance. It does not guarantee the application inside the instance has obtained credentials or called the API successfully. After the machine starts, runtime identity and actual access permissions still need verification.

Do not add `depends_on` to every resource just to make the graph look tidy. Overly broad dependencies make plans harder to read, reduce parallelism, and cause changes on one resource to trigger re-reads or updates across unrelated resources. Use data references where possible and explicit dependencies only when there is a clear technical reason.

## Provider Waiters and Timeouts

Many providers include mechanisms that wait for a resource's status after submitting create, update, or delete requests. For instance, a provider may poll an API until a virtual machine reaches `running`, a database reaches `available`, or a cluster becomes active.

These waiters are helpful because cloud APIs often work asynchronously: the creation request is accepted first, and provisioning happens afterward. Instead of returning immediately, the provider waits for the target status within a bounded window.

Resources may also allow configuring timeouts for create, update, or delete operations. Timeouts should match realistic provisioning times and pipeline limits. Setting timeouts too short causes false failures while services are still initializing normally; setting them too long leaves pipelines hanging when resources actually fail.

Example timeout configuration using syntax supported by some resources/providers:

```hcl
resource "aws_db_instance" "application" {
  identifier        = "application-db"
  engine            = "postgres"
  instance_class    = var.database_instance_class
  allocated_storage = 50

  username = var.database_username
  password = var.database_password

  timeouts {
    create = "90m"
    update = "90m"
    delete = "90m"
  }
}
```

This is a simplified example illustrating the timeout concept; a real database configuration needs required attributes, secure secret management, and verification against your provider version's capabilities. Not every resource supports a `timeouts` block or the same operation names.

Even after a provider waiter finishes, teams still need to check conditions beyond the waiter's scope, such as application connectivity, database schemas, access permissions, or health endpoints.

## Why Waiting for an Open Port Is Not Enough

A TCP check can confirm that a port is listening. It does not necessarily prove the service handles requests properly.

For example, port 8080 may be open while:

- The application has not finished loading its configuration or cannot connect to the database.
- The web server returns HTTP 500 due to missing environment variables.
- The process is starting up but has not loaded initial data or caches.
- The endpoint only responds locally on the node while the load balancer cannot reach it.
- The application returns HTTP 200 on the root page even though core business functionality is failing.

Therefore, use multiple appropriate verification levels:

| Check | What does it confirm? | Limitations |
|---|---|---|
| DNS lookup | Service name resolves | Does not prove endpoint is reachable |
| TCP connect | A connection can be established to the port | Does not prove protocol or application works properly |
| SSH/WinRM check | Machine is accessible for administration | Does not prove application is ready |
| HTTP health endpoint | Application returns status per health-check contract | Depends on endpoint quality and what dependencies it checks |
| Synthetic transaction | A representative business workflow can complete | Slower and requires safe test data |
| Load balancer health | Backend is deemed healthy enough by the load balancer to receive traffic | May differ from end-to-end business functionality |

Health endpoints should reflect their exact purpose. Readiness endpoints can check mandatory dependencies such as the database or message broker. Liveness endpoints should determine whether the process is still alive and able to keep running. Avoid making liveness overly dependent on external services, because an outage in one dependency could cause many instances to restart simultaneously and worsen the incident.

## Waiting for Hosts and Services with Ansible

After IaC creates virtual machines, a configuration management tool such as Ansible can wait for hosts to become reachable before installing or checking the application. The `wait_for` module can wait on a TCP port, file, or host condition.

Example waiting for SSH to open from the control node:

```yaml
---
- name: Wait for new web hosts
  hosts: web
  gather_facts: false
  tasks:
    - name: Wait until SSH is reachable
      ansible.builtin.wait_for:
        host: "{{ ansible_host | default(inventory_hostname) }}"
        port: 22
        state: started
        delay: 5
        timeout: 300
      delegate_to: localhost
      become: false
```

This task confirms the control node can open a TCP connection to SSH. It does not confirm successful login or application readiness. Afterward, Ansible can gather facts, configure the host, and run health checks.

Example checking the application's local readiness endpoint:

```yaml
- name: Wait for application readiness
  hosts: web
  gather_facts: false
  tasks:
    - name: Check application health endpoint
      ansible.builtin.uri:
        url: http://127.0.0.1:8080/health/ready
        method: GET
        status_code: 200
        return_content: false
      register: app_health
      retries: 30
      delay: 10
      until: app_health.status == 200
```

The second task waits for the endpoint to return HTTP 200, up to a maximum duration determined by retry count and delay. The endpoint must be designed to return statuses matching readiness. If the application uses HTTPS, validate certificates against the proper trust store rather than disabling TLS verification.

When running via Ansible, distinguish between port-wait timeouts, HTTP request timeouts, and total job timeouts. Without per-layer bounds, one broken host can stall a pipeline too long. Log the host, endpoint, and last error to aid troubleshooting.

## Cloud-init and Startup Scripts

Cloud-init or startup scripts are commonly used to initialize hosts on first boot: creating users, installing packages, writing config files, registering agents, or starting applications. Cloud APIs may report an instance as running while cloud-init is still executing these steps.

If the next deployment step depends on cloud-init, require a clear completion signal. On some Linux systems using cloud-init, you can check status with:

```bash
cloud-init status --wait
```

This command waits for cloud-init stages to finish and returns the status. Verify that the OS image has cloud-init installed and its version supports this flag. If startup scripts are managed by another platform mechanism, use its corresponding status mechanism or logs.

Do not simply wait a fixed amount of time and assume bootstrap finished. Package installation times vary with system load, mirror speed, image size, or network issues. A meaningful completion signal catches both success and failure.

Startup scripts must also be designed to run safely under the platform's model. If a script may run again, ensure operations are idempotent or record completion status. If it runs only once, establish a controlled error-recovery and re-run procedure.

## Kubernetes Readiness, Startup, and Liveness Probes

In Kubernetes, a Pod status of `Running` does not mean the container is ready to receive traffic. Kubernetes provides three main probe types to evaluate container lifecycle:

- **Startup probe:** used for slow-starting applications. Until the startup probe succeeds, kubelet does not run liveness or readiness probes for that container.
- **Readiness probe:** determines whether a container is ready to accept traffic. Pods that are not Ready are generally excluded from a Service's active endpoint list.
- **Liveness probe:** determines whether a container needs to be restarted when its process hangs or cannot recover on its own.

Example configuration:

```yaml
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
          image: example.invalid/web:1.4.0
          ports:
            - name: http
              containerPort: 8080
          startupProbe:
            httpGet:
              path: /health/startup
              port: http
            periodSeconds: 10
            failureThreshold: 30
          readinessProbe:
            httpGet:
              path: /health/ready
              port: http
            periodSeconds: 5
            failureThreshold: 3
          livenessProbe:
            httpGet:
              path: /health/live
              port: http
            periodSeconds: 10
            failureThreshold: 3
```

This is an illustrative configuration; images and endpoints must be replaced with real values. The startup probe gives the application an extended startup window. The readiness probe checks its ability to accept traffic. The liveness probe should only check whether the process is alive and capable of self-recovery.

If the readiness probe fails, Kubernetes keeps the Pod unready and stops routing Service traffic to that Pod while the container keeps running. If the liveness probe fails repeatedly past its threshold, kubelet restarts the container. Overly sensitive probes or checking external dependencies inappropriately can trigger restart loops and reduce availability.

## Readiness of Dependent Services

An application may require several different services before it is considered ready. Distinguish mandatory dependencies from optional dependencies.

For example, a web application might depend on:

| Dependency | Condition to check | Action when not ready |
|---|---|---|
| DNS | Database or API hostnames resolve properly | Bounded retry, inspect resolver and zone |
| Database | Connectable, authentication succeeds, schema compatible | Wait for database, run migrations separately, or halt deployment |
| Cache | Connectable if cache is mandatory | Wait for endpoint or use degraded mode if design permits |
| Message broker | Connected and publish/consume permissions confirmed | Wait for broker or keep consumer unready |
| Secret manager | Required secrets retrieved using workload identity | Check IAM, endpoint, and read permissions; never log secrets |
| Object storage | Required bucket/container accessible | Check policy, endpoint, and access permissions |
| Load balancer | Backend evaluated as healthy | Check health path, security rules, and cross-zone connectivity |

Do not let every dependency strip the application of readiness if the application can continue serving partial functionality. For instance, if an email-sending service is temporarily down without affecting data reads, the application can continue accepting traffic and queue email tasks. Conversely, if the database is a mandatory data store, readiness may need to reflect database connectivity.

Readiness should match the system's failure-handling design. If every Pod probes an unstable external service and marks itself NotReady simultaneously, the entire application can be pulled from the load balancer even though the processes themselves are healthy. Design appropriate timeouts, retries, circuit breakers, and degraded modes.

## Eventual Consistency and Propagation Delay

Some platforms update state across multiple internal services. An API may confirm a change was accepted while other components take time to observe that change. This is a form of eventual consistency.

Examples:

- Firewall rules are created but not yet applied to every network node.
- DNS records are updated while resolvers or caches still hold stale values.
- IAM policies are attached yet new permissions are not active across every API.
- Load balancers receive new targets yet health checks need several intervals to mark targets healthy.
- Databases report available while schema initialization or data sync is still running.

Therefore, do not assume an API call returning success means all components observe the result. Use waiters or health checks at the right points, and design bounded retries.

Retries should use backoff to avoid flooding an overloaded service. For distributed systems, add jitter so multiple clients do not retry in lockstep at the exact same moment. Distinguish transient errors like timeouts or HTTP 503 from permanent errors like misconfiguration, permission denied, or nonexistent endpoints. Infinite retries will not turn a bad configuration into a good one.

## `time_sleep` Does Not Replace a Readiness Check

A common habit is adding a fixed wait after creating a resource:

```hcl
resource "time_sleep" "wait_for_boot" {
  depends_on      = [aws_instance.application]
  create_duration = "120s"
}
```

This resource waits a full 120 seconds after its dependency completes. It does not check SSH, cloud-init, the application process, or a health endpoint. If the machine boots in 20 seconds, the pipeline wastes time waiting; if the application takes 5 minutes or fails, after 120 seconds there is still no evidence of readiness.

`time_sleep` can be helpful in specific situations when adding a buffer for a system with a known propagation delay and no better observability signal. However, do not use it as the sole criterion for confirming service readiness. Prefer provider-supported waiters, platform status signals, or meaningful health checks.

## Organizing Deployment Steps into Stages

An IaC and application deployment workflow can be split into stages so each stage checks one type of readiness:

1. **Provision:** create networks, security rules, compute, databases, storage, and foundational resources.
2. **Wait for infrastructure:** wait for provider waiters or APIs to report target resource states.
3. **Bootstrap:** wait for cloud-init/startup scripts, SSH/WinRM, and OS configuration.
4. **Deploy:** install or start the application, supply secrets, and apply runtime configuration.
5. **Verify application:** test health endpoints, mandatory dependencies, and representative behavior.
6. **Enable traffic:** register targets or open traffic once instances are healthy.
7. **Observe:** monitor errors, latency, logs, metrics, and post-traffic status.

```mermaid
flowchart TD
    A[Terraform plan/apply] --> B[Provider confirms resource]
    B --> C[Wait for host and bootstrap]
    C --> D[Ansible or cloud-init completes]
    D --> E[Deploy application]
    E --> F[Health check and dependency check]
    F --> G{Readiness met?}
    G -- No --> H[Bounded retry or stop to diagnose]
    H --> F
    G -- Yes --> I[Add to load balancer]
    I --> J[Post-deployment monitoring]
```

In a pipeline, you can separate the provisioning job from the configuration/deployment job. The later job consumes validated outputs from the earlier job, such as host addresses, DNS names, or cluster IDs. Passing outputs must protect sensitive data and avoid depending on unstable log formatting.

Terraform focuses on managing resource lifecycles and its dependency graph. Orchestrating application installation, endpoint waiting, and functional tests is usually better suited to configuration management tools, deployment pipelines, orchestrators, or dedicated test runners. This keeps each layer responsible for the state signals it can reliably observe.

## Handling Timeouts and Partial Deployments

A deployment may succeed in several steps and then fail at a readiness step. For example, a virtual machine is created and state is updated, yet cloud-init fails while downloading packages. If the pipeline is re-run, the tools must recognize the existing machine and resume configuration rather than creating duplicate machines.

To handle partial states:

- Design bootstrap and configuration tasks to be safe to re-run.
- Record clearly which steps succeeded and which failed; retain sufficient logs to identify root causes.
- Apply layered timeouts: provisioning, machine reachability, bootstrap, application, and health check.
- Use bounded retries for transient errors; fail fast on configuration or permission errors that cannot self-heal.
- Avoid deleting already-created resources solely because a health check failed, unless rollback procedures explicitly define that action as safe.
- Provide a way to resume from current state and a way to restore service if changes cause disruption.
- Re-verify readiness after fixing errors before opening traffic.

Do not use long timeouts to hide startup failures. If a service repeatedly fails readiness, surface contextual errors such as unresponsive endpoints, invalid certificates, rejected database connections, or failed schema migrations.

## Observing and Diagnosing Readiness

Readiness checks must provide enough information for operators to distinguish an uncreated resource, an unreachable host, and an unhealthy application. A useful set of signals includes:

- **Platform status:** resource state from the cloud or virtualization API, provisioning duration, and control-plane errors.
- **Machine status:** boot timestamp, cloud-init logs, SSH/WinRM, CPU, memory, disk, and agents.
- **Application status:** process status, readiness endpoint, startup duration, exceptions, and application logs.
- **Dependency status:** connection errors for database, cache, broker, DNS, secret manager, and storage.
- **Traffic status:** target health, request success rate, latency, active connections, and 4xx/5xx errors.
- **Deployment metadata:** commit, image digest, plan ID, module version, apply timestamp, and approver.

Health endpoints should return meaningful statuses without leaking sensitive information. Never expose passwords, connection strings, tokens, or unnecessary internal details in response bodies. Logs should record error codes and affected dependencies without printing secrets.

## Comprehensive Example: Deploying a Web Service

Suppose a team uses Terraform to create a VPC, subnets, security groups, three virtual machines, and a load balancer. Ansible configures Nginx and the application. The load balancer should only send traffic to hosts passing health checks.

Deployment flow:

1. Terraform creates the VPC, subnets, and security groups. Resource references define dependencies.
2. Terraform creates the virtual machines and load balancer. Providers wait for the lifecycle states supported by the cloud API.
3. The pipeline retrieves host addresses from outputs, checks DNS/routes, and waits for SSH to open.
4. Ansible runs bootstrap, installs the runtime, deploys configuration, and starts the application.
5. Ansible polls `/health/ready` on each host, retrying up to the configured timeout.
6. The load balancer health check evaluates targets against the configured endpoint and thresholds.
7. Only when a target is healthy does the team confirm traffic can be routed to that host.
8. Post-deployment, the pipeline or monitoring system tracks error rates, latency, and dependency health.

If a virtual machine is `running` yet `/health/ready` returns 503 because the database is not ready, the pipeline must not treat deployment as complete. The team checks whether the database is still provisioning, networking blocks the connection, or credentials are wrong. Once the cause is resolved, the health check runs again and the target enters service.

In this design, the Terraform dependency graph coordinates foundational resources; Ansible coordinates host configuration; application health checks verify service capability; and the load balancer gates traffic flow. Each step verifies a distinct condition and supplies a clear signal to the next step.

## Common Mistakes

- **Treating a successful `apply` as application readiness:** providers may only wait for control-plane status. Add host-level and application-level checks.
- **Using `depends_on` instead of health checks:** dependencies only govern operation order. Use readiness signals to confirm service health.
- **Checking only a TCP port:** an open port does not prove the application handles requests properly. Check endpoints or representative transactions.
- **Waiting a fixed duration:** startup times fluctuate and `sleep` fails to detect errors. Use waiters or bounded conditions.
- **Putting every dependency into readiness:** an optional service outage can take the entire application out of traffic. Distinguish mandatory dependencies from degradable features.
- **Using liveness to check external dependencies:** a database issue can force all containers into continuous restarts. Put appropriate dependency logic in readiness or circuit breakers.
- **Infinite retries:** pipelines can hang and hide configuration bugs. Use limits, backoff, and root-cause reporting.
- **Not handling partial states:** created resources with failed bootstrap may be duplicated on re-runs. Design idempotent operations and resume workflows.
- **Opening traffic before health checks pass:** unready instances can receive requests and increase user errors. Register or open traffic only after criteria are met.
- **Health endpoints always returning 200:** checks do not reflect real status. Define clear readiness criteria and test the endpoint.

## Service Readiness Verification Checklist

Before advancing to the next deployment step or opening traffic, verify the conditions appropriate to your system:

- Platform API reports resources reached target status with no pending provisioning operations.
- DNS, routes, firewalls, and security rules allow required connectivity paths.
- Hosts are reachable over management protocols if subsequent steps require remote configuration.
- Cloud-init or startup scripts finished with no unhandled errors.
- Packages, runtimes, certificates, config files, and services are in the desired state.
- Application responds on its health endpoint per the readiness contract.
- Mandatory dependencies are reachable using the runtime identity.
- Load balancer or service discovery marks instances healthy.
- Timeouts and retries are bounded; final errors contain enough context for diagnosis.
- Logs, metrics, and deployment version metadata have been recorded.
- Resume, rollback, or recovery plans exist when a readiness step fails.

## Conclusion

The dependency graph helps IaC arrange creation, update, and destruction order for resources. Resource status reported by providers or APIs only confirms conditions at the platform-managed layer. Machines, operating systems, bootstrap, applications, and dependencies may require additional time and separate checks before they are ready to accept traffic.

For reliable deployments, combine resource references and `depends_on` for infrastructure relationships, waiters/timeouts for resource lifecycles, configuration tools for host preparation, health checks for application verification, and load balancer checks before opening traffic. When every stage has explicit completion criteria, pipelines catch failures at the right layer, recover safely from failures, and avoid confusing "created" with "ready for use."
