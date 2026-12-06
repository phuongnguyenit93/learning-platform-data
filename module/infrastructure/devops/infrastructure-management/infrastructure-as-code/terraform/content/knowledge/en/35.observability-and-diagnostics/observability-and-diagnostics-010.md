# Documenting Root Cause, Remediation, and Verifying with a New Plan

When a Terraform run fails, the error message is only the starting point for diagnosis. A real-world error can stem from HCL configuration, provider versions, access permissions, networking, remote state, or partial changes that occurred during apply. If operators merely patch the line reporting the error and re-run immediately, they risk missing the root cause, repeating a half-finished operation, or introducing unintended changes.

An incident handling process must produce an auditable chain of evidence: record the initial context and error, identify the failing phase, find the root cause, select a clearly scoped fix, generate a new plan, and verify the outcome. A new plan shows what Terraform intends to do after the fix; it is a vital checkpoint before apply, though it does not replace health checks of the infrastructure and services after deployment.

This lesson places that workflow in the context of managing infrastructure with Terraform and HCL. Examples use common Terraform CLI commands; adjust workspace, backend, provider names, and parameters to fit real projects.

## Learning objectives

After this lesson, learners can:

- Document sufficient information for someone else to reproduce and investigate a Terraform error.
- Classify errors by phase: initialization, configuration validation, plan, apply, or post-deployment verification.
- Distinguish direct error messages from root causes and recognize cascading errors.
- Choose remedies aligned with configuration, providers, permissions, networking, APIs, state, or infrastructure.
- Safely handle partial apply completion, locked state, or drifted infrastructure.
- Generate a new plan after fixing, carefully read changes, and apply only after the plan is reviewed.
- Preserve before-and-after evidence without exposing secrets.

## 1. An auditable incident handling workflow

A failed apply does not mean every operation was rolled back. A provider may have created some resources before the error appeared; an external API may have received a request even if the client never got a response; state may have checkpointed part of the work. Therefore, the first step is preserving evidence and determining the actual state.

General workflow:

1. **Record:** save the timestamp, workspace, commit, tool versions, executed command, and secret-scrubbed error messages.
2. **Isolate:** determine whether the error occurred during init, validate, plan, apply, or post-deployment verification.
3. **Find root cause:** correlate Terraform logs, provider logs, API response codes, and resource statuses.
4. **Select remediation:** fix the exact layer causing the error, evaluating impacts on state and dependent systems.
5. **Generate a new plan:** use the same backend, workspace, input variables, and deployment identity; inspect all changes.
6. **Review and apply:** confirm the plan contains no unintended changes before deploying through a controlled process.
7. **Verify and close incident:** inspect resources, services, logs, and metrics; document results and operational lessons.

~~~mermaid
flowchart TD
    A["Error or unexpected result"] --> B["Record context and evidence"]
    B --> C["Identify failing phase"]
    C --> D["Find root cause"]
    D --> E["Select and apply fix"]
    E --> F["Generate new plan"]
    F --> G{"Does plan match goal?"}
    G -- "No" --> D
    G -- "Yes" --> H["Review and apply"]
    H --> I["Verify infrastructure and services"]
    I --> J["Document outcome and close incident"]
~~~

Do not delete logs or re-run repeatedly before saving initial information. Every retry can mutate remote state, making the original error harder to pinpoint.

## 2. Recording context before investigating

An error message is only meaningful alongside the run's context. Two runs of the same configuration can yield different results if they use different workspaces, credentials, input variables, provider versions, or backends.

At a minimum, record:

| Information group | Details to record |
|---|---|
| Timing and run | Start/end timestamps, pipeline ID, job ID, or correlation ID |
| Source code | Repository, branch, commit, uncommitted changes, and root module path |
| Terraform | CLI version, runner platform, executed command, and arguments used |
| Provider | Provider names, versions locked in dependency lock file, and recent changes |
| State | Backend, workspace, key or state identifier; lock status if any |
| Inputs | Variable file names, relevant environment variables, and value sources; do not record secret values |
| Resource | Relevant resource or data source address, e.g., `module.network.aws_subnet.private[0]` |
| Outcome | Failing phase, exit code, primary message, API request ID, and completed portion |
| Impact | Resources created, updated, replaced, or destroyed; affected services |

