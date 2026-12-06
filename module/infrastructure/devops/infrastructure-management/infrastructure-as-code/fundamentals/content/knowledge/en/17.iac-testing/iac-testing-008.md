# Testing Network Reachability, Permissions, and Post-Deployment Readiness

A successful IaC deployment only indicates that the tool created or updated resources according to the plan. It does not prove the application can communicate over the network, that identities hold the right permissions, or that the service is ready to receive traffic. A virtual machine may be running while the application has not started; a load balancer may exist with zero healthy targets; a service account may exist yet lack permission to read secrets or write to storage.

Therefore, IaC testing must extend beyond syntax and plan checks. After deployment, teams need to verify network paths, allowed and denied access permissions, resource readiness states, and service behavior. These checks should run automatically from the right network vantage point, using the right identity, and produce results clear enough for the pipeline to decide whether to proceed or stop.

This article explains how to structure testing from source code through post-deployment, focusing on three areas: **network reachability**, **permissions**, and **readiness**.

## 1. What Does IaC Testing Verify?

An IaC configuration can be syntactically valid yet produce a broken system. Examples:

- A security group permits HTTPS, but the route table lacks a path to the target subnet.
- A DNS record exists, but points to the wrong address.
- A load balancer is provisioned, but its health check uses the wrong path.
- A workload runs with a service account lacking permission to read secrets.
- A database reaches the available state, yet the application fails authentication.
- A Kubernetes Deployment is applied, yet Pods are not Ready.
- A NetworkPolicy permits traffic from the application namespace, yet accidentally blocks DNS.

Testing needs to answer practical questions:

1. Is the configuration valid and compliant with conventions?
2. Does the plan create the expected resources and permissions?
3. From the right network source, can the workload reach required services?
4. Does the workload identity have required permissions while being denied unauthorized ones?
5. Are resources and applications ready to serve traffic?
6. Are results reproducible, recorded, and traceable to the commit, environment, and deployment run?

Testing should be tiered so defects are caught early:

~~~mermaid
flowchart TD
    CODE["IaC code and modules"] --> STATIC["Format, validate, lint, and scan"]
    STATIC --> PLAN["Plan and policy checks"]
    PLAN --> DEPLOY["Deploy to test environment"]
    DEPLOY --> NETWORK["Test DNS, routes, TCP, and TLS"]
    DEPLOY --> PERM["Test identity and permissions"]
    DEPLOY --> READY["Test health and readiness"]
    NETWORK --> RESULT["Aggregate results"]
    PERM --> RESULT
    READY --> RESULT
    RESULT --> GATE{"All conditions met?"}
    GATE -- "No" --> FAIL["Halt promotion and investigate"]
    GATE -- "Yes" --> PROMOTE["Allow next stage"]
~~~

Static checks and plans catch errors before infrastructure is created. Post-deployment tests confirm the live system operates according to its contract.

## 2. Distinguishing Resource Checks from Service Checks

Resource status reported by a provider does not equal service readiness.

| Layer | Examples | What Is Verified |
|---|---|---|
| IaC configuration | Format, validate, lint | Code is structurally valid and meets rules |
| Deployment plan | Terraform plan, policy check | Proposed resources and changes are appropriate |
| Cloud resource | VM running, database available | Platform has provisioned the resource |
| Network path | DNS, TCP, TLS, HTTP | Components can communicate over expected paths |
| Permission | IAM, RBAC, secret access | Identity holds properly scoped permissions |
| Workload readiness | Pod Ready, target healthy | Application has started and can accept traffic |
| Service behavior | Smoke tests, API tests | Core functionality operates as expected |

A VM can be running while the internal service is not yet listening on its port. A database can be available while the application user lacks grants. A Pod can exist while its readiness probe is still failing. Test at the layer matching the condition being verified.

## 3. Building a Risk-Based Testing Strategy

Not every resource needs the same test suite. Select tests based on the impact of misconfiguration.

Networking, IAM, databases, secrets, encryption, and backup resources usually require deep testing because mistakes affect security or data. Lower-risk tags or metadata can be checked via static policies.

