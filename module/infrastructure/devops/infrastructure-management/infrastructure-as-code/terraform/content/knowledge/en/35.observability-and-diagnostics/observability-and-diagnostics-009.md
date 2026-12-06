# Identifying Cases Where Configuration Is Valid but the Provider Has Bugs or Limitations

## Objective

A Terraform configuration can be syntactically valid, pass `terraform validate`, and generate a plan, yet still fail when the provider calls the cloud or target service API. The cause may lie in access permissions, quotas, API limits, eventual consistency, timeouts, differences between the provider schema and the API, plugin version bugs, or service behavior. These situations must be diagnosed layer by layer rather than repeatedly editing HCL or re-running apply.

A provider is the translation layer between Terraform and an external API. The provider reads schemas, validates configuration, translates resource arguments into API requests, processes responses, and synchronizes results into state. The provider can also normalize values, retry certain transient errors, abstract API differences, and determine which attributes require replacement. Therefore, errors can arise even when HCL has no mistakes.

This lesson belongs to the **DEVOPS_INFRASTRUCTURE_MANAGEMENT_INFRASTRUCTURE_AS_CODE_TERRAFORM** module. The module guides practical infrastructure management with Terraform and HCL, from providers, resources, and modules to plan/apply workflows and the dependency graph; it also helps you protect state, use backends and locking, detect drift, test changes, and integrate CI/CD for controlled infrastructure deployment. Within the **Observability and Diagnostics** chapter, this lesson focuses on identifying cases where configuration is valid but the provider has bugs or limitations, gathering evidence, and choosing safe handling approaches.

After completing this lesson, you can:

- Distinguish HCL errors, schema errors, provider errors, API errors, and runtime environment errors.
- Read error messages to identify the failing phase and request.
- Check provider version, lock file, alias, region, account, and identity.
- Identify throttling, quotas, eventual consistency, and service limits.
- Understand the impact of timeouts, retries, and parallelism.
- Recognize differences between provider schema, API behavior, and actual values in state.
- Investigate perpetual diffs, drift, `ForceNew`, and read-after-write errors.
- Handle partial apply failures without creating duplicate resources or corrupting state.
- Safely collect logs and build reproducible provider bug reports.
- Choose workarounds or provider upgrades based on evidence.

## Why does an operation fail when HCL is valid?

Terraform has multiple processing layers. `terraform validate` primarily checks configuration structure and static constraints known to Terraform; it does not prove the target API will accept every request, that the identity has sufficient permissions, or that the service is ready.

~~~mermaid
flowchart TD
    A[HCL configuration] --> B[Terraform core validation]
    B --> C[Provider schema and configuration]
    C --> D[Plan and refresh]
    D --> E[Provider API request]
    E --> F[Remote service]
    F --> G[Provider response handling]
    G --> H[Terraform state]
    F -->|API error| I[Error diagnosis]
    G -->|Plugin or mapping issue| I
    I --> J[Fix config, identity, version or service dependency]
~~~

A configuration may pass layers A and B yet fail at C through H. For example:

- The resource type exists, but the service API is not enabled in the account.
- A field is valid according to the schema, but its value exceeds quota or is unsupported in the region.
- The provider uses properly formatted credentials, but the identity lacks permissions on the specific resource.
- The API returns `202 Accepted`, and the resource is not ready yet when the provider reads it back.
- API throttling due to many resources being created concurrently.
- The provider version has a bug when converting a field or processing a response.
- The service normalizes values differently from HCL, creating a perpetual diff.

The key is determining which phase the error occurred in and which layer owns that behavior.

## Classifying errors by phase

| Phase | Symptoms | Inspection direction |
|---|---|---|
| init | Cannot download provider, checksum mismatch, version conflict | Required providers, lock file, registry/mirror, network |
| Provider configuration | Missing endpoint, region, or credentials | Provider block, environment, alias, identity |
| Schema/validation | Unsupported argument, invalid type, or block | Provider version/schema and resource documentation |
| Plan/refresh | Read API fails, state mismatch, provider crash | Remote object, permissions, API response, and provider logs |
| Apply/create | API rejects request, quota, throttling, or timeout | Request parameters, quota, retry, service health |
| Apply/update | Update unsupported or provider requires replacement | API capability, schema `ForceNew`, and lifecycle |
| Read-after-write | Create succeeds but subsequent read does not see object | Eventual consistency and provider retries |
| Delete | Resource was deleted outside Terraform or API is no longer accessible | Remote inventory, state, and delete semantics |
| State refresh | Values keep changing or unstable diff | API normalization, computed fields, and provider bug |

