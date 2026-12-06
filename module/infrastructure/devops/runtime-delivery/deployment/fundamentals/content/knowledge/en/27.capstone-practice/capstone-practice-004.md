# Building a Workflow with Pre-Checks, Execution, and Post-Verification

In the **DEVOPS_DEPLOYMENT_FUNDAMENTALS** module, a reliable deployment workflow must prove three things: the system was ready prior to the change, the change was applied according to the approved plan, and the service genuinely works after rollout. A deploy command returning success or a controller reporting updated resources is not enough to conclude a release is complete.

This capstone simulates a team deploying a new version of the **Checkout API** onto Kubernetes. The team must verify artifacts and configurations, evaluate data migrations, generate an execution plan, request approval, apply changes via canary, verify DNS/TLS/routing and business flows, and record evidence. If a health gate fails, the team must halt at the right point and select an appropriate recovery action.

The practice connects the module's topics: immutable artifacts, configuration and secrets, target environments, pre-deployment checks, rollouts, database migrations, feature flags, CI/CD, GitOps, health checks, observability, rollback/roll-forward, incident response, and governance.

After this lesson, learners will be able to:

- Translate release requirements into a plan with scope, owners, criteria, and evidence.
- Verify artifact digests, provenance, configurations, secret references, and target environments.
- Verify migrations are compatible with both old and new versions.
- Generate a plan/diff before applying and bind approvals to the exact release identity.
- Execute rollouts with bounded blast radius and health gates.
- Test the real access path from client to backend.
- Decide to continue, pause, roll back, or roll forward based on observed data.
- Complete a traceable and auditable release record.

## 1. Capstone Scenario and Objectives

Checkout API version 4.2.0 adds a new payment method, improves order status checks, and adds a `payment_reference` column to the `orders` table. The service runs on Kubernetes and uses PostgreSQL, a message queue, and an external payment provider.

The team needs to release the change via canary to limit impact. The old version must continue working during the transition. CI builds the image; the CD pipeline validates the release and updates desired state; a GitOps controller reconciles workloads; IaC owns the cluster and cloud resources. The service owner is accountable for service outcomes, the approver authorizes production releases, and on-call monitors the rollout.

Release objectives:

- Deploy the exact image digest that passed testing and scanning.
- Production configuration is verified and secrets are referenced solely from the secret manager.
- Migrations expand the schema compatibly.
- Canary starts at a small scope and only expands when health gates pass.
- Requests traverse DNS, TLS, gateway, and the right backend version.
- Payment business flows work without creating duplicate transactions.
- A stop and recovery plan exists if any gate fails.

The scope of this practice is a controlled release. Values such as canary percentages, metric thresholds, and wait times below are examples; teams must tune them according to actual SLOs, traffic, capacity, and policies.

## 2. Architecture and Responsibility Boundaries

Illustrative architecture:

~~~mermaid
flowchart TD
    A["Application repository"] --> B["CI: test, scan, build"]
    B --> C["Artifact registry: immutable image digest"]
    C --> D["CD: validate release and create config change"]
    D --> E["Protected config repository / approval"]
    E --> F["GitOps controller"]
    F --> G["Kubernetes Deployment / Service / Gateway"]
    G --> H["Checkout API V4.2.0"]
    H --> I["PostgreSQL"]
    H --> J["Payment provider"]
    H --> K["Message queue"]
    L["IaC pipeline"] --> M["Network / cluster / IAM / database"]
    M --> F
    N["Synthetic probe and observability"] --> G
    N --> H
~~~

Ownership assignment:

| Component | Owner | Responsibility |
|---|---|---|
| Source code and tests | Checkout team | Code changes, contracts, and tests |
| Artifact | CI/release pipeline | Build, scan, digest, provenance |
| Environment config | Checkout service owner | Environment-specific desired state |
| Kubernetes workload | GitOps controller | Reconcile Deployment, Service, and routes |
| Cluster/network/IAM | Platform/IaC owner | Provision and operate platform infrastructure |
| Database schema/data | Data owner and Checkout team | Migrations, integrity, and recovery |
| Production approval | Release approver | Approve plans and evidence |
| Rollout monitoring | Primary on-call | Monitor, pause, and escalate |
| Incident coordination | Incident commander when needed | Coordinate multiple teams and timeline |

