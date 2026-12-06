# Execution Automation

## Declaring Desired State and Executing Deployment Command Sequences

Deploying an application typically involves multiple interdependent operations: verifying artifacts, preparing configurations, checking the environment, updating infrastructure or workloads, waiting for health checks, shifting traffic, and verifying post-release state. If every release requires running disconnected commands from memory, teams easily miss steps, execute out of order, or apply different configurations across environments.

Execution automation solves this problem by describing the target state to achieve, organizing operations into an ordered sequence, and controlling execution with explicit conditions. The system can compare actual state against desired state, plan changes, execute required commands, and verify results.

In the **DEVOPS_DEPLOYMENT_FUNDAMENTALS** module, this approach turns the deployment process into one that is repeatable, testable, observable, and traceable. Every run must know which artifact is being deployed, to which environment, using which configuration, which steps have completed, and whether the final state meets requirements.

### 1. Desired State and Actual State

Deployment automation typically works with two states:

- **Desired state:** describes how the application and environment should look after deployment. It can be declared in manifests, configuration files, templates, infrastructure repositories, or release parameters.
- **Actual state:** what currently exists in the target environment, observed via APIs, control planes, registries, inventories, or inspection tools.

For example, the desired state specifies that the `orders-api` service runs a specific image digest, has three replicas, uses a production secret reference, exposes port 8080, and has a readiness probe. The actual state may currently be running an older image digest with two replicas. The deployment tool compares the two states, determines the necessary changes, and applies them.

Desired state should describe the attributes a team truly wants to manage. Values such as Pod IPs, timestamps, or replica counts adjusted by an autoscaler may be dynamic state and should be excluded from comparison or delegated to the corresponding controller.

| Component | Desired State | Actual State |
|---|---|---|
| Artifact | Target image digest or package version to run | Currently running digest/version |
| Replica count | Replica count or autoscaling policy | Current number of instances |
| Configuration | Config version, keys, and references | Configuration currently used by the workload |
| Secrets | Resource identifier and authorized identity | Secret version loaded by the workload |
| Network | Desired ports, routes, and policies | Actual rules and endpoints |
| Health | Startup/readiness/liveness policies | Probe and instance status |
| Traffic | Allowed traffic weights or backends | Active traffic ratios and endpoints |

The goal is to answer two questions: what state is the system currently in, and what changes are needed to reach the declared state.

### 2. Declarative and Imperative: Two Ways to Control Deployments

There are two common ways to describe work.

**Imperative:** the operator or pipeline specifies every operation to run in order. For example: create a deployment, scale replicas, update the image, wait for rollout, then update load balancer settings. The script author is responsible for defining the order and handling intermediate states.

**Declarative:** the operator describes the desired outcome. The tool reads current state, computes the diff, and performs the changes necessary to converge to the desired state. The configuration author focuses on the outcome, while the controller or engine manages how to reach it.

| Criterion | Imperative | Declarative |
|---|---|---|
| Description | Operations to execute | State to achieve |
| Ordering | Determined by the command sequence author | Determined by engine/controller based on dependencies and rules |
| Current state | Script usually must query and decide manually | Tool compares desired against actual state |
| Repeatability | Commands must be designed to re-run safely | Typically includes convergence and reconciliation mechanisms |
| Best suited for | Sequential tasks, ad-hoc operations, or decision-heavy workflows | Managing stateful infrastructure, workloads, and configurations |
| Risks | Missing steps or assuming wrong prior state | Misdeclaration or unclear attribute ownership can cause controllers to make unintended edits |

The two approaches are not mutually exclusive. A pipeline can use declarative desired state to manage workloads while invoking imperative commands for preflight checks, migrations, smoke tests, or traffic shifting. The key is defining an authoritative source for each resource and avoiding multiple mechanisms editing the same attribute.

### 3. What Should a Deployment Declaration Contain?

