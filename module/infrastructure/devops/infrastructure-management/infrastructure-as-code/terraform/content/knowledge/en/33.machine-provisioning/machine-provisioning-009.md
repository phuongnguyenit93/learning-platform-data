# Verifying a Machine Is Ready to Serve Instead of Relying Only on Creation Success

When using Terraform to provision servers, a `terraform apply` command finishing successfully indicates that the provider completed the operations requested for the resources and Terraform updated state. That outcome is not enough to conclude the machine is ready to receive traffic or run applications. A virtual machine may already be in the `running` state while the OS is still booting, cloud-init is still installing packages, a service has not opened its port yet, or the application cannot connect to its database.

In the **Machine Provisioning** chapter of the `DEVOPS_INFRASTRUCTURE_MANAGEMENT_INFRASTRUCTURE_AS_CODE_TERRAFORM` module, readiness is the verification step after Terraform creates infrastructure and before the deployment pipeline marks the machine as ready to serve. This connects Terraform resource lifecycles, the dependency graph, state, and outputs with verification steps in CI/CD.

## Learning Objectives

After this lesson, you can:

- Distinguish resource creation state, running machine state, and application ready-to-serve state.
- Select appropriate verification signals for the OS, bootstrap steps, application processes, and load balancers.
- Design bounded, retryable checks that produce diagnostic information on failure.
- Organize `terraform apply` and readiness checks inside a pipeline.
- Explain why `depends_on` or a fixed `sleep` interval does not prove a machine is ready.

## 1. Understanding State Levels Properly

Readiness must be defined according to the task the machine needs to perform. A bastion host only needs the OS and administrative access methods working. An API server also needs the application process, configuration, certificates, network connectivity, and critical dependencies in a healthy state.

The progression can be divided into these levels:

| Level | What Happened | Appropriate Evidence |
|---|---|---|
| Resource created | Platform API created the instance and returned an identifier | Resource has an ID in Terraform state |
| Machine running | Control plane reports the instance is running | Instance state from the provider API |
| OS reachable | OS has booted and administrative access channel works | Successful SSH, SSM, or WinRM connection |
| Bootstrap complete | Init scripts, package installs, and configuration finished | `cloud-init status --wait`, configuration status, or completion signal |
| Application ready | Application has started and can process valid requests | Readiness endpoint returns expected status |
| Traffic-capable | Network paths and load balancer view the machine as healthy | Target health or probe over the actual access path |

These levels are ordered in time, not synonymous. For instance, TCP port 22 being open suggests an SSH service may be listening; it does not prove the web application is ready. Similarly, an application process being alive does not guarantee it has read its configuration or can reach its database.

Write explicit completion criteria for each machine role. Good criteria answer three questions: who will use the machine, which operation must succeed, and which signal proves that operation succeeded.

## 2. What Does Terraform Confirm After `apply`?

Terraform builds a dependency graph from attribute references and declarations like `depends_on`, then calls providers to create, update, or destroy resources. Providers may wait for certain control-plane states before returning. For example, a provider may wait for the cloud API to report that an instance transitioned to the running state.

However, Terraform does not automatically deduce that cloud-init has finished, services have started, application ports are open, or endpoints can handle requests. Those depend on the operating system, bootstrap setup, and specific application.

### `depends_on` Only Controls Ordering

Attribute references usually establish implicit dependencies. When you need to express a dependency not captured by references, `depends_on` instructs Terraform to process the depended-on resource before the current resource.

Example:

```hcl
resource "aws_instance" "app" {
  ami           = var.ami_id
  instance_type = var.instance_type
  subnet_id     = var.subnet_id
}

resource "aws_lb_target_group_attachment" "app" {
  target_group_arn = aws_lb_target_group.app.arn
  target_id        = aws_instance.app.id
  port             = 8080
}
```

Having the attachment reference the instance ID ensures Terraform obtains the instance details before creating the attachment. It does not instruct Terraform to wait for the application on port 8080 to respond successfully. The load balancer performs health checks separately afterward per its own configuration.

### Outputs and State Are Not Health Checks Either

Terraform outputs can publish IP addresses, DNS names, or IDs for the pipeline to consume. A valid output value only confirms Terraform obtained that value; it does not confirm the service at that address is healthy.

