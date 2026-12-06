# Separating Infrastructure Failures, Configuration Failures, and CI/CD System Failures

When an Infrastructure as Code (IaC) pipeline fails, error messages often appear in the same CI/CD interface even though root causes lie in very different layers. A runner may fail to start; Terraform configuration may be broken; workload identity credentials may not be issued; a cloud API may reject a request due to quota; or the newly deployed service may fail health checks after apply.

Seeing `failed` and immediately re-running the entire pipeline can repeat a deterministic configuration error, overwrite evidence, or accidentally re-execute partially successful operations. A better approach is identifying which layer failed, which stage the pipeline reached, which evidence confirms the hypothesis, and which team owns the fix.

In the `DEVOPS_IAC_FUNDAMENTALS` module, classifying failures makes CI/CD workflows easier to operate and recover. This article distinguishes three failure domains—CI/CD system failures, IaC configuration failures, and target infrastructure/platform failures—and guides evidence collection, triage, safe retries, and recovery.

## 1. Three primary failure domains

A practical classification starts by identifying which component failed to perform its responsibility.

| Failure domain | Failing components | Typical examples | Teams typically involved |
|---|---|---|---|
| CI/CD system | Source checkout, runner, queue, artifacts, secret injection, workflow engine | Runner will not pick up job, artifact download fails, invalid workflow syntax | CI/CD platform or developer platform |
| IaC configuration | HCL, variables, modules, provider configs, backend declarations, policies | Missing variable, type mismatch, invalid resource argument, bad module source | IaC/module owner or service team |
| Target infrastructure/platform | Cloud APIs, quotas, IAM/RBAC, networking, service health, resource lifecycle | Quota exceeded, API throttling, cloud permission denied, subnet out of IPs | Cloud/platform owner or service owner |

These three domains can interact. For instance, an apply job failing to obtain credentials may stem from CI/CD secret/identity binding, cloud IAM trust policy, or a wrong audience in OIDC configuration. Locate the first point where behavior diverges from expectations rather than classifying solely by error title.

## 2. Classifying by pipeline stage

The pipeline stage gives the first clue. A failure during checkout differs fundamentally from an error when Terraform calls a cloud API during apply.

| Stage | What the pipeline is doing | Common root cause groups |
|---|---|---|
| Trigger and queue | Receiving event, evaluating conditions, scheduling | Wrong workflow trigger, branch filter, concurrency group, launch permissions |
| Checkout | Fetching repository and submodules | Git token, missing branch/ref, repository permissions, runner network |
| Runner setup | Provisioning machine, image, CLI, and cache | Runner unavailable, image pull failure, disk full, missing tool version |
| Dependency init | Downloading providers/modules and initializing backend | Registry/network, lock file, source/version, backend credentials |
| Format/validate/lint | Running static code and policy checks | Syntax, schema, variable declarations, lint/policy violations |
| Plan | Reading state, refreshing, computing changes | Backend/state, provider auth, data sources, quota lookup, config/variables |
| Approval | Waiting for human or policy authorization | Protected environment, reviewer permissions, expired approval |
| Apply | Calling APIs to create/update/delete resources | Cloud IAM, quotas, API errors, dependencies, conflicts, timeouts |
| Post-deploy | Verifying service and recording outcome | Health checks, routing, DNS, application readiness, monitoring |

The stage narrows the search, but is not conclusive by itself. For example, `terraform init` can fail because the runner cannot reach the registry (CI/network), because a module source is wrong (configuration), or because a registry token expired (credential/identity). Inspect logs and pinpoint the true source.

## 3. Symptoms of CI/CD system failures

CI/CD failures usually occur before Terraform evaluates configurations or before calls reach cloud APIs.

### Runners and execution environment

Symptoms include:

- jobs stuck queued unusually long or no runner picks up the job;
- runner disconnects, runs out of disk space, or hits resource limits;
- container images fail to pull;
- shell, executable, or CLI missing from `PATH`;
- jobs killed by runner timeouts or resource caps;
- corrupted caches breaking dependency or binary restoration.