Desired state should describe enough information for a deployment to be reproducible and evaluable:

- **Service/application:** service name, component, and target environment.
- **Artifact identity:** image digest, package checksum, or immutable version.
- **Configuration:** configuration version or reference to managed configuration.
- **Runtime:** command/entrypoint, ports, resource requests/limits, and non-sensitive configuration variables.
- **Identity/secrets:** workload identity and secret references, without secret values.
- **Capacity:** replica count, autoscaling policy, or resource limits.
- **Health:** startup, readiness, and liveness checks.
- **Network:** service endpoints, ingress, ports, and related policies.
- **Rollout:** strategy, batch size, traffic weights, wait times, and stop conditions.
- **Dependencies:** migrations, database compatibility, dependent services, and pre-deployment conditions.
- **Verification:** smoke tests, metric guardrails, and success validation criteria.

Conceptual configuration example:

~~~yaml
deployment:
  service: orders-api
  environment: production
  artifact:
    image: registry.example.internal/orders-api
    digest: sha256:0123456789abcdef0123456789abcdef0123456789abcdef0123456789abcdef
  runtime:
    replicas: 3
    port: 8080
    configRef: orders-api-production-v12
    identity: orders-api-prod
    secretRefs:
      - production/orders/database-password
  health:
    startupPath: /health/startup
    readinessPath: /health/ready
    livenessPath: /health/live
  rollout:
    strategy: rolling
    maxUnavailable: 0
    maxSurge: 1
~~~

This is an illustrative schema, not a standard manifest for Kubernetes or any specific provider. In practice, fields must follow the schema of the tool in use. The digest value must be the digest of an artifact that was already built and tested; do not use mutable tags as the sole identifier for production releases.

Never put passwords, tokens, or private keys in desired-state files. Declare identities and secret references so workloads retrieve values through authorized mechanisms. If configurations contain sensitive details, protect the repository, state store, logs, and plan viewing permissions.

### 4. Desired State Must Be Immutable per Release

Each deployment run must be bound to a deterministic set of inputs:

- Release identifier.
- Artifact digest and source revision.
- Desired-state manifest version.
- Config reference/version.
- Associated migration bundle or schema version.
- Target environment and region.
- Approved rollout parameters.

If a pipeline pulls the `latest` tag or reads mutable configuration mid-run, two executions with the same release name may deploy different content. For reproducibility, pin artifacts by digest, pin or version configurations, and record the exact parameters used.

Separating build from deploy also avoids rebuilding the same source for each environment. A tested artifact can be promoted through staging and then production; each environment supplies only its respective configuration and secret references. This reduces the risk of production running code different from what was previously verified.

### 5. Command Sequences and Dependency Relationships

A deployment workflow is a collection of ordered, conditional steps. A basic sequence might include:

1. Validate inputs and environment access permissions.
2. Verify artifact, digest, and signatures if applicable.
3. Acquire a deployment lock to prevent two releases from modifying the environment concurrently.
4. Run preflight checks for configuration, networking, and dependencies.
5. Apply compatible schema changes or prepare data if required.
6. Update configuration and workloads according to desired state.
7. Wait for startup/readiness and inspect new instances.
8. Shift traffic according to the rollout strategy.
9. Run smoke tests and evaluate metrics.
10. Complete the release, record evidence, and release the lock.

Not every step needs to run sequentially. For example, artifact verification and permission checks can be independent; however, migrations must complete before the application relying on the new schema is rolled out. Smoke tests must run after new endpoints are ready and test traffic or routing is established.

Express dependencies explicitly rather than relying on line order in a script. When a step depends on a previous step's output, the pipeline must pass outputs explicitly or verify conditions before proceeding.

### 6. Using a DAG to Describe Workflows

For workflows with independent branches, model them as a directed acyclic graph (DAG). Each node is a task; edges represent dependencies. A node only executes once all required dependencies have succeeded.

Example:

~~~mermaid
flowchart TD
    A["Validate release inputs"] --> B["Verify artifact"]
    A --> C["Check environment access"]
    B --> D["Acquire deployment lock"]
    C --> D
    D --> E["Run preflight"]
    E --> F["Prepare compatible schema"]
    F --> G["Apply desired workload state"]
    G --> H["Wait for readiness"]
    H --> I["Shift traffic"]
    I --> J["Smoke test and observe metrics"]
    J --> K["Record release result"]
    K --> L["Release deployment lock"]
~~~

If a node fails, downstream dependent nodes must not automatically run. The pipeline must clearly record which nodes succeeded, which were skipped, and which failed. Independent branches may continue gathering diagnostics even if another branch fails, but production-mutating steps must never run when mandatory conditions are unmet.

### 7. Preconditions, Postconditions, and Gates

Every deployment command needs preconditions and postconditions.

- **Precondition:** state required before execution, such as verified artifact, correct environment, compatible database, and acquired deployment lock.
- **Postcondition:** state that must be verified after the command finishes, such as desired digest running, readiness achieved, endpoints updated, or migration version recorded.
- **Gate:** a decision point allowing or blocking workflow progression based on conditions and evidence.

For example, a workload update command returning exit code 0 only indicates the tool accepted the operation. It does not prove replicas started, readiness passed, or traffic is reaching the new version. After an apply command, there must be a step that reads back actual state and waits for postconditions.

| Step | Precondition | Postcondition |
|---|---|---|
| Verify artifact | Valid release inputs and registry access | Digest matches, artifact is downloadable and trusted |
| Run migration | Backup/plan and migration lock ready | Schema version meets requirement, migration history consistent |
| Apply workload | Schema/config/identity ready | Workload declares the expected image and configuration |
| Wait readiness | Instances created | Minimum instances Ready within timeout |
| Shift traffic | Readiness passed, stable capacity sufficient | Routing reflects target weights |
| Verify release | Traffic shifted and telemetry active | Smoke tests, guardrails, and business metrics pass |

If postcondition evidence cannot be collected, the status should be `UNKNOWN` or `FAILED` per policy. Do not infer `PASS` simply because a command exited without an error.

### 8. Dry-Run, Plan, and Diff Before Applying

Before modifying the target environment, preview the impact if supported by the tool:

- **Dry-run:** simulates or validates an operation without making real changes.
- **Plan:** calculates expected actions based on desired state and actual state.
- **Diff:** displays attributes to be added, modified, or deleted.
- **Validation:** checks syntax, schema, policies, and input parameters.

A plan must be evaluated for scope and consequences, not merely syntax errors. Pay special attention to:

- Which resources will be deleted or replaced.
- Whether changes cause downtime or reduce capacity.
- Whether secret/config references point to the right environment.
- Whether network or IAM changes widen permissions.
- Whether migrations involve heavy locks or large data rewrites.
- Whether stateful resources or persistent data are affected.
- Whether execution order satisfies dependencies.

A plan is only valid for the inputs and state it read. If actual state changes before apply, refresh or generate a new plan. Do not apply a stale plan after the environment has changed significantly.

### 9. Executing Commands Safely

When a pipeline invokes shells, CLIs, or scripts, strictly control the executable, arguments, working directory, and environment.

Principles:

- Invoke executables and pass arguments as separate lists when supported by the tool; avoid concatenating shell strings from input data.
- Use an explicit working directory rather than relying on the runner's accidental current directory.
- Pass required environment variables explicitly and limit inherited variables.
- Check the exit code of every command; do not ignore failures just because subsequent steps can run.
- Set timeouts for commands that could hang or wait on services.
- Capture stdout/stderr selectively, mask sensitive data, and tie logs to the run ID.
- Use validated paths and resource names; never let arbitrary input become an executed command.
- Avoid enabling debug tracing when commands could print tokens, secrets, or environment variables.

