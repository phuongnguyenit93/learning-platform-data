# Choosing Webhooks or Polling for Source Change Detection

After CI updates the configuration repository and the change lands on the deployment branch, Argo CD needs to learn that the source has changed. Two common approaches exist: Argo CD checks periodically via polling, or the Git system sends a webhook requesting an earlier check.

This choice affects detection latency, load on Git and Argo CD, network connectivity paths, and resilience when notifications are lost. It does not replace sync policies, repository permissions, or application health checks.

This lesson focuses on Application Git sources while distinguishing ApplicationSet's application-generation flow. Configuration examples must be verified against your actual Argo CD version and installation setup.

## 1. Change Detection Is One Step in the Delivery Chain

A typical GitOps flow looks like:

~~~mermaid
flowchart LR
    A[CI builds artifact] --> B[Update config Git]
    B --> C[Review and merge]
    C --> D[Polling or webhook]
    D --> E[Refresh and compare]
    E --> F{Differences?}
    F -->|Yes| G[OutOfSync]
    F -->|No| H[Maintain matching state]
    G --> I[Sync per policy]
    I --> J[Kubernetes controller reconciles]
    J --> K[Verify health and runtime]
~~~

Within this chain, separate the concepts:

| Concept | Meaning |
|---|---|
| Source detection | Reason to re-check a repository or revision |
| Refresh | Re-read info and compute Application status |
| Compare | Diff desired manifests against live state per rules |
| Sync | Execute operation bringing resources to desired config |
| Health | Evaluate operational status of resources |
| Runtime verification | Check whether the service actually serves requests as expected |