Inspect runner status, images, machine resources, job initialization logs, and reproducibility using a non-Terraform test job. If multiple repositories fail on the same runner pool or at the same time, the incident likely sits in the CI/CD platform.

### Workflows, triggers, and pipeline permissions

Workflows may fail to trigger or execute the wrong job due to:

- trigger filters not matching the branch/tag/event;
- invalid YAML syntax or expressions;
- protected branches/environments blocking the execution source;
- CI tokens lacking checkout or artifact download permissions;
- concurrency groups holding jobs pending or canceling pending runs per policy;
- expired or unpublished pipeline artifacts.

Workflow issues can usually be confirmed in orchestration logs before reading Terraform output. Inspect event payloads, refs, job dependencies, token permissions, and runner history.

### Artifact and secret injection

If plan artifacts fail to publish/download or jobs do not receive secrets, check CI/CD integration:

- do artifact paths and names match between producing and consuming jobs?
- did the artifact expire or get purged by retention policy?
- does the job have permission to read artifacts from the prior workflow?
- is the secret exposed to the right branch/environment?
- were protected variables withheld because the job ran from a fork or untrusted context?
- was a workload identity token issued to the job?

Never print secrets to logs to verify injection. Check presence, metadata, scope, or authentication status only; never display secret values.

## 4. Symptoms of IaC configuration failures

Configuration failures are usually reproducible locally or in a sandbox using the exact same toolchain version and inputs.

### Syntax and schema errors

Example:

```hcl
resource "aws_instance" "app" {
  ami           = var.ami_id
  instance_type = var.instance_type
  subnet_id     = var.subnet_id
  missing_value =
}
```

Incomplete expressions fail parsing before any resource provisioning begins. Similar issues are caught by `terraform fmt -check`, `terraform validate`, or editor diagnostics.

Schema errors appear when referencing nonexistent arguments, omitting required attributes, or passing wrong types. Causes include misspelled attribute names, unexpected provider versions, or consulting docs for a different provider version.

### Variables and module inputs

Configuration may be syntactically valid yet fail planning because:

- required variables are missing;
- variable values fail type checks or validation rules;
- environment variables are misnamed;
- module sources or versions do not exist;
- module inputs/outputs are wired incorrectly;
- default values do not fit the target environment.

Compare actual input variables against the module contract, and inspect environment-specific `*.tfvars` and pipeline variables. Never log secrets to debug; verify secret sources and read permissions via metadata or safe authentication checks.

### Provider and backend configuration

Errors such as unconfigured provider aliases, wrong regions, backend keys pointing to the wrong state, or incompatible provider constraints typically belong to IaC configuration/toolchain. However, authentication errors can also point to platform credentials or permissions.

Check in order:

1. Terraform CLI version running;
2. provider sources/versions and `.terraform.lock.hcl`;
3. provider aliases, region/account, and module provider mappings;
4. backend type, bucket/container, key, and workspace;
5. input variables and environment configs;
6. execution identity granted to the job.

Do not reflexively run `terraform init -upgrade` to fix every init failure. Upgrading providers can change dependencies and plan behavior; update only after confirming constraints/lock files are the root cause and reviewing changes.

## 5. Symptoms of target infrastructure or platform failures

Infrastructure failures occur once configurations and pipelines reach cloud/API interaction, and the platform cannot or will not fulfill the request.

### Cloud permissions and identity

`AccessDenied`, `Forbidden`, `AuthorizationFailed`, or similar errors can stem from:

- the pipeline role missing a required action;
- policy resource scopes excluding the target resource;
- trust policies denying workload identity role assumption;
- permission boundaries, SCPs, or organizational policies blocking the action;
- expired tokens or credentials belonging to another account/project;
- resource policies denying the principal.

To classify accurately, inspect the actual identity used by the provider, target account/project/tenant, denied action, resource ARN/ID, and policy evaluation logs if available. Never grant temporary administrator permissions just to see if the error disappears.