State records resource management results and maps resources to real objects. State is not a continuous record of application health. Therefore, never infer readiness merely from state having been updated.

### Be Careful with Fixed Wait Intervals

A resource such as `time_sleep` can insert a delay between two operations. It is useful in specific cases where an API has a known, consistent propagation lag and an intentional buffer is needed. Yet waiting 60 seconds does not prove a service is ready: slow machines may need longer, while fast machines may already be ready much sooner.

Using an observable condition paired with a maximum deadline produces far more reliable results.

## 3. Designing Readiness Signals by Layer

### Operating System and Bootstrap

Bootstrapping is typically performed via cloud-init, user data, or an equivalent configuration mechanism. Scripts should be safe to re-run: repeating them must not create duplicate accounts, unintentionally overwrite data, and should recover from transient errors.

To verify whether cloud-init has completed from the machine, you can run:

```bash
cloud-init status --wait
```

This command waits for cloud-init stages to conclude. It does not prove the application meets business requirements. After this step, continue checking required services, for example:

```bash
systemctl is-active --quiet nginx
```

For Windows machines, check Windows Service status or run an equivalent PowerShell check. Choose an administrative channel suited to the environment—such as SSM, SSH, or WinRM—and restrict access per network policy.

### Application

Applications should expose a dedicated readiness endpoint, such as `/readyz`. This endpoint returns success once the application has loaded its configuration, initialized required components, and can process the types of requests routed to it.

Distinguish between two types of signals:

- **Liveness** indicates the process is alive and can continue running. A liveness failure may prompt the platform to restart the process.
- **Readiness** indicates the application can currently accept traffic. An application may be alive yet temporarily unready, such as during startup or while disconnected from a required dependency.

Do not let readiness return success simply because the web server opened a port. Conversely, do not include optional dependencies in readiness if their outage does not prevent the application from serving. Criteria must reflect the application's actual serving contract.

### Load Balancer and Access Path

If the machine sits behind a load balancer, configure health checks against the readiness endpoint. Illustrative example with an AWS Application Load Balancer:

```hcl
resource "aws_lb_target_group" "app" {
  name     = "app"
  port     = 8080
  protocol = "HTTP"
  vpc_id   = var.vpc_id

  health_check {
    path                = "/readyz"
    protocol            = "HTTP"
    matcher             = "200"
    interval            = 10
    timeout             = 5
    healthy_threshold   = 3
    unhealthy_threshold = 3
  }
}

resource "aws_lb_target_group_attachment" "app" {
  target_group_arn = aws_lb_target_group.app.arn
  target_id        = aws_instance.app.id
  port             = 8080
}
```

This example assumes the instance is reachable from the target group and the application listens on port 8080. Networking attributes, listeners, security groups, and other input variables must be declared to match the real environment.

Target group health checks occur after the configuration is created. Terraform creating the attachment successfully does not mean the target has become healthy. If release criteria require a healthy target, the pipeline must query target status or probe the service URL over the exact access path users will use.

## 4. Running Post-Apply Checks in CI/CD

An operationally sound workflow separates declaring infrastructure from verifying services:

1. Run `terraform plan` and review changes.
2. Run `terraform apply` with the chosen workspace, backend, and permissions.
3. Read required outputs, such as a URL or target identifier.
4. Run a readiness probe from an appropriate network location.
5. Mark the deployment successful or shift traffic only after the probe passes.
6. If the timeout expires, fail the pipeline and collect logs for diagnosis.

For example, if Terraform publishes a `service_url` output, the pipeline can fetch the URL and wait for the readiness endpoint:

```bash
service_url="$(terraform output -raw service_url)"
./scripts/wait-for-ready.sh "${service_url}/readyz" 300
```

The following script retries every 5 seconds and stops after the passed timeout. It requires the endpoint to return a successful HTTP response:

```bash
#!/usr/bin/env bash
set -euo pipefail

url="${1:?Usage: wait-for-ready.sh URL [TIMEOUT_SECONDS]}"
timeout="${2:-300}"
deadline=$((SECONDS + timeout))

until curl --fail --silent --show-error --location --max-time 5 "$url" >/dev/null; do
  if (( SECONDS >= deadline )); then
    echo "Service did not become ready within ${timeout}s: ${url}" >&2
    exit 1
  fi
  sleep 5
done

echo "Service is ready: $url"
```