Record the exact command run, including flags such as `-var-file`, `-target`, `-replace`, `-refresh=false`, or plan file names. These flags alter the scope and how Terraform plans.

### Protecting data in evidence

Logs, plan files, state, `terraform state show` output, and environment variables can contain sensitive information. Before sharing evidence:

- Mask tokens, passwords, private keys, access keys, connection strings, and personal data.
- Do not attach full state or plan files to public tickets.
- Restrict log access permissions and retention times per organizational policy.
- Preserve error codes, resource names, request IDs, and timestamps when they do not contain secrets.
- Do not alter original log contents; create a redacted copy for sharing and keep the original in a protected location.

Marking a variable as `sensitive` masks certain values in Terraform output, yet does not guarantee secrets vanish from state, plan files, logs, or CI systems.

## 3. Identifying which phase produced the error

Classifying by phase narrows down causes. Not every error originates from the mentioned resource; a provider configuration error can cause multiple resources to fail together.

| Phase | Symptoms | Places to inspect |
|---|---|---|
| init | Cannot download providers/modules, checksum mismatch, unreachable backend | Runner network, registry, backend configuration, versions, and lock file |
| fmt or validate | Invalid HCL syntax, incompatible data types, invalid references | Configuration files, variables, outputs, module interfaces, and provider schemas |
| plan | Errors reading resources, data sources, auth, or refresh; unexpected changes | Credentials, read permissions, APIs, drift, input variables, and dependencies |
| apply | API rejects create/update/delete, timeout, quota, connection error, or partial operation | Provider logs, request IDs, remote resource status, quotas, and write permissions |
| Post-apply | Terraform reports success yet application is unavailable or metrics look bad | Health checks, OS/application logs, networking, DNS, and platform monitoring |

### Commands supporting initial checks

The following commands are examples for operators to run in the right configuration directory and workspace. They do not replace verifying identity, backend, and input variables:

~~~bash
terraform version
terraform workspace show
terraform providers
terraform fmt -check -recursive
terraform validate
terraform plan
~~~

`terraform init` typically must run before `validate` or `plan` if the directory is uninitialized or modules/providers changed. Do not add `-upgrade` just to try your luck: this option can update providers within version constraints and alter the dependency lock file. Only upgrade when it is an evaluated, version-controlled, and reviewed remediation.

`terraform validate` checks syntax and consistency against installed schemas. It does not prove credentials have cloud permissions, networking to the API works, or resources can be created successfully. `plan` is the necessary step to observe queries and changes Terraform intends against remote state.

## 4. Reading error messages and logs in order

When a run fails, read from the first meaningful message through subsequent errors. One root error can trigger many cascading errors. For example, a runner failing to resolve an API hostname can cause many data sources and resources to time out. Fixing individual resources in that situation will not solve the cause.

A Terraform message typically has these components:

- **Resource address:** resource or data source being processed.
- **Operation:** read, create, update, replace, or delete.
- **Provider message:** description from the provider or API.
- **Error code/status:** error code, such as 401, 403, 404, 409, 429, or 5xx if the API returns HTTP.
- **Request ID:** identifier to locate the corresponding event in cloud or service logs.
- **Context:** relevant configuration attribute or expression; not always where the root error lies.

Do not deduce causes solely from an HTTP code. For instance, 403 could mean missing permissions, conditional policy denial, wrong project/account, or valid credentials disallowed on that specific resource. Cross-reference the active principal, scope, policy, and request ID.

### Enabling Terraform logs when more evidence is needed

Terraform CLI supports the `TF_LOG` environment variable to adjust log verbosity. `TRACE` level is very detailed and should generally only be enabled during a controlled reproduction. `TF_LOG_PATH` can specify the target log file.

Bash example:

~~~bash
TF_LOG=DEBUG TF_LOG_PATH=terraform-debug.log terraform plan
~~~

PowerShell example:

~~~powershell
$env:TF_LOG = "DEBUG"
$env:TF_LOG_PATH = "terraform-debug.log"
terraform plan
Remove-Item Env:TF_LOG
Remove-Item Env:TF_LOG_PATH
~~~

