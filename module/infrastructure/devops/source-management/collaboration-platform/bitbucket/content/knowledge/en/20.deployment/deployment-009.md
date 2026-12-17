# Designing Reruns and Rollbacks Using Verified Deployment Workflows in Bitbucket

## Learning Objectives

After this lesson, learners can:

1. Distinguish **rerun pipeline/step**, **retry deployment operation**, **redeploy a release**, **rollback**, **roll-forward**, and **git revert** by their actual consequences.
2. Design a release record tracing **pull requests, commit SHAs, build runs, artifact digests, configurations, and environments** to deployment outcomes.
3. Identify a **known-good release** using test evidence, immutable artifacts, compatible configuration, and operational signals rather than guessing from branch/tag names.
4. Structure **preflight → approval → execution → verification → close/recover** gates using Bitbucket Pipelines and deployment environments.
5. Understand the limitations of **rerunning old pipelines**: expired artifacts, changed secrets/configs, unpinned dependencies, newer database state, and differing rerun outcomes.
6. Choose an incident mitigation strategy: **application rollback, roll-forward fix, feature flag, traffic switch, blue-green/canary**, along with database/schema safety conditions.
7. Protect production with **deployment permissions, branch restrictions, merge checks, secured variables, manual gates, least privilege**, and prevent duplicate runs on webhooks/retries.
8. Measure recovery effectiveness using **health checks, error rates, latency, business smoke tests, logs, tracing**, and audits rather than equating `Successful` with healthy recovery.
9. Write runbooks and rehearse simulations in **sandbox/staging** with rollback criteria, safe stop triggers, and post-verification plans.

This lesson belongs to the **Deployment** chapter of the **COLLABORATION_BITBUCKET** module. In a DevOps workflow using workspaces, Git repositories, permissions, branches, pull requests, code reviews, merge checks, Bitbucket Pipelines, webhooks, and runners, a pipeline may have built a valid release whose deployment fails due to networking, configuration, or code incompatible with newer data. Teams then need **controlled service recovery**, not blindly clicking Run or Re-run repeatedly.

> **Scope:** Examples describe **Bitbucket Cloud Pipelines** and sample deployment architectures. Applications, registries, environments, APIs, SHAs, timestamps, and logs are **hypothetical**. Bitbucket helps orchestrate workflows, yet **does not natively provide a universal application rollback command** across every platform. Actual deploy/traffic-switch/DB commands must be handled by Kubernetes, VMs, PaaS, GitOps, or your release tooling. **Do not run examples that modify production without approvals, permission checks, and complete runbooks.**

## 1. Why Design Reruns and Rollbacks Before Releasing?

### 1.1. A Very Common Incident

Suppose repository `acme-lab/checkout-api` just merged PR `PAY-142` into `main`. Bitbucket Pipelines builds a container image and deploys it to production. Once live traffic arrives, HTTP 500 responses spike because the new service reads configuration differently from the previous version.

An operator suggests **"rerunning the deployment pipeline"**. Crucial questions arise:

- Did the previous pipeline fail mid-way, or did deployment finish cleanly while the application itself is malfunctioning?
- Do we want to retry the **same artifact** or revert to a **previous release's artifact**?
- Has `main` source code changed since that deployment?
- Have environment variables, database schemas, secrets, or traffic policies changed?
- Would rerunning execute **non-idempotent** actions such as migrations, provisioning resources, or sending emails?
- What **evidence** shows the older version actually worked well and stays compatible with current data?

Without answers, clicking "Run again" can deploy **a different revision**, re-run migrations, or wipe state—making the incident worse.

### 1.2. Observing the Flow from Commit to Production

```mermaid
flowchart TD
    A["PR + code review<br/>merge checks"] --> B["Merge into protected branch"]
    B --> C["Build / test / scan"]
    C --> D["Immutable artifact<br/>digest + provenance"]
    D --> E["Staging / smoke checks"]
    E --> F{"Release gate:<br/>permissions + evidence"}
    F -- "Not met" --> X["Stop, remediate"]
    F -- "Met" --> G["Deploy production"]
    G --> H["Health + SLO + business tests"]
    H --> I{"Operational criteria met?"}
    I -- "Yes" --> J["Finalize release record"]
    I -- "No" --> K{"Recovery decision"}
    K --> L["Retry same artifact<br/>if transient/idempotent"]
    K --> M["Rollback known-good<br/>if compatible"]
    K --> N["Roll-forward / flag / traffic switch"]
    L --> H
    M --> H
    N --> H
```

This diagram **does not imply** every deployment failure mandates rollback. Teams must choose the **right action** based on root cause, urgency, and system compatibility.

### 1.3. Goals of a Sound Recovery Workflow

| Goal | Verification Question |
| --- | --- |
| **Right release** | Can the artifact be identified by immutable digest/version? |
| **Right environment** | Is deployment scoped to staging or production under granted permissions? |
| **No duplicate execution** | Could retries/webhooks/manual clicks deploy twice? |
| **No data corruption** | Is newer schema/data compatible with the older version? |
| **Clear stop criteria** | Are timeouts, rollback criteria, owners, and kill switches defined? |
| **Recovery proof** | Have health, error rate, latency, smoke tests, and business transactions stabilized? |
| **Traceability** | Who approved, which pipeline ran, which SHA/artifact, and when? |

**Success** is not merely a step returning exit code 0. It is **proven restoration of healthy user service** against criteria agreed upon beforehand.

## 2. Six Actions Easily Confused with One Another

### 2.1. Comparison Table

| Action | Nature | When to Use | Risks |
| --- | --- | --- | --- |
| **Rerun pipeline** | Re-runs a pipeline run or creates an equivalent run | Need to repeat tests/builds/jobs per workflow | May pull different scripts, dependencies, secrets, or artifacts; repeats side effects. |
| **Rerun step** | Re-runs one step inside a run via UI/API support | Transient step error eligible for retry | Expired input artifacts, non-idempotent steps, alters external state outside CI. |
| **Retry deploy same artifact** | Re-invokes deployment using the **exact same digest** | Transient upload/network failure, incomplete deploy | Can overwrite/create duplicate resources if tooling lacks idempotency. |
| **Redeploy known release** | Re-deploys an explicit release record/artifact | Rebuilding lost infrastructure or recreating an environment | Current config/DB differs; old artifact may be gone. |
| **Rollback** | Restores runtime/traffic/config to a **verified healthy state** | New version causes errors and old version remains compatible | Lost data changes, broken schema reversal, or incomplete traffic shift. |
| **Roll-forward** | Fixes and ships a **newer version** to resolve failure | Rollback unsafe/impossible; issue has a fast tested fix | Introducing changes mid-incident; requires strict gates and verification. |

**Git revert** creates a commit reversing Git changes; it **does not automatically roll back a running deployment**. Reverting a GitOps manifest may trigger a controller update after review/sync, though runtime state still requires verification.

### 2.2. Example Across Releases

```text
R-101  source SHA A  -> OCI digest sha256:aaa... -> stable in production
R-102  source SHA B  -> OCI digest sha256:bbb... -> failing in production
R-103  source SHA C  -> OCI digest sha256:ccc... -> future fix
```

If **R-102 failed due to a network blip before updating runtime**, retrying **R-102** deployment can make sense after confirming idempotency.

If **R-102 reached production and generates HTTP 500s**, re-running R-102 will not eliminate the application bug. The team may roll back to **R-101** if the database is compatible, or ship **R-103** once tested and approved.

If `main` is already at SHA C, running a build pipeline from `main` to "go back to R-101" will **build artifact C**, not reuse artifact A.

### 2.3. Which Layer Needs the Decision?

| Failing Layer | Example | Potentially Appropriate Action |
| --- | --- | --- |
| **CI/build** | Transient dependency registry outage; no artifact built | Rerun build after checking reproducibility/inputs. |
| **Artifact publication** | Registry push timed out, digest unconfirmed | Retry publish verifying digest and registry state. |
| **Deployment orchestration** | Controller briefly disconnected before applying | Idempotent apply retry or reconcile desired state. |
| **Application/runtime** | New release returns bad responses, memory leak | Rollback release, disable feature, reroute traffic, or roll-forward. |
| **Configuration** | Wrong environment variable | Restore known config version and re-test; code rollback not always needed. |
| **Data/schema** | Migration dropped a column needed by old code | App rollback can be dangerous; needs dedicated data/roll-forward plan. |
| **Infrastructure** | Load balancer/secret permissions changed | Fix infrastructure or roll back verified IaC with audit. |

**No "Rollback" button in Bitbucket Cloud resolves every layer automatically.** Pipelines simply orchestrate tasks against target platforms.

## 3. Identifying "Known-Good" via Immutable Artifacts

### 3.1. Why Branch and Tag Names Are Insufficient

`main` is a **moving ref**. Git tags can be moved if policy permits. Container tag `:latest` can point to any newer image; even `:1.4.2` can be overwritten if the registry allows tag overwrites.

For a recoverable release, track:

- **Full commit SHA**: source code built.
- **Pipeline run ID/build number**: where build/tests ran.
- **Immutable artifact identity**: container image **digest**, package checksum, or overwrite-protected artifact ID.
- **Build provenance**: configuration, toolchain, locked dependencies, SBOM/signature per policy.
- **Deployment manifest/config version**: non-sensitive variables, chart/manifest/IaC version.
- **Environment and timestamp**: staging/production, region/cluster/namespace.
- **Verification evidence**: tests, scans, health, SLOs, and approval decisions.

### 3.2. Sample Release Record

```yaml
release_id: "checkout-api-2026.12.15-042"
repository: "acme-lab/checkout-api"
source_commit: "<FULL_40_CHAR_GIT_SHA>"
pull_requests:
  - 142
build:
  pipeline_run: "<BITBUCKET_RUN_LINK>"
  build_number: 426
artifact:
  registry: "registry.example.invalid/checkout-api"
  digest: "sha256:<FULL_IMMUTABLE_DIGEST>"
  signature_verified: "<TRUE_OR_FALSE_WITH_EVIDENCE>"
config:
  revision: "<CONFIG_OR_GITOPS_COMMIT_SHA>"
  schema_compatibility: "<VERIFIED_RANGE_OR_NOT_TESTED>"
deployment:
  environment: "production"
  region: "<APPROVED_REGION>"
  started_at_utc: "<ISO8601>"
  completed_at_utc: "<ISO8601_OR_NULL>"
approval:
  ticket: "REL-042"
  actor: "<AUTHORIZED_ID>"
  decision: "<APPROVED_OR_REJECTED>"
verification:
  health: "<RESULT>"
  error_rate: "<OBSERVED_VALUE_AND_WINDOW>"
  latency_p95: "<OBSERVED_VALUE_AND_WINDOW>"
  business_smoke: "<PASS_FAIL_OR_NOT_RUN>"
result: "<SUCCEEDED_FAILED_ROLLED_BACK_OR_UNKNOWN>"
```

This is a **metadata template**, not a Bitbucket auto-generated standard schema. Fill `<...>` values from **trusted sources**; never store tokens, secrets, or customer data in release records.

### 3.3. Build Once, Promote the Same Artifact

A reliable model:

```text
Source SHA A
    |
    v
Build once + test + scan -> image digest D
    |
    +-> Deploy D to staging -> validate
    |
    +-> Promote the SAME digest D to production
    |
    +-> If needed, redeploy known-good digest D_previous
```

**Do not rebuild from an old Git commit during rollback when a valid immutable artifact already exists**, because rebuilding can pull newer packages/images, inject new secrets, or yield a different binary. If the old artifact is gone, recovery requires a **verified rebuild workflow**, never assuming byte-for-byte equivalence.

### 3.4. Criteria for Selecting a Known-Good Candidate

A release is a valid rollback candidate only when:

1. Its immutable artifact exists and can be pulled from a trusted registry/store.
2. Provenance/checksum/signature complies with policy.
3. It previously ran successfully with **runtime evidence**.
4. It is compatible with **current** database schema/data/configuration, or a safe transition plan exists.
5. No vulnerability/incident makes returning to that version dangerous.
6. Rollback can execute with currently available permissions, network paths, and tools.
7. A **verification plan** and post-rollback observation window are ready.

A build that "ran fine last month" is **not automatically** safe to roll back to today if migrations or API contracts changed.

## 4. Designing Runbooks: Who Decides What?

### 4.1. Roles

| Role | Primary Responsibility |
| --- | --- |
| **Incident commander / release owner** | Assess impact, choose mitigation strategy, coordinate communications. |
| **Application owner** | Identify known-good candidate, check API/DB compatibility and business impact. |
| **Platform/SRE** | Check deploy environment, runners/CI, registries, traffic, observability, and execute with proper rights. |
| **Database owner** | Assess migrations, data state, backup/restore, and recovery direction. |
| **Security** | Review permissions, secrets, supply chain, potential compromise of artifacts or runners. |
| **Reviewer/approver** | Approve changes per policy; never treat holding a token as approval. |

In small teams, one person may wear multiple hats, yet **approvers and execution evidence** must still meet policy.

### 4.2. Minimum Decision Gate

Before retrying/rolling back:

- Confirm affected **environment** and repository.
- Record **incident/ticket ID**, impact severity, and decision maker.
- Identify **currently running artifact** and **target artifact** by digest, not just tag.
- Record timestamp/SHA of the latest deployment.
- Check whether database/data contracts allow reverting.
- Confirm **backup/snapshot** availability per RPO if data alteration risks exist.
- Choose the exact **action** (retry, redeploy, rollback, or roll-forward).
- Lock **abort thresholds**, timeouts, monitored metrics, and observation duration.
- Verify deployment environment permissions and secrets; never use shared admin tokens.
- Ready update channels for developers, QA, product, and impacted users.

### 4.3. A Runbook Is Not Just One Button

A practical runbook must answer three questions:

**Before action:** "Which action is safe, who authorized it, and what evidence justifies the target artifact?"

**During action:** "Which step is running, is it idempotent, and which error signals a stop?"

**After action:** "Are users served normally again, and is evidence sufficient to close the incident?"

Never put destructive commands or unrestricted rollback scripts into a pipeline that any developer with Write access can trigger with production credentials.

## 5. Designing Bitbucket Pipelines for Retries and Rollbacks

### 5.1. Three Configuration Layers

In Bitbucket Cloud, teams typically separate:

1. **CI pipeline:** build/test/scan and publish immutable artifacts.
2. **Promotion pipeline:** take verified artifacts and deploy across environments via permissions and gates.
3. **Recovery pipeline:** validate incident, target release, and permissions, then execute **only** the approved action type.

You do not need three separate YAML files: Bitbucket Pipelines defines workflows in **`bitbucket-pipelines.yml`**. The separation is one of **process and responsibility**, not three files.

### 5.2. Deployment Environments in Bitbucket

For a deployment step, YAML declares the environment name:

```yaml
- step:
    name: Verify in staging
    deployment: staging
    script:
      - echo "Demo only - no real deployment command"
```

`deployment: staging` binds the step to the **deployment environment** so Bitbucket tracks it and applies environment features, variables, and policies/permissions according to workspace capabilities. It **does not deploy** an app on its own: the commands in `script` perform the real operation.

Standardize:

| Environment | Permissions and Data | Rules |
| --- | --- | --- |
| **Test / sandbox** | Synthetic data, restricted tokens | Use for retry trials and rollback rehearsals. |
| **Staging** | Production-like without unapproved sensitive data | Validate release candidates, DB/API compatibility, smoke tests. |
| **Production** | Real secrets and resources | Manual/approval gates per policy, deployment permissions, audit, observation windows. |

Depending on Bitbucket plan tier and configuration, **deployment restrictions/permissions**, authorized deployers, and approval requirements vary. Verify actual enforcement in your workspace rather than writing `deployment: production` and assuming everything is locked down.

### 5.3. YAML Example: Safe Recovery Rehearsal in Staging

The template below **only prints information and validates parameters**. It contains no commands modifying the target system, so it is **not a complete rollback tool**.

```yaml
image: alpine:3.20

pipelines:
  custom:
    recovery-rehearsal:
      - variables:
          - name: RELEASE_ID
            default: unset
            description: Approved immutable release identifier
          - name: INCIDENT_ID
            default: unset
            description: Incident or authorized change ticket

      - step:
          name: Validate recovery request
          script:
            - test "$RELEASE_ID" != "unset"
            - test "$INCIDENT_ID" != "unset"
            - echo "Validating non-secret release and incident identifiers"
            - echo "Pipeline source commit is $BITBUCKET_COMMIT"

      - step:
          name: Manual staging rehearsal
          deployment: staging
          trigger: manual
          script:
            - test "$RELEASE_ID" != "unset"
            - 'echo "REHEARSAL ONLY: inspect release record and target"'
            - echo "No environment was changed by this step"
```

Points to understand:

- `custom.recovery-rehearsal` is an **explicitly triggered** pipeline, not auto-triggered on pushes.
- Inputs `RELEASE_ID` and `INCIDENT_ID` support traceability and are **not secrets**.
- The first step validates inputs; **manual steps cannot lead a pipeline**.
- The second step marks `deployment: staging` and `trigger: manual` for an authorized person to continue.
- A successful run **only proves the demo ran**, performing no deploy and confirming no environment recovery.
- `BITBUCKET_COMMIT` is the SHA of the **pipeline/run source**, which is **not necessarily the commit of the target release** passed via `RELEASE_ID`.

In Bitbucket Cloud, custom pipeline variables are entered at run time and may appear in run context. **Never enter passwords, API tokens, SSH keys, or secrets** into those inputs; use secured deployment/repository variables per permissions.

### 5.4. Production Skeleton: Intentionally Failing Closed

In a real repo, deployment logic must be written and reviewed for the target platform. The skeleton below shows control placement **without pretending `echo` can roll back production**:

```yaml
pipelines:
  custom:
    rollback-production:
      - variables:
          - name: APPROVED_RELEASE
            default: unset
          - name: INCIDENT_ID
            default: unset

      - step:
          name: Preflight release and incident
          script:
            - test "$APPROVED_RELEASE" != "unset"
            - test "$INCIDENT_ID" != "unset"
            - echo "Preflight must validate the immutable release"
            - echo "Preflight must check compatibility and approval"
            - exit 1  # Remove only after implementing verified preflight

      - step:
          name: Approved production recovery
          deployment: production
          trigger: manual
          script:
            - echo "Production recovery commands are not provided"
            - exit 1  # Fail closed; never pretend rollback succeeded
```

