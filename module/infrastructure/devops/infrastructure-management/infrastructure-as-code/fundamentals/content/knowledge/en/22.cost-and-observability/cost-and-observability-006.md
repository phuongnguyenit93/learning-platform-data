# Monitoring Service Health After IaC Reports Success

A successful Infrastructure as Code (IaC) run indicates that the tool completed the operations accepted by the provider and platform according to plan. It does not prove the application is ready to serve users, dependencies are working properly, or actual user experience meets requirements. A virtual machine may be created while the application process has not started; a load balancer may exist with zero healthy targets; a database may be running while the application fails authentication; DNS may be updated while clients still hit old addresses.

Therefore, after IaC reports success, teams must verify service health across multiple layers. Resource checks confirm infrastructure was created; health checks confirm components respond; smoke tests verify core business flows; metrics, logs, and traces show how the service continues operating. This evidence helps pipelines decide when to finalize a release, when to alert, and when to halt a rollout or trigger remediation.

## 1. Distinguishing Successful IaC Apply from a Healthy Service

Terraform or IaC tools primarily interact with resource state and platform APIs. When `apply` returns success, the tool completed planned operations within the scope managed by the provider. It does not automatically verify the entire application, data, network paths, or user experience.

Verification layers can be distinguished as follows:

| Layer | Question | Example Evidence |
|---|---|---|
| Provisioning | Were resources created or updated? | Terraform apply, resource IDs, API operation results |
| Infrastructure health | Are infrastructure components in a healthy operational state? | Instance state, load balancer target health, database status |
| Application health | Has the application started and become ready to accept requests? | Readiness endpoint, process health, connection check |
| Service health | Does the service flow work from a client perspective? | Synthetic check, smoke test, API transaction |
| User impact | Are users receiving target service quality? | Availability, latency, error rate, SLO |

Each layer provides different evidence. Never treat `apply succeeded` as a proxy for availability or service quality.

## 2. Defining What to Observe Before Deployment

Before writing health checks, define what the service must do and what indicates it is healthy. An endpoint returning HTTP 200 might only prove the web process responds; it does not necessarily prove the service can reach its database, process transactions, or call critical dependencies.

For each service, define:

- Core components: compute, network, load balancer, database, cache, queues, and external APIs.
- Critical paths from clients to the service and its dependencies.
- Functions that must work for the service to be considered ready.
- Metrics reflecting availability, errors, latency, and utilization.
- Service Level Objectives (SLOs) and alert thresholds.
- Owners, alert channels, and runbooks.
- Mandatory verification steps after IaC changes.

Not every dependency belongs in a single health endpoint. Distinguish dependencies that directly govern request serving from those whose degradation still allows partial functionality.

## 3. Health Check Layers

Health checks are automated tests determining whether a component meets defined health conditions. They can be organized across layers:

### Process Check

Verifies the process or container has started and remains alive. Useful for catching process crashes or startup failures, though a living process is not guaranteed to handle requests successfully.

### Readiness Check

Determines whether the component is ready to receive traffic. An application may be running while still loading configuration, warming caches, initializing connection pools, or waiting on migrations. During that time, it should not receive production traffic.

### Liveness Check

Determines whether the process is still functioning as required. In container orchestrators, liveness failures can trigger restarts. Checking too many external dependencies inside a liveness probe can cause a database outage to restart every container simultaneously, worsening the incident.

### Startup Check

Startup checks target applications requiring long initialization times. They prevent premature liveness failures while a process is still initializing normally.

### External Perspective Check

External health checks or synthetic monitoring send requests from locations near clients to verify DNS, TLS, routing, load balancers, and public endpoints. This catches issues invisible to internal checks within the same subnet.

## 4. Designing Meaningful Health Endpoints

Many applications expose endpoints such as `/health/live` and `/health/ready`. Clearly define which question each endpoint answers.

- `/health/live`: can the process still continue running, or is it stuck in an unrecoverable state?
- `/health/ready`: has the application finished initializing and can it serve its intended requests?

Readiness can verify essential prerequisites such as loaded configuration, usable connection pools, or required schemas. Do not include auxiliary systems in readiness if their degradation does not prevent the service from delivering core functionality.

Health endpoints must respond quickly, enforce short timeouts, and never leak sensitive information. Never return connection strings, stack traces, internal hostnames, tokens, or configuration details. Store deep diagnostic details in access-controlled logs.