| Component | Primary Checks | Example Passing Criteria |
|---|---|---|
| VPC/VNet and subnets | CIDRs, routes, DNS, and connectivity flows | Workload reaches permitted endpoints |
| Firewall / security group | Allow and deny tests | Required ports open; prohibited ports blocked |
| Load balancer | Listeners, target health, TLS | Healthy targets exist and certificate is valid |
| IAM / service account | Identity and authorization | Permitted actions succeed; out-of-scope actions are denied |
| Secret manager | Role-based access | Workload reads required secrets without printing values |
| Database | Connectivity, authentication, test query | Application connects using its granted identity |
| Kubernetes | Rollout, readiness, and NetworkPolicy | Workloads Ready and traffic obeys policy |
| Storage / queue | Read/write permissions and encryption | Only authorized workloads can access |

Every test needs defined inputs, an execution vantage point, expected outcomes, timeouts, and failure handling. A test that merely reports "deployment failed" without naming the failing endpoint, identity, or resource slows down investigation.

## 4. Pre-Deployment Checks

Post-deployment testing builds on earlier verification steps. A typical pipeline runs:

~~~bash
terraform fmt -check -recursive
terraform init -backend=false
terraform validate
~~~

These commands check formatting, initialize required providers/modules without connecting to a real backend, and verify Terraform configuration validity. Depending on the project, add:

- TFLint to catch suspicious configurations and provider-specific rules.
- Checkov or equivalent tools to scan for insecure configurations.
- Secret scanners to catch credentials committed to the repository.
- Policy as Code to block public storage, overly broad permissions, or missing encryption.
- Provider and module version verification against lock files.

Next, generate a plan in the right root configuration, backend, workspace, and environment:

~~~bash
terraform plan -out=tfplan
~~~

Inspect the plan before apply. Pay close attention to create, update, replace, and destroy actions, as well as IAM, route, firewall, encryption, backup, and public exposure changes.

Plans do not replace live testing. They describe intended actions based on configuration and provider metadata, whereas network and readiness tests must run after resources exist.

## 5. Testing Network Reachability

Network tests must verify paths from the actual source to the actual destination. A firewall rule that looks right in code does not prove traffic reaches the service. Connectivity also depends on DNS, routes, subnets, gateways, network ACLs, security groups, firewalls, proxies, and destination listeners.

### Defining Source and Destination Clearly

Before running tests, record:

- Workload or network source where the test executes.
- Destination hostname or IP.
- Protocol and port.
- DNS resolver used.
- Relevant routes and security policies.
- Expected outcome: allow or deny.

Testing from an engineer's laptop may not reflect the path of a workload inside a private subnet. Run probes from a runner or test agent positioned in a network boundary equivalent to the workload under test.

For example, an application in a private subnet needs to reach a database on TCP port 5432. Test from a runner inside that same network boundary or a dedicated test workload deployed for verification.

### Checking DNS

Service names must resolve to expected addresses:

~~~bash
dig +short database.internal.example
~~~

Or on Linux:

~~~bash
getent hosts database.internal.example
~~~

Compare results against approved address ranges or endpoints. Receiving an IP address does not automatically mean it is the right IP. For private DNS, verify the resolver and zone association of the right VPC/VNet.

### Checking TCP

Netcat can verify TCP port reachability:

~~~bash
nc -z -w 5 database.internal.example 5432
~~~

Success proves only that a TCP handshake reached the destination port. It does not prove the database accepts credentials or executes queries.

If the test fails, trace along the path:

1. Does the hostname resolve properly?
2. Does the source subnet have a route to the destination?
3. Do network ACLs, security groups, and firewalls allow traffic in the required direction?
4. Is a listener active on that port?
5. Does the destination have a return route to the source?

ICMP ping may be blocked by policy even when the application works. Never rely on ping as sole evidence of service reachability.

### Checking HTTP and TLS

For HTTPS endpoints, verify DNS, TCP connectivity, TLS certificates, and HTTP responses:

~~~bash
curl --fail --silent --show-error \
  --connect-timeout 5 \
  --max-time 15 \
  https://api.staging.example/healthz