**This skeleton intentionally fails (`exit 1`)**. It teaches that **preflight must succeed before the production step** and secrets/deployment permissions belong on the right step. **Do not** simply remove the two `exit 1` lines to turn this into a production workflow: first implement full manifest lookup, digest verification, DB checks, concurrency locking, permission policies, real deploy commands, health checks, and failure-stop rules.

### 5.5. Where to Place Secrets and Permissions

- **Repository/workspace variables**: shared data when scope is appropriate and low-privilege.
- **Deployment variables**: credentials/endpoints exclusive to staging or production; available only within matching deployment steps per config.
- **Secured variables**: reduce direct exposure in UI/logs, yet **do not replace** YAML review rules.
- **Deployment permissions**: restrict who/which branches can operate on an environment when available.
- **Runner policy**: never execute untrusted PR/fork code on runners with access to production.
- **Manual approval**: creates an intentional pause point; does not guarantee an independent approver unless permissions are configured.

**Never hardcode tokens in `bitbucket-pipelines.yml`**, never pass tokens in URLs/queries or logs, and never let a production secret run across all pull request builds/tests.

## 6. Designing Step or Full-Pipeline Reruns

### 6.1. What Does Rerun Mean in Bitbucket?

Bitbucket Pipelines provides UI/API flows to **rerun a pipeline** or **rerun a step** where supported. Exact eligibility depends on run state, step type, configuration, permissions, and artifact lifetimes.

Mandatory checks before any rerun:

1. Which pipeline/step is targeted? What are its link and UUID/run number?
2. Which **source commit SHA** did it run on?
3. Are the old scripts/YAML still accurate? Does rerunning re-resolve configuration, especially when using **shared pipeline imports** from an exporter branch?
4. Have **input variables**, deployment variables, or secrets changed?
5. Do input artifacts still exist with matching checksums/digests?
6. Are Docker base images and dependencies **pinned** to prevent pulling newer versions?
7. Are side-effect commands idempotent or might they duplicate/delete resources?
8. Where did the prior run stop? Were partial changes already applied to the environment?
9. Is the runner still online with registry/environment permissions?
10. Has a newer release already been deployed to the environment since that old run?

### 6.2. Rerunning CI Builds vs. Rerunning Deployments

| Rerun Type | Example | What Must Be Verified |
| --- | --- | --- |
| **Unit-test step** | Transient registry error fetching dependencies | Tests use the same source SHA, scripts, runtime, and test data; fresh evidence exists. |
| **Build step** | Image build failed due to network error | Base image/dependency pinning; new artifact is not conflated with an old artifact. |
| **Publish artifact** | Registry upload timed out | Does the artifact already exist? Does digest match? No unintended tag overwrite. |
| **Staging deploy** | Orchestrator API timed out | What was already applied? Is retrying idempotent? |
| **Production deploy** | Step failed after partial traffic shift | Must inspect runtime state/traffic/DB and consult release owner before retrying. |

**Never use a rerun button as a substitute for investigation.** If the root cause is defective code or DB incompatibility, running the exact same commands repeatedly will not restore service.

### 6.3. Note on Temporary Bitbucket Artifacts

Pipelines artifacts pass data between steps or allow downloading outputs within a **bounded retention lifecycle**. Per Atlassian documentation, artifacts shared across steps have a retention limit; long-waiting manual steps may fail once artifacts expire.

If rollback needs images/binaries from weeks ago:

- Do not rely on `dist/**` inside an old Pipelines run.
- Use a **managed registry or release store** with sufficient retention for recovery goals.
- Store digests/checksums and keep read/fetch permissions separate from artifact publish rights.
- Periodically **test retrieving** known-good artifacts (disaster recovery rehearsal).

### 6.4. Steps That Must Not Be Blindly Retried

- Database schema migrations, especially `DROP` or data rewrites.
- Payments, invoicing, email/SMS notifications, or real order creation.
- Config updates overwriting secrets/permissions.
- DNS/traffic shifts when the previous apply outcome is unknown.
- Cloud resource creation using random names per run.
- `terraform apply` against state that may have changed concurrently.

For such operations, **inspect actual state** and determine whether replay is safe; dedicated idempotency or reconciliation procedures may be required.

## 7. Rollback Is Not Simply "Deploy the Old Version"

### 7.1. Three Layers That May Need Reversion

**Application:** Containers/images/binaries and processes serving traffic.

**Config/infrastructure:** Feature flags, ConfigMaps, secret references, network/ingress, autoscaling, and IaC desired state.

**Data:** Database schemas, event formats, caches, message queues, and records written by the new release.

Reverting the application while ignoring the other two layers can leave the old version **unable to read new data** or connect to services.

### 7.2. Compatibility Is a Mandatory Criterion

| Change Just Deployed | Is the Old Version Safe to Run Again? | Required Action |
| --- | --- | --- |
| Validation fix, no schema change | Potentially, after regression/business risk check | Redeploy known-good artifact and smoke test. |
| Added nullable DB column, old code ignores it | Usually more compatible, still test | Check queries/ORM, writes, and backfill. |
| Dropped/renamed column used by old code | **High risk** | Do not blindly roll back app; needs compatible migration or roll-forward. |
| New version writes different event schema | Depends on consumers/backward compatibility | Check topic/event versions and older consumers. |
| Changed encryption/secrets/keys | Potentially incompatible | Check key rotation, encrypted data, and recovery path. |
| New version wrote orders/user data | Cannot arbitrarily "undo data" | Design approved business compensation/restore. |

### 7.3. The **Expand → Migrate → Contract** Database Pattern

To keep rollback feasible:

1. **Expand:** Add new schema elements without breaking old API/schema—e.g., nullable columns or new tables.
2. **Deploy compatible code:** New app version understands both old and new formats.
3. **Migrate/backfill:** Migrate data via checkpointed, re-runnable jobs.
4. **Observe:** Check consistency, errors, and downstream consumers.
5. **Contract:** Drop legacy schema only after old app instances are gone and the rollback window closes.

While in the **Expand** phase, reverting the app is far more feasible than after **Contract**. This is a **design strategy**, not a guarantee that every DB change is reversible.

### 7.4. Backup/Restore Is a Separate Decision

Restoring a database from backup can **lose valid transactions** committed after the snapshot. Evaluate:

- **RPO**: maximum acceptable data loss.
- **RTO**: target recovery time.
- In-flight transactions, replication, and data from external systems.
- Feasibility of **point-in-time recovery** if supported.
- Reconciliation/compensation plans for orders, payments, and events.

**Never bundle "app rollback" and "restore DB backup" into one Run button** without business confirmation. Many systems require preserving new data and deploying compatible code instead of rewinding the database.

## 8. Choosing the Right Recovery Strategy

### 8.1. Retry Same Artifact

Appropriate for transient deployment-tooling errors, such as an interrupted controller connection before apply completed. Steps:

1. Query current environment state.
2. Verify target release digest is unchanged.
3. Confirm the apply operation is **idempotent**.
4. Confirm no other deployment is modifying the environment.
5. Obtain owner approval for a bounded retry count.
6. Monitor results and health; stop if errors repeat.

If the application itself fails in business logic, retrying the same artifact is not a fix.

### 8.2. Rollback to Known-Good

Appropriate when the new build malfunctions, the previous artifact exists, and **compatibility with current data/config is verified**. Deploy the old artifact under a **new release record** without erasing incident history. Rollback should include **approval, runtime verification, and post-cutover observation**.

### 8.3. Roll-Forward

If the database already contracted so older code cannot run, or the root cause is a small fix that can be tested quickly, choose roll-forward after:

- Creating a PR/review through a controlled emergency flow.
- Building a new immutable artifact.
- Running minimum and relevant regression tests.
- Obtaining approval per incident policy.
- Deploying under close monitoring with a fallback plan if the fix also fails.

Never use the word "hotfix" as an excuse to skip mandatory tests or load credentials onto insecure runners.

### 8.4. Feature Flag or Traffic Switch

In some architectures, the lowest-risk action is **disabling the failing feature flag**, shifting traffic from **green back to blue**, or dialing a canary from 10% back to 0%, **with no rebuild needed**.

Prerequisites:

- Flags/traffic routes are version- and access-controlled.
- Both serving versions have sufficient capacity.
- Backward compatibility of DB and APIs has been verified.
- Traffic-switch procedures have metrics, timeouts, and reverse capability.
- Session/cache/consumer states are accounted for.

"Shifting traffic back" **does not guarantee** the old code resolves the outage if shared infrastructure or the database remains broken. Measure real health after shifting.

### 8.5. Decision Tree

```mermaid
flowchart TD
    A["Deployment failed or incident triggered"] --> B{"Was service runtime<br/>affected?"}
    B -- "No, transient transport error" --> C{"Idempotent apply?<br/>pinned digest?"}
    C -- "Yes" --> D["Bounded retry<br/>after preflight"]
    C -- "No" --> E["Inspect actual state;<br/>no blind rerun"]
    B -- "Yes" --> F{"Can flag/traffic switch<br/>safely mitigate impact?"}
    F -- "Yes" --> G["Disable flag / route back<br/>and verify"]
    F -- "No" --> H{"Known-good compatible with<br/>current DB/config/data?"}
    H -- "Yes" --> I["Rollback to verified artifact"]
    H -- "No" --> J["Roll-forward / data handling<br/>with approval"]
    D --> K["Health + SLO + business checks"]
    G --> K
    I --> K
    J --> K
    E --> K
```

