# Never Treat a Successful Apply as Proof That the Service Works Correctly

## Why is post-apply verification necessary?

In Terraform, `terraform apply` executes a change plan by instructing providers to create, update, or destroy resources, and then records the results in state. When the command exits successfully, it indicates that Terraform and the providers completed the planned operations according to what the provider APIs reported.

That outcome does not prove users can reach the service, that the application handles requests properly, or that end-to-end business flows work. A virtual machine may be provisioned while the application has not started yet. A load balancer may have a DNS name yet have zero healthy backends. DNS may resolve inside an internal network while external users cannot connect. An API may return HTTP 200 on a health endpoint while payment or database write operations fail.

Therefore, deployment pipelines must verify across multiple layers: Terraform configuration, resource state, network connectivity, application health, and functional behavior. Verification must run from network locations and identities resembling real service consumers. Checking solely from a runner inside the same VPC tells nothing about whether Internet users or office networks can reach the service.

## Distinguishing Terraform outcomes from service health

Post-deployment signals can be organized into the following layers:

| Verification layer | Question to answer | Example signals |
|---|---|---|
| Configuration and plan | Does the change match intent? | `terraform validate`, plan review, policy checks |
| Infrastructure | Were resources created with desired attributes? | Instances, subnets, listeners, security groups, DNS records |
| Connectivity | Can clients resolve names and establish connections? | DNS lookup, TCP connect, TLS handshake |
| Application | Is the process ready to serve requests? | Readiness endpoint, HTTP status, dependency checks |
| Functional | Do critical business flows yield correct results? | Test login, test read/write, sample transaction |
| Operational | Does the service sustain quality after rollout? | Error rate, latency, saturation, alerts, and logs |

These layers complement one another. `terraform validate` checks syntax and static consistency within Terraform's scope; it does not call the application. `terraform plan` shows proposed changes; it does not prove resources are operational. `terraform apply` executes changes and updates state; it does not replace end-to-end testing.

Even when a provider reports resource creation succeeded, that status typically reflects only the resource lifecycle in the cloud provider's control plane. It does not necessarily reflect application processes, dependent data, user permissions, or service quality.

## Scenarios where apply succeeds yet the service fails

Common scenarios include:

- **Machine created but application not ready:** cloud-init or user data is still running, package installation failed, the service failed to start, or the app is still running database migrations.
- **Load balancer has no healthy backends:** the target group was created, but health checks hit the wrong path, port, or protocol, or security groups block traffic.
- **DNS not working as expected:** the record was created, but resolver caches have not expired, the wrong zone was updated, domain delegation is missing, or clients use a different resolver.
- **TLS problems:** the listener is active, but the certificate is expired, hostname mismatches, intermediate chains are missing, or clients do not trust the CA.
- **Incorrect access permissions:** the workload has an identity, yet lacks IAM/RBAC permissions to read secrets, access buckets, or call downstream APIs.
- **Dependencies unavailable:** the application is running, but the database, message broker, cache, or external service is unreachable.
- **Infrastructure configured correctly yet behavior is wrong:** environment variables, feature flags, endpoints, or data schemas do not match the new application version.
- **Only one region or client group fails:** checks from the CI runner succeed, while routing, firewalls, CDNs, or access policies differ for real users.

These failures often lie outside the boundary Terraform manages directly. Identify which layer is failing before deciding whether to edit HCL, application config, networking, or dependent services.

## Exporting outputs to pass deployment details to verification steps

Terraform outputs can expose endpoints or identifiers needed by post-apply verification steps. For instance, if a module provisions an Application Load Balancer with an HTTPS listener:

```hcl
output "service_url" {
  description = "HTTPS endpoint of the application"
  value       = format("https://%s", aws_lb.app.dns_name)
}
```

After `apply`, the pipeline can fetch the URL via `terraform output -raw service_url`. Outputs ensure verification steps target the exact endpoint created by the configuration, avoiding manually copied addresses that go stale.

Publish only necessary values. Outputs can carry sensitive data; marking `sensitive = true` restricts CLI display, but does not turn state into an absolute vault. Never print tokens, passwords, or secret contents into CI/CD logs. For internal endpoints, verify that the runner performing health checks has appropriate network routing and internal DNS access.

## Running post-apply smoke tests

A smoke test is a concise suite of checks confirming the service can perform core operations after deployment. It does not replace full testing, but quickly catches configuration, connectivity, and startup failures.

The Bash example below waits for a readiness endpoint to respond successfully. The script assumes the pipeline has already applied a reviewed plan and exposes the `service_url` output:

```bash
#!/usr/bin/env bash
set -euo pipefail

service_url="$(terraform output -raw service_url)"
health_url="$service_url/health/ready"
max_attempts=30
attempt=1

while [ "$attempt" -le "$max_attempts" ]; do
  if curl --fail --silent --output /dev/null \
    --connect-timeout 3 --max-time 10 "$health_url"; then
    echo "Service readiness check passed"
    exit 0
  fi

  if [ "$attempt" -lt "$max_attempts" ]; then
    sleep 5
  fi

  attempt=$((attempt + 1))
done

echo "Service did not become ready: $health_url" >&2
exit 1
```

In this example, the pipeline waits up to roughly two and a half minutes, with per-request timeouts. `curl --fail` treats HTTP error responses as check failures. If the endpoint returns JSON, add payload parsing to verify the expected `status` field, version, or dependency states instead of checking only the HTTP status code.

Health endpoints should adhere to clear contracts:

- **Liveness:** indicates whether the process is alive and can keep running or needs restarting. Liveness should not fail solely because a temporary dependency drops if restarting the process will not help.
- **Readiness:** indicates whether the instance is eligible to receive traffic. Readiness can check mandatory dependencies, migrations, or initialization status.
- **Startup:** indicates whether the application has finished a slow startup phase, if the platform supports this probe type.

Do not reuse the same endpoint for every purpose when their signal meanings differ. For instance, a transient database blip should fail readiness to stop sending traffic, without necessarily triggering continuous process restarts.

A health check returning HTTP 200 alone can also be insufficient. An application might return 200 even when database connectivity is broken or a core workflow fails. Choose endpoints and response checks that reflect true service readiness.

## Verifying connectivity from the right vantage point

Network checks must originate from where users or dependent systems actually connect. For public endpoints, test from external runners or synthetic monitoring systems. For private endpoints, the runner must possess proper network routing, internal DNS resolution, and identity.

A helpful verification sequence:

1. **DNS:** the service hostname resolves to the expected address on the client's resolver.
2. **TCP:** a connection to the expected port succeeds; security groups, firewalls, route tables, and network ACLs permit traffic.
3. **TLS:** handshake succeeds, hostname matches certificate, certificate is valid/unexpired, and trust chain is complete.
4. **HTTP:** endpoint returns expected status codes and headers.
5. **Application:** payload reflects expected status, version, or check fields.
6. **Dependencies:** required components such as databases, caches, and message brokers are usable.

Do not conclude DNS or networking is broken from a single check. DNS caching, propagation, proxies, VPNs, and environment-specific resolvers can produce varying results. Record timestamp, execution vantage point, hostname, resolved IP, port, and exact error details for comparison.

## Functional and compatibility checks after deployment

After smoke tests pass, run a small test suite covering critical paths. For example, for an order management service, checks might include:

- Querying system status via API using a test account.
- Creating a test record with a dedicated test identifier.
- Reading back the record and verifying data accuracy.
- Verifying that unauthorized accounts are denied access.
- Deleting the test record or tagging it for safe cleanup.

Tests must be repeatable and must not impact real customer data. Use dedicated test tenants, namespaces, projects, or accounts; avoid executing real financial transactions or sending real user notifications during smoke tests.

When deploying a new application version alongside infrastructure changes, verify compatibility between both sides. For example, the new app may require new environment variables or IAM permissions; database schemas may not yet be migrated; or a rotated secret may not have reloaded in the workload. A successful apply of all infrastructure resources does not prove those compatibility conditions are satisfied.

## Using `precondition`, `postcondition`, and `check` within their proper scope

Terraform provides built-in condition checks in configurations:

- `precondition` validates input assumptions before Terraform performs a related operation.
- `postcondition` validates attributes of a resource or data source after Terraform receives provider results.
- `check` blocks evaluate assertions to warn when conditions fail.

These mechanisms are useful for validating assumptions Terraform can observe, such as ensuring a required attribute is populated or a data source returns expected metadata. However, resource `postcondition` checks evaluate provider-returned data—they do not prove the application is handling user requests. `check` blocks emit warnings when assertions fail; never use them as a substitute for blocking deployment gates. When blocking enforcement is required, use pipeline verification steps with explicit non-zero exit codes or deployment orchestration gates.

For example, a condition verifying a resource output attribute can catch missing endpoints:

```hcl
resource "aws_lb" "app" {
  # Load balancer configuration attributes are declared here.

  lifecycle {
    postcondition {
      condition     = self.dns_name != ""
      error_message = "Load balancer must have a DNS name."
    }
  }
}
```

The condition above only checks the `dns_name` attribute returned by the provider. It does not check whether the listener accepts traffic or whether the target group has healthy targets. Those require external health checks or dedicated status queries after the resource is created.

## Structuring verification gates in CI/CD

A deployment pipeline should organize stages by purpose and preserve evidence at every step:

| Stage | Activities | Gate to proceed |
|---|---|---|
| Config checks | Format, validate, policy checks, and plan review | Configuration and changes approved |
| Apply | Execute the reviewed plan | Terraform/provider reports completion |
| Infrastructure checks | Verify resource attributes, routes, listeners, and security | Resources meet infrastructure criteria |
| Smoke test | DNS, TCP, TLS, and readiness endpoint | Endpoint responds accurately within timeout |
| Functional checks | Execute non-destructive core business flows | Test outcomes and data verified |
| Post-deploy observation | Monitor logs, metrics, alerts, and user errors | No threshold breaches during observation window |

If smoke tests or functional checks fail, the pipeline should halt promotion to subsequent environments and preserve relevant logs. Do not automatically rerun `terraform apply` repeatedly as a universal fix: runtime failures may be unrelated to HCL, and repeated applies can introduce extra changes or obscure root-cause investigation.

Rollbacks must also be designed per change type. For application configuration changes, redeploying the previous version may work. For infrastructure changes, rolling back may require generating a new plan to restore prior attributes. For data schema changes, reverting the application may be unsafe if migrations are not backward-compatible. Define rollback or roll-forward strategies before deploying risky changes.

Deployments can use canary or blue-green patterns to limit blast radius. Shift additional traffic only after the new instances pass readiness, smoke tests, and initial observability checks. Load balancer health checks must align with application readiness criteria.

## Monitoring after the pipeline reports success

Checks immediately after `apply` represent only a snapshot in time. A service can appear healthy during initial checks and fail minutes later under rising traffic, connection pool exhaustion, quota limits, or failing background jobs.

Monitor at a minimum:

- **Availability:** request success rate or probe failure counts.
- **Latency:** response times, especially high percentiles such as p95 and p99.
- **Errors:** HTTP 5xx responses, exceptions, timeouts, and dependency errors.
- **Saturation:** CPU, memory, disk, connection pools, worker queues, and service limits.
- **Business signals:** completed transactions, abandoned workflows, or queue processing lag.

Set thresholds and observation windows based on service SLOs or operational criteria. If no SLO exists yet, agree on baseline criteria before allowing check results to drive automated promotion. Record application version, config commit, pipeline run ID, apply timestamp, and smoke test results so incidents can be correlated to deployments.

## When verification fails: investigate by layer

When `apply` succeeds but the service does not work, investigate systematically:

1. **Confirm scope:** identify target endpoint, environment, workspace, application version, and client test location.
2. **Inspect apply output:** review which resources changed, which outputs were generated, and any provider warnings.
3. **Inspect resources:** check instance, listener, target group, DNS record, route, and security policy statuses.
4. **Inspect network path:** test DNS, TCP, TLS, proxies, firewalls, and routes from the appropriate network.
5. **Inspect application:** review processes, containers, readiness, startup logs, and environment variables.
6. **Inspect dependencies:** verify databases, secret stores, queues, caches, and external services.
7. **Compare with previous version:** inspect changes to config, images, secrets, IAM policies, or schemas.
8. **Take corrective action:** fix the failing layer, redeploy in a controlled manner, and rerun all relevant checks.

Preserve logs, the applied plan, and health check evidence. Avoid deleting resources or running manual state commands before understanding the relationship between Terraform state and live infrastructure. If manual changes are required to restore service, document the action and follow up with proper drift reconciliation.

## Deployment completion checklist

| Question | Required evidence |
|---|---|
| Did Terraform apply the intended plan? | Approved plan, apply result, and state |
| Is the endpoint reachable from the right location? | DNS, TCP, and TLS checks |
| Is the application ready? | Readiness check passing within deadline |
| Do critical flows work? | Passing smoke test or integration test |
| Are dependencies responsive? | Status and logs for database, queue, cache, or APIs |
| Is service quality stable? | Metrics, logs, and alerts over the observation window |
| Can we investigate and recover? | Run ID, version, logs, and rollback/roll-forward plan |

## Self-check

1. `terraform apply` reports completion, yet the load balancer shows zero healthy targets. Which layers must be checked?
2. Why does `terraform output` returning a URL not prove users can access the service?
3. How do readiness and liveness differ? Why should they not be used interchangeably?
4. When should `postcondition` be used, and why does it not replace external smoke tests?
5. If smoke tests fail after `apply`, why shouldn't you blindly rerun `apply` or roll back the entire infrastructure by default?

Learners complete this lesson when they can explain the limits of `apply` results, design verification checks tailored to each service layer, and structure pipelines to promote deployments only after infrastructure, application, and critical flows meet operational criteria.