Each resource must have a single owner controlling its desired state. CI must not arbitrarily modify resources directly managed by GitOps. The pipeline updates approved configurations in Git; the GitOps controller reconciles the cluster.

## 3. Inputs and Outputs to Prepare

Before starting, identify workflow inputs and expected outputs.

| Input | Example | Verification Method |
|---|---|---|
| Service | checkout-api | Matches service catalog |
| Environment | production | Correct account, cluster, namespace, and region |
| Release ID | checkout-4.2.0-2026-12-02 | Unique and traceable |
| Artifact digest | sha256:... | Registry metadata and provenance |
| Config revision | Environment config commit ID | Protected branch and review |
| Migration ID | 20261202_add_payment_reference | Migration history and compatibility review |
| Feature flag | checkout.new-payment | Default, targeting, owner, and expiry |
| Rollout plan | 5% → 20% → 50% → 100% | Canary policy and health gates |
| Approver | Production release approver | Permissions and approval record |
| On-call | Primary/secondary rotation | Coverage during change window |

Workflow outputs must include:

- Release record linked to artifact digest and config revision.
- Preflight report and execution plan.
- Approval event and approver identity.
- Migration results and data validation.
- Rollout status by revision.
- Synthetic tests, health gates, and business verification.
- Recovery decision if applicable.
- Audit trail and final outcome.

If any mandatory input is missing, the workflow must stop before modifying production.

## 4. Defining the Release Contract and Success Criteria

A release contract describes exactly what will change and how success is confirmed. It ensures the implementer, approver, and on-call share a single understanding of the plan.

Minimal release contract:

~~~yaml
release:
  id: checkout-4.2.0-2026-12-02
  service: checkout-api
  environment: production
  artifact:
    image: registry.example/checkout-api
    digest: sha256:REPLACE_WITH_VERIFIED_DIGEST
  config:
    repository: environment-config
    revision: REPLACE_WITH_REVIEWED_COMMIT
  migration:
    id: 20261202_add_payment_reference
    strategy: expand
  rollout:
    strategy: canary
    stages:
      - traffic: 5
        observation_minutes: 10
      - traffic: 20
        observation_minutes: 15
      - traffic: 50
        observation_minutes: 20
      - traffic: 100
        observation_minutes: 30
  verification:
    readiness_required: true
    synthetic_checkout_required: true
    business_success_metric: checkout_success_rate
~~~

This is an illustrative structure, not a standard schema for a specific tool. Digests and commits must be replaced with verified actual values; do not use mutable tags as sole artifact identifiers.

Success criteria should be measurable. Examples:

- Zero startup or readiness failures on the new revision.
- Error rate does not exceed release policy thresholds.
- p95 latency does not degrade beyond defined limits.
- Checkout success rate does not drop below baseline outside acceptable margins.
- Payment provider errors and timeouts do not increase abnormally.
- Queue lag, database connections, and replication lag remain within limits.
- Synthetic transactions traverse the public route and complete business logic properly.

Do not pick thresholds merely because they appear in examples. Use historical baselines, SLOs, and service traffic characteristics.

## 5. Step 1 — Verify Artifact and Provenance

The artifact must be the exact package that was tested. Rebuilding at the production stage can produce a different binary than what passed tests.

Artifact preflight:

1. Verify the image exists in the registry.
2. Retrieve the immutable digest, not just the tag.
3. Reconcile the digest with the release record.
4. Verify signatures or provenance per policy.
5. Check scan results and approved exceptions.
6. Verify the artifact was built from the expected commit.
7. Check image architecture, base image, and runtime compatibility.
8. Ensure deploy identity has read access only to needed artifacts.

Registry query or verification commands depend on your platform. Results must record the digest, signer/provenance reference, check timestamp, and policy status.

If the digest mismatches or provenance is unidentifiable, halt the release. Do not work around it by switching to a similar tag without rerunning checks.

## 6. Step 2 — Verify Configuration, Secrets, and Target Environment

Configuration must match the environment and be compatible with the artifact. A good image can still fail if endpoints, ports, feature flags, resource limits, or secret references are wrong.

Checks:

- Service, cluster, namespace, region, and account are correct.
- Config revision is a reviewed commit.
- Endpoints for database, queue, and payment provider match production.
- Secret references exist and the identity has read access to the exact secret paths.
- No plaintext secrets exist in repositories, manifests, or logs.
- Resource requests/limits and replica counts fit capacity.
- Probe paths, ports, and timeouts match startup behavior.
- Feature flags have clear defaults and targeting.
- Required config keys have values; no accidental fallbacks.
- Network policies, DNS, and certificate references are appropriate.