A webhook does not mean "run a deploy command from the payload." For Applications, it is a signal telling Argo CD to refresh matching applications. In [Argo CD's webhook handler](https://github.com/argoproj/argo-cd/blob/master/util/webhook/webhook.go), matching checks the source and revision, then requests a refresh; sync policy still governs application control. When inspecting source code for behavior, select the tag matching your running version, since the development branch changes.

An Application with automated sync disabled still detects new commits and transitions to OutOfSync. Conversely, successfully receiving a webhook does not prove manifests rendered, resources synced, or health reached Healthy.

## 2. How Does Polling Work?

Polling means the system actively checks sources on a schedule. It does not require the Git provider to open inbound connections to Argo CD; Argo CD still needs outbound connectivity and valid credentials to read sources.

For Applications, key settings live in `argocd-cm`:

~~~yaml
data:
  timeout.reconciliation: "120s"
  timeout.reconciliation.jitter: "60s"
~~~

According to [automated sync documentation](https://argo-cd.readthedocs.io/en/stable/user-guide/auto_sync/#automated-sync-semantics), the defaults are `120s` with `60s` jitter, yielding a nominal maximum interval of three minutes. This configures the reconciliation cadence, not an SLA guaranteeing every change deploys within three minutes.

Jitter spreads out check times so many Applications do not wake up simultaneously. When troubleshooting, read your system's actual values; do not infer from "polls every three minutes" that every Application shares an exact 180-second timer.

### 2.1. Advantages

Polling fits well when:

- Argo CD sits inside a private network with no inbound webhook endpoint reachable from the Git provider.
- The organization accepts a bounded delay before detecting changes.
- Application counts and source rate limits allow periodic checks.
- You want a recovery mechanism independent of webhook delivery history.

If a notification is dropped while polling remains active, the next source check sees the latest state. This helps the system converge toward desired state, though it does not necessarily process every intermediate commit as a separate deployment.

### 2.2. Costs

Polling still generates work even when repositories do not change. That work can include fetching revisions, reading caches, generating manifests, and comparing state, depending on source type and cache state.

Lowering the interval from five minutes to ten seconds can dramatically raise workload. Do not assume that because "Git rarely changes," short polling intervals cost nothing.

Load does not scale solely with repository count:

- One repository may serve many Applications.
- One Application may have multiple sources.
- Applications may track different revisions or render options.
- Caching and request coalescing can reduce actual upstream source hits.
- Other events can also trigger refreshes outside polling intervals.

Thus dividing Application count by the interval is only a rough initial estimate of work rate, not an exact HTTP or Git request count.

## 3. How Do Webhooks Work?

A webhook is a notification sent by a source provider when a matching event occurs. For GitHub and Applications, the standard endpoint is:

~~~text
https://argocd.example.com/api/webhook
~~~

In GitHub, choose `application/json` content type and select events needed to detect Git changes, typically `push`. GitHub's shared secret is configured via `webhook.github.secret` in `argocd-secret`. [Argo CD's webhook guide](https://argo-cd.readthedocs.io/en/stable/operator-manual/webhook/) describes these settings.

Never use the web UI URL or sync API URL as a webhook endpoint. Never place an Argo CD admin token in Git webhook settings just to "authorize deploys."

### 3.1. Signals and Source State Are Two Different Things

An event signals that something is worth checking, while Git remains the source where Argo CD fetches desired configuration. Webhook payloads do not replace repository contents, Git read access, or Application specs.

If Git is unreachable, a fast webhook still cannot help Argo CD read manifests. If an Application pins an old fixed commit, pushing to `main` does not rewrite `targetRevision` to the new commit.

When a repository receives rapid consecutive pushes, an Application tracking a branch may converge straight to the newer state present at processing time. Do not treat webhooks as a strict queue guaranteeing "each commit triggers one ordered deployment."

### 3.2. Advantages

Webhooks generally shrink the wait before checks begin. They are especially useful when:

- Early change detection is required.
- Repositories change infrequently yet each change needs fast pickup.
- You manage many applications and want to avoid very short polling intervals.
- You can reliably operate the endpoint, ingress, and webhook authentication.

Webhooks also provide provider-side diagnostics: event type, delivery timestamp, response code, and retries. This helps link the evidence chain from push to refresh.

### 3.3. Costs and Limits

Webhooks add a network path and operational components:

~~~text
Git provider
  → DNS/TLS
  → firewall or gateway
  → ingress or reverse proxy
  → webhook handler
  → refresh queue
  → application controller
  → repo-server and Git
~~~

Any point along that path can introduce latency or failures. An HTTP 2xx reflects only HTTP-layer delivery as handled by the endpoint; it is not a receipt for completed sync.

Webhooks can be dropped, duplicated, delayed, or retried. Check your provider's delivery behavior instead of assuming every provider auto-retries. For instance, [GitHub does not automatically redeliver failed deliveries](https://docs.github.com/en/webhooks/using-webhooks/handling-failed-webhook-deliveries); you must redeliver manually or build custom handling.

## 4. Comparing the Three Deployment Patterns

| Criterion | Polling Only | Webhook Only | Webhook + Polling |
|---|---|---|---|
| Latency under normal path | Waits for next interval | Usually detects early | Usually detects early |
| Lost delivery | Independent of delivery | Needs separate recovery mechanism | Polling acts as fallback |
| Inbound connectivity to Argo CD | Not required for Git detection | Needs event ingestion path | Needed for fast path |
| Work when Git is unchanged | Periodic checks still run | Can reduce periodic checks | Depends on fallback interval |
| Operational complexity | Lower | Endpoint, auth, delivery, recovery | Adds endpoint, retains recovery path |
| Private network fit | Often simpler to arrange | Needs relay or suitable ingress path | Depends on network architecture |
| Convergence on lost events | Next poll | Not guaranteed by default | Next poll, if source is reachable |

For most systems needing fast detection while still recovering from lost events, webhooks combined with polling is a sensible starting point. This is a design recommendation, not a strict Argo CD requirement.

Polling-only remains a solid choice if latency budgets allow it and the organization wants the control plane kept on a private network. Webhook-only requires a deliberate decision: who notices lost events, after how long, and what actively re-reconciles the source?

### 4.1. Enabling Webhooks Does Not Automatically Reduce Polling Load

If you keep the polling interval unchanged, adding webhooks adds early refreshes without removing periodic checks. Its primary immediate benefit is lower latency.

To reduce periodic load, evaluate lengthening the fallback interval. That brings an explicit trade-off: when webhooks break, detection delay on the fallback path grows longer.

Do not set the interval to many hours while claiming "we have polling so dropped webhooks don't matter." Fallback detection latency must be measured and acceptable to operational requirements.

### 4.2. Choose from Requirements, Not Technology Names

A simple decision table:

| Condition | Direction to Consider |
|---|---|
| Network forbids inbound traffic and a few minutes' wait is fine | Polling |
| Fast response needed, secure endpoint available | Webhooks plus fallback polling |
| Source has strict API/Git rate limits | Webhooks, caching, and load-appropriate polling |
| No monitoring for failed deliveries | Avoid relying solely on webhooks |
| Thousands of apps in a monorepo | Measure fan-out, queues, cache, and both triggers |
| Application pins a fixed commit | Must update desired revision; triggers do not bump pinned revisions |

## 5. Designing a Detection Time Budget

Do not measure end-to-end time from push to Pod Ready and attribute all of it to webhooks or polling.

Break it down:

~~~text
t0: new commit or ref is ready at source
t1: event reaches endpoint, or polling turn arrives
t2: refresh starts processing
t3: source resolution and rendering succeed
t4: comparison status is updated
t5: sync starts
t6: sync finishes
t7: application meets health/runtime criteria
~~~

Different intervals carry distinct meanings:

- `t1 - t0`: trigger wait, spanning delivery or polling schedule.
- `t2 - t1`: queueing and scheduling.
- `t3 - t2`: source access, cache, and rendering.
- `t4 - t0`: change detection latency under your chosen operational definition.
- `t7 - t0`: full delivery time to runtime readiness.

This is a proposed measurement model for the lesson. In real deployments, timestamps may have to be correlated across multiple logs or metrics; not every version exports dedicated metrics per milestone.

### 5.1. Polling Example

Assume a fixed 300-second interval, no jitter, no errors, and commits arriving uniformly within the interval. Wait time until the next check ranges roughly from 0 to 300 seconds, averaging near 150 seconds under those assumptions.

That covers schedule wait alone—excluding queues, fetching, or rendering. With jitter or other events, actual distributions shift. Never treat this arithmetic as a hard SLA for the controller.

### 5.2. Fallback Path Example

An operations team sets targets:

~~~text
Normal webhook path:
  most changes are compared within one minute.

When webhooks fail:
  changes are still detected within the agreed fallback window,
  assuming Git and Argo CD operate normally.
~~~

If the fallback interval is 10 minutes plus jitter, the fallback target must include jitter and processing load. A webhook endpoint failing for 20 minutes does not mean an app waits 20 minutes if polling still works.

Conversely, if Git itself loses connectivity, both webhooks and polling may fail to read the new desired state. Two trigger paths do not create two independent copies of the repository.

## 6. Configuring Polling and Understanding Cache Effects

### 6.1. Read Actual Configuration Before Changing It

Example inspection command:

~~~bash
kubectl -n argocd get configmap argocd-cm \
  -o jsonpath='{.data.timeout\.reconciliation}{"\n"}{.data.timeout\.reconciliation\.jitter}{"\n"}'
~~~

The namespace may differ if Argo CD is installed elsewhere. If keys are unset, check your version's defaults and startup flags.

If deployed via Helm, Kustomize, or a repository managing Argo CD itself, update the managing source. Patching a GitOps-managed ConfigMap directly may be reverted on the next reconciliation cycle.

### 6.2. Changing Intervals Requires Updating the Right Components

[argocd-cm documentation](https://argo-cd.readthedocs.io/en/stable/operator-manual/argocd-cm-yaml/) notes that `timeout.reconciliation` also affects the repo-server's Git revision cache expiration, and changing it requires restarting both the repo-server and application controller appropriately. Never assume saving the ConfigMap means running processes immediately adopt the new value.

In environments using Deployments, StatefulSets, custom charts, or different resource names, target the exact workloads. Avoid blindly copying a command that restarts an entire namespace just to apply an interval change.

### 6.3. Why Not Disable Polling Mechanically?

Setting:

~~~yaml
data:
  timeout.reconciliation: "0"
~~~

disables timeout-based reconciliation for Applications. It does not disable every kind of reconcile, nor does it disable ApplicationSet generator intervals.

Per the same [configuration documentation](https://argo-cd.readthedocs.io/en/stable/operator-manual/argocd-cm-yaml/), when set to 0, repo-server's revision cache expiration falls back to the default cache expiration, which can default to 24 hours if not overridden. Therefore evaluate both triggers and caching before designing a webhook-only system.

Do not assume every refresh type, source type, and version handles caches identically. Verify in your running version using an actual source change and a lost-event test.

In particular, setting reconciliation timeout to 0 is not a safe way to freeze deployments during an incident. Automated sync, other events, and active operations remain separate factors. To pause a delivery stream, use controls suited to that scope rather than treating polling disablement as a pause button.

## 7. Configuring GitHub Webhooks Layer by Layer

The example below targets an Application reading GitHub. For other providers, check supported events, auth mechanisms, and your Argo CD version's support.

### 7.1. Endpoint and Network

Identify the path reachable by GitHub:

~~~text
https://argocd.example.com/api/webhook
~~~

You can expose a dedicated hostname at a gateway that forwards only the webhook path to Argo CD if network architecture demands it. You do not need to expose the entire UI and admin API just to ingest one event type.

Verify each layer:

| Layer | What to Confirm |
|---|---|
| DNS | Provider can resolve the hostname |
| TLS | Valid certificate chain and hostname |
| Firewall | Permits required path |
| Ingress | Routes exact path, method, and backend |
| Proxy auth | Does not redirect webhooks to an SSO login page |
| Payload | Request body and signature headers arrive intact |
| Handler | Event and source are supported |

If gateway SSO applies to all paths, a webhook might receive login HTML or a redirect. Carve out an endpoint-specific exception paired with webhook signature validation rather than stripping authentication from the entire control plane.

### 7.2. Shared Secret

Illustrative config key fragment:

~~~yaml
stringData:
  webhook.github.secret: "<securely-provisioned-secret-value>"
~~~

This integrates into your existing `argocd-secret` management mechanism, not as a full manifest replacing the Secret. Preserve all other keys and never commit real secrets to public repos or config repos unsuited for secrets.

A webhook secret authenticates notifications; repository credentials grant Git read access; Argo CD tokens authorize API calls per RBAC. These three serve distinct roles and must not substitute for one another.

GitHub signs payloads with the shared secret to verify origin and integrity. If a custom relay or gateway inspects bodies, preserve the exact raw payload needed for signature validation. [GitHub webhook validation](https://docs.github.com/en/webhooks/using-webhooks/validating-webhook-deliveries) explains checking signatures before processing.

Never put the shared secret in a GitHub webhook URL query string. No sync-privileged credentials are needed to use this validation mechanism.

### 7.3. Selecting Events and Inspecting Deliveries

Create the webhook in the Git repository used as the Application's source, selecting JSON and required events. When CI builds code in repo A while Argo CD reads configs from repo B, deployment-detection webhooks belong on B. Pushing code to A does not replace a config commit in B.

After a test push, inspect delivery logs on the provider side:

- Which event was sent?
- Are repository and ref in the payload accurate?
- Which URL received the delivery?
- Did the response come from the expected handler?
- Was latency reasonable?

A ping confirming endpoint reachability does not prove a push event will match the right Application. An HTTP 200 from a reverse proxy does not prove the request reached the intended backend.

### 7.4. Load and Payload Limits

Externally reachable event endpoints must be appropriately protected. Select minimal events, enforce HTTPS, and validate payloads; these align with [GitHub's webhook best practices](https://docs.github.com/en/webhooks/using-webhooks/best-practices-for-using-webhooks).

Assess body-size limits, timeouts, and rate limits at gateways/ingresses. Argo CD offers `webhook.maxPayloadSizeMB`; check your running version's docs when choosing a value. Too small a limit drops valid large pushes; too large a limit increases processing overhead.

The fragment below only illustrates setting a limit after measuring payloads:

~~~yaml
data:
  webhook.maxPayloadSizeMB: "5"
~~~

Five MB is not a universal recommendation. Account for lower limits at proxies and batch pushes touching many files. If the gateway rejects the request, Argo CD's handler never sees the payload.

## 8. Distinguishing Application and ApplicationSet

There are two separate questions:

1. Does an existing Application's workload have a new desired state?
2. Does a generator need to create, update, or remove Applications?

Both questions can stem from the same commit yet are handled by different controllers.

| Flow | Primary Component | Example Change |
|---|---|---|
| Refresh Application | Argo CD API server and application controller | ConfigMap edited inside app path |
| Reconcile ApplicationSet | ApplicationSet controller | Directory added creating an app, or generator input changed |
| Sync workload | Application controller | Apply Application resources once permitted |

### 8.1. Git Generators Have Their Own Interval

Per [Git generator documentation](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Generators-Git/#git-polling-interval), ApplicationSet uses its own Git polling interval—often defaulting to three minutes—configurable via controller settings or `requeueAfterSeconds`.

Illustrative fragment:

~~~yaml
spec:
  generators:
    - git:
        repoURL: https://github.com/example/gitops-config.git
        revision: main
        requeueAfterSeconds: 300
        directories:
          - path: apps/*
~~~

This is a generator fragment, not a complete ApplicationSet. Changing Application `timeout.reconciliation` does not automatically set this `requeueAfterSeconds` value.

### 8.2. ApplicationSet Webhooks Are a Separate Handler Endpoint

ApplicationSet runs its own webhook server; it is not the same backend as the API server webhook used to refresh Applications. Both may use path `/api/webhook`, requiring routing to the proper service per configuration. [Git generator webhook docs](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Generators-Git/#webhook-configuration) describe exposing the ApplicationSet webhook server.

If one event should drive both flows, design delivery/routing accordingly. Sharing a path string does not automatically broadcast events to every controller.

Do not assume Helm chart service names or ports are identical across installations. Inspect the services and chart/manifest config of your running deployment.

### 8.3. Pull Request Generators Also Ignore Application Schedules

The Pull Request generator polls PR states, not merely commits on one branch. [PR generator webhook docs](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Generators-Pull-Request/#webhook-configuration) describe a 30-minute default poll and webhooks for relevant PR events.

If a preview app appears only when a label is added, a push webhook sent to the Application API server does not substitute for the label event the generator needs. Closing a PR is likewise an app-lifecycle change the generator flow must detect.

Total latency can span two tiers: the generator detects a change to update the Application, and then the Application detects and processes workload desired state. Diagnosing the right tier beats slashing every interval across the board.

## 9. Hands-on Comparison of Polling and Webhooks

Run this in a learning environment with a Git repo and a dedicated or lab-approved Argo CD instance. This exercise requires no global changes to production settings.

### 9.1. Prepare a Small Application

Assume you already have:

- Target namespace `webhook-lab`.
- AppProject `gitops-lab` permitting the exact repo, cluster, and namespace needed.
- Argo CD Git read access.
- Permission to create Applications in your learning environment's Argo CD namespace.

In a separate repository, create `apps/webhook-lab/settings.yaml`:

~~~yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: delivery-settings
  namespace: webhook-lab
data:
  MESSAGE: "revision-one"
~~~

Create `apps/webhook-lab/kustomization.yaml`:

~~~yaml
apiVersion: kustomize.config.k8s.io/v1beta1
kind: Kustomization
resources:
  - settings.yaml
~~~

Illustrative Application:

~~~yaml
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: webhook-lab
  namespace: argocd
spec:
  project: gitops-lab
  source:
    repoURL: https://github.com/example/gitops-webhook-lab.git
    targetRevision: main
    path: apps/webhook-lab
  destination:
    server: https://kubernetes.default.svc
    namespace: webhook-lab
~~~

Substitute real URL, project, cluster, and namespace values. Leave automated sync disabled in this exercise to observe change detection independently of resource application.

Push the initial commit to `main` and create the Application following your lab process. Perform an initial manual sync after reviewing the diff to establish a live baseline matching `revision-one`.

### 9.2. Observing Without Triggering Active Refreshes

Read status using:

~~~bash
kubectl -n argocd get application webhook-lab \
  -o jsonpath='{.status.reconciledAt}{"\n"}{.status.sync.revision}{"\n"}{.status.sync.status}{"\n"}'
~~~

This reads the Application CR directly without asking the Argo CD API for a refresh.

You can poll this output with `watch` or an equivalent observer. When measuring natural polling, avoid clicking Refresh in the UI or running commands with `--refresh`, as those alter the trigger cause.

`reconciledAt` is a reconciliation timestamp, not full proof that the desired commit deployed. Combine compared revision, ConfigMap diff, and live state to interpret accurately.

### 9.3. Polling-Only Run

In the lab repository, leave webhooks off or temporarily disable only the lab's webhook.

1. Change `MESSAGE` to `revision-two`.
2. Commit and push to `main` per repository rules.
3. Record when Git accepted the push and the full commit SHA.
4. Observe the Application without manual refresh.
5. Record when the compared revision and diff reflect the new change.
6. Confirm the live ConfigMap retains the old value since no manual sync occurred.

Read the live ConfigMap:

~~~bash
kubectl -n webhook-lab get configmap delivery-settings \
  -o jsonpath='{.data.MESSAGE}{"\n"}'
~~~

Expected result: Application detects the change and shows OutOfSync while live stays `revision-one`. If a new source revision leaves manifests unchanged, sync status may remain Synced—which is why this lab intentionally changes ConfigMap data.

### 9.4. Webhook-Enabled Run

Configure the lab repository's webhook per earlier guidance while keeping polling enabled.

1. Reconcile the current lab state to a known baseline; if syncing, review first and sync manually.
2. Change `MESSAGE` to a new value, such as `revision-three`.
3. Commit and push.
4. Record the delivery ID, send timestamp, and response code.
5. Observe when the Application compares against the new revision.
6. Check logs for webhook-related refresh evidence.

One fast detection alone does not prove the webhook caused it, since polling might have been about to fire. Cross-check delivery records, logs, and reconciliation timestamps; repeat across several distinct commits to gauge timing distribution.

Never reuse the same commit across runs and conclude no refresh happened because manifests did not change. Each measurement needs a distinct change and a clear starting baseline.

### 9.5. Simulating Lost Events and Recovery

Using only the lab's webhook:

1. Temporarily disable deliveries or introduce a controlled block.
2. Push a new change.
3. Confirm no successful delivery occurred for it.
4. Observe whether polling subsequently detects the change.
5. Restore the webhook and verify a new push.

Never disable global polling to run this test. The goal is verifying the fallback path without impacting other Applications.

Record a results table:

| Run | Commit | Webhook Delivery | Detection Timestamp | Evidenced Mechanism | Live Changed? |
|---|---|---|---|---|---|
| Polling | SHA A | Not enabled | Actual measured time | Polling interval | No if unsynced |
| Webhook | SHA B | Succeeded | Actual measured time | Delivery and logs | No if unsynced |
| Lost event | SHA C | Failed | Actual measured time | Fallback polling | Per sync policy |
| Recovery | SHA D | Succeeded | Actual measured time | Delivery and logs | Per sync policy |

Do not pre-fill ideal numbers into reports. Actual measured numbers reveal how the system behaves.

## 10. System Observability and Appropriate Alerting

An operational design should observe at least four layers:

| Layer | Required Evidence |
|---|---|
| Git provider | Successful/failed deliveries, timestamps, events, refs |
| Endpoint and gateway | HTTP statuses, latencies, body-size rejections, TLS/network errors |
| Argo CD | Refresh requests, source/render errors, queues or processing times |
| Application | Compared revision, sync operations, health, and runtime |

Avoid logging full repository payloads in standard logs. Capture enough metadata to correlate events and protect diagnostic data with appropriate access controls.

### 10.1. Do Not Alert Simply on "No Webhooks"

A repository can go days without commits, so zero events is not an outage. Meaningful alerts require an expectation signal—for example, knowing Git received a new revision yet after an allotted window the Application still has not compared against that revision.

You can use a dedicated canary repository or Application to test the detection path if periodic verification is needed. Do not generate fake commits in production repositories purely to create metrics without an agreed process.

### 10.2. Distinguish Comparison Freshness from Deployment Freshness

An Application may have compared the new revision yet be waiting on manual sync or a sync window. An "undeployed" alert then has a different root cause than "source undetected."

For multi-source apps, monitor the relevant revision set rather than a single revision field. For commit-pinned apps, expected revisions must come from accepted configurations rather than always assuming `main`'s HEAD.

### 10.3. Choose Metrics for Your Running Version

Metric names, labels, and queue visibility change across versions. Verify your metrics endpoints and release documentation before writing dashboards or alerts.

A successful HTTP metric measures only delivery. A reconciliation count metric does not automatically prove the latest repository state was fetched. Combine signals to avoid building green dashboards while desired state goes stale.

## 11. Diagnosing Along the Evidence Chain

### 11.1. Pushed Yet No Webhook Delivery Appears

Check which repository owns the webhook, whether it is disabled, which events are selected, and which ref was pushed. Confirm CI pushed configuration to the exact repository the Application reads.

A successful image build does not prove the Git update step ran. If CI opened an unmerged PR, an Application tracking `main` will not see the PR branch's contents.

### 11.2. HTTP Errors on Delivery

| Symptom | Where to Inspect |
|---|---|
| Cannot connect | DNS, firewall, routing, endpoint availability |
| Certificate error | TLS chain, hostname, certificate expiration |
| Redirect or login HTML | Gateway SSO and webhook route |
| 404 | Path, ingress rewrites, backend |
| 401/403 | Secret, authentication, gateway policy |
| 413 | Body-size limit at proxy or handler |
| 429 | Rate limits at whichever component returned the response |
| 5xx or timeout | Backend, overload, proxy timeout, relevant logs |

Status codes only suggest a failure layer. Read the response body and logs of whichever component actually emitted that code; never assume every 403 means the Argo CD webhook secret is wrong.

### 11.3. Delivery Succeeded Yet Application Did Not Change

Check sequentially:

1. Did the request reach the right webhook backend (Application vs. ApplicationSet)?
2. Does the event's repository match the Application's source?
3. Does the pushed ref relate to `targetRevision`?
4. Is the Application tracking a fixed commit or a different branch?
5. Are path filters or reconcile exclusions skipping it?
6. Is the refresh delayed in a queue?
7. Are there repository read or render errors?
8. Did the new commit actually change rendered manifests?

Never start troubleshooting by turning on automated sync. That fixes neither wrong routes nor wrong refs nor Git read failures, and mixes two stages you are trying to isolate.

### 11.4. Manual Refresh Works While Automatic Detection Lags

Compare webhook deliveries, actual polling intervals, post-restart config reload, caching, and queues. A hard refresh can mask cache issues during testing, so always record which refresh type was used.

Diagnostic commands:

~~~bash
argocd app get webhook-lab --app-namespace argocd --refresh

argocd app get webhook-lab --app-namespace argocd --hard-refresh
~~~

Per [argocd app get reference](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_app_get/), these flags mean different things; hard refresh refreshes the target manifest cache as well. Both request a refresh, not a sync.

Use them only after capturing metrics from natural operation. Never run manual refreshes every few seconds and report those timings as polling behavior.

### 11.5. Refresh Occurred Yet Application Has Not Deployed

Shift investigation to sync policies, sync windows, permissions, operations, hooks, apply errors, and health. Once status reflects the new revision with the expected diff, source detection has done its job; remaining delays lie downstream.

## 12. Monorepos, Fan-out, and Easily Missed Filters

A single push to a monorepo can touch hundreds of Applications. Webhooks cut trigger latency while simultaneously generating a large burst of refreshes.

Measure:

- How many Applications one event affects.
- Queue depth and render duration during heavy push bursts.
- CPU, memory, and Git reachability.
- Ratio of apps with actual output changes to apps checked.
- Cache hit rates under typical workloads.

### 12.1. Path Filters Must Include Real Dependencies

Argo CD provides `argocd.argoproj.io/manifest-generate-paths` to help skip unnecessary work. [Monorepo scaling documentation](https://argo-cd.readthedocs.io/en/stable/operator-manual/high_availability/#manifest-paths-annotation) explains how it interacts with changed files and caches.

Illustrative fragment:

~~~yaml
metadata:
  annotations:
    argocd.argoproj.io/manifest-generate-paths: "/apps/catalog;/shared/catalog"
~~~

Use this only when those paths genuinely cover all relevant inputs. If `catalog` also depends on a base in `platform/common` omitted from the list, base changes may fail to trigger expected refreshes.

Changed-file parsing and provider support must be checked against your version. This annotation does not turn webhooks into a complete dependency analyzer across every templating tool.

Do not slap on path filters to mask an uninvestigated overload. When dependencies are uncertain, broader accurate scope beats narrow filters that drop desired state updates.

### 12.2. Jitter Is Not Just for Polling

Recent Argo CD versions support webhook refresh jitter to stagger bursts when one event touches many apps. [Current HA documentation](https://argo-cd.readthedocs.io/en/stable/operator-manual/high_availability/#webhook-reconciliation-jitter) describes these options.

Verify your version before adopting new keys; do not copy them into older versions and assume they take effect. Spreading refreshes also raises latency for some apps, which must fit inside your time budget.

Do not scale workers infinitely to process every event instantaneously. If repo-server, Git, or the Kubernetes API is already bottlenecked, raising concurrency may simply shift load onto an already saturated tier.

## 13. Cases Where Sources Do Not Change as You Expect

### 13.1. Commit-Pinned Applications

~~~yaml
source:
  repoURL: https://github.com/example/gitops-config.git
  targetRevision: "<full-commit-sha>"
  path: apps/catalog
~~~

Pushing to `main` does not alter a pinned commit. To promote a new commit, update the revision in the source managing the Application per your workflow.

Polling versus webhooks changes only when checks happen, not what pinning means.

### 13.2. CI Updates a Different Repository

Code repositories, GitOps repositories, and values repositories can be separate. Design events around the dependencies Argo CD actually reads. If an Application uses multiple sources, each source can change independently.

A webhook on the code repository does not create an image digest commit in the GitOps repository. That config update step still has to happen.

### 13.3. Image Tags Overwritten Without Git Changing

Git sources may still hold the exact same image tag string. That differs from desired manifests changing. Do not expect Git webhooks or Git polling to monitor image registries, pick new versions, and write back desired state.

If using OCI sources or registry webhooks, check exact version support, Application source types, and matching logic. Supporting one kind of OCI event does not mean every tag-based workload auto-updates.

### 13.4. New Commit Leaves Manifests Unchanged

A commit might edit documentation or touch a value overridden elsewhere. Argo CD sees a new revision with no diff needing sync.

In that case, a Synced status does not mean webhooks broke. Check the desired output and compared revision rather than expecting a rollout on every commit.

## 14. Operationalizing Your Choice

A concise architectural decision record might look like:

~~~text
Source:
  Application config repository, deployment branch main.

Fast detection path:
  Git webhook over HTTPS to the appropriate Application backend.

Fallback path:
  Polling with interval and jitter verified on the running version.

Targets:
  Separate definitions for normal detection latency
  and acceptable latency when events are lost.

Protections:
  Provider authentication, least-privilege source read access,
  load limits, and protected diagnostic metadata.

Observability:
  Delivery → refresh/compare → sync → health/runtime.

Testing:
  Normal push, lost event, wrong-ref event,
  failing endpoint, shared-base change, queue growth.
~~~

When changing configs, roll out step by step: baseline current metrics, add webhooks, verify the fast path, verify fallback polling, and only then tune intervals if load reduction is needed. Keep a known-good rollback configuration ready.

This lesson is complete when you can justify why you chose a detection mechanism, prove a commit was detected using concrete evidence, and show how the system recovers when events are lost. Webhooks enable early starts; polling supplies a delivery-independent check cadence. End-to-end reliability still depends on reading the right source, rendering cleanly, and enforcing deployment policies.