### Quotas, capacity, and service limits

Quota or capacity errors typically surface clear messages like quota exceeded, insufficient capacity, limit reached, or service limit. They vary by region, instance family, account, and time.

Check current quotas, regional capacity, existing usage, and plan demands. Resolutions include reducing scope, choosing an approved alternative resource type/region, or requesting a quota increase through platform processes.

### APIs, networking, and dependent services

Errors such as timeouts, DNS resolution failures, TLS handshake errors, connection resets, throttling, or 5xx responses may arise from:

- runners lacking routes to API endpoints;
- runner environment proxies/firewalls/DNS;
- cloud API degradation or rate limiting;
- service endpoints or dependencies not yet ready;
- eventual consistency right after resource creation;
- connectivity errors to state backends or registries.

Distinguish network errors from runners to registries/backends versus cloud provider API errors. Both can present as timeouts, yet belong to different owners and remediation paths.

### Resource conflicts and actual state

Clouds can reject resource creation because a name already exists, an IP is already allocated, dependencies have not finished deleting, or a resource is locked by another operation. Some errors signal drift or unclear ownership rather than transient glitches.

Inspect resource IDs, live status, state, and change history before retrying. Never delete an existing resource of the same name or import it into state without confirming ownership.

## 6. Failure classification and evidence matrix

The matrix below supports initial triage. It does not replace detailed logs or environment inspection.

| Symptom | Suspected domain | Evidence to gather | First action |
|---|---|---|---|
| Job queued, no runner logs | CI/CD | Runner pool status, queue time, event/job ID | Check runners and concurrency groups |
| Repository checkout failed | CI/CD / source access | Repository URL/ref, token scope, checkout logs | Verify ref and checkout permissions |
| Terraform executable not found | CI/CD / tool setup | Runner image, `PATH`, setup step | Fix image/setup and pin tool version |
| `terraform fmt` or `validate` failed | IaC config | File, line, diagnostics, CLI/provider versions | Fix syntax/schema/contract |
| Module/provider download failed | Config or CI/network | Source/ref, lock file, registry response, DNS/network logs | Verify source/version and network path |
| Backend cannot find state key | Backend/config or platform | Backend config, workspace, object key, access logs | Verify target environment and state location |
| Assume role / OIDC failed | Identity config or CI/CD | Issuer, audience, subject claims, trust policy, job context | Compare claims and trust rules; never log tokens |
| Cloud API returned AccessDenied | Infrastructure/IAM | Principal, denied action, resource ID, policy evaluation | Adjust exact permissions or resource policy |
| Quota/capacity exceeded | Infrastructure | Region, resource type, quota usage, provider error code | Assess quota/capacity and alternatives |
| API throttling / 5xx | Infrastructure/API | Request ID, timestamp, status code, `Retry-After` | Check service health and retry with backoff if safe |
| Saved plan stale | State/concurrency | State serial/version, pipeline history, plan metadata | Stop apply and generate a new plan for review |
| Apply timed out, unknown outcome | Infrastructure or runner | Job logs, cloud operation ID, state, resource status | Do not retry immediately; check how far operations completed |
| Apply succeeded, health checks failed | Runtime/service | Deployment outputs, health endpoint, logs, metrics | Triage service and post-deployment dependencies |

## 7. Systematic triage procedure

When a pipeline fails, follow a consistent workflow to minimize guesswork.

### Step 1: Establish scope and timing

Record:

- pipeline/job/run ID and start/end timestamps;
- repository, commit SHA, branch/tag, and workflow version;
- environment, account/project, region, workspace, and backend key;
- Terraform CLI, provider versions, and runner image;
- first failing step and exit code;
- recent changes, concurrent jobs, or related manual operations.

Do not start by reading only the last line of the log. Root errors usually appear before the pipeline prints its final `failed` summary.

### Step 2: Identify the failure boundary

Ask: did the job start? Did Terraform run? Did the provider call cloud APIs? Is there a platform request ID or operation ID?