Validate configuration prior to merge and recheck runtime conditions immediately before applying. Secrets should not be printed to verify them; check only references, version IDs, and accessibility via the assigned identity.

## 7. Step 3 — Environment and Dependency Preflight

Preflight verifies the environment is fit to accept changes. It must read current state without creating side effects.

| Check Group | Questions | Evidence |
|---|---|---|
| Cluster | Are API server and node pools healthy? | Cluster health, node capacity |
| Workload | Is the current Deployment stable? | Replica availability and rollout status |
| Capacity | Is surge capacity sufficient? | CPU, memory, quotas, and autoscaler |
| Database | Are connections, storage, and migration readiness met? | DB health, locks/lag, and backup status |
| Queue | Are consumers and current lag stable? | Queue depth, consumer health |
| Network | Are DNS, gateway, and target health passing? | Resolver results, listeners, and backend health |
| Security | Are identities and policies valid? | RBAC, OIDC claims, scan results |
| Change governance | Are owners, approvers, and on-call ready? | Approval routes and coverage |

A failed preflight must return an actionable reason. For example, "capacity insufficient" must specify which node pool or quota falls short; "dependency unhealthy" must state the dependency and corresponding signal.

Do not proceed simply because a check was skipped or lacked data. Distinguish PASS, FAIL, and UNKNOWN; for mandatory conditions, UNKNOWN must block apply until verified.

## 8. Step 4 — Verify Migrations and Data Compatibility

V4.2.0 needs to add the `payment_reference` column. The migration must follow an expand pattern so the old version continues operating during rolling deployment.

Illustrative DDL example:

~~~sql
ALTER TABLE orders
ADD COLUMN payment_reference VARCHAR(128);
~~~

Before executing, evaluate database engine behavior, locking, table size, and workload impact. If indexes or constraints are needed, choose an execution method suitable for the database and existing data.

Compatibility gates must confirm:

- V1 can still read/write the schema after expand.
- V2 works even when the new column is not yet backfilled.
- Old and new workers can handle events during overlap.
- No enum or semantic changes that V1 cannot parse.
- Backfills use batching, checkpoints, retries, and safeguards against overwriting newer data.
- Validation exists for missing or malformed records.
- Rollback target has been tested against the current schema.

If a migration could break the old version, halt before rollout and split into compatible releases. Do not run contract migrations in the same step as expand while V1 is still active.

## 9. Step 5 — Generate Execution Plan and Review Diff

The plan must tell the approver exactly what will change. Do not write only "deploy version 4.2.0".

The plan should display:

- Resources to be created, updated, or deleted.
- Image digest and config revision.
- Replica counts, resource requests, and rollout strategy.
- Route/traffic weight changes.
- Migrations to execute and data impact.
- Feature flags to keep or change state.
- Secret references or identity permission changes.
- Expected duration and blast radius.
- Health gates and stop conditions.
- Recovery actions and rollback limitations.

For IaC, use the tool's plan/diff and inspect resource destruction/replacement. For Kubernetes/GitOps, render manifests and review the desired-state diff. Do not apply if the diff contains out-of-scope resources or unexplained data deletions.

A plan is a snapshot of intent. If the config revision or artifact digest changes after review, generate a new plan and rerun approval per policy.

## 10. Step 6 — Approval Bound to Release Identity

Approvers need to review the release contract, artifact digest, test/scan evidence, migration plan, diff, capacity, health gates, and recovery plan.

Minimum approval record:

- Requester and timestamp.
- Service, environment, and release ID.
- Artifact digest and config revision.
- Migration ID and compatibility review outcome.
- Rollout scope and blast radius.
- Test, scan, and preflight results.
- Approver and applicable policy.
- Approve/reject decision with rationale.
- Approval expiration time, if any.

If the digest, config revision, migration, or scope changes after approval, revalidate the approval. Never reuse an old approval for a different execution plan.

Separation of duties may require the release creator and production approver to be two different principals. The pipeline must verify approval before obtaining production credentials or applying changes.

## 11. Step 7 — Apply Changes in Safe Order

A reference order:

1. Acquire release lock to prevent two competing deployments.
2. Execute approved expand migration.
3. Verify schema and database health.
4. Update desired state with the new image digest.
5. Wait for controller reconciliation and new Pods to become Ready.
6. Run internal smoke tests.
7. Enable canary traffic in stages.
8. Evaluate health gates before each traffic increase.
9. Expand to 100% once all gates pass.
10. Retain the old version for the policy-defined observation window.
11. Record release completion and schedule contract migration in a separate release if needed.

If using GitOps, the pipeline updates the config repository via PR/merge. The GitOps controller pulls desired state and reconciles. Avoid running `kubectl set image` concurrently with GitOps ownership, as the controller may overwrite manual changes.

## 12. Step 8 — Monitor Rollout and Decide Continue/Pause

During canary, track the new revision and baseline separately.

| Signal | Continue When | Pause/Stop When |
|---|---|---|
| Readiness | New Pods stably Ready | Pods Pending/NotReady or restarting |
| Error rate | Within release gate thresholds | Exceeds threshold or errors concentrate on V2 |
| Latency | p95/p99 within acceptable margins | Sustained tail latency increase |
| Business metrics | Checkout success stable | Payment/checkout failures increase |
| Dependencies | DB, queue, provider stable | Timeouts, lag, or saturation increase |
| Resources | CPU/memory have headroom | OOM, throttling, or exhausted capacity |
| Traffic | Reaching intended revision per plan | Misrouted traffic, sticky session, or backend errors |

When a gate fails:

- Pause rollout to prevent expanding blast radius.
- Preserve capacity of the healthy version.
- Snapshot state and telemetry before making changes.
- Determine whether the fault lies in artifact, config, dependency, or traffic routing.
- Choose fix, rollback, or roll-forward based on compatibility.
- Do not increase traffic simply because Pods are Ready if business metrics fail.

## 13. Step 9 — Verify the Real Access Path

After rollout, test from representative vantage points. Requests must traverse the hostname and network path used by real clients.

Layers to verify:

1. DNS A/AAAA and resolvers return the right endpoints.
2. TCP listeners and firewalls permit connections.
3. TLS handshake, certificate SAN/chain, SNI, and expiry are valid.
4. CDN/WAF/load balancer forwards to the right origin.
5. Gateway routes match host/path/method properly.
6. Service/EndpointSlice has Ready backends.
7. Service mesh mTLS and policies allow the right workloads.
8. Backend version matches the release.
9. Synthetic transactions complete business logic properly.

HTTPS check example:

~~~bash
curl -v --connect-timeout 5 --max-time 15 https://api.example.com/health/ready
~~~

Certificate and hostname check:

~~~bash
openssl s_client -connect api.example.com:443 -servername api.example.com -verify_return_error -verify_hostname api.example.com
~~~

Never skip certificate verification just to make probes pass. Testing from inside the cluster does not replace public or VPN testing if that is the real user access path.

## 14. Step 10 — Verify Business Flow and Side Effects

Health endpoints only confirm partial serving capability. For Checkout API, synthetic or acceptance tests with safe test data and identities are required.

Example flow:

1. Create a test checkout session.
2. Request a payment intent using a test provider or approved sandbox.
3. Verify the idempotency key prevents duplicate transactions on retry.
4. Receive test callback/webhook and verify signature.
5. Check order status and payment reference.
6. Verify events are published with the expected schema.
7. Verify consumers process messages without increasing the dead-letter queue.
8. Reconcile stored data against business outcomes.
9. Delete or mark test data per policy.

Never use real credit cards or create real financial transactions in synthetic tests unless explicitly authorized by an approved procedure. Tests must avoid irreversible side effects.

## 15. Step 11 — Handle Failures and Choose a Recovery Path

When a release fails, classify the error before selecting an action.

| Failure | Handling Direction |
|---|---|
| Wrong artifact or failed scan | Stop before apply, rebuild/re-approve artifact |
| Wrong config but compatible code | Fix config via source of truth and rerun gates |
| New Pods NotReady due to resources/probes | Pause, investigate startup/capacity, and fix configuration |
| Wrong route/TLS | Fix at DNS, listener, certificate, or gateway owner |
| V2 broken but V1 compatible with current schema/data | Roll back workload to old digest after compatibility check |
| V2 wrote data V1 cannot understand | Roll forward or deploy compatibility release |
| Migration partially failed | Inspect migration state and data before retrying |
| External dependency broken | Mitigate dependency; roll back app only if it reduces impact |

