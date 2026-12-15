# Rolling Updates Under Verified Compatibility Conditions

A rolling update replaces Pods gradually so the system retains serving capacity during changes. With Keycloak, the transition window can run nodes with different images, configurations, or versions simultaneously. They share login flows, session state, caches, and the database. Consequently, Kubernetes' ability to replace Pods one by one is not enough to conclude those nodes may safely coexist.

This lesson builds an evidence-based rolling update decision workflow for the exact source and target changes. Operators must verify version support scope, run appropriate compatibility checks, validate mixed-version coexistence behavior, and only then pick the rollout strategy. When conditions are not met, the plan must switch to an explicitly prepared downtime update.

Manifests, commands, and measurements below serve design and practice. They do not represent a pre-tested system. Check documentation for your actual Keycloak, Operator, Kubernetes, database, and cache versions before applying.

## 1. Distinguishing Rolling Updates, Rolling Restarts, and Service Continuity

Three concepts are frequently conflated:

| Concept | What Actually Happens | What Still Must Be Proved |
| --- | --- | --- |
| Rolling restart | Sequentially replaces processes or Pods with expected unchanged software | Whether effective config drifted and shutdown executes cleanly |
| Rolling update | Sequentially replaces Pods to apply a change | Whether old and new nodes are compatible when coexisting |
| Service continuity | Business flows meet targets across the change window | Whether errors, latency, sessions, and capacity meet criteria |

For example, Kubernetes may replace all three Pods sequentially and report rollout complete. Yet a new theme missing static assets can prevent users from completing MFA. A new proxy setting can break redirects only on new nodes. Both cases show workload rollout progress and functional service quality are distinct evidence.

The mixed-node transition window requires explicit design. A new Pod must join while old Pods remain active; state written by one side must be handled properly by the reading side within supported bounds. If that cannot be demonstrated, splitting Pod replacements into smaller steps does not fix a fundamental incompatibility.

A "zero-downtime" target must also state its exact scope: new logins, token refreshes, logouts, admin actions, SAML, brokers, or which extensions. One successful login-page load cannot represent all flows.

## 2. Pin Source and Target Identities Before Evaluating

A compatibility conclusion applies only to the exact tested input set. If an image tag changes behind the scenes after testing, prior conclusions no longer describe what will deploy.

Change records should capture at least:

| Component | Identifying Evidence |
| --- | --- |
| Source and target Keycloak | Full version, image reference, and exact digest |
| Custom image | Build ID, providers, themes, and related contents |
| Server configuration | Effective values from files, environment variables, and CLI |
| Features | Feature names, versions, and enabled/disabled states |
| Mounted contents | Cache configs, trust material, and required files |
| Data infrastructure | Database, schema, remote caches, and active topology |
| Deployment mechanism | Operator/CRD or self-managed workloads and their versions |
| Recovery procedure | Previous artifacts, backups, and verified restore evidence |

Never record secret values in shared dossiers. For Secrets or sensitive materials, record version identifiers in a protected store plus evidence that environments align on the right version. Never hash weak passwords and publish hashes as a substitute for secret protection.

"Image-only change" can include changes to providers, base OS, built-in features, or cache files. "ConfigMap-only change" can alter contents without changing filenames. Inspect diffs of effective content and runtime configuration rather than comparing a few YAML fields.

Limit independent changes per deployment. Upgrading Keycloak, changing cache transport, modifying proxies, and rotating database credentials at once makes root-cause analysis far harder, and verifying each change separately does not prove the combination safe.

## 3. Determine Supported Version Scope

