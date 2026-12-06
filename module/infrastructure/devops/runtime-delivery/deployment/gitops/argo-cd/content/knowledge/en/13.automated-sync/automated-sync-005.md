# Managing reconciliation cycles, jitter, and webhooks

Argo CD needs to know when the desired state or live state may have changed in order to re-evaluate an Application. This does not happen solely on a single fixed clock. Periodic refresh, Git webhooks, Application changes, and cluster resource events can all enqueue work into the reconciliation process.

Managing the cycle well balances change detection latency against load on the controller, repo-server, Git provider, and Kubernetes API. Webhooks reduce the wait time before the source is checked; jitter spreads out the work. Both must still work alongside sync policies and system processing capacity to produce accurate deployment outcomes.

## 1. Distinguishing reconciliation from a sync operation

In this lesson, reconciliation is the process where Argo CD updates and compares Application information: desired source, live resources, differences, and related statuses. A sync operation is the action of applying or deleting resources according to a deployment plan.

~~~text
Polling / Webhook / Application change / Resource change
                         |
                         v
                Refresh requested, queued
                         |
                         v
             Read source, render, and compare states
                         |
                         v
             Update sync status, health, conditions
                         |
                         v
           If policy and conditions permit: sync
~~~

A refresh can end with the Application still Synced and needing no operation. Another refresh detects OutOfSync while the Application is in manual mode, so it only updates information for the operator to decide.

Therefore:

| Event | Do not automatically infer |
| --- | --- |
| Webhook returns HTTP success | The workload has been deployed |
| Controller reconciled the Application | A new sync operation definitely ran |
| New revision appears in comparison | All live resources successfully deployed that revision |
| One polling interval passed | The workload must be Healthy |

The detection step and the deployment step must be measured, configured, and diagnosed separately.

## 2. Sources that trigger evaluation

Common signals:

| Signal | Change to detect | Components to watch |
| --- | --- | --- |
| Periodic refresh | Tracked source has a new version | `application-controller`, `repo-server` |
| Git webhook | Repository or ref has a relevant event | Git provider, ingress, `argocd-server` |
| Cluster resource change | Live state or health may have changed | Cluster watch/cache and controller |
| Application spec change | Source, destination, values, or policy changed | Controller and Application-managing source |
| Operator-triggered refresh | Current evaluation needs updating | CLI/UI/API |
| Retry or self-heal schedule | Next handling step per corresponding policy | Operation flow and automation config |

Do not use the Git polling interval to explain every state change. A Pod changing state or a ConfigMap being edited can be detected through the cluster event stream before the next periodic source poll.

Conversely, if relying only on Git webhooks and the event delivery path fails, a source change may have to wait for periodic checking or another refresh action.

Argo CD has mechanisms to filter certain resource updates to reduce unnecessary reconciliation. Therefore, not every `resourceVersion` change forces the entire Application to re-render. [Reconcile Optimization](https://argo-cd.readthedocs.io/en/stable/operator-manual/reconcile/)

## 3. Understanding `timeout.reconciliation`

Periodic source refresh configuration typically lives in `argocd-cm`:

~~~yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: argocd-cm
  namespace: argocd
data:
  timeout.reconciliation: "120s"
  timeout.reconciliation.jitter: "60s"
~~~

This is an illustrative snippet to merge into the existing ConfigMap. Do not replace all of `argocd-cm` with a minimal file and wipe out active settings.

According to current documentation, the default base value is 120 seconds and the default maximum jitter is 60 seconds. Periodic scheduling adds a random delay within the jitter range so Applications do not all flood the queue at the same instant. [argocd-cm example](https://argo-cd.readthedocs.io/en/stable/operator-manual/argocd-cm-yaml/)

The name includes "timeout," yet it does not mean an operation is limited to running 120 seconds. Nor is it the readiness wait timeout for a Deployment or `--timeout` on `argocd app wait`.

Read the version and effective configuration of the installed instance. A chart, operator, or separately set environment variables can make reality differ from documentation examples.

## 4. How jitter distributes the schedule

Suppose:

~~~text
Base interval T = 5 minutes
Maximum jitter J = 1 minute
Illustrative periodic interval = T + random fraction from 0 to J
~~~

Scheduled times can fall between 5 and 6 minutes rather than all Applications being scheduled at minute 5 simultaneously.

Jitter helps reduce bursts where many Applications refresh together after controller startup or after a wave of changes. It primarily spreads work over time; it does not make each render cheaper and does not add CPU capacity.

Two points to understand:

- The range above describes the configured periodic schedule, not a guarantee that new commits deploy within at most 6 minutes.
- Other signals can request an earlier refresh; queues or source errors can make actual processing slower.

For example, with 600 Applications and a 120-second base interval, simple division yields about 5 periodic runs per second assuming uniform distribution and ignoring other factors. Lowering the base to 60 seconds can significantly increase nominal periodic work. This is only a mental load model; it does not literally mean exactly 5 or 10 Git requests per second because caches, shared repositories, jitter, and other events all play a role.

To evaluate effectiveness, measure queues and reconciliation duration after changes, rather than merely seeing a smaller timeout number.

## 5. Separating timing types in operations

An installation has multiple clocks:

| Configuration or mechanism | Purpose |
| --- | --- |
| `timeout.reconciliation` | Periodic source check and refresh schedule |
| `timeout.reconciliation.jitter` | Spreads out the periodic schedule |
| Webhook delivery/retry | Path for Git provider to send or retry events |
| Webhook refresh jitter, if supported by version | Spreads out refreshes from a webhook burst |
| Self-heal delay/backoff | Pace of drift correction per policy |
| Retry backoff | Interval between retries of a failed operation |
| Repo-server request timeout | Limit on a single source-processing request |
| CLI wait timeout | Duration the caller waits for a condition |

Changing one item does not automatically change all the others. If Git is detected quickly yet a hook runs for 20 minutes, reducing reconciliation from 2 minutes to 30 seconds does not address the hook wait.

If live drifts while `selfHeal` is disabled, faster refreshes may show OutOfSync sooner without granting permission to fix drift. If the source fails to render, tighter polling may repeat errors more often.

When diagnosing "Argo CD is slow," first identify whether the delay lies in receiving signals, queue wait, source processing, apply, or reaching health.

## 6. Checking where configuration is actually loaded

Read the installation's ConfigMap and workloads:

~~~shell
kubectl -n argocd get configmap argocd-cm -o yaml
kubectl -n argocd get deployment,statefulset
~~~

Inspect the manifests of `application-controller` and `repo-server` to see where they pull values from. In current official manifests, the relevant values are injected into containers via environment variables referencing the ConfigMap. [application-controller manifest](https://github.com/argoproj/argo-cd/blob/master/manifests/base/application-controller/argocd-application-controller-statefulset.yaml), [repo-server manifest](https://github.com/argoproj/argo-cd/blob/master/manifests/base/repo-server/argocd-repo-server-deployment.yaml)

Changing the ConfigMap does not automatically update environment variables of running containers. Configuration docs require restarting `repo-server` and `application-controller` after changing the corresponding reconciliation settings. Perform rollouts according to your installation method, resource names, and operational procedures.

With the default installation, illustrative commands might be:

~~~shell
kubectl -n argocd rollout restart deployment argocd-repo-server
kubectl -n argocd rollout restart statefulset argocd-application-controller
~~~

Do not run these commands verbatim if your controller is a Deployment, renamed by a chart, or managed by an operator. First identify the exact resources and put configuration into the real managing source so changes are not overwritten.

This is an Argo CD instance-level adjustment affecting many Applications. Lab exercises changing these parameters need an isolated test Argo CD instance or a well-defined operational scope; do not treat it as a setting for a single Application.

## 7. Git webhooks shorten the detection wait

Instead of waiting solely for the next poll, the Git provider sends an event to Argo CD when a push or supported source event occurs.

Illustrative path:

~~~text
Push to repository
       |
       v
Git provider sends HTTP webhook
       |
       v
Ingress / proxy to argocd-server /api/webhook
       |
       v
Verify and identify relevant repository/ref
       |
       v
Request refresh for matching Applications
       |
       v
Normal reconciliation flow and sync policy
~~~

The payload does not become manifests to apply directly. Argo CD still processes the source configured on the Application. Nor does a webhook alter `targetRevision` to a new commit if the Application pins another commit.

If the Application is in manual mode, webhooks can help update OutOfSync status sooner; they are not permission to bypass manual sync decisions. If automated sync is enabled, operations remain subject to current execution conditions.

Webhook documentation describes the `/api/webhook` endpoint and supported Git providers. [Webhook Configuration](https://argo-cd.readthedocs.io/en/stable/operator-manual/webhook/)

## 8. Illustrative GitHub webhook configuration

For GitHub, prepare the following details:

| Item | Illustrative value or requirement |
| --- | --- |
| Payload URL | `https://argocd.example.com/api/webhook` |
| Content type | `application/json` |
| Events | Push appropriate for Git source tests |
| Secret | Shared value between provider and Argo CD |
| Network path | Provider can reach the endpoint over HTTPS |

The URL above is an example and must be replaced with a real endpoint. If Argo CD is deployed under a base path or proxy rewrite, verify the final URL reaches the right handler. An endpoint returning login HTML or a homepage is not proof the webhook was processed.

GitHub requires JSON content type for the integration documented by Argo CD. Do not send fabricated payloads missing headers and conclude the provider is incompatible.

The corresponding secret entry in `argocd-secret` uses the key:

~~~yaml
stringData:
  webhook.github.secret: REPLACE_WITH_SHARED_WEBHOOK_SECRET
~~~

This is a configuration snippet, not a complete Secret to overwrite the existing object. Use the environment's secret management mechanism; do not commit real plaintext values into configuration repositories. GitLab's key is `webhook.gitlab.secret`; other providers have their own verification methods, so follow documentation for the specific type.

A webhook secret is not a Git repository access token, the Argo CD admin password, or repo-server SSH credentials. They serve different flows.

## 9. Verifying webhooks stage by stage

After configuring, use a real push event in a test repository and inspect deliveries at the provider.

Verify across layers:

1. The provider generated a delivery for the right event and repository.
2. The request targeted the right URL with the expected content type and headers.
3. DNS, TLS, and proxy paths allowed the request to reach the handler.
4. Argo CD accepted verification per configuration.
5. The event's repository/ref matched the Applications needing refresh.
6. The controller observed the revision and evaluated the Application.
7. If a sync ran, the operation and resources reflect the expected outcome.

An HTTP success code speaks only to receiving the request per handler semantics; it does not prove an Application was refreshed, much less that rollout completed.

If retrying is needed, use the provider's redelivery feature and note which delivery was resent. That sends another signal for the same event; it does not create a new commit. After redelivery, still verify revision and Application status.

Avoid using an empty POST command to the endpoint as an end-to-end check. It tests only part of the network path or how the handler rejects invalid requests, and does not fully simulate provider-signed/verified events.

## 10. Why a webhook is received yet the Application has not changed

Plausible scenarios include:

| Scenario | Interpretation |
| --- | --- |
| Application pins commit A | Pushing B does not automatically move `targetRevision` from A to B |
| Push to a different branch | Tracked ref may not have changed |
| Commit edits only docs | Application manifests may be unchanged |
| Manifest path filtering excludes the event | No relevant input path changed per configuration |
| Application already Synced with same manifests | No new operation needed |
| Automated sync disabled | Updates evaluation only, does not auto-apply |
| Sync window blocks | Change detected but sync not yet permitted |
| Source render error | Signal received but no valid desired manifests yet |

When a branch and tag share the same name, check carefully which ref is actually tracked. Some webhook handling may refresh Applications with a matching ref name without implying that ref must switch content on a branch event.

Webhooks are also not a tool that automatically updates image tags in YAML. Pushing a regular container image while manifests still use the same image string does not automatically become a commit changing the Deployment. If using OCI artifacts as a manifest or chart source, that is a different source and webhook type requiring configuration per supported version.

## 11. Keeping polling as a complementary reconciliation path

Webhooks can be delayed or lost due to changed endpoints, mismatched secrets, network errors, disabled deliveries, or misconfigured providers. Periodic polling gives the system an ongoing chance to detect source changes when the event path has issues.

For many environments, a sensible choice is webhooks for low latency paired with a sufficiently sparse periodic interval to balance load. Specific values must be based on requirements and metrics of the installation.

Setting:

~~~yaml
data:
  timeout.reconciliation: "0"
~~~

disables the corresponding periodic polling mechanism. It does not mean all reconciliation is disabled. Cluster resource events, Application changes, or other refresh requests remain separate streams.

When using `0`, you must also check impacts on repo-server revision caching and related cache configuration in that version. Do not use `0` as a way to "pause automated deployments"; automated policy and other trigger sources must still be managed.

The Argo CD FAQ describes disabling polling along with considerations, and suggests choosing a longer interval if you want to reduce polling while using webhooks. [FAQ on repository check frequency](https://argo-cd.readthedocs.io/en/stable/faq/#how-often-does-argo-cd-check-for-changes-to-my-git-or-helm-repository)

## 12. Distinguishing periodic jitter from webhook jitter

In supported versions, webhooks also have separate refresh-distribution settings:

~~~yaml
data:
  webhook.refresh.jitter: "30s"
  webhook.refresh.jitter.threshold: "10"
~~~

This example illustrates adding a random delay of up to 30 seconds for a webhook burst affecting multiple Applications per the supported threshold. According to current documentation, with a threshold of 10, jitter applies when the number of affected Applications exceeds the threshold—not necessarily when it is exactly 10.

Check two points:

- Does the running Argo CD version support these keys?
- Which component loads the configuration, and is a rollout required per the installation method?

`timeout.reconciliation.jitter` distributes the periodic schedule; `webhook.refresh.jitter` distributes refreshes from webhooks. Changing one key does not automatically control the other flow.

When a large merge in a monorepo affects hundreds of Applications, a webhook can enqueue them all at once. Webhook jitter spreads that wave out at the deliberate trade-off of added wait time. [High Availability: Webhook Reconciliation Jitter](https://argo-cd.readthedocs.io/en/stable/operator-manual/high_availability/#webhook-reconciliation-jitter)

Do not enable a delay mechanism and then use the lack of immediate processing to conclude webhooks are broken. Record the configuration in your measurement log to explain the results.

## 13. Cache and manifest paths affect observation

Reconciliation does not mean re-cloning the entire repository and re-rendering every Application every time. Argo CD uses caching and optimizations to reduce redundant work.

In a monorepo, the `argocd.argoproj.io/manifest-generate-paths` annotation helps describe relevant input paths. Illustrative example:

~~~yaml
metadata:
  annotations:
    argocd.argoproj.io/manifest-generate-paths: .;../shared
~~~

Relative paths are resolved relative to the Application's source path; shared dependencies must be listed if they participate in rendering. Listing only `.` while an overlay pulls bases from another directory may prevent important changes from being considered as expected.

Path support from webhooks depends on the provider, changed-files metadata, and version. Do not assume an annotation produces the exact same effect across every source type or Git system.

Use this optimization after knowing the data paths and having test cases for changes in both the main directory and shared directories. [Monorepo Scaling Considerations](https://argo-cd.readthedocs.io/en/stable/operator-manual/high_availability/#monorepo-scaling-considerations)

When troubleshooting, do not wipe all of Redis or spam hard refreshes as a first resort. Identify which cache, revision, and inputs are being used. Hard refresh actively bypasses cache benefits, can increase load, and will not fix misconfigured paths or source permissions.

## 14. Designing measurements without interfering

A common mistake is measuring polling detection time by repeatedly running:

~~~shell
argocd app get timing-lab --refresh
~~~

The `--refresh` flag itself requests an evaluation, causing the measurement to no longer reflect only polling or webhooks. Results may look fast without proving the studied flow works as intended.

During natural measurement, use read commands that do not force a refresh:

~~~shell
argocd app get timing-lab --app-namespace argocd -o json
~~~

Record milestones:

| Milestone | Data to save |
| --- | --- |
| T0 | Push accepted by provider and full commit SHA |
| T1 | Webhook sent/received, if applicable |
| T2 | Argo CD compared against target revision |
| T3 | Operation started, if auto-sync enabled |
| T4 | Apply finished or operation ended |
| T5 | Application health/tests passed, if workload present |

T2−T0 measures source detection/evaluation, which differs from T5−T0 measuring time to an application condition.

If you must run a refresh to diagnose after waiting too long, clearly note that from that point onward the measurement involved intervention. A result after manual refresh cannot be attributed solely to the earlier webhook.

## 15. Preparing the hands-on lab with a ConfigMap

Use a dedicated Application named `timing-lab`, workload namespace `timing-lab`, and a dedicated Git branch. Source resource:

~~~yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: reconciliation-marker
  namespace: timing-lab
data:
  release: A
~~~

Configure the Application pointing to the right repository/path. To separate detection from deployment, start with manual sync and no automated policy enabled. You can sync baseline A before starting measurements, then verify revision and live value.

Prepare a test matrix:

| Run | Effective polling | Webhook | Auto-sync | Goal |
| --- | --- | --- | --- | --- |
| A | Yes | Not sent for lab repository | Off | Observe periodic detection |
| B | Unchanged | Configured | Off | Observe event-driven refresh |
| C | Unchanged | Configured | Enabled in lab | Separate detection from operation |
| D | Lab webhook path broken in controlled way | Unreachable | Off or policy noted | Observe fallback polling path |

Do not alter global timeouts just to get initial numbers. Measure with the existing configuration, then make adjustments in a separate test Argo CD instance if comparison is required.

Before each run, wait for the baseline to stabilize and record actual configurations. Do not substitute default docs for the installation's real data.

## 16. Run A: observing polling

With the lab repository not yet sending webhooks, change `release: A` to `release: B` in Git, commit, and push. Record T0 and the full SHA.

During observation:

- Do not click Refresh or Hard Refresh.
- Do not run sync commands.
- Do not edit the Application or live resources.
- Do not push additional commits to the same branch.
- Use read commands and logs/metrics to track the revision.

Once Argo CD has seen B, record T2. If manifests differ from baseline and automated is off, expect the Application to show the difference without automatically changing the live ConfigMap to B.

Repeat with a few commits making real changes to the ConfigMap. An empty commit or one editing files outside render inputs is not a good test case for measuring manifest change detection time.

Measurements do not need to match because pushes land at different points in the cycle alongside jitter and processing load. Do not treat the fastest single run as a commitment for every deployment.

## 17. Run B: observing webhooks

Return the baseline to a controlled state, configure a webhook for the lab repository, and verify delivery. Keep periodic timeout and jitter unchanged so only one primary factor varies.

Change `release` to a new value, commit, and push. Record T0, T1, and T2. Inspect server/controller logs alongside the provider's delivery ID.

If the Application is evaluated shortly after the webhook, you can conclude the event stream helped update faster in that trial when backed by corresponding evidence. If a periodic poll also landed near that time, do not rely solely on short latency to assign causality; inspect logs and deliveries for certainty.

With auto-sync disabled, the live ConfigMap does not automatically change merely because the webhook was accepted. This demonstrates that webhooks trigger refresh, while policy governs deployment.

When testing redelivery, record that run separately so it is not confused with a new push. Do not spam multiple retries if queues are busy; first identify which layer the initial request reached.

## 18. Runs C and D: testing deployment and the fallback path

**Run C:** Enable auto-sync for the lab Application at the real managing source, confirm policy is effective, and verify baseline stability. Push a new change with a distinct SHA. Measure separately when the revision is observed, when the operation starts, and when the live ConfigMap changes value.

With a ConfigMap, the exercise only proves configuration was deployed; there is no business service to confirm Healthy or user serving time. If replaced with a Deployment, add appropriate health milestones and application tests.

**Run D:** Within the scope of the lab repository's webhook, create an undeliverable condition or temporarily disable just that test webhook. Keep polling active. Push a new change and observe it being detected via the periodic path.

Afterward, restore the lab webhook and re-verify delivery. Do not break a production webhook to construct a test case, and do not disable system-wide polling just to prove webhooks work.

Run D's results help answer whether fallback detection time meets operational requirements. If choosing a very long interval to reduce load, understand that the wait when webhooks fail will also be longer.

## 19. Observing load before and after tuning

Useful metrics include:

| Metric group | Question |
| --- | --- |
| Reconciliation duration | How long does the controller take to process an Application? |
| Queue depth and wait time | Is work backing up before being processed? |
| Git requests and fetch errors | Are polling or webhooks causing load/errors on the source? |
| CPU, memory, throttling | Which component lacks capacity? |
| Redis/cache | Did hit rates and access latencies change? |
| Render duration | Are Helm/Kustomize/plugins dominating total time? |
| Operation and health | Does remaining latency lie in deployment or runtime? |

Per the current metrics catalog, `argocd_app_reconcile` describes reconciliation performance, `argocd_git_request_total` counts repo-server Git requests, and `argocd_app_sync_total` reflects sync history. They are not the same counter. [Argo CD Metrics](https://argo-cd.readthedocs.io/en/stable/operator-manual/metrics/)

Check metrics for the exact version before writing queries. In multi-replica/sharded setups, collect from all relevant components; one lightly loaded Pod does not prove the entire system is idle.

Adjust concurrency or rate limits only after identifying the bottleneck. Increasing workers can push load onto the Git provider or Kubernetes API without reducing overall desired time.

## 20. Stage-by-stage diagnosis

| Symptom | Priority check |
| --- | --- |
| Timeout changed yet behavior unchanged | Config source, env/args, rollout of required components |
| Webhook has no deliveries | Event config, repository, and webhook status at provider |
| Delivery fails DNS/TLS | Network path, certificates, URL, and proxy |
| Delivery returns verification error | Provider-specific secret, synced value, and headers/payload |
| HTTP succeeds yet app does not refresh | Matching repository/ref, path filters, version support |
| Refresh shows new revision yet no sync | Automated policy, sync window, current operation |
| Sync starts yet takes long to become Healthy | Hooks, waves, workload controllers, and readiness |
| CPU rises when interval decreases | Periodic workload volume, renders, Git requests, and queues |
| Polling disabled yet reconciles still happen | Resource event stream, Application changes, or other refreshes |
| Polling slow after webhook fails | Chosen fallback interval, source cache, and processing load |

A repository connectivity error is not fixed by sending more webhooks. A Deployment failing readiness is not fixed by reducing jitter. Apply changes at the layer causing the delay rather than adjusting every clock simultaneously.

Do not confuse Application webhooks with webhooks serving ApplicationSet generators. ApplicationSet has its own webhook flow for generating/updating Applications; receiving events at one endpoint does not prove the other flow is configured.

## 21. Completion criteria

The lesson is complete when you can present:

- Effective timeout and jitter, their configuration source, and how they are loaded.
- Webhook endpoint, provider, events, verification mechanism, and delivery evidence.
- Differences between refresh, automated sync, self-heal, and retry.
- A measurement table separating detection time from apply/health time.
- Results from a polling run, a webhook run, and a fallback run.
- Before/after load metrics if configuration was tuned.
- How test settings or webhooks were restored to a known state.

Self-check questions: "Does setting a 120-second interval guarantee applications release within 120 seconds?", "Webhook succeeds yet the Application pins an old commit—what happens?", and "Does disabling polling stop all automation?"

By tracing signal paths and stage-by-stage evidence, you can choose intervals, jitter, and webhooks appropriately while clearly understanding detection latency, fallback resilience, and operational cost.
