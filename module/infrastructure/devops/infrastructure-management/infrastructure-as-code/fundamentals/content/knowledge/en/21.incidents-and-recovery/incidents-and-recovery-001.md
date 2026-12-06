# Classifying Configuration, Permission, Network, Quota, and API Errors

When an Infrastructure as Code (IaC) pipeline fails, the error message usually only indicates which operation did not complete. To handle it properly, the team needs to determine whether the error originates from configuration, identity and access permissions, network connectivity, resource quotas, platform APIs, or the state management layer. Each error category has different root causes, evidence, and remediation steps. Retrying a configuration or permission error usually does not help; conversely, modifying code when an API is merely throttling can introduce unnecessary changes.

Error classification helps shorten diagnosis time, avoid incorrect remediation actions, and keep state and running resources safe. A sound process starts by identifying the blast radius, preserving evidence, verifying the right environment and identity, and only then choosing how to fix configuration, grant permissions, restore connectivity, handle quotas, or retry the API.

Within the DEVOPS_IAC_FUNDAMENTALS module, incident handling capability builds on describing desired state, managing dependencies, reviewing plans, and deploying via CI/CD. The goal is to bring the pipeline and infrastructure back into a controllable state without losing data or introducing unintended changes.

## 1. Map of Common Error Categories

An IaC operation can traverse multiple layers: source code, parser and validator, Terraform CLI, provider, state backend, network, identity, platform APIs, and the target service. An error in one layer may surface as a message from another layer. For example, a DNS error may appear as a timeout when the provider calls an API; a missing permission may be represented by the platform as a non-existent resource.

| Error category | Common symptoms | Where to check first |
| --- | --- | --- |
| Configuration | Syntax errors, data type errors, missing variables, invalid references, validation failures | IaC code, input variables, CLI and module versions |
| Permissions and identity | Unauthorized, Forbidden, access denied, expired token | Identity, role, trust policy, scope, and credential expiration |
| Network and connectivity | DNS failure, timeout, TLS error, connection refused | DNS, route, proxy, firewall, endpoint, and certificates |
| Quotas and capacity | Quota exceeded, capacity unavailable, limit reached | Account/region quota, resources in use, service quota |
| API and provider | HTTP 4xx/5xx, throttling, conflict, provider error | Request, response, API status, provider version, and service status |
| State and backend | State lock, backend unavailable, state mismatch, read/write error | Backend, workspace, lock, state permissions, and operation history |
| Dependency and lifecycle | Resource not ready, wrong creation order, unexpected replacement | Dependency graph, module/provider, readiness, and plan |

Categories can overlap. For instance, an API returning 403 may be due to a role lacking permissions or a request targeting the wrong account. Therefore, an error code is only one signal; it must be cross-checked against the request, identity, environment, and actual state.

## 2. Diagnostic Process Before Making Fixes

Before re-running a pipeline or changing configuration, gather enough information to know where the failure occurred and which resources may have already changed.

### 2.1. Identify Scope and Impact

Record:

- The failed job, step, and command: init, validate, plan, apply, refresh, import, or cleanup.
- Commit, branch, CLI version, provider version, and module version in use.
- Environment, account/project/subscription, region, backend, and workspace.
- Resource address and the operation being performed.
- Time of failure, run duration, and number of prior retries.
- Whether the error affects a single resource, a module, the entire state, or multiple environments.

If an error occurs during apply, do not assume that no changes were made. Some resources may have already been created or updated before another operation failed. Read the state and query the platform before deciding to re-run.

### 2.2. Preserve Evidence

Save logs with secrets stripped, the full error message, exit code, generated plan, and version details. For API errors, save the status code and request ID or correlation ID if provided by the platform. For network errors, record the hostname, port, timestamp, and connection error type.

Do not place state, tokens, passwords, private keys, or plans containing sensitive data into public log channels. If sharing is needed for investigation, create a redacted copy and store it in a location with appropriate access controls.

### 2.3. Verify the Right Target Before Any Action

Before re-running init, plan, apply, or state commands, confirm:

- The backend and workspace match the intended environment.
- The provider is using the right account, project, subscription, and region.
- The current identity is the expected identity.
- No other pipeline is writing to the same state.
- Related resources have not been modified or deleted by someone else.

This is a critical step because running a fix in the wrong workspace can spread the incident to another environment.

## 3. Configuration Errors

Configuration errors occur when IaC code or inputs fail to describe a valid state, or when configuration is syntactically valid but incompatible with platform requirements.

### 3.1. Types of Configuration Errors

- Syntax errors in HCL, YAML, JSON, or configuration formats.
- Missing required variables or passing incorrect data types.
- Values failing validation, such as an invalid CIDR or a count outside allowed bounds.
- References to non-existent resources, modules, or outputs.
- Using attributes not supported by the provider schema.
- Incompatible attribute combinations or violations of service rules.
- Wrong region, resource name, or endpoint configuration.
- Missing dependencies or incompatible module versions.

### 3.2. Distinguishing Syntax Errors from Semantic Errors

Syntax errors are usually detected when the parser reads the configuration. Semantic errors may only surface during validate, plan, or API calls.

Example:

~~~hcl
variable "instance_count" {
  type    = number
  default = 2
}

resource "example_instance" "app" {
  count = var.instance_count
  size  = var.instance_size
}
~~~

If the `instance_size` variable has not been declared, Terraform can detect the invalid reference during validate. If the variable exists but its value is not supported by the platform, the error may only appear when plan or apply calls the provider/API.

### 3.3. How to Handle

1. Run the formatter and validator using the right tool version.
2. Check variable names, types, defaults, validation rules, and actual values passed.
3. Check module sources, outputs, and dependencies.
4. Cross-check against the provider schema and documentation for the locked version.
5. Run plan in the appropriate environment to inspect the impact.
6. Fix the code or inputs, then re-run checks from the start.

With Terraform, commonly used commands are:

~~~bash
terraform fmt -check -recursive
terraform init -lockfile=readonly
terraform validate
terraform plan
~~~

Successful validation does not guarantee the API will accept every attribute. Conditions such as quotas, permissions, resource state, and service limits often must be verified during plan/apply or by querying the platform.

Do not edit state directly to hide configuration errors. State is not the place to store desired rules; if the code is wrong, fix the configuration or inputs.

## 4. Identity and Access Permission Errors

Providers need a valid identity to read resources, access state, or send change requests. A job can fail because authentication fails, a token expires, a role lacks permissions, or an identity is scoped incorrectly.

### 4.1. Distinguishing Authentication from Authorization Errors

**Authentication** answers the question: can the system verify the identity? Examples include an invalid or expired token, or a mismatched issuer or audience.

**Authorization** answers the question: is the authenticated identity allowed to perform this action on this resource? Examples include a role lacking permission to create a subnet or write state.

Common indicators:

| Indicator | Potential area to check |
| --- | --- |
| Token invalid or expired | Credentials, system clock, issuer, audience, and token issuance flow |
| Unauthorized or 401 | Invalid token, missing auth header, or expired session |
| Forbidden or 403 | Role, policy, scope, trust relationship, or access conditions |
| Access denied when reading state | Backend permissions, key/path, encryption key, or backend identity |
| Only a single resource is denied | Specific permission, resource-level policy, or tag condition |

HTTP codes do not always carry the same meaning across all services. Some platforms may return 404 to avoid disclosing the existence of a resource when the caller lacks read permissions. Check the full error message and audit logs if permitted.

### 4.2. Checking the Identity Chain

A pipeline may involve multiple distinct identities:

- Runner identity or workload identity.
- Identity used to access the secret manager.
- Cloud provider identity.
- Identity accessing the state backend.
- Identity calling a registry or artifact store.

Do not assume that authenticating successfully to one service means every service uses the same credential. Verify each identity, role, and scope separately.

### 4.3. Safe Remediation

1. Identify the actual identity the job is using without printing secrets to logs.
2. Verify token expiration, issuer, audience, and trust policy.
3. Check whether the role targets the right account/project and resource scope.
4. Match required permissions against the denied action.
5. Grant the minimum required permissions through the access management process.
6. Re-issue short-lived credentials if the token expired or the session is no longer valid.
7. Retry a narrow read-only step before running plan/apply.

