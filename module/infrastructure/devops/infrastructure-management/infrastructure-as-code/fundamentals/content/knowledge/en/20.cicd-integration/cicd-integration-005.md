# Serializing Runs Within the Same Resource or State Scope

When multiple people or pipelines modify infrastructure, two runs can read the same state and make different decisions. If both apply simultaneously, they can contend over state, overwrite each other's changes, or concurrently mutate a shared resource. Infrastructure as Code (IaC) requires coordination mechanisms so potentially conflicting runs execute one after another.

Serialization means allowing only one run within the same scope to execute at a time; remaining runs must wait, be rejected, or be scheduled according to a queuing policy. A scope can be a state, workspace, environment, service, or group of shared resources. Choosing the right scope prevents conflicts while still allowing independent systems to deploy in parallel.

In the `DEVOPS_IAC_FUNDAMENTALS` module, concurrency orchestration is part of safe CI/CD workflows: each run must know which state and resources it modifies, use appropriate locks, and handle outdated plans after waiting. This article uses Terraform and common CI/CD platforms as examples; exact option names and queuing behaviors must be verified against the platform you use.

## 1. Why is serialization needed?

Suppose two pipelines manage the same production state:

1. Pipeline A reads state and generates a plan to modify a security group.
2. Pipeline B reads state around the same time and generates a plan to modify a different resource.
3. A applies and writes the new state.
4. B proceeds to apply based on stale state or a plan that is no longer valid.

A backend with locking can prevent two concurrent state writes and detect stale saved plans. However, backend locking only protects operations using that specific backend and lock mechanism. It does not coordinate all CI/CD jobs, does not lock manual cloud operations, and does not protect resources managed by a separate state.

Pipeline-level serialization adds workflow-layer orchestration. With it, teams can:

- prevent multiple applies from mutating the same state concurrently;
- preserve deployment ordering across dependent changes;
- stop two pipelines from modifying the same shared resource group simultaneously;
- define which run takes precedence when multiple changes are queued;
- reduce how often plans go stale due to another run updating state first;
- produce a clearer, more traceable deployment history.

## 2. Distinguishing pipeline concurrency and state locking

These two mechanisms differ in scope and active lifetime. Use them as complementary layers rather than treating them as synonyms for the same feature.

| Mechanism | Protection scope | Typical active duration | Main limitation |
|---|---|---|---|
| Pipeline concurrency / resource group | Jobs or workflows sharing a logical key defined by CI/CD | Duration the job or critical section holds the key | Only coordinates runs participating in the same lock group |
| Backend state locking | Specific state in a locking-capable backend | While the IaC command holds the lock | Does not lock cloud resources against changes outside the backend/state |
| Cloud/API resource lock | Specific resource or operation if supported by the target platform | Determined by the target service | Does not replace state locking or overall workflow orchestration |
| Change window / approval gate | Timing and authorization of changes | Per schedule or approval workflow | Does not prevent two jobs from running concurrently without concurrency control |

### Pipeline concurrency

CI/CD platforms typically let you declare a concurrency group or resource group. Jobs sharing the same key run sequentially. For instance, all production applies for the `payments` service share the key `iac-payments-production`.

Pipeline locks must match the scope that can conflict. Using one global lock across all environments forces development to wait on production even when they have independent states and resources. Using a lock that is too narrow allows two pipelines to modify a shared resource without coordination.

### State locking

Terraform automatically requests a lock when the backend supports it and the operation requires locking state. Locking prevents multiple processes from writing state simultaneously. You can configure lock wait timeouts, for example:

```shell
terraform apply -lock-timeout=5m
```

This option instructs Terraform to wait up to the specified duration to acquire the lock. It does not add locking to backends that do not support it, nor does it replace CI/CD concurrency groups.

A plan typically holds the lock while the plan command runs and releases it when finished. If a saved plan sits in an approval queue, the backend lock is not held just because an artifact is waiting. Another run can update state in the meantime; at apply time, Terraform may reject the old saved plan because state has changed.

## 3. Identifying the scope to serialize

Before configuring concurrency, identify which units can be mutated concurrently. Do not choose scope based solely on pipeline names or repository names.

### Serializing by state

If multiple workflows operate on the same backend key or workspace/state, they generally need a shared concurrency key. This is the clearest option when one state is the primary unit of management and deployment.

Example:

```text
state key: payments/production/terraform.tfstate
concurrency key: iac-payments-production
```

Plan/apply workflows touching this state must coordinate under the same convention. Account for scheduled operational workflows, state import/move workflows, and jobs performing special state operations.