Use the lowest log level sufficient for investigation. `TRACE` logs can become huge and may contain sensitive data, request payloads, or authentication details. Store the file in a restricted-access location, inspect it before attaching to tickets, and delete per retention policies. Once evidence is collected, disable verbose logging to avoid recording excess data in subsequent runs.

Provider logs can show which requests were sent and which responses were received. However, not all providers log equal detail or share the same log format. If deep analysis is needed, combine Terraform logs with platform audit logs, request IDs, runner logs, and information from service operations teams.

## 5. Classifying root causes

A helpful method is grouping errors by layer. The table below suggests questions to verify and types of evidence to look for.

| Cause group | Common signs | Evidence to check |
|---|---|---|
| HCL configuration | Parse errors, types, unsupported attributes, or wrong references | Configuration lines, provider schemas, variables, and outputs |
| Provider/module version | Schema differences, changed behavior, plugin or checksum errors | `required_providers`, `.terraform.lock.hcl`, release notes, and CLI version |
| Authentication | Missing, expired, or wrong account/project credentials | Actual runner identity, token expiration, and sign-in logs |
| Authorization | API returns 401/403 or policy denies | Principal, role, scope, conditions, and audit logs |
| Network and TLS | DNS errors, timeouts, connection refused, untrusted certificates | DNS, routes, proxy, firewalls, endpoints, certificates, and runner logs |
| API and quotas | 404, 409, 429, 5xx, or resource limits | Request ID, API status, quotas, rate limits, and service events |
| Dependencies and readiness | Dependent resource unready, service port not open yet | Dependency graph, machine status, health endpoints, and startup logs |
| State and drift | Lock contention, object already exists, changed resource address | Backend, lock ID, state version, refresh plan, and change history |
| Runner and external tools | Missing shell, script errors, different environment variables | Runner image, PATH, CLI versions, and script logs |

### Asking questions to find the root cause

Instead of asking only "which line errored?", ask:

1. When did the error first appear and after which action?
2. Were there any recent changes in commits, providers, credentials, policies, networking, or platforms?
3. Does the error happen on one resource or multiple resources simultaneously?
4. Can it be reproduced with the same workspace, variables, and identity?
5. Did the API receive the request? Is there a request ID or created object?
6. Does actual state differ from state or desired configuration?
7. Which fix resolves the cause without broadening permissions or replacing extra resources?

A good root cause explains both the primary symptom and cascading errors. If a hypothesis only explains one error line yet fails to explain other events, continue investigating.

## 6. Choosing a fix matching the cause

Fixes must target the layer causing the error. Avoid changing multiple variables, upgrading providers, broadening permissions, and altering resource structure simultaneously, as it then becomes very hard to identify which action actually solved the issue.

### HCL or module interface errors

Check attribute names, data types, expressions, required variables, and outputs. If a module changed its interface, update module call sites per the new contract or preserve backward compatibility if multiple consumers exist. Fix errors with small diffs, then run `fmt`, `validate`, and a new plan.

Do not insert arbitrary default values just to get past required variable errors. Those values can alter machine sizes, subnets, deployment regions, or access permissions.

### Provider version errors

Cross-check Terraform CLI version, `required_providers`, and `.terraform.lock.hcl`. If an error stems from a specific provider version, inspect release notes, known issues, and schemas for the target version. Perform upgrades or downgrades in a separate change, review the lock file, and check affected resources.

Do not delete the lock file as a generic error fix. The lock file keeps the team on the same chosen dependencies; deleting it can let providers resolve to different versions and introduce out-of-scope changes.

### Authentication or authorization errors

Identify the exact identity used by the runner. Check account, subscription, project, tenant, or role assumption; then cross-check the minimum permissions required for the specific operation. Grant permissions at the narrowest possible scope with appropriate durations.

Do not resolve 403 errors by granting global admin rights or widening permissions for all pipelines. If policies use conditions, check resource, tag, region, network, or principal conditions. After updating policies, verify the new identity in the exact pipeline environment before generating a new plan.

### Network, DNS, or TLS errors

