# Handling Concurrent Changes and Stale Deployments

In a continuously developing team, multiple commits can be pushed within minutes. An earlier commit's pipeline might take longer to build or test, while a later commit's pipeline finishes faster. If both are allowed to deploy in completion order, an older version can hit the environment after the newer version and overwrite what was just released.

This is a concurrency coordination problem in CI/CD. Pipelines need to know which changes remain eligible to deploy, which have been superseded, and how multiple jobs targeting the same environment must be serialized. In the **DEVOPS_DEPLOYMENT_FUNDAMENTALS** module, controlling release ordering and freshness ensures production converges to the intended version rather than whichever version happened to finish its pipeline last.

## 1. Why can multiple pipelines create stale deployments?

Suppose the `main` branch receives two consecutive commits:

- Commit A contains version `2.8.0` and starts its pipeline at 10:00.
- Commit B is created after A, contains version `2.8.1`, and starts its pipeline at 10:03.
- Pipeline B finishes building and testing at 10:08 and deploys `2.8.1`.
- Pipeline A runs slower due to tests or artifact downloads, finishes at 10:12, and deploys `2.8.0`.

At 10:12, production reverts to running an older version even though pipeline A reported success. This is a **stale deployment**: a deployment that no longer represents the latest authorized state at the time it executes.

This situation can occur when:

- Pipelines run in parallel and finish out of commit order.
- Build jobs vary in duration due to caches, runners, or dependencies.
- A job is retried after a newer commit has already deployed.
- An operator re-runs an older workflow from the CI UI.
- Multiple branches or multiple workflows deploy to the same environment.
- Pipelines deploy artifacts by mutable tag rather than immutable digest.
- An older deploy job continues executing on the target system even after its runner was cancelled.

Thus, pipeline start order does not guarantee deployment order; pipeline completion order is likewise not the desired release order.

## 2. Distinguishing latest commit, latest artifact, and approved release

The commit with the newest timestamp is not always the version that should be deployed. A branch might receive experimental commits, a release might be selected from a signed tag, or an intentional rollback might need to return an older artifact to production.

Distinguish three concepts:

- **Source revision:** the commit or source code version used to build the artifact.
- **Artifact identity:** the immutable digest of the built image, package, or bundle.
- **Release intent:** the deliberate decision to deliver a specific artifact to a specific environment.

CI can build many revisions in parallel. CD must deploy according to valid release intent. For automated deployments from `main`, release intent usually tracks the latest valid revision on the branch. For approval-gated production, release intent may be an explicitly chosen tag or artifact rather than necessarily the latest HEAD.

Never compare only tag names like `latest` or `stable` if tags can be moved. Using commit SHAs and artifact digests allows pipelines to pinpoint the exact contents built and approved.

## 3. Race conditions between deployments

A race condition occurs when the final outcome depends on the interleaving order of concurrent operations. In CD, two jobs can both read environment state and then update it based on stale assumptions.

For example:

1. Job A reads production running version `2.7.0`.
2. Job B also reads production running version `2.7.0`.
3. Job B deploys `2.8.1` and verifies success.
4. Job A proceeds to deploy `2.8.0` because it never re-checks state.
5. Production ends up on `2.8.0`.

Even though both operations are individually valid, the overall result violates release intent. This is not a build bug or application bug; it is a coordination bug between concurrent writers mutating the same environment.

A production environment should have a controlled change stream. Deployment operations must be serialized or use optimistic concurrency mechanisms to reject updates based on stale state.

## 4. Serializing deployments per environment

Serialization guarantees only one deployment mutation executes at a time within the same resource scope. Pipelines can still build and test in parallel; only writes to the environment need queuing or locking.

For example, a dedicated concurrency group can be used:

~~~yaml
concurrency:
  group: deploy-production-order-api
  cancel-in-progress: false
~~~

This illustrates configuration using syntax common to some CI systems. The group name must represent the actual resource scope being modified. If two independent services share a database or gateway, locking per service alone may not suffice; if two environments are completely isolated, locking the entire pipeline reduces throughput unnecessarily.

When designing concurrency groups, define:

- Environment: development, staging, production, or a specific tenant.
- Resource scope: service, cluster, namespace, database, or infrastructure group.
- Operation type: deploy, migration, traffic shift, or IaC apply.
- Queuing policy: sequential execution, keeping only the latest run, or rejecting new jobs.
- Behavior when a running job is cancelled or loses its lease.