No single answer fits all systems. Decisions balance recovery time, data risk, user impact, technical evidence, and safety policy.

## 9. Verified Deployment Workflow: Gates and Stop Conditions

### 9.1. Gate 0 — Recognize Incident and Freeze Change Scope

Before recovery actions:

1. Create or update the **incident record** and assign an owner.
2. Isolate affected environment/region/namespace/service.
3. Check how many other deployments are running against the same environment.
4. Record pre-incident baselines: error rate, latency, traffic, pod/instance status, and business KPIs.
5. Identify the exact running deployment by **artifact digest** and config revision.
6. If needed, **pause parallel deployments** via approved process to keep the environment from drifting further; do not blindly kill jobs you do not understand.

Read-only status checks differ from side-effecting freeze/stop actions. Authority to halt deployments must be clearly assigned.

### 9.2. Gate 1 — Verify Target Deployment Version

For `CURRENT_RELEASE` and `TARGET_RELEASE`:

```text
current:
  release_id: R-102
  source_sha: B
  artifact_digest: sha256:bbb...
  config_version: C-12

candidate:
  release_id: R-101
  source_sha: A
  artifact_digest: sha256:aaa...
  config_version: C-11

checks:
  artifact_exists: true
  digest_verified: true
  provenance_valid: true
  compatible_with_current_database: needs_evidence
  production_approval: pending
```

Above is a **hypothetical status template**. Because `compatible_with_current_database` lacks evidence and `production_approval` is still pending, **you must not declare rollback safe**.

Pre-advance checklist:

- SHA, digest, and release ID come from controlled sources, not unvalidated user strings.
- Registry/storage still serves exact artifact bytes, never substituting mutable tags.
- Artifact passed scans/signatures/provenance per policy.
- Corresponding manifest/config version and environment exist.
- DB migration compatibility confirmed by responsible owner.
- Side-effecting steps are known with mid-way failure compensation planned.

### 9.3. Gate 2 — Risk-Tiered Approval

Not every task needs identical approval levels:

| Operation | Reference Rule |
| --- | --- |
| Rerun unit tests in sandbox | Developer/QA authorized; no production credentials needed. |
| Redeploy staging | Staging permissions, verify exact target release and environment. |
| Shift canary traffic | Release owner or on-call authorized per runbook, monitor SLOs. |
| Rollback production | Incident decision + deployment permission holder + compatibility check; audited. |
| Restore database snapshot | Separate data procedure with DBA/business owner; RPO/RTO checks. |
| Modify production IAM/firewall/secrets | Infrastructure/security change approval; never bundle blindly into app rollback. |

A manual step in Bitbucket provides a **pause point**, yet must pair with **deployment permissions**, role design, branch restrictions, and approval workflows for real enforcement.

### 9.4. Gate 3 — Desired-State Execution

A reliable deploy tool exhibits:

- Explicit **artifact digest**, config/version, and environment inputs.
- Ability to **read current state** before modifying.
- Recording **operation IDs**/idempotency keys to verify what was applied.
- Applying changes **declaratively** or via idempotent operations.
- Stopping on timeout or auth failures; no unbounded retries.
- Logging partial outcomes accurately; never masking errors with `|| true` or unguarded `continue-on-error`.
- Never running destructive DB migrations by default on every rollback.
- Strategy preventing **overlapping releases in the same environment**.

**Pseudocode** example (not a built-in Bitbucket tool):

```text
request = validate(
  incident_id,
  environment,
  target_release_id,
  approved_operation
)

assert request.is_authorized
assert artifact_registry.verify_digest(request.target.digest)
assert release_record.verify_provenance(request.target)
assert database_policy.is_compatible(request.target)

with deployment_lock(environment):
    current = environment.read_actual_state()
    if current.digest == request.target.digest:
        record("NO_CHANGE_ALREADY_AT_TARGET")
    else:
        apply_approved_strategy(request.target)
        wait_for_rollout_with_timeout()
        verify_health_and_business_signals()

record_actor_ticket_before_after_and_results()
```

In a real implementation, `deployment_lock`, `verify_digest`, `is_compatible`, and `apply_approved_strategy` must be built and tested. These are **not built-in APIs** in Bitbucket.

### 9.5. Gate 4 — Runtime Verification Beyond CI Status

| Evidence | Example Checks | Limitations |
| --- | --- | --- |
| **Pipeline status** | Deploy step exited with code 0 | Does not prove service health or valid transactions. |
| **Release inventory** | All instances/pods run exact digest and config | Does not prove business logic. |
| **Readiness/liveness** | Endpoints/probes respond healthy | May miss checkout/business flows. |
| **Error rate** | HTTP 5xx over monitoring window vs. baseline | Needs real traffic or reliable sample size. |
| **Latency** | Critical API p95/p99 | Load-dependent; compare like-for-like windows. |
| **Business smoke** | Synthetic order in sandbox or controlled prod probe | Must never generate real billable transactions. |
| **Database/data integrity** | No failed migrations, mismatches, abnormal backlog | Usually needs DBA/owner validation. |
| **External dependencies** | Queues/consumers/third-party downstreams healthy | One green component does not guarantee end-to-end flow. |

**Never cite missing data as "0 errors".** With zero traffic, error rates are meaningless; use synthetic probes or state explicitly "insufficient traffic to conclude".

### 9.6. Gate 5 — Post-Action Observation

After applying the target, continue observing for a **predefined window**. Sandbox example:

```text
T0       : deploy/switch completed
T0–5m    : readiness, pod restarts, critical endpoints
T0–15m   : error rate, p95 latency, queue lag, DB errors
T0–30m   : business smoke and load shifts after warm-up
After    : decide CLOSE / OBSERVE / ESCALATE / APPLY_NEXT_ACTION
```

This is an **illustrative framework**, not a universal SLA. Low-traffic systems may lack enough signal in 30 minutes; real-time systems may require much faster action.

## 10. Using Kubernetes or GitOps: Platform-Specific Examples

A Bitbucket deployment pipeline can invoke Kubernetes CLI, Helm, GitOps controllers, or cloud tools. The examples below illustrate **what must be verified**, without assuming every team uses Kubernetes.

### 10.1. Observing Kubernetes State Before Changing Anything

**Read-only** commands using `kubectl` and scoped sandbox kubeconfig:

```bash
kubectl config current-context
kubectl get deployment checkout-api -n staging -o wide
kubectl rollout history deployment/checkout-api -n staging
kubectl rollout status deployment/checkout-api -n staging --timeout=120s
kubectl get pods -n staging -l app=checkout-api -o wide
```

Before running in real environments, verify **cluster context and namespace**. Wrong context is a classic cause of severe outages. `rollout status` reports Kubernetes rollout state only—it does not replace business smoke tests or error-rate checks.

### 10.2. Rollback by Deployment Revision

Kubernetes reference syntax:

```bash
# ILLUSTRATIVE MUTATING COMMAND ONLY — DO NOT RUN BLINDLY:
kubectl rollout undo deployment/checkout-api \
  -n staging --to-revision=<APPROVED_REVISION>
```

Before running this:

- Inspect `rollout history` and template details of that revision.
- Verify the revision matches a **known-good artifact digest/config**.
- Confirm data/schema remain compatible.
- Hold approval and exclusive deployment coordination.
- After undo, check pod states, running image digests, traffic, health, and business flows.

**Limitations:** Kubernetes Deployment revision history may be capped or omit external configs; `rollout undo` **does not roll back databases**. If a GitOps controller continuously reconciles newer desired state, it can **overwrite a manual undo**. Coordinate with the GitOps configuration source.

### 10.3. Deploying Artifact Digests Instead of Mutable Tags

Platforms support referencing containers by digest:

```text
registry.example.invalid/checkout-api@sha256:<APPROVED_DIGEST>
```

When rolling back, the release orchestrator should specify **this digest**, not `checkout-api:latest` or `checkout-api:previous` if tags are mutable.

With Helm, lock both chart version **and** image digest alongside matching values/configs. With PaaS release IDs, verify which exact artifact/config the release ID points to.

### 10.4. GitOps: Reverting Desired State Without Confusing It with Code Revert

In GitOps, the deployment manifest repository holds desired state:

```yaml
# Abbreviated image version example; not a complete Kubernetes schema.
service: checkout-api
environment: production
image: registry.example.invalid/checkout-api@sha256:<APPROVED_DIGEST>
config_revision: "<APPROVED_CONFIG_SHA>"
```

Workflow:

1. Create the GitOps manifest update in a protected repository.
2. PR/approval confirms known-good digest and DB compatibility.
3. Merge per permissions so the controller reconciles the **approved desired state**.
4. Watch controller sync and runtime rollout.
5. Verify health/business metrics rather than stopping at Git merge status.