Check whether the runner resolves the right hostnames and reaches the needed endpoints. Cross-check proxies, routes, firewalls, private endpoints, DNS zones, certificates, and system clocks. If an endpoint is only accessible from a private network, the runner must run inside that network or have an approved connection path.

Do not disable TLS verification or switch to insecure endpoints to bypass errors. Fix trust stores, certificates, DNS, or proxy configurations using trusted sources.

### Quota, rate limit, or transient API errors

Check current quotas, concurrent operations, request limits, and service health. For `429` or transient errors, use retry/backoff per provider or pipeline capabilities. Do not increase retry counts indefinitely; bound durations and record request IDs.

If the API already created a resource yet the response timed out, verify whether the object exists before retrying. Blindly recreating can cause duplicates or naming conflicts.

### Dependency and readiness errors

Referencing resource attributes typically creates automatic dependencies. `depends_on` adds ordering when no direct reference exists, yet that ordering does not guarantee the service is ready to handle requests.

If a subsequent operation needs a machine or API to be ready, use health checks, waiters, or bounded retry mechanisms suitable for the platform. Avoid adding fixed sleeps without condition checks; too short a wait still fails, while too long a wait merely slows the pipeline.

### Runner or script errors

Identify shell, PATH, file permissions, working directory, environment variables, and tool versions. Pin CLI and auxiliary tool versions in runner images or installation workflows. Run scripts in an environment matching CI and ensure exit codes accurately reflect outcomes.

Do not pass secrets in command-line arguments or logs. Use secret stores and secret-injection mechanisms supported by the CI platform; grant access only to jobs that need them.

## 7. Handling state, drift, and partially completed operations

State is the record Terraform uses to link resource addresses in configuration with actual objects. When apply fails, never assume infrastructure reverted to its prior state. Providers may have completed some operations and Terraform may have saved state for those parts.

### Checking status before retrying

Before running apply again:

- Identify which resources were created, updated, or deleted successfully.
- Inspect actual status via the platform's API or console.
- Read state using read-only commands when needed, such as `terraform state list` or `terraform state show` with the exact address.
- Generate a new plan to see how Terraform currently perceives state.
- Verify how far external actions by auxiliary scripts or pipelines progressed.

Do not manually edit state or remove resources from state just to make errors vanish. Such state manipulations can sever Terraform's link to real objects and cause the next apply to create duplicates or drop management.

### When a resource already exists outside state

If the API reports an object already exists, verify whether that object is truly the resource described by configuration. If so, consider importing via an `import` block or `terraform import` per project workflow. After importing, inspect state and generate a new plan so configuration matches the actual object.

Do not delete running objects just so Terraform can recreate them, especially for data storage, databases, IP addresses, or shared resources. Importing requires the exact resource address, provider ID, and workspace.

### When drift occurs from out-of-band changes

A normal plan refreshes status from providers and can display changes made outside Terraform. Decide whether the change is:

- **Intentional:** update configuration to describe the new state and manage it long term.
- **Unauthorized:** plan to return infrastructure to the declared state after confirming impact.
- **Meant to remain external:** establish clear ownership boundaries and consider `ignore_changes` only for attributes managed by another system.

`ignore_changes` is not a drift-erasing tool or a generic error mask. Using it without clear ownership makes unintended changes harder to detect.

### When state needs to sync with unintended or intentional changes

`terraform plan -refresh-only` shows how state would change if updated to match actual status read by the provider. `terraform apply -refresh-only` can record those changes into state without asking Terraform to modify infrastructure from the refresh-only plan.

Only use this workflow after confirming actual status is the source of truth to record. It does not automatically update HCL code to describe the new status. If configuration still differs from reality, a subsequent regular plan may propose infrastructure changes.

Do not use `-refresh=false` as a routine way to handle drift. Disabling refresh can make plans overlook the latest differences between state and infrastructure, causing apply decisions to rely on stale information.

### State locking and force-unlock

If Terraform reports it cannot acquire a state lock, check the lock ID, owner, timestamp, pipeline, and running process. Wait or coordinate with the job holding the lock if it is still active.