Concurrency groups coordinate only jobs configured to use the same group. They do not prevent manual operations or other workflows ignoring the convention. Critical target systems still need version checks, locks, or write permissions.

## 5. Choosing a queuing policy: FIFO, latest-wins, or reject

No single queue policy fits every environment. The choice depends on whether each change has standalone value or only the final state matters.

| Policy | How it works | Suitable when |
|---|---|---|
| FIFO | Executes every release in queue order | Each change must be released or carries distinct migrations/effects |
| Latest-wins | Retains or prioritizes the newest change; unstarted older runs may be dropped | Preview environments or dev branch deploys where newer state supersedes older state |
| Serialize, no cancel | Waits for current job to finish, then runs the next | Production requiring completion of each approved release |
| Reject concurrent | Rejects new runs while the environment is busy | Operations requiring an operator to resolve conflicts or re-approve |
| Coalesce | Merges multiple changes into one new desired state | Declarative IaC or config able to converge to the final snapshot |

Latest-wins does not mean intermediate commits can always be skipped. A commit might include migrations, data updates, or mandatory changes. Before cancelling or coalescing pipelines, know which steps merely verify state and which produce non-skippable effects.

For production, FIFO or non-cancelling serialization is usually safer when releases are individually approved and meaningful. For pull-request preview environments, latest-wins typically fits well because each new commit replaces the previous preview state.

## 6. Cancelling old pipelines reduces waste but is insufficient to protect environments

Cancelling superseded pipelines (`cancel-in-progress`) saves runner capacity and prevents clearly obsolete jobs from reaching deploy steps. However, cancelling a workflow does not guarantee remote operations stop.

For example, a runner submits a Kubernetes Deployment update and is then cancelled. The API server may already have accepted the manifest, and the controller continues creating Pods. Similarly, an already-dispatched cloud API call or migration can keep running after the CI runner stops.

Therefore:

- Cancelling jobs before side-effecting steps carries lower risk.
- If cancelled mid-deploy, re-read environment state before running another job.
- Remote operations should have operation IDs, timeouts, and tracking.
- Cleanup jobs must be idempotent and never delete resources belonging to a newer release.
- Never assume a killed process means the target state was reverted.

A good policy often allows cancelling older build/test runs while governing the deployment phase separately. Use a dedicated concurrency group for deployment and admit only valid release intents into that stage.

## 7. Checking freshness right before deploying

A pipeline may be valid when started yet become obsolete while building or testing. Therefore, check freshness close to the mutation point rather than only at workflow start.

For automated deployments from `main`, a pre-deploy gate can:

1. Read the current revision of the target branch.
2. Compare it against the source revision attached to the artifact.
3. Verify the artifact digest matches the built revision.
4. Check that the release intent has not been superseded or revoked.
5. Read current environment state and active serving revision.
6. Proceed only if policy permits that revision to release.

If a newer commit exists, the older pipeline can be marked superseded and stopped before mutating the environment. The newer job takes responsibility for bringing the latest state to the environment.

However, comparing against HEAD is not always right for production. A release approved from a tag may remain valid even after `main` advances with new commits. Gates must evaluate release intent and environment policy rather than mechanically enforcing a "deploy only latest HEAD" rule.

## 8. Using generations or sequences to block stale updates

A stronger safeguard attaches a monotonic sequence number or generation to each release intent. The target system records the current generation and accepts updates only with a newer generation or the exact approved generation.

For example:

| Release | Generation | Status |
|---|---:|---|
| Build A | 104 | Superseded |
| Build B | 105 | Eligible to deploy |
| Build C | 106 | Newer, awaiting policy/approval |

If job A arrives late with generation 104 after the environment already accepted 105, the system rejects the stale update. This can be implemented via compare-and-swap, ETag/version checks, fencing-token locks, or a release controller managing desired state.

Do not rely solely on timestamps for absolute ordering if clocks across runners or systems can skew. Sequences must be issued by a trusted source and be unique within the environment or release stream.

Intentional rollbacks are an explicit exception that must be represented clearly. For instance, rolling back to an older artifact can use a new release intent with a higher generation, even though the artifact digest is older. This lets the system distinguish a "late old job" from a "newly approved rollback decision."

## 9. Immutable artifacts prevent deploying wrong contents