During incidents needing rapid change, an organization-defined emergency flow may apply; maintain audit/ownership and avoid direct out-of-band edits without accounting for controller reconciliation.

### 10.5. VMs, Serverless, or PaaS

Without Kubernetes, the same principles hold:

- **VMs:** Deploy verified binaries, manage service lifecycle and configs; check which hosts still run older versions.
- **Serverless:** Pin immutable versions/aliases, monitor traffic splits and cold-start latency.
- **PaaS:** Use verified release/slug/package versions; verify config vars and database add-ons.
- **CDN/frontend:** Roll back versioned static assets and purge caches narrowly; ensure API version compatibility.

Never copy `kubectl rollout undo` onto PaaS/VM platforms that lack Kubernetes semantics.

## 11. Preventing Duplicate Deployments, Race Conditions, and Webhook Loops

### 11.1. Overlapping Deployment Commands

Suppose:

```text
T1: R-102 fails -> on-call initiates rollback to R-101.
T2: A scheduled pipeline still deploys R-103 to production.
T3: A webhook retry causes a bot to request deploying R-102 again.
T4: Commands interleave, leaving environment state unknown.
```

The hazard goes beyond "two green pipelines". It can yield mixed state: some pods running R-101, some R-103, altered schema/traffic, and release records out of sync with reality.

### 11.2. Identifying Recovery Operations

A business operation key may combine:

```text
environment_id
+ service_id
+ requested_target_artifact_digest
+ operation_type
+ incident_or_change_id
```

Implications:

- Receiving the same request twice via webhook/retry **does not spawn two separate deployments**.
- Two distinct valid owner requests must still be ordered properly.
- If live state already matches target digest, tooling can return **already at target** after checking runtime.
- A roll-forward and a rollback must never run **concurrently** merely because their keys differ.

**Deduplication (idempotency) differs from exclusive environment locking (serialization).** Deduplicating identical requests does not stop two **different** releases from racing.

### 11.3. What Needs Locking

| Object | Example | How to Manage |
| --- | --- | --- |
| **Environment** | Production cluster/service | Serialize deploy operations or environment lock. |
| **Release artifact** | Digest R-101/R-102 | Verify immutability and registry access. |
| **DB migration** | Schema version 25→26 | Migration lock, backward compatibility, and backup/restore plan. |
| **Traffic routing** | Blue/green switch | Single control plane and route versioning. |
| **Webhook/job** | PR merged / pipeline rerun | Correlation ID, dedup, ACK after durable enqueue. |
| **GitOps manifest** | Desired state commit | PR/merge controls, state reconciliation, avoid parallel edits. |

Even when deploy tools include **built-in deployment concurrency control**, verify it locks the **right environment** and no out-of-band script/API bypasses it.

### 11.4. Webhooks Are Not Successful-Deployment Signals

Bitbucket webhooks can report:

- `repo:push`: Git ref updated.
- `pullrequest:fulfilled`: PR merged.
- `repo:commit_status_updated`: build/commit status updated.

**None of these events prove application runtime recovered.** If a webhook triggers release automation, the receiver must verify HMAC/secret, repository allowlist, commit SHA, policy, and idempotency. Ensure one merge action does not simultaneously trigger a PR webhook and a push pipeline that **launch two deployments** for the same artifact.

### 11.5. Avoid Building Auto-Rollback Loops

If automation combines "error rate spikes → rollback" with "old artifact also shows elevated errors → roll forward again" without guards, the system can **flip-flop** endlessly.

Include:

- Cooldown/circuit breaker and max state-transition cap.
- Alerting the release owner if both known-good and current fail.
- Reliable metric thresholds with minimum traffic and observation windows.
- Distinguishing code defects from shared infra/DB outages.
- Stop conditions, freezes, and escalation paths.
- Full transition logs without deleting failed history.

## 12. Security and Audit Evidence for Recovery

### 12.1. Separating Build, Approve, and Deploy Duties

| Component | Recommended Permissions |
| --- | --- |
| Developer/CI job | Build/test and publish artifacts to registry within narrow scope. |
| QA/staging automation | Read artifacts and deploy to staging; no production tokens needed. |
| Release approver | Inspect evidence and approve target release/environment. |
| Production deploy identity | Only enough permissions to apply changes to approved services/environments. |
| Audit collector | Read deployments/runs/statuses; no edit rights or deploy secrets. |
| Security/on-call | Investigate incidents and revoke credentials per runbook with audit. |

Never use a single **workspace admin token** to build, approve, deploy, and audit the entire pipeline.

### 12.2. Protecting Pipeline YAML

Because `bitbucket-pipelines.yml` defines commands executed in privileged contexts:

1. Manage via PRs with proper reviewers.
2. Enforce branch restrictions and merge checks on release branches.
3. Inspect changes to `image`, `pipe`, `script`, `runs-on`, `deployment`, and secret usage.
4. Pin images/tools by version or digest per supply-chain policy.
5. Never allow untrusted fork code to read production secured variables.
6. Control who can **Run custom pipelines** or **rerun deployment steps** on sensitive environments.
7. Remember that anyone permitted to edit YAML could alter script behavior before an approver clicks run; inspect the **exact commit/config of the running pipeline**.

### 12.3. Never Expose Secrets During Debugging

Keep out of logs:

- `Authorization: Bearer ...`, API tokens, private keys, or secret values.
- Full environment dumps when secured variables are present.
- Kubeconfigs, cloud credentials, registry passwords.
- Real user data, database snapshots, payment payloads.
- Signed webhook payloads carrying sensitive fields.

If sharing run logs with QA/reviewers, share only **redacted excerpts**, linking to the permission-protected original. Bitbucket masked variables reduce display exposure, not substitute for access control and script review.

### 12.4. What Must a Release Audit Record Contain?

```text
Incident/change ticket:
Who requested:
Who approved:
Operation: RETRY / REDEPLOY / ROLLBACK / ROLL_FORWARD
Environment / service / region:
Previous release ID + digest:
Target release ID + digest:
Source commit + build run:
Approved configuration revision:
Pipeline run + deployment step link:
Time started/completed (UTC):
Database compatibility assessment:
Health + SLO evidence before/after:
Business smoke checks:
Decision and follow-up owner:
```

**Record failures and rollbacks** instead of editing history or overwriting prior release records. These logs support postmortems, audits, rollback rehearsals, and supply-chain traceability.

## 13. Case Study: `checkout-api` Deployed Green Yet Error Rate Spikes

### 13.1. Context

The Checkout team runs:

```text
Workspace:     acme-lab
Repository:    checkout-api
Main branch:   main
Environment:   production
Release R-101: source SHA A, image digest D-101, known-good
Release R-102: source SHA B, image digest D-102, just deployed
CI:            Bitbucket Pipelines on merged commits
Deployment:    via release orchestrator with production permissions
```

PR `PAY-142` changed quantity validation, passed code review and build checks. R-102 finished deploying at 09:00 UTC with step status **Successful**. Five minutes later, monitoring reports:

| Metric | Before R-102 | After R-102 | Assessment |
| --- | --- | --- | --- |
| Checkout HTTP 5xx | 0.2% | 4.8% | Exceeds hypothetical 2% alert threshold. |
| p95 latency | 220 ms | 1,400 ms | Significant service degradation. |
| Pod readiness | 100% | 100% | **Missed the business logic bug.** |
| Simulated checkout | Pass | Fails on valid quantity flow | Business smoke caught the bug. |
| Build pipeline | Successful | Successful | **Does not prove runtime health.** |

**All figures above are hypothetical.** This case shows why a green deployment step or 100% readiness is never enough to close an incident.

### 13.2. Minutes 0–5: Detect and Freeze Other Changes

On-call:

1. Opens incident `INC-2026-042` and notifies the release owner.
2. Records running release R-102, digest D-102, config revision, and traffic-shift time.
3. Compares before/after metrics over a representative traffic window.
4. Checks for concurrent rollouts, feature flag changes, or DB migrations.
5. Under granted authority, requests **pausing parallel deployments** during evaluation.
6. Does not click rerun on R-102 because there is no sign of a network glitch—the error happens **while the app is already serving traffic**.

### 13.3. Minutes 5–10: Select Action

The team finds:

- R-102 ran no destructive or schema-altering migrations.
- R-101's digest remains in the registry, scanned and previously stable.
- Current config remains compatible with R-101, backed by compatibility tests and application owner sign-off.
- No irreversible stateful transformation occurred that R-101 cannot read.
- A traffic-switch/rollback runbook has already been rehearsed in staging.

Thus **rolling back to R-101 is appropriate**, provided it is approved and target digest is recorded. If any condition above failed, the choice would shift to disabling a feature flag or rolling forward—**never blindly rolling back to R-101**.

### 13.4. Minutes 10–15: Execute Controlled Rollback

A **hypothetical** production operation is structured as:

```text
OPERATION: ROLLBACK
INCIDENT: INC-2026-042
ENVIRONMENT: production
FROM_RELEASE: R-102 / D-102
TO_RELEASE:   R-101 / D-101
APPROVAL:     on-call release owner
PRECHECKS:    registry digest, config, DB compatibility, no concurrent deploy
EXECUTION:    approved deployment orchestration
POSTCHECKS:   rollout, actual digest, API, business smoke, SLO
```