- If the runner never started, investigate the CI/CD platform.
- If Terraform stopped at parse/validate, investigate IaC configuration/toolchain.
- If the provider sent requests and received errors, investigate identity/quotas/APIs/resources.
- If apply finished but health checks failed, investigate post-deployment service behavior.

### Step 3: Collect minimal necessary evidence

Gather job logs, Terraform diagnostics, provider error codes, request IDs, backend/workspace metadata, state version/serial, and resource status. Record timestamps and time zones to correlate with cloud and CI/CD audit logs.

Never put state, plans, tokens, private keys, or secret values into unprotected tickets or logs. When sharing logs, redact sensitive data while preserving necessary error codes, resource IDs, and correlation IDs per policy.

### Step 4: Form a testable hypothesis

For example: "The plan job cannot access the backend because workload identity is rejected by the trust policy" can be tested via subject/audience claims and backend logs. "Terraform broke" is too broad and does not point to verifiable evidence.

Change only one factor at a time when possible, then re-run the smallest check capable of confirming the hypothesis. Avoid changing credentials, provider versions, backends, and configuration simultaneously, which obscures the true cause.

### Step 5: Route to the right owner with context preserved

If the failure belongs to the CI/CD platform, hand off job ID, runner pool, timestamp, and failing step to the platform owner. If it belongs to modules/config, hand off commit, file/line, diagnostics, and input contract to the IaC owner. If it belongs to the cloud, hand off request ID, principal, resource ID, region, and provider error code to the cloud owner.

Never send secrets or full state during handoffs. Recipients need enough evidence for tracing, not raw secret values.

## 8. Differences between retry, rerun, and rollback

These three actions are often confused:

- **Retry:** re-attempting a failed operation, typically for transient errors.
- **Rerun:** re-executing part or all of a workflow.
- **Rollback:** performing an intentional change to return a service or resource to a prior or safe state.

Re-running a pipeline is not a rollback. If apply created partial resources before timing out, a rerun may resume or cause conflicts depending on state and provider. Inspect live state before deciding.

### When is a retry appropriate?

Retries may fit when:

- an API returns throttling or transient errors with retry guidance;
- registry/backend connectivity briefly drops;
- a runner experiences a transient infrastructure fault before Terraform makes changes;
- a read-only job can run again safely without side effects.

Use exponential backoff, jitter, and retry limits. If a provider returns `Retry-After`, honor the specified delay when possible.

### When should you not auto-retry?

- syntax, schema, or validation errors;
- policy denials or missing approvals;
- permission denied requiring IAM adjustments;
- quota/capacity issues requiring condition changes;
- stale saved plans;
- resource conflicts or unexplained drift;
- apply timeouts where completion status has not yet been verified.

These cases require investigation or a fresh plan, not repeating the same command.

## 9. Handling failures in each Terraform stage

### Init failure

Inspect provider/module sources, version constraints, lock files, registry connectivity, backend configuration, and credentials. Distinguish network inability to reach a provider from nonexistent sources/refs. Run `init -upgrade` only when intentionally updating dependencies and reviewing lock file diffs.

### Validate failure

Read file/line diagnostics and check syntax, schemas, types, and references. These are usually configuration errors fixable without cloud credentials. Never grant apply permissions to troubleshoot validate errors.

### Plan failure

Check backend, state, workspace, provider identity, variables, data sources, and API read permissions. If the plan shows unexpected mass changes, stop before apply and check drift, commit, and inputs. Never treat a successful plan as approval for changes.

### Apply failure

Identify the last provider request, resource address, operation ID, and current state. The cloud may have completed the operation even if the runner never received the response. Inspect live resources before retrying; then generate a new plan to determine next steps.

### Post-deploy check failure

Apply can succeed from an IaC perspective while the application remains unhealthy due to DNS, routes, firewalls, secrets, database migrations, or unready dependencies. Inspect health endpoints, application logs, metrics, and dependent services. Decide between rollback and roll-forward based on service impact, not just Terraform's exit code.