Do not lump everything together as "Terraform failed". Record the command/phase, resource address, provider source/version, error code, and timestamp to narrow down the scope.

## Start with provider version and schema

Provider schemas change across versions. A field may be added, change type, change defaults, or change replacement behavior. An older provider may not understand a new attribute; a newer provider may fix bugs or change behavior.

### Pinning provider versions

Example version constraint declaration:

~~~hcl
terraform {
  required_version = ">= 1.6.0"

  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 5.80"
    }
  }
}
~~~

The constraint specifies the acceptable version range. The `.terraform.lock.hcl` file records the selected provider version and corresponding checksums so subsequent `init` runs install the same verified binary. Commit the lock file to source control per project procedures.

Do not use `terraform init -upgrade` as a first reflex when encountering production errors. Upgrading can change schemas, defaults, diff behavior, or require a newer Terraform CLI. Before upgrading:

1. Read the provider release notes and changelog.
2. Identify the current version in the lock file.
3. Create a test branch or workspace.
4. Run `init`/`plan` and review diffs in a safe environment.
5. Check whether resources experience replacement or state migration changes.
6. Update the lock file only after evaluating the results.

### Inspecting the schema Terraform is using

You can export the provider schema to verify argument names, data types, nested blocks, and computed attributes:

~~~bash
terraform providers schema -json
~~~

The schema shows what the current provider binary exposes; it does not fully describe all runtime API limits. Cross-reference the documentation for the locked provider version and the service's API documentation.

### Provider source and lock file

Check the provider source address, namespace, and version constraint. Two providers with similar display names but different sources may be completely different implementations. In environments with a registry mirror, verify the mirror provides the exact version and checksums.

Do not manually edit checksums in the lock file to bypass errors. If checksums do not match, verify the binary source, mirror, and provider distribution workflow before proceeding.

## Checking provider configuration, aliases, and identity

A valid configuration can call the wrong account, project, subscription, or region if provider aliases and environments are not passed as intended.

~~~hcl
provider "aws" {
  region = var.primary_region
}

provider "aws" {
  alias  = "shared_network"
  region = var.network_region

  assume_role {
    role_arn = var.network_read_role_arn
  }
}

data "aws_vpc" "shared" {
  provider = aws.shared_network
  id       = var.shared_vpc_id
}
~~~

When an error appears on only one resource, check whether that resource uses the default provider or an alias. Child modules may need provider configurations passed explicitly:

~~~hcl
module "network_consumer" {
  source = "./modules/network-consumer"

  providers = {
    aws = aws.shared_network
  }
}
~~~

### Questions to verify

- Is the provider calling the right account/project/subscription?
- Does the region support the resource type and features in use?
- Are credentials coming from environment, profile, OIDC, or assume role?
- Did the role session expire or get restricted by a session policy?
- Did the child module receive the right provider alias?
- Is the runner using the same identity as manual checks?
- Are environment variables like `AWS_PROFILE`, `ARM_*`, `GOOGLE_*`, or endpoint overrides altering the credential chain?

Identity verification commands should be run using the exact shell and identity of the pipeline. For example, AWS can use `aws sts get-caller-identity`; Azure and Google Cloud have equivalent tools to display the current principal. Only check identity; do not print access tokens or secrets to logs.

### Authentication differs from authorization

Authentication answers "who sent the request"; authorization decides whether that principal is allowed to perform the action on the resource. `401` or `Unauthenticated` usually indicates missing, wrong, or expired credentials. `403` or `AccessDenied` usually indicates permissions, trust policies, resource policies, or organization policies.