In real environments, tune the timeout to expected startup times, bound each request's duration, and handle transient errors carefully. If response content must be verified, validate both HTTP status and expected payload. Never write tokens, passwords, or credentials into probe logs.

Probes must run from a location with the same connectivity as the subject being tested. Probing from a runner outside the VPC may fail even when the internal service is healthy; conversely, probing from inside the machine can succeed while external routes, firewalls, or load balancers remain misconfigured.

If the pipeline fails at the readiness step after `terraform apply` succeeded, infrastructure may still exist and state has been updated. Read probe errors, inspect bootstrap logs and service status, and remediate via controlled changes. A pipeline failure does not automatically mean Terraform rolled back resources.

## 5. Choosing Appropriate Waiting and Verification Methods

| Approach | When to Use | Limitations to Remember |
|---|---|---|
| Waiting on provider status | Need to wait for platform API to reach a resource-supported state | Covers only states tracked by the provider |
| `cloud-init status --wait` | Need to know cloud-init bootstrap finished | Does not prove the application is healthy |
| Checking service via systemd or Windows Service | Need to verify OS service is running | Running process may not yet handle requests |
| HTTP readiness probe | Application exposes an endpoint reflecting serving ability | Must be called from the right network location and hit the right endpoint |
| Load balancer health check | Need to verify target is eligible for traffic | Status may update asynchronously after apply |
| `time_sleep` | Need an intentional buffer for an API with known propagation delay | Not proof of readiness |

Terraform offers mechanisms like `remote-exec` and `local-exec` provisioners, yet they should be considered a last resort when no better mechanism exists. Provisioners couple remote configuration or verification commands into the resource lifecycle, making outcomes dependent on SSH, credentials, networking, and execution environments. This makes retries, error handling, and infrastructure reproducibility less predictable. Prefer cloud-init or dedicated configuration tools for bootstrapping, platform health checks for target status, and dedicated pipeline steps for application readiness.

## 6. Common Mistakes

- **Treating `running` as ready:** this state reflects only control-plane machine status. Add OS and application checks.
- **Checking only a TCP port:** an open port does not guarantee the application handles requests properly. Call the readiness endpoint.
- **Using `depends_on` as a wait mechanism:** dependencies only order operations in Terraform's graph. Use probes for conditions that must be verified.
- **Setting long `sleep` delays to dodge race conditions:** fixed delays both slow down pipelines and fail to handle variable startup times. Poll conditionally with a deadline.
- **Testing from the wrong network vantage point:** runners, bastions, load balancers, and users may traverse different routes. Test from the appropriate observation point.
- **Readiness endpoint returns success too early:** verify required components before reporting ready.
- **Failing to collect diagnostics on timeout:** save cloud-init logs, application logs, service status, and health check results to pinpoint where the process stalled.

## 7. Workflow Applied to a New Machine

Suppose Terraform creates a machine running an HTTP service. Completion criteria can be defined as follows:

1. The instance resource is created and the provider returns an ID.
2. The OS boots and the administrative channel is active.
3. Cloud-init installs the application, writes config, and enables the service.
4. The service is running and `/readyz` returns HTTP 200.
5. If behind a load balancer, the target transitions to healthy.
6. The pipeline verifies the URL over the expected access path before completing the release.

When implementing this workflow, keep wait timeouts finite, log start times and outcomes for each layer, and make bootstrap steps safe to re-run. That way, operations teams can distinguish infrastructure creation failures, boot failures, configuration failures, and application failures instead of receiving a generic message that deployment did not succeed.

## Self-Check

1. `terraform apply` succeeds and the instance is `running`, yet `/readyz` returns an error. What can you conclude?
2. Why does `depends_on` not guarantee an application has started?
3. When should `cloud-init status --wait` be checked, and why is a separate readiness probe still needed?
4. If the target group attachment has been created but the target is not yet healthy, what should the pipeline do before marking the deployment successful?

A strong answer identifies the evidence corresponding to each state layer, where probes execute, and the maximum timeout used to conclude a service is unready.