Never pass passwords, access tokens, or private keys directly on the command line where they could appear in process lists, shell history, or logs. Use secret stores, credential helpers, file descriptors, or platform-native identity mechanisms.

If shell scripts must be used, validate inputs, quoting, working directories, and error handling. On supported shells, enable exit-on-error modes and check pipeline exit statuses; however, do not assume a single global flag catches every failure inside command substitutions, background processes, or multi-command pipelines. Verify the behavior of the specific shell in use.

### 10. Exit Codes, Timeouts, and Error Classification

A command typically returns an exit code to report its result. Pipelines should define the meaning of each state:

- **Success:** command completed and postconditions are met.
- **Retryable failure:** transient error that can be retried, such as rate limits, network timeouts, or temporarily unresponsive control planes.
- **Permanent failure:** error requiring input or permission fixes, such as invalid manifests, missing permissions, or nonexistent artifacts.
- **Unknown outcome:** command timed out or connection dropped without knowing whether the operation was applied.
- **Cancelled:** workflow cancelled by request or policy.

A timeout does not equate to a failed operation. An apply command may have updated resources on the server before the client lost connection prior to receiving the response. In such cases, blind retries can repeat side effects or create duplicate resources. Read back actual state or operation status before deciding to re-run.

Retries should have limits, exponential backoff, and jitter where appropriate. Do not repeatedly retry authentication errors, syntax errors, or policy denials. For non-idempotent operations like creating a transaction, emitting a message, or sending a notification, use an idempotency key or state check to prevent duplicate execution.

### 11. Idempotency and Workflow Re-runnability

An idempotent step can be executed multiple times while yielding the same final state, provided inputs remain unchanged. This is a critical property for automation because pipelines may be re-run after failures or runner loss.

Examples:

- Setting replica count to 3 is typically idempotent if the tool manages desired state.
- Creating a resource with a fixed name and checking existence beforehand can be designed to be idempotent.
- Running migrations with version history prevents re-applying completed migrations.
- Sending an email or creating a new order is usually not idempotent without a deduplication key.

To support safe retries:

- Use stable resource identifiers.
- Store operation IDs or idempotency keys for side-effecting tasks.
- Check actual state before creating new resources.
- Record checkpoints once operations and postconditions are confirmed.
- Separate side-effecting operations from read-only operations.
- Design cleanup/compensation for partially completed operations.

Do not rely solely on “the command can be re-run” without identifying which resources it affects. A re-run script could create extra database users, emit duplicate messages, or delete a newly created resource if logic does not check state.

### 12. Reconciliation: Continuously Converging to Desired State

In a declarative model, a controller can run a reconciliation loop:

1. Read desired state from the authoritative source.
2. Observe actual state.
3. Compute the difference.
4. Apply required changes.
5. Re-observe to confirm convergence.
6. Repeat when desired or actual state changes.

Reconciliation can automatically restore attributes modified out-of-band, such as replica counts or image digests. However, automatically fixing every difference is not always safe. For stateful resources, databases, network policies, or IAM permissions, understand the cause of drift and evaluate impact before letting a controller apply changes.

Every attribute should have one clear owner. If an autoscaler manages replica counts, the manifest should not continuously overwrite that value. If Terraform manages a security group, another script should not modify the same rules without updating the authoritative configuration source.

### 13. Concurrency Control and Environment Locking

Two pipelines running concurrently on the same environment can overwrite each other or create confusing intermediate states. For example, release A is shifting traffic to a new version while release B starts rolling out a different digest.

Deployment locks or concurrency control mechanisms can restrict changes so only one workflow modifies a given service/environment at a time.

A lock should be associated with:

- Service and environment or resource scope.
- Run ID and release identifier.
- Lock owner identity.
- Start time and expiration/lease duration.
- Workflow status and release mechanism.

Locks need leases or revocation mechanisms so they are not held indefinitely if a runner crashes. However, lease timeouts must be sufficiently long or renewed while the workflow remains active. If an old runner could still write after its lease expires, use fencing tokens or generation/version checks to block stale operations.

Concurrency control must also handle new releases arriving while an older release is running. Policies can queue, cancel the old run before changes occur, or reject the new run. Never let two workflows modify desired state concurrently without rules determining which version wins.

### 14. Managing Dependencies Across Steps and Resources

Deployment order must reflect real dependencies. An application may depend on:

- Network routes and DNS before accessing a database.
- Secret manager and workload identity before loading credentials.
- Schema expansion before running code that requires new columns.
- Service accounts and IAM policies before workloads call APIs.
- Config maps or configuration revisions before restarting instances.
- Readiness before load balancers add endpoints.
- Smoke tests before increasing traffic.

A well-designed workflow separates dependencies into verifiable preconditions. If secret reference creation fails, workload deployment must not proceed with missing configuration. If migrations are incomplete, the new application rollout must stop at the corresponding gate.

For independent tasks, pipelines can run in parallel to reduce duration. Avoid parallelizing steps that contend for the same resources, database locks, or routing configurations.

### 15. Cancelling Workflows and Handling Partial State

A deployment can be cancelled by an operator, an overall timeout, or a failed guardrail. Cancelling a pipeline does not automatically reverse operations already sent to the target system.

When receiving a cancel request:

- Stop launching new mutating steps.
- Wait for or terminate child processes according to policy.
- Determine whether running operations can be safely cancelled.
- Read back the actual state of affected resources.
- Determine which steps completed and which are in an unknown state.
- Preserve logs and operation IDs for investigation.
- Run compensation or rollback only after verifying state and safety conditions.

For example, if traffic shifted 20% to the new version and the workflow is cancelled before smoke tests, the system must inspect the current ratio and decide whether to keep 20%, revert to stable, or pause. Never assume traffic automatically returns to 0% simply because the pipeline stopped.

### 16. Rollback and Compensation in Command Sequences

Rollback may restore a prior artifact/configuration; compensation is a new operation to offset impacts that already occurred. Not every operation can be reversed cleanly.

| Operation | Possible Recovery | Limitations |
|---|---|---|
| Image update | Restore prior digest | Only safe if schema and data remain compatible |
| Scale replicas | Reset desired count or autoscaling policy | May affect capacity and in-flight requests |
| Traffic shift | Route back to stable | Already-processed requests and side effects do not vanish |
| Additive schema change | Usually retained during rollback | Should not be dropped immediately if old/new versions still depend on it |
| Data backfill | Continue, fix discrepancies, or run compensating migration | Transformed data may not be reversible |
| Emit message | Emit compensating message or handle idempotently | Consumers may have already executed side effects |
| Create resource | Delete resource if unused by consumers and holds no critical state | Deleting stateful resources by mistake can cause data loss |

Define rollback/compensation plans during workflow design rather than waiting for production failures to figure out how to reverse changes. For each side-effecting step, document the state to inspect, recovery operations, and conditions prohibiting automatic rollback.

### 17. Example Deployment Sequence for orders-api

Suppose a team releases `orders-api` with a new image digest to production. The workflow must verify the artifact, configuration, database compatibility, rollout, and traffic.

**Inputs:** release ID, image digest, config version, production environment, and approved rollout policy.

**Step 1 — Validate:** check required fields, digest format, environment name, and policies. If the release lacks an immutable artifact identity, halt the workflow.

**Step 2 — Verify artifact:** fetch metadata from the registry, verify the digest and signature per policy. Do not rebuild the image during the deploy step.

**Step 3 — Lock:** acquire a lock for `orders-api/production`; if another release is modifying the service, queue or halt per policy.

**Step 4 — Preflight:** check DNS, network, database, secret references, workload identity, and capacity. Mandatory dependencies must pass.

**Step 5 — Prepare data:** confirm the schema has been expanded and is compatible with both old and new versions. If migrations are needed, run a dedicated migration job and verify postconditions.

**Step 6 — Apply desired state:** update image digest, config reference, identity, replica policy, and health probes. The tool creates or updates workloads per the manifest.

**Step 7 — Wait readiness:** wait for enough new replicas to become Ready within the timeout. If readiness is not reached, do not shift traffic and initiate failure handling.

**Step 8 — Shift traffic:** shift a small percentage to the new version, then increase in defined increments. Each step must verify actual routing.

**Step 9 — Verify:** run smoke tests, check error rate, latency, database pools, and order creation success rate. If guardrails fail, pause and route traffic back to stable per runbook.

**Step 10 — Record:** store release digest, config version, gate results, traffic weights, metrics, and final state. Release the deployment lock.

The workflow must not treat step 6 succeeding as release completion. Only when readiness, routing, and post-deployment verification pass should the release status be marked successful.

### 18. Example Declarative Workflow Combined with Command Sequences

A pipeline file can declare order and gates conceptually:

~~~yaml
workflow:
  name: deploy-orders-api
  target:
    service: orders-api
    environment: production
  inputs:
    artifactDigest: required
    configVersion: required
  steps:
    - id: validate
      command: validate-release-inputs
    - id: verify-artifact
      needs: [validate]
      command: verify-artifact-digest
    - id: acquire-lock
      needs: [verify-artifact]
      command: acquire-environment-lock
    - id: preflight
      needs: [acquire-lock]
      command: check-target-environment
    - id: prepare-data
      needs: [preflight]
      command: verify-compatible-schema
    - id: apply
      needs: [prepare-data]
      command: apply-desired-state
    - id: wait-ready
      needs: [apply]
      command: wait-for-readiness
    - id: verify
      needs: [wait-ready]
      command: run-post-deployment-checks
    - id: record
      needs: [verify]
      command: record-release-result
~~~

This is an illustrative structure; real pipeline engines have their own syntax for dependencies, outputs, secrets, retries, timeouts, and cleanup. Never directly execute `command` values from an untrusted file. Workflow configurations must be reviewed, permission-scoped, and only invoke controlled commands.

In real deployments, the lock release step must run even when the workflow fails or is cancelled. Use a finally/finalizer block or auto-expiring lease while recording state if cleanup cannot execute.

### 19. Observing Progress and Storing Evidence

A workflow may run for minutes or hours. Operators need to know which step it is on, which resources it has touched, and which conditions it is waiting for.

Each run should record:

- Run ID, release ID, service, and environment.
- Artifact digest, source revision, and config version.
- Initiating user or service identity.
- Start/end timestamps of each step.
- Command identifier, non-sensitive arguments, and exit code.
- Preconditions/postconditions and gate results.
- Operation ID from the target system.
- Retry counts, timeouts, cancellations, and errors.
- Modified resources and final state.
- Decisions to promote, pause, abort, or rollback.

Logs must carry a correlation ID linking the pipeline run with events from the orchestrator, cloud APIs, load balancers, and the application. Never log secrets, tokens, or sensitive payloads. If command output might contain credentials, mask or strip them before storing.

Beyond logs, track metrics for deployment duration, readiness wait time, step failure rate, retry count, lock duration, and release rollback rate. These metrics help spot slowing workflows or steps that frequently fail.

### 20. Security and Access Control for Execution Automation

Deployment pipelines can alter workloads, networking, databases, and traffic, making them high-privilege principals. Permissions must be restricted by service, environment, and operation.

- Use dedicated service identities per pipeline or workload.
- Separate permissions for building, publishing artifacts, running migrations, and deploying when trust boundaries differ.
- Grant permissions only on necessary resource scopes.
- Use short-lived credentials or federation wherever possible.
- Require approvals or protected environments for production per policy.
- Protect pipeline definitions and repositories from unauthorized edits.
- Verify artifact origin and digest before deploying.
- Record audit logs for desired state, routing, IAM, and database changes.
- Prevent pull requests from untrusted sources from accessing production secrets.
- Treat runners as privileged execution environments: restrict networking, workspaces, and credential lifetimes.

A workflow is only secure when its declaration files, invoked commands, runners, and execution identities are all protected. If an attacker modifies a pipeline to run arbitrary commands, the pipeline's permissions can become a path into production.

### 21. Common Pitfalls

**Running a command and treating exit code 0 as deployment success.** The command may only confirm that the request was accepted. Always read back actual state and verify postconditions.

**Using tags instead of artifact digests.** Tags can be reassigned to different images. Bind releases to immutable digests for reproducibility and traceability.

**Concatenating input data into shell strings.** This causes quoting bugs or command injection. Pass structured arguments and validate inputs.

**Failing to inspect state after a timeout.** The command may have been applied on the server even if the client missed the response. Read operation status/actual state before retrying.

**Retrying every error.** Policy or configuration errors will not resolve on retry; non-idempotent actions may create duplicate side effects. Classify errors and set retry limits.

**Not locking the environment.** Two releases can overwrite each other. Use concurrency policies, locks, or fencing tokens.

**Multiple tools owning the same attribute.** Controllers and scripts can continuously overwrite each other. Designate one authoritative source per attribute.

**Failing to handle cancelled workflows.** The pipeline stops, but traffic, migrations, or resources may remain in intermediate states. Read back actual state and run appropriate compensation.

**Putting secrets in manifests or logs.** Secrets get persisted in Git, artifacts, pipeline history, or logs. Store references only and use authorized identities.

**Skipping dry-run and diff.** An apply may delete or replace resources unexpectedly. Review plans and inspect high-impact changes.

**Marking a release successful too early.** Workloads may have updated without becoming Ready or receiving traffic. Complete the release only after gates and post-deployment checks pass.

### 22. Execution Workflow Design Checklist

Before using automation to modify a target environment, teams should confirm:

- [ ] Desired state describes required artifacts, configuration, identity, capacity, health, and rollout.
- [ ] Artifacts are pinned by digest or immutable identifier.
- [ ] Each resource/attribute has one authoritative configuration source.
- [ ] The workflow has a clear dependency graph and execution order.
- [ ] Each step has preconditions, postconditions, timeouts, and error handling.
- [ ] Dry-run/plan/diff and reviews exist for high-risk changes.
- [ ] Commands are invoked with explicit executables, arguments, working directories, and environments.
- [ ] Inputs are validated; untrusted data is never concatenated into shell commands.
- [ ] Secrets are referenced only via secure mechanisms and never appear in logs.
- [ ] Retries have limits, backoff, and error classification.
- [ ] Side-effecting operations have idempotency keys or state checks.
- [ ] Timeouts/unknown outcomes are handled by reading back actual state before retrying.
- [ ] Deployment locks or concurrency policies exist per service/environment.
- [ ] Workflows handle cancellation, partial failures, and cleanup.
- [ ] Rollback/compensation plans are defined for every side-effecting step.
- [ ] Readiness, traffic shifting, and post-deployment verification are separate gates.
- [ ] Logs, metrics, and audits are linked to run ID, release ID, and artifact digest.
- [ ] Releases are marked complete only when postconditions and guardrails pass.

### Conclusion

Effective execution automation combines clear desired state with dependency-ordered command sequences and verification conditions. The declarative model describes target outcomes and converges actual state; imperative steps handle preflight, migrations, testing, or traffic orchestration when needed. Every run should be bound to an immutable artifact, include plan/diff, preconditions, postconditions, timeouts, safe retries, environment locks, and audit evidence. When workflows handle partial states, cancellations, and side effects properly, teams can deploy repeatedly while maintaining control over actual outcomes in the target environment.