Do not resolve a 403 by granting account-wide administrative privileges. Never hardcode access keys or tokens into source code, committed variable files, or logs as a quick fix. If a credential shows signs of exposure, revoke and rotate it rather than simply issuing another credential.

## 5. Network and Connectivity Errors

Providers need connectivity to platform APIs, registries, backends, secret managers, and dependent services. Network errors can cause operations to fail even when configuration and permissions are correct.

### 5.1. Types of Network Errors

| Symptom | Possible causes |
| --- | --- |
| DNS lookup failed | Wrong hostname, failing DNS resolver, stale record, or runner cannot reach DNS |
| Connection refused | Service not listening, wrong port, firewall rejection, or inactive endpoint |
| Timeout | Routing error, firewall dropping packets, overloaded API, slow proxy or service |
| TLS/certificate error | Expired certificate, untrusted CA, hostname mismatch, or skewed system clock |
| Proxy error | Proxy unavailable, misconfigured proxy, or missing proxy authentication |
| Network unreachable | Incorrect route, subnet, VPN, peering, or gateway |

### 5.2. Pinpointing Where Connectivity Fails

Check hop by hop:

1. Does the runner have network connectivity and working DNS?
2. Does the hostname resolve to the expected address?
3. Do routes and firewalls allow traffic to the target endpoint/port?
4. Is the proxy or VPN configured properly?
5. Does the TLS handshake complete and is the certificate valid?
6. Is the endpoint responding or experiencing an outage?
7. Is the request reaching the intended region or service endpoint?

Allowed DNS, TCP, and TLS diagnostic tools on the runner can be used. For example, in an environment where these utilities are available:

~~~bash
nslookup api.example.internal
curl -I --connect-timeout 5 https://api.example.internal/health
~~~

Do not pass secret tokens or headers in test commands that may be recorded in shell history or process lists. Only inspect endpoints and non-sensitive information.

### 5.3. Distinguishing Timeouts from Business/Application Errors

A timeout does not prove the request was not executed. The API may have received and completed the operation while the response was lost on the return path. Retrying a resource creation request without checking status can create duplicate resources.

Before retrying a write operation after a timeout:

- Query the resource by name or ID if possible.
- Check the state and audit logs.
- Determine whether the API supports an idempotency key.
- Re-send the request only after understanding the status of the previous call.

## 6. Quota, Limit, and Capacity Errors

Quota is the limit on resources permitted within an account, project, region, or service. Capacity is the platform's actual ability to allocate resources at the moment of the request. These two concepts are related but distinct: quota may still be available while a zone lacks capacity; or a zone may have capacity while the account has hit its quota.

### 6.1. Symptoms

- Quota exceeded or limit reached.
- Unable to create additional instances, IPs, volumes, or load balancers.
- Scale-out or capacity increase requests rejected.
- Creating a new resource fails while old resources continue running.
- Replacement using create-before-destroy requires parallel execution but lacks sufficient quota.
- API returns capacity unavailable or SKU/zone unavailable.

### 6.2. Identifying the Limit Type

Check:

- Quotas per account/project and region.
- Resources in use, pending resources, and remaining quota.
- Limits by instance type, GPU, IP, storage, or database.
- Capacity of the zone or SKU at creation time.
- API request rate and concurrency limits.
- Temporary resources needed for migration, backup, or create-before-destroy.

A plan may propose creating a new version before destroying the old one. In that case, peak demand during the overlap phase exceeds the final resource count. Account for old, new, standby, and supporting components.

### 6.3. How to Handle

1. Identify the specific quota or capacity limit reached.
2. Check whether no-longer-needed resources can be safely reclaimed.
3. Adjust batch size or concurrency to reduce peak demand.
4. Select a compatible SKU or zone if policy permits.
5. Request a quota increase through governance processes when needed.
6. Update the deployment plan and cost estimate.
7. Generate a new plan after quota/capacity changes.

Do not delete live serving resources solely to free quota without evaluating downtime, dependencies, and data impact. Do not repeatedly retry a request rejected due to unchanged quota limits.

