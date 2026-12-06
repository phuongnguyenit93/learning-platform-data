# Handling Failing or Suddenly Empty Generator Sources

An ApplicationSet relies on generator output to determine which Applications should exist. An unreachable source and a reachable source that yields zero elements carry two very different operational meanings. Turning a connectivity failure into an empty list can trick the system into treating an infrastructure outage as a command to stop managing an entire fleet of applications.

In Argo CD's GitOps model, you must safeguard both the accuracy of the Application set and the state of workloads on Kubernetes. When an unexpected drop in element count is detected, the first priority is identifying what data the controller sees and which policy is actually in effect. Merely fixing credentials and watching error messages disappear is not enough to declare an incident resolved.

This lesson establishes how to classify, isolate, protect, recover, and verify scenarios where a generator fails or returns an empty set. Configurations and commands are practice guidelines; always verify your actual Argo CD version, CRDs, and installation method before applying.

## 1. Separating Two Reconciliation Loops and Two Kinds of "Empty"

The ApplicationSet controller generates and manages `Application` objects. The Application controller reads each Application's deployment source, diffs manifests against the cluster, and executes syncs when requested or under automated sync.

~~~mermaid
flowchart TD
    A["Git inventory / cluster registration / SCM API / plugin"] --> B["Generator + selector + template"]
    B --> C["Desired Application set"]
    C --> D["ApplicationSet controller"]
    D --> E["Application CRs on management cluster"]
    E --> F["Application controller"]
    F --> G["Helm / Kustomize / manifests"]
    G --> H["Workloads on destination cluster"]
~~~

Two distinct "empty" cases must be named clearly:

| Case | What Set Is Empty | Actor Deciding Action |
|---|---|---|
| Generator produces no Applications | Desired Application list of the ApplicationSet | ApplicationSet controller and Application management policy |
| Application renders no resources | Desired manifest list of an existing Application | Application controller, sync config, `prune`, and `allowEmpty` |

