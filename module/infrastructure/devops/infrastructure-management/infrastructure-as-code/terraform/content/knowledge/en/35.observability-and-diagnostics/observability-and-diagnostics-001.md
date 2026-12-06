# Reading Terraform Diagnostics and Separating Syntax, Type, Provider, and API Errors

Terraform detects errors across multiple phases: reading HCL, installing providers, validating, planning, refreshing, calling APIs, and updating state. Accurate diagnosis requires identifying both the failing phase and the component that originated the error.

Syntax errors are usually detected when the parser reads HCL. Type errors relate to type constraints, expressions, null, unknown, or inputs. Provider errors can stem from source/version, plugin, configuration, or schema. API errors occur when a provider sends a request to a service and receives a response such as AccessDenied, NotFound, quota, conflict, throttling, or timeout.

## 1. Classification by phase

~~~mermaid
flowchart TD
    A["Read HCL"] --> B["Parse"]
    B --> C["Init providers"]
    C --> D["Validate schema and types"]
    D --> E["Plan and refresh"]
    E --> F["Provider API calls"]
    F --> G["Apply and update state"]
~~~

| Phase | Activity | Common diagnostics |
|---|---|---|
| Parse | Read blocks and expressions | Syntax |
| Init | Download modules/providers, initialize backend | Source, version, registry, backend |
| Validate | Check structure, references, schema | Type, reference, unsupported argument |
| Plan/refresh | Evaluate expressions, read data sources/resources | Runtime type, provider, API |
| Apply | Create/update/delete resources | Provider, API, permission, quota |
| State | Read/write state and lock | Backend, lock, state consistency |

The phase indicates when the error appeared; the origin indicates whether the error came from Terraform Core, HCL/type system, provider plugin, backend, or service API. For example, "plan / provider API call / HTTP 403" is more useful than a generic message "Terraform failed".

## 2. Reading diagnostic structure

A diagnostic typically includes severity, summary, detail, and configuration location. For example:

~~~text
Error: Unsupported argument

  on main.tf line 18, in resource "aws_instance" "app":
  18:   instance_class = "t3.small"

An argument named "instance_class" is not expected here.
~~~

Record the following:

- Severity: Error or Warning.
- Summary: short label of the issue.
- Detail: explanation of the cause.
- Source range: file, line, column, or block.
- Context: module path, resource address, and inputs.
- Phase: the command running when the error occurred.

The diagnostic location is usually where Terraform detected the problem, not necessarily where the root cause originated. A local may depend on an incorrect variable from the root module; trace back inputs and module calls when the indicated location does not explain the cause.

## 3. HCL syntax errors

Syntax errors occur when the parser cannot turn HCL into a valid structure. Common signs include missing/extra braces, unclosed quoted strings, malformed expressions, invalid blocks, or unsupported characters.

Example of a missing closing brace:

~~~hcl
resource "aws_instance" "app" {
  ami           = var.ami_id
  instance_type = var.instance_type

  tags = {
    Name = "application"
}
~~~

The parser may report the error at the end of the file because it has not found the closing block brace. When the reported line does not make sense, check the preceding lines and the enclosing block.

Troubleshooting workflow:

1. Check braces and quotes.
2. Check the expression or collection immediately before the error location.
3. Fix the HCL structure.
4. Run `terraform fmt -check -recursive`.
5. Run `terraform validate`.

The formatter does not replace the parser and cannot fix all syntax errors. Incorrect argument names or wrong types are different errors, even though the configuration can still be parsed.

## 4. Data type and expression errors

Type errors occur when a value does not match the type constraint or the type required by an argument/function. Some errors are detected during validate; errors depending on inputs or runtime values may only appear during plan.

Example:

~~~hcl
variable "instance_count" {
  type = number
}
~~~

If a string that cannot be converted to a number is passed, Terraform reports an invalid input. Check the value source: `-var`, `-var-file`, `TF_VAR_*`, default, module input, or expression.

Common errors:

- Map/object missing a required attribute or having a field of the wrong type.
- List/set/tuple with the wrong shape.
- Function receiving an argument of the wrong type or format.
- Accessing a non-existent attribute or invalid index.
- A `null` value used where a concrete value is required.
- An `unknown` value used where Terraform needs to know it upfront.

Example object constraint:

~~~hcl
variable "subnets" {
  type = map(object({
    cidr_block = string
    public     = bool
  }))
}
~~~

Each value must have `cidr_block` of type `string` and `public` of type `bool`. Do not rely on implicit conversion between the string `"true"` and boolean `true`.

### 4.1. null and unknown

`null` represents the absence of a value or omitting an argument depending on context. `Unknown` is a value not known until the resource is created or read. These two states are different.

When encountering an expression error, check the type, actual value, `null`, `unknown`, mathematical limits, and the dependency graph. Use `try`, `coalesce`, or conditional expressions when they accurately reflect the intended logic; do not use them to mask invalid inputs.

### 4.2. References and module boundaries

Diagnostics such as undeclared variable/resource, unsupported attribute, invalid index, or invalid reference usually indicate an incorrect name or namespace.

Resources in a child module do not automatically appear in the root module. If the root module needs an ID, the child module must export an output, and the root module references `module.<name>.<output>`. Check module source, inputs, outputs, and provider mapping.

## 5. Provider errors

A provider is a plugin that connects Terraform to a service. Provider errors can occur when installing the plugin, loading the schema, configuring the provider, or executing a resource operation.

### 5.1. Source, version, and lock file

~~~hcl
terraform {
  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 5.0"
    }
  }
}
~~~

Common issues: wrong source address, unsatisfied version constraint, incompatible lock file/platform, unreachable registry or mirror, failed plugin download, or incompatible version.

~~~bash
terraform init -lockfile=readonly
terraform providers
terraform providers schema -json
~~~

Do not use `terraform init -upgrade` as a first step; this command can update the provider selection and change the error reproduction context. `providers` shows which module requires which provider; schema JSON helps inspect resource types, attributes, and blocks for the installed version.

### 5.2. Schema errors and provider configuration errors

Unsupported argument/attribute, missing required argument, or malformed block are usually schema/config validation errors before calling the API. For example, using `instance_class` in `aws_instance` instead of `instance_type` is a schema mismatch.

Invalid provider configuration can relate to region, endpoint, credential chain, provider alias, or the `providers` map when calling a child module. Verify that aliases are explicitly mapped for the modules that need them.

### 5.3. Plugin crash

An unresponsive plugin, abnormally terminated process, or inconsistent results returned by a provider may relate to a provider bug, version, platform, killed process, abnormal API response, or concurrency. Collect the Terraform/provider version, OS/architecture, resource address, and logs; reproduce with pinned versions and a minimal configuration.

## 6. Service API errors

API errors appear when a provider sends a request to a service and receives a failure response. Example:

~~~text
Error: creating instance: operation error Compute: CreateInstance,
https response error StatusCode: 403,
RequestID: req-example,
api error AccessDenied: not authorized to perform this action
~~~

The HCL may be valid and the schema correct, but the executing principal lacks permissions.

| Symptom | Investigation direction |
|---|---|
| Unauthorized / AccessDenied / 401 / 403 | Identity, role, policy, permission boundary |
| NotFound / 404 | ID, account, region, dependency, eventual consistency |
| InvalidParameter / 400 | API values, service constraint, provider config |
| Conflict / 409 | Resource already exists, concurrent operation, invalid state |
| Throttling / 429 | Rate limit, retry, concurrency |
| Timeout / 5xx | Network, endpoint, service health, request ID |
| QuotaExceeded / LimitExceeded | Quota by account, region, service, and capacity |

HTTP statuses are not consistent across all services; prioritize the error code and details from the provider/API.

### 6.1. Permission denied

1. Record the operation and resource address.
2. Identify the principal, account/project, and region.
3. Check the action/resource scope in the policy.
4. Check for explicit deny, permission boundaries, SCPs, or conditions.
5. Add only the minimum required permissions.
6. Reproduce under the same identity.

Do not grant account-wide administrator privileges just to make a pipeline pass. The identity accessing the backend/state may differ from the identity used by the provider for plan or apply.

### 6.2. Not found, quota, and throttling

NotFound can be caused by a wrong ID, wrong account/region, a resource deleted outside Terraform, an unready dependency, or eventual consistency. Check the ID, principal, endpoint, and timing before adding arbitrary delays.

Quotas usually depend on account, region, zone, or service type. Check current quota, usage, and headroom. For throttling, inspect concurrent requests, retry behavior, request IDs, and other jobs modifying the same account. Reduce concurrency or adjust retries according to provider documentation; do not repeatedly run apply when conditions have not changed.

## 7. Distinguishing errors by Terraform command

| Command | Scope | Limitations |
|---|---|---|
| `terraform fmt` | Format HCL | Does not validate types, providers, or APIs |
| `terraform init` | Backend, modules, provider installation | Installing a provider does not prove API credentials are valid |
| `terraform validate` | Syntax, references, schema | Does not prove the API will accept the resource |
| `terraform plan` | Expressions, refresh, data sources, proposed changes | May not catch errors that only occur during apply |
| `terraform apply` | Execute changes | Can partially succeed before failing |
| `terraform providers schema -json` | Installed provider schema | Does not check API permissions or service health |

If `init` fails, separate backend, modules, provider source/version, registry/network, and lock file. If `validate` fails, focus on HCL/type/reference/schema. `plan` may call APIs during refresh or data source reads. `apply` can create some resources and then fail; do not assume automatic rollback.

After an apply failure, check state and remote resources before retrying. Once the cause is resolved, generate a new plan; do not edit state manually without understanding the actual state.

## 8. Repeatable triage workflow

### Step 1 — Record context

Record the commit SHA, working directory/root module, Terraform CLI version, provider versions/lock file, backend identity/workspace/state key, environment/account/region, failing command/exit code, resource address, file/line, and request ID if available. Do not put secrets, tokens, private keys, or state contents into tickets.

### Step 2 — Read the full diagnostic

Save the summary, detail, source range, and operation. If the output is truncated, retrieve the missing part in a controlled environment.

### Step 3 — Classify

Choose syntax/HCL, type/expression/reference, provider installation/config/schema/plugin, backend/state/lock, API/service, or environment/toolchain. If unsure, mark as unclassified and narrow down by phase.

### Step 4 — Form a testable hypothesis

For example: argument does not exist in the locked schema version; CI uses a different role than local; `subnet_ids` input is empty in production; API rate limit caused by many resources running in parallel. Each hypothesis needs a specific test.

### Step 5 — Run low-risk checks first

Prioritize reading configuration, versions, schema, identity, and plan. Do not start with `apply`, `destroy`, `state rm`, `force-unlock`, or dependency upgrades.

### Step 6 — Change one factor at a time

Keep diffs small. Do not simultaneously upgrade Terraform, upgrade providers, change the backend, and edit HCL because it will make isolating the cause difficult.

### Step 7 — Re-run the right step

Syntax/type: `validate`. Provider installation: `init`. API read: `plan` with the right identity. Apply failure: verify state and cloud before creating a new plan.

### Step 8 — Document the findings

Record the root cause, evidence, changes, versions, environment, and verification method. If not found yet, record what has been ruled out and what information is missing.

## 9. Useful diagnostic commands

~~~bash
terraform version
terraform providers
terraform providers schema -json
terraform fmt -check -recursive
terraform init -backend=false -lockfile=readonly
terraform validate
terraform plan -input=false -out=tfplan
terraform show tfplan
terraform state show 'aws_instance.application'
terraform console
~~~

Choose commands based on the hypothesis. `init` with `-backend=false` is useful when needing to install providers/modules to validate without initializing a remote backend; the runner may still need access to the registry/module sources. `plan` may refresh resources or call data sources, so it needs the right backend, workspace, inputs, and identity. A saved plan is a sensitive artifact.

`terraform console` helps evaluate expressions in an initialized context. Do not enter secrets or expressions that might print sensitive data to the terminal/logs.

## 10. JSON diagnostics and logs

The `terraform validate -json` command can output `format_version`, `valid`, `error_count`, `warning_count`, and `diagnostics`. Each diagnostic typically includes `severity`, `summary`, `detail`, and source range/snippet. Check the output schema of the Terraform version in use before writing a parser.

`terraform show -json tfplan` converts a saved plan into a JSON data structure for analysis by scanners/policy engines; it differs from the UI stream when running `plan` in JSON mode. Both forms can contain sensitive values. Do not print the entire JSON to logs; restrict ACLs and retention.

### 10.1. Enabling controlled logging

~~~bash
TF_LOG=TRACE
TF_LOG_PATH=terraform-trace.log
terraform plan
~~~

`TRACE` has the highest level of detail and should only be enabled for short investigations. Some versions support `TF_LOG_CORE` and `TF_LOG_PROVIDER`; check the documentation of the CLI version in use before relying on them.

Logs may contain URLs, endpoints, resource attributes, account identifiers, request metadata, or sensitive data depending on the provider. Keep the original in a restricted-access location, create a redacted copy before sharing, mask tokens/passwords/private keys/cookies/authorization headers, preserve request IDs and error codes if permitted, and delete debug artifacts according to retention policy.

## 11. Separating provider, backend, and API errors

| Component | Error example | Check direction |
|---|---|---|
| Backend | Cannot read state object | Bucket/container, key, identity, network |
| State lock | Cannot acquire lock | Lock record, running process, backend permission |
| Provider installation | Cannot download plugin | Registry, source, version, mirror |
| Provider schema | Unsupported argument | Resource type and schema version |
| Provider configuration | Missing region/alias/credential | Provider block and identity |
| Resource API | AccessDenied or quota | Principal, policy, request ID, quota |

