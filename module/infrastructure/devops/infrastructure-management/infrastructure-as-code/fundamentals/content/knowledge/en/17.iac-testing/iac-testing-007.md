# Integration Testing in Isolated Environments

Infrastructure as Code (IaC) integration testing verifies that provisioned infrastructure components work together properly on the target platform. A configuration can pass syntax checks and produce a valid plan yet still fail when resources connect to one another, permissions are insufficient, DNS fails to resolve, or dependent services are not ready.

To test these behaviors without impacting running systems, teams should deploy into an **isolated test environment**. This environment has controlled accounts or projects, state, execution identities, networks, and test data. Once testing finishes, temporary resources must be decommissioned and verified as cleaned up.

## 1. What Does IaC Integration Testing Verify?

Integration testing focuses on coordination across multiple components after a configuration is deployed. Common questions include:

- Do the VPC, subnets, routes, and firewalls establish the right connectivity path?
- Is the server placed in the desired subnet and assigned the right role?
- Can the load balancer reach the workload and receive passing health checks?
- Does DNS resolve to the expected endpoint?
- Can the application read from or write to buckets, databases, or dependent services using the assigned identity?
- Do security policies permit legitimate flows and deny unauthorized ones?
- When a component is modified or destroyed, do related components handle it properly?

Integration testing differs from earlier check layers:

| Check Layer | Purpose | Examples |
|---|---|---|
| Formatting and linting | Catch formatting errors and code conventions | Checking HCL, YAML, or naming rules |
| Validation and schema | Check syntax, types, and configuration structure | Terraform validate |
| Unit tests | Test small logic units or modules with deterministic inputs | Testing variable helper functions or policy conditions |
| Plan and policy tests | Inspect proposed changes and organizational rules | Detecting public resources or missing encryption |
| Integration tests | Verify resources and connections work on the platform | Deploying VPC, server, role, then testing service access |
| End-to-end tests | Verify a complete user-flow journey | Client hits endpoint, authenticates, and reads data |

A successful apply only indicates that the tool completed the operations reported by the provider. It does not prove that the full network path, access permissions, or application services function properly.

## 2. Why Is an Isolated Environment Needed?

Integration testing typically creates, modifies, and destroys real resources. If shared with production or a live system's state, a test bug can disrupt services, delete data, or alter permissions unexpectedly.

An isolated environment helps:

- Limit the blast radius of create, replace, and destroy operations.
- Grant scoped permissions to the test pipeline without using production credentials.
- Create synthetic test data that can be deleted and recreated.
- Run tests repeatedly without overwriting another environment's state.
- Mirror production-like configurations within controlled cost and security boundaries.
- Decommission resources after each run without affecting shared workloads.

The level of isolation should match the test's impact. A test checking a small module might use a dedicated project or namespace. Tests involving IAM, networking, administrative privileges, databases, or organizational policies should use a dedicated account/subscription/project with clear permission boundaries.

## 3. Designing Test Environment Boundaries

A safe integration environment isolates multiple layers simultaneously:

| Layer | Isolation Mechanism | Purpose |
|---|---|---|
| Cloud account or project | Use a dedicated test account, subscription, or project when appropriate | Prevent accidental operations on production resources |
| State and backend | Use a separate state key or backend per environment/run | Avoid overwriting resource mappings of other environments |
| Execution identity | Use a dedicated role/service account with least privilege | Constrain resources and actions the pipeline can execute |
| Network | Use dedicated test VPC/VNet, subnets, firewalls, and DNS | Prevent test traffic from entering real systems |
| Resource naming | Prefix or suffix with a per-run identifier | Avoid naming collisions during parallel runs |
| Data | Use synthetic data or sanitized copies stripped of sensitive details | Prevent production data exposure |
| Secrets | Use a separate secret scope and test-only values | Avoid reusing production credentials |
| Result storage | Separate logs, plan artifacts, and test reports | Support traceability and scoped cleanup |

For example, each pipeline run can provision an environment identified by `test-4821`. This ID appears in resource names, state keys, tags, and logs. When running concurrently, `test-4821` and `test-4822` share neither state nor resource names.

Do not rely on Terraform workspace names as your sole security boundary. Workspaces separate logical state within one configuration/backend, but they do not create separate accounts, projects, credentials, or access boundaries. For high-impact tests, platform-level account and permission boundaries are required.

## 4. Isolating State and Execution Identities

State maps configuration addresses to real resources and may contain sensitive attributes. Test environments need separate state so test operations cannot corrupt development or production state.

Key principles:

- Each ephemeral environment or run gets its own backend key.
- Enable state locking when supported by the backend to avoid concurrent writes to one state.
- Restrict state read/write permissions to the exact pipeline identity.
- Never copy production state to test without proper protection and sensitive-data scrubbing.
- Delete state systematically after resources are decommissioned and required results are archived.

The test execution identity should hold permissions only on the test account/project and required services. When testing an access-denial policy, separate the identity testing that permission from the identity authorized to provision infrastructure, so results are not skewed by overly broad administrative privileges.