~~~

If using an internal CA, supply the trusted CA bundle:

~~~bash
curl --fail --silent --show-error \
  --cacert /etc/ssl/certs/company-ca.pem \
  https://api.staging.example/healthz
~~~

Do not use options that skip certificate verification in compliance-grade tests. Skipping verification can help during temporary debugging, but it does not prove clients can validate server identity in production.

HTTP checks should verify status codes and response payloads as needed. An endpoint returning 200 while its database dependency is failing may still fail readiness requirements.

### Testing Both Allow and Deny Paths

A strong network test suite verifies both permitted and blocked connections.

| Source | Destination | Expected Result |
|---|---|---|
| App subnet | Database private endpoint, permitted port | Allow |
| App subnet | Secret manager private endpoint | Allow |
| Untrusted Internet | Database private endpoint | Deny |
| Dev workload | Production database | Deny |
| Application workload | Approved internal endpoint | Allow |
| Unrelated namespace | Restricted internal service | Deny |

Negative tests are critical. Testing only allowed paths can miss overly broad rules that break environment isolation.

## 6. Testing Permissions and Identity

Permission tests must verify two sides:

- The identity can perform actions the application needs.
- The identity cannot perform actions outside its granted scope.

Checking that a role or policy exists is not enough. Effective permissions are also shaped by resource policies, permission boundaries, organization policies, session policies, key policies, and network or tag conditions.

### Verifying the Execution Identity

Before testing permissions, confirm the test runs under the expected account, project, and role.

Example with AWS:

~~~bash
aws sts get-caller-identity
~~~

In pipelines, compare the returned account ID against the expected environment value. Never print credentials to logs. If the account or role is wrong, halt before running subsequent steps.

With Kubernetes, check the context and namespace before testing:

~~~bash
kubectl config current-context
kubectl auth can-i get deployments -n application
~~~

The `auth can-i` command checks a specific action for the current identity. You can also verify denied permissions:

~~~bash
kubectl auth can-i delete secrets -n production
~~~

The expected result should be `no` for an identity not permitted to delete production secrets.

### Positive and Negative Permission Testing

Example for an application workload:

~~~text
Test principal: application-runtime-role

Expected allow:
- Read secret/application/config
- Write logs/application
- Read objects from application-assets

Expected deny:
- Read secret/production/payments
- Change IAM policy
- Delete production database
- Modify network firewall rules
~~~

Negative tests must be designed safely. Use read-only operations or requests expected to be denied; never attempt to delete real resources to prove a permission is blocked.

### Combining Policy Simulation with Live Testing

IAM policy simulators help check policies prior to deployment. However, simulations may not cover all real-world factors such as resource policies, service control policies, permission boundaries, session contexts, or KMS key policies.

Therefore:

- Use policy simulation to catch mistakes early.
- Use the workload's real identity in a test environment to verify effective permissions.
- Test both allow and deny cases.
- Record the action, resource scope, and principal tested.
- Never run tests under administrative privileges in place of the application identity.

### Testing Secret Access Without Exposing Secrets

A secret test should confirm the workload can call the secret manager using its granted identity and receive a successful response. Secret values must never be printed to stdout, logs, artifacts, or test reports.

In test code using an SDK, call the API to fetch the secret, assert the response contains expected metadata/data, and log only PASS/FAIL. Never log response objects or secret payloads.

## 7. Testing Post-Deployment Readiness

Readiness is a component's ability to perform its intended work and accept traffic. It differs from simply being provisioned or started.

A readiness workflow can check multiple layers:

1. Platform has provisioned the resource.
2. Internal agents or services have started.
3. Required ports are listening.
4. Dependencies such as databases, queues, and secret managers are reachable.
5. Health endpoints return healthy status.
6. Load balancers mark targets as healthy.
7. The application finishes startup and is ready for requests.

### Distinguishing Liveness and Readiness

- **Liveness** indicates whether a process is alive or needs restarting.
- **Readiness** indicates whether an instance can accept requests right now.