However, error codes are not always absolute: some services return `404` to hide resources the caller lacks permission to view. Read the error code, request ID, and service audit logs before concluding.

## API validation and service limits

The provider schema validates what the provider knows before calling the API. The target service may still enforce additional rules:

- Resource names have character/length limits or must be globally unique.
- An instance type/SKU is unavailable in the selected region.
- A feature is only available on a certain tier or API version.
- Encryption keys must be in the same region/account or have compatible policies.
- Network ranges, subnet counts, attachments, or sizes exceed limits.
- Resources depend on service quotas, licenses, or feature flags.
- Organization policies prohibit a resource type even when the identity has IAM permissions.

Messages such as `InvalidParameter`, `InvalidConfiguration`, `QuotaExceeded`, or `FeatureNotAvailable` are typically evidence from the service API. Fix HCL to meet the service's actual requirements; changing provider versions cannot increase quotas or enable a disabled feature.

### Checking quotas before apply

When a resource succeeds in dev but fails in production, compare quotas and usage across the two accounts/projects. Check quotas by region and resource family, not just account-level totals.

If a quota increase is needed, use the cloud provider's process and wait for confirmation that the new quota is active. Do not repeatedly re-run apply because each request will continue to fail or add load to the API.

## Eventual consistency and read-after-write

Many cloud APIs process operations asynchronously. An API may confirm a create was accepted while inventory, data sources, or other endpoints do not see the resource immediately. This is eventual consistency.

Example:

1. Terraform sends a request to create an IAM role or network resource.
2. The API returns an ID and accepted status.
3. The provider calls another API to read the resource or attach a policy.
4. The secondary service has not synchronized data yet and returns `NotFound` or `Conflict`.
5. Some time later, the exact same query succeeds.

Good providers usually have retry/backoff for known transient cases. However, retries cannot solve every error or every limit.

### Distinguishing transient errors from configuration errors

| Symptom | Possibly transient error | Possibly configuration/permission error |
|---|---|---|
| `NotFound` right after create | Read replica not yet synchronized | Wrong ID, account, or region |
| `Conflict` on attach/update | Prior operation not finished yet | Resource already in incompatible state |
| `429`/throttling | Requests temporarily exceed rate limit | Pipeline concurrency too high or low API quota |
| `5xx` | Service incident or overloaded backend | Request triggers service bug/edge case |
| `401` | Token expired in long-running job | Broken credential chain |
| `403` | Newly updated policy not yet propagated | Missing IAM/RBAC or organization policy |

Do not retry indefinitely on `InvalidParameter`, `AccessDenied`, or misconfiguration. Retries are only useful when the error is likely to resolve after a short wait.

### Backoff and timeouts

Exponential backoff progressively increases wait times between attempts; jitter adds randomness so multiple workers do not retry at the same instant. The provider SDK may already implement retries for certain status codes. Read provider/SDK documentation to understand:

- Which errors are retried.
- Maximum number of attempts.
- Maximum wait time.
- Whether retries apply to create/update/delete.
- Whether the request is safe to resend.

Do not assume all providers share the same retry policy. Timeout configuration usually lives in a resource-specific `timeouts` block, used only when the resource/provider supports it. Illustrative example:

~~~hcl
resource "aws_db_instance" "application" {
  identifier        = var.database_identifier
  instance_class    = var.database_instance_class
  allocated_storage = 100
  engine            = "postgres"
  username          = var.database_username
  password          = var.database_password

  timeouts {
    create = "90m"
    update = "90m"
    delete = "90m"
  }
}
~~~

This is an example of how a resource provider's timeout configuration looks; verify supported operations and arguments for the provider version in use. Increasing a timeout only lets the operation wait longer. It does not fix bad requests, missing permissions, or service quotas.

## Throttling, rate limits, and parallelism

Terraform executes independent operations in parallel. When a configuration has many resources or multiple pipelines call the same API concurrently, the request rate can exceed service limits.

Common symptoms:

- `429 Too Many Requests`, `Throttling`, `Rate exceeded`.
- `503 Service Unavailable` during bursts of operations.
- Apply fails intermittently; retrying a subset of resources succeeds.
- API audit logs record request bursts from the same principal.