Test secrets must be provisioned separately. Never embed access keys, passwords, or tokens in variable files, source code, plan artifacts, or logs. When testing secret manager integrations, create synthetic or short-lived secrets inside the test scope.

## 5. Typical Integration Testing Workflow

An integration testing pipeline can execute in the following sequence:

~~~mermaid
flowchart TD
    A["Receive commit and test inputs"] --> B["Provision identity and isolation scope"]
    B --> C["Initialize dedicated backend/state"]
    C --> D["Format, validate, and policy checks"]
    D --> E["Generate and inspect plan"]
    E --> F["Apply to test environment"]
    F --> G["Verify resources via API"]
    G --> H["Test connectivity and service behavior"]
    H --> I{"All assertions pass?"}
    I -->|"Yes"| J["Archive reports and artifacts"]
    I -->|"No"| K["Archive failures and evidence"]
    J --> L["Destroy and verify cleanup"]
    K --> L
    L --> M["Revoke state, credentials, and test environment"]
~~~

### Step 1: Prepare Inputs

Identify the commit, Terraform/provider/module versions, environment variables, and test data. Pin dependencies so results are reproducible. Generate a unique run ID and attach it to resource names, tags, and the state key.

### Step 2: Pre-Deployment Checks

Run formatting, validation, unit tests, and policy checks. Syntax, type, or policy violations should be caught before provisioning billable resources.

### Step 3: Generate Plan

Generate a plan against the dedicated test backend, workspace, and identity. Verify the plan targets the right account/project, region, and resource scope. If the test expects to create a VPC and server yet the plan includes deleting out-of-scope resources, halt before apply.

### Step 4: Deploy

Apply the configuration to the test environment. Save apply results, resource IDs, outputs, and version metadata for subsequent verification steps.

### Step 5: Run Integration Checks

Verify both resource states and cross-component behavior. For instance, confirm the server sits in the right subnet, the role carries the right policies, DNS resolves, the load balancer reports healthy targets, and the application accesses dependent services.

### Step 6: Decommission and Verify

Destroy test resources within the provisioned scope, then re-query APIs or inventories to confirm no unintended resources remain. Delete state only after resources tracked by that state have been handled.

## 6. Checking Configuration and State via API

After apply, verify resources through platform APIs or data sources rather than relying solely on tool-reported outputs.

For example, for a network environment:

- Does the VPC have the expected CIDR block and available status?
- Are subnets inside the right VPC and Availability Zones?
- Do route tables contain the required routes?
- Do security groups have the expected ingress/egress rules?
- Is the server attached to the expected subnet and security group?

For storage:

- Is bucket encryption enabled and public access blocked?
- Does the workload identity have the right read/write permissions?
- Are retention or lifecycle policies applied?
- Can a test object be written and read back?

For DNS and load balancing:

- Do records point to the expected target?
- Does the domain name resolve from the test network?
- Are targets marked healthy?
- Do TLS connections present the right certificate and hostname?

APIs may update asynchronously. When a resource has just been provisioned, tests should wait for readiness with a bounded timeout and interval polling, rather than polling tightly or immediately treating initial pending states as errors.

## 7. Testing Real Connectivity and Behavior

Integration tests must verify paths between components from the workload's perspective. A security group can exist with syntactically valid rules yet the application still fails to connect due to route tables, DNS, network ACLs, or firewalls at another layer.

Example for a web application:

1. From a test host inside the appropriate subnet, resolve the application domain name.
2. Connect to the load balancer over HTTPS.
3. Verify the TLS certificate, hostname, and health endpoint response.
4. Confirm the load balancer forwards requests to healthy targets.
5. Verify the application reads required configuration or secrets.
6. Write a test record to test storage or database and read it back.
7. Attempt an unauthorized action to confirm policies deny it properly.

Negative tests are just as important as positive tests. For example, verify the application identity can write logs to a bucket but cannot read administrative secrets or delete the bucket. This confirms permissions are scoped accurately.

Never use real customer data for testing. Generate deletable synthetic data, cap its size, and avoid logging personal or sensitive details.

## 8. Example Test Configuration with Terraform

Suppose a root module provisions a private network and exports the VPC ID. You can add a test file to verify outputs after apply:

~~~hcl
run "network_is_created" {
  command = apply

  variables {
    vpc_cidr = "10.90.0.0/16"
  }

  assert {
    condition     = output.vpc_id != ""
    error_message = "VPC ID must be available after apply."
  }
}
~~~

This test file uses Terraform test syntax and must sit within the test scope supported by your project's Terraform version. The assertion above verifies the output was created; for full integration testing, add assertions on real attributes, data sources, or external checks such as APIs, DNS, and application connectivity.

A pipeline can deploy the root module using a per-run state key:

~~~bash
terraform init -backend-config="key=integration-tests/test-4821/terraform.tfstate"
terraform validate
terraform plan -out=test.tfplan
terraform apply test.tfplan
terraform output -json
~~~

After checks finish, the pipeline tears down the environment during cleanup:

~~~bash
terraform destroy -var-file="integration.tfvars"
~~~