Simple example response:

```json
{
  "status": "ready",
  "checks": {
    "configuration": "ok",
    "database": "ok"
  }
}
```

This is an illustrative structure. Public endpoints may return only an overall status, keeping detailed check results restricted to internal networks or protected observability systems.

## 5. Configuring Health Checks in IaC

Load balancer health checks should be declared in IaC so they can be reviewed, reproduced, and governed alongside infrastructure. Terraform example for an AWS target group:

```hcl
resource "aws_lb_target_group" "application" {
  name        = "application-targets"
  port        = 8080
  protocol    = "HTTP"
  target_type = "ip"
  vpc_id      = var.vpc_id

  health_check {
    enabled             = true
    path                = "/health/ready"
    protocol            = "HTTP"
    matcher             = "200-299"
    interval            = 30
    timeout             = 5
    healthy_threshold   = 2
    unhealthy_threshold = 3
  }

  tags = var.common_tags
}
```

Paths and settings must fit the application, target type, and provider version. Health checks should target a genuine readiness endpoint, set timeouts shorter than intervals, and avoid expensive business operations.

If health checks are overly strict, healthy targets may be pulled from the load balancer even while serving most requests fine. If overly loose, failing targets remain marked healthy. Review interval, timeout, consecutive failure threshold, response codes, and fail-open behavior when zero targets are healthy.

## 6. Kubernetes Probes and Operational Meaning

For Kubernetes workloads, probes let the platform determine container status:

| Probe | Purpose | On Failure |
|---|---|---|
| Startup probe | Determines whether the application has finished starting | Kubelet keeps checking up to threshold; afterward container may restart |
| Readiness probe | Determines whether the Pod should receive traffic | Pod is marked not ready and typically removed from serving endpoints |
| Liveness probe | Determines whether the container needs restarting | Kubelet restarts the container after failure threshold |

Example configuration:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: application
spec:
  containers:
    - name: app
      image: example/application:1.0.0
      ports:
        - containerPort: 8080
      startupProbe:
        httpGet:
          path: /health/startup
          port: 8080
        periodSeconds: 5
        failureThreshold: 30
      readinessProbe:
        httpGet:
          path: /health/ready
          port: 8080
        periodSeconds: 5
        failureThreshold: 3
      livenessProbe:
        httpGet:
          path: /health/live
          port: 8080
        periodSeconds: 10
        failureThreshold: 3
```

Startup probes prevent slow-starting applications from being restarted prematurely by liveness probes. Readiness and liveness must test distinct conditions. If both call an endpoint dependent on the database, a database outage can force every container into a restart loop instead of merely halting incoming traffic.

## 7. Tracking Metrics, Logs, and Traces

Health checks show a condition at a single instant. To understand a service over time, combine three telemetry pillars:

- **Metrics:** quantitative time-series values such as request rate, error rate, latency, CPU, memory, queue depth, and connection counts.
- **Logs:** contextual events such as startup, connection failures, timeouts, retries, deployment versions, and business errors.
- **Traces:** the journey of a request across services, identifying bottlenecks or errors in distributed flows.

The three data types complement one another. Metrics spot trends and anomalies; logs explain events; traces show relationships across steps within a request.

To link telemetry with IaC changes, include attributes such as `service`, `environment`, `deployment_version`, `region`, and `owner` in observability metadata by convention. Avoid putting high-cardinality IDs like request IDs into metric labels, as this sharply increases storage and query costs.

## 8. Choosing Appropriate SLIs and SLOs

A Service Level Indicator (SLI) measures service quality; a Service Level Objective (SLO) sets the target for that indicator over a period.

Example SLIs:

- Availability: ratio of valid requests receiving successful responses.
- Latency: ratio of requests completing within a duration threshold.
- Error rate: ratio of failed requests.
- Freshness: data update lag.
- Durability or correctness: ratio of data stored or processed accurately, depending on service type.

Example targets: 99.9% of valid requests over 30 days receive successful responses; 95% of requests complete within 300 ms. Values are illustrative and must reflect commitments and user needs.

Do not use CPU under 80% as the sole proxy for service health. Low CPU does not prove a service can handle requests; high CPU may be normal during peak load if latency and error rates stay within targets.

## 9. Service-Impact-Based Alerting

Alerts should help on-call engineers identify actionable problems. A system can fire thousands of resource alerts yet fail to alert promptly when users are impacted.

Prioritize alerts on:

- User request error rate or latency.
- Count or percentage of unhealthy targets.
- External endpoint reachability.
- Unusual queue backlogs or processing delays.
- Database connection exhaustion or replication lag.
- Resource consumption approaching limits that could impact service.
- Rapid SLO burn rate or error budget depletion.

Example Prometheus alert rule for HTTP 5xx error rate:

```yaml
groups:
  - name: application-health
    rules:
      - alert: HighHttp5xxRate
        expr: |
          sum(rate(http_requests_total{status=~"5.."}[5m]))
          / clamp_min(sum(rate(http_requests_total[5m])), 1) > 0.05
        for: 10m
        labels:
          severity: page
        annotations:
          summary: "Elevated HTTP 5xx rate"
          description: "Error rate exceeded 5% for at least 10 minutes."