### Reducing parallelism as a diagnostic measure

Terraform CLI provides the `-parallelism` option to limit concurrent operations. Example:

~~~bash
terraform apply -parallelism=5
~~~

Lowering parallelism can help determine whether an error relates to API load and temporarily reduce bursts. It is not a substitute for proper quotas or retry policies. If other pipelines also call the API concurrently, manage concurrency at the pipeline/workspace level according to service limits.

### Sustainable handling

1. Identify which API/action is throttled from error codes and request IDs.
2. Read the service's quota/rate limits by account, region, and operation.
3. Check the number of concurrent pipelines and resource operations.
4. Use a provider/SDK version with appropriate retry behavior.
5. Reduce parallelism selectively if needed to dampen request bursts.
6. Split rollouts into batches if the service enforces time-window limits.
7. Monitor throttling rates after changes.

Do not add `time_sleep` before every resource. Fixed sleeps typically slow down pipelines without guaranteeing requests clear rate limits or consistency windows.

## Provider schema is not the entire API contract

The provider schema is the HCL interface exposed by the provider. The target API may have additional constraints, defaults, states, or behaviors not fully represented in the schema.

Examples:

- The provider accepts a string, but the API only accepts a region-specific set of values.
- An optional field is sent with a different default by the provider than in the console.
- The API returns normalized values, such as uppercase/lowercase names or canonical CIDRs.
- A field is marked `ForceNew` because the provider does not support updates even though newer APIs do.
- The API adds a new attribute, but the provider version has not exposed it yet.
- The API response omits a field when it equals the default; the provider must infer or re-read it.

When needing new features, check API support and provider release notes. Do not add nonexistent arguments to HCL expecting the provider to forward them directly.

### Optional, computed, and defaults

Attributes can be:

- **Required:** the user must provide a value.
- **Optional:** the user may omit it.
- **Computed:** returned by the provider/API after reading or creating.
- **Optional + Computed:** the user can set a value; if omitted, the provider/API decides.

If a field is omitted, the value in state may differ from what you expect based on the console or API docs. Read the schema for the exact version and inspect state after refresh.

### Diff normalization and perpetual diffs

A provider may normalize values before sending or after reading the API. If HCL and the response continually differ, `plan` may show repeated changes even with no functional change.

Examples:

- The API sorts CIDR lists or rules in a different order.
- The provider does not normalize the casing of a field.
- The API automatically adds default tags or metadata.
- A timestamp or generated field changes on every read.
- The provider handles nested blocks inconsistently.

Inspect the specific diff, current state, and response/API behavior. `ignore_changes` may fit attributes actively managed by another system, yet should not be used to mask perpetual diffs caused by bugs or hide drift on security attributes.

~~~hcl
resource "aws_autoscaling_group" "application" {
  name                = var.asg_name
  min_size            = 1
  max_size            = 4
  vpc_zone_identifier = var.private_subnet_ids

  launch_template {
    id      = var.launch_template_id
    version = "$Latest"
  }

  # Example: only ignore desired_capacity when an external autoscaler
  # is confirmed as the owner of this runtime value.
  desired_capacity = var.initial_capacity

  lifecycle {
    ignore_changes = [desired_capacity]
  }
}
~~~

Only apply `ignore_changes` when field ownership is clear and separate observability/control mechanisms exist. Do not ignore an entire resource or multiple fields just to get a clean plan.

## Updates, replacement, and provider limitations

`terraform plan` may propose replacement because the provider schema marks an attribute as immutable or `ForceNew`. This can reflect an API limitation, a provider design choice, or a provider version that does not yet support in-place updates.

Before accepting replacement:

- Read the action in the plan and identify which field triggers replacement.
- Check provider documentation and API version.
- Verify whether the service supports in-place updates.
- Assess downtime, IP/DNS changes, data loss, and dependencies.
- Check whether lifecycle rules such as `create_before_destroy` are viable.
- Determine whether a newer provider version changes this behavior.

Do not remove `ForceNew` by manually editing state. If the API supports updates while the provider does not, consider upgrading the provider, using controlled API/native tools, or filing an issue with maintainers. Do not let two tools write to the same resource without a clear ownership boundary.

## Import and read behavior

Import may succeed while the subsequent refresh still fails if the provider cannot read the full resource, lacks permissions, or the import ID format is wrong. Import only binds the resource address into state; it does not automatically guarantee the provider can manage every attribute.

Diagnostic workflow:

1. Confirm the resource exists in the right account/region.
2. Check the import ID against provider documentation.
3. Confirm the identity has read/describe permissions.
4. Run refresh/plan in a controlled environment and read the underlying error.
5. Compare attributes returned by the API with HCL and the provider schema.
6. Do not apply changes until proposed replacement or delete actions are understood.

Some APIs return only partial attributes if the caller lacks permissions or the resource is in a special state. The provider may treat missing fields as null/default and generate a diff. Check audit logs and permissions before editing configuration to match incomplete data.

## Partial apply failures and state

`terraform apply` is not an ACID transaction spanning all APIs. Some resources may succeed before another fails. A provider may time out after the service created a resource but before the response is recorded in state.

Example:

1. Terraform sends a create request.
2. The cloud API creates the resource successfully.
3. The provider waits on read-after-write and times out.
4. Terraform reports an error and state may not record complete information.
5. The resource still exists in the cloud.

If apply is re-run immediately, Terraform may try creating the resource again or report that the name/ID already exists.

### Safe recovery workflow

- Preserve the error message, request ID, and apply logs.
- Check remote inventory via cloud console/API with the right identity.
- Inspect state and relevant resource addresses.
- Determine whether the last operation succeeded on the service side.
- If the resource exists yet state lacks it, choose the right import/reconciliation procedure.
- If the resource does not exist, identify the root cause before retrying.
- Back up state per backend procedures before state repair operations.
- Re-run plan only after reconciling remote objects and state.

Do not use `terraform state rm` to make a provider error disappear if the resource still exists. Do not delete resources manually before assessing dependencies and data. State repair operations must be reviewed like critical operational changes.

## Plugin crashes and provider communication errors

Providers run as separate plugins and communicate with Terraform Core over a protocol. Errors can result from:

- Provider process panic or crash.
- Protocol incompatibility between Terraform Core and provider.
- Binary mismatch for OS/architecture.
- Corrupt provider cache or mirror.
- Memory errors or bugs handling large responses.
- Network/proxy closing connections on long requests.

Signs may include `Plugin did not respond`, `Plugin crashed`, RPC errors, or abnormal process exits. Record the Terraform CLI version, provider source/version, OS/architecture, and relevant log excerpts. Do not wipe caches or switch versions en masse before saving evidence.

If the error only occurs on one provider version:

1. Confirm the actual version from the lock file.
2. Search issues/changelogs for that exact version.
3. Build a minimal reproducer containing no secrets or production data.
4. Test a known stable version in a test environment.
5. Pin the version temporarily if a workaround is needed and record a review deadline.

Do not use self-built provider binaries or unverified mirrors in production pipelines.

## Safe provider observability and logging

Terraform can write detailed logs when needed for diagnosis. Common environment variables:

~~~bash
TF_LOG=DEBUG
TF_LOG_PROVIDER=TRACE
TF_LOG_PATH=./terraform-provider-debug.log
~~~

Higher log verbosity increases the likelihood of capturing request metadata, endpoints, identifiers, or sensitive data. Providers may unexpectedly log payloads or responses. Therefore:

- Enable logging only for a targeted run.
- Store logs in a restricted-access directory.
- Do not commit logs to repositories or public artifacts.
- Redact tokens, secrets, private keys, account metadata, and customer data before sharing.
- Turn off debug logging once sufficient evidence is gathered.
- Apply short retention for sensitive logs.

### Collecting minimum evidence