These commands illustrate a root module configured with a backend and a dedicated test account. In real pipelines, pass the run ID via controlled variables, protect plan/state artifacts, and ensure destroy points strictly to the test state. Never run destroy using production credentials or backends.

## 9. Managing Ephemeral Environments

An ephemeral environment is provisioned for a single test run or change branch and decommissioned afterward. This model gives each run an independent scope and prevents tests from interfering with one another.

To manage ephemeral environments:

- Generate a unique identifier for each run.
- Attach tags such as `test-run`, `owner`, `commit`, and expiration timestamp.
- Use dedicated state and non-overlapping backend keys.
- Set quotas and budgets on the test account/project.
- Enforce maximum pipeline timeouts and environment lifetimes.
- Ensure cleanup runs after tests regardless of whether assertions pass or fail.
- Run scheduled janitor tasks to locate expired test-tagged resources.

Cleanup should be idempotent: if a resource has already been deleted, subsequent cleanup runs should not raise fatal errors or delete unrelated resources. When cleanup fails, retain enough state and logs to investigate; do not wipe audit trails before knowing which resources remain.

Not every resource deletes instantaneously. Some services have long deletion times, API rate limits, or require emptying data first. Pipelines need sensible timeouts and mechanisms to track leftover resources.

## 10. Running Tests in Parallel Without Collisions

Multiple pull requests or branches may run integration tests concurrently. If runs share bucket names, DNS records, state keys, or subnets, they can overwrite or destroy each other's resources.

To prevent collisions:

- Embed the unique run ID in resource names and state keys.
- Separate namespaces, accounts/projects, or regions by policy.
- Never allow two pipelines to operate on the same state without locking.
- Avoid sharing DNS zones or IAM roles if tests modify them.
- Scope cleanup permissions strictly to resources carrying the matching run ID.
- Record mappings between commit, pipeline run, state key, and resource tags.

If a resource requires globally unique names or cannot take suffixes, allocate a dedicated test account per worker or coordinate locks on shared resources. Parallel execution is safe only when resource boundaries and ownership are unambiguous.

## 11. Testing Errors and Edge Scenarios

A thorough integration test checks both success and failure scenarios:

| Scenario | What to Verify |
|---|---|
| Dependent resource creation | Foundational components are ready before workloads |
| Insufficient API permissions | Pipeline fails clearly and halts invalid operations |
| DNS propagation delay | Test waits within bounds and distinguishes timeouts from wrong records |
| Firewall blocking traffic | Connection fails as expected per policy |
| Unhealthy service | Pipeline waits or fails at the configured timeout |
| Interrupted apply | Subsequent run reads state and real status before continuing |
| Interrupted cleanup | Can resume decommissioning and identify leftover resources |
| Two concurrent runs | Neither overwrites state nor deletes the other's resources |

Error scenarios should be executed within controlled test boundaries. Never induce outages, revoke permissions, or delete resources in shared systems just to simulate failures.

## 12. Protecting Data, Secrets, and Test Evidence

Test environments can still hold sensitive data such as tokens, keys, internal network layouts, or state. Therefore:

- Use test-only secrets with appropriate expiration.
- Restrict access to state, plans, outputs, and logs.
- Never log secrets to public outputs or pipeline artifacts.
- Use synthetic data rather than production data copies.
- Delete or revoke test credentials upon completion.
- Restrict access to test endpoints from approved sources.
- Retain necessary reports, logs, and assertion results without storing secrets.

Test evidence should record the commit, provider versions, inputs, account/project, run ID, plan outcome, assertions, and cleanup status. These details make failures reproducible without retaining the entire environment or sensitive data.

## 13. Completion Criteria for an Integration Test Run

A test run should be marked successful only when:

1. The environment was provisioned in the right test account/project and state.
2. Critical resources exhibit expected attributes and relationships.
3. Required network paths, DNS, TLS, and access permissions have been verified.
4. Prohibited actions have been verified as denied.
5. The workload or service performs the behavior under test.
6. No unexplained errors or out-of-scope resources exist.
7. Cleanup completed and remaining resources were verified.
8. Necessary reports and logs are saved without exposing secrets.

If functional tests pass yet cleanup fails, the pipeline should report a distinct status or mark the run incomplete. Leftover resources continue incurring costs and pose security risks.

## 14. Principles for Organizing Integration Tests

- Use dedicated accounts, projects, or namespaces aligned with test blast radius.
- Isolate state, backends, credentials, networks, and data from live systems.
- Pin tool, provider, and module versions for reproducible results.
- Verify both configuration via APIs and connectivity behavior from the workload's perspective.
- Include positive tests, negative tests, mid-run failures, and cleanup.
- Use ephemeral environments with unique names and state keys per run.
- Bound permissions, quotas, lifetimes, and budgets for test environments.
- Guarantee cleanup executes even on test failure, backed by orphan detection.
- Store evidence tied to commit and run without retaining secrets or unnecessary sensitive data.

Integration testing in isolated environments verifies that IaC-provisioned infrastructure works as a real system. When resources, state, identities, data, and lifecycles are isolated, teams can test real connectivity and behavior, catch defects prior to release, and decommission environments without impacting other systems.