`terraform force-unlock` should only be considered after verifying the lock-holding process truly terminated and the lock is orphaned. Using the wrong lock ID or unlocking while another apply is still running can let two processes write state simultaneously and corrupt managed state. Never automate `force-unlock` in pipelines just because lock waiting took too long.

## 8. Generating a new plan after fixing

A new plan is evidence showing which actions the fixed configuration will lead Terraform to take. For results to be comparable and reviewable, the new plan must use the exact intended deployment context.

### Keeping inputs consistent

Before generating a plan, confirm:

- You are in the right root module and workspace.
- Backend and state key match the environment.
- Terraform CLI and provider versions match project standards.
- Exact variable files and input variables are used.
- Credentials point to the right account/project/subscription and hold needed permissions.
- Configuration and script changes are saved in a traceable commit or version.
- No other apply is concurrently modifying the same state.

If any of these conditions differ from the initial run, note it explicitly in the incident record. Do not compare two plans across different workspaces or variables as if they were the same verification test.

### Generating and saving a plan

Example of a reviewable plan workflow:

~~~bash
terraform plan -var-file="env/prod.tfvars" -out="incident-fix.tfplan"
terraform show "incident-fix.tfplan"
~~~

Read the entire plan, not just the summary. Check:

- Which resources are created, updated, replaced, or destroyed.
- Whether any resources are unexpectedly replaced.
- Which values remain unknown until apply and which resources they affect.
- Whether IAM, network, firewall, encryption, backup, database, and storage changes match the goal.
- Whether sensitive outputs or attributes might leak information when sharing the plan.
- Whether the plan still contains the original error's cause.

Plan files can contain sensitive data even if displayed output masks certain values. Store them in a protected area, restrict read access, set retention limits, and do not commit them to repositories.

If a pipeline uses `terraform plan -detailed-exitcode`, interpret exit codes accurately:

| Exit code | Meaning |
|---|---|
| 0 | Plan succeeded and no changes are proposed |
| 1 | Error occurred while creating plan |
| 2 | Plan succeeded and changes are proposed |

Pipelines must treat exit code 2 as a plan with changes requiring review, not as a technical failure. Exit code 0 also does not prove the application is healthy; it only states Terraform proposes no changes within that plan's scope.

### Do not reuse old plans after fixing

If HCL, provider versions, input variables, credentials, policies, or infrastructure state changed after creating a plan, generate a new plan. A saved plan represents the configuration and state at the time it was generated. Terraform may reject applying an old plan if state changed; even if a plan file remains technically usable, it does not reflect the new fix if generated beforehand.

Do not reuse an old plan to save time after a fix. Regenerate, re-review, and save evidence of the new plan. Once the plan is reviewed and approved, apply the exact reviewed plan file if project workflow uses saved plans:

~~~bash
terraform apply "incident-fix.tfplan"
~~~

Do not run apply simply because `plan` exited cleanly. A plan can contain destructive or replacement actions that are technically valid yet wrong for operational goals.

### Avoid narrowing plans to hide issues

`-target` should only be used in specific recovery scenarios with clear justification and understanding of dependency graph impacts. It can omit necessary changes elsewhere. Do not use `-target` routinely just to turn a plan "green".

`-replace` can instruct Terraform to replace a specific resource. Only use when replacement of that resource is confirmed necessary, downtime/data impacts are understood, and a data protection plan exists. Do not use resource replacement to work around permission, DNS, quota, or credential errors.

## 9. Investigation example: API denies subnet creation

A pipeline runs `terraform apply` and receives an error similar to:

~~~text
Error: creating Subnet: API returned 403 Forbidden
Resource: module.network.example_subnet.private
Request ID: req-7f31...
~~~

The operations team should not immediately grant admin permissions to the service principal or switch the subnet to another region. Follow the chain of evidence:

1. Record commit, workspace, provider version, runner identity, timestamp, and request ID.
2. Verify the error occurred during apply when calling the subnet create API, not during validate or endpoint resolution.
3. Check cloud audit logs by request ID to see which principal and policy denied it.
4. Verify the active principal has the right subscription/project and the role is assigned at the right scope.
5. Check whether the policy has conditions on region, CIDR, tags, or parent network.
6. Choose the narrowest fix: fix scope/conditions or grant only the permission needed to create the subnet.
7. Generate a new plan in the same workspace with the same input variables. Confirm the plan only creates the intended subnet and does not replace existing networks.
8. Review the plan, apply per procedure, and verify the subnet via API, route tables, security rules, and required connectivity.
9. Record the request ID, updated policy, new plan, reviewer, and verification results in the incident record.

