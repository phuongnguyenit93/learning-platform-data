# Testing Idempotency and Detecting Persistent Changes on Subsequent Runs

A well-designed Infrastructure as Code (IaC) configuration should converge toward a desired state. After a successful apply, if configuration, inputs, and environment have not changed, a subsequent run should not propose unexpected resource modifications. This is a practical way to verify idempotency and catch configurations that continuously create, update, or replace resources.

A single successful apply does not prove a configuration is idempotent. Resources may be created cleanly on the first run yet still show updates on the next plan because inputs vary over time, providers normalize data differently from the configuration, an external system overwrites attributes, or scripts have side effects. Without testing repeat runs, such churn can cause repeated deployments, extra costs, service disruptions, or pipelines that never stabilize.

In the DEVOPS_IAC_FUNDAMENTALS module, idempotency testing verifies that IaC code can be reapplied safely, surfaces drift, and ensures CI/CD workflows do not continually propose changes when no new requirements exist.

## 1. What Is Idempotency in IaC?

An operation is idempotent if executing it multiple times under identical conditions yields the same end state as executing it once. In IaC, this means the tool continuously reconciles actual state against desired state and applies changes only when truly needed.

Suppose a configuration declares:

- A network with a defined CIDR range.
- Two subnets with fixed names and zones.
- A server group with declared count and size.
- An access policy permitting only required ports.

After the first apply, these resources exist with the right attributes. If neither configuration, inputs, nor environment change, the next plan should report no changes to apply.

With Terraform, the common sign of stability is a normal plan reporting no changes. This does not mean Terraform performs zero read operations: Terraform still refreshes state and reads data sources to inspect reality. What must be verified is that those reads do not trigger unexpected resource modifications.

### 1.1. Idempotency Does Not Mean Every Command Does Nothing

The first run creates resources. Later runs update resources when code or inputs change legitimately. Idempotency requires only that when the same desired state is applied under the same conditions, subsequent runs do not keep generating unnecessary changes.

Some workflows also trigger intentional side effects such as sending notifications or generating reports. Those should be designed explicitly to avoid unwanted repetition rather than being conflated with Terraform resource lifecycle management.

### 1.2. Three Layers Requiring Stability

| Layer | What Must Stabilize | Signs of Instability |
| --- | --- | --- |
| IaC configuration | Desired values and resource generation logic | Values shift over time or ordering is unstable |
| Platform state | Actual resource attributes | External systems overwrite fields or services normalize defaults |
| Execution workflow | Dependencies, scripts, providers, and inputs | Different runs use differing versions, credentials, or data |

Repeat runs can produce diffs at any layer. When investigating, determine whether the diff originates from configuration, state, provider, API, or an external actor.

## 2. Testing Idempotency with a Second Run

A basic test applies once and then runs a follow-up plan check:

1. Initialize a clean test environment with pinned tool versions and locked dependencies.
2. Run plan and apply for the first pass to create infrastructure.
3. Wait for resources to finish initializing and reach readiness.
4. Run a second plan with identical code and inputs.
5. Verify the plan proposes no resource changes.
6. Repeat the check in an independent run to rule out runner cache or local state artifacts.

If the second plan still shows changes, the test must fail and save the plan for investigation. Never auto-apply recurring diffs simply to turn a pipeline green.

### 2.1. Terraform Example

~~~bash
terraform init -lockfile=readonly
terraform fmt -check -recursive
terraform validate

# First run
terraform plan -out=first.tfplan
terraform apply first.tfplan

# Wait for resources to become ready and complete bootstrap steps

# Check subsequent run
terraform plan -detailed-exitcode -out=second.tfplan
~~~

The `-detailed-exitcode` option lets CI distinguish three outcomes:

| Exit Code | Meaning | Interpretation in Idempotency Testing |
| --- | --- | --- |
| 0 | Plan succeeded with no changes | Passed no-diff condition |
| 1 | Error creating plan | Invalid test or error requiring investigation |
| 2 | Plan succeeded with proposed changes | Failed; diff must be analyzed |