| Evidence | Purpose |
|---|---|
| Terraform CLI version | Determine core behavior and protocol compatibility |
| Provider source/version | Look up schemas, changelogs, and related issues |
| `.terraform.lock.hcl` entry | Confirm selected binary/version/checksum |
| Resource address | Identify the failing resource or data source |
| Error code/message | Classify API validation, permission, quota, or timeout |
| Request/correlation ID | Locate request in cloud audit/support logs |
| Timestamp and region | Cross-reference service health, quotas, and propagation |
| Provider alias/account context | Confirm requests target the right environment |
| Sanitized plan/diff | Understand relevant actions and fields |
| Sanitized debug log | Trace requests/responses and retries |

Do not send raw state or raw plans without inspecting contents. They may contain secrets or sensitive data even when outputs are marked sensitive.

## Systematic diagnostic workflow

~~~mermaid
flowchart TD
    A[Provider operation failed] --> B[Identify stage and resource address]
    B --> C[Check provider version, schema and lock]
    C --> D[Verify alias, identity, account and region]
    D --> E[Classify API error]
    E --> F{Permanent or transient?}
    F -->|Validation, permission, quota| G[Fix request, policy or quota]
    F -->|Throttling, 5xx, consistency| H[Review retry, backoff, timeout and concurrency]
    F -->|Plugin crash or diff bug| I[Build reproducer and inspect provider issue]
    G --> J[Refresh evidence and create new plan]
    H --> J
    I --> J
    J --> K[Review plan and apply under control]
~~~

Follow in order:

1. **Scope:** resource address, create/read/update/delete operation, and error timestamp.
2. **Preserve evidence:** error code, request ID, timestamp, and sanitized plan.
3. **Verify binaries:** Terraform CLI, provider source/version, lock file, and schema.
4. **Verify context:** provider alias, account/project, region, endpoint, and identity.
5. **Classify response:** validation, permission, quota, throttling, consistency, service 5xx, or plugin failure.
6. **Reconcile remote and state:** does the resource exist, what is in state, is there drift or partial apply?
7. **Choose remediation:** fix HCL, policy, identity, network, quota, timeout, concurrency, or provider version.
8. **Re-verify:** new plan, review replacement/delete, then apply.

Avoid changing multiple factors at once. Changing provider version, credentials, timeout, and HCL in one pass makes it hard to tell which change resolved the error.

## Scenario-based diagnostic examples

### Scenario 1: resource creation gets AccessDenied

HCL and plan are valid, yet apply returns `AccessDenied`. Check the actual principal, role trust, actions, and resource scope. Verify permission boundaries, session policies, resource policies, and organization-level policies. If the provider alias points to a different account, policies in the expected account may not apply.

Do not fix by granting `AdministratorAccess` or account-wide wildcards. Find the denied API action from error/audit logs and add only the minimum required permission if the change is approved.

### Scenario 2: created successfully, yet data source reports NotFound

If a data source reads a resource immediately after creation, the read replica API may not be synchronized yet. Check whether the resource exists in inventory, provisioning status, and request ID. If the provider has retries for this error, verify version and timeout. If this is a known consistency issue, consider a separate stage or readiness check; do not add fixed sleeps to every resource.

### Scenario 3: apply hits throttling

If many resources call the same API simultaneously, inspect request rates and concurrent pipelines. Test selectively reducing parallelism to establish whether bursts are responsible. Then manage concurrency, roll out in batches, and check provider retry/backoff. Do not treat reducing parallelism as a permanent fix if rate limits are still exceeded.

### Scenario 4: plan always wants to change the same field

Compare HCL, plan, state, and values returned by the API. Check whether the field is normalized or defaulted differently. Inspect provider release notes/issues. Only use `ignore_changes` if another controller is the intentional owner of that field; if it is a provider bug, keep a reproducer and choose a controlled version/workaround.

### Scenario 5: provider times out yet resource already exists

Do not immediately re-run apply. Check remote inventory and state to determine whether the API create succeeded. If the object exists while state lacks it, perform import/reconciliation with the exact resource address and import ID. If the object does not exist, find the timeout cause before retrying.

### Scenario 6: plugin does not respond

Confirm the provider binary and Terraform CLI version, collect sanitized plugin logs, and reproduce with a minimal resource. Check issues/changelogs for that exact version. If working around with another version, pin the version and inspect the plan before applying to real environments.

## When to use a workaround or file a provider bug?