```

Metric names and labels must match actual instrumentation. At low traffic volumes, consider minimum request thresholds or pair with synthetic checks to avoid noisy percentage alerts. Alerts should include owner, severity, runbook, and escalation path.

## 10. Verification After Successful IaC Apply

Pipelines can add a post-deployment verification stage after `terraform apply`. A basic flow:

1. Confirm apply completed and record commit, run ID, and environment.
2. Retrieve endpoints or resource IDs from non-sensitive outputs or service discovery.
3. Wait for infrastructure readiness conditions with bounded timeouts.
4. Check target health, readiness endpoints, and essential connections.
5. Run smoke tests covering key business flows.
6. Monitor error rates, latency, and error logs over an observation window.
7. Compare results against defined acceptance thresholds.
8. Mark deployment complete only once mandatory gates pass.
9. On failure, halt further rollout, alert the owner, and execute the response procedure.

Do not use a fixed `sleep` as proof of service health. Poll meaningful conditions with deadlines and log timeout reasons. A single successful check right after startup is also insufficient to prove stability under load.

## 11. Smoke Tests and Synthetic Monitoring

Smoke tests are short checks confirming critical capabilities work after changes. Examples:

- Call the login endpoint using a test account.
- Create a test record and read it back.
- Call a critical read API.
- Send a test message to a queue and verify consumer processing.
- Verify database connectivity with a lightweight query.

Smoke tests must use test data, clean up after themselves, and avoid real transactions. Never execute destructive actions or trigger real emails/payments in checks.

Synthetic monitoring executes periodic test transactions from one or more independent locations. It detects DNS, TLS, routing, or region-specific client issues. Limit frequency, use test credentials, and protect endpoints so synthetic traffic does not overload services or trigger false alarms.

## 12. Observing Dependencies and Shared Services

A service may appear healthy at the application layer yet degrade due to external dependencies. Map out dependencies:

- Database: connectivity, query latency, connection pools, replication lag.
- Cache: hit ratio, evictions, timeouts, and fallbacks.
- Queue: backlog, oldest message age, consumer lag, and dead-letter counts.
- DNS and network: resolution, packet loss, connection timeouts.
- External APIs: availability, latency, rate limits, and authentication errors.
- Identity provider: token issuance, authentication latency, and permission failures.

Do not make every dependency a strict readiness condition. If the service has degraded modes, it can continue serving partial functionality when an auxiliary dependency is down. Health models should reflect actual capabilities and user impact.

## 13. Monitoring as Code

Dashboards, alert rules, probes, and monitors should be version-controlled where supported by tools. Defining them in code enables change reviews, reproducibility, and detection of missing monitoring when new services launch.

For example, an IaC module can create:

- Load balancer health checks.
- Log groups, retention, and log write permissions.
- Metric alarms or alert integrations.
- Baseline dashboards.
- Synthetic monitors or endpoint checks.
- Notification routes and runbook links.

Do not let infrastructure code create resources while omitting required monitoring. Policies or module contracts can mandate that every production service has an owner, dashboard, alerts, and runbook.

Monitoring resources also carry lifecycles and costs. Configure appropriate retention, sampling, metric cardinality, and synthetic check frequencies; collecting excessive purposeless data can significantly inflate observability costs.

## 14. Rollout and Rollback Workflows

Health gates should tie into rollout strategies. For risky changes, deploy via canary or small batches, observing outcomes before expanding.

A cycle may include:

1. Create infrastructure or update configuration with IaC.
2. Verify health of the new resource group.
3. Shift a fraction of traffic to the new version.
4. Monitor error rate, latency, saturation, and business checks.
5. If thresholds pass, gradually increase traffic or continue rollout.
6. If error thresholds breach, halt rollout and transition to rollback/mitigation.
7. Re-verify service health after remediation.

IaC rollbacks are not always safe. Database schema changes, data mutations, resource replacements, or secret rotations may not reverse cleanly. Define recovery actions, backups, compatibility windows, and approvers beforehand. Sometimes a forward fix or traffic reduction is safer than re-applying an older plan.

## 15. Practical Scenario

A team deploys a new API version via IaC. Terraform creates a target group, updates the listener, and scales instance counts. Apply returns success. However, new instances have not finished loading configuration, and the readiness endpoint returns HTTP 503.

If the pipeline relied solely on Terraform's exit status, the deployment might be marked complete and traffic routed to unready targets. With health gates, the load balancer continues withholding traffic from unhealthy targets; the pipeline polls readiness within an allowed deadline. Once targets turn healthy, smoke tests invoke login and test-query APIs. Metrics during the observation window confirm error rates and latency remain within thresholds.

If readiness misses its deadline or error rates spike, the pipeline halts the rollout, alerts the owner, and preserves run evidence. The team inspects startup logs, dependencies, and target health before deciding whether to fix config, redeploy, or roll back.

This scenario illustrates that IaC completion is a prerequisite for moving into service verification, while health gates provide the added evidence needed before declaring a deployment complete.

## 16. Common Mistakes

- **Equating successful apply with a healthy service:** provisioning does not verify applications or business flows.
- **Using one endpoint for all probes:** readiness, liveness, and startup serve distinct purposes.
- **Putting all dependencies into liveness:** dependency outages can trigger mass container restarts.
- **Leaking internals in health endpoints:** responses exposing secrets, stack traces, or network details.
- **Testing only from inside:** misses DNS, TLS, routing, or client regional issues.
- **Watching only CPU and memory:** does not directly reflect error rates, latency, or user experience.
- **Alerts without owners/runbooks:** on-call engineers do not know who handles them or where to start.
- **Using fixed sleeps:** fails to verify actual conditions and needlessly slows pipelines.
- **Smoke tests creating real data:** risks generating transactions, notifications, or polluting production data.
- **Unprepared rollbacks:** stateful changes often cannot be reversed safely.

## 17. Post-IaC Deployment Checklist

- Apply completed for the exact commit, environment, account, and state scope.
- Primary resources show healthy operational states.
- Load balancer or orchestrator reports targets/pods healthy.
- Readiness endpoints pass within the configured deadline.
- Smoke tests confirm critical business flows.
- Metrics for availability, error rate, latency, and saturation stay within thresholds.
- Logs show no abnormal startup, authentication, or dependency errors.
- Traces show no new bottlenecks on critical paths.
- Alert routes, dashboards, owners, and runbooks are ready.
- No critical alerts or abnormal SLO burn occur during the observation window.
- On check failure, rollout halts and incident response triggers.

## 18. Key Takeaways

- Successful `terraform apply` confirms IaC operations within provider scope, not service health.
- Assess health across layers: provisioning, infrastructure, application, service, and user impact.
- Distinguish startup, readiness, and liveness; avoid checking all dependencies in liveness.
- Keep health endpoints fast, secure, and scoped to truly essential conditions.
- Combine metrics, logs, traces, synthetic checks, and smoke tests.
- Choose SLIs/SLOs grounded in user experience and service goals rather than CPU or host status alone.
- Place health gates after apply, polling meaningful conditions with clear timeouts.
- Manage dashboards, alerts, probes, and notifications as code where appropriate.
- Design rollbacks around change reversibility and data state.
- Ensure every alert has an owner, severity, runbook, and response workflow.

Post-IaC health monitoring verifies that provisioned infrastructure genuinely supports expected service operation. When health checks, smoke tests, telemetry, and SLOs are integrated into deployment pipelines, teams catch issues before expanding rollouts, shorten investigation times, and base release decisions on evidence rather than apply status alone.