A process can be alive yet unable to reach its database. Liveness may pass while readiness fails. Sharing one endpoint for both checks can trigger restart loops during temporary dependency outages.

Readiness endpoints should check dependencies strictly needed to serve requests, using sensible timeouts. Avoid coupling optional dependencies into readiness if they do not affect core functionality.

### Checking Compute and Load Balancers

For VMs or instance groups, verify:

- Instances are in the expected running state.
- Bootstrap or cloud-init has finished.
- Services have started.
- Application ports are listening.
- Load balancer health checks report healthy targets.
- TLS certificates and listeners operate properly.

A load balancer with zero healthy targets should not be considered a successful deployment.

### Checking Kubernetes

With Kubernetes, wait for rollout completion:

~~~bash
kubectl rollout status deployment/api \
  --namespace application \
  --timeout=120s
~~~

Then inspect Pods and Services:

~~~bash
kubectl get pods -n application
kubectl get endpointslices -n application
~~~

Verify the Ready replica count, matching image digest, and healthy endpoint backends. Pods in Running status that are not yet Ready should not receive traffic.

Readiness probes in manifests should reflect real serving capacity. Startup probes suit slow-starting applications; liveness probes should avoid restarting Pods over transient external dependency disruptions.

### Checking Databases and Dependencies

A database in available status can still refuse connections due to security groups, DNS, TLS, usernames, or database grants.

Minimum checks:

- Endpoint and port resolve correctly.
- TLS validates properly.
- Application identity authenticates successfully.
- A safe read-only query succeeds.
- Schema or migrations match expected versions.
- Connection pools stay within limits.

For queues or object storage, run small operations inside a test namespace or test resource. Use deletable data and avoid destructive operations in production.

## 8. Designing Post-Deployment Smoke Tests

A smoke test is a short suite confirming essential functions immediately after deployment. It does not replace full integration or performance testing, but it catches misconfigurations quickly.

An API smoke test might verify:

- DNS resolves the endpoint.
- TLS certificate is valid.
- Readiness endpoint returns the expected status.
- API executes a safe read request.
- Authenticated requests succeed.
- Unauthenticated or unauthorized requests are rejected.
- Application reaches mandatory dependencies.

Example script on a Linux runner:

~~~bash
#!/usr/bin/env bash
set -eo pipefail

if [ -z "$APP_URL" ]; then
  echo "FAIL: APP_URL is required"
  exit 1
fi

if [ -z "$EXPECTED_ACCOUNT_ID" ]; then
  echo "FAIL: EXPECTED_ACCOUNT_ID is required"
  exit 1
fi

actual_account_id="$(aws sts get-caller-identity --query Account --output text)"

if [ "$actual_account_id" != "$EXPECTED_ACCOUNT_ID" ]; then
  echo "FAIL: deployment identity is in an unexpected account"
  exit 1
fi

curl --fail --silent --show-error \
  --connect-timeout 5 \
  --max-time 15 \
  "$APP_URL/readyz" >/dev/null

echo "PASS: account identity and application readiness"
~~~

This script is a minimal example. Real pipelines should add checks for role ARN, DNS, dependent endpoints, and negative permission tests. `APP_URL` and account ID values should come from protected environment configurations. Never pass tokens or secrets as CLI arguments that could appear in process lists or logs.

Smoke tests must run from the right network location. If an API exposes only a private endpoint, the runner must have proper routing and access permissions.

## 9. Testing in CI/CD

A pipeline can be divided into gates:

| Stage | Tests | Gate Criteria |
|---|---|---|
| Pull request | Format, validate, lint, secret scan | No config errors or exposed secrets |
| Plan | Plan review and policies | No policy violations or unexpected changes |
| Module test | Unit/mock-provider tests where appropriate | Module logic and interfaces pass |
| Test deploy | Provision infrastructure in test account/project | Apply completes |
| Post-deploy | Network, permission, readiness, and smoke tests | All mandatory conditions pass |
| Promotion | Deploy verified artifact/config to next environment | Approval and test evidence present |
| Production verify | Health, target status, telemetry, and synthetic checks | Service stable within thresholds |