The release orchestrator **reads state before applying** and locks the production environment. After applying, it verifies instances actually run **D-101**. This is descriptive metadata; `TO_RELEASE=R-101` in a ticket does not mean deployment is done.

### 13.5. Minutes 15–45: Confirm Recovery

Suppose 30 minutes of observation record:

| Post-Action Evidence | Hypothetical Result | What Can Be Concluded? |
| --- | --- | --- |
| 100% instances running D-101 | Yes | Target artifact applied across observed instances. |
| Checkout error rate | 0.3% | Sharp drop from 4.8%; compare to baseline/threshold. |
| p95 latency | 240 ms | Close to pre-incident 220 ms. |
| Simulated business smoke | Pass | Executed test flow passed; does not cover every user path. |
| Queue/DB errors | No abnormal spike in window | Additional compatibility evidence. |
| Customer incidents | Under reconciliation | **Does not automatically close all customer impacts.** |

Only when data meets policy and the incident owner approves is it marked **recovered**. Archive impact, timeline, hypothesized root cause, and follow-up actions.

### 13.6. Post-Incident: Prevent Recurrence

- Add regression tests covering the quantity contract seen in production.
- Add business smoke tests post-staging and post-production.
- Open a fix PR with appropriate reviewers.
- Revisit alert thresholds and release gates.
- Verify dashboards display release markers.
- Rehearse rollbacks regularly so D-101 or equivalent releases remain retrievable.
- Monitor artifact security and restrict registry write permissions.

Do not erase R-102's history or treat rollback as "never deployed". R-102 impacted users and must stay in the audit trail.

### 13.7. Counter-Example: Dangerous Rollback Due to Migration

Another release R-103 dropped column `orders.legacy_status` and changed Kafka payloads. R-101 still depends on that column; even though R-101's digest sits in the registry, reverting to R-101 will cause severe failures.

**Decision:** Never run a blind app rollback. DBA/app owners choose one of:

- Roll-forward a new fixed release targeting the current schema.
- Introduce a tested compatibility shim/schema expansion.
- Disable the failing feature.
- Perform controlled data recovery if allowed under RPO/RTO, accounting for valid transactions and downstream dependencies.

The key is **verifying compatibility with current data state**, never picking a release solely because history marks it `Successful`.

## 14. Runbook for Handling Failures During Rerun or Rollback

### 14.1. Step 1 — Identify the Exact Failure Type

Look at reality:

- Pipeline **did not finish** and produced no artifact?
- Artifact built, yet **publish failed**?
- Deployment API returned 5xx during apply?
- Deployment step green, yet **application failing**?
- App healthy, yet **data corrupted/wrong**?
- An external system started failing right after deploy?

Never apply the same action across every case.

### 14.2. Step 2 — Read Release Records and Actual State

Record:

```text
Incident ID:
Environment / region:
Current running artifact digest:
Previous known-good release:
CI source commit / pipeline run:
Deployment run / operation ID:
Current config / feature flags:
Database schema and migration status:
Recent deployment/traffic changes:
Current error rate, p95, business smoke:
Approver and authorization:
```

Without **current actual digest** or DB compatibility data, you lack sufficient basis to select a safe rollback target.

### 14.3. Step 3 — Classify via Decision Tree

```mermaid
flowchart TD
    A["Run/deploy failed or system degraded"] --> B{"Runtime failure<br/>impacting users?"}
    B -- "No" --> C{"Prior side effects<br/>known and idempotent?"}
    C -- "Yes" --> D["Bounded retry,<br/>exact digest"]
    C -- "No" --> E["Inspect actual state,<br/>reconcile and approve"]
    B -- "Yes" --> F{"Can feature flag or<br/>traffic switch mitigate?"}
    F -- "Yes" --> G["Apply per runbook<br/>and watch SLOs"]
    F -- "No" --> H{"Known-good compatible with<br/>current data/config?"}
    H -- "Yes" --> I["Approved rollback<br/>to immutable artifact"]
    H -- "No" --> J["Roll-forward or specialized<br/>data recovery"]
    D --> K["Runtime verification<br/>+ audit"]
    E --> K
    G --> K
    I --> K
    J --> K
```

### 14.4. Common Failures Table

| Symptom | Possible Cause | What to Do | What NOT to Do |
| --- | --- | --- | --- |
| Rerun build yields different binary | Unpinned base image/dependencies, changed environment | Use registry digests and verify provenance. | Call every output from one SHA identical. |
| Rerun cannot find `dist/**` | Pipelines artifact expired | Pull known-good from release registry with retention. | Assume temp artifacts live forever. |
| Rerun deploy creates extra resources | Non-idempotent command | Read actual state, use operation keys, reconcile. | Retry endlessly on HTTP timeout. |
| Rerun pulls newer SHA | Ran `main` instead of target revision/release | Pin SHA/digest separately and verify run. | Use branch name as artifact identity. |
| Deploy green yet HTTP 500 rises | App/config bug, missing health check | Compare metrics; rollback/flag/roll-forward per assessment. | Rerun old deploy just because it was "green". |
| App still fails after rollback | Current DB/schema/config incompatible | Check compatibility and data recovery options. | Blindly restore DB or flip-flop. |
| Rollback collides with new deploy | Concurrent operations on same environment | Environment lock/serialization, verify actual state. | Let two releases race just because run IDs differ. |
| Runner offline, deploy won't start | Runner/labels/network unavailable | Investigate CI runner, restore or use approved pool. | Strip security labels to run prod on random hosts. |
| Token rejected | Expired credential / wrong scope / deployment permission | Fix properly scoped identity. | Widen admin tokens and print them to logs. |
| Registry tag changed | Mutable tag, digest not stored | Check release record and verify sha256 digest. | Deploy `:latest` as known-good. |
| Kubernetes undo reverted by GitOps | Controller reconciles newer desired state | Update protected GitOps source; coordinate with controller. | Loop `rollout undo` infinitely. |
| Blue/green switch breaks sessions | Session/state incompatible across versions | Inspect session store/API contract; watch traffic and errors. | Rely only on readiness probes. |
| Canary has too little traffic to show errors | Sample too small or unrepresentative | Increase tests/synthetic probes per policy; extend observation. | Claim 0% errors with no data. |
| Git reverted yet production unchanged | No deploy/sync ran or old artifact still running | Check pipeline, controller, and runtime digest. | Equate Git revert = runtime rollback. |
| Pipeline passes yet merge check blocks | Different SHA/check, missing required approvals | Check PR and policy on exact revision. | Disable required checks to ship. |
| Webhook triggers rollback twice | Duplicate retry/event, non-idempotent | Dedup, operation ID, serialize per environment. | Remove webhook signing for "convenience". |
| Partial data migration | Job failed mid-way, unclear checkpoint | DBA reconciles data and decides roll-forward/restore. | Rerun migration script from scratch blindly. |
| Recovery script prints token | Debug mode / echo env | Revoke/rotate secret per incident process; restrict bad logs. | Treat log masking as absolute protection. |
| Health passes yet order flow fails | Probes do not cover business paths | Add controlled business smoke tests. | Close incident on green status alone. |
| Manual gate not enforced | User permissions too broad / misconfigured | Audit real deployment restrictions. | Trust `trigger: manual` alone for separation of duties. |

### 14.5. Phase-by-Phase Runbook

**Phase A — Preflight:** Read actual state, verify artifact/config/DB, check concurrency, permissions, and approvals; if anything is missing, **STOP**.

**Phase B — Action:** Execute one operation with explicit target and operation ID, logging progress; never start conflicting tasks on the same environment.

**Phase C — Verify:** Check real source/target digest, rollout status, error rate, latency, business smoke, and queue/data health across an appropriate window.

**Phase D — Decide:** If criteria pass, update incident/release records. If not, stop per policy, notify the owner, and choose a **re-evaluated** next action—avoiding retry or rollback loops.

### 14.6. When to Stop Instead of Retrying Further

Stop or escalate to the incident commander/owner when:

- Target artifact digest/provenance cannot be verified.
- Data/schema are incompatible without a recovery plan.
- Actual running runtime state cannot be determined.
- Another deployment has altered the environment.
- Deployment permissions/secrets fail authentication.
- Metrics degrade post-action past abort thresholds.
- Observability is insufficient to confirm recovery.
- Signs indicate code/runner/registry compromise.
- RPO/RTO or financial transactions require business owner decisions.

**Lacking production permission is not a bug to "work around".** It is an intentional safety stop preventing larger outages.

## 15. Approved Rollback Plan Template

### 15.1. Template for Tickets or Release Records

```markdown
## Recovery request

- Incident/change ID: ...
- Service / environment / region: ...
- Requested action: RETRY / REDEPLOY / ROLLBACK / ROLL_FORWARD
- Impact and reason: ...
- Current release ID / artifact digest: ...
- Target release ID / artifact digest: ...
- Repository / source SHA / build run: ...
- Target configuration revision: ...
- Database schema and data compatibility evidence: ...
- Backup/restore assessment (if applicable): ...
- Deployment operator / approval authority: ...

## Execution gate

- Target artifact exists and digest verified: YES / NO / UNKNOWN
- No conflicting deployment operation: YES / NO / UNKNOWN
- Permissions and secrets valid: YES / NO / UNKNOWN
- Preflight and staging rehearsal passed: YES / NO / UNKNOWN
- Business owner/DBA approval if required: YES / NO / UNKNOWN
- Go / No-go decision with timestamp: ...

## Verification

- Actual runtime artifact digest: ...
- Health checks: ...
- Error rate and p95 window: ...
- Business smoke result: ...
- Data integrity and downstream health: ...
- Observation period: ...
- Owner decision: RECOVERED / OBSERVING / ESCALATED
- Audit links: ...
```