Rolling back an image does not reverse executed migrations, payments, webhooks, or emitted messages. If the schema changed or new data is incompatible, roll forward or deploy an adapter. Restore/PITR should only be used after evaluating transaction loss and external side effects.

Recovery requires an owner, timestamp, evidence, and post-action health gates. Do not close an incident simply because the deployment controller reports rollout complete.

## 16. Step 12 — Store Release Evidence and Audit Trail

The release record must be sufficient for others to reconstruct what was deployed and why the decision was approved.

Illustrative evidence structure:

~~~yaml
release_record:
  release_id: checkout-4.2.0-2026-12-02
  service: checkout-api
  environment: production
  artifact_digest: sha256:REPLACE_WITH_VERIFIED_DIGEST
  source_commit: REPLACE_WITH_COMMIT
  config_revision: REPLACE_WITH_CONFIG_COMMIT
  migration_id: 20261202_add_payment_reference
  preflight: PASS
  plan_review: PASS
  approval:
    decision: APPROVED
    approver: production-release-approver
  rollout:
    strategy: canary
    final_traffic: 100
    result: SUCCEEDED
  verification:
    readiness: PASS
    synthetic_access: PASS
    business_flow: PASS
    slo_gate: PASS
  recovery_action: NONE
~~~

This is an example of data to record, not a mandatory schema. Audits must never contain tokens, secrets, private keys, or unnecessary personal data.

Attach links to dashboards, log queries, test reports, migration results, approval events, and incident records if any. Record timestamps in a consistent format and identify owners for each piece of evidence.

## 17. Automating Workflows with Preconditions and States

A workflow should clearly represent every step and state transition condition.

~~~mermaid
flowchart TD
    A["Release request"] --> B["Validate inputs and identity"]
    B --> C["Preflight environment"]
    C --> D{"Preflight PASS?"}
    D -->|No| X["Stop: record blocker"]
    D -->|Yes| E["Generate plan and diff"]
    E --> F["Review and approval"]
    F --> G{"Approved?"}
    G -->|No| X
    G -->|Yes| H["Apply expand migration"]
    H --> I["Verify schema/data"]
    I --> J["Apply workload desired state"]
    J --> K["Wait for readiness"]
    K --> L["Canary and health gates"]
    L --> M{"All gates PASS?"}
    M -->|No| R["Pause and recovery decision"]
    M -->|Yes| N["Increase traffic"]
    N --> O{"100% and stable?"}
    O -->|No| L
    O -->|Yes| P["Real-path and business verification"]
    P --> Q["Release record and completion"]
~~~

Workflow states may include `Pending`, `Preflight`, `Planned`, `WaitingApproval`, `Applying`, `Verifying`, `Paused`, `RecoveryRequired`, `Succeeded`, and `Failed`. Each step must record execution ID, input identity, start/end times, result, and retry count.

Design operations to be idempotent or verify state before retrying. If the client times out while the server may have applied the change, query actual state before resending the command. Use bounded retries, backoff, and timeouts; never blindly retry non-idempotent migrations or side effects.

## 18. Group Practice Exercises

Divide the team into roles: implementer, service owner, approver, data owner, platform owner, and on-call. Each group works on the same release contract while taking responsibility for different decisions.

**Exercise A — Preflight**

- Verify artifact digest and provenance.
- Check config revision, secret references, and environment.
- Check cluster capacity, dependencies, database backups, and queue health.
- Mark each check PASS, FAIL, or UNKNOWN.
- Specify which conditions must block apply.

**Exercise B — Plan and Approval**

- Render manifests and generate a diff.
- Identify modified, deleted, or replaced resources.
- Evaluate migrations and compatibility.
- Record blast radius, rollout stages, and recovery plan.
- The approver must state sufficient/missing evidence and decide to approve or reject.

**Exercise C — Rollout**

- Apply expand migration.
- Update desired state with the approved digest.
- Monitor updated/ready/available replicas.
- Open canary according to defined percentages.
- Measure traffic by revision and compare metrics against baseline.

**Exercise D — Verification**

- Check DNS, TLS/SNI, gateway routes, and backend version.
- Run synthetic checkout transactions in a safe environment.
- Check queue, database, and business invariants.
- Save evidence bound to the release ID.

**Exercise E — Recovery Tabletop**

