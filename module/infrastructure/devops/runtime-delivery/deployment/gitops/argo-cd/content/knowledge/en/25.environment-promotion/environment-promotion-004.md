# Enforcing Verification Gates and Approval Permissions Before Production

A promotion to production must answer two questions: which build has sufficient evidence to deploy, and who is authorized to let that build advance. Verification gates validate technical criteria; approval ties the decision to an accountable person and a specific set of changes. These two mechanisms must work together, and neither replaces the other.

In the **DEVOPS_ARGO_CD** module, Git stores desired state and Argo CD reconciles it with Kubernetes. Therefore, pre-production gates must sit directly on the path that changes desired state or triggers syncs. A CI "Approve" button does not stop Argo CD if auto-sync continues watching a Git branch that already received uncontrolled changes.

This lesson designs a promotion flow, Git/Argo CD permissions, sync windows, and exercises in a `prod-lab` environment using a ConfigMap. This is an isolated lab, not real production. Placeholder URLs, SSO groups, commits, and digests must be replaced with real values before applying.

## 1. Distinguish technical gates, approvals, and execution permissions

| Mechanism | Question It Answers | What It Does Not Automatically Guarantee |
|---|---|---|
| Build/test/scan/policy gate | Does the candidate meet defined conditions? | Who is authorized to accept production impact |
| Review/approval | Which candidate did an accountable person accept? | Whether the candidate is deployed or workload is healthy |
| Git merge permission | Who can change production's desired state? | Sync permissions across all Argo CD paths |
| Argo CD sync permission | Who can request deployment of a specific Application? | Whether arbitrary revisions were reviewed |
| Sync window | When is syncing permitted? | Who approved a specific release |
| Kubernetes RBAC/admission | Are credentials and manifests accepted by the target API? | Whether business tests passed or release approval completed |

A flow with many button-clickers that fails to bind approval to a commit or digest can still deploy the wrong version. A flow with dozens of tests that lets any token write directly to the production path still lacks clear boundaries.

You must identify three groups of accountability: the candidate creator, the reviewer/approver, and the person or system executing promotion. A small organization may combine roles procedurally, but should not confuse existing technical access with approval evidence for the release at hand.

## 2. Choose the enforcement point for pre-production gates

There are two common models:

| Model | Primary Gate | Condition for Meaningfulness |
|---|---|---|
| Approved merge, Argo CD auto-sync | Protected production PR/branch | Every path writing desired state must pass required checks/approvals |
| Merge desired state then manual sync | PR and permission to request sync | No auto-sync flow or other actor bypasses the waiting step |

```mermaid
flowchart LR
    B[Build an immutable artifact] --> S[Deploy and test staging]
    S --> P[Production promotion PR]
    P --> G{Checks pass?}
    G -->|Yes| R{Accountable person approves?}
    R -->|Yes| M[Merge protected desired state]
    M --> D[Argo CD auto-sync or controlled sync]
    D --> V[Verify rollout and service outcome]
    G -->|No| F[Hold candidate, fix, or create new build]
```

With auto-sync, the pipeline may only need to update Git without holding a token to call the Argo CD API. Once the commit enters the source tracked by the Application, the controller can automatically deploy per policy; hence approval must finish **before that step**. See [Automated Sync Policy](https://argo-cd.readthedocs.io/en/stable/user-guide/auto_sync/).

If you use a CI environment with required reviewers, the environment approval protects only the job attached to that environment. If the approval-waiting job sits after a production commit that Argo CD already auto-syncs, the gate is placed too late. Place the protected job directly over publishing desired state, or use an independently controlled manual-sync model.

## 3. Define an immutable candidate and approved scope

Building one artifact and carrying that same artifact across environments helps ensure production receives the exact tested contents. For containers, use digests or another suitable immutable identifier; do not use a re-pushable tag as sole evidence.

A candidate record can capture:

```yaml
releaseId: rel-checkout-0042
artifact:
  image: registry.example.com/commerce/checkout
  digest: '<VERIFIED_SHA256_DIGEST>'
stagingEvidence:
  deploymentRevision: '<STAGING_CONFIG_SHA>'
  testReport: https://ci.example.com/runs/0042/tests
target:
  application: checkout-prod-lab
  project: commerce-prod
  clusterId: prod-lab-c001
  namespace: prod-lab
  sourceRevision: '<EXPECTED_PRODUCTION_CONFIG_SHA>'
  renderedManifestHash: '<PRODUCTION_RENDER_OUTPUT_HASH>'
change:
  dataMigration: none
  rollbackPlan: docs/releases/rel-checkout-0042.md
```

This is an illustrative record schema, not a resource that Argo CD automatically reads to block syncs. Placeholders must be replaced by real release-flow outputs. In the ConfigMap lab at the end of this lesson, the artifact is simulated with a release marker; it does not prove an image was scanned or a service passed real tests.

Do not treat an `approved: true` field edited in YAML by the PR author themselves as evidence that someone else approved it. Approval must be traceable to a system with appropriate identities and permissions, bound to the revision/diff or candidate protected by that system.

Approvals must cover production configuration changes, not just the image. Keeping the same image while altering permissions, resource requests, dependency endpoints, migrations, or Secret references can still introduce new impact. If rendered contents change after approval, the corresponding changes must be re-evaluated.

## 4. Build verification gates by evidence type

A sound verification suite might include:

| Gate | Evidence to Bind to Candidate | Example Blocking Condition |
|---|---|---|
| Artifact | Selected digest, build source, check results | Artifact unidentified or content differs from tested build |
| Staging | Running revision and test results | Tests failed, incomplete, or pointing to a different version |
| Production render | Final manifests with exact values/overlay | Wrong source/path, out-of-scope resources, missing config data |
| Schema/policy | Check results on exact rendered output | Disallowed namespace, cluster, or resource kind |
| Diff and scope | Changes compared to current production | Resource deletions or unplanned RBAC expansion |
| Data | Corresponding migration/backup/recovery plan | Missing path to handle required data changes |
| Operational readiness | Owner, observability, deployment window, halt plan | No accountable owner or missing verification criteria |

Gates do not all have to be separate tools. What must be clear are the inputs, the issuing person/system, timestamp, and pass criteria. A green checkmark without a source revision or artifact ID is hard to use as promotion evidence.

Render using production configuration—do not simply reuse staging output. You can validate schemas via dry-run or suitable schema tools and enforce environment-specific policies. Server-side dry-run requires connectivity and permissions on a test or permitted cluster; it is not a complete test of all runtime dependencies.

For long-running tests, set evidence expiration as needed. For example, a load test from last week may no longer be representative if configuration, data, or dependencies have changed. Specific expiration limits are an engineering decision for your system, not a universal Argo CD setting.

## 5. Protect Git and preserve approval freshness

If a production Application tracks a Git branch, write access to that branch lies on the deployment path. Required PRs, required checks, and reviews must be enforced for every actor capable of updating the production source, including bots and admin accounts per chosen policy.

With GitHub, you can configure required reviews, required status checks, code owner reviews, and stale approval dismissal when the diff changes. A configuration must be tested with a real PR: pushing a new commit after approval must trigger re-checking and re-approval per configured rules. See [Protected branches](https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/managing-protected-branches/about-protected-branches).

Beyond PR authors, evaluate who can dismiss reviews, bypass protection, modify CI workflows, or emit required status checks. A check named `production-policy` only has value when emitted by a trusted source; identical names alone do not prove the right checks ran.

CODEOWNERS helps select reviewers, yet merely having a CODEOWNERS file does not enforce approvals. When multiple groups are required, verify the actual rule behavior; multiple owners on one pattern do not automatically require every group to approve.

| Git Role | Illustrative Intended Permissions |
|---|---|
| Candidate author | Create branches/PRs, no direct push to production source |
| Application reviewer | Evaluate logic/config changes and staging evidence |
| Platform reviewer (when needed) | Evaluate destination, RBAC, policies, and shared resources |
| Promotion bot | Update only assigned scope through protected path |
| Rule administrator | Modify rules via governance process, not used for routine releases |

If a bot pushes a new commit, rebases, or auto-resolves conflicts after approval, ensure the resulting merge still satisfies required checks. Approval for an old diff must not be used to legitimize new, unreviewed content.

## 6. CI approval permissions do not become Argo CD permissions

Some CI systems offer environment protection so designated people can approve production jobs. With GitHub Actions, an approved job that passes protection rules proceeds and gains access to environment secrets per platform mechanics. You can configure preventing self-approval where account/repo plans support it. See [Reviewing deployments](https://docs.github.com/en/actions/how-tos/deploy/configure-and-manage-deployments/review-deployments).

Your design must define what the post-approval job actually does:

- Publish/update verified production desired state into a protected Git path.
- Or request a sync of the exact Application/revision using a suitably scoped release identity.
- Or only record the decision while another system executes; in that case, maintain a strict binding between the decision and the executing system.

Do not let an unprotected job hold a token capable of syncing any production Application while the approval-gated job does secondary work. Likewise, do not run untrusted code with production credentials just because it sits in the same release workflow.

Permissions in Git, CI, Argo CD, and Kubernetes are distinct planes. Document the identities on each plane, granted permissions, and potential bypass paths. If someone can sync directly via Argo CD without going through the CI job, the job's approval button does not control that entire production path.

## 7. AppProject and roles for a narrowly scoped release flow

Example AppProject for the `prod-lab` test environment, allowing only ConfigMaps:

```yaml
apiVersion: argoproj.io/v1alpha1
kind: AppProject
metadata:
  name: commerce-prod
  namespace: argocd
spec:
  sourceRepos:
    - https://git.example.com/commerce/promotion-lab.git
  destinations:
    - server: https://kubernetes.default.svc
      namespace: prod-lab
  clusterResourceWhitelist: []
  namespaceResourceWhitelist:
    - group: ""
      kind: ConfigMap
  roles:
    - name: observer
      groups:
        - commerce-prod-observers
      policies:
        - p, proj:commerce-prod:observer, applications, get, commerce-prod/checkout-prod-lab, allow
    - name: release
      groups:
        - commerce-prod-release
      policies:
        - p, proj:commerce-prod:release, applications, get, commerce-prod/checkout-prod-lab, allow
        - p, proj:commerce-prod:release, applications, sync, commerce-prod/checkout-prod-lab, allow
```

This is a sample scope—do not use it verbatim for production workloads containing Deployments/Secrets or other clusters. Replace the URL and destination per lab. SSO groups must exist, be properly configured, and not carry unintended broad roles.

The release role does not need permissions to update Applications, update Projects, create clusters, or manage repository credentials just to request a sync. The source revision is updated in the declarative source managed by the approved promotion flow. If the Application is owned by a root app or ApplicationSet, modify that source so changes are not overwritten.

You must inspect the global default policy and any other roles held by the user/token. Reading only one narrow AppProject role does not prove an identity lacks admin or broad permissions from global configuration. Target Kubernetes permissions must also align with real resources; an AppProject does not create RoleBindings on the target cluster.

## 8. Keep sync permissions bound to the desired revision

One version-dependent detail to check is the ability to request a sync to a revision different from the one declared in the Application. Do not assume that granting `sync` without `update` automatically blocks every path to deploying a different revision.

Argo CD documentation describes a setting starting in 3.2 that requires the `override` privilege when syncing a revision other than the desired source:

```yaml
data:
  application.sync.requireOverridePrivilegeForRevisionSync: "true"
```

This is an `argocd-cm` fragment that must be merged into the source managing that ConfigMap. It affects authorization behavior instance-wide, so check version support/effect and rehearse it with a real account. Do not replace the entire ConfigMap with this single key.

When this mechanism is supported and enabled, users who only have sync cannot switch to an arbitrary revision without override. Override permission also relates to syncing arbitrary manifests; do not grant it routinely to people who only need to execute an approved promotion. Refer to [RBAC — override](https://argo-cd.readthedocs.io/en/stable/operator-manual/rbac/#the-override-action) and [sync handler code](https://github.com/argoproj/argo-cd/blob/stable/server/application/application.go).

Current documentation also provides an opt-in setting to separate rollback permissions from sync. In that feature's default compatibility mode, rollback may still fall back to sync permission checks. Therefore, evaluate rollback as a controlled execution path rather than seeing `override: no` and concluding every revision path is closed.

If enabling separate rollback permissions, check the key and supported version, grant dedicated permissions per policy, and test the behavior. Do not copy a new configuration key onto an older version and assume API acceptance of the ConfigMap proves the mechanism is active.

Desired revisions should be pinned to reviewed configuration commits when approvals must stay tightly bound to a specific build. If the Application tracks a changing branch, the executor must confirm the exact commit being synced and handle cases where the branch advances post-approval. Approving commit A does not approve commit B that just landed on the branch.

## 9. Use sync windows for time restrictions, not in place of approval

Example fragment added to a project to allow `checkout-prod-lab` to sync during an illustrative schedule:

```yaml
spec:
  syncWindows:
    - kind: allow
      schedule: '0 9 * * 1-5'
      timeZone: Asia/Ho_Chi_Minh
      duration: 2h
      applications:
        - checkout-prod-lab
      manualSync: false
```

Adjust the schedule to match your real plan. When an allow window matches an Application, syncing is permitted only while an allow window is active, unless valid configured exceptions apply. An active matching deny window can block syncs even when an allow window is present. If no windows match, do not assume all syncs are blocked.

`manualSync: false` here disallows using the manual-sync exception to bypass a blocking window. It does not grant sync permissions to users; Argo CD RBAC is still enforced. Anyone allowed to edit the project/window can alter this boundary, so do not grant that permission just so release operators can open windows for themselves.

```bash
argocd proj windows list commerce-prod
argocd app get checkout-prod-lab
```

Check actual matched state and timezone. A syntactically valid cron expression can still produce a window in the wrong timezone or matching the wrong set of Applications.

Some versions include a `syncOverrun` option to control an in-flight operation when crossing a window boundary. Check feature availability and installation behavior if rollouts may outlast a window; do not assume closing a window automatically undoes applied resources or always lets an operation finish. See [Sync Windows](https://argo-cd.readthedocs.io/en/stable/user-guide/sync_windows/).

A window answers "when," while approval answers "which candidate was accepted by whom." Use both where needed, but never treat the clock striking 9:00 as proof that a specific release was approved.

## 10. Lab: pinned production source without auto-sync

Prepare a lab Argo CD instance in a cluster managed by context `management`, a workload namespace `prod-lab`, and a test Git repo. Keep resources read by Argo CD separate from release records:

```text
promotion-lab/
├── environments/prod/
│   ├── kustomization.yaml
│   └── configmap.yaml
├── releases/rel-checkout-0042.yaml
└── argocd/
    ├── project.yaml
    └── application.yaml
```

`environments/prod/configmap.yaml`:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: checkout-release
data:
  releaseId: rel-checkout-0042
  artifactMarker: tested-candidate-0042
```

`environments/prod/kustomization.yaml`:

```yaml
apiVersion: kustomize.config.k8s.io/v1beta1
kind: Kustomization
resources:
  - configmap.yaml
```

The release record sits outside the workload Kustomize path so it is not applied as a schemaless Kubernetes resource. In the lab, the marker represents a candidate; do not use it as evidence of an image digest or real runtime quality.

`argocd/project.yaml` uses the project from section 7. `argocd/application.yaml`:

```yaml
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: checkout-prod-lab
  namespace: argocd
spec:
  project: commerce-prod
  source:
    repoURL: https://git.example.com/commerce/promotion-lab.git
    targetRevision: '<APPROVED_PRODUCTION_CONFIG_SHA>'
    path: environments/prod
  destination:
    server: https://kubernetes.default.svc
    namespace: prod-lab
```

Replace repo and SHA with real values. `prod-lab` is a test namespace, not production. The namespace is pre-created by the platform; the Application does not use CreateNamespace and contains no cluster-scoped resources.

Because the Application pins a SHA, the workload source must be committed first, and then the Application definition references that SHA. In a monorepo, do not ask the Application file to contain the SHA of the very commit creating it. Updating the Application is a separately reviewed change or managed within a properly scoped promotion tool.

Do not add automated sync in the baseline. Creating the Application is not itself a release decision; the operator will verify the candidate, permissions, and window prior to syncing.

## 11. Lab: configure Git gates and test a blocked candidate

On the test repo, configure rules for the branch holding production desired state per chosen policy: required PRs, required checks from trusted issuers, suitable reviewers, and stale approval handling when diffs change. If using CI environment approvals, place them on the job controlling publish/promotion or sync requests, not on a job running after deployment has finished.

Checks can be clearly named, such as `render-prod`, `prod-policy`, and `staging-evidence`. These are illustrative names; an actual CI implementation must emit those results. Adding check names to a YAML record does not count as creating a verification gate.

Run two tests on lab PRs:

| Test | How to Create Scenario | Expectation |
|---|---|---|
| Failing check result | Candidate lacks evidence or a check actually fails | Cannot merge/publish production desired state via the protected path |
| Content changed after approval | Push a new reviewable change after approval | System requires re-checking/re-approving per configured rules |

If the system still allows merging via bypass, identify which identity and permissions allow bypass. Do not conclude a gate works just because a regular author account is blocked while a release bot can push directly to the same source bypassing rules.

For a valid candidate, reviewers must read both the production diff and linked evidence. For example, a render check can be prepared with:

```bash
kubectl kustomize environments/prod
kubectl --context management apply --dry-run=server --validate=strict \
  -k environments/prod -n prod-lab
```

The namespace must exist and the runner must have appropriate dry-run permissions in the lab. Dry-run does not prove staging tests, approval, or application serviceability; those evidences come from their respective gates.

Once the PR qualifies, merge using an authorized identity and record the actual production commit. Only then update the Application's desired SHA through the controlled management source. Evidence must be traceable from Application revision back to PR, candidate, and check results.

## 12. Lab: test permissions and blocking windows

Using the observer account first, check effective permissions:

```bash
argocd account can-i get applications commerce-prod/checkout-prod-lab
argocd account can-i sync applications commerce-prod/checkout-prod-lab
```

With the sample role and no extra permissions, the observer can `get` but cannot `sync`. Next, using the release account in a separate session or re-authenticated as that identity, check:

```bash
argocd account can-i sync applications commerce-prod/checkout-prod-lab
argocd account can-i update applications commerce-prod/checkout-prod-lab
argocd account can-i override applications commerce-prod/checkout-prod-lab
argocd account can-i update projects commerce-prod
argocd account can-i sync applications commerce-prod/another-app
```

Expected results are yes, no, no, no, no respectively. `account can-i` checks Argo CD permissions; it does not check CI results or target Kubernetes permissions. See [account can-i](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_account_can-i/).

If requiring override for revision sync is enabled, add a lab test with a different unapproved SHA and sync dry-run if supported by your CLI version. Expect rejection due to missing override. Do not test this path on production; seeing `no` on override alone is insufficient to prove the revision-restriction flag is active.

To test sync windows without waiting for the illustrative production schedule, a lab administrator can temporarily declare a continuous deny window in the **lab project**:

```yaml
spec:
  syncWindows:
    - kind: deny
      schedule: '* * * * *'
      timeZone: Etc/UTC
      duration: 2m
      applications:
        - checkout-prod-lab
      manualSync: false
```

Once the window is active and recognized by the Application, the release operator—even with sync permission—must be blocked by the window. Inspect `argocd app get` and the windows list to confirm the reason, rather than assuming every sync error indicates the time gate works.

After the test, the administrator restores the lab project to its intended schedule from the declarative source. Do not grant project-edit permissions to release operators to open gates themselves. Editing the deny window here is a policy rehearsal, not a model for approving production releases by relaxing the project on each deployment.

## 13. Execute sync and verify post-promotion

Once the candidate is approved, desired SHA is right, and the window allows it, the release operator re-reads the Application/diff before acting:

```bash
argocd app get checkout-prod-lab
argocd app diff checkout-prod-lab
argocd app sync checkout-prod-lab
argocd app wait checkout-prod-lab --sync --timeout 120
kubectl --context management -n prod-lab get configmap checkout-release \
  -o jsonpath='{.data.releaseId}'
```

The lab result must be the approved release ID. Verify the source revision and operation timestamp; do not rely solely on a stale cached status. In real environments, verify the actual digest/image, rollout, health, and service signals per runbook.

Record milestones separately: approval, desired-state merge/publish, sync start, operation completion, and passing service checks. They do not necessarily occur at the same time or by the same person.

Synced means desired and live states meet Argo CD reconciliation conditions; Healthy reflects the resource health assessment. Neither automatically proves business error rates, latency, data correctness, or user experience are acceptable. Choose post-release observation criteria appropriate to the service and define who decides to proceed or stop when metrics degrade.

You can use hooks for post-apply checks, but PostSync is not a pre-production gate because the workload has already been sent to the cluster. With full sync/hooks, understand their lifecycle and execution path; selective sync may skip hooks. Do not treat a hook-skipping operation as evidence of passing all tests. See [Sync Phases and Waves](https://argo-cd.readthedocs.io/en/stable/user-guide/sync-waves/).

When rolling out across multiple clusters/Applications, explicitly document whether a gate covers one Application, a group, or the entire release. One dev Application being Healthy does not approve every prod Application; halting one rollout group does not replace permission controls restricting who can directly sync the next group.

## 14. Handle failures, rollbacks, and accountable exceptions

When a gate fails, keep the unapproved production desired state unchanged. Fix the candidate or build a new one, and re-run affected evidence. Do not rename a check or manually mark it green to proceed without a documented exception decision.

If a sync has already started, changes may be partially applied. Terminating an operation or closing a window does not automatically undo written resources. Read operation results and live state before deciding whether to retry, roll forward, or roll back.

A recovery plan should identify the verified revision/config/artifact, data scope, and authorized identities. With GitOps, update desired state in the proper source so the next reconciliation does not push the system back to the faulty version. A direct rollback command does not update Git and may be affected by auto-sync policies or parent sources.

With data migrations, reverting images/manifests does not guarantee the database returns to old schemas or data. Release approval should include upfront compatibility evaluation and necessary recovery or roll-forward plans.

Emergency exceptions must have clear scope: which incident, decision-maker, permitted candidate or action, expiration time, executor, and final verification evidence. Use temporary permissions per established organizational mechanisms rather than keeping an always-on admin token for routine releases. Afterward, reconcile the change back into Git, revoke temporary permissions, and review why an exception was necessary.

A documented exception does not mean automatically disabling every gate. You may still need to preserve namespace boundaries, Kubernetes permissions, and data protections while streamlining certain verification steps per the specific incident decision.

## 15. Audit the approval flow with evidence

A production release should link the following records:

| Evidence | Purpose |
|---|---|
| Candidate/release ID and artifact digest | Identifies exact released contents |
| Source/config SHA and inspected render output | Identifies evaluated desired state |
| Staging/CI results at matching revision | Proves technical gates applied to the right build |
| Approval with identity and timestamp | Identifies the accountable person's decision |
| PR/merge or production publish step | Identifies when desired state entered tracked source |
| Argo CD operation and executing identity | Identifies the actual sync execution |
| Rollout/service check results | Identifies post-deployment outcome |
| Exceptions and permission changes if any | Explains execution path differing from baseline |

Scenarios to rehearse periodically include: failing checks, stale approvals after new commits, user lacking sync permission, user with sync blocked by window, unapproved revision request lacking override, wrong desired SHA, failing rollout, and runbook recovery. Every scenario must be blocked or handled at the exact intended layer; an expired token is not evidence of a well-designed approval gate.

Re-verify after upgrading Argo CD, changing Git/CI providers, changing SSO roles, or migrating Applications to ApplicationSet. A configuration that still parses cleanly does not guarantee every permission path and override retains old behavior.

The flow succeeds when only candidates with complete evidence can be published to production, approvals bind tightly to exact content, executors have narrowly scoped permissions, deployment timing is controlled when needed, and real outcomes are verified post-sync. When these steps form a traceable chain, verification gates and approval permissions become operational GitOps rather than disconnected rubber stamps.