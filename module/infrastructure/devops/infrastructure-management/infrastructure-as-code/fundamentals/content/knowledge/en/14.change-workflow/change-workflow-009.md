# Verifying Outputs and System Behavior After Apply

A `terraform apply` run finishing with success indicates that Terraform and providers completed the operations requested by the plan based on the responses received. That outcome does not prove the entire system is ready to serve users. Servers might be created yet unable to reach the database; a load balancer might have a DNS name while targets are unhealthy; IAM permissions might exist while the workload still fails to read secrets.

Therefore, an Infrastructure as Code (IaC) workflow requires a post-apply verification step. This step reconciles tool outputs against live resources, tests service connectivity and behavior, observes the system over an appropriate interval, and records evidence. Verification catches failures that plans or individual resource statuses cannot reveal on their own.

## 1. Distinguishing Successful Apply from a Healthy System

There are multiple outcome layers after a deployment:

| Layer | Question to Answer | Example Evidence |
|---|---|---|
| IaC execution | Did the tool complete the planned operations? | Exit code, apply summary, pipeline logs |
| IaC outputs | Are published values accurate and in the right environment? | Resource ID, endpoint, subnet ID, outputs |
| Resource status | Does the provider report resources in the desired state? | Instance state, load balancer target health, database status |
| Connectivity and permissions | Can components communicate with the right identities and permissions? | DNS lookup, TLS, port connectivity, IAM access check |
| Application behavior | Does the service perform required functions? | Health endpoint, smoke tests, test queries, sample requests |
| Continuous operation | Is the system stable after receiving traffic? | Metrics, logs, traces, alerts, and SLOs |

Passing one layer does not guarantee the remaining layers pass. For example, Terraform might output the correct `application_endpoint`, yet the endpoint returns HTTP 503 because the application has not finished starting. Conversely, an endpoint might return HTTP 200 while pointing to the wrong environment. Verification must check both values and the meaning of those values.

## 2. Defining Acceptance Criteria Before Deployment

Before apply, the team must define what constitutes a successful deployment. Criteria should be specific, measurable, and tailored to the change.

Example for a change adding an application tier:

- Correct target account/project, region, and environment.
- Expected resources created or updated; no out-of-scope resources replaced or deleted.
- Load balancer has at least the required count of healthy targets.
- Endpoint resolves DNS and completes TLS with a valid certificate.
- Health endpoint returns a success status within a bounded timeout.
- Application connects to the database and secret manager using the granted workload identity.
- No new critical errors in logs; error and latency metrics stay within acceptable thresholds.
- Required alerts and dashboards are receiving data.

Criteria for network, IAM, database, or backup changes differ. For example, a firewall change must verify both allowed traffic and traffic that must be blocked; a backup change must verify the policy is properly attached and a test restore procedure can execute as planned.

Do not use a generic criterion like "apply without errors" for every change type. Tie each change to expected outcomes and accountable verifiers.

## 3. Checking IaC Outputs

Outputs publish values needed by downstream steps, such as resource IDs, endpoints, or subnet IDs. After apply, verify:

1. Do the outputs exist and have the right data types?
2. Do values belong to the right environment, account, project, and region?
3. Do values match the resources expected in the plan?
4. Are values pointing to an old resource or another environment?
5. Do outputs contain any sensitive data?

Example endpoint output declarations:

```hcl
output "application_endpoint" {
  description = "Application endpoint behind the load balancer"
  value       = "https://${aws_lb.app.dns_name}"
}

output "application_target_group_arn" {
  description = "Target group serving the application"
  value       = aws_lb_target_group.app.arn
}
```

Non-sensitive outputs can be read individually:

```bash
terraform output application_endpoint
terraform output -raw application_endpoint
```

If the pipeline requires structured data, `terraform output -json` can be used for automated processing. However, JSON can contain sensitive values; never print the full output to logs or share unprotected artifacts. Extract only needed fields and inspect output metadata before use.

Outputs are part of the configuration's interface, not sole proof that resources are healthy. An exported endpoint only means Terraform computed the address; you still must call the endpoint and verify live responses.

## 4. Reconciling Resource State with Desired State

After apply, verify the status of affected resources. Depending on the provider, use cloud CLIs, APIs, or management consoles to verify:

| Resource Group | What to Verify |
|---|---|
| Network | VPC/VNet, subnets, routes, firewall rules, and associations match the design |
| Compute | Instances or nodes in running/ready state, right image, size, zone, and network |
| Load balancer | Correct listeners, certificates, target groups, and target health |
| Database | Available status, right encryption, backup, subnet, and security group settings |
| IAM | Roles/policies attached to right identities, scopes, and trust relationships |
| Storage | Right encryption, access policies, versioning, retention, and public access settings |
| DNS/TLS | Records point to the right endpoints; valid certificates matching hostnames |
| Monitoring | Agents, metrics, logs, dashboards, and alerts operating |

Checking only that "the resource exists" is insufficient. A virtual machine may be running while the application is unready; a security group may exist while rules permit the wrong sources; a database may be available while backup retention falls below policy.

For changes impacting data or access permissions, verify both protective attributes and actual access paths. For instance, a database must allow legitimate workloads to connect while rejecting unauthorized sources.

## 5. Checking Connectivity Between Components

Infrastructure often comprises many individual resources that must work together as a system. Verification must test real paths between them:

- Does DNS resolve domain names to the expected endpoints?
- Does the TLS handshake succeed and does the certificate match the hostname?
- Can the load balancer reach targets on the right ports?
- Can application servers reach the database over the private network?
- Can workloads fetch required secrets using their assigned identity?
- Are services sending logs and metrics to the observability system?
- Is unauthorized traffic blocked per policy?

Example HTTPS endpoint check:

```bash
curl --fail --silent --show-error \
  --connect-timeout 5 \
  --max-time 15 \
  https://app.example.internal/health
```

This command checks HTTP connectivity and successful response per `curl` rules. It does not prove all application functions work. Choose the right endpoint, use the target environment's DNS and certificates, and avoid passing tokens or sensitive data via command-line arguments.

For networking, combine checks for DNS, routes, TCP connectivity, and testing from the appropriate network vantage point. Testing from an external runner does not replace testing from the subnet or workload that actually needs the connection.

## 6. Checking Application Behavior with Health Checks and Smoke Tests

Health checks and smoke tests serve different goals:

- **Liveness check:** determines whether a process or container is still running and needs restarting.
- **Readiness check:** determines whether the service is ready to receive traffic, including required dependencies.
- **Smoke test:** exercises basic flows to confirm the post-deployment system is usable.
- **Integration test:** verifies interactions among components, such as application with database, queue, or external services.

Smoke tests may check:

1. Main pages or APIs return successful responses.
2. The application reports the exact deployed release version.
3. A test data read operation succeeds.
4. A test write operation to an allowed test area succeeds and can be cleaned up safely.
5. The application reaches required dependencies.

Do not use a health endpoint that blindly returns `200 OK` without checking dependency status when readiness actually depends on a database or queue. On the other hand, health checks should not execute heavy queries or write operations with side effects every few seconds.

Smoke tests need test data, clear timeouts, and explicit cleanup. Avoid performing irreversible actions like sending real emails, creating real invoices, or deleting production data solely for verification.

## 7. Checking Security and Access Permissions After Apply

An IaC change may create the right resources yet configure overly broad permissions. Therefore, verification must test both granted permissions and access behavior:

- Roles or service accounts hold only necessary permissions.
- Trust relationships allow only intended identities to assume the role.
- Security groups/firewalls open only necessary sources, destinations, protocols, and ports.
- Storage and databases are not unintentionally public.
- Encryption, key policies, backups, and retention satisfy environment requirements.
- Secrets are accessed via secret manager using the proper identity and never appear in logs.
- Denied permissions remain denied after the change.

Permission checks should cover both allowed and disallowed cases. An application connecting successfully using an admin account does not prove least-privilege configuration is right. Test using the actual workload identity and confirm it cannot access out-of-scope resources.

## 8. Monitoring the System After Serving Traffic Begins

Some errors only surface after several minutes or under load. Therefore, verification should continue past initial smoke tests.

Signals typically monitored:

| Signal | Example | Signs Requiring Investigation |
|---|---|---|
| Availability | Request success rate, uptime, target health | Unhealthy targets or rising error rate |
| Latency | p50, p95, p99 response times | Latency exceeding thresholds post-deployment |
| Errors | HTTP 5xx, exceptions, failed jobs | Error spike compared to baseline |
| Saturation | CPU, memory, disk, connection pools | Resources nearing limits or exhausted |
| Dependencies | Database connections, queue lag, API errors | Dependencies unavailable or timing out |
| Security | Denied access, policy violations, audit events | New permissions or anomalous access |
| IaC drift | Changes outside declared configuration | Resources diverging from desired state |

Compare against pre-deployment baselines to detect impact. A single metric alone may not suffice; combine logs, metrics, and traces to pinpoint root causes. If critical alerts fire or SLOs are breached, do not close the change merely because initial health checks passed.

## 9. Distinguishing Drift from Application Operational Failures

After apply, a system can fail even when infrastructure configuration is correct. For example, the application has a bug, migrations have not run, or an external dependency is down. Conversely, incorrect network or IAM config can break the application even when application code did not change.

To classify:

1. Re-examine the plan, apply logs, and outputs to confirm which IaC changes were actually applied.
2. Check resource states via providers/APIs.
3. Run a new plan to detect unexpected changes or drift; verify outputs and state for the right environment.
4. Check DNS, networking, IAM, and dependencies from the actual execution location.
5. Inspect application logs, metrics, traces, and release version.
6. Correlate events with commit, pipeline run, and deployment timestamp.

Terraform can use `terraform plan -detailed-exitcode` to distinguish no-diff states from diffs needing review: exit code `0` means no diff, `2` means a diff exists, and `1` indicates an error. If a diff appears post-apply, do not blindly run apply again; determine whether it is drift, an allowed runtime change, eventual consistency, or a configuration bug.

A plan with no diff also does not prove the application functions correctly. It only indicates Terraform sees no needed changes relative to current configuration and state.

## 10. Handling Verification Failures

When a criterion fails, first determine scope and severity. Never reflexively roll back all infrastructure, because some changes may already be in use or hold new data.

Reference handling workflow:

1. **Halt promotion:** do not promote the same change to the next environment until the failure is understood.
2. **Capture evidence:** save commit, plan, apply results, resource IDs, logs, and check results; protect artifacts that may contain secrets.
3. **Classify failure:** identify whether the failure lies in provisioning, network/IAM config, application, dependencies, or monitoring.
4. **Assess impact:** determine whether services are disrupted, data is at risk, and whether traffic needs to be drained or resources isolated.
5. **Select remediation:** fix configuration and re-apply, deploy the previous application version, execute a forward fix, or roll back if safe.
6. **Review new plan:** any subsequent infrastructure change must be inspected again, especially replace/delete actions.
7. **Rerun all criteria:** verify resources, connectivity, behavior, security, and telemetry.
8. **Record outcome:** update release status and operational lessons learned.

Rollback is not always the safe option. Database migrations, written data, or irreversible resource states may require forward fixes or dedicated data recovery procedures. Decisions must rest on actual impact and prepared recovery plans.

## 11. Automating Verification in CI/CD

Pipelines can automate most post-apply checks. Reference flow:

```mermaid
flowchart TD
    A[Review and approve plan] --> B[Apply saved plan]
    B --> C[Read non-sensitive outputs]
    C --> D[Check resource status]
    D --> E[Check DNS, TLS, and connectivity]
    E --> F[Health checks and smoke tests]
    F --> G[Monitor metrics, logs, and alerts]
    G --> H{All criteria pass?}
    H -->|Yes| I[Record successful release]
    H -->|No| J[Halt promotion and create incident/follow-up change]
```

Simple shell example:

```bash
set -euo pipefail

terraform apply -input=false tfplan

APP_ENDPOINT="$(terraform output -raw application_endpoint)"

curl --fail --silent --show-error \
  --connect-timeout 5 \
  --max-time 15 \
  "${APP_ENDPOINT}/health"

curl --fail --silent --show-error \
  --connect-timeout 5 \
  --max-time 15 \
  "${APP_ENDPOINT}/ready"
```

This is an illustrative example; the pipeline must ensure outputs are non-sensitive, match the environment, and use appropriate protocols. For systems requiring startup time, use bounded retry loops with increasing backoff. Retries must have an overall timeout; never wait indefinitely or ignore errors after multiple attempts.

Verification steps can run in a separate job with read-only permissions when resource modifications are not needed. The job needs an appropriate identity and network path to test the system from a vantage point close to real users or workloads. If smoke tests must create data, grant minimal permissions and include a cleanup step.

## 12. Retaining Evidence and Traceability

Verification results should be linked to the deployed change. A deployment record may include:

- Commit SHA and module/provider versions.
- Environment, account/project, region, and root module/state.
- Pipeline run ID, approver, and apply timestamp.
- Plan summary and list of affected resources.
- Non-sensitive outputs to hand off.
- Check results for resource status, networking, health, smoke tests, and policies.
- Dashboards or log/trace links covering the verification window.
- Pass/fail conclusion, known errors, and next actions.

Do not store secrets, state, or saved plans inside ordinary reports. If plans must be retained for auditing, keep them in a protected artifact store and reference them by identifier rather than embedding contents into tickets or logs.

## 13. Post-Apply Verification Checklist

- [ ] Apply completed per the reviewed plan in the right target environment.
- [ ] Outputs exist, have the right types, and reference the right resources.
- [ ] Resource states meet provider expectations.
- [ ] Networking, DNS, TLS, and inter-component connectivity work.
- [ ] IAM and firewalls permit needed flows while blocking unauthorized flows.
- [ ] Health checks, readiness probes, and smoke tests pass.
- [ ] Databases, queues, secret managers, and required dependencies work.
- [ ] Metrics, logs, traces, and alerts receive data normally.
- [ ] No unexplained drift or unexpected changes exist.
- [ ] Security, encryption, backup, and retention criteria are met.
- [ ] Evidence is linked to commit and pipeline run, containing no secrets.
- [ ] Promotion proceeds only after acceptance criteria pass or exceptions are approved.

Post-apply verification completes the lifecycle of an IaC change. Outputs show which values configuration published; resource checks confirm the provider built the right components; connectivity and behavior checks prove the system actually functions; telemetry shows whether the system remains stable in operation. When these steps are automated and evidenced, teams catch errors early, govern promotion, and build confidence in every infrastructure change.