## 10. Example: OIDC assume role failure

A production pipeline runs `terraform plan` and fails to assume its role. Never attach administrator access keys to "test quickly." Identify which boundary failed:

1. Verify whether the job is permitted to request an OIDC token.
2. Confirm which repository, branch, and environment the workflow is running from.
3. Verify the requested issuer and audience match the trust policy.
4. Check whether subject claims satisfy repository/branch/environment conditions.
5. Confirm the role ARN and target account match the environment.
6. Check STS/federation logs and token issuance timestamps.

If the job never received a token, the issue likely sits in CI/CD permission config. If a token was issued but the trust policy rejected the subject, the issue sits in identity federation between CI and cloud. If role assumption succeeded but subsequent API calls return AccessDenied, inspect the role's permission policy for the specific action/resource.

## 11. Example: apply timeout when the resource was already created

A pipeline sends a request to create a database. The cloud API accepts the request and begins provisioning, but the runner times out before receiving completion. The job reports failed while the database may already exist or still be provisioning.

Safe procedure:

1. Do not re-run apply immediately.
2. Retrieve the request/operation ID and check operation status in the cloud.
3. Locate the database by resource ID/name in the correct account and region.
4. Inspect Terraform state to see whether the resource address was recorded.
5. If the resource exists yet state lacks it, determine why and reconcile via import/state reconciliation per procedure.
6. Run a new plan to see what Terraform intends next.
7. Proceed only after the owner confirms status and impact.

Creating a duplicate database adds cost and data risk. Deleting a provisioning database without checking dependencies can worsen the outage.

## 12. Logging and pipeline observability

For fast classification, logs need consistent context linking CI/CD with cloud telemetry.

Record:

- pipeline, job, and run IDs;
- commit SHA, workflow version, and environment;
- runner ID/image and toolchain versions;
- Terraform command/phase and exit code;
- workspace/backend scope, without credentials;
- provider request ID, cloud operation ID, and error code;
- start/end timestamps, retry count, and timeout;
- post-operation resource status;
- approver and executing workload identity.

Use correlation IDs or run ID metadata to link CI/CD, provider, and cloud audit logs. Synchronize runner and log system clocks for accurate event alignment.

### Protecting log data

Logs can accidentally capture variables, command arguments, state excerpts, or secrets. Ensure you:

- disable debug output that could print credentials when unnecessary;
- enable CI/CD secret masking without relying on it exclusively;
- avoid `set -x` on scripts handling secrets;
- never print full plans/state into public logs;
- restrict readers of production artifacts and logs;
- enforce retention per policy and store audit logs in tamper-resistant locations.

## 13. Designing pipelines for clear failure classification

A well-structured pipeline isolates steps, returns accurate exit codes, and records separate outcomes per stage.

Example logical structure:

```yaml
stages:
  - source_and_setup
  - static_checks
  - plan
  - policy_and_review
  - apply
  - verify

jobs:
  static_checks:
    commands:
      - terraform fmt -check -recursive
      - terraform init -backend=false -lockfile=readonly
      - terraform validate

  plan:
    needs: [static_checks]
    commands:
      - terraform init -lockfile=readonly
      - terraform plan -out=tfplan

  apply:
    needs: [policy_and_review]
    protected_environment: production
    commands:
      - terraform apply tfplan

  verify:
    needs: [apply]
    commands:
      - run_service_health_checks
```

This is pseudocode, not syntax for a specific CI platform. Real workflows require exact syntax for GitHub Actions, GitLab CI, Azure DevOps, or Jenkins, alongside artifact protection, approvals, identity, concurrency, and policies.

### Keeping per-layer outcomes distinct

Instead of one monolithic script returning a generic error, split jobs/steps to distinguish clearly:

- setup/runner failures;
- source/dependency failures;
- format/validate failures;
- plan/backend/provider failures;
- policy/approval failures;
- apply/cloud API failures;
- post-deploy health failures.

