# Verifying Cleanup Results and Detecting Leftover Test Resources

## Why Verify Cleanup After Every Test Run?

Terraform tests can provision real cloud resources. A test using `command = apply` may create a VPC, subnet, security group, virtual machine, database, or bucket to verify configuration. Once testing finishes, temporary resources must be destroyed properly to prevent ongoing costs, lingering unnecessary access permissions, or interference with subsequent test runs.

Cleanup is part of the test outcome. Operationally, a test is complete only when both conditions succeed: assertions confirm the expected behavior and temporary resources have been handled per policy. A test reporting PASS while leaving behind an expensive database is still a broken workflow.

In the **DEVOPS_INFRASTRUCTURE_MANAGEMENT_INFRASTRUCTURE_AS_CODE_TERRAFORM** module, you need to know which resources Terraform test cleans up automatically, how to detect cleanup failures, and how to find leftover resources after temporary state is gone. Verification must rely on per-run identities, platform inventory, and agreed retention rules.

## How Does Terraform Test Manage Test Resource Lifecycles?

Terraform has a built-in testing framework via `terraform test` and `.tftest.hcl` files. A `run` block can use `command = plan` to inspect a plan or `command = apply` to create real resources and verify results.

Example test creating a network:

```hcl
# tests/network.tftest.hcl
run "create_test_network" {
  command = apply

  variables {
    name     = "orders-test"
    vpc_cidr = "10.91.0.0/16"
  }

  assert {
    condition     = output.vpc_id != ""
    error_message = "Module must publish a VPC ID after creating the test network."
  }
}
```

`command = plan` does not apply changes to infrastructure; `command = apply` applies changes in the test environment. Terraform test creates dedicated state for testing and attempts to destroy resources created by runs when testing finishes. Cleanup also runs when tests fail, though the destroy operation itself can error out—for example, due to revoked permissions, undeleted dependencies, deletion protection on resources, or incomplete asynchronous cloud operations.

Therefore, inspect the final output of `terraform test` and cleanup-related diagnostics. Never deduce that all resources are gone solely because earlier assertions passed. If cleanup reports errors or unclear outcomes, run an independent inventory verification step.

The Terraform CLI provides `-no-cleanup` to retain resources created during testing, typically used when investigating failures:

```bash
terraform test -verbose
terraform test -no-cleanup -verbose
```

The second command intentionally skips cleaning up resources after testing. Use it only when an owner, run identifier, and follow-up cleanup plan are assigned. Never enable `-no-cleanup` by default in regular pipelines.

`terraform test` can only clean up resources within the state and lifecycle managed by the test framework. External side effects outside Terraform, resources created by other tools, or data written to external services may require separate cleanup procedures.

## Distinguishing Test PASS from Cleanup PASS

Test results should be evaluated across two independent dimensions:

| Assertion/test result | Cleanup result | Interpretation |
|---|---|---|
| PASS | PASS | Behavior meets requirements and temporary resources were handled |
| FAIL | PASS | Test caught a bug; cleanup removed managed resources |
| PASS | FAIL | Tested behavior passed, yet resources remain or cleanup errored; must resolve before closing job |
| FAIL | FAIL | Functional failure plus risk of leftover resources; retain logs, resource IDs, and escalate to recovery workflow |

A pipeline may report a passing test run while still executing a separate post-test inventory check. Store assertion results, cleanup status, and remaining-resource query results as distinct pieces of evidence rather than collapsing them into a single "test passed" status.

## Attaching Unique Identifiers to Test Resources

To detect leftover resources, you must be able to identify which resources belong to a specific test run. Generic names like `test-vpc` or `temp-db` are insufficient when multiple pipelines run concurrently.

Pass a stable run identifier from CI or the test operator—such as `ci-8421`—and attach tags to taggable resources:

```hcl
variable "test_run_id" {
  description = "Unique identifier for the test run, supplied by the pipeline."
  type        = string
}

variable "environment" {
  type    = string
  default = "test"
}

resource "aws_vpc" "test" {
  cidr_block = var.vpc_cidr

  tags = {
    Name        = "orders-${var.test_run_id}"
    ManagedBy   = "terraform-test"
    TestRun     = var.test_run_id
    Environment = var.environment
  }
}
```