The instructor or facilitator introduces one scenario: new Pods NotReady; wrong certificate on load balancer; V2 writes a new enum that V1 cannot parse; payment provider timeouts; old queue consumer fails to deserialize events. The team must choose pause, mitigation, rollback, or roll-forward and explain what evidence to collect.

## 19. Capstone Evaluation Criteria

| Criterion | Reference Weight | Passing Standard |
|---|---:|---|
| Release identity | 10% | Artifact digest, config revision, and release ID identified |
| Preflight | 15% | Properly scoped checks with PASS/FAIL/UNKNOWN and blockers |
| Plan/diff | 10% | Reflects resources, data, and blast radius |
| Governance | 10% | Owner, approver, and on-call properly role-assigned |
| Data compatibility | 15% | Migration and old/new versions are compatible |
| Rollout control | 15% | Includes canary, health gates, pause, and traffic evidence |
| Real-path verification | 10% | DNS/TLS/routing and synthetic/business flows pass |
| Recovery | 10% | Chooses appropriate rollback/roll-forward based on data |
| Audit/evidence | 5% | Complete, traceable release record |

The capstone passes only with zero critical failures on mandatory gates. Total score cannot compensate for bypassing a safety condition, such as an unverified artifact, a migration breaking the running version, or an invalid production approval.

## 20. Common Mistakes

| Mistake | Consequence | Improvement |
|---|---|---|
| Checking only Pod Ready | Misses DNS, TLS, routing, and business errors | Verify end-to-end |
| Using mutable image tags | Cannot prove actual artifact | Pin digests and provenance |
| Applying before viewing diff | May alter unintended resources | Plan, review, and approve before apply |
| Running migrations that break old versions | Mixed-version rollout causes failures | Expand-contract and compatibility gates |
| Treating UNKNOWN as PASS | Critical conditions remain unverified | Block apply on unclear mandatory gates |
| Approval not bound to digest/config | Plan changes after approval | Bind approvals to release identity |
| CI bypassing GitOps | Two controllers fight over ownership | Hand off via desired-state repository |
| Increasing canary based only on replica count | Actual traffic split may not match ratio | Measure requests by revision |
| Rolling back image while ignoring data | Old version fails to read new data | Compatibility tests and roll-forward |
| No synthetic business tests | Health endpoint is green while business logic fails | Test safe transactions |
| Blindly retrying migrations | Duplicate writes or data corruption | Idempotency and migration state |
| Not saving evidence | Difficult to audit and investigate | Release record with owners and references |

## 21. Release Completion Checklist

### Before Applying

- [ ] Release ID, service, environment, and owners are defined.
- [ ] Artifact digest and provenance are valid.
- [ ] Config revision and secret references are verified.
- [ ] Cluster, capacity, and dependency preflight passes.
- [ ] Migration and compatibility gates pass.
- [ ] Plan/diff is reviewed with no out-of-scope changes.
- [ ] Approval is bound to the exact artifact, config, and execution plan.
- [ ] On-call, dashboards, and recovery runbooks are ready.

### During Execution

- [ ] Migrations run in order with verified results.
- [ ] Desired state is updated via the proper source of truth.
- [ ] Readiness and availability pass before increasing traffic.
- [ ] Canary stages have observation windows and health gates.
- [ ] Metrics are segmented by revision and business flow.
- [ ] Can pause and preserve stable-version capacity.

### After Applying

- [ ] Rollout reaches desired state.
- [ ] DNS, TLS, routing, and backend version are verified.
- [ ] Synthetic transactions and business invariants pass.
- [ ] Error rate, latency, and dependency metrics are stable.
- [ ] Release record and audit evidence are complete.
- [ ] Recovery actions or exceptions are documented.
- [ ] Cleanup and contract migrations are scheduled separately if needed.
- [ ] Service owner or authorized delegate accepts the release.

## 22. Conclusion

A complete deployment workflow must connect preflight, planning, approval, execution, and post-deployment verification into one traceable chain. Preflight confirms input conditions; plan/diff reveals change scope; approval binds decisions to exact release identity; execution follows ordering and rollout policies; verification proves users traverse the real access path and complete business transactions.

When a health gate fails, the team must stop expanding, capture state, and select layered recovery. Rollback is only appropriate when the old artifact is compatible with current schema and data; otherwise, a compatibility release or roll-forward is safer. A release is complete only when runtime, access path, business flow, and audit evidence all meet defined criteria.