Never swallow errors and exit 0 so the pipeline continues as if it succeeded. If a step cannot evaluate, mark it explicitly as `unknown` or `not evaluated`, never `pass`.

## 14. Runbooks and incident closure criteria

Each recurring failure class should have a concise runbook covering:

1. Common symptoms and error messages.
2. Likely pipeline steps and systems involved.
3. Evidence to collect.
4. Safety checks before retrying or fixing.
5. Owner and escalation path.
6. Remediation steps and rollback conditions.
7. Post-fix verification steps.
8. Updating incident records and lessons learned.

Close an incident only when:

- the root cause is identified or an accepted hypothesis has mitigating actions;
- Terraform state and live resources have been reconciled;
- the service passes required health checks;
- the pipeline can run cleanly through normal workflows;
- temporary permissions/credentials have been revoked or adjusted;
- evidence and corrective changes are documented.

If root cause remains unknown, you may restore service and close the operational incident per organizational policy, while creating a tracked follow-up with an owner and due date.

## 15. Common mistakes when handling pipeline failures

| Wrong approach | Why it is dangerous | Proper practice |
|---|---|---|
| Immediately re-running the entire pipeline | Can repeat partially completed apply operations | Inspect state and resources before retrying |
| Granting admin rights to fix AccessDenied | Masks exact missing permissions and widens blast radius | Identify the denied principal/action/resource |
| Upgrading providers to fix arbitrary errors | Can introduce schema changes and new plans | Confirm dependency version is root cause before upgrading |
| Deleting state or locks on job failures | Risks losing resource tracking or allowing concurrent writers | Verify active processes and backend before touching state |
| Bypassing policy failures to keep pipelines moving | Pushes risky configs into production | Fix rules or grant exceptions via approval workflow |
| Assuming timeouts mean the cloud did nothing | Resources may already exist or be provisioning | Query operation ID and resource status |
| Printing full environments/state to logs | Risks leaking secrets | Mask, restrict logs, and emit only needed metadata |
| Lumping all errors into `deployment failed` | Obscures ownership and root cause | Separate failure phases and error domains |

## 16. Recommended triage workflow

When an IaC pipeline fails:

1. Record run ID, commit, environment, workspace, and first failing step.
2. Determine whether Terraform executed and whether providers called cloud APIs.
3. Tentatively classify as CI/CD, IaC configuration, or target infrastructure/platform.
4. Collect logs, diagnostics, error codes, request IDs, state metadata, and resource status.
5. Check secrets/identities safely without printing secret values.
6. Form a testable hypothesis and route to the right owner.
7. Retry only transient failures once verified safe; use backoff and attempt limits.
8. For configuration or policy errors, fix the cause and re-run appropriate checks.
9. For ambiguous applies, inspect cloud operations, state, and resources before continuing.
10. After fixing, generate a new plan if needed, review, apply under control, and verify the service.
11. Document root cause, actions taken, and update runbooks/monitoring.

## 17. Self-check

A production pipeline fails in different scenarios. Identify the failure domain and evidence to gather:

- Runners are not picking up jobs while other workflows are also queued: which layer do you check?
- `terraform validate` reports a missing argument: who fixes it and are cloud credentials needed?
- `terraform init` cannot download a provider: how do you separate a wrong source from a registry/network error?
- An OIDC token is issued, yet the cloud denies role assumption: which claims and policies do you inspect?
- The cloud API returns quota exceeded: is this an IaC syntax error?
- Apply times out, yet the resource may already exist: why not rerun immediately?
- A saved plan goes stale after another pipeline applies: how must artifacts and reviews be regenerated?
- Apply succeeds, yet health checks fail: which runtime dependencies should be checked?

Proper failure classification lets teams intervene at the right layer, route to the right owners, and avoid destructive remediation. When pipelines preserve rich context, isolate stages cleanly, and enforce safe retry rules, IaC incidents become far easier to investigate, recover from, and prevent.