## 7. API and Provider Errors

The provider translates IaC configuration into API requests and translates responses into state or errors. Errors can stem from invalid requests, conflicting state, rate limits, service unavailability, or bugs in the provider itself.

### 7.1. Common HTTP Response Code Groups

| Group or code | Common meaning | Investigation direction |
| --- | --- | --- |
| 400 Bad Request | Invalid request or parameters | Check payload, schema, values, and attributes |
| 401 Unauthorized | Authentication failed | Check token, session, issuer, and audience |
| 403 Forbidden | Denied by permission or policy | Check role, scope, trust policy, and conditions |
| 404 Not Found | Endpoint or resource not found | Check ID, region, account, and possible permission-based hiding |
| 409 Conflict | State or operation conflict | Check concurrent operations, duplicate names, and resource state |
| 429 Too Many Requests | Rate limited | Reduce concurrency, honor Retry-After if present |
| 5xx | Service-side or gateway error | Check service health, request ID, and perform controlled retries |

These are common interpretations, not a universal contract across all APIs. Providers may remap error codes or attach custom details. Rely on service documentation and the actual error message.

### 7.2. 4xx Errors Usually Require Fixing the Cause

4xx errors typically indicate a request, permission, state, or limit issue that must be addressed. Retrying the exact same request without changing conditions usually will not succeed:

- 400: fix configuration or inputs.
- 401: re-authenticate with the right identity.
- 403: check permissions and policies.
- 404: verify resource ID, endpoint, and scope.
- 409: inspect conflicts, concurrent operations, or current state.
- 429: throttle requests and respect rate limits.

429 in particular can be transient, yet still requires slowing down or tuning concurrency rather than aggressive immediate retries.

### 7.3. 5xx Errors and Retries

5xx errors may be transient, but do not assume every operation is safe to retry. The API may have executed part of the request before the failure occurred.

A safe retry policy should:

- Limit the number of attempts.
- Use exponential backoff and jitter to avoid many jobs retrying simultaneously.
- Honor `Retry-After` if provided by the API.
- Distinguish read operations from write operations.
- Use an idempotency key if supported by the service.
- Query resource status before re-sending a create or replace request.
- Stop retrying if the error transitions to a configuration, permission, or quota error.

For example, incremental wait intervals could be 1, 2, 4, and 8 seconds plus random jitter, capped at a maximum limit. Actual values should fit the API and pipeline timeouts.

### 7.4. Distinguishing Provider Bugs from Service Errors

If the platform API is operating normally yet a specific provider version consistently generates malformed requests or misreads attributes, it may be a provider bug or schema incompatibility.

Investigation steps:

1. Record the CLI and provider versions.
2. Read the full error message and request ID.
3. Check release notes and known issues for that provider version.
4. Compare behavior in a test environment against another locked version if permitted.
5. Inspect the API directly via an approved read-only method.
6. Upgrade or pin the provider version in a reviewed change.

Do not swap provider versions directly in a production pipeline to try your luck. Dependency changes must be tested and generate a fresh plan.

## 8. State and Backend Errors

State is critical management data. State errors can leave Terraform unable to know exactly which resources are managed or unable to coordinate operations across pipelines.

### 8.1. Symptoms

- Cannot connect to backend or cannot read/write state.
- State lock is currently held.
- Incompatible state version or schema.
- State is missing, corrupted, or has a version conflict.
- Workspace or state key does not exist.
- Provider cannot map resources in state to actual resources.

### 8.2. Checks Before Fixing

- Verify backend config, workspace, and state key.
- Check backend read/write permissions and encryption keys if applicable.
- Check whether another pipeline is currently running.
- Verify the lock ID and the process holding the lock.
- Read backend logs and state version history.
- Check the Terraform version in use.

Do not use `force-unlock` just to bypass a lock error. First confirm the lock-holding process has terminated and no apply is running. An improper `force-unlock` can allow two processes to write state concurrently.

### 8.3. Do Not Delete or Edit State to Silence Errors