If audit logs show the principal has the right permissions yet policy denied due to an invalid CIDR, adding more permissions will not resolve the error. The root cause must explain the 403 response in the actual API and policy context; do not stop at the first assumption.

## 10. Post-apply verification

A successful apply confirms Terraform completed the operations reported as successful by providers. It does not automatically prove every application, connection, or business flow works normally.

After apply, verify across multiple layers:

| Layer | What to confirm | Evidence examples |
|---|---|---|
| Terraform | State links the right resources and no unexpected changes remain | Post-apply plan proposes no unexpected changes; state reads right addresses |
| Platform | Resources exist with proper attributes and status | API/console, instance status, subnets, routes, firewalls |
| Connectivity | DNS, routes, TLS, ports, and identity work | Endpoint tests from appropriate client locations, connection logs |
| Service | Processes, health endpoints, and dependencies are ready | Health checks, OS logs, application logs |
| Observability | Metrics, logs, and alerts reflect the new state | CPU, memory, latency, error rate, alerts, and dashboards |
| Business | Critical flows work | Smoke tests or controlled test transactions |

If a new plan shows no remaining changes yet the service still fails, shift investigation to the appropriate operational layer. Do not keep editing Terraform when the cause is an application bug, data issue, DNS, or dependent service not owned by Terraform.

A post-apply plan can help confirm no unexpected drift remains. However, a plan does not replace health checks, and a zero-change plan does not mean every resource can serve traffic.

## 11. Documenting incidents so others can follow up

An incident record should be concise yet complete enough to reproduce decisions. You can use the following template in tickets or incident management systems:

~~~text
Incident ID:
Timestamp:
Environment / workspace:
Repository / commit:
Terraform CLI / provider:
Backend / state:
Command and failing phase:
Resource address:
Secret-scrubbed error message:
Request ID / correlation ID:
Confirmed impact:
Root cause:
Evidence confirming root cause:
Remediation:
Risks and mitigations:
New plan: run ID / secure storage location
Reviewed plan changes:
Reviewer / timestamp:
Apply: outcome and run ID:
Post-apply verification:
Follow-up items / owner:
~~~

Clearly distinguish three items in the record:

- **Hypothesis:** what the team suspected before having evidence.
- **Root cause:** what was confirmed by logs, APIs, configuration, or state.
- **Remediation:** specific change made to remove the cause or mitigate impact.

Do not write "fixed" solely because a subsequent run stopped reporting the same error. Document what the new plan proposed, how apply completed, and which layers were verified.

## 12. Handling approaches that worsen incidents

| Approach | Why it is risky | Better practice |
|---|---|---|
| Re-running apply without checking state | Can create duplicates or repeat partially completed actions | Check API, state, and new plan before retrying |
| Granting global admin rights to fix 403 | Over-privileges and hides policy/scope root causes | Verify principal, scope, and policy; grant least privilege |
| Deleting lock file or force-unlocking immediately | Can allow two applies to write the same state | Verify lock-owning process and handle only orphaned locks |
| Removing state entries to clear errors | Terraform can forget existing objects | Import or fix state addresses through a reviewed workflow |
| Deleting provider lock file | Can unexpectedly change provider versions | Edit version constraints intentionally and update lock file under control |
| Using `-refresh=false` so plan shows no drift | Plan may rely on stale state | Investigate differences and decide whether to sync state or fix infrastructure |
| Using `-target` to skip failing resources | Can miss dependencies and related changes | Fix root cause; use target only in reviewed recovery plans |
| Using `-replace` when error is unrelated to resource | Can cause downtime or data loss | Fix the actual failing layer; replace resources only with justification and plan |
| Disabling TLS verification or logging secrets | Creates new security risks | Fix trust chains and use secret stores |
| Treating apply success as the finish line | Applications may still be unready | Check health, metrics, logs, and smoke tests |