If a pipeline builds multiple times and overwrites the same tag, two jobs can reference the same name while pulling different contents. An older job might accidentally pull an image overwritten by a newer build, making results hard to trace.

Ensure you:

- Build artifacts from a defined source revision.
- Attach commit SHA, build ID, and appropriate provenance.
- Reference container images by immutable digest.
- Never reuse mutable tags like `latest` as the sole production identifier.
- Store release manifests mapping source revision, artifact digest, configuration, and environment.
- Promote the exact verified artifact between staging and production rather than rebuilding different contents.

Immutable artifacts do not prevent stale deployments by themselves, but they let pipelines identify the exact content they intend to deploy and verify whether it remains authorized to release.

## 10. Separating CI pipelines and CD pipelines

CI can run on every commit and usually benefits from parallelism: linting, unit tests, builds, scans, and contract tests. Those steps primarily produce evidence for a revision.

CD mutates environment state. It requires tighter coordination:

- Identify release intent.
- Select a verified artifact digest.
- Wait on a concurrency gate or lock.
- Verify target and freshness.
- Run migrations or pre-deploy actions in order.
- Update workloads and wait for rollout.
- Shift traffic or enable features per policy.
- Verify and record outcomes.

You do not need to serialize all of CI just because CD requires serialization. Separating build/test from deploy maximizes runner utilization while protecting shared environments.

## 11. Multiple branches and multiple pull requests deploying concurrently

Preview environments are commonly created per pull request. Each environment is isolated in scope and can deploy concurrently if resources and quotas allow. However, when a pull request merges or closes, the pipeline must handle its preview properly.

Helpful rules include:

- Scope environment identifiers by pull request or branch so branches never overwrite a shared preview.
- Each preview receives artifacts only from the current revision of its pull request.
- New commits on the same pull request can replace its prior preview under latest-wins.
- When a pull request closes, cleanup deletes only resources belonging to that preview.
- Upon merging to `main`, production releases must use artifacts built and verified under `main` policy.
- Never allow stale preview jobs to write into shared staging or production environments.

If multiple pull requests update a shared staging environment, clear queuing or ownership rules are required. A pipeline might succeed on staging only to be immediately overwritten by another pipeline; release manifests and environment status must show which revision is actually deployed.

## 12. Controlling concurrency for database migrations

Migrations generally cannot be handled like builds/tests. Two concurrent pipelines running migrations can contend on locks, apply out of order, or alter schemas while another deployment assumes a different schema.

Safeguards:

- Use a dedicated migration runner or workflow per database/schema.
- Serialize migrations using locks or version tables.
- Inspect migration history and actual schema before running.
- Use stable migration versions and checksums.
- Design expand–migrate–contract phases so old and new code coexist during transition windows.
- Never let an older pipeline run a contract migration after a newer release has progressed further.
- If a migration has started, reconcile state before cancelling or re-running.

A CI lock prevents only jobs respecting that lock. Databases still require server-side or migration-tool protections against manual changes or runners outside the concurrency group.

## 13. GitOps and multiple controllers managing desired state

In GitOps, a repository holds desired state and a controller continuously reconciles the cluster toward that state. If multiple pipelines update the same manifests or branch, controllers can oscillate between commits.

To avoid conflicts:

- Define a single canonical source per environment.
- Use pull requests or structured commits to update desired state.
- Prevent multiple bots from overwriting the same config files without coordination.
- Tag deployed state with commit SHA or release ID.
- Inspect which revision the controller is actively reconciling.
- Do not let pipelines mutate a GitOps-managed cluster out-of-band in conflict with the Git source.

If an older commit is merged or reverted after a newer commit, the controller can return the cluster to older state faithfully reflecting Git. Therefore, protect repository update ordering and review policies just as strictly as direct deployment ordering.

## 14. Preventing old pipelines from cleaning up new releases

A subtle race condition occurs during cleanup. Job A deploys a preview or temporary release, Job B replaces it with a newer version, and then Job A runs delayed cleanup and deletes resources Job B is using.

Cleanup must verify ownership and generation:

- Attach release ID or run ID to created resources.
- Delete only resources belonging to the exact finished run or preview.
- Before deleting, verify the resource is no longer referenced by the active release.
- Use version preconditions or ownership tokens to avoid deleting resources adopted by a newer run.
- Make cleanup safely re-runnable.