Current upgrade documentation notes patch-version rolling update support starting from Keycloak `26.6.0`. Distinguish updating to a newer patch within the same `major.minor` branch from minor or major upgrades; upgrades without rolling support require stopping old nodes per upgrade instructions. See the [Upgrading Guide](https://www.keycloak.org/docs/latest/upgrading/index.html).

Do not turn this rule into "all changes within the same minor are safe." Features, configuration, and custom images also feed into the decision. A patch release does not grant permission to skip migration notes, known issues, or operational prerequisites.

A preliminary decision table can look like:

| Planned Change | Next Step |
| --- | --- |
| Same Keycloak version, artifact or config change | Run compatibility checks and verify real impact |
| Newer patch in same `major.minor`, within supported scope | Verify exact source/target pair and remaining conditions |
| Minor or major upgrade lacking rolling support | Prepare a downtime update per matching documentation |
| Downgrade or reverting to older image | Evaluate rollback path and data state separately |
| Unknown version or contents | Halt deployment decision until clarified |

Older docs may describe the rolling-update feature in different states or releases. Never copy preview flags from historical guides into new images without checking. Verify feature lists and defaults against your exact version; see [Enabling and disabling features](https://www.keycloak.org/server/features).

Supported functional scope must also be read accurately. Do not extrapolate a statement about OIDC to every protocol and custom extension. For active SAML, federation, broker, MFA, and custom integrations, require matching support documentation and test evidence before including them in continuity commitments.

## 4. Treat Compatibility as a System-Wide Set of Conditions

Structure verification questions across groups:

| Group | Questions Requiring Answers |
| --- | --- |
| Database | May old and new nodes share the same data state during transition? |
| Cluster and cache | Do both sides discover each other, communicate, and handle state per supported topology? |
| Features | Are there changes in how shared state is stored or interpreted by both sides? |
| Providers and themes | Do login behavior and browser assets still work if requests switch nodes? |
| Proxy and protocols | Do issuer, hostname, cookies, redirects, and TLS remain consistent for apps? |
| Capacity | Can remaining serving nodes handle load while a Pod stops or warms up? |

Keycloak uses caches across multiple data types, where authentication-session state and user-session state play distinct roles. Consequently, persisted user sessions do not automatically prove in-progress login flows survive node switches. The cache model is detailed in [Configuring distributed caches](https://www.keycloak.org/server/caching).

Changes to database names, schemas, or cache settings can split nodes so they no longer observe the same expected state. Verify actual read/write behavior rather than just confirming Pods open HTTP ports.

Similarly, identical config filenames do not guarantee identical contents. If `/opt/keycloak/conf/cache-custom.xml` changes in place at the same path, change tracking must surface that diff. Automated tooling output must be paired with reviews of content the tool does not fully evaluate.

Questions in the table form an operational analysis framework. They do not expand Keycloak's officially supported configurations; support scope must still come from your release's docs and checks.

## 5. Run the Compatibility Checker with Accurate Inputs

Keycloak provides the `update-compatibility` command: generate metadata using the source release and full source config, then run the check using the target release and target config. With a matching optimized image, illustrative commands are:

```bash
# Run in an environment reproducing the exact source image and config.
/opt/keycloak/bin/kc.sh update-compatibility metadata \
  --optimized --file=/work/compatibility/source.json

# Run in an environment reproducing the exact target image and config.
/opt/keycloak/bin/kc.sh update-compatibility check \
  --optimized --file=/work/compatibility/source.json
```

Current documented exit codes: `0` rolling allowed; `1` unexpected error; `2` invalid CLI; `3` recreate required; `4` rolling-update feature disabled. Automation must rely on exit codes rather than parsing internal JSON structure. The tool does not inspect full cache file contents; review and test those separately. See [Checking if rolling updates are possible](https://www.keycloak.org/server/update-compatibility).

Both commands must execute in their exact respective contexts. Generating metadata with the target image and checking against itself does not answer source-to-target compatibility. Running the right image while omitting active environment variables or mounted files also misrepresents the system.

Run checks in an isolated test environment or Job separated from live serving installation directories. In non-optimized mode, commands may trigger build steps; never let a check accidentally alter contents for the next boot of a serving server. Before passing `--optimized`, confirm the image was genuinely built with matching options.

Metadata and command output need appropriate access controls, retention, and logging policies. Do not assume they are safe to publish; prevent pipelines from printing sensitive configuration into broadly readable logs.

## 6. Designing the Pipeline Gate

Pipelines should separate three outcomes: cleared to proceed, confirmed to need another strategy, and unable to evaluate. The latter two require different actions.

Example exit-code handling in an isolated verification script:

```bash
if /opt/keycloak/bin/kc.sh update-compatibility check \
     --optimized --file=/work/compatibility/source.json; then
  compatibility_result=0
else
  compatibility_result=$?
fi

case "$compatibility_result" in
  0)
    echo "Compatibility gate passed; continue required validation."
    ;;
  3|4)
    echo "Rolling update gate did not pass; use the reviewed alternative plan."
    exit "$compatibility_result"
    ;;
  *)
    echo "Compatibility assessment failed; investigate before deployment."
    exit "$compatibility_result"
    ;;
esac
```

This snippet determines only the gate outcome, not deployment execution. Supply target configuration via prepared mechanisms; never pass passwords inline on the command line. Log protection policies still apply since the tool may emit output beyond the script's own echo lines.

A missing metadata error proves neither that recreate is required nor that rolling is safe. Invalid CLI flags are also no reason to toggle random options to force a result. Fix the assessment inputs and re-run cleanly.

A deployment gate model can be expressed as:

```text
Allow rolling plan to proceed when:
  version scope is supported
  AND metadata accurately reflects deployed baseline
  AND source/target compatibility check passes
  AND representative mixed-deployment tests pass
  AND capacity and drain/shutdown paths are verified
  AND failure handling and recovery plans are prepared
```

This is a pipeline design policy, not a built-in Keycloak setting. Baseline metadata should be replaced with the target state only after deployment finishes and is verified. Overwriting the baseline at build time can cause the next update to compare against an artifact that never successfully ran.

## 7. Selecting Operator Strategy with Full Awareness of Disruption

Keycloak Operator offers three update strategies:

| Value | Core Meaning |
| --- | --- |
| `RecreateOnImageChange` | Default; changing image name or tag triggers recreate |
| `Auto` | Evaluates compatibility and picks rolling or recreate |
| `Explicit` | Keeping `revision` rolls; changing `revision` recreates |

`Auto` launches a check Job; it can choose recreate and cause downtime. `Explicit` shifts the compatibility decision to the operator without proving compatibility. The `RecreateUpdateUsed` condition reflects the strategy executed. See [Avoiding downtime with rolling updates](https://www.keycloak.org/operator/rolling-updates).

Illustrative CR snippet choosing `Auto`:

```yaml
apiVersion: k8s.keycloak.org/v2beta1
kind: Keycloak
metadata:
  name: identity
spec:
  instances: 3
  image: registry.example.invalid/identity/keycloak:approved-release
  update:
    strategy: Auto
```

This CR is incomplete for deployment. Database, hostname, TLS, and remaining fields must be configured per environment. Preparing the CR and dependencies is covered in [Basic Keycloak deployment](https://www.keycloak.org/operator/basic-deployment).

Before changing a production CR, operations must know whether a recreate chosen by `Auto` is acceptable in that window. Pre-production testing must use exact source/target artifacts and critical production inputs. Never let a downtime-inducing fallback become a surprise during peak traffic.

When using `unsupported.podTemplate` or injecting custom Secrets, ConfigMaps, or Volumes, verify whether the evaluation Job reproduces enough of the runtime environment. Do not treat automated status as covering unmodeled customizations.

With `Explicit`, `revision` should identify an operator-evaluated change group rather than a meaningless auto-incrementing number. Also watch for automatic Operator upgrades: the same CR under a newer controller can behave differently. Never edit Operator-owned StatefulSets directly to bypass controller decisions.

## 8. For Self-Managed Workloads, Pick Matching Kubernetes Mechanisms

For a self-managed Deployment, Pod replacement limits can be configured as:

```yaml
spec:
  replicas: 3
  minReadySeconds: 30
  progressDeadlineSeconds: 900
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxUnavailable: 0
      maxSurge: 1
```

`maxUnavailable` caps unavailable replicas during updates; `maxSurge` permits temporary extra Pods beyond desired count. `minReadySeconds` adds a Ready soak window before marking available. Reaching `progressDeadlineSeconds` only flags stalled progress without automatically restoring data or rolling back. See [Deployments](https://kubernetes.io/docs/concepts/workloads/controllers/deployment/).

These numbers are illustrative. They help only when the cluster has scheduling headroom, quotas allow surge, the database tolerates extra connections, and health reflects real readiness. `maxUnavailable: 0` does not guarantee zero request errors or immunity to node failures during deployment.

StatefulSets behave differently. Under standard rolling updates, Pods update in reverse ordinal order, waiting for each updated Pod to become Running and Ready before proceeding. `partition` can hold lower ordinals on the prior version for staged rollouts. See [StatefulSets](https://kubernetes.io/docs/concepts/workloads/controllers/statefulset/).

For instance, with three Pods (`0`, `1`, `2`), `partition: 2` can stage updating Pod `2` first on an evaluated self-managed StatefulSet. Partitioning does not make incompatible configurations compatible. Advanced fields also depend on Kubernetes version; do not copy Deployment fields onto StatefulSets by similar names.

For Operator-created workloads, use supported extension points and confirm reconciliation behavior. Staging updates by editing generated workloads directly may be reverted or altered unexpectedly by the Operator.

## 9. Verifying Readiness, Graceful Shutdown, and Spare Capacity

Readiness governs traffic eligibility, whereas startup does not represent all functional milestones. Keycloak can expose health while continuing initialization, so use `/health/ready` properly. Enable health and check management paths per [Tracking instance status with health checks](https://www.keycloak.org/observability/health).

Before rolling out, prove load balancers genuinely stop sending new requests to draining Pods rather than merely confirming kubelet reaches endpoints. Observe in-flight requests, keepalive connections, and proxy target-list propagation times.

With custom entrypoint scripts, ensure Keycloak receives stop signals. Container docs require `exec` so the process receives signals and shuts down properly; see [Running Keycloak in a container](https://www.keycloak.org/server/containers).

For capacity, suppose each Pod was tested at 90 representative requests/second against a planned peak of 150. With two remaining Pods, measured capacity is 180 under equivalent workload and dependency conditions. A margin of 30 does not guarantee headroom across every fluctuation; factor in another Pod failing, uneven load, warm-up time, and state synchronization overhead.

If each Pod can open up to 40 database connections, three Pods reach 120; one surge Pod raises peak demand to 160, excluding other clients and health jobs. This is an illustrative capacity calculation. Real sizing must account for actual pools, components, and terminating Pods still holding resources.

PDBs do not replace workload controller rollout settings and do not prevent infrastructure failures. These limits are noted in [Disruptions](https://kubernetes.io/docs/concepts/workloads/pods/disruptions/). Coordinate to avoid overlapping app rollouts with unplanned node drains.

## 10. Testing the Mixed Old-and-New Node Window

Passing tests on the target release alone is insufficient. Test environments must reproduce the expected mixed transition window under representative load and feature coverage. Never use production databases for unplanned experiments.

A verification matrix can include:

| Flow | How to Generate Evidence |
| --- | --- |
| New OIDC login | Issue requests before and during Pod replacement; check callbacks, issuer, and tokens |
| Refresh token | Use sessions started pre-rollout and refresh during the mixed window |
| Logout | Confirm outcomes across clients using logout flows |
| MFA or required actions | Test multi-step auth transitions across node switches |
| Identity brokering | Start before rollout, complete callback during mixed window and post-rollout |
| SAML if used | Verify actual flows and dedicated support scope |
| Federation or extensions | Exercise reads, writes, and relevant dependency failures |
| Themes, Account Console, Admin UI | Open before update, then continue navigating during and after |
| Test realm config changes | Confirm nodes observe state updates per design |

In test environments, track which node served each request without logging sensitive tokens or cookies. Use controlled tracing and infrastructure metadata. Never expose public headers revealing internal topology just for observability convenience.

Sticky sessions can reduce browser node hopping, yet do not eliminate the need for failover tests. When old Pods stop, remaining traffic must shift cleanly. Never rely on affinity to mask a compatibility bug that real operation requires surviving when a node disappears.

Success criteria must also verify authorization. Issuing a token is insufficient if roles, groups, or claims are misprocessed. Incorrectly denying access and over-granting privileges carry distinct impacts; tests must catch both.

## 11. Executing Rollouts with Explicit Stop Gates

A runbook can follow this sequence:

1. Confirm the running baseline matches records with no background incident skewing telemetry.
2. Complete compatibility assessment, mixed tests, and recovery plans for the exact target artifact.
3. Verify capacity, needed backups, operator permissions, and the workload-owning mechanism.
4. Apply the change at the chosen managed source within the approved scope and window.
5. Observe the first Pod or batch, routing paths, and representative functional flows.
6. Advance only when defined criteria hold over an adequate observation window.
7. Confirm the full cluster at target state, then continue observing longer-cycle flows.

Not all controllers pause automatically after the first Pod for manual approval. If needing a canary phase or extended soak window, design orchestration upfront aligned with workload ownership. Merely writing "check first Pod" in a runbook does not pause a controller.

Define stop triggers upfront, such as login failures exceeding baseline thresholds, abnormal refresh errors, new nodes failing to join the cluster, database overload, Ready flapping, or authorization anomalies. Numeric thresholds must reflect SLOs and measured baseline noise rather than arbitrary universal percentages.

For instance, normal bad-password attempts can make aggregate login error rates obscure a release bug. Separate expected user errors, client errors, and system errors. Conversely, do not filter out all auth errors lest you miss a real regression.

When a stop gate triggers, prioritize halting further spread via prepared controls, preserving evidence, and assessing current state. Never automatically restart all healthy Pods just to make versions uniform faster.

## 12. Observing Both Controller State and User Experience

The commands below are read-only inspection examples; substitute resource names and namespaces for your system. Not every workload type exists concurrently.

```bash
kubectl get keycloaks.k8s.keycloak.org identity -n identity -o yaml
kubectl get pods -n identity -l app=keycloak -o wide
kubectl get statefulset -n identity keycloak -o yaml
kubectl get deployment -n identity keycloak -o yaml
kubectl get events -n identity --sort-by=.metadata.creationTimestamp
kubectl get endpointslice -n identity \
  -l kubernetes.io/service-name=keycloak -o yaml
kubectl logs -n identity keycloak-0 -c keycloak --timestamps
```

For self-managed Deployments, `kubectl rollout status deployment/keycloak -n identity` tracks Kubernetes progress. For StatefulSets, inspect the corresponding resource type. Completion status does not replace functional validation and does not verify rollback readiness.

An observation dashboard should cover these layers:

| Layer | Signals to Track |
| --- | --- |
| Controller | Chosen strategy, revision, progress, and blocking reasons |
| Pod | Effective image, Ready, restarts, startup and termination durations |
| Cluster | Expected membership and state-exchange errors |
| Database | Latency, connection count, waits, and errors during transition |
| Proxy | Active endpoints, traffic to draining nodes, and upstream errors |
| Functional | Login, refresh, logout, MFA, and critical integrations |

Track sessions created before the rollout started. Creating only fresh sessions after new Pods turn Ready can miss errors involving pre-existing state. Slice metrics by key client groups or realms so good global averages do not hide severe localized failures.

Record start time, each Pod replacement, and related config changes. When saving YAML outputs, logs, or traces for investigation, enforce access control and redact sensitive data before sharing.

## 13. Designing Rollback Paths Around Data State

Reverting Pods to an older image and restoring a system are operations of different scope. Actions like `kubectl rollout undo` affect only compatible workload revisions; they do not restore databases, Secrets, ConfigMaps, or external systems.

Keycloak's upgrade guide warns about schema compatibility and requires restoring the old installation alongside a database backup when rolling back after database changes that lack downgrade support. Never treat an image-downgrade command as a data recovery plan. Check preparation guidance in [Upgrading Guide](https://www.keycloak.org/docs/latest/upgrading/index.html).

Classify scenarios beforehand:

| State When Error Detected | Questions Before Acting |
| --- | --- |
| No new Pods running yet | Can the change be reverted at the managed source to preserve baseline? |
| Some new Pods joined | Is the reverse path supported from the current state? |
| All Pods on target release | Does reverting require downtime or data restore? |
| Irreversible migration or state change occurred | Which components must be restored and what is the data-loss window? |
| Unclear what occurred | Preserve evidence and clarify before running mixed versions |

Forward compatibility does not prove reverse compatibility. A passing check from source A to target B must not be interpreted as permission to roll B back to A. If a rollback path is required, evaluate that reverse path against docs and data state.

Two blue/green Pod sets sharing a database or cache still share compatibility constraints. Shifting traffic does not isolate schemas. Using two separate data stores introduces synchronization, newly created data reconciliation, and topology support challenges; never invent custom IAM state replication just to claim instant rollback.

Recovery plans must specify user impact, post-backup data loss, and downstream systems. An untested backup is merely an assumption about recoverability.

## 14. Handling Commonly Misread Outcomes

| Observation | Misinterpretation to Avoid | Sound Action |
| --- | --- | --- |
| Compatibility check returns `0` | Every business flow is guaranteed bug-free | Complete remaining functional tests and operational checks |
| Check fails due to missing metadata file | Assume rolling is allowed or recreate is required | Fix inputs and re-evaluate |
| `Auto` picks recreate | Automation is broken so force rolling | Read the reason; confirm the downtime plan |
| Pods Ready while logins fail | Probes suffice to prove healthy service | Investigate flows, proxy, clients, and extensions |
| Rollout stalls on one Pod | Mass-delete Pods to push progress | Preserve evidence, find root cause, and limit blast radius |
| PDB has `minAvailable` | All rollout types are bounded by PDB | Check controller strategy and maintenance schedule |
| Cache file changed at same path | CLI unchanged so no compatibility impact | Review file contents and test mixed cluster |
| Single replica deployed | Rolling strategy creates high availability | Review replica count, topology, and real outage windows |

A common mistake is editing baseline metadata so the tool sees no difference. That destroys evidence without fixing the system. Likewise, changing `revision` or strategy without understanding semantics can trigger an unintended update mode.

If a rollout stalls, identify which controller owns it and which changes remain in flight. Deployments, StatefulSets, and the Operator have different pause and recovery semantics. Never apply one resource's recovery habit blindly to another.

Investigation write-ups should answer: which inputs the tool evaluated, which update mode actually ran, which nodes coexisted, and where the first error occurred. Simply writing "rollout failed" gives no basis for improving the process.

## 15. Practice: Building a Reviewable Deployment Dossier

Exercise: design a rollout plan for a three-replica Keycloak system with a custom image, MFA, and one external IdP. Pick a target change and state clearly whether it is same-version, a patch upgrade, or a minor upgrade. Completing the planning exercise does not require executing changes on a live cluster.

The minimum dossier should present:

1. Exact source/target identities and a change list with verifiable contents.
2. Version-specific support documentation and relevant limits.
3. How source metadata is generated, target checks are run, and each exit code is handled.
4. A mixed old/new test matrix including pre-update sessions and in-flight flows.
5. Operator or self-managed strategy, plus behavior if rolling prerequisites fail.
6. Capacity budgets, readiness paths, shutdown timings, and live observation plan.
7. Stop gates, rollback/recovery plan, and appropriate test evidence.

An operations-defined decision record can look like:

```yaml
changeId: identity-change-example
source:
  releaseRecord: source-release-record
  configRecord: source-config-record
target:
  releaseRecord: target-release-record
  configRecord: target-config-record
assessment:
  supportedScopeReviewed: false
  compatibilityCheckExitCode: null
  mixedDeploymentTestsPassed: false
  capacityAndShutdownVerified: false
  recoveryPlanVerified: false
decision: pending
```

This is an illustrative document, not a Keycloak or Operator schema. Values `false`, `null`, and `pending` indicate missing evidence; never flip them to passing merely because YAML was prepared. Records must never hold passwords, tokens, or Secret contents.

Next, analyze three variants: the check returns `3`; the check returns `0` yet MFA breaks on node switches; and all checks pass yet the cluster lacks room to schedule surge Pods. Each variant requires a reasoned decision rather than a single replacement command.

A passing plan lets reviewers see why two states may coexist, what blocks deployment when evidence falls short, and how the system returns to a controlled state on failure. Rolling update decisions must always tie back to exact verified sources, targets, and conditions.