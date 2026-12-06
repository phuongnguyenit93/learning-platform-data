# Configuring Sync Windows with Schedules, Timezones, and Manual Sync Permissions

A sync window is a time-based rule in an AppProject to allow or block Application synchronization. It fits cases where operations teams only want deployments during monitored hours, want to freeze changes during a maintenance period, or want to allow a managed manual sync exception.

To configure it properly, separate three decisions: which Applications a window selects, whether the window is currently active according to its schedule and timezone, and whether automated/manual sync is permitted under the set of matching windows. Looking at a single cron line alone is not enough to conclude the outcome.

## 1. What does a sync window control?

A window has `kind: allow` or `kind: deny`, a cron `schedule`, a `duration`, and selectors. Multiple windows can affect the same Application. Sync windows affect both manual and automated syncs; an active deny takes precedence in blocking over an active allow, unless a manual exception is appropriately configured. [Argo CD: Sync Windows](https://argo-cd.readthedocs.io/en/stable/user-guide/sync_windows/).

A sync window is not:

- A cron job forcing a deployment at every window opening tick.
- A mechanism that alters Git sources or approves commit contents.
- Kubernetes RBAC or Argo CD login permissions.
- A mechanism blocking direct Kubernetes API requests or other controllers.

Applications can still be refreshed, rendered, and detected as `OutOfSync` while a window blocks applying changes. This helps operators see pending changes. If multiple commits arrive while waiting, do not treat the window as a queue guaranteeing each commit will be deployed one by one; inspect which revision the Application tracks when sync executes.

```mermaid
flowchart LR
    G[Change in Git] --> C[Render and compare desired/live]
    C --> O[Application may be OutOfSync]
    O --> W{Sync window and permissions allow?}
    W -->|Yes| S[Execute sync]
    W -->|Not yet| P[Stay pending, keep observing]
```

## 2. Fields to understand

```yaml
spec:
  syncWindows:
    - kind: allow
      schedule: "0 9 * * 1-5"
      duration: 8h
      timeZone: Asia/Ho_Chi_Minh
      applications:
        - "*-prod"
      manualSync: false
      description: "Regular deployment hours for production applications"
```

| Field | Meaning |
|---|---|
| `kind` | `allow` or `deny` |
| `schedule` | Repeating start time in cron format |
| `duration` | Length of each window open/close interval |
| `timeZone` | Timezone used to interpret the schedule |
| `applications` | Select by Application name |
| `namespaces` | Select by the Application's destination namespace |
| `clusters` | Select by the Application's target cluster |
| `andOperator` | Use AND across selector groups instead of the default OR |
| `manualSync` | Allow a manual exception when the window would otherwise block sync |
| `description` | Document the purpose or required change info |
| `syncOverrun` | On supported versions, allows an in-flight operation to continue across a window transition |

The YAML field name is `andOperator`, not the `UseAndOperator` Go variable name. Before using newer fields like `syncOverrun`, verify the installed server and CRDs, not just the CLI version. Fields and evaluation logic reside in Argo CD's SyncWindow type. [SyncWindows API source code](https://github.com/argoproj/argo-cd/blob/stable/pkg/apis/application/v1alpha1/types.go).

## 3. Writing cron schedules and durations

Sync windows use a five-field schedule:

```text
minute  hour  day-of-month  month  day-of-week
```

Examples:

| `schedule` | Interpretation in the window's `timeZone` |
|---|---|
| `"0 9 * * 1-5"` | Starts at 09:00 Monday through Friday |
| `"30 22 * * *"` | Starts at 22:30 every day |
| `"0 0 * * 0"` | Starts at 00:00 Sunday |
| `"*/15 * * * *"` | Starts every 15 minutes |

Cron specifies the **start time**; `duration` specifies the active interval after each start. For example, `schedule: "0 9 * * 1-5"` with `duration: 8h` describes a regular deployment interval from 09:00 to roughly 17:00 on selected weekdays. Avoid taking snapshots right on the boundary to conclude a schedule is wrong; inspect the actual timestamp and window state.

Duration uses time duration formats like `30m`, `1h`, `1h30m`, or `24h`. Do not assume `1d` is supported. Argo CD cron parses minute, hour, day, month, and day-of-week fields; do not add a seconds field like a six- or seven-field Quartz schedule. [Sync window parsing source code](https://github.com/argoproj/argo-cd/blob/stable/pkg/apis/application/v1alpha1/types.go), [cron library docs](https://pkg.go.dev/github.com/robfig/cron/v3).

If configuring both day-of-month and day-of-week, verify parser semantics rather than assuming both conditions are always ANDed. For standard deployment schedules, use simple, verifiable patterns and document a few expected timestamps as examples.

### Overlapping repeating windows

```yaml
schedule: "* * * * *"
duration: 2m
```

This schedule has a start tick every minute, each lasting two minutes. Overlapping intervals produce a nearly continuous active state under schedule evaluation. It is useful for labs independent of the current hour, but it is not a pattern for "allow sync for only two minutes every hour".

If you want a short interval every hour, the cron tick must repeat hourly, such as `"0 * * * *"` with an appropriate duration. Always read frequency and length together; a very frequent schedule with a long duration can accidentally open or block continuously.

## 4. Timezone must be declared explicitly

Example:

```yaml
timeZone: Asia/Ho_Chi_Minh
schedule: "0 9 * * 1-5"
duration: 8h
```

With Vietnam's current UTC+07:00 timezone, 09:00 corresponds to 02:00 UTC. IANA timezone data has the identifier `Asia/Ho_Chi_Minh` with this current offset. [IANA Time Zone Database: Asia](https://data.iana.org/time-zones/tzdb/asia).

Do not let the timezone of the browser, CLI machine, or UI viewer dictate how you interpret the schedule. If omitted, Argo CD uses UTC under current default configuration/logic; writing `timeZone` explicitly saves readers from guessing.

When investigating time discrepancies, record all of:

```text
Observed UTC timestamp:
Corresponding local timestamp:
Window timeZone:
Schedule and duration:
Application/destination under evaluation:
Whether the server considers the window active or inactive:
```

Use valid IANA identifiers, not an invented label like `Vietnam Time`. Do not assume invalid timezone names are always rejected by every API path: validation/fallback behavior depends on version and configuration path. Read back live configuration and actual state after updates.

For regions with daylight saving time, verify transition times and desired business hours. Do not replace a zone with seasonal rules by a fixed offset just because it matched during a test week.

## 5. Which Applications do selectors choose?

Three groups select by:

- `applications`: Application name.
- `namespaces`: `spec.destination.namespace`, not the namespace storing the Application object.
- `clusters`: target cluster by the identifier used by the Application.

Each group supports wildcard patterns. By default, selector groups are combined using **OR**. [Argo CD: Relationship between Sync Windows and Applications](https://argo-cd.readthedocs.io/en/stable/user-guide/sync_windows/#relationship-between-sync-windows-and-applications).

Example:

```yaml
applications:
  - "payments-*"
namespaces:
  - production
```

With OR, the window affects an Application named `payments-dev` even if it deploys to namespace `development`; it also affects Application `catalog` if its destination namespace is `production`.

To require both the name and destination namespace to match:

```yaml
applications:
  - "payments-*"
namespaces:
  - production
andOperator: true
```

| Application | Destination namespace | Default OR | AND between the two groups |
|---|---|---|---|
| `payments-api` | `production` | Matches | Matches |
| `payments-dev` | `development` | Matches | Does not match |
| `catalog` | `production` | Matches | Does not match |
| `catalog-dev` | `development` | Does not match | Does not match |

AND applies across configured groups; multiple patterns inside a single group still act as alternatives to match that group. Check Assigned Windows on a few representative Applications after changes. Overly broad selectors can impact many apps in the same project; non-matching selectors can leave an Application unprotected by the intended schedule.

## 6. Decision table for a new sync request

The table below evaluates windows **matching the Application under consideration**, not all windows in the project. In-flight operations and overrun are not yet considered:

| Matching window set at request time | New automated sync | New manual sync per window |
|---|---|---|
| No matching windows | Allowed | Allowed |
| Active allow, no active deny | Allowed | Allowed |
| Matching allow(s) but none active, no active deny | Blocked | Exception only if all relevant inactive allows permit manual |
| Active deny, insufficient manual exception | Blocked | Blocked |
| Active deny and all active denies permit manual | Blocked | Allowed via manual exception |
| Only matching denies, all inactive | Allowed | Allowed |

An active allow does not beat an active deny. An Application not matching any allow is not automatically blocked merely because the project has an allow for a different Application.

Notably, `manualSync: false` on an allow window **does not forbid all manual syncs**. When the allow is active and no deny blocks it, manual sync is still permitted by the window. That field controls the exception when sync would otherwise be blocked by a window.

Evaluator source code checks active denies first, then active allows, then the case where all allows are inactive. When multiple denies are active simultaneously, a single deny disallowing manual blocks the manual exception. With inactive allows, enabling manual on just one window is also insufficient if another relevant window still disallows the exception. [Argo CD: CanSync and window evaluation helpers](https://github.com/argoproj/argo-cd/blob/stable/pkg/apis/application/v1alpha1/types.go).

### An overlapping window example

```yaml
spec:
  syncWindows:
    - kind: allow
      schedule: "0 9 * * 1-5"
      duration: 8h
      timeZone: Asia/Ho_Chi_Minh
      applications:
        - "payments-*"
      manualSync: false
    - kind: deny
      schedule: "0 12 * * 1-5"
      duration: 1h
      timeZone: Asia/Ho_Chi_Minh
      applications:
        - "payments-*"
      manualSync: false
```

Assuming no other matching windows:

| Local time | Result |
|---|---|
| Monday 10:00 | Allow active; automated/manual both permitted by window |
| Monday 12:30 | Deny active; both blocked under the configuration above |
| Monday 18:00 | Allow inactive; no manual exception so blocked |
| Sunday 10:00 | Allow matches app but is inactive; blocked outside schedule |

If `manualSync: true` is enabled on the allow, the manual exception can apply outside hours, including weekends; it does not apply only on the days listed in the cron. To keep a strict lunch break against manual syncs, the active deny must still disallow the exception. Describe the business requirement first and check a timestamp table, rather than toggling booleans until one test passes.

## 7. Manual exception does not grant user permissions

For someone to run a manual sync, at minimum they need:

1. Appropriate Argo CD permissions to operate on the Application.
2. Windows permitting a manual request at that time.
3. Valid AppProject source, destination, and resource policies.
4. Kubernetes credentials/permissions and admission allowing the actual operation.

`manualSync: true` does not add someone to a deployment group, does not grant project-editing permissions, and does not bypass missing API permissions on the target cluster. Argo CD RBAC governs user/pipeline actions on Applications and Argo CD resources. [Argo CD: RBAC Configuration](https://argo-cd.readthedocs.io/en/stable/operator-manual/rbac/).

Distinguish two authorities:

| Authority | Impact |
|---|---|
| Permitted to sync Application | Can submit deployment requests when policy conditions allow |
| Permitted to edit sync windows/AppProject | Can alter the time conditions or exceptions themselves |

If manual is enabled on a window selecting multiple Applications, the exception applies to the selected set per policy; it is not reserved solely for the one person who requested assistance. To control which groups can use the exception, design corresponding RBAC and retain evidence of who performed the operation.

A pipeline invoking API/CLI sync is a manually initiated request via the API flow, even though it runs from an automation machine. Do not assume every CI command is an automated sync by the application controller. Identify the exact operation type when investigating manual exceptions.

## 8. Sync running across a window boundary

An operation with multiple resources, hooks, or waves may start inside a window and still be running when the window closes. Do not assert that every version always lets it finish or always cancels it immediately.

On versions supporting `syncOverrun`, you can configure an in-flight operation to continue in appropriate cases:

```yaml
- kind: allow
  schedule: "0 9 * * 1-5"
  duration: 8h
  timeZone: Asia/Ho_Chi_Minh
  applications:
    - "payments-*"
  syncOverrun: true
```

With a deny window, overrun can let an operation that already started while permitted continue after the deny opens; new operations remain blocked. Overlapping windows must be evaluated together, not just one boolean on one window. [Argo CD: Sync Overrun](https://argo-cd.readthedocs.io/en/stable/user-guide/sync_windows/#sync-overrun).

Keep two limits in mind:

- Do not treat `syncOverrun` as a way to start a new operation outside hours.
- Windows do not roll back completed operations and do not stop Kubernetes controllers from running on already-applied objects.

If the organization requires zero changes after closing hours, examine deployment duration, steps already sent to the cluster, and controllers outside Argo CD. Argo CD schedules do not create a time-bounded transaction encompassing every system effect.

## 9. Lab: using continuously active windows in a dedicated project

This lab does not require changing clocks or waiting for a specific hour. It uses a dedicated ConfigMap and two per-minute windows to verify deny precedence, blocked manual sync, and allowed manual sync via exception.

Do not put continuously active patterns into shared projects. Namespace `sync-window-lab` is pre-provisioned, containing no real data or workloads. The Application is standalone, with no upstream management source altering policies during practice.

### 9.1. Baseline project and Application

`bootstrap/sync-window-project.yaml`:

```yaml
apiVersion: argoproj.io/v1alpha1
kind: AppProject
metadata:
  name: sync-window-lab
  namespace: argocd
spec:
  description: "Observe sync window decisions with a dedicated ConfigMap"
  sourceRepos:
    - https://git.example.com/platform/gitops-training.git
  destinations:
    - server: https://kubernetes.default.svc
      namespace: sync-window-lab
  namespaceResourceWhitelist:
    - group: ""
      kind: ConfigMap
  clusterResourceWhitelist: []
  syncWindows: []
```

ConfigMap manifest in Git path `lab/sync-window`:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: sync-window-demo
  namespace: sync-window-lab
  labels:
    training.example.com/lab: sync-window
data:
  message: "baseline before window tests"
```

Application manifest outside the workload path:

```yaml
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: sync-window-demo
  namespace: argocd
  finalizers:
    - resources-finalizer.argocd.argoproj.io
spec:
  project: sync-window-lab
  source:
    repoURL: https://git.example.com/platform/gitops-training.git
    targetRevision: main
    path: lab/sync-window
  destination:
    server: https://kubernetes.default.svc
    namespace: sync-window-lab
  syncPolicy: {}
```

Replace the repository URL with your actual lab environment and keep it matching `sourceRepos`. The lab illustrates in-cluster; if using a remote cluster, replace the registered server URL and verify the target context separately. Do not enable automated sync in the baseline.

### 9.2. Read contexts and deploy baseline

Commands use Bash:

```bash
CONTROL_CONTEXT=training-control
TARGET_CONTEXT=training-control
ARGO_CONTEXT=training-argocd
ARGO_NAMESPACE=argocd
PROJECT=sync-window-lab
APP=sync-window-demo
TARGET_NAMESPACE=sync-window-lab

argocd version --argocd-context "$ARGO_CONTEXT"
kubectl --context "$TARGET_CONTEXT" get namespace "$TARGET_NAMESPACE"
```

Pass manifests through the lab's Git/bootstrap flow. The project operator can apply the project file to the management cluster:

```bash
kubectl --context "$CONTROL_CONTEXT" -n "$ARGO_NAMESPACE" \
  apply -f bootstrap/sync-window-project.yaml
```

Once the Application is created and the workload source is committed/pushed:

```bash
argocd app get "$APP" --refresh --app-namespace "$ARGO_NAMESPACE" \
  --argocd-context "$ARGO_CONTEXT"

argocd app diff "$APP" --app-namespace "$ARGO_NAMESPACE" \
  --argocd-context "$ARGO_CONTEXT"

argocd app sync "$APP" --app-namespace "$ARGO_NAMESPACE" \
  --argocd-context "$ARGO_CONTEXT"

kubectl --context "$TARGET_CONTEXT" -n "$TARGET_NAMESPACE" \
  get configmap sync-window-demo -o yaml
```

Verify the ConfigMap contains the baseline data and only this resource belongs to the lab Application. If repository, project, or Kubernetes permission errors occur, resolve them before testing windows. `app diff` may report differences via exit code; read its output to distinguish that from rendering errors.

### 9.3. Add simultaneously active allow and deny

In the same lab project, replace the `syncWindows` section with:

```yaml
syncWindows:
  - kind: allow
    schedule: "* * * * *"
    duration: 2m
    timeZone: Asia/Ho_Chi_Minh
    applications:
      - sync-window-demo
    manualSync: false
    description: "Lab: continuous allow to observe deny precedence"
  - kind: deny
    schedule: "* * * * *"
    duration: 2m
    timeZone: Asia/Ho_Chi_Minh
    applications:
      - sync-window-demo
    manualSync: false
    description: "Lab: block new manual and automated syncs"
```

Keep source/destination/resource policy fields unchanged. Write the change to the management source, then reapply the project manifest. Check state:

```bash
argocd proj windows list "$PROJECT" --argocd-context "$ARGO_CONTEXT"

argocd app get "$APP" --refresh --app-namespace "$ARGO_NAMESPACE" \
  --argocd-context "$ARGO_CONTEXT"

kubectl --context "$CONTROL_CONTEXT" -n "$ARGO_NAMESPACE" \
  get appproject "$PROJECT" -o yaml
```

Expect both windows to match and be active, and the Application to show sync blocked by window. Displayed status may use labels such as `Sync Denied` depending on version. Read both Assigned Windows and status rather than concluding from the saved file alone.

If the expected state does not appear, check selectors, project, management source, and live schedule. Do not change the system clock to force results.

### 9.4. Create a change and verify manual sync is blocked

Edit `data.message` in Git:

```yaml
data:
  message: "change waiting behind the deny window"
```

Commit/push per repository workflow, then:

```bash
argocd app get "$APP" --refresh --app-namespace "$ARGO_NAMESPACE" \
  --argocd-context "$ARGO_CONTEXT"

argocd app diff "$APP" --app-namespace "$ARGO_NAMESPACE" \
  --argocd-context "$ARGO_CONTEXT"

argocd app sync "$APP" --app-namespace "$ARGO_NAMESPACE" \
  --argocd-context "$ARGO_CONTEXT"
```

Expect the sync request to be rejected due to the window; the live ConfigMap still holds the baseline message. Read it back:

```bash
kubectl --context "$TARGET_CONTEXT" -n "$TARGET_NAMESPACE" \
  get configmap sync-window-demo -o jsonpath='{.data.message}{"\n"}'
```

The result proves active deny beats active allow. If the error is RBAC or repository, it cannot be used as window test evidence. Read the error text and Application status to classify properly.

### 9.5. Enable the manual exception on the deny window

In the project file, change **the exercise's deny window** to:

```yaml
manualSync: true
```

Do not change the allow, add new wildcard selectors, or remove other project limits. Save/apply the change via the management source and inspect windows list and Application again.

Now new automated syncs remain denied, but manual sync is permitted via exception if no other active deny blocks it. Execute:

```bash
argocd app sync "$APP" --app-namespace "$ARGO_NAMESPACE" \
  --argocd-context "$ARGO_CONTEXT"

argocd app wait "$APP" --sync --timeout 120 \
  --app-namespace "$ARGO_NAMESPACE" --argocd-context "$ARGO_CONTEXT"

kubectl --context "$TARGET_CONTEXT" -n "$TARGET_NAMESPACE" \
  get configmap sync-window-demo -o jsonpath='{.data.message}{"\n"}'
```

Expect the new message to be applied. If the user lacks sync permission, the window exception will not fix that error. Record "window allows" and "user authorized" separately in results.

### 9.6. Optional extension: observe automated sync remains blocked

Perform this only in the lab Application and when server/CRDs support the configuration below. Keep the active deny with manual allowed, then enable automated sync in the Application's bootstrap source:

```yaml
spec:
  syncPolicy:
    automated:
      enabled: true
      prune: false
      selfHeal: false
```

After verifying the live configuration, make a new commit changing the message to `pending automated change`. Refresh the Application and read the live message. Expect the controller to see the difference yet not auto-apply because deny is active; manual exception can still apply that change.

Do not conclude merely from waiting a few seconds without live changes. You need evidence of the active window, new revision compared, proper automated policy, and relevant status/logs if needed. After the test, disable automated sync via the management source before finishing the lab.

### 9.7. Restore policy and clean up the lab

Reset the lab project to `syncWindows: []` or the final chosen schedule, depending on objective. If you tested automated sync, confirm it is turned off. Inspect windows list, Application, and ConfigMap again to ensure no test window remains active afterward.

If deleting the Application, confirm only the exercise's ConfigMap exists, then delete per the chosen lifecycle policy. Sync windows are not a data retention policy or cascade/non-cascade choice, so do not use "window is closed" as proof resources cannot be deleted via another path.

Update bootstrap/project sources so the lab does not reappear automatically. Do not delete Namespaces prepared by other processes, and do not modify windows of shared projects to clean up the exercise.

## 10. Managing via CLI and Git sources

The CLI supports listing, adding, and editing windows. Read example:

```bash
argocd proj windows list "$PROJECT" --argocd-context "$ARGO_CONTEXT"
```

Add a business-hours schedule via CLI, if CLI is the chosen change source:

```bash
argocd proj windows add "$PROJECT" \
  --kind allow --schedule "0 9 * * 1-5" --duration 8h \
  --time-zone Asia/Ho_Chi_Minh --applications "$APP" \
  --description "Regular deployment hours for the lab" \
  --argocd-context "$ARGO_CONTEXT"
```

Enabling the manual exception via CLI requires the ID from the current list:

```bash
# WINDOW_ID must come from the windows list just read, not guessed from an old example
argocd proj windows enable-manual-sync "$PROJECT" "$WINDOW_ID" \
  --argocd-context "$ARGO_CONTEXT"
```

The counterpart `disable-manual-sync` disables the exception. [Argo CD CLI: windows add](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_proj_windows_add/), [enable-manual-sync](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_proj_windows_enable-manual-sync/).

Do not mix YAML edits in the lab and CLI `windows add` without reconciling them, as you can accidentally create overlapping windows. If the project is GitOps-managed, direct CLI edits can be overwritten by the Git source; update the proper source or record changes per agreed workflow.

Window IDs must be re-read after editing/adding/removing items in the list. When updating a selector list, check whether the tool replaces the entire list; do not assume a new value is only appended while keeping all old values.

## 11. Diagnosing wrong schedules or wrong permissions

| Symptom | Check |
|---|---|
| Inside allowed hours yet still blocked | Is there another active deny? Timezone and selectors of all matching windows? |
| Unintended application blocked | Did default OR match namespaces/clusters too broadly? |
| Protected application still syncs | Does it actually match any window? Is it using the right AppProject? |
| Manual blocked despite one window enabling manual | Is there another active deny disallowing manual, or another inactive allow disallowing exception? |
| Manual allowed by window yet API reports missing permissions | `applications, sync` permission, Application view permission, and target cluster permissions |
| Cron runs seven hours off | Was UTC declared instead of Vietnam time, or is UI displaying a different timezone than the policy? |
| Schedule changed in Git yet live reverts to old config | Project-managing source or another process overwriting |
| Operation across window boundary behaves unexpectedly | Do server/CRDs support overrun, overlapping windows, and operation start time |
| Allow turned on yet no deployment occurs | Is there a desired/live diff and suitable automated policy? Windows do not create deployment jobs on their own |

Minimum investigation sheet:

```text
Argo CD server/CLI version:
Application namespace/name and project:
Destination cluster/namespace:
UTC and local timestamp:
Matching window set:
Active/inactive windows, schedule/duration/timeZone:
Manual or automated operation:
Relevant manualSync/syncOverrun:
Revision, diff, and live message:
Error message or operation status:
```

## 12. Check your understanding

**1. An allow window is active, `manualSync: false`, no active deny. Is manual sync blocked?**

Not because of that field. The active allow already permits sync; `manualSync` controls the exception when a window would otherwise block.

**2. Two denies are active together, one with manual enabled and one disabled. Is the manual exception sufficient?**

No. All active denies must be considered; one deny disallowing manual still blocks under the current evaluator.

**3. A window has `applications: payments-*` and `namespaces: production`, without `andOperator`. Does it apply only to payments in production?**

No. With default OR, either group can make the window match. Use AND if the requirement truly needs both groups.

**4. Does setting `timeZone` change the timezone of application Pods?**

No. That is the timezone for interpreting the sync window schedule, not the workload's time configuration.

**5. Does an allow cron opening at 09:00 guarantee a commit deploys right at 09:00?**

No. It permits reconciliation when other conditions fit. The controller, Application state, revision, and policies still govern deployment decisions.

**6. Can `manualSync` be used to grant deployment permissions to a team lacking Argo CD permissions?**

No. Independent sync permission is required; the window only opens the time condition.

A good sync window configuration has clear selector scopes, easily verifiable schedules/timezones, explainable window-overlap rules, and manual exceptions paired with appropriate operational permissions. When verifying, inspect decisions on the Application together with live data instead of reading only the schedule in Git.