In CI, exit code 2 signals that the subsequent run still proposes changes. Save the plan and logs securely for analysis. On PowerShell, native command exit codes can be read via `$LASTEXITCODE`; inspect that variable explicitly rather than relying solely on PowerShell pipeline status.

### 2.2. Compare Only Under Identical Conditions

Test results are meaningful only when the second run uses identical:

- Commit or IaC source contents.
- CLI, provider, and module versions.
- Backend, workspace, and state.
- Input variables, environment variables, and configuration data.
- Execution identity and permission scope.
- Target environment or equivalent test environment.

If any factor changes, the plan may differ because conditions changed rather than due to non-idempotent configuration. Pipelines should record run metadata to aid comparison.

## 3. Distinguishing Resource Diffs from Read Operations

Not every line appearing in a plan means a resource will be modified.

Terraform may re-read data sources or refresh resource attributes. Read operations can appear in plans, especially when a resource's input depends on newly read data. Distinguish:

- **Read:** fetching data from a provider or API.
- **No-op:** resource needs no modification.
- **Update:** modifying attributes in-place.
- **Replace:** creating a new resource and destroying the old one.
- **Delete/Create:** removing or creating resources per plan.

Idempotency testing aims for zero unexpected resource mutations. A data source read by itself is not an idempotency failure. However, if the returned value changes continually and triggers updates or replacements, investigate that data source.

## 4. Common Causes of Persistent Diffs on Subsequent Runs

### 4.1. Time-Varying Dynamic Values

A common cause is passing the current timestamp or random values into resource attributes. Each evaluation produces a new value, causing Terraform to propose updates or replacements continuously.

Problematic example:

~~~hcl
resource "example_object" "deployment" {
  name      = "deployment-marker"
  timestamp = timestamp()
}
~~~

The `timestamp` function returns the current time. Used directly inside a managed attribute, its value changes on every plan, producing perpetual diffs.

Similarly, `uuid` generates a new value on evaluation. Putting it in a resource attribute without state persistence causes every run to propose changes.

**How to handle:**

- Store timestamps or generated IDs only when truly needed and define their lifecycle.
- Generate the value once at initialization and pass it in as a stable input.
- Use dedicated provider resources to persist random values in state when appropriate.
- When triggering a new version rollout, use an intentional trigger such as a release ID or artifact checksum.

Do not use timestamps to force resources to update on every apply. When the goal is deploying a new release, use a stable release identifier that changes only when the release actually changes.

### 4.2. Unstable Lists or Ordering

Some APIs return lists without guaranteed ordering. If configuration feeds that ordering directly into resource attributes, consecutive reads can create diffs even when the element set is unchanged.

For example, subnet or zone lists fetched from a data source may change order. If ordering is insignificant, normalize data by sorting on a stable key or switching to a map/set structure.

With `for_each`, use meaningful, stable keys such as service names or environment codes. Using list indices as identifiers causes insertions or reordering to shift resource addresses.

Example:

~~~hcl
variable "subnets" {
  type = map(object({
    cidr = string
    zone = string
  }))
}

resource "example_subnet" "private" {
  for_each = var.subnets

  name = each.key
  cidr = each.value.cidr
  zone = each.value.zone
}
~~~

Map keys serve as identifiers. Adding a new subnet preserves the resource addresses of existing subnets as long as their keys remain unchanged.

### 4.3. Provider/API Defaults and Normalization

A provider may send an attribute to an API, and the API stores a normalized or default value. If the configuration continues expressing a different representation from what is read back, later plans keep proposing adjustments.

Common scenarios:

- API converts empty strings to null or vice versa.
- API normalizes uppercase/lowercase casing.
- Provider returns lists in a different order than configured.
- Default attributes are populated automatically by the service.
- Provider has a comparison or diff-suppression bug.
- Different provider versions interpret the same attribute differently.

**How to handle:**

1. Identify the exact attribute appearing in the diff.
2. Compare values in plan, state, and API responses to see which side normalizes it.
3. Check provider documentation and release notes.
4. Use the schema-aligned representation, such as null, explicit defaults, or recommended structures.
5. Test pinned and patched provider versions in an isolated environment.
6. Use `ignore_changes` only if another system truly owns the attribute and ownership boundaries are documented.