`state pull`, `state push`, `state rm`, and state manipulation commands can severely affect how Terraform manages resources. Only use them when the root cause is clearly identified, backups exist, and a proper review process is followed.

If a resource already exists while state lacks the mapping, an import may be required. If a resource address changed due to refactoring, a `moved` block or `state mv` may be needed. If state merely does not reflect out-of-band changes, `refresh-only` may be appropriate. Each situation requires its own specific handling.

## 9. Dependency and Deployment Ordering Errors

A resource may depend on networking, identity, secrets, a database, or another module. If a dependency is not yet ready, creating the dependent resource can fail even when its individual configuration is valid.

Symptoms:

- Resource reports that an endpoint or subnet does not exist.
- Newly created role is not yet recognized by the system.
- Service is not ready when a dependent resource starts creating.
- Downstream module receives empty or unset outputs.
- Resource creation fails because a dependency is being deleted or replaced concurrently.

How to handle:

1. Inspect the dependency graph and references between resources.
2. Verify that dependencies exist and have reached a ready state.
3. Check whether the provider/API exhibits eventual consistency.
4. Use waiters or readiness checks with timeouts instead of arbitrary sleeps.
5. Inspect the plan to verify create/update/destroy ordering.
6. Re-run the dependent step after verifying platform state.

Do not scatter `depends_on` broadly just to mask ordering bugs. Dependencies should express real relationships; unnecessary dependencies reduce parallelism and make plans harder to understand.

## 10. Remediation Selection Matrix

| Error category | Retry immediately? | Priority action | When to halt deployment |
| --- | --- | --- | --- |
| Configuration | No | Fix code or inputs, re-run validate and plan | When changes are not understood or plan has destructive actions |
| Authentication | Only after re-issuing valid credentials | Check identity, token, and trust policy | When actual identity cannot be determined |
| Authorization | Do not repeat same request | Check scope and grant least privilege | When required permissions violate policy or lack approval |
| DNS/TLS/route | After verifying root cause and stable connectivity | Fix DNS, firewall, proxy, route, or certificate | When target endpoint or environment is unverified |
| Quota/capacity | No if conditions have not changed | Lower concurrency, raise quota, or adjust approach | When capacity is insufficient or overlap cost exceeds limits |
| 409 conflict | Do not retry blindly | Check resource state and competing operations | When another process is modifying the same resource |
| 429 throttling | Bounded with backoff | Slow down rate, honor Retry-After | When rate limits remain exceeded or wait exceeds window |
| 5xx/timeout | Conditionally | Check request status, bounded retry | When uncertain whether a write operation completed |
| State/backend | Only after backend and lock stabilize | Verify state, lock, permissions, and backup | When state faces conflict risk or running process is unknown |
| Dependency | After dependency is ready | Fix ordering, readiness, or dependency config | When foundational resources are unstable or changing concurrently |

This matrix is an initial guide. Operators must make decisions based on specific error messages, provider documentation, and environment policies.

## 11. End-to-End IaC Incident Handling Workflow

A baseline runbook can follow this sequence:

1. **Acknowledge alert:** record job, environment, timestamp, and owner.
2. **Assess impact:** determine whether service is disrupted, data is at risk, or changes could continue propagating.
3. **Stop competing changes:** pause other pipelines operating on the same state or resources if needed.
4. **Preserve evidence:** save logs, plan, request ID, tool versions, and audit events; scrub secrets from shared copies.
5. **Verify target and identity:** backend, workspace, account, region, and role.
6. **Classify error:** configuration, permission, network, quota, API/provider, state, or dependency.
7. **Select remediation:** fix the actual root cause rather than reflexively retrying or granting broad permissions.
8. **Evaluate new plan:** check create, update, replace, destroy, and data impact.
9. **Approve and execute:** use the right identity, state, and change window.
10. **Verify after remediation:** query API state, run a follow-up plan, and test the service.
11. **Close incident:** document root cause, fix applied, affected resources, and preventive actions.