Workarounds are appropriate when evidence is clear and impact is bounded. Examples:

- Split resources subject to eventual consistency into a later stage.
- Lower parallelism or batch rollouts to avoid API throttling.
- Use a verified API version/provider version supporting the feature.
- Pass stable IDs instead of ambiguous filter-based discovery.
- Use another data source/output when the current provider does not expose a needed field.
- Use controlled native tools for operations not yet supported by the provider, with clearly designed ownership and state reconciliation.

Do not:

- Hide errors with `ignore_errors`, `try`, or `ignore_changes` without justification.
- Add long sleeps to every resource.
- Disable TLS validation or open broad permissions just to "try making it work".
- Manually edit state before verifying remote objects.
- Use `local-exec` to repeat API calls that the provider is supposed to manage.
- Let Terraform and another tool both write to the same resource.

### Contents of a good provider issue report

A reproducible report should include:

- Provider source and version; Terraform CLI version.
- OS/architecture and provider installation method.
- Sanitized resource/data source type and resource address.
- Minimal configuration reproducing the error, replacing secrets with placeholders.
- Steps taken and the exact failing operation.
- Redacted error message, API error code, request ID, and timestamp.
- Expected result and actual result.
- Whether it occurred in previous versions or only the current version.
- Any workarounds attempted and their impact.

Do not attach raw state, plans, kubeconfigs, tokens, or raw logs without scrubbing secrets and internal data.

## Checklist before concluding the provider has a bug

- [ ] HCL is valid and conforms to the locked provider version schema.
- [ ] Provider source/version/checksum verified.
- [ ] Alias, account/project, subscription, and region are correct.
- [ ] Actual identity verified; authentication and authorization checked separately.
- [ ] Service APIs, feature flags, and quotas are ready.
- [ ] Network, DNS, proxy, and TLS to the API endpoint work.
- [ ] Error code, request ID, and timestamp collected.
- [ ] Distinguished permanent errors from throttling/5xx/eventual consistency.
- [ ] Timeout/retry/parallelism checked against the specific provider's capabilities.
- [ ] Remote objects and Terraform state reconciled after partial failure.
- [ ] Perpetual diffs compared against API responses and provider normalization.
- [ ] Replacement/`ForceNew` evaluated for downtime and data loss.
- [ ] Debug logs protected and redacted.
- [ ] Minimal reproducer prepared before reporting to provider maintainers.

## Self-check questions

1. Why does `terraform validate` not prove `apply` will succeed?
2. How do a provider schema and a service API contract differ?
3. When should you check provider aliases, account, and region?
4. How do you distinguish `401`, `403`, `404`, `429`, and `5xx` during diagnosis?
5. How does eventual consistency cause read-after-write errors?
6. Why does increasing a timeout not fix quotas or malformed requests?
7. How does `parallelism` help diagnose throttling and what are its limits?
8. How can a perpetual diff arise from normalization or computed fields?
9. Why does an apply timeout not mean the resource was definitely not created?
10. What data must be protected when enabling provider debug logging?

You have completed this lesson when you can investigate a provider error with evidence, distinguish configuration errors from service limits or plugin bugs, inspect state after partial failure, and propose a clearly scoped remediation before re-applying.

When HCL is valid yet the provider fails, identify the phase, resource address, and API response first. Check version/schema, alias/identity, quota, consistency, timeout, and concurrency; then reconcile remote objects with state. Only retry when you understand the error can self-resolve, only use workarounds when ownership is clear, and always protect logs, plans, and state during diagnosis.

## References

- [Terraform: Providers](https://developer.hashicorp.com/terraform/language/providers)
- [Terraform: Dependency lock file](https://developer.hashicorp.com/terraform/language/files/dependency-lock)
- [Terraform: Debugging](https://developer.hashicorp.com/terraform/internals/debugging)
- [Terraform: Resource behavior](https://developer.hashicorp.com/terraform/language/resources)
- [AWS: API request throttling](https://docs.aws.amazon.com/general/latest/gr/api-retries.html)
- [Google Cloud: Retry strategy](https://cloud.google.com/storage/docs/retry-strategy)