`spec.template.spec.syncPolicy.automated.allowEmpty: false` is a safeguard at the Application loop. It is not a rule saying "the ApplicationSet must generate at least one Application." Disabling auto-prune or auto-sync on Applications also does not block every path that deletes `Application` objects and triggers their `resources` finalizers. [Automated Sync Documentation](https://argo-cd.readthedocs.io/en/stable/user-guide/auto_sync/).

For example: an inventory previously held 60 services, and today a pattern matches no files. The ApplicationSet receives a desired set of size 0. If policy permits deletion, all 60 existing Applications become deletion candidates—even though every one of them previously rendered cleanly and had `allowEmpty: false`.

## 2. Errors, Empty Successes, and Partial Successes Need Distinct Branches

Do not lump every drop in count under "generator failed."

| Branch | Example | What Needs Verification |
|---|---|---|
| Data retrieval error | DNS, TLS, expired token, API 403, timeout | No trustworthy dataset exists to authorize deletions |
| Transformation or render error | Invalid JSON, missing key with Go Template, broken template | Data cannot produce a valid Application set |
| Empty success | Selector matches nothing, all PRs closed, Git glob matches none | Desired set may genuinely be empty; confirm intent |
| Partial success | Token sees only part of repositories, label changed on one cluster | Can delete part of a fleet even while total count stays above 0 |
| Identity-changing success | Naming formula or directory name changed | Can create new names and delete old names simultaneously |
| Post-generation error | Invalid Application, Kubernetes rejects write, invalid project | Should not be conflated with errors in the generator step |

In Argo CD `v3.6.0` source code, errors returned from generation/rendering cause the reconcile branch to record an error condition and return before creating, updating, or deleting Applications. However, a successful generation of length 0 does not automatically become an error. That is an observation of the referenced version, not a guarantee that every plugin, provider, or version converts every error into the same outcome. [Controller v3.6.0](https://github.com/argoproj/argo-cd/blob/v3.6.0/applicationset/controllers/applicationset_controller.go), [template generation step](https://github.com/argoproj/argo-cd/blob/v3.6.0/applicationset/controllers/template/template.go).

Never infer "ApplicationSet has `ErrorOccurred=True`, so nothing changed." Errors can occur during post-generation steps after some operations already succeeded. Conditions are investigation clues; audit logs, UIDs, deletion timestamps, and live object states tell you what actually happened.

## 3. Set-Based Model for Assessing Blast Radius

Let:

- `L`: current set of Applications owned by this exact ApplicationSet.
- `D`: set of Applications successfully generated from the input under review.
- `C = D \ L`: names to create.
- `R = L \ D`: names eligible for deletion if policy allows.
- `U = L ∩ D`: names continuing to exist; their specs can still change.

Example:

~~~text
L = {orders-eu, orders-us, billing-eu}
D = {orders-eu}

C = {}
R = {orders-us, billing-eu}
U = {orders-eu}
~~~

The output is non-empty, yet two-thirds of the fleet vanished. A naive `count(D) > 0` check misses this outage completely.

Another example:

~~~text
L = {orders-eu, orders-us}
D = {orders-prod-eu, orders-prod-us}
~~~

Total count is unchanged, yet two old names disappear and two new names appear. The new Applications get fresh UIDs, fresh histories, and can interact with resource tracking. Therefore, check identities, destinations, projects, and revisions; total count is just one signal.

For production inventories, a reasonable contract might require:

~~~text
Every inventory publish must:
- carry a snapshot ID and collection timestamp;
- complete all pagination;
- verify tenant/project/cluster scope;
- generate a duplicate-free set of names;
- diff disappearing names against an approved snapshot;
- halt publishing if drop threshold is exceeded or critical names vanish;
- require dedicated approval for decommissioning changes.
~~~

This is an additional platform control workflow, not a built-in `minApplications` field or default "deletion budget" on ApplicationSet.

## 4. Common Causes of Empty or Incomplete Sets

### 4.1. Git Generator

Inspect the exact generator repository, revision, and directory/file used as inventory.

Common causes:

- Repository renamed, moved across orgs, or credential permissions changed.
- Branch still exists while inventory moved to another folder.
- `directories` or `files` pattern edited incorrectly, or `exclude` rules filter everything out.
- A commit deleted inventory while real apps still live in another folder.
- Glob behavior or version changes alter which files match.
- Files exist yet lack fields required by the template.
- Repository cache delays visibility of new revisions longer than expected.

Keep `generators[].git.repoURL/revision` separate from `template.spec.source.repoURL/targetRevision`. They may point to two different repositories. With a List generator, breaking the deployment source URL does not make the List generator report an inventory error; that error surfaces on the Application when rendering manifests.

Git generator docs describe polling and revision cache effects. The `argocd.argoproj.io/application-set-refresh` annotation requests a refresh; for Git generators it bypasses the revision cache when resolving refs. Refreshing does not fix bad patterns or expired credentials. [Git generator](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Generators-Git/).

### 4.2. Cluster Generator

The data source is typically Argo CD cluster registration Secrets and metadata attached to them. Changing a label on a Node is not equivalent to changing a label on the registration Secret.

For example, a selector matches `fleet=production`. A Secret management tool renames that label to `fleet=prod`, causing the cluster to drop out of results. There is no Kubernetes connectivity error; the ApplicationSet is simply selecting a different set.

Never unregister a cluster as a way to "clean up" an inventory incident. That destroys connection metadata and complicates handling deleting Applications. Prove which clusters should still be managed first.

### 4.3. Pull Request and SCM Provider

An empty PR set can be valid when all previews finish. Yet it can also stem from a wrong owner/repo, renamed labels, overly strict branch filters, or a new identity seeing a different set of resources.

Credentials for calling SCM APIs and credentials for cloning deployment repos serve different roles. A working API token does not prove `repo-server` can clone commits; being able to clone a repo does not prove the inventory API sees all repos or PRs.

With GitHub, a `404` on private resources can also indicate authentication or authorization issues rather than resource deletion. [GitHub REST troubleshooting](https://docs.github.com/en/rest/using-the-rest-api/troubleshooting-the-rest-api#404-not-found-for-an-existing-resource).

In Pull Request generator `v3.6.0` source code, `continueOnRepoNotFoundError` can turn recognized repository-not-found errors into successful empty results. Use it only when you understand provider behavior, CRD support, and intended cleanup semantics. Turning it on just to "clear red errors" can trade a state-preserving failure for a deletion trigger. [Pull Request generator v3.6.0](https://github.com/argoproj/argo-cd/blob/v3.6.0/applicationset/generators/pull_request.go).

### 4.4. Plugins or Custom Inventory Services

A severe anti-pattern:

~~~text
try:
    fetch full inventory
catch:
    log error
    return HTTP 200 with output.parameters = []
~~~

At the protocol layer, that is a valid response meaning zero Applications. The consumer has no way to tell the inventory service suffered an outage.

A better design:

1. Return an explicit error whenever a complete snapshot cannot be collected.
2. Return an empty list only when business logic confirms zero items genuinely exist.
3. Distinguish "no new data" from "new data equals zero."
4. Record snapshot ID, data age, page count, and query scope.
5. Never return a partial batch as success if a full snapshot is required.

The Plugin generator reads the list under `output.parameters`. An HTTP success status does not prove payload completeness. [Plugin generator](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Generators-Plugin/).

If serving the last good snapshot during upstream errors, enforce a strict age limit and explicit alerts. Stale snapshots can resurrect closed previews or retain deployment permissions for retired environments. This is an operational trade-off designed into the inventory service; do not assume ApplicationSet has a built-in business snapshot store.

### 4.5. Combined Generators and Post-Selectors

Inspect both per-branch inputs and the final output:

| Structure | Consequence When One Branch Succeeds Empty |
|---|---|
| Multiple top-level generators | Other branches still generate Applications; final set misses one region |
| Matrix | One empty dimension can wipe out the entire Cartesian product or dependent combinations |
| Merge | Empty base yields empty result; empty override usually keeps base while losing override values |
| Post-selector | Can filter out all elements even when fetching and rendering succeeded error-free |

For example, Merge still generates all 20 Applications while an image-digest override source turns empty. The fleet may fall back to an outdated base value. Here the count doesn't drop, yet deployed revisions or parameters silently shift.

Never apply a single "empty child means empty parent" mental model to every combined generator. [Matrix generator](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Generators-Matrix/), [Merge generator](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Generators-Merge/).

## 5. Protection Layers Must Target the Right Object and Truly Take Effect

### 5.1. Application Management Policy

`ApplicationSet.spec.syncPolicy.applicationsSync` and controller-level policies govern Application creation, updates, and deletion:

| Policy | Create Application | Update Application | Delete Application When Absent from Results |
|---|---:|---:|---:|
| `sync` | Yes | Yes | Yes |
| `create-update` | Yes | Yes | No |
| `create-only` | Yes | No | No |
| `create-delete` | Yes | No | Yes |

`create-update` is useful for blocking automatic cleanup when a generator set shrinks. It still permits creating new names and updating specs of matching Applications. If bad inputs also corrupt destinations, revisions, or naming formulas, blocking deletion alone will not freeze the impact.

`create-only` still permits creating new Applications. To halt all ApplicationSet writes, use a verified write-stopping mechanism for your installation method, such as controller-level dry-run mode per documentation; do not call `create-only` a read-only mode. Altering shared controller config affects multiple ApplicationSets and must be coordinated as a platform change. [Controlling Resource Modification](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Controlling-Resource-Modification/).

Do not glance at a YAML snippet and assume protection is active:

~~~yaml
spec:
  syncPolicy:
    applicationsSync: create-update
~~~

In the referenced `v3.6.0` implementation, if per-ApplicationSet overrides are not enabled, the controller-level policy still takes precedence. Check `--policy`, `--enable-policy-override`, environment variables, and rendered installation manifests. [Policy selection function v3.6.0](https://github.com/argoproj/argo-cd/blob/v3.6.0/applicationset/utils/policy.go).

Safeguards should be enabled and rehearsed before an incident. Patching policy after a reconcile loop has already sent delete requests cannot atomically recall those requests.

### 5.2. Keeping Workloads Does Not Mean Keeping Applications

`spec.syncPolicy.preserveResourcesOnDeletion: true` avoids adding the `resources` finalizer when ApplicationSet generates Applications. It aims to retain deployed resources when an Application is deleted; it does not turn empty results into errors and does not stop `Application` objects from being deleted.

~~~yaml
spec:
  syncPolicy:
    applicationsSync: create-update
    preserveResourcesOnDeletion: true
~~~

For existing Applications, inspect live finalizers. Do not assume editing the parent policy immediately resolves every live state or in-flight deletion. Workloads surviving Application deletion may also lose active management. [Application Pruning & Resource Deletion](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Application-Deletion/).

### 5.3. Deletion Paths Outside Set-Shrinkage Protection

A policy blocking ApplicationSet deletion on set diffs is no shield against all actors:

- Users or other automation deleting Applications directly.
- Parent ApplicationSet deletion triggering Kubernetes `ownerReference` garbage collection.
- Another tool modifying finalizers or the namespace hosting Applications.
- Applications continuing to sync/prune workloads due to changes in their own manifest sources.

Never delete an ApplicationSet to "stop the generator" without understanding `ownerReferences` and finalizers. Never strip finalizers en masse just to clear `Terminating` from the dashboard. Those actions alter resource lifecycles, risking lost workloads or unmanaged orphaned resources.

## 6. Runbook: Contain Blast Radius First, Then Recover the Source

### Step 1 — Confirm Scope and Preserve Evidence

Record timestamp, namespace, name, ApplicationSet UID, config revision, controller version, and the last time the result set was confirmed complete.

Example commands below use Bash, `kubectl`, and `jq`. Select the right Kubernetes context before running; replace namespace `argocd` and controller names to match your environment.

~~~bash
kubectl config current-context
kubectl -n argocd get applicationset fleet-prod -o yaml
kubectl -n argocd describe applicationset fleet-prod

kubectl -n argocd get applicationset fleet-prod -o json |
  jq '.status.conditions // []'
~~~

To list children by owner UID instead of guessing by name or label:

~~~bash
appset_uid="$(kubectl -n argocd get applicationset fleet-prod \
  -o jsonpath='{.metadata.uid}')"

kubectl -n argocd get applications -o json |
  jq --arg uid "$appset_uid" '
    [.items[]
     | select(any(.metadata.ownerReferences[]?; .uid == $uid))
     | {
         name: .metadata.name,
         uid: .metadata.uid,
         deleting: .metadata.deletionTimestamp,
         finalizers: .metadata.finalizers,
         project: .spec.project,
         destination: .spec.destination,
         source: .spec.source,
         sources: .spec.sources
       }]
  '
~~~

Owner UID avoids confusion with a deleted and recreated parent sharing the same name. Labels still help quick queries but do not replace ownership proof.

Store snapshots and logs in a controlled incident repository. Never paste Secrets, bearer tokens, URLs containing credentials, or sensitive inventory data into public tickets.

### Step 2 — Verify Whether Deletions Are Already Underway

Inspect Application `deletionTimestamp`s, finalizers, controller logs, and workload status on destination clusters. Classify into at least three buckets:

| Bucket | State | Direction |
|---|---|---|
| Not marked for deletion | Application still normal | Block deleting reconciles and fix source |
| Has deletion timestamp | Application terminating lifecycle | Investigate finalizers and resources; do not treat Git revert as undelete |
| Application or workload already gone | Impact already occurred | Ordered recovery and assessment of lost data |

Regenerating the same name does not resurrect the old object. Newly created objects get new UIDs. A rollback commit cannot restore wiped databases or volumes merely by recreating manifests.

### Step 3 — Apply an Appropriate Safeguard and Verify Effectiveness

If you need to stop set-shrinkage deletions, switch to `create-update` via your prepared procedure and verify that policy actually takes effect. Illustrative command for an environment permitting per-ApplicationSet overrides:

~~~bash
kubectl -n argocd patch applicationset fleet-prod \
  --type=merge \
  -p '{"spec":{"syncPolicy":{"applicationsSync":"create-update"}}}'
~~~

After patching, read back the parent and confirm the controller uses that policy. If a parent management Application manages the ApplicationSet manifest, live edits may get reconciled back to Git. Maintain temporary safeguards through agreed operational controls and record corresponding Git changes.

If bad inputs could also update specs or spawn tons of new names, deploy a broader rehearsed write stop. Stopping the ApplicationSet controller alone does not stop the Application controller; existing Applications can still auto-sync, self-heal, or finish started operations. When workloads must hold steady too, manage the Application loop separately and inspect operation states.

Never use an intentional template syntax error or a broken token as a long-term "pause production" mechanism. Once someone fixes the error inadvertently, reconciliation resumes immediately against still-broken data.

### Step 4 — Pinpoint the Fault Branch and Actual Dataset

Collect:

~~~bash
kubectl -n argocd logs deployment/argocd-applicationset-controller \
  --since=30m --all-containers=true

kubectl -n argocd get events \
  --field-selector involvedObject.name=fleet-prod \
  --sort-by=.metadata.creationTimestamp
~~~

Log retrieval depends on installation method and replica count. Never check only one Pod when reconciliations may land on other replicas; use centralized logging when available.

Check in order:

1. Does live AppSet YAML match the expected configuration revision?
2. Is the error at fetch, parse, render, validate, or Kubernetes write?
3. Did the provider return a real error, `200` with `[]`, or a partial set?
4. Which elements are visible to the controller's actual identity?
5. At which stage did selectors, excludes, Matrix, or Merge alter the set?
6. Did naming formulas or destinations shift even if total count stayed constant?

Logging in with your personal admin account and seeing full data does not prove the controller's token sees it all. Inspect permissions, scopes, installations, tenants, and all result pages using the real credential context; never print tokens to shared terminals.

### Step 5 — Restore a Provably Complete Source

Depending on root cause:

- Restore credentials with proper scope and endpoint.
- Revert commits breaking inventory, patterns, selectors, or templates.
- Restore labels on the right registration objects.
- Fix plugins to return errors on incomplete data.
- Respect provider rate-limit reset windows rather than hammering refresh.
- Pin a known-good inventory revision for stable inputs during investigation, if the generator supports it and workflow allows.

Pinning a generator revision stabilizes only that inventory source. If Applications still track a moving deployment branch, workloads can still pull new commits. Freezing workload revisions requires controlling `template.spec.source`/`sources` and the sync loop separately.

Before applying fixed configs, preview with a version-compatible tool:

~~~bash
argocd appset generate fleet-prod-recovered.yaml -o yaml
~~~

This command takes an ApplicationSet manifest to preview generation; it does not apply Applications or sync workloads. It still relies on the Argo CD server, API permissions, and source reachability. Check exit codes and stderr; empty stdout from a failed command is not a valid empty generation result. [appset generate reference](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_appset_generate/).

Compare previewed names against the good snapshot and live set. Preview the exact contents headed to Git, under the right namespace/project and access conditions. Dynamic API inputs can change right after preview; it is not a transactional lock for the next reconcile.

### Step 6 — Trigger Reconciliation While Keeping the Safeguard Active

Once inputs are fixed and the Application set is reviewed:

~~~bash
kubectl -n argocd annotate applicationset fleet-prod \
  argocd.argoproj.io/application-set-refresh=true --overwrite
~~~

Watch new conditions, logs after refresh, name/UID sets, and destinations. Wait through several cycles suited to the generator and caches in use. Do not treat a single successful API call as proof an intermittent outage is over.

A warning vanishing while only 4/40 Applications remain in the generated set is not recovery. Conversely, seeing 40 live Applications under `create-update` may simply mean 36 old Applications are being retained; confirm the newly generated set itself is back to full count.

### Step 7 — Re-Enable Cleanup Intentionally

Return policy to normal behavior only after:

- The generated set is confirmed accurate, complete, and stable.
- Every disappearing name has a verified reason and owner.
- No pending-deletion Applications remain unresolved.
- Destination, project, revision, and template changes are assessed.
- Recovery plans exist for affected data or workloads.
- Temporary mitigations and Git state are reconciled.

Under `create-update`, Applications absent from the set stay alive until another cleanup action runs. Track that list as remaining work. Never let temporary policy hide broken inventory for weeks and then flip `sync` on at once to wipe the whole backlog.

## 7. Isolated Lab: Render Errors, Empty Sets, and Intentional Deletion

This lab tests the ApplicationSet loop. Do not run workload sync commands during fault-injection steps. States described below are expected outcomes for learners to verify in their own environments.

### 7.1. Preparation

Use a dedicated lab cluster and Argo CD namespace or scoped access. Requirements:

- ApplicationSet controller and CRDs compatible with the manifest.
- Per-ApplicationSet policy override enabled and verified; if unavailable, ask an admin to prepare a lab environment instead of modifying a shared controller.
- Project `empty-source-lab` permitting the test repository, destination `https://kubernetes.default.svc`, and namespace `generator-empty-lab`.
- A test Git repository with two valid paths, `apps/alpha` and `apps/beta`, each containing a uniquely named ConfigMap.
- Argo CD credentials able to read the repository.
- `kubectl`, permissions to edit the lab ApplicationSet, and permissions to view Applications.

`https://github.com/example/appset-empty-lab.git` is a placeholder. Replace it with your actual lab repository before applying.

Initial manifest:

~~~yaml
apiVersion: argoproj.io/v1alpha1
kind: ApplicationSet
metadata:
  name: source-loss-lab
  namespace: argocd
spec:
  goTemplate: true
  goTemplateOptions:
    - missingkey=error
  generators:
    - list:
        elements:
          - workload: alpha
            state: active
          - workload: beta
            state: active
  syncPolicy:
    applicationsSync: create-update
    preserveResourcesOnDeletion: true
  template:
    metadata:
      name: 'empty-lab-{{.workload}}'
      labels:
        lab.example.com/scenario: source-loss
    spec:
      project: empty-source-lab
      source:
        repoURL: https://github.com/example/appset-empty-lab.git
        targetRevision: main
        path: 'apps/{{.workload}}'
      destination:
        server: https://kubernetes.default.svc
        namespace: generator-empty-lab
~~~

No `automated` block is present. `preserveResourcesOnDeletion: true` scopes deletion tests to `Application` objects if intentionally exercised later; still verify live finalizers before deleting.

Save the URL-updated manifest as `source-loss-lab.yaml`:

~~~bash
argocd appset generate source-loss-lab.yaml -o yaml
kubectl apply -f source-loss-lab.yaml

kubectl -n argocd get applications \
  -l lab.example.com/scenario=source-loss \
  -o custom-columns=NAME:.metadata.name,UID:.metadata.uid,DELETING:.metadata.deletionTimestamp
~~~

Expect `empty-lab-alpha` and `empty-lab-beta`. Save both UIDs and owner references. Confirm no automated sync, valid project/destination, and no running workload operations.

### 7.2. Induce a Render Error Instead of Returning Empty

Patch the naming formula to reference a nonexistent key:

~~~bash
kubectl -n argocd patch applicationset source-loss-lab \
  --type=json \
  -p '[{"op":"replace","path":"/spec/template/metadata/name","value":"empty-lab-{{.missingWorkload}}"}]'

kubectl -n argocd get applicationset source-loss-lab -o json |
  jq '.status.conditions // []'
~~~

With `missingkey=error`, this is a render error during Application generation. Expect a corresponding error condition. Both existing Applications remain intact with unchanged UIDs; verify live state instead of reading conditions alone.

Restore:

~~~bash
kubectl -n argocd patch applicationset source-loss-lab \
  --type=json \
  -p '[{"op":"replace","path":"/spec/template/metadata/name","value":"empty-lab-{{.workload}}"}]'
~~~

Wait for reconciliation to succeed before moving on. This is lab fault injection, not a production pause method.

### 7.3. Produce a Successful Empty Result via Selector

Add a selector matching no elements:

~~~bash
kubectl -n argocd patch applicationset source-loss-lab \
  --type=json \
  -p '[{"op":"add","path":"/spec/generators/0/selector","value":{"matchLabels":{"state":"paused"}}}]'
~~~

The List has two elements with `state: active`, while the selector requests `state: paused`. This represents a valid source whose post-filter output is zero.

Verify:

~~~bash
kubectl -n argocd get applicationset source-loss-lab -o json |
  jq '{generators: .spec.generators,
       policy: .spec.syncPolicy,
       conditions: (.status.conditions // [])}'

kubectl -n argocd get applications \
  -l lab.example.com/scenario=source-loss \
  -o custom-columns=NAME:.metadata.name,UID:.metadata.uid,DELETING:.metadata.deletionTimestamp
~~~

Expectation with `create-update` effective: both existing Applications stay alive, UIDs remain unchanged, and no deletion timestamp appears from set shrinkage. Live state has two Applications while the newly generated set has zero.

You can export the current manifest for standalone preview; strip API-managed metadata/status before using it as a fixture:

~~~bash
kubectl -n argocd get applicationset source-loss-lab -o json |
  jq 'del(.status,
          .metadata.managedFields,
          .metadata.resourceVersion,
          .metadata.uid,
          .metadata.creationTimestamp)' > source-loss-empty.json

argocd appset generate source-loss-empty.json -o yaml
~~~

Inspect both exit code and logs. How zero results display can differ across CLI versions; never infer Application counts from a single stdout line or an output file left empty by a failed command.

If Applications get deleted here, stop the lab and investigate effective policy, other actors, owner references, and audit logs. Do not proceed assuming `create-update` in the manifest was definitely honored.

### 7.4. Restore Data While Keeping the Safeguard Active

~~~bash
kubectl -n argocd patch applicationset source-loss-lab \
  --type=json \
  -p '[{"op":"remove","path":"/spec/generators/0/selector"}]'
~~~

Preview and reconcile again. Expect the generated set to return to two names, with existing Applications keeping their original UIDs. This demonstrates how recovering the source before enabling cleanup avoids a delete-and-recreate cycle when no deletion was intended.

### 7.5. Test the Deletion Path Within Lab Scope

This step intentionally deletes both lab Applications; never run it on production Applications. Re-verify namespace, names, owner UIDs, finalizers, and absence of critical workloads. With the manifest above, auto-sync is off and no workload needed deployment to observe the behavior.

Re-add the empty selector as in Step 7.3. After confirming both Applications are retained under `create-update`, intentionally switch this lab ApplicationSet alone to `sync`:

~~~bash
kubectl -n argocd patch applicationset source-loss-lab \
  --type=merge \
  -p '{"spec":{"syncPolicy":{"applicationsSync":"sync"}}}'
~~~

Expectation: once policy permits deletion and the generated set is 0, the controller deletes both Applications it owns. This is not workload auto-prune.

After recording the result, restore the protection layer first before removing the empty selector:

~~~bash
kubectl -n argocd patch applicationset source-loss-lab \
  --type=merge \
  -p '{"spec":{"syncPolicy":{"applicationsSync":"create-update"}}}'

kubectl -n argocd patch applicationset source-loss-lab \
  --type=json \
  -p '[{"op":"remove","path":"/spec/generators/0/selector"}]'
~~~

The regenerated Applications may share the old names, yet verify their new UIDs. Compare with the initial UIDs to see the difference between "retaining Applications during a source outage" and "recreating Applications after deletion."

Clean up the lab according to your created object list and chosen lifecycle policy. If you synced ConfigMaps in another test, `preserveResourcesOnDeletion` may leave them in the cluster after Applications disappear; inventory and delete them specifically inside the lab namespace. Never broaden cleanup commands across the entire Argo CD namespace.

### 7.6. Evidence Table to Collect

| Test | Generation Output | Effective Policy | Evidence to Save |
|---|---|---|---|
| Initial | Two Applications | `create-update` | Two names, UIDs, owner UID |
| Missing template key | Render error | `create-update` | Error condition, fresh logs, intact UIDs |
| Non-matching selector | Empty success | `create-update` | Empty preview, two live Applications remain |
| Restore selector | Two Applications | `create-update` | Exact name set, old UIDs preserved |
| Allow cleanup when empty | Empty success | `sync` | Scoped Applications deleted |
| Recover after deletion | Two Applications | `create-update` | Same names yet new UIDs |

The lab uses List for deterministic reproduction. When moving to Git, SCM, or plugins, add dedicated mock tests for credential errors, timeouts, missing pages, and empty responses; never revoke production credentials to test.

## 8. Preventive Design Before Incidents Strike

### 8.1. Decouple Detection from Deletion Authority

A practical design for critical environments:

~~~text
Collect inventory
    ↓
Verify snapshot completeness and identities
    ↓
Compare against approved baseline
    ↓
Publish inventory to Git via pull request
    ↓
ApplicationSet runs create-update
    ↓
Clean up disappeared names via a separate review step
~~~

In exchange, cleanup is no longer fully automatic and retained Applications require tracking. For short-lived previews with clear lifecycles, automatic cleanup can be acceptable; still audit API permissions and source failures to avoid accidental wipes.

### 8.2. Content Constraints Before Publishing

Validation gates should check at least:

- No duplicate names and no unexpected identity shifts.
- No unauthorized destinations or projects appear.
- Drop percentage and list of disappearing Applications.
- Disappearance of critical applications, even a single item.
- Source revisions and deployment parameters do not silently fall back to unintended defaults.
- Signs of stale data, missing pages, tenant swaps, or reduced token scopes.
- Sensitive edits to selectors, generators, templates, and deletion policies.

Never inject a "dummy element" into inventory merely to pass a non-empty check. It corrupts data semantics and still fails to stop real items from vanishing.

### 8.3. Define Legitimate Emptiness by Business Context

An empty preview set at the end of a sprint can be normal. An empty payment-system fleet midday must be treated as anomalous unless backed by an approved decommission decision.

An approval record for an empty set should specify:

~~~text
ApplicationSet:
Source and snapshot:
Scope:
Applications expected to disappear:
Reason:
Responsible owner:
Effective timestamp:
Workloads and data to retain:
Cleanup method:
Recovery method:
Post-change verification timestamp:
~~~

Approving "empty" for one scope does not approve empty across the entire organization or all clusters.

## 9. Monitor Source, Generated Set, Applications, and Workloads Simultaneously

Track four layers:

| Layer | Useful Signals |
|---|---|
| Source | Success/error per identity, latency, rate limits, latest snapshot age, completeness |
| Application generation | Desired count and name set, fetch/render errors, new names, disappearing names |
| Application | Live set, UIDs, deletion timestamps, finalizers, spec diffs, write/delete actors |
| Workload | Resource existence, readiness, traffic, service errors, data health |

Alerts should catch both failure modes:

1. `ErrorOccurred` or source access errors spike.
2. Source reports success yet generated set shrinks sharply or shifts identities.

If you monitor only live Application counts, `create-update` can keep counts flat while the generator has been empty for days. If you look only at workload health, apps can appear Healthy while old Applications run off stale inventory.

Metric names and labels depend on version and installed observability stacks. Build dashboards from actual endpoints, CRDs, and logs rather than assuming every branch exposes a "desired generator count" metric out of the box. Where needed, emit custom metrics from preview pipelines or inventory services with snapshot IDs and verified item counts.

For Matrix or multi-source generators, record counts per branch as well as final output. A single aggregate total hides which region dropped out.

## 10. Reactions That Commonly Worsen Incidents

| Reaction | Problem | Better Direction |
|---|---|---|
| Enable error-ignoring options to silence alerts | Can turn errors into empty successes | Verify semantics, guard deletions, and test provider errors |
| Hammer refresh during API rate-limiting | Adds load and extends throttling | Respect provider retry/reset windows, adjust polling intervals |
| Disable prune and assume safety | Does not block Application deletion via other paths | Protect the ApplicationSet loop and finalizers properly |
| Patch individual Applications while parent reconciles | Parent template can overwrite changes | Fix controlling source or apply verified exceptions |
| Delete parent to stop generation | Can trigger garbage collection | Use proper write-stopping mechanisms, understand owner references |
| Strip finalizers en masse | Drops lifecycle management or orphans resources | Investigate by group, restore connectivity, and plan cleanup |
| Revert a commit and close the incident | Generated set may still be incomplete; deletions may already be underway | Check names, UIDs, deletion timestamps, and workloads |
| Check only `count != 0` | Misses partial drops or full renames | Diff identity sets and spec contents |
| Use personal admin token to prove source is fine | Different identity from controller | Test using the controller's actual credentials and scope |
| Leave `create-update` indefinitely without inventory | Accumulates Applications outside inventory | Maintain a tracking register and approved cleanup workflow |

## 11. Completion Criteria for Incident Resolution

An incident should only close with evidence across the entire chain:

1. Root cause in source, permissions, selectors, templates, or lifecycle is identified.
2. No collection errors or partial data remain masked as success.
3. Desired Application set matches the approved business scope.
4. Live Applications hold the right identities, projects, destinations, and revisions.
5. Deleting objects are resolved; affected resources and data have recovery plans.
6. Workloads pass required operational checks.
7. Temporary policies, pinned revisions, and exceptions are either intentionally retained or verified removed.
8. Preventive improvements are added: empty-data tests, completeness checks, drop alerts, or cleanup review workflows.

"Generator stopped reporting errors," "ApplicationSet condition is green," and "Pods are still running" are three distinct signals. Connect them into proof that the source is right, the generated set is right, and the delivery system remains properly governed.

## 12. Self-Check Questions

1. Why does an explicit API error sometimes cause less Application loss than an HTTP success returning an empty list?
2. Under what scenario can a generated set dropping from 100 to 99 be more severe than dropping from 20 to 10?
3. Why is an Application's `allowEmpty: false` not a non-empty safeguard for an ApplicationSet?
4. When is `create-update` insufficient to prevent impact from bad inventory?
5. How do you prove a per-ApplicationSet policy is actually used by the controller?
6. Why shouldn't post-generation validation errors be treated the same as fetch or render errors?
7. In Merge, how can an empty override source alter behavior without reducing Application count?
8. What happens if you switch `sync` back on while retaining many out-of-set Applications?
9. Why does having the same Application name after recovery not prove the old object was preserved intact?
10. What evidence must be gathered before treating an empty PR set as valid cleanup?

## Reference Documentation

- [Controlling Resource Modification](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Controlling-Resource-Modification/): policies and scope of Application operation controls.
- [Application Pruning & Resource Deletion](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Application-Deletion/): owner references, `resources` finalizer, and workload retention.
- [Git Generator](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Generators-Git/): Git inventory sources, cache, and refresh.
- [Pull Request Generator](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Generators-Pull-Request/) and [SCM Provider Generator](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Generators-SCM-Provider/): API sources and filters.
- [Plugin Generator](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Generators-Plugin/): plugin output contract.
- [ApplicationSet controller v3.6.0](https://github.com/argoproj/argo-cd/blob/v3.6.0/applicationset/controllers/applicationset_controller.go), [template generation v3.6.0](https://github.com/argoproj/argo-cd/blob/v3.6.0/applicationset/controllers/template/template.go), [policy selection v3.6.0](https://github.com/argoproj/argo-cd/blob/v3.6.0/applicationset/utils/policy.go): verify behavior against a specific release.
- [argocd appset generate](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_appset_generate/): preview Application sets before applying.