**Never replace UNKNOWN with YES for convenience.** Verification items need evidence links and accountable owners. For multi-region systems, track each region/cluster separately.

### 15.2. Separating Deployment Commands from Verification

A workflow should isolate clear phases:

| Phase | Side Effects? | Permissions |
| --- | --- | --- |
| Read release manifest and verify digest | No (read-only) | Registry/release record read. |
| Check actual environment/DB compatibility | Mostly read-only | Monitoring, deploy inspect, DB metadata. |
| Acquire deployment lock | Metadata side effects possible | Release orchestrator/service identity. |
| Apply target release | **Yes** | Deployment write in permitted environment. |
| Verify actual state and health | No, except authorized synthetic probes | Read metrics/runtime. |
| Finalize audit/lock | Side effects in release records | CI/release audit writer. |

This separation clarifies **which block is safe to retry** and which needs human inspection before retrying. One giant monolithic script makes it hard to stop cleanly or prove how far execution got after a timeout.

### 15.3. Sample Go / No-Go Criteria

Hypothetical policy example:

- **GO** when target release digest is verified, DB compatible, owner approved, no conflicting operations exist, and monitoring channels are healthy.
- **NO-GO** when data remains incompatible, registry lacks the artifact, tokens lack permissions, or no stop plan exists.
- **ABORT/ESCALATE** if error rate stays above threshold post-cutover, latency worsens noticeably vs. baseline, or business smoke fails.
- **RECOVERED** only when health, SLO, business, and data criteria pass across the appropriate window.

Never use `pipeline.state = SUCCESSFUL` as the sole criterion for GO or RECOVERED.

## 16. Hands-On Lab: Rehearsing Retries and Rollbacks in Sandbox

**Context:** Hypothetical workspace `devops-lab`, repository `checkout-recovery-practice`, environment `staging`, and two demo builds `R-001`, `R-002`. Each has a **hypothetical artifact** with checksum/digest in release records. Learners do not need production rights; without a live sandbox, complete as a **simulation and record-analysis exercise**.

**Objective:** Distinguish rerun/rollback decisions, design fail-closed pipelines, verify runtime, and write evidence-backed reports.

### Part A — Reading and Classifying Release Records

Instructor provides illustrative data:

```text
R-001:
  source_sha = aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa
  artifact_digest = sha256:<DIGEST_R001>
  config = C-01
  database_compatibility = schema_version 4..5
  staging_verification = PASS at T1

R-002:
  source_sha = bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb
  artifact_digest = sha256:<DIGEST_R002>
  config = C-02
  database_compatibility = schema_version 5 only
  staging_verification = FAILED at T2

current staging DB:
  schema_version = 5
```

Learners:

1. Identify which artifact is running and which passed tests earlier.
2. Explain why SHA, tag, and digest differ.
3. Determine whether R-001 is a rollback candidate **based on the hypothetical data**.
4. List missing evidence: registry availability, signatures, current config, DB writes, and owner approval.
5. Do not infer from `staging_verification = PASS at T1` that R-001 is guaranteed safe at T2.

### Part B — Designing a Rehearsal Pipeline

1. Author `bitbucket-pipelines.yml` based on **`custom.recovery-rehearsal` from Section 5**.
2. Supply mock `RELEASE_ID` and `INCIDENT_ID`, using no tokens.
3. First step verifies both parameters are present.
4. Second step sets `deployment: staging` and `trigger: manual`.
5. Print **simulation** messages only—no `kubectl apply`, `helm rollback`, or cloud API writes.
6. Commit to a lab branch and open a PR for YAML review.
7. If permitted, run the pipeline in sandbox and record build number/SHA/logs.
8. Accurately conclude the job ran a **rehearsal**, without redeploying any real system.

### Part C — Testing Parameter Failures

With `RELEASE_ID=unset` or `INCIDENT_ID=unset`:

- Predict the preflight step will **fail** at the `test` command.
- Confirm the manual step **cannot** become a shortcut bypassing preflight.
- Explain why `default: unset` establishes a safer fail-closed state than defaulting to a production release.
- Explain why an `APPROVED_RELEASE` input must never accept unvalidated shell commands or arbitrary URLs.

### Part D — Read-Only Deployment Status

If the sandbox includes Kubernetes with **read-only** access:

```bash
kubectl config current-context
kubectl get deployment checkout-api -n staging -o wide
kubectl rollout history deployment/checkout-api -n staging
kubectl get pods -n staging -l app=checkout-api -o wide
```

Record the running version, known revisions, and verification output. **Do not run `kubectl rollout undo` in the lab without explicit approval from the instructor/environment owner.**

Without a cluster, use the model:

```text
Staging desired: R-002
Staging actual: R-002
Health: failed
Recovery target: R-001 (candidate)
Approval: pending
```

Learners issue a **NO-GO** decision citing missing approvals and live verification, then explain what evidence is needed to flip to GO.

### Part E — Explaining Reruns

Instructor gives scenarios:

1. A build step for R-002 fails on registry timeout, **not yet deployed**.
2. A deploy step for R-002 times out, though pods are partially running R-002.
3. R-002 completes yet business smoke fails.
4. R-002 migrated the DB dropping a column needed by R-001.
5. An old pipeline needs `dist/**`, yet the run's artifacts expired.

For each case, select **retry, inspect/reconcile, rollback, roll-forward, or stop/escalate**, with reasoning. No single `rerun pipeline` answer applies everywhere.

### Part F — Writing a Post-Verification Plan

Draft a plan covering:

- **Before:** current/target artifact digests, approver, data compatibility, traffic baseline.
- **During:** environment, operation ID, lock, timeout, audit.
- **After:** actual digest, rollout progress, error rate, p95, API tests, business smoke, data health.
- **No-go/abort:** conditions to stop or escalate.
- **Recovery declared:** concrete criteria, observation window, and sign-off owner.

### Part G — Comparing Valid Rollback vs. Insufficient Evidence

| Scenario | Execute? | Why |
| --- | --- | --- |
| Valid target digest, data compatible, proper permissions, approver signed, staging rehearsal passed | Yes, per runbook and monitoring | Baseline gates met; runtime monitoring still mandatory. |
| Only tag `:stable` known, no digest | **No** | Tags can move and do not prove target artifact. |
| Artifact exists, yet DB contracted incompatibly | **No blind app rollback** | May need roll-forward or compatibility shim. |
| No production runner online | Stop / investigate execution path | Do not run prod on general runners violating policy. |
| Deploy step returns Successful yet error rate rises | Not recovered | Job status does not replace operational evidence. |
| Duplicate webhook requests rollback twice | Do not run concurrently | Idempotency + environment serialization required. |

### Acceptance Criteria

| Criterion | Passing Evidence |
| --- | --- |
| **Distinguishing actions** | Explains differences among retry, redeploy, rollback, roll-forward, git revert. |
| **Known-good** | Picks candidate by digest and compatibility, not just `main`/tags. |
| **Preflight** | Includes approvals, checks, current actual state, and no-go conditions. |
| **Pipelines** | Custom YAML validates before manual staging step, no production mutation. |
| **Idempotency** | Explains difference between retrying same request and overlapping releases. |
| **Data** | Assesses schema/backward compatibility and restore risks. |
| **Post-verification** | Covers runtime digest, SLOs, health, business smoke, and observation window. |
| **Security** | Leaks no secrets; uses no out-of-scope runners/permissions. |
| **Honesty** | Separates demo/simulation from real deployment outcomes. |

## 17. Pre-, During-, and Post-Recovery Checklist

### 17.1. Before Running

- [ ] Incident/change ID and owner assigned?
- [ ] Confirmed exact workspace, repository, service, region, and environment?
- [ ] Recorded **actually running** release/digest/config, not just branch name?
- [ ] Identified **action type**: retry, redeploy, rollback, roll-forward, feature flag, or traffic switch?
- [ ] If rerunning, assessed script side effects and partially applied state?
- [ ] If rolling back, verified known-good artifact exists and **digest verified**?
- [ ] Cross-checked source SHA, build run, and artifact provenance?
- [ ] Verified DB schema, data, event versions, config, and secret compatibility?
- [ ] Backup/restore impact assessed if data is affected?
- [ ] No other deployment operation competing for the environment?
- [ ] Pipeline YAML/runner/secret scopes reviewed and properly authorized?
- [ ] Production approval/permissions valid per policy?
- [ ] Stop, timeout, next-rollback, or escalation plan ready?
- [ ] Alerts, dashboards, and business smoke tests ready to measure post-action?

### 17.2. During Execution

