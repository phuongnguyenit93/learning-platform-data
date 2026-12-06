# Tuning Polling, Requeue, and Webhooks per Generator Source

An ApplicationSet needs to detect when a generator source changes to generate or update the right set of Applications. Detection mechanisms differ across Git, pull requests, SCM discovery, the cluster registry, and plugin services.

Tuning an interval can reduce wait time, but it also increases request volume and reconciliation work. If the bottleneck lies in caching, the work queue, or the workload sync step, faster polling will not necessarily update the application any faster.

This lesson belongs to the **ApplicationSet Operations** chapter of the **DEVOPS_ARGO_CD** module. It guides you on reading trigger sources, setting requeue per generator, configuring the appropriate webhook path, and measuring results from the source to the Application instead of looking only at workload status.

## 1. Distinguishing Source Detection, Application Generation, and Workload Sync

A change typically goes through multiple steps:

```mermaid
flowchart LR
    A[Generator source changes] --> B[Event or polling detects change]
    B --> C[ApplicationSet enters queue]
    C --> D[Read source and render parameters]
    D --> E[Create or update Application]
    E --> F[Argo CD reconciles workload source]
    F --> G[Sync according to policy]
    G --> H[Workload reaches desired state]
```

`requeueAfterSeconds` pertains to the rescheduling interval of the generator/ApplicationSet. It does not by itself guarantee that the workload is Healthy within that timeframe.

### Three Different Measurement Questions

| Question | Evidence to Read |
|---|---|
| Has the new source been read by the generator? | Source revision/response, ApplicationSet logs and conditions |
| Has the Application been created/updated correctly? | Application spec/metadata and identity set |
| Has the workload been synced and become operational? | Application revision/operation and live resources |

If the lab uses manual sync, the ApplicationSet may have already updated the Application while the workload remains in its old state. This is not inherently a polling error.

### Tracked Revisions Determine Which Changes Are Relevant

A Git generator pinned to a commit does not automatically pick up new commits on `main`. A PR generator with a label filter does not treat every new PR as a member. A cluster selector only cares about the subset of registry entries matching its criteria.

Verify scope, ref, and filters before shortening an interval to chase a change that does not belong to the tracked source in the first place.

## 2. Polling, Requeue, and Events Are Distinct Concepts

**Polling** means re-checking a source for changes. **Requeue** means scheduling the ApplicationSet for reprocessing. An **Event** from Kubernetes or a webhook can put an object into the queue earlier than its periodic schedule.

A reconciliation can be triggered by multiple causes, not solely by a single generator's timer.

### An Interval Is Not an Independent Cron Stream per Source

ApplicationSet reconciliation processes generator configurations to compute the desired set of Applications. When multiple sources live in the same structure, a fast schedule on one source can cause the entire recalculation loop to run more frequently than the author intended.

Do not read `git: 60` and `plugin: 600` as two independent schedulers guaranteed to call each service separately at those exact cadences.

### Do Not Place Requeue in an Arbitrary Location

Git example:

```yaml
generators:
  - git:
      repoURL: https://git.example.com/platform/catalog.git
      revision: main
      requeueAfterSeconds: 180
      files:
        - path: registrations/dev/catalog.json
```

The field belongs to the corresponding generator type's configuration. Do not add it under `spec.template`, `spec.template.spec.syncPolicy`, or any unsupported generator expecting it to take the same effect.

### Error Schedules May Differ from Success Schedules

The controller has separate handling paths and retries for validation/generation errors. A 60-second interval in YAML does not prove that every error is retried strictly every 60 seconds.

Read conditions, errors, and actual schedules in the logs for the running version. Do not aggressively speed up retries across the board when a source is rate-limiting or credentials have expired.

## 3. Orientation Table by Generator Source

The defaults below reflect current documentation/code for identification purposes and do not replace inspecting your actual installation:

| Generator | Primary Mechanism to Consider | Common Default & Tuning |
|---|---|---|
| List | Changing the ApplicationSet/source managing the manifest | No separate external source polling for inline List |
| Cluster | Events from watched cluster Secrets/registry | Do not set Git/PR schedules for this source |
| Git directory/file | Periodic requeue, repo-server/cache, webhook support | Typically 3 minutes; supports requeueAfterSeconds |
| Pull Request | Provider API, requeue, and PR/MR webhook support | Typically 30 minutes; supports requeueAfterSeconds |
| SCM Provider | Repository/branch scanning via provider API | Typically 30 minutes; check field/version support |
| Cluster Decision Resource | Reading the decision resource on requeue | Typically 3 minutes; supports requeueAfterSeconds |
| Plugin | Calling the HTTP service on requeue | Typically 30 minutes; supports requeueAfterSeconds |
| Matrix/Merge | Aggregating child generator schedules | Must check effective shortest schedule and full recalculation cost |

### Inline List Does Not Automatically Fetch New Data from Git

If an ApplicationSet uses List and that manifest lives in Git, a GitOps mechanism is needed to manage updates to the ApplicationSet CR. List reads elements currently present in the CR; it does not run its own Git fetch loop just because the file is stored in a repository.

The List code does not require a separate periodic requeue. [List generator implementation](https://raw.githubusercontent.com/argoproj/argo-cd/stable/applicationset/generators/list.go).

### Cluster Generator Has Its Own Event Path

The Cluster generator code uses cluster Secret events to re-enqueue related ApplicationSets rather than polling Git. [Cluster generator implementation](https://raw.githubusercontent.com/argoproj/argo-cd/stable/applicationset/generators/cluster.go).

If registry labels change without changing the result, check the Secret/selector and controller scope before adding a timer field that is not part of the schema.

### There Is No Single Global Default Replacing All Source Types

The controller's default requeue configuration is used by the corresponding generators. PR/SCM/Plugin generators may have their own defaults in code; do not assume changing one global key will alter all of them in the same way.

Prefer expressing intervals on the specific source that needs adjustment when the field is supported and the requirement truly belongs only to that source.

## 4. Git Generator: Interval, Ref, and Revision Cache

Example choosing 180 seconds:

```yaml
git:
  repoURL: https://git.example.com/platform/catalog.git
  revision: main
  files:
    - path: registrations/dev/catalog.json
  requeueAfterSeconds: 180
```

The Git generator retrieves directory/file lists via the repo-server. The revision cache can prevent a check from seeing a new commit immediately even after a reconcile loop runs. [Git Generator — Git Polling Interval](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Generators-Git/#git-polling-interval).

### Reducing the Interval Before Measuring Cache May Only Add Work

If an ApplicationSet checks every 30 seconds while reads still resolve the branch through a valid cache entry, increasing check frequency does not guarantee reading a new SHA on every cycle.

Determine whether the controller ran, what revision the source returned, and which cache is involved. Do not change every system-wide timeout or cache setting just because one app has not been created yet.

### Generator Revision Differs from Workload Revision

A data file in `catalog/main` might reference a workload at a specific SHA. Detecting the new file and Argo CD reading the workload revision are two separate steps.

When investigating, record both the catalog revision and the final `targetRevision` in the Application. Seeing only that the workload hasn't changed does not tell you whether the generator is slow or the user simply hasn't synced.

### Global Default Intervals Require Scope Evaluation

An installation may declare the following in `argocd-cmd-params-cm`:

```yaml
data:
  applicationsetcontroller.requeue.after: "3m"
```

This is an example controller configuration key; `"3m"` is a duration, unlike `requeueAfterSeconds` which takes an integer number of seconds. Check how Helm, the operator, or manifests pass configuration to the process and the corresponding reload procedure. [argocd-cmd-params-cm example](https://argo-cd.readthedocs.io/en/stable/operator-manual/argocd-cmd-params-cm-yaml/).

Do not simply confirm that the ConfigMap changed and conclude the controller is using the new value.

## 5. Pull Request and SCM Provider: Think in Terms of API Budget

The PR generator queries repository PRs/MRs and returns parameter sets based on filters. SCM Provider can scan many repositories and branches, so the number of requests per cycle does not equal the number of ApplicationSets.

Partial example of a GitHub PR configuration:

```yaml
pullRequest:
  github:
    owner: example-org
    repo: preview-lab
    labels:
      - preview
    tokenRef:
      secretName: preview-provider-token
      key: token
  requeueAfterSeconds: 600
```

Real Secrets are supplied via a credential management mechanism; do not store tokens in this manifest.

### PR Uses Webhooks for the Right Membership and Revision Events

Webhooks must cover relevant events such as opening/closing PRs, changing labels, or updating content depending on the provider and version. Receiving only push events may fail to reflect when a PR has a `preview` label added or removed.

The PR documentation describes default polling and supported GitHub/GitLab webhook events. [Pull Request Generator — Webhook Configuration](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Generators-Pull-Request/#webhook-configuration).

### SCM Discovery Does Not Automatically Use All PR Webhooks

Do not treat a working PR webhook as proof that creating a new repository or adding a branch in SCM Provider will be detected immediately. Verify the exact event capabilities of the source/provider and keep appropriate polling for changes lacking an event path.

Current SCM Provider code has `requeueAfterSeconds` and a 30-minute default. [SCM Provider generator implementation](https://raw.githubusercontent.com/argoproj/argo-cd/stable/applicationset/generators/scm_provider.go).

### Lower Frequency Does Not Fix Bad Credentials or Filters

A token lacking repository read permissions, TLS errors, or non-matching filters must be fixed at the appropriate layer. Shortening the interval does not grant extra permissions or make different labels evaluate as equal.

When a provider rate-limits requests, record the credential scope, endpoint, response/rate-limit headers, and actual request volume; do not return an empty success list to mask a source error.

## 6. Decision Resource and Plugin: Requeue Does Not Replace Source Quality

Decision Resource example:

```yaml
clusterDecisionResource:
  configMapRef: placement-decision-contract
  name: workload-lab-decision
  requeueAfterSeconds: 180
```

The generator checks the decision resource once properly integrated; the interval does not make an external placement controller update its status any faster. [Cluster Decision Resource Generator](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Generators-Cluster-Decision-Resource/).

### Plugins Have Their Own Request Timeout

```yaml
plugin:
  configMapRef:
    name: catalog-generator-plugin
  input:
    parameters:
      profile: training
  requeueAfterSeconds: 300
```

The plugin ConfigMap can set `requestTimeout` in seconds for a single HTTP call. This is not the same parameter as the re-check interval. The HTTP contract and check schedule of the Plugin are described in [Plugin Generator](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Generators-Plugin/).

### Do Not Blindly Poll Faster Than Useful Data Updates

If upstream only publishes a snapshot every 10 minutes, calling the plugin every 5 seconds can increase load without yielding fresher data. Measure source freshness and processing cost before choosing an interval.

Plugin code must handle repeated calls idempotently. Do not place a provisioning or migration side effect inside every `getparams` call without a dedicated coordination mechanism.

### Keep Empty Results Distinct from Source Errors

A Decision with no clusters or a plugin returning an empty `output.parameters` list can alter membership. Timeouts, 403s, or malformed JSON should not be interpreted as "no apps left" just to make the controller look successful.

Verify the actual behavior of your installation and lifecycle policies in a lab when the source is empty or erroring; do not test by emptying production data.

## 7. Matrix, Merge, and Multiple Generators Share the ApplicationSet Schedule

Combined structures must be evaluated for both requeue behavior and the number of source calls.

Suppose a Matrix uses PR and Plugin:

```text
PR requeue: 600 seconds
Plugin requeue: 60 seconds
One cycle has 20 PRs needing plugin enrichment
```

Do not assume PR is only read every 600 seconds while Plugin runs independently every 60 seconds. The ApplicationSet recalculation loop may query sources and invoke the plugin multiple times depending on the parameter structure.

### The Shortest Schedule Can Pull Other Sources Along

Matrix and Merge code takes the shortest effective requeue interval from child generators, ignoring sources that do not require their own periodic schedule. [Matrix scheduling implementation](https://raw.githubusercontent.com/argoproj/argo-cd/stable/applicationset/generators/matrix.go), [Merge scheduling implementation](https://raw.githubusercontent.com/argoproj/argo-cd/stable/applicationset/generators/merge.go).

When structures are nested, compute the schedule from the actual sources being used. Do not look only at a single `requeueAfterSeconds` near the top of the file.

### Events Also Trigger the Entire Reconciliation Loop

A webhook or Kubernetes event can trigger a processing loop earlier than the timer. A source with a long interval can still be read during a cycle triggered by another source.

If load or lifecycle isolation is truly required, you may need to reconsider the ApplicationSet structure or introduce a source service/cache rather than merely changing timers.

### Estimate Cost by Fan-Out

One provider request may be paginated. A plugin generator behind a Matrix may receive a request for each input set. Cost per cycle must be measured against actual repositories, PRs, branches, and clusters rather than assuming one fixed unit for every generator.

Record the resulting Application count as well to see if a polling change causes the system to process a larger set than intended.

## 8. The ApplicationSet Webhook Is a Separate Path

Webhooks can reduce polling wait times for supported sources and events. You must configure a route to the ApplicationSet webhook server, not just the Argo CD API server webhook meant for Applications.

Example routing diagram:

```text
GitHub/GitLab
→ HTTPS host dedicated to ApplicationSet
→ /api/webhook
→ Verified Ingress/Gateway
→ ApplicationSet webhook Service
→ controller enqueues related ApplicationSets
```

Service names and ports depend on the installation; read your actual inventory and chart/manifest configurations before creating routes.

### Same Path Does Not Mean Same Backend

Two hosts can both use `/api/webhook` while routing to different services. A successful request to the Argo CD API server does not prove the ApplicationSet webhook received it.

The Git generator documentation distinguishes the two webhooks and explains events, JSON content type, and shared secrets. [Git Generator — Webhook Configuration](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Generators-Git/#webhook-configuration).

### A Refresh-Triggering Payload Is Not Automatically a Trusted Manifest Source

A webhook is a signal requesting a check of the relevant source. Do not treat it as an API allowed to push arbitrary manifests for deployment while bypassing Git, provider, or source policies.

Having a valid signature does not replace commit permissions, reviews, or generator filters.

### Choose Events Based on the Change You Need to Detect

| Source/Change | Events to Evaluate |
|---|---|
| Git directory/file changed on tracked ref | Push and the receiver's repo/ref mapping capability |
| PR/MR opened or closed | Supported PR/MR lifecycle events |
| PR label changed affecting membership | Provider label/update events |
| PR receives new commits | Provider synchronize/update events |
| Custom Plugin/Decision source | Do not assume Git/PR webhooks are meaningful for this source |

Do not subscribe to every event just to be safe. Start from the change types and verified support capabilities of your installation.

## 9. Webhook Credentials Differ from Source-Reading Credentials

There are two authentication directions:

```text
Provider → webhook server: signature/shared secret authenticates the event
Controller → Git/provider/plugin: credentials read data or call APIs
```

A valid webhook does not grant the controller permission to read a private repository. A working repository read token likewise does not authenticate incoming webhook requests from the Internet.

### Declare Secrets Using the Active Management Mechanism

In the documented configuration, provider webhook keys reside in `argocd-secret`, such as `webhook.github.secret` or `webhook.gitlab.secret`. Supply values through an appropriate secret manager or GitOps secret mechanism; do not commit real plaintext values into examples or Git.

Reload the receiving component according to the instructions for your exact version and installation method. Verify that new requests authenticate properly after changes rather than only checking that the Secret object contains the key.

### Observe Delivery First Before Concluding Reconciliation

Record the delivery ID, timestamp, event/action, repository/ref, HTTP status, and receiving backend. Then correlate them to the reconcile logs of the right ApplicationSet and the post-processing Application contents.

HTTP 2xx is only one piece of evidence. The event might not match the ref/filter, or reconciliation might run while the source/cache has not yet returned new data.

### Keep Polling as an Intentional Fallback Re-Check Path

Webhooks can be dropped, delayed, or misconfigured for certain event types. Do not use a value like `0` to disable polling across the board if the schema/implementation does not clearly define its meaning and recovery behavior has not been verified.

Choose a fallback re-check interval suited to your source budget and operational needs; do not assume "we have webhooks" means you no longer need to consider event completeness.

## 10. Choose Intervals Based on Goals and Cost

Define goals first, for example:

```text
Dev registration changes should appear in Applications within a few minutes.
Preview PRs need fast response after valid events.
Org-wide repository scanning can tolerate slower updates.
Production workloads only sync according to the chosen release workflow.
```

Goals must separate Application update latency from application rollout time.

### A Simple Load Estimation

If there are `N` similar ApplicationSets, each cycle requires `Q` requests, and the interval is `T` seconds, the average background load is roughly:

```text
requests/second ≈ N × Q / T
```

For example, `N=100`, `Q=10`, `T=300` yields about 3.3 requests/second, excluding webhooks, retries, variable pagination, or combined generators.

Lowering `T` from 300 to 30 increases this load component by roughly 10x in this simple model. This is an estimate and does not replace measuring against the real provider and controller.

### Latency Is Not Just Timer Wait Time

It can be broken down as:

```text
Source updated
+ polling/event wait
+ queue and rate limiting
+ ref/cache resolution, API reads, and parameter generation
+ Application write
+ workload render/sync/rollout if applicable
```

If the queue is long or the source is returning 429s/timeouts, shortening the interval can increase contention. If the source is already fresh but manual sync has not run, the interval will not solve the remaining step.

### Change a Small Group and Keep a Rollback Plan

Prefer measuring on a single ApplicationSet or a small group sharing a source. Record before/after configurations, scope, check counts, observed latency, and error rates.

Only expand the scope once results meet the goal at an acceptable load. There is no need to alter global defaults for every generator just because one dev team wants faster updates.

## 11. Observing Actual Schedules and Data Freshness

ApplicationSet conditions help read parameter generation or validation errors. Reconcile logs show start/end timestamps and expected requeue intervals depending on the version.

The controller can handle events and validations through different paths, so logs will not necessarily align to a strictly uniform time series. [ApplicationSet controller implementation](https://raw.githubusercontent.com/argoproj/argo-cd/stable/applicationset/controllers/applicationset_controller.go).

### Do Not Use lastTransitionTime as a Counter for Every Check Cycle

A condition that remains `True` may not update its transition time across multiple reconciliations. To know when each cycle ran, use appropriate logs/metrics instead of reading an unchanged condition timestamp.

Similarly, the removal of a refresh annotation only shows that the corresponding processing step ran; you still need to check the source output and final Application.

### Useful Metrics

| Documented Metric | Question It Helps Answer |
|---|---|
| `argocd_appset_reconcile` | How long did the reconcile cycle take? |
| `argocd_appset_info` | What is the ApplicationSet's resource update status? |
| `argocd_appset_owned_applications` | Did the set of apps it owns change? |

Cross-check the metrics and labels actually exposed in your running version. Reconcile metrics do not by themselves measure the full end-to-end time from commit to a Healthy workload. [Application Set Controller metrics](https://argo-cd.readthedocs.io/en/stable/operator-manual/metrics/#application-set-controller-metrics).

### Record Enough of a Timeline to Classify Slowness

```text
T0: authoritative source has a change, specific SHA/PR/snapshot
T1: webhook receives event if applicable
T2: ApplicationSet reconcile processes the source
T3: Application has desired spec/metadata
T4: sync begins if executed
T5: workload reaches observed target state
```

Comparing `T3 − T0` gives Application update latency. Only include up to `T5` if the question is truly end-to-end deployment time and the sync policy permits it.

## 12. Git File Lab: Measuring Polling Without Syncing the Workload

Use a dedicated lab instance, a real repository, and a pre-provisioned workload namespace `polling-lab-dev`. The `polling-generator-lab` project permits the proper repo, ConfigMap, and lab destination; the operator has permissions to read/update the ApplicationSet source per lab procedure.

File `registrations/catalog.json`:

```json
{
  "name": "catalog",
  "workloadPath": "workloads/catalog",
  "revision": "main",
  "releaseMarker": "poll-v1"
}
```

ApplicationSet:

```yaml
apiVersion: argoproj.io/v1alpha1
kind: ApplicationSet
metadata:
  name: polling-lab
  namespace: argocd
spec:
  goTemplate: true
  goTemplateOptions:
    - missingkey=error
  generators:
    - git:
        repoURL: https://git.example.com/training/polling-labs.git
        revision: main
        requeueAfterSeconds: 180
        files:
          - path: registrations/catalog.json
  template:
    metadata:
      name: 'polling-{{.name}}'
      annotations:
        example.com/release-marker: '{{.releaseMarker}}'
    spec:
      project: polling-generator-lab
      source:
        repoURL: https://git.example.com/training/polling-labs.git
        targetRevision: '{{.revision}}'
        path: '{{.workloadPath}}'
      destination:
        server: https://kubernetes.default.svc
        namespace: polling-lab-dev
```

Replace the URL consistently. The workload path contains a lab-specific ConfigMap; automated sync is not enabled. `releaseMarker` sits on the Application to observe the generation step without waiting for a rollout.

### 12.1. Verify the Baseline

After the source has been introduced to the lab, read:

```bash
kubectl get applicationset polling-lab -n argocd -o yaml
kubectl get application polling-catalog -n argocd -o yaml
```

The Application is expected to have marker `poll-v1` and the right project, repo, path, and namespace. Verify that no lab webhook is triggering the first polling measurement, or clearly document any other events that could interfere.

### 12.2. Change the Marker and Record the Timeline

Change `releaseMarker` to `poll-v2`, commit/push to `main`, and record the SHA and timestamp when the authoritative source changed. Do not edit the ApplicationSet CR or manually annotate refresh during the same measurement.

Watch reconcile logs and the Application until the new marker appears. Record `T0`/`T2`/`T3`, the actual revision, and any observed cache/queue factors.

A fast single update might simply coincide with an upcoming poll cycle; it does not prove every run will have that latency. Compare several small independent changes if you need to evaluate variance.

### 12.3. Test 60 Seconds for the Lab Source Alone

Change `requeueAfterSeconds` to `60` in the ApplicationSet's managed source, apply it, and verify that the process/object received the configuration. Editing the spec can itself trigger a reconcile, so wait for the baseline to settle before creating a new marker commit for the next measurement.

Compare Application update latency, request count, and reconcile duration. Do not draw conclusions solely from the reconcile immediately after changing the interval.

Do not change `timeout.reconciliation` or all global keys at once; if cache investigation is needed, run it as a separate test with its own evidence.

### 12.4. Intentional Refresh Is a Different Test

In a separate change, you can request a refresh:

```bash
kubectl annotate applicationset polling-lab -n argocd argocd.argoproj.io/application-set-refresh=true --overwrite
```

The Git refresh mechanism is documented to resolve the ref bypassing the corresponding revision cache. It does not sync the workload and is not a natural polling measurement.

Verify that the annotation was processed, the new source/marker reached the Application, and check any remaining specific errors. Do not repeatedly invoke refresh to mask an ununderstood source configuration or timer.

## 13. Webhook Lab: Correlating Delivery with Application Results

Prepare an HTTPS host pointing to the lab's ApplicationSet webhook service, with a provider shared secret supplied and loaded per your installation method. For GitHub, JSON payload and push events suit a Git source; for PR/MR, add the events required by the generator as covered in Section 5.

### 13.1. Verify Route and Receiver

Record the host/path, actual Service/port, TLS termination component, and webhook authentication component. Use cluster inventory tools to confirm the backend; do not infer it merely from a DNS name containing `argocd`.

Send a new marker change via Git/provider to the tracked source. Read the delivery ID, timestamp/status, receiver/reconcile logs, and the marker on the Application.

If the webhook hits the API server instead, fix the route to the proper receiver per design. Do not shorten polling to pretend the webhook configuration succeeded.

### 13.2. Do Not Use 2xx as the Sole Criterion

A complete result must connect:

```text
Event matching repo/ref/action
→ accepted by the right ApplicationSet receiver
→ processed by the right ApplicationSet
→ right source/revision read
→ Application receives desired marker/spec
```

If the goal includes the workload, run a lab sync after verifying the source and diff, then measure `T4`/`T5` as well. Do not lump both steps into a single "webhook deployment succeeded" result.

### 13.3. Test Polling When Webhooks Do Not Arrive

In a planned lab environment, make a change without sending a delivery or temporarily disable only the lab event path while keeping polling valid. Observe that the source is still detected via the re-check mechanism.

Restore the webhook configuration after the test and record the results. Do not alter shared production routes or delete credentials to simulate missed events.

## 14. Configuration Rollout and Incident Investigation

Before changing anything, record:

```text
Controller, CLI, and CRD versions:
Generator/provider/source scope:
Per-source intervals and related global defaults:
Combined generators and effective schedule:
Related cache/timeout/rate-limits:
Webhook host/backend/event/secret mechanism:
Git/Helm/operator source managing configuration:
Latency target, load baseline, and rollback plan:
```

### Common Failure Modes

| Symptom | What to Check |
|---|---|
| Polling faster but new commits do not appear | Ref, cache, actual source read, and queue |
| PR label changed but app did not change | Label/update events, filters, and provider permissions |
| SCM scan causes rate limits | Repo/branch count, pagination, token scope, and interval |
| Plugin called more often than expected | Matrix fan-out, shortest interval, and ApplicationSet-wide events |
| List does not auto-update from Git | Mechanism applying updated ApplicationSet manifests to the cluster |
| Webhook returns 2xx but app does not change | Receiver, repo/ref/action mapping, reconcile logs, and source result |
| CM config changed but schedule did not | Installation source, effective env/args, and process reload |
| Logs do not run evenly on timer | Events/retries/queue and actual processing duration |
| App updated but workload stays old | Manual/auto-sync, source revision, and workload operations |
| Faster polling makes apps disappear sooner | Source membership and lifecycle policy, not just the timer |

### Changing the Schedule Does Not Change Deletion Policy

When a PR closes, a file leaves a pattern, or a cluster leaves a selector, an Application may leave the desired set earlier because detection is faster. Deletion impact still depends on ApplicationSet policy, ownership/finalizers, and data retention requirements.

Do not use long intervals as a data-protection measure. Lock down lifecycle policies independently of source detection speed.

### Restore via the Authoritative Source

If a new interval increases errors or load without improving goals, revert the value in Git, Helm, or the operator managing the configuration and verify it takes effect. Do not merely patch live only for the authoritative source to overwrite it.

Before increasing concurrency or reducing system-wide caches, gather evidence of the corresponding bottleneck. A failed timer change does not prove every component needs speeding up.

## 15. Expected Outcomes

You should be able to identify which events or polling each generator uses, set requeue on the right field, and understand how combined schedules can cause multiple sources to be recalculated together. You must also distinguish ApplicationSet webhooks from API server webhooks, webhook credentials from source-reading credentials, and intervals from timeouts or sync policies.

A well-operated setup meets data freshness targets with acceptable request volume, provides a timeline from source to Application, and retains a fallback re-check path when events fail to arrive. When tuning, measure the exact layer experiencing delay and expand changes only after verifying a small scope.