Child resources such as subnets, security groups, instances, and log groups should carry the same `TestRun` tag where the provider supports tagging. This lets teams query the exact resources of one run without touching other pipelines' resources.

If a service does not support tags, name resources with a run-ID prefix or suffix, or record created IDs/ARNs. Never use `Environment=test` as the sole deletion filter because multiple test suites may share an account.

Avoid generating random IDs independently inside individual resources if those resources must be grouped together for cleanup. Generate the run ID in the pipeline or root caller and pass it down so every resource shares the same value.

## Building an Expected Inventory Before Running Tests

A verifiable cleanup process requires knowing what the test expects to create. Before running, determine:

- List of resource types the test can create.
- IDs/ARNs or resource names after apply.
- Tags and naming conventions used for identification.
- Resources with retention or deletion protection.
- Dependent resources and required deletion order.
- Out-of-state data requiring separate cleanup.

Example inventory for a network and application test:

| Group | Expected resource | Identifying key |
|---|---|---|
| Network | VPC | `TestRun=ci-8421` |
| Network | Subnets, route tables, security groups | Same `TestRun=ci-8421` |
| Compute | EC2 instances | Same `TestRun=ci-8421` |
| Logging | Log groups | Prefix `/terraform-test/ci-8421/` |
| Storage | S3 buckets | Name containing `ci-8421` and matching tags |

The expected inventory serves as the baseline for post-cleanup comparison. If a resource does not support tags or cannot be listed via a general API, capture its ID/ARN from test outputs or logs. Do not wait until cleanup fails to guess which resources belonged to a run.

## Verifying Leftover Resources via Cloud Inventory

After `terraform test` completes, query the platform by the run's tag or name. Example with the AWS Resource Groups Tagging API:

```bash
aws resourcegroupstaggingapi get-resources \
  --tag-filters Key=ManagedBy,Values=terraform-test Key=TestRun,Values=ci-8421 \
  --query 'ResourceTagMappingList[].ResourceARN' \
  --output text
```

If ARNs are returned, compare them against the expected inventory to determine whether they are leftover orphans or resources retained intentionally. The tagging API only discovers supported resource types carrying matching tags; an empty result does not prove zero related resources remain across every service in the account.

Supplement with service-specific APIs. For example, list EC2 instances by run tag:

```bash
aws ec2 describe-instances \
  --filters Name=tag:ManagedBy,Values=terraform-test Name=tag:TestRun,Values=ci-8421 \
  --query 'Reservations[].Instances[].[InstanceId,State.Name]' \
  --output table
```

For critical resources such as databases, buckets, or load balancers, use the corresponding service inventory APIs to check status and retention settings. Scope queries to the exact account, region, and run ID; never run deletion commands broadly across all resources with a shared tag.

Some inventory APIs exhibit eventual consistency or asynchronous state transitions. If a resource still appears right after destroy, inspect the service state and retry within a bounded window. Distinguish resources already in `deleting` state from resources still `active`; do not declare cleanup failed from a single instantaneous query.

## Cross-Checking Terraform State Against Real Resources

Terraform state reveals the addresses managed by a given state:

```bash
terraform workspace show
terraform state list
```

For resources still in state, inspect attributes with `terraform state show`. However, an empty state list does not mean the cloud account contains zero test resources. The test framework may have cleared or deleted temporary state while an orphaned resource remains on the platform; resources created manually or by auxiliary providers may also sit outside that state.

Normal plans and refresh-only plans refresh only resources known to the current state. They do not scan an entire account for unbound remote objects. Therefore, combine:

- **State inspection** to locate bindings still present in state.
- **Cloud inventory** to locate remote objects bearing the test run's tag or name.
- **Test logs/outputs** to cross-reference created IDs/ARNs.
- **Cleanup diagnostics** to learn which resources failed to destroy and why.

If a test used `-no-cleanup`, preserve the state and identifying information needed to run cleanup afterward. If temporary state is no longer available, you cannot use `terraform state list` from a different root configuration to infer created resources. Use inventory and logged IDs to pinpoint objects before choosing how to clean them up.

## Classifying Leftover Resources