### Serializing by environment or service

A service may have multiple states that still modify a shared resource group, such as core networking, DNS zones, or IAM roles. In such cases, the concurrency key may need to reflect the service/environment or shared resource scope rather than individual state keys.

Example:

```text
iac-network-production
iac-payments-production
iac-orders-production
```

If both `payments` and `orders` modify a shared network managed by one team, the two workflows may need shared coordination for network changes. Better yet, separate ownership so a single root configuration manages shared resources; multiple states managing the same physical resource is a risky design.

### Avoid over-broad serialization

Development and production typically have separate states, identities, and resources. With no shared dependencies or resources, they can deploy in parallel. Likewise, two independent services can run concurrently to reduce wait times.

Choose keys by this principle: any runs capable of conflicting must share the same key; independent runs do not need a shared key.

## 4. Designing stable concurrency keys

A concurrency key is a logical identifier used by CI/CD to group runs in the same scope. A good key should be:

- stable across runs;
- inclusive of the environment and state/service scope being protected;
- free of random values or run IDs that isolate each job into its own group;
- consistent across all workflows that can affect the same resources;
- structured to avoid bundling independent scopes under one global lock;
- free of secrets or sensitive information.

An easy-to-manage pattern:

```text
iac-<service>-<environment>-<state-scope>
```

Examples:

```text
iac-network-production-core
iac-payments-staging-app
iac-payments-production-database
```

If the state key already expresses service, environment, and scope clearly, you can derive a normalized representation from the backend/workspace. Avoid having each pipeline assemble keys differently, since even a one-character mismatch allows them to run concurrently by accident.

## 5. Queue behavior: wait, replace, or cancel?

When one run holds the lock, the next run can be queued, rejected, or replace a waiting run. Choose behavior based on the job type.

| Behavior | How it works | Suitable when |
|---|---|---|
| Queue / wait | New run waits until the lock is released | Every change must be processed in order |
| Reject | New run fails or asks user to re-run | Long queues are undesirable or controlled retries are preferred |
| Cancel pending | Older waiting run is replaced by newer run | Only the latest desired state matters and unexecuted queued runs can be dropped |
| Cancel running | Active run is canceled when a new one arrives | Generally risky for apply because mid-run cancellation can leave partial changes |

Do not automatically cancel an in-progress apply just because a new commit arrives. Terraform/providers may have already executed partial operations before termination. Cancellation can leave modified resources, incomplete state, or require refresh/investigation.

### Queue ordering

Not every platform guarantees FIFO ordering. Some systems keep one active job and one pending job; a newer pending job may replace an older pending one. Some platforms offer oldest-first or newest-first selection modes. Therefore, do not assume an earlier submitted job will always apply first.

If change order has business significance, use an ordered queuing mechanism supported by the platform or an explicitly versioned release workflow. For IaC, decide whether an older commit still needs to be deployed after a newer commit has superseded it.

## 6. Concurrency examples in CI/CD

### GitHub Actions

GitHub Actions supports concurrency groups to limit runs/jobs in the same group. Example:

```yaml
name: deploy-production-infrastructure

on:
  workflow_dispatch:

concurrency:
  group: iac-payments-production
  cancel-in-progress: false

jobs:
  plan-and-apply:
    runs-on: ubuntu-latest
    steps:
      - name: Checkout
        uses: actions/checkout@v4

      - name: Terraform Init
        run: terraform init

      - name: Terraform Plan
        run: terraform plan -out=tfplan

      - name: Terraform Apply
        run: terraform apply tfplan
```

This example demonstrates a workflow-level lock so runs in the same group do not deploy concurrently. Note that GitHub Actions concurrency is not an unbounded FIFO queue: typically at most one running run and one pending run exist per group; a new pending run can replace an earlier pending run. `cancel-in-progress: false` avoids actively canceling a running run due to a new run, but does not turn a concurrency group into a queue preserving every run.

In real workflows, add production approvals, artifact verification, and proper OIDC permissions. Do not grant production credentials to every workflow just because it belongs to the same repository.

### GitLab CI/CD

GitLab provides `resource_group` to restrict jobs sharing a logical resource:

```yaml
apply_production:
  stage: deploy
  resource_group: terraform-payments-production
  script:
    - terraform init
    - terraform apply -auto-approve
```

`resource_group` prevents jobs in the same group from executing concurrently. Processing order depends on the resource group's process mode and GitLab configuration; inspect actual modes if oldest/newest order matters. This example illustrates concurrency only, not a complete production pipeline: approvals, protected environments, saved plans, identity, and policies must be configured separately.

