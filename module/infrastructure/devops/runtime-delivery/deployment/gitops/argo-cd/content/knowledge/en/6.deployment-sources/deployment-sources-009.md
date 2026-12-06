# Configuring Webhooks and Comparing Their Role with Periodic Polling

Argo CD can detect Git changes through periodic polling or by receiving webhooks sent by the Git provider. Webhooks help trigger early reconciliation when an event occurs, while polling remains useful when events fail to arrive or webhook configuration breaks.

The critical point is distinguishing **change detection**, **refresh/reconciliation**, and **sync**. A successfully received webhook does not mean the application has been deployed, and does not automatically enable automated sync. This lesson configures GitHub as an example, verifies the event flow, and compares it against polling in an isolated lab.

## 1. Two Ways to Trigger Source Checks

### 1.1. Polling: Argo CD Proactively Checks on a Schedule

Argo CD periodically checks sources tracked by Applications. If a branch has a new commit, the system fetches the corresponding manifests and compares them against live state. No inbound connection from the Git provider to Argo CD is needed for this polling flow.

Current documentation describes default settings `timeout.reconciliation: 120s` and `timeout.reconciliation.jitter: 60s`, adding up to 60 seconds of random delay to spread out check schedules. Saying “about three minutes” describes a typical check interval, not a guarantee that every application deploys within three minutes. Queues, Git access, and rendering also take time. [Argo CD polling FAQ](https://argo-cd.readthedocs.io/en/stable/faq/#how-often-does-argo-cd-check-for-changes-to-my-git-or-helm-repository)

### 1.2. Webhook: The Git Provider Signals an Event

When a push matching a subscribed event type happens, the provider sends an HTTP request to Argo CD. The handler inspects the event, finds matching Applications, and requests a refresh; the controller continues reconciling the source per Application settings.

Conceptual flow:

```text
Git push
   -> Git provider sends webhook
   -> Argo CD receives and processes event
   -> requests refresh on matching Applications
   -> reads revision and renders manifests
   -> compares against live state
   -> syncs if policy/permissions/conditions allow
```

The webhook payload is a trigger signal; the manifest source remains the Git repository declared by the Application. A webhook does not replace repository read credentials, does not carry target Kubernetes permissions, and is not a command to apply arbitrary manifests sent in the request.

## 2. Refresh Does Not Mean Sync

| Configuration state | After detecting an actual manifest change |
| --- | --- |
| Manual sync | Argo CD updates comparison results and reports `OutOfSync`; authorized users decide when to sync |
| Automated sync enabled | Controller can initiate a sync per policy and operational conditions |
| Revision pinned to an old commit | A new push to the branch does not change the commit the Application requests |
| New commit does not change manifest output | There is a new revision, but not necessarily a resource difference |

Automated sync has its own rules regarding application state, revision/parameters, retries, self-heal, and restrictive conditions. Webhooks do not bypass those rules. Even if an operation succeeds, workload health and actual behavior still need separate verification. [Automated Sync Policy](https://argo-cd.readthedocs.io/en/stable/user-guide/auto_sync/)

Therefore, “webhook returned 200 yet nothing deployed” does not describe a complete error. First verify that the Application tracks the right source/ref, the refresh finished processing, manifests actually changed, and policy calls for auto-sync.

## 3. Preparing the Endpoint and Two Network Directions

The standard Git webhook endpoint in Argo CD is:

```text
https://argocd.example.com/api/webhook
```

Replace the host with your actual instance URL. If the system serves Argo CD behind a custom path prefix/proxy, use the externally configured path that routes requests to the `/api/webhook` handler. Do not use the UI page URL of an Application as the webhook URL. [Webhook Configuration](https://argo-cd.readthedocs.io/en/stable/operator-manual/webhook/)

Check two independent connection directions:

| Direction | Requirements |
| --- | --- |
| Git provider → Argo CD webhook | DNS, routing, valid HTTPS, and ingress/proxy allowing HTTP POST to the handler |
| Argo CD → Git repository | DNS/egress/proxy, CA or known hosts, and Git read credentials if needed |

An Argo CD instance reachable only via laptop port-forwarding normally cannot receive direct requests from GitHub.com. With an internal Git provider, a network route from the webhook sender to the endpoint is required. Pick a networking approach approved by your organization; the lesson does not require exposing the entire admin UI to the public Internet.

If a proxy requires SSO login before every request, the provider may receive a login page instead of the webhook response. Route the webhook appropriately for its event authentication, preserve required body/headers, and do not alter the payload before signature verification.

Opening the URL once in a browser only checks part of DNS/TLS/routing over HTTP GET. It does not prove the provider can send a valid HTTP POST with the proper event type and signature.

## 4. Setting Up a Shared Secret for GitHub

### 4.1. Webhook Secret Differs from Git Clone Credentials

Generate a separate random secret string for webhook verification, store it using your team's secret management mechanism, and configure the same value on both sides. Do not reuse a Git read access token as the webhook secret just to share one value.

GitHub uses the secret to sign payloads; the SHA256 signature is sent in the `X-Hub-Signature-256` header. Verification identifies requests sent with the right secret and ensures the payload was not modified. Argo CD handles webhook processing itself; you do not need to write a new verification server for the lab. [Validating webhook deliveries](https://docs.github.com/en/webhooks/using-webhooks/validating-webhook-deliveries)

### 4.2. Configuring the Key in Argo CD

For GitHub, the default key in Secret `argocd-secret` is `webhook.github.secret`. Example configuration fragment:

```yaml
stringData:
  webhook.github.secret: REPLACE_WITH_GENERATED_WEBHOOK_SECRET
```

This is a **fragment to merge into the existing Secret management source**, not a complete file to recreate `argocd-secret`. The placeholder must be replaced via an appropriate secret-keeping mechanism without committing the real plaintext secret to Git. Preserve all other keys in the Secret used by your installation.

If the Secret is generated by Helm or a secret management mechanism, update that authoritative source and confirm the configuration is applied. Do not print the entire Secret or token into logs/tickets just to prove the webhook is configured.

Keys for several other providers have their own names:

| Provider | Typical configuration key |
| --- | --- |
| GitHub | `webhook.github.secret` |
| GitLab | `webhook.gitlab.secret` |
| Bitbucket Server/Data Center | `webhook.bitbucketserver.secret` |
| Gogs | `webhook.gogs.secret` |

Do not assume every provider verifies using GitHub's exact header or mechanism. Bitbucket Cloud and Azure DevOps have separate instructions. Check documentation for the exact provider/version before adapting configurations. [Webhook secrets in Argo CD](https://argo-cd.readthedocs.io/en/stable/operator-manual/webhook/#2-configure-argo-cd-with-the-webhook-secret-optional)

## 5. Creating the Webhook on a GitHub Repository

On a lab repository where you have webhook admin rights:

1. Open Settings → Webhooks → Add webhook.
2. Set Payload URL to the prepared Argo CD endpoint.
3. Choose Content type `application/json`.
4. Enter the shared secret just configured on the Argo CD side.
5. Select the push event needed for the lab, keep the webhook active, and keep SSL verification enabled.
6. Save and check the initial delivery.

GitHub sends a `ping` event when creating a webhook. Ping helps verify the basic delivery path, but an actual push is required to verify the Application's change-detection flow. Subscribe only to the needed events rather than every repository event type. [Creating webhooks](https://docs.github.com/en/webhooks/using-webhooks/creating-webhooks)

With Argo CD/GitHub, select JSON directly; do not leave the body as form-URL-encoded and expect the handler to parse it identically. When inspecting deliveries, confirm the actual content type and event headers, not merely what you recall picking in the UI.

The secret configures the sending and receiving endpoints; logging into Argo CD as an admin in your browser does not substitute for authenticating requests sent by the provider. Likewise, a GitHub App or repository read credential does not automatically create a webhook subscription for this instance.

## 6. Keeping Polling and Understanding How to Tune the Interval

### 6.1. Configuration Lives in `argocd-cm`

Fragment showing common default values:

```yaml
data:
  timeout.reconciliation: "120s"
  timeout.reconciliation.jitter: "60s"
```

These are keys in the `argocd-cm` ConfigMap, not fields under `Application.spec.syncPolicy`. When editing, merge into the existing configuration via the instance's authoritative source. Do not apply a stripped-down ConfigMap that wipes out other keys.

Configuration docs call for restarting repo-server and the application controller after changing `timeout.reconciliation` so the value takes effect per your installation method. If the controller runs as a StatefulSet or Helm alters workload names, target the actual resources. Do not reconfigure the entire instance merely to measure one webhook lab. [argocd-cm configuration](https://argo-cd.readthedocs.io/en/stable/operator-manual/argocd-cm-yaml/)

### 6.2. Polling Is a Complementary Detection Path

If webhooks fail due to routing, provider issues, or a misconfigured secret, polling can still detect the next commit when its check turn arrives, provided Git read access works. If the Git repository loses connectivity, both webhook-triggered refreshes and polling may fail when trying to fetch the source.

Setting `timeout.reconciliation: "0"` disables automatic polling under this configuration. Doing so makes Git change detection rely on webhooks or refreshes triggered by other means, and also involves cache interactions worth checking in the docs. Do not pick `0` simply because you saw a webhook succeed once.

Disabling Git polling also does not stop Kubernetes resource watches or reactions to cluster-side drift. Those are separate event streams and policies to evaluate independently.

When wanting to reduce polling frequency, weigh acceptable detection latency during webhook outages against the capacity of Git/repo-server/controller. Keeping polling at a suitable interval typically provides a source-detection recovery path without operators having to remember to click refresh.

## 7. Lab: Preparing a Small, Easily Verifiable Change

### 7.1. The Workload Source Is Only a ConfigMap

In your lab GitHub repository, create `apps/webhook-lab/configmap.yaml`:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: webhook-demo
data:
  message: "version-1"
```

Commit and push to `main`. Do not add Secrets, Deployments, or real data to this test. For each trial, edit only `data.message` so manifest output is guaranteed to change without triggering container rollouts.

### 7.2. An Application Tracking a Branch with Manual Sync

Assume the workload namespace `gitops-demo` exists, Argo CD is in `argocd`, the local cluster is managed, and project `default` permits the source/destination. Replace the repository URL and save the Application:

```yaml
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: webhook-lab
  namespace: argocd
spec:
  project: default
  source:
    repoURL: https://github.com/your-org/gitops-demo.git
    targetRevision: main
    path: apps/webhook-lab
  destination:
    server: https://kubernetes.default.svc
    namespace: gitops-demo
```

The Application does not enable automated sync. Check/read manifests and run an initial sync per lab workflow so the live ConfigMap holds `version-1` and the Application reaches a `Synced` baseline. Confirm this is an isolated namespace with no same-named object managed by another application.

```bash
argocd app get webhook-lab --app-namespace argocd --refresh
argocd app manifests webhook-lab --app-namespace argocd
argocd app diff webhook-lab --app-namespace argocd
argocd app sync webhook-lab --app-namespace argocd
```

These commands assume the Application is saved on the cluster running Argo CD and the CLI is logged into the right instance. `app manifests` lets you view source output; read the diff before syncing. [argocd app manifests](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_app_manifests/)

### 7.3. Record Baseline Before Testing

Record the current commit, compared target revision, sync policy, and live state. Read the Application YAML via API or CLI:

```bash
argocd app get webhook-lab --app-namespace argocd -o yaml
```

During the post-push measurement phase, **do not add `--refresh`**, do not click Refresh in the UI, and do not run another command that triggers a refresh. Doing so introduces another change-detection trigger and makes it impossible to isolate webhook vs. polling as intended. `get` has a separate refresh option; reading state and actively requesting a refresh are two different operations. [argocd app get](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_app_get/)

## 8. Testing the Webhook Flow and Reading Evidence Step by Step

### Step 1: Push a Change Inside the Application Source

Edit `message` to `version-2`, commit, and push to `main`. Record the full SHA and push timestamp. Modifying a README outside the source might not alter manifests; here changing the ConfigMap makes comparison results unambiguous.

### Step 2: Inspect the Delivery at the Provider

Under the webhook's Recent deliveries, inspect the corresponding push request:

- Right repository and ref `refs/heads/main`.
- Delivery timestamp, delivery ID, and associated commit.
- Payload URL, event type, content type.
- HTTP response and relevant message/body if present.

GitHub lets you view headers, payload, timestamp, and response for recent deliveries. This is evidence of the send/receive hop, not Kubernetes operation status. [Viewing webhook deliveries](https://docs.github.com/en/webhooks/testing-and-troubleshooting-webhooks/viewing-webhook-deliveries)

An HTTP 2xx only indicates the request was accepted/processed at the HTTP layer per that response. It does not prove the right Application refreshed, synced, or became healthy. For errors or unexpected responses, check routing/proxies and event-receiver logs first.

### Step 3: Observe the Application's Reconciliation Result

Inspect the Application without proactively triggering a refresh during the observation window. Compare the revision in status, reconciliation timestamp, and related messages/logs against the sent event. Confirm the target manifest contains `version-2` once you check after recording the detection timestamp.

Because the lab is manual, the expected result after reconciliation is a difference between Git `version-2` and live `version-1`, typically showing `OutOfSync`. No automatic sync operation occurs solely because a webhook arrived.

Do not use `status.sync.revision` by itself as proof that live resources received that commit: it also serves comparison status information. When needing to prove deployment occurred, inspect operation results and live resources.

### Step 4: Finish with an Intentional Manual Sync

Once detection/refresh is verified, review the diff and sync the lab Application. Inspect the live ConfigMap on the **target cluster context**:

```bash
argocd app diff webhook-lab --app-namespace argocd
argocd app sync webhook-lab --app-namespace argocd
kubectl -n gitops-demo get configmap webhook-demo -o yaml
```

Use `kubectl` only against the right target context. The final result should be live message `version-2` and a succeeded operation, rather than just a green delivery icon at the Git provider.

## 9. Comparing Against Polling Without Disabling the Whole Instance

To test the polling path, disable only the webhook **of the lab repository** at the provider for an agreed test window; keep Argo CD's current polling config intact. Ensure no other Applications or operators depend on that lab webhook.

Once the baseline is back to `Synced` at `version-2`, change `message` to `version-3`, commit/push, and record timestamp/SHA. Observe the Application without invoking refresh. If polling works and no other trigger intervenes, the periodic reconciliation cycle will detect the new commit; the manual Application may transition to `OutOfSync` while live remains `version-2`.

Re-enable the lab webhook after the test and verify active status, secret, and URL. Complete or revert the ConfigMap change via Git and sync per lab intent; do not edit live state alone and assume the source has reverted.

| Comparison point | Webhook | Polling |
| --- | --- | --- |
| Triggering agent | Provider sends event | Argo CD checks on schedule |
| Detection network direction | Provider needs to reach Argo CD endpoint | Argo CD needs to read Git |
| Detection latency | Usually early after delivery, still depends on processing | Depends on interval, jitter, queue, and processing |
| When a delivery is lost | Needs another detection path or redelivery | Can detect on the next check cycle |
| When Git is unreadable | Refresh can still fail | Polling can also fail |
| Does it enable sync automatically? | No | No |

This comparison is an observation exercise, not a strict benchmark. Polling may happen to coincide right when a webhook arrives; a manual refresh, another commit, or multiple events can blur results. To attribute detection to a webhook, you need both delivery/receiver-log evidence and matching processing timestamps, not just a single measurement “faster than three minutes”.

## 10. Redelivering Events and Recovering Detection

If a delivery failed due to a transient outage, fix the cause and use the redeliver feature supported by the provider. With GitHub, failed deliveries are not automatically retried via a default redelivery mechanism; you can use Recent deliveries to redeliver within the window allowed by the provider. [Redelivering webhooks](https://docs.github.com/en/webhooks/testing-and-troubleshooting-webhooks/redelivering-webhooks)

Redelivering can cause the Application to receive another reconciliation request; it should not be understood as “rerunning a deploy of an old commit” because the Application still uses its current ref/policy and the ref may have moved to newer commits. To deploy a specific SHA, use an appropriate revision/sync workflow.

When quick observability recovery is needed after fixing an error, a manual refresh can be helpful. Document that manual trigger in your report so it is not mistaken for the webhook recovering on its own.

## 11. Additional Considerations Before Optimizing

### Monorepos and Path Filtering

One push can touch multiple Applications in the same repository. Argo CD offers path-based manifest optimization mechanisms in supported versions/configs. Apply them only once you have listed every dependent file, such as shared bases or shared values; filtering too narrowly can prevent an important change from triggering a refresh as expected. [Manifest paths annotation](https://argo-cd.readthedocs.io/en/stable/operator-manual/high_availability/#manifest-paths-annotation)

The lab leaves advanced filtering off to keep the push → ConfigMap source relationship straightforward. With many applications, verify which events match which sources and whether queues/repo-server can keep up.

### ApplicationSet Has Its Own Webhook

ApplicationSet's Git generator has its own webhook flow to detect data generating Applications. Do not take Argo CD's `/api/webhook` processing Applications as proof that ApplicationSet webhooks are configured properly. Two controllers do two jobs: generating/updating Applications and reconciling Application workloads. [Git generator webhook configuration](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Generators-Git/#webhook-configuration)

### Request Load and Processing Latency

A burst of pushes can trigger many refreshes. Payload limits, routing, processing capacity, and load-distribution options must be evaluated per version and instance scale. Adding webhooks reduces the wait until the next poll; it does not automatically increase rendering capacity or how many operations can run concurrently.

## 12. Isolating Errors by Layer

| Symptom | Direction to check |
| --- | --- |
| Provider sends no deliveries | Hook active, event types, right repository, and configuration permissions |
| Timeout/DNS/TLS from provider | Is endpoint reachable from sender, HTTPS certificate, and network routing |
| 404, redirect, or login page | Path `/api/webhook`, prefix/proxy/SSO, and right Argo CD instance |
| Signature/secret rejected | Right provider key, matching values on both sides, body/headers altered by proxy |
| Unreadable body | Actual JSON/content type and event headers |
| 2xx yet app has not seen commit | Repo/ref match, queue, pushed source, path/filter, and whether handler selected the app |
| App on old SHA does not advance | Application pins revision; webhook does not alter spec |
| Refreshed yet still fails on source | Credentials, CA/known hosts, project permissions, revision/path, and render |
| OutOfSync yet does not deploy | Manual/automated policy, permissions, sync windows, and operation errors |
| Webhook disabled yet no poll seen | Actual reconciliation value, config reload, cache, and controller |
| Pod not healthy after sync | Inspect workload/runtime; do not diagnose only the webhook |

A strong verification report separates push time, delivery, reconciliation, operation, and live result. Reading each hop separately tells you where webhooks reduce detection wait, where polling provides a fallback path, and whether any remaining issue lies in the source, policy, or Kubernetes.