Never use `ignore_changes` to hide an unexplained diff—doing so risks masking real drift.

### 4.4. External Actors Continually Overwriting Values

A resource may be managed concurrently by Terraform and another system such as an autoscaler, Kubernetes controller, configuration management tool, or human operator.

For example, Terraform declares `replica_count` as 3 while an autoscaler scales replicas to 5 under load. The next Terraform plan may propose resetting replicas to 3, fighting the autoscaler.

This is an attribute ownership conflict. Teams must decide which system is authoritative for that attribute:

- If Terraform owns it, restrict external edits and reconcile drift back to code.
- If another controller owns it, reflect that management boundary in IaC.
- If both must interact, establish clear interfaces and coordination rules.

In Terraform, `ignore_changes` can suit attributes managed by external controllers. Document the rationale, attribute scope, and owner so critical drift is not silently ignored.

### 4.5. Scripts or Provisioners with Side Effects

A script executed during deployment may write files, create users, send requests, or alter external systems. If invoked repeatedly or tied to unstable triggers, side effects repeat.

For instance, a script that appends a config line to a file without checking whether it already exists adds a duplicate on every run. Or a script creating an account without checking existence fails with a duplicate-name error.

**How to handle:**

- Design scripts to check first and modify only when necessary.
- Use upsert operations or APIs supporting idempotency keys where available.
- Avoid provisioners for ongoing configuration when dedicated configuration tools fit better.
- Record execution outcomes and re-run only when inputs or triggers change intentionally.
- Decouple side effects from resource lifecycles if they have independent lifecycles.

### 4.6. Unconverged Resources or API Latency

Some services require time to finish initialization or synchronize state across APIs. Running a plan immediately after apply can read an intermediate state and propose changes.

For example, a newly created service may report `provisioning`, lack its final endpoint, or not yet reflect settings across regions.

Do not work around this with arbitrary fixed sleeps. Use waiters, readiness checks, or status polling with bounded timeouts and retries. Run the second-pass plan only after resources meet defined readiness criteria.

### 4.7. Dependencies or Inputs Changing Between Runs

If modules, providers, images, packages, or data source lookups change over time, subsequent plans may be valid yet differ from earlier ones.

For example, a module pulled from a Git branch can change even when caller code stays fixed. Container images tagged `latest` can resolve to new digests. A data source querying the latest release can return a new value after a vendor publishes an update.

For meaningful idempotency testing:

- Pin module and provider versions.
- Use immutable tags or digests for images.
- Record run input data.
- Avoid continually shifting data sources without explicit justification.
- Separate dependency upgrade tests from repeat-run tests of a fixed configuration.

## 5. Reading Repeated Diffs to Find Root Causes

When a second plan still contains changes, look beyond resource summary counts. Inspect each attribute and trace where its value originates.

Useful investigation table:

| Observation in Plan | Possible Cause | How to Check |
| --- | --- | --- |
| A timestamp attribute changes on every run | `timestamp` or dynamic data | Search code for time functions and compare values across two plans |
| Resource replaced despite unchanged inputs | ForceNew attribute or ID/address change | Read replacement reason and provider schema |
| List order flips | API returns unstable order | Compare element sets and normalize ordering |
| Null/empty values keep toggling | API/provider normalization | Compare config, state, API responses, and provider versions |
| An attribute reverts after every apply | External controller or manual edit | Check audit logs and other management tools |
| Data source re-read while resources unchanged | Normal read operation | Confirm no update/replace/delete exists |
| Plan changes after dependency bump | Provider/module/API changed | Compare lock files and release notes |
| Resource changes after script runs | Script has side effects or is non-idempotent | Run script standalone in test environment and inspect output |

### 5.1. Comparing Plan and State

Plan shows what Terraform intends to do; state shows what Terraform last recorded; APIs show what actually exists on the platform. Cross-referencing all three clarifies whether:

- Desired config differs from real state.
- State has not captured out-of-band changes.
- Provider reads or normalizes attributes differently than expected.
- An external actor modifies the resource after every apply.

Plans and state can hold secrets. When exporting JSON or saving plans for analysis, restrict access and never post raw data to public logs.

### 5.2. Using refresh-only Appropriately

Standard `terraform plan` performs a refresh during planning unless explicitly disabled. Refresh-only is helpful when inspecting or syncing real-world changes into state without modifying remote resources.

~~~bash
terraform plan -refresh-only
~~~

This command inspects differences read by providers and proposed state updates. It is not a way to fix infrastructure drift.

Applying refresh-only updates state to mirror reality. Afterward, a regular plan may still propose changes if desired configuration differs from reality. Never apply refresh-only merely to make a regular plan temporarily show zero diffs; first decide whether the real-world state is acceptable.

## 6. Designing Idempotency Tests in CI

An idempotency test pipeline should execute in an isolated, reproducible, teardown-capable environment with pinned dependencies.

### 6.1. Testing Steps

1. Check out the commit under test.
2. Install the exact pinned IaC tool version.
3. Initialize dependencies from the lock file.
4. Create dedicated state for the test run.
5. Run format, validate, lint, and policy checks.
6. Generate the first plan and save evidence.
7. Apply to provision resources.
8. Wait for resources to achieve readiness.
9. Run the second plan with identical inputs.
10. Assert the exit code indicates no changes.
11. If diffs exist, save the plan and classify the root cause.
12. Decommission the test environment per cleanup procedures.

Never use production state for destructive or resource-provisioning tests. Test environments require dedicated quotas, credentials, and cost limits.

### 6.2. Passing Criteria

A test suite can enforce criteria such as:

- First apply completes successfully.
- Resources reach readiness within the allowed window.
- Second plan returns exit code `0` with `-detailed-exitcode`.
- No unexpected resource modifications appear.
- No provider or API errors are masked.
- Cleanup finishes without leaving orphan resources.

For systems where external controllers legitimately manage certain attributes, criteria must specify which attributes are excluded from comparison and why. Do not demand a mechanical no-op if autoscaling or dynamic fields are intentionally owned externally.

### 6.3. Separating Repeat-Run Tests from Upgrade Tests

Idempotency tests hold tool versions, dependencies, code, and inputs constant to confirm subsequent runs produce no diff.

Upgrade tests intentionally alter Terraform, provider, module, or image versions. Diffs may appear because newer dependencies change schemas or behavior. Keep the two tests separate so the source of changes remains clear.

## 7. Testing Modules and IaC Components

Beyond second-run checks, testing spans multiple layers:

| Test Level | Purpose | Examples |
| --- | --- | --- |
| Static checks | Catch config defects before touching infrastructure | fmt, validate, lint, secret scan, policy checks |
| Unit / module tests | Test inputs, outputs, validations, and expression logic | Valid CIDR math, defaults, feature toggles |
| Plan tests | Verify proposed change plans | Expected resources, attributes, no unintended replacements |
| Integration tests | Verify interactions with providers and target services | Provision networks, test routes and connectivity |
| Convergence / idempotency tests | Verify subsequent runs produce no unwanted diffs | First apply, readiness wait, second plan |
| Cleanup tests | Verify resources are destroyed within scope | Destroy, verify inventory and no leftovers |

Terraform provides the `test` command in supported versions. Tests can use `run` blocks and fixtures to check configurations, plans, or test deployments. Know which mode tests run in, as apply-mode tests create real resources requiring cleanup. Idempotency testing should still include an explicit post-apply plan step to verify convergence.

## 8. Do Not Mask Diffs Just to Pass Tests

When plans repeatedly show diffs, a bad fix is ignoring attributes or disabling refresh without understanding the root cause.

Mechanisms requiring caution:

- **`ignore_changes`:** skips diffing specific attributes. Use only when another system owns the attribute and scope is clearly documented.
- **`-refresh=false`:** skips refreshing during a plan/apply. State becomes stale and drift can go undetected.
- **Overly broad `depends_on`:** adds unnecessary dependencies and defers values until apply, making plans harder to evaluate.
- **Unnecessary `replace_triggered_by`:** forces replacement when a value changes even if the resource does not require replacement.
- **Unstable lifecycles or triggers:** causes continuous resource replacement.