### Principles for other platforms

Jenkins lockable resources, Azure DevOps environment/resource locks, or equivalents on other platforms offer their own coordination features. Check:

- whether the lock applies at job, stage, environment, or resource level;
- whether other workflows can reference the same lock;
- whether queuing is FIFO;
- how locks are released if a job is canceled or a runner disconnects;
- whether users can bypass or run manual applies outside the lock.

## 7. Coordinating plan and apply with manual approvals

A common issue is generating a plan first and waiting for review and approval. While waiting, another run may apply to the same state. When that happens, the old saved plan can become stale.

Two common patterns address this.

### Pattern A: Hold concurrency group across plan, review, and apply

The pipeline acquires the lock before planning, generates the plan, waits for approval, and applies once approved. This keeps clear ordering across the whole workflow.

Advantages:

- reduces the chance another pipeline in the same scope applies between plan and apply;
- reviewers see a plan tied to a deployment run holding coordination control;
- change ordering is easier to track if the platform supports appropriate queuing.

Limitations:

- the lock may be held for a long time while waiting for approvers;
- urgent or independent changes sharing the same key must wait;
- jobs may exceed runner max durations or approval timeouts.

Use this pattern only when the platform supports holding concurrency across approvals and wait times are controlled.

### Pattern B: Plan first, serialize apply, and handle stale plans

The pipeline generates the plan and runs review first. When it is time to apply, the job acquires the concurrency lock. If state or context has changed, applying the saved plan may be rejected; the pipeline must generate a new plan, show the diff, and require re-review/re-approval when contents change.

Advantages:

- avoids holding deployment locks throughout review;
- checks and reviews can happen in parallel;
- concurrency lock hold times are shorter.

Limitations:

- saved plans can go stale while waiting in queues;
- requires explicit logic to halt, replan, and request re-approval;
- must never auto-apply a new plan whose contents have not been reviewed.

In both patterns, never ignore stale errors or force an old plan. Choose a strategy based on review duration, change frequency, and CI/CD platform capabilities.

## 8. Serializing multiple states sharing resources

State locking protects only a specific state. If two different states manage the same physical resource or mutate the same shared service, their respective backend locks do not prevent conflicts.

Example:

- `network` state manages a security group;
- `application` state also declares the same security group;
- two pipelines run concurrently and edit rules at the same time.

This signals poor ownership boundaries. Each resource should have a single managing source. Other states should consume outputs or published data from the owner rather than declaring and mutating the same resource.

If multiple states genuinely need coordination for a related change, use a shared concurrency group at the resource scope or a higher-level orchestration workflow. Avoid complex chained locks that risk deadlocks or make pipelines hard to operate.

### Ordering across states

When one deployment depends on another state—for example, network must be ready before application—orchestrate by dependency:

1. deploy foundation state;
2. verify outputs and resource state;
3. deploy application state;
4. verify service post-deployment.

If two states are independent, do not serialize them merely because they live in the same repository. If they share an external service or a tight quota, evaluate concurrency around that shared resource.

## 9. Combining concurrency with Terraform state locking

Pipeline concurrency and backend locking work together to protect a run:

1. CI/CD grants the concurrency slot for the state scope.
2. Terraform starts and requests the backend lock.
3. If another actor holds the state lock, Terraform waits per `-lock-timeout` or fails.
4. Terraform finishes the operation and releases the state lock.
5. The pipeline finishes the critical section and releases the concurrency slot.

The two lock layers can overlap, but they are not identical. Pipeline locks coordinate workflows using a shared key; backend locks protect state across clients properly using that backend.

### Multi-lock acquisition order

If a job needs multiple concurrency/resource locks, define a consistent acquisition order across all workflows. If job A acquires the network lock then waits for the application lock, while job B acquires the application lock then waits for the network lock, both can wait indefinitely.

To avoid deadlocks:

- minimize how many locks a single job holds;
- enforce a consistent lock acquisition order;
- avoid holding locks during long manual steps unless required;
- configure timeouts and emit clear errors when locks cannot be acquired;
- maintain a procedure to clear hung locks only after verifying jobs have stopped.

## 10. Handling canceled jobs, timeouts, or disconnected runners

Jobs can terminate abnormally due to timeouts, lost runners, user cancellation, or provider errors. Distinguish the status of the pipeline, the state lock, and actual cloud resources.

After a job is interrupted:

1. Determine whether the job is still running on a runner or another worker.
2. Check whether the platform released the concurrency/resource lock.
3. Inspect the backend state lock; never force-unlock while a process might still write state.
4. Read logs to see which step Terraform reached and which operations succeeded.
5. Read state and re-run refresh/plan before proceeding.
6. Investigate resources that may have been partially created or updated.
7. Retry only after understanding actual state and confirming no other run is active in the same scope.

Do not assume a failed job means all changes were rolled back. Many cloud APIs execute asynchronously; a resource may finish provisioning even after the runner stops watching.

### Controlled retries

Retries fit transient errors such as rate limits or dropped connections, but require:

- bounding the number of attempts;
- using backoff;
- verifying state and resources before retrying;
- avoiding automatic retries on stale plan, policy deny, or permission denied errors;
- generating a new plan if state or inputs have changed.

## 11. Emergency changes and out-of-pipeline operations

Concurrency groups only coordinate jobs participating in the same locking mechanism. Users with cloud privileges can still modify resources via console or CLI; another pipeline might not use the same group; or another controller could mutate resources.

To close these gaps:

- restrict direct production modification permissions;
- require all deployment workflows to use the same concurrency key convention;
- log and alert on out-of-pipeline modifications;
- use cloud audit logs and configuration monitoring to detect changes;
- define break-glass procedures for emergencies;
- after emergency changes, refresh/plan and reconcile state back under IaC management.

Never treat a concurrency group as a security boundary. IAM/RBAC, backend permissions, state locking, and auditing must still be configured independently.

## 12. Common pitfalls

| Pitfall | Consequence | Improvement |
|---|---|---|
| No concurrency control for the same state | Multiple workflows contend or create stale plans | Share a concurrency key for the state scope |
| Relying solely on state locking | Workflows and shared resources outside state still collide | Combine pipeline concurrency with clear ownership |
| One global lock for all environments | Independent deployments wait on each other | Scope keys by service, environment, and state/resource scope |
| Key includes run ID or commit SHA | Every run gets a unique key and never serializes | Use stable identifiers tied to resource scope |
| Different workflows construct keys differently | Two pipelines on the same state miss each other's lock | Standardize keys and reuse shared configuration |
| Canceling running apply on new commit | Leaves partial changes or state needing recovery | Avoid canceling running applies by default; verify before stopping |
| Assuming queues are always FIFO | Changes execute out of expected order | Verify queue semantics and choose proper process modes |
| Applying a saved plan after long wait without checks | Plan may be stale or out of context | Inspect state, regenerate plan, and re-review as needed |
| Multiple states managing one resource | Separate state locks do not stop concurrent edits to the same object | Assign one owner per resource; others consume outputs |
| Retrying immediately after timeout | Old job may still be mutating cloud resources | Inspect runners, locks, state, and resources before retrying |

## 13. Recommended implementation workflow

When adding concurrency to an IaC pipeline:

1. Inventory root modules, backends, workspaces, state keys, and shared resources.
2. Identify workflows that can modify the same scope concurrently.
3. Choose a stable concurrency key by state or resource scope.
4. Ensure all related workflows use the exact same key and no uncontrolled apply path exists.
5. Enable backend state locking if supported; configure suitable timeouts.
6. Choose queue semantics: wait, reject, supersede pending, or cancel; never arbitrarily cancel running applies.
7. Design plan/approval/apply to catch stale saved plans and require re-review when contents change.
8. Give independent environments or services separate concurrency keys to preserve parallelism.
9. Test procedures for job timeouts, lost runners, and emergency operations.
10. Monitor wait times, stale plan frequency, retries, and conflicts to tune lock scope.

## 14. Self-check

A team has three pipelines managing `payments/production`, plus another pipeline managing `network/production` shared with the payments service. Answer:

- Which pipelines must share a concurrency key?
- What does state locking protect, and what does it not protect?
- Is a network-resource-scope lock needed in addition to state locks?
- What should the key contain to remain stable without locking too broadly?
- If the platform replaces an older pending job with a newer pending job, how does that affect release ordering?
- If a plan waits for approval while state gets updated, how should the pipeline handle it?
- When a runner disconnects mid-apply, what must be checked before retrying?
- How do you prevent console actions or other pipelines from bypassing the concurrency group?

Properly scoped serialization keeps potentially conflicting IaC runs orderly while allowing independent states and services to deploy in parallel. Combining CI/CD concurrency with state locking, clear ownership, and stale plan handling reduces conflicts and maintains consistent infrastructure state.