~~~mermaid
flowchart TD
    A["IaC pipeline reports error"] --> B["Assess impact and stop competing changes"]
    B --> C["Collect logs, plan, request ID"]
    C --> D["Verify environment, backend, and identity"]
    D --> E["Classify error"]
    E --> F{"Error category"}
    F -->|Configuration| G["Fix code or inputs"]
    F -->|Permissions| H["Fix identity or policy"]
    F -->|Network| I["Restore connectivity"]
    F -->|Quota| J["Adjust capacity or quota"]
    F -->|API/provider| K["Check status and retry conditionally"]
    F -->|State/dependency| L["Recover state or dependency under control"]
    G --> M["Re-plan and review"]
    H --> M
    I --> M
    J --> M
    K --> M
    L --> M
    M --> N["Apply upon approval"]
    N --> O["Verify infrastructure and service"]
    O --> P["Document root cause and close incident"]
~~~

## 12. Combined Example: Server Creation Fails Across Multiple Layers

Suppose a pipeline needs to create a server in a private subnet, and apply fails. Logs show the API returned an error when creating the instance.

The team investigates in order:

**Configuration:** verify instance type, image, subnet ID, region, and input variables are valid. Run validate and read the plan.

**Identity/permissions:** identify which role the provider is using, and whether the role has permission to create instances, attach network interfaces, and read images. Check that scope matches the right account/project.

**Network:** if the provider timed out calling the API, inspect DNS, proxy, routes, and endpoints. If the API explicitly returned a domain/application error, do not immediately blame the network.

**Quota/capacity:** check instance quota, vCPU quota, available IPs in the subnet, and availability of that instance type in the chosen zone.

**API/provider:** read the status code, request ID, and service message. If 429, lower concurrency and backoff; if 409, check for duplicate resources or operations; if 5xx, query instance status before retrying.

**State:** if apply created supporting resources before failing, read the state and query the API to see what already exists. Do not delete state or re-run apply before knowing actual state.

After fixing the root cause, generate a new plan and review all actions. Apply only after confirming the right environment and ensuring no unintended destructive changes exist. Finally, verify the instance, network interface, routes, security groups, and health checks.

## 13. Documenting Incidents and Preventing Recurrence

After recovery, turn lessons learned into verifiable improvements:

- Add validation for inputs that previously caused errors.
- Update modules or providers when failures stem from schemas or known bugs.
- Add policy or permission checks before plan/apply.
- Add DNS, endpoint, or connectivity checks during a preflight step.
- Monitor quotas and capacity before creating or replacing resources.
- Limit concurrency and add retry/backoff for transient errors.
- Add readiness checks for dependencies with eventual consistency.
- Improve alerting when state locks or backends encounter issues.
- Update runbooks with request IDs, symptoms, and remediation steps.

An incident report should state impact, timeline, root cause, recovery steps, verification evidence, and preventive actions. Do not include secrets or sensitive data in the report.

## 14. Checklist Before Retrying or Re-applying

- Have the failing step and resource been identified?
- Is it known whether the previous write operation partially completed?
- Are backend, workspace, account, region, and identity correct?
- Have logs and request IDs been safely preserved?
- Does the error belong to configuration, permission, network, quota, API/provider, state, or dependency?
- Has the condition that caused the error actually changed?
- Are retries bounded with backoff and a status check before re-sending?
- Have state locks and competing processes been checked?
- Does the new plan contain unexpected replace or destroy actions?
- Are credentials and permissions still valid, properly scoped, and uncompromised?
- Were the API, resources, and service verified after remediation?
- Have the root cause and preventive actions been documented?

## Conclusion

Errors in IaC pipelines should be classified by layer before taking action. Configuration errors usually require fixing code or inputs; authentication and authorization errors require verifying identity, tokens, and scope; network errors require checking DNS, routes, proxies, and TLS; quota errors require evaluating limits and capacity; API/provider errors require inspecting status codes, request IDs, and operation state; state/backend errors require protecting state and verifying locks.

Retries are only appropriate when the cause is transient and the outcome of the prior attempt has been determined. For write errors or timeouts, check actual resources before re-sending requests. After fixing the issue, generate a new plan, review its impact, apply with the proper permissions, and verify both infrastructure and services. This approach enables controlled recovery, reduces repeat incidents, and keeps state and resources consistent.