The backend manages state; the provider manages service resources. Both may use cloud credentials, but permissions and endpoints differ. If `init` fails at the backend, do not edit resource blocks yet. If `init` succeeds but `plan` cannot read cloud resources, investigate provider identity and API.

Do not force-unlock just to bypass a lock error. Verify which process holds the lock and whether state is actively being updated.

## 12. Example triage for API AccessDenied

Suppose `terraform plan` cannot read a subnet and the diagnostic contains operation `DescribeSubnet`, status `403`, request ID, and `AccessDenied`.

1. Classify this as an API read failure, not syntax/type.
2. Record the data source/resource address, operation, request ID, and timestamp.
3. Identify the role, account, and region that CI is actually using.
4. Check the subnet read action, resource scope, explicit deny, and permission boundary.
5. Add only the minimum required permission if the policy confirms a missing permission.
6. Reproduce with the same commit, backend, workspace, inputs, and identity.

Actual operation names and error codes depend on the provider. Do not include tokens or policies containing sensitive information in public reports.

## 13. Reproducing errors without changing context

When comparing local and CI, compare commit SHA, Terraform CLI, provider versions/lock file, module source/revision, root module, variable files, environment variables, backend/state key/workspace, account/region/principal, OS/architecture, and service timing.

Do not use an old plan after state has changed. Do not change provider versions between two attempts if the goal is to identify the original cause.

If a minimal configuration is needed, keep the relevant resource type, inputs, and provider configuration in an authorized test branch/directory. Do not copy production secrets or state; use dummy values and safe resources.

## 14. Operations requiring caution

- `terraform init -upgrade` can update provider/module selection.
- `terraform apply` can modify infrastructure.
- `terraform destroy` deletes resources managed by state.
- `terraform state rm` removes a resource from state without deleting the remote object.
- `terraform import` alters state ownership.
- `terraform force-unlock` releases a lock and can cause concurrent state writes if the lock is still valid.

When the goal is only to read diagnostics, prioritize read-only commands and `validate`. If `apply` is needed for verification, review the plan, identity, backend, and approvals per environment procedures.

## 15. Reporting bugs to the operations team

A useful ticket should include:

| Field | Content |
|---|---|
| Summary | Diagnostic summary |
| Phase | init / validate / plan / apply |
| Category | syntax / type / provider / API / backend |
| Source | File, line, module, or resource address |
| Context | Commit, root module, environment |
| Toolchain | Terraform CLI, provider version |
| API detail | Operation, error code, request ID |
| Identity | Redacted principal/account |
| Evidence | Secret-scrubbed log excerpt |
| Hypothesis | Cause being tested |
| Action | Change or check performed |
| Result | Reproduction result |

Do not include raw state, plan JSON, or trace logs in public tickets. Use restricted-access artifacts if deep investigation is required.

## 16. Terraform diagnostic checklist

- [ ] Recorded the failing command and phase.
- [ ] Read the full summary, detail, and source range.
- [ ] Recorded the commit SHA and working directory.
- [ ] Identified Terraform CLI and provider versions.
- [ ] Distinguished syntax from type/reference.
- [ ] Checked provider source, lock file, and schema if relevant.
- [ ] Identified provider aliases and module mappings.
- [ ] Separated backend credentials from provider credentials.
- [ ] Identified account/project, region, and principal.
- [ ] Recorded operation, error code, and request ID if it is an API error.
- [ ] Checked quota, rate limit, and eventual consistency when applicable.
- [ ] Collected controlled logs and redacted sensitive data.
- [ ] Reproduced with the same commit, inputs, state, and identity.
- [ ] Changed one factor at a time and recorded the result.
- [ ] Generated a new plan after state changes.
- [ ] Verified the root cause before running apply or modifying state.

## 17. Key takeaways

Terraform diagnostics must be read by phase and origin. Syntax errors are HCL parsing issues; type/expression errors relate to values and data structures; provider errors can lie in source, version, plugin, configuration, or schema; API errors occur when a provider calls a service and receives a failure response.

Use `fmt`, `init`, `validate`, `providers`, `providers schema`, `plan`, and state inspection for their intended purposes. `validate` does not prove the API will accept a resource; provider schema errors differ from API errors; backend/state errors differ from provider operation errors. When tracing is needed, enable logs briefly, protect them, and redact sensitive data.

A good triage process records commit, inputs, providers, backend, workspace, environment, identity, and request ID; tests hypotheses with small changes; and creates a new plan if state has changed. Only perform `apply`, `import`, state modification, or `force-unlock` once the impact is determined and appropriate approval is obtained.