## 13. Practice exercises

### Exercise 1: Classifying errors

A pipeline shows three signs:

- `terraform plan` reports a timeout reading a cloud data source.
- Several resources in the plan show `unknown` values.
- Audit logs record no resource create requests.

Identify the phase and most likely root cause category. List the evidence to collect before fixing.

Hint: start with DNS, routes, proxy, endpoints, TLS, and runner connectivity to the API. `unknown` values can be a consequence of the data source failing to read; do not edit individual dependent resources before verifying connectivity.

### Exercise 2: Apply fails mid-run

An apply creates two virtual machines and a subnet successfully, yet fails attaching a policy. The pipeline is aborted immediately afterward. Describe the verification steps before re-running: checking machine and subnet status, state checkpoint, whether the policy was created, whether the lock still exists, and what a new plan would propose.

Hint: do not assume Terraform rolled everything back. Reconcile the API with state and generate a new plan in the right workspace. If the policy exists outside state, evaluate importing or fixing the attachment per workflow rather than deleting the policy right away.

### Exercise 3: Reading a plan after fixing permissions

Initially the API denied creating a security rule due to missing permissions. After granting permissions at the right scope, the new plan proposes creating the rule and replacing an existing security group.

Decide whether to apply. State the evidence needed to determine whether that replacement relates to the permission change or is an unexpected change from configuration/provider/state.

Hint: do not apply solely because the 403 error disappeared. Inspect the replacement-triggering attribute, resource address, provider version, detailed diff, and traffic impact. If replacement is outside the fix scope, investigate further before approving.

## 14. Self-check

**Question 1.** After fixing configuration or access permissions, which step confirms what changes Terraform will execute?

- A. Re-run apply with the old plan.
- B. Generate and review a new plan in the right workspace and with the right inputs.
- C. Delete state so Terraform starts fresh.
- D. Enable `TRACE` for all pipelines.

Answer: B. A new plan reflects the updated configuration, inputs, and current state after the fix. It must be reviewed before applying.

**Question 2.** An apply fails after creating several resources. What should be assumed?

- A. Terraform always rolls back all changes.
- B. All resources were created successfully.
- C. Some operations may have completed; actual status and state must be reconciled.
- D. Apply can be re-run repeatedly without checking.

Answer: C. Apply is not an atomic transaction across the entire infrastructure. Check APIs, state, and a new plan before retrying.

**Question 3.** When should `terraform apply -refresh-only` be used?

- A. When wanting to recreate all resources.
- B. When changes made outside Terraform have been confirmed as the state to record into state.
- C. When wanting to ignore all provider errors.
- D. When wanting to edit HCL automatically.

Answer: B. Refresh-only updates state to match status read from providers; it does not automatically edit HCL configuration or alter infrastructure to match configuration.

**Question 4.** Why should `force-unlock` not be run immediately upon hitting a state lock error?

- A. Because this command always deletes state.
- B. Because an active apply process may still be running and writing state.
- C. Because Terraform does not support remote backends.
- D. Because all locks expire automatically after a few seconds.

Answer: B. Only handle orphaned locks after confirming the lock-owning process has finished; unlocking while an apply is still running can cause concurrent state writes.

**Question 5.** The plan shows no remaining changes after apply, yet application health checks still fail. Which understanding is correct?

- A. The plan proved the application works.
- B. Investigation must continue in the service, network, or dependency layers that Terraform does not directly verify.
- C. `terraform apply` must be run continuously.
- D. `-refresh=false` should be used.

Answer: B. A plan reflects changes to Terraform-managed infrastructure; application health must be verified with logs, metrics, health endpoints, and smoke tests.

## Conclusion

A reliable Terraform incident handling workflow connects initial evidence to root cause, remediation, and verification results. Record context before retrying, identify which layer the error belongs to, inspect actual status if apply ran partially, and fix the right cause with the narrowest scope. After fixing, generate a new plan in the right workspace with the right inputs, review all changes before applying, and then verify both infrastructure and services. A new plan confirms Terraform's intended actions; logs, metrics, and health checks confirm the system operates as expected.