Not every resource found after testing is an orphan that should be deleted immediately. Classify before acting:

| Category | Indicator | Action |
|---|---|---|
| Cleanup failure | Destroy log reports error; resource remains active | Identify permission, dependency, retention, or API error and re-run cleanup |
| Deleting | API returns `deleting` or equivalent state | Wait within defined window and re-verify |
| Retained intentionally | Retention policy, snapshot, or artifact kept for investigation | Verify ticket/policy and record owner and expiration date |
| Unmanaged resource | Carries test run tag/name but absent from state | Verify ID/ARN, owner, and creation source before cleanup |
| Belongs to another run | Different `TestRun` tag or owner | Do not delete; route alert to the matching pipeline/owner |
| False positive | Inventory API returned stale data or resource was legitimately reused | Verify current status and history before closing alert |

Clean up only when you have sufficient evidence the resource belongs to the right test run and has no retention requirement. Tags are identification signals, not automatic authorization to delete. A tag can be misapplied or exist on a shared resource.

## Cleaning Up Leftover Resources Safely

Prefer cleaning up using the state and configuration that created the resource. If test state still exists, confirm the backend/workspace, inspect `terraform state list`, review resources slated for deletion, and run destroy on that exact isolated state. Never run `terraform destroy` from a production root module or another state merely because resource names match.

If temporary state is gone, you may need a dedicated cleanup configuration or cloud provider CLI/API. Before deleting, verify exact ID/ARN, account, region, dependencies, and data retention. For unmanaged resources, you can import them into a temporary cleanup state per ownership procedures and destroy; do so only after confirming no other system manages those objects.

Never run a broad delete filtered only by `Environment=test` or `ManagedBy=terraform-test` without filtering by `TestRun` and inspecting individual targets. Concurrent pipelines may be using resources sharing those generic tags.

### Dependency Order During Cleanup

Dependent resources typically need deletion in reverse creation order. For instance, delete instances and load balancers first, then security groups/subnets, and finally the VPC. Terraform's dependency graph handles ordering when destroying resources in the same state; for manual cleanup or multi-state setups, teams must document that ordering in runbooks.

### Resources with Retention or Deletion Protection

Some resources cannot be deleted immediately:

- S3 buckets must be empty; versioned buckets may retain object versions and delete markers.
- Databases may have deletion protection enabled or require a final snapshot.
- Load balancers may have deletion protection enabled.
- Log groups or snapshots may carry retention policies.
- Shared resources may be intentionally kept after tests.

Never disable retention or deletion protection just to turn a pipeline green. Define test policies clearly: which resources may be deleted, which require snapshots, and which artifacts are kept for a fixed period. Record an owner and expiration timestamp for retained resources.

## Designing Cleanup When Writing Tests

Cleanup is easier to verify when built alongside the test rather than bolted on after orphans accumulate.

### Use Isolated Scopes

Run tests in a dedicated test account/project or subscription whenever possible. Use separate backends/states, least-privilege credentials, and bounded quotas. Never run resource-creating/deleting tests against production state.

### Use Consistent Naming and Tagging

Attach `ManagedBy`, `TestRun`, `Environment`, and owner tags to taggable resources. For untaggable resources, record IDs/ARNs or use queryable name prefixes. Never place secrets in tags because tags appear in logs and inventory APIs.

### Set Timeouts and Retention Policies

Define maximum durations for tests and cleanup. Resources retained for debugging must have an assigned owner and expiration deadline. Avoid keeping resources indefinitely just because one test run failed.

### Separate Cleanup from Functional Assertions

Keep test assertion outcomes and cleanup verification separate. If assertions fail yet cleanup succeeds, report a functional failure. If assertions pass yet cleanup fails, report an operational failure and do not mark the pipeline complete.

## Integrating Cleanup Verification into CI/CD

A pipeline can follow this sequence:

```mermaid
flowchart TD
  A[Generate unique test run ID] --> B[Run terraform test]
  B --> C[Collect test and cleanup diagnostics]
  C --> D[Query cloud inventory by TestRun]
  D --> E{Any unexpected resources?}
  E -->|No| F[Record cleanup PASS]
  E -->|Yes| G[Classify owner and retention]
  G --> H[Safe cleanup or escalation]
  H --> I[Verify inventory again]
  I --> J[Record final result]
```