Never clean up by generic names like `order-api-temp` if multiple jobs can share that name. Temporary resource names should embed stable preview or release identifiers, and cleanup workflows must verify current state.

## 15. Policies for manual jobs and retries

An operator may re-run a workflow from an older commit to investigate or recover. The system must distinguish:

- Retrying the same release intent because the prior attempt hit a transient failure.
- Re-running an older commit solely for testing, not permitted to deploy to production.
- Releasing an older approved tag.
- Intentionally rolling back to an older artifact.
- Re-running a pipeline after configuration or environment changes.

Manual jobs should require specifying target, release ID, and reason if bypassing latest-wins rules. Production deployments must verify approvals, artifact digest, and caller permissions. Never let an old re-run silently overwrite a newer release simply because someone clicked rerun.

Retrying an approved release intent can proceed if the artifact and target remain valid. If the release intent has been superseded, create or select a new valid release intent rather than merely bypassing freshness checks.

## 16. Example pipeline with pre-deploy freshness checks

The following pseudocode illustrates an automated deployment pipeline from `main`:

~~~text
on commit to main:
    source_revision = event.commit_sha
    artifact = build_and_test(source_revision)
    publish_immutable_artifact(artifact.digest)

    acquire_environment_lock("production/order-api")
    try:
        current_revision = read_branch_head("main")
        current_release = read_release_intent("production/order-api")

        if source_revision != current_revision:
            mark_run("superseded")
            stop_before_deploy()

        if not release_policy_allows(source_revision, artifact.digest):
            mark_run("not-authorized")
            stop_before_deploy()

        reconcile_environment(artifact.digest)
        verify_rollout()
    finally:
        release_environment_lock()
~~~

This is pseudocode, not syntax for a specific CI provider. In production systems, ensure locks expire or release if a runner disconnects, freshness checks occur close to the write step, and target updates use optimistic concurrency or generation guards where available.

If a new commit arrives after the check but before deploy finishes, the lock and target-side guard prevent another job from interleaving writes. Once the release finishes, the next pipeline can deploy the newer revision per policy.

## 17. Observing pipeline state and what is actually running

To detect stale deployments, bind source metadata to both the pipeline and the environment:

- Source commit SHA.
- Artifact digest and build ID.
- Release intent ID or generation.
- Target environment, cluster, namespace, and service.
- Workflow run ID, attempt number, and actor.
- Timestamps for start, approval, deployment, and completion.
- Statuses: superseded, queued, deploying, completed, or rolled back.

Dashboards should display both desired revision and currently serving revision. When they differ, clearly indicate whether a release is pending, an old job was blocked, or the environment has drifted.

Metrics can track superseded job counts, lock wait times, concurrency conflicts, deployments rejected for stale revisions, and merge-to-release time. These metrics help tune queue policies without sacrificing safety.

## 18. Checklist for handling concurrent changes

Before automating multi-commit deployments into a shared environment, verify:

- [ ] CI builds and tests can run in parallel; only writes to shared environments are coordinated.
- [ ] FIFO, latest-wins, serialize, or reject policy is chosen to match the environment's purpose.
- [ ] Concurrency keys cover the right cluster, namespace, service, database, or shared resource.
- [ ] Pipelines verify release intent and freshness immediately prior to deployment.
- [ ] Artifacts carry source revisions and immutable digests.
- [ ] Superseded old jobs stop before side effects or reconcile state if already started.
- [ ] Cancelling a workflow is not treated as proof that remote operations stopped.
- [ ] Migrations and IaC applies have dedicated serialization where required.
- [ ] Cleanup affects only resources belonging to the matching run or generation.
- [ ] Retries and manual jobs cannot accidentally overwrite newer releases.
- [ ] Rollbacks are represented as new approved release intents, distinct from stale jobs.
- [ ] Dashboards show desired revision, running revision, and queue state.
- [ ] Scenarios where an older job finishes after a newer job, or a runner is killed mid-deploy, have been tested.

Concurrent changes are normal in CI/CD. Risk arises when older pipelines retain permission to mutate an environment after being superseded. Separating CI from CD, choosing an appropriate queue policy, serializing write operations, checking freshness right before deployment, and using generations or compare-and-swap prevent late old runs from overwriting newer releases. When environment state is continuously reconciled against release intent and artifact digest, teams can deploy rapidly while preserving release order.