- [ ] Verified `RELEASE_ID` resolves to the right immutable artifact?
- [ ] Lock/operation ID active against duplicate execution?
- [ ] No credentials/PII logged?
- [ ] No unapproved destructive DB migrations executed?
- [ ] Watching deploy runner, orchestrator, traffic, and health in real time?
- [ ] On failure, recorded **exact partial state applied**?
- [ ] No unbounded auto-retries or parallel conflicting deployments?
- [ ] Ready to stop/escalate if abort thresholds breach?

### 17.3. After Execution

- [ ] Actual instances/containers/functions running **target digest**?
- [ ] Config revision/feature flags/traffic routes match target?
- [ ] Database/schema and downstream consumers healthy?
- [ ] Health/readiness/liveness checks passing?
- [ ] Error rate and latency within thresholds over sufficient traffic window?
- [ ] Critical business smoke test ran cleanly with real verification?
- [ ] Bitbucket run/step status and audit links saved?
- [ ] Incident owner declared **RECOVERED**, continuing observation, or escalated?
- [ ] Timeline, impact, root cause/hypotheses, and follow-up actions documented?
- [ ] PR/tests/changes planned to prevent recurrence rather than rolling back and forgetting?

## 18. Self-Check Questions

**1. How does rerunning a pipeline differ from a production rollback?**  
Rerunning repeats pipeline/step execution; rollback aims to **restore runtime to a verified healthy state**, considering artifact/config/data compatibility and post-verification.

**2. Why does rerunning `main` not guarantee returning to a previous release?**  
`main` may have moved to a newer SHA; a fresh build does not necessarily match the old artifact. Use explicit release IDs and immutable digests.

**3. How do a commit SHA and an artifact digest differ?**  
Git SHA identifies source revision; digest identifies exact artifact bytes. Building from the same SHA can still produce different binaries if toolchains/dependencies change.

**4. Is tag `:stable` always safe for rollback?**  
No. Registry tags can be overwritten. Pull the artifact digest from a trusted release record and verify before use.

**5. Why not rely solely on pipeline status Successful?**  
A step may run cleanly while runtime has business logic, DB, or config defects. Health/SLO/business verification is required.

**6. When a deploy API times out, should you click Retry immediately?**  
No. First inspect partial state applied and confirm whether the action is idempotent, locked, and targeting the exact same digest.

**7. When can a known-good artifact no longer be rolled back to?**  
When the artifact is missing/unverified, current secrets/configs/DB/data are incompatible, or the old build carries critical security risk.

**8. Does `git revert` automatically switch production back to the old version?**  
No. It requires a corresponding pipeline/deployment/GitOps sync and runtime digest check; `git revert` only creates a Git commit reversing changes.

**9. Does `deployment: production` automatically deploy the application?**  
No. It associates the step with the deployment environment; actual execution commands and target tools mutate runtime.

**10. Do manual steps replace deployment permissions?**  
No. Manual triggers create a pause point, while enforcing who can proceed and deploy requires real permission/policy configuration.

**11. Should a manual step be placed first in a pipeline?**  
Not under Bitbucket Cloud's manual step rules; to run an entire pipeline on demand, use a **custom pipeline** and place validation before manual deployment gates.

**12. Is `BITBUCKET_COMMIT` guaranteed to be the SHA of the rollback target release?**  
No. It is the pipeline run's source commit; the rollback target must be identified independently via release record/digest.

**13. Why are temporary Pipelines artifacts insufficient for long-term rollback storage?**  
Retention is limited, so old reruns/manual steps may lose artifacts. Use a registry or release store with proper retention, checksums, and access control.

**14. When a migration just dropped a column needed by the old version, can you redeploy the old version right away?**  
No. Assess schema compatibility; you may need to roll forward or safely expand the schema before reverting code.

**15. How does expand–migrate–contract aid rollback?**  
It maintains a **backward-compatible** schema phase before dropping legacy interfaces, extending the window where both old and new versions can run.

**16. Is restoring a DB snapshot always better than rolling forward?**  
No. Restoring can lose valid post-snapshot transactions and requires RPO/RTO and downstream dependency evaluation.

**17. When is a feature flag a viable recovery option?**  
When disabling the faulty feature stops the impact without altering code/DB, backed by proper permissions, observability, and compatibility checks.

**18. What must be watched during GitOps rollbacks?**  
Update desired state in the protected repository; direct runtime edits can be overwritten by the controller reconciling back to the failing Git state.

**19. Why are both idempotency and environment locks needed?**  
Idempotency prevents processing **the same request** multiple times; environment locks prevent **different deployments** from changing the same environment concurrently.

**20. Should `pullrequest:fulfilled` be treated as proof of successful production deployment?**  
No. It only signals PR merge; separate deployment status and actual runtime verification are required.

**21. When Canary receives only a few requests, is a 0% error rate enough to declare stability?**  
Not yet. Require adequate traffic/coverage or synthetic/business checks over a policy-defined observation window.

**22. Does green pod readiness prove the whole checkout flow works?**  
No. Readiness rarely covers business logic, downstreams, and data. Business smoke tests and SLOs are needed.

**23. Why avoid infinitely looping automated rollbacks?**  
It causes version thrashing, worsens outages, and masks root causes; use cooldowns, max retries, aborts, and escalation.

**24. Who decides on a production rollback?**  
Personnel authorized under incident/release policy, with application, database, platform, and security assessments; holding a token is not approval.

**25. When can a rollback be recorded as successful?**  
When target actual state matches, health, SLOs, and business/data checks pass within the observation window, and the owner signs off per runbook.

**26. How should recovery capability be measured?**  
Track time to detect/decide/recover, rollback rehearsal pass rate, artifact retrievability, rollback failure rate, and user impact, with clear scope noted.

**27. If production runners go offline, should jobs shift to a broader-permission general runner?**  
No. Inspect runner/trust boundaries, restore the right pool, or use an approved fallback.

**28. Why create a new release record when reverting to an old artifact?**  
Because rollback is a **new deployment event** at a new timestamp with distinct approvals, config, data state, and observations; never erase history of failing releases.

**29. When rerunning an old pipeline after shared configuration changed, what must be checked?**  
Check the resolved configuration, exporter ref/revision, scripts/images, and artifacts. Never assume a full pipeline rerun uses the exact same YAML as before.

**30. If actual running digest or DB compatibility is unknown, what is the safe answer?**  
**STOP/NO-GO, gather more evidence, and escalate**—never guess or click rollback blindly.

## References

1. [Bitbucket Cloud — Set up and monitor deployments](https://support.atlassian.com/bitbucket-cloud/docs/set-up-and-monitor-deployments/) — Deployment steps/environments, tracking, and feature configuration.
2. [Bitbucket Cloud — Step options](https://support.atlassian.com/bitbucket-cloud/docs/step-options/) — `deployment`, `trigger: manual`, artifact limits, runtime, and execution rules.
3. [Bitbucket Cloud — Pipeline start conditions](https://support.atlassian.com/bitbucket-cloud/docs/pipeline-start-conditions/) — `branches`, `custom`, and pipeline triggers.
4. [Bitbucket Cloud — Scheduled and manually triggered pipelines](https://support.atlassian.com/bitbucket-cloud/docs/pipeline-triggers/) — Differences between custom pipelines and manual steps.
5. [Bitbucket Cloud — Variables and secrets](https://support.atlassian.com/bitbucket-cloud/docs/variables-and-secrets/) — Repository/workspace/deployment variables, secured variables, and permissions.
6. [Bitbucket Cloud REST API — Pipelines](https://developer.atlassian.com/cloud/bitbucket/rest/api-group-pipelines/) — Retrieving runs/steps/logs via API to verify builds/retries.
7. [Bitbucket Cloud — Share Pipelines Configurations](https://support.atlassian.com/bitbucket-cloud/docs/share-pipelines-configurations/) — Notes on shared YAML/configs during reruns and version control.
8. [Bitbucket Cloud — Suggest or require checks before a merge](https://support.atlassian.com/bitbucket-cloud/docs/suggest-or-require-checks-before-a-merge/) — Pre-release merge checks and PR responsibilities.
9. [Kubernetes — Deployments](https://kubernetes.io/docs/concepts/workloads/controllers/deployment/) — Rollouts, Deployment revisions, and Kubernetes behavior.
10. [Kubernetes — kubectl rollout undo](https://kubernetes.io/docs/reference/kubectl/generated/kubectl_rollout/kubectl_rollout_undo/) — Syntax and scope of Kubernetes rollout undo; **does not roll back databases**.

## Summary

Quality rerun and rollback workflows in Bitbucket start from the **actual problem**: transient CI failure, incomplete deployment, runtime application degradation, or data/schema incompatibility. **Rerun** is not **rollback**; reverting must specify a **known-good artifact digest and release record**, environment, configuration, data state, approver, and expected impact. Bitbucket Pipelines enables **custom workflows, deployment environments, manual gates, secured variables, and audit links**, yet does not replace deployment tools or data recovery mechanisms. Before execution, run **preflight, artifact verification, compatibility checks, and concurrency locks**; after execution, reconcile **actual runtime digest, health, SLOs, business smoke, and data** across a proper observation window. If rollback is unsafe, choose **roll-forward, feature flags, or traffic switches** per incident policy. Designing, rehearsing, and measuring these steps upfront lets teams collaborating on Bitbucket **restore service faster while safeguarding data, permissions, and traceability**.