CI steps should:

1. Generate a unique run ID and pass it into Terraform variables.
2. Run `terraform test` with default cleanup; reserve `-no-cleanup` for controlled debug jobs.
3. Collect logs, test results, and resource IDs/ARNs.
4. Query inventory by `TestRun` in the right account and region.
5. Compare against the list of resources permitted to remain.
6. If unexpected resources exist, verify owner and cause before cleaning up.
7. Re-query inventory after cleanup to confirm resources are gone or in approved retention states.
8. Save cleanup results, duration, and retained resources in protected artifacts/logs.

Cleanup jobs need least-privilege permissions to read inventory and delete only the test's resource types. Never grant account-wide delete permissions just to simplify cleanup. If elevated permissions are required for a special resource, isolate that step behind an approval workflow.

## Tracking Costs and Lingering Resources

Leftover resources keep incurring charges long after the test job finishes. A mature workflow tracks:

- Number of resources remaining after each test run.
- Cleanup failure counts by resource type.
- Time from test completion until resources are confirmed deleted.
- Estimated cost or high-cost service groups.
- Number of intentionally retained resources and their expiration dates.
- False positive rate from inventory APIs.

Set alert thresholds when test resources outlive their allowed TTL. In multi-team environments, reports must include owner and `TestRun` so recipients know who is responsible. Never auto-delete resources solely for exceeding TTL without verifying owner, retention, and deletion impact.

## Common Pitfalls

**Assuming `terraform test` always cleans up everything.** The test framework attempts to destroy resources in test state, yet destroy can fail and out-of-state side effects are unmanaged. Read cleanup diagnostics and inspect inventory.

**Using `-no-cleanup` in routine pipelines.** This flag intentionally retains resources. Reserve it for investigations and record run ID, owner, IDs/ARNs, and a cleanup deadline.

**Relying on `terraform state list` to find every leftover resource.** State lists only known bindings; out-of-state resources must be found via platform inventory or IDs from logs.

**Using generic tags to wipe all test resources.** This can delete resources belonging to other pipelines or shared fixtures. Filter by run ID and verify each target.

**Treating `deleting` resources as orphans.** APIs may update slowly. Check service status and retry within a bounded window.

**Ignoring non-empty buckets or deletion protection.** Cleanup must handle object versions, snapshots, retention, and protection per policy rather than disabling safeguards casually.

**Checking cleanup only when tests PASS.** A failing test can still leave partially created resources. Cleanup verification must run after every outcome, including failed assertions or applies.

**Using production state to clean up test resources.** This risks impacting live resources. Always verify state, backend, workspace, account, and region before destructive actions.

## Cleanup Verification Checklist

| Item | Pass criteria |
|---|---|
| Run identity | Each test run has a unique identifier |
| Expected inventory | Resource types, IDs/ARNs, or tag/name rules are known |
| Test result | Assertion result recorded separately from cleanup result |
| Terraform cleanup | Logs confirm destroy ran or document why it did not |
| Inventory check | Queried right account, region, and `TestRun` after test completion |
| State check | State inspected if test state remains; empty state is not sole proof |
| Leftover classification | Distinguished active, deleting, retained, and false-positive resources |
| Safe deletion | Verified owner, ID/ARN, dependencies, and data before deleting |
| Retention | Retained resources have justification, owner, and expiration |
| Recheck | Inventory re-queried after supplemental cleanup |
| CI result | Job completes only when cleanup passes or an exception is approved |
| Audit/cost | Logs, cleanup duration, and leftover counts recorded |

## Conclusion

Cleanup verification checks both test outcomes and post-test resource state. Terraform test attempts to destroy resources created by apply runs, yet cleanup can fail and `-no-cleanup` intentionally keeps resources. Assign a unique ID to every run, build an expected inventory, inspect cleanup diagnostics, cross-check state with cloud inventory, and classify remaining resources before deleting. Clean up using the exact verified state or IDs/ARNs, respect dependencies and retention policies, and re-query to confirm. Integrating cleanup verification into CI/CD lets teams catch leftover test resources, control costs, and avoid accidentally deleting shared or production infrastructure.