The goal is not an empty plan at any cost. The goal is determining whether a diff is legitimate, who owns the attribute, and which system must change.

## 9. Example: Catching Timestamps Causing Perpetual Diffs

Suppose a team uses a timestamp to tag each deployment:

~~~hcl
resource "example_instance" "app" {
  name = "app"

  tags = {
    DeploymentTime = timestamp()
  }
}
~~~

The first apply provisions the instance and records the timestamp. On the second plan, `timestamp()` has changed, so Terraform proposes updating the tag. Applying again writes a new timestamp, and the third plan still shows a diff.

If the goal is tracking releases, generate a release ID or timestamp once in the pipeline and pass it in:

~~~hcl
variable "release_id" {
  type = string
}

variable "deployment_time" {
  type = string
}

resource "example_instance" "app" {
  name = "app"

  tags = {
    ReleaseId      = var.release_id
    DeploymentTime = var.deployment_time
  }
}
~~~

The pipeline keeps both inputs fixed for a given test run. When a new release occurs, `release_id` and `deployment_time` update intentionally. A second run of the same commit receives the exact same inputs and produces no diff merely from the passage of time.

## 10. Example: Autoscaler and Externally Managed Attributes

Suppose Terraform declares an initial replica count of 3. An autoscaler adjusts replicas under load and scales to 5. The next plan may propose resetting replicas to 3, conflicting with the autoscaler.

The team must establish ownership:

**If Terraform manages replicas:** prevent the autoscaler from changing this field, or configure the autoscaler without conflict. Drift is remediated via plans and policies.

**If the autoscaler manages replicas:** Terraform manages foundational attributes like namespace, image, and autoscaling policies, leaving replica count to the autoscaler. `ignore_changes` may be applied to that specific attribute with documented justification.

Once ownership is agreed upon, re-run the second-pass test. No diff should appear from two controllers fighting over the same attribute.

## 11. Monitoring Idempotency After Release

CI tests confirm behavior at test time. Post-deployment, drift can still arise from manual edits, controllers, platform events, or dependency shifts.

Useful operational metrics:

- Percentage of scheduled plans reporting no changes after successful applies.
- Frequency of the same attribute producing recurring diffs.
- Count of unplanned resource replacements.
- Count of failed or retried applies.
- Time from drift detection to convergence.
- Count of orphan resources after cleanup.
- Frequency and source of out-of-band changes.

These indicators reveal unstable configurations before they escalate into outages or sustained cost leaks.

## 12. Idempotency Testing Checklist

- Were source code, dependencies, and inputs held constant between the two runs?
- Did the first apply complete and did resources reach readiness?
- Did the second plan use the exact same backend, workspace, and state?
- Did `-detailed-exitcode` return `0`?
- Are there any diffs caused by `timestamp`, `uuid`, or dynamic values?
- Are lists, maps, and `for_each` keys stable?
- Does the provider/API normalize values differently from configuration?
- Is a controller or operator overwriting attributes?
- Do scripts or provisioners produce repeated side effects?
- Are data source reads distinguished from resource updates/replacements?
- Is `ignore_changes` or `-refresh=false` used without understanding impact?
- Did the test archive plans, logs, and metadata for traceability?
- Was the test environment cleaned up and verified upon completion?

## Conclusion

Testing idempotency by applying a configuration and re-planning immediately detects unwanted recurring diffs. With Terraform, a no-change second plan is a strong signal that resources have converged on the declared configuration.

When subsequent runs still show diffs, trace the cause across dynamic values, data ordering, provider/API normalization, external actors, scripts, unready states, or shifting dependencies. Only after pinpointing the root cause should you update code, adjust attribute ownership, or update dependencies. A sound test holds run conditions steady, archives evidence, distinguishes reads from mutations, and verifies cleanup—enabling teams to catch non-convergent configurations early and keep IaC workflows consistent across repeated runs.