Pipelines must use the exact approved commit and variable set between plan and apply. If state, commit, or inputs change, generate a new plan.

Never allow a test job to hold broad production permissions out of convenience. Use per-environment roles and limit tests to modifying only resources or data created for testing.

## 10. Unit Tests, Integration Tests, and Post-Deployment Tests

These test types complement one another:

**Unit or module tests** verify module logic, variables, outputs, and behavior in a small scope. Terraform provides `terraform test`; versions supporting mock providers can run certain tests without provisioning real cloud resources. Check Terraform version and provider mock support before choosing a test pattern.

**Integration tests** deploy multiple components in an isolated environment and test real interactions, such as an application reaching a database over a private subnet or a workload fetching secrets from a secret manager.

**Post-deployment tests** verify the deployed environment targets the right destination, holds proper permissions, has network reachability, and is ready. These tests typically run from a runner matching the workload's network position and identity.

**Acceptance tests** validate user or operational requirements, such as endpoints returning valid payloads or completing a safe business flow.

Never use unit tests to claim real network paths are verified. Mock providers test configuration logic, not live cloud firewalls, DNS, or IAM.

## 11. Test Fixtures and Test Environments

Integration tests require reproducible resources and inputs. A test fixture should define:

- Test environment or account/project.
- Dedicated test CIDRs, subnets, and endpoints.
- Least-privilege identity and permissions.
- Synthetic data containing zero production data.
- Run-identifiable resource names.
- Lifetime and cleanup method.
- Pre- and post-test conditions.

Ephemeral environments give each test run its own scope and tear down afterward. Design cleanup carefully: delete only resources created by the test and verify the right workspace/state before destroying.

When sharing a long-lived integration environment, coordinate test data, schedules, and concurrent runs. Two tests must not write to the same resource or shared data if they could interfere with each other.

## 12. Error Handling and Test Stability

Good tests distinguish configuration failures from transient platform delays.

Cloud services can take time to propagate DNS, load balancer targets, IAM changes, or endpoints. Tests should incorporate:

- Overall timeout.
- Bounded retries for transient failures.
- Backoff intervals where appropriate.
- Clear reporting of the failing step and endpoint.
- No infinite retries on configuration or permission-denied errors.
- Log and resource-status collection on failure.

For example, load balancer targets may take time to become healthy after an instance boots. A bounded wait loop is sensible; however, if targets stay unhealthy, stop and inspect health check paths, security groups, listeners, and the application.

Permission denied typically indicates a configuration or policy error—do not retry it indefinitely. DNS NXDOMAIN may mean a missing record or wrong zone; report the underlying cause instead of a generic timeout.

## 13. Testing Denied Cases

Security testing must prove both granted permissions and absent permissions.

Example:

~~~text
Test principal: application-runtime-role

Expected allow:
- Read secret/application/config
- Write logs/application
- Read objects from application-assets

Expected deny:
- Read secret/production/payments
- Change IAM policy
- Delete production database
- Modify network firewall rules
~~~

Permissions can be partially checked with policy simulators, `kubectl auth can-i`, or policy analyzers, then verified with the real identity in a test environment.

When running negative tests, call only safe APIs capable of confirming authorization denials. Avoid issuing delete, modify, or create requests against production resources to test denials.

Tests must distinguish authorization denials from network or service failures. A request timeout does not prove access was denied; traffic may simply not have reached the endpoint. Capture HTTP status codes or error codes to classify results without logging secrets.

## 14. Post-Deployment Checks for Common Resource Types

| Resource | Post-Deployment Checks |
|---|---|
| VPC/VNet | CIDRs, routes, DNS, permitted and blocked connections |
| Security group / firewall | Rules match required ports, protocols, sources, and destinations |
| Load balancer | Listeners, TLS, target health, and routing |
| VM / compute | Instance status, bootstrap, service ports, and health endpoints |
| Kubernetes cluster | Node Ready, rollout, Pod Ready, service endpoints, and NetworkPolicy |
| Database | DNS, TCP, TLS, authentication, read-only query, and schema |
| Object storage | Encryption, private access, read/write permissions, and blocked public access |
| Secret manager | Workload identity reads scoped secrets and is denied out-of-scope secrets |
| Queue / event bus | Authorized producers/consumers, test message processed, and cleanup |
| Monitoring | Metrics, logs, alerts, and dashboards receiving data |

Tailor checks to how each service operates. Not every resource needs an HTTP health endpoint.

## 15. Collecting Evidence and Reporting Results

Useful test results state which tests ran, in which environment, and under which identity.

A report may include:

- Commit or module version tested.
- Environment, account/project, and region.
- Backend/workspace or deployment identifier.
- Principal or role used in testing, without recording credentials.
- Network source and target endpoint.
- Test case, expected result, and actual result.
- Start time, end time, and timeout.
- Relevant logs or traces with sensitive data redacted.
- Failure reason and accountable owner.

Example results table:

| Test | Expected Result | Actual | Status |
|---|---|---|---|
| DNS API endpoint | Resolves to private endpoint | Match | PASS |
| HTTPS readiness | HTTP 200 and valid TLS | HTTP 200 | PASS |
| App to database | TCP and read-only query succeed | Connected | PASS |
| App role reads granted secret | Authorization allow | Allow | PASS |
| App role reads other prod secret | Authorization deny | Deny | PASS |
| Load balancer targets | Healthy targets present | 2 healthy | PASS |

Never include secrets, tokens, private keys, full state, or user data in reports. Logs must provide enough detail for investigation while adhering to data protection policies.

## 16. Common Mistakes in Post-Deployment Testing

| Mistake | Consequence | How to Improve |
|---|---|---|
| Checking only that Terraform apply succeeded | Resources may exist while service is unready | Run network, permission, and readiness tests |
| Running network tests from an external laptop | Results do not reflect workload traffic paths | Use a runner or test agent inside the right network boundary |
| Checking only TCP ports | Misses TLS, authentication, or application failures | Add HTTP, TLS, and dependency tests |
| Testing only allow permissions | Misses overly broad permissions | Add negative authorization tests |
| Testing with an admin role | Masks missing workload permissions | Use the exact runtime identity |
| Printing secrets to logs to verify access | Exposes sensitive credentials | Log only PASS/FAIL outcomes |
| Treating Pod Running as sufficient | Pods may not be Ready yet | Check readiness probes and rollout status |
| Using liveness instead of readiness | Unnecessary restarts during transient dependency errors | Design each probe for its intended role |
| Missing timeouts or bounded retries | Pipelines hang or obscure root causes | Enforce timeouts and conditional retries |
| Treating mock tests as integration tests | Fails to verify real cloud networking and permissions | Run integration tests in isolated environments |
| Using production data in tests | Risks exposing or corrupting real data | Use synthetic data and test resources |
| Cleanup deleting wrong resources | Causes outages outside test scope | Attach ownership markers and verify state before destroy |

## Pre-Promotion Checklist

- [ ] Format, validate, lint, and secret scans passed.
- [ ] Plan reviewed and policy checks passed.
- [ ] Tests executed against the right commit, variables, backend, and environment.
- [ ] Network tests ran from the appropriate source location.
- [ ] DNS, routes, TCP, and TLS verified per service requirements.
- [ ] Both allow and deny connections verified.
- [ ] Test identity/account/role confirmed.
- [ ] Required permissions work and out-of-scope permissions are denied.
- [ ] Secrets verified without printing values to logs.
- [ ] Resource status, workload readiness, and dependency health passed.
- [ ] Smoke tests confirmed core endpoints or functional flows.
- [ ] Tests enforce timeouts, bounded retries, and clear error reporting.
- [ ] Environments and test data are isolated; cleanup is safely scoped.
- [ ] Test evidence is archived with commit, environment, and deployment run.
- [ ] Promotion occurs only after all mandatory gates pass and required approvals are granted.

Complete IaC testing proves the system works from the perspective of real workloads. Network tests verify paths, permission tests verify identity and authorization, and readiness tests verify the service can accept traffic. When automated in the right environments with clear evidence, teams catch configuration defects earlier and promote infrastructure with high confidence.
