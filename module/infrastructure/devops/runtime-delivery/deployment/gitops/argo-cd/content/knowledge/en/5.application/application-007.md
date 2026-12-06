# Managing Labels, Annotations, and Display Info

As the number of Applications grows, the application name alone is not enough to quickly answer: which team owns it, which environment it runs in, where operational guides live, and who is responsible for keeping information current. Labels, annotations, and `spec.info` bring that context right to where operators work.

This lesson guides you through organizing Application metadata, filtering applications by label, adding information and links in the UI, and managing those fields from the declarative source. You will also distinguish metadata on the Application from metadata on workloads and the keys Argo CD uses to control behavior.

## 1. Choose the Right Place to Store Information

Three commonly used locations serve different purposes:

| Location | Best suited for | Examples |
| --- | --- | --- |
| Application `metadata.labels` | Short, standardized values needed for selection/filtering by group | Team, environment, system, criticality tier |
| Application `metadata.annotations` | Notes, URLs, supplementary data, or directives for tools that understand the key | Description, runbook links, UI preferences |
| Application `spec.info` | Extra labeled lines for humans to read on the details page | Operating unit, lab purpose, support contact |

Practical rule of thumb: if you need to query "give me all Applications belonging to team platform in environment lab," use labels. If you need a long descriptive sentence or URL, use a dedicated annotation or appropriate display mechanism. If you need a few labeled lines in the details view, use `spec.info`.

One field does not substitute for another. Writing `Environment: production` in `spec.info` does not create a label usable with `-l`; a label `team=platform` does not automatically become a clickable link to the team's page.

These values help describe configuration, but do not prove actual configuration. An environment label does not determine destination; a team label does not grant deployment permissions. To know the actual cluster/namespace or permission scope, always read destination, project, and related policies.

## 2. Designing Labels That Work Consistently

### 2.1. Use Short, Stable Keys and Values

Example metadata on an Application:

```yaml
metadata:
  name: first-web
  namespace: argocd
  labels:
    training.example.com/team: platform
    training.example.com/environment: lab
    app.kubernetes.io/name: first-web
    app.kubernetes.io/part-of: learning-platform
```

The prefix `training.example.com` is an illustrative domain for organizational keys. In production systems, pick a prefix your team controls, and standardize key names and value sets. Avoid mixing `env`, `environment`, and `stage` for the same concept without a clear reason.

A label key has an optional DNS prefix and a name segment; the name segment is at most 63 characters. A label value is also at most 63 characters, follows specific character rules, and is unsuitable for URLs or long prose descriptions. Values like `lab`, `staging`, and `production` work far better in selectors than freeform text. [Labels and Selectors](https://kubernetes.io/docs/concepts/overview/working-with-objects/labels/)

Keep values explicitly quoted as strings when YAML might otherwise parse them as another type:

```yaml
labels:
  training.example.com/cost-code: "1001"
  training.example.com/customer-facing: "false"
```

Do not use timestamps, long build URLs, or change notes as classification labels when the need is merely reading information. Decide which data genuinely needs filtering, who updates it, and when a value becomes stale.

### 2.2. Understand Standard Labels by Their Intended Meaning

The `app.kubernetes.io/...` group is a convention recommended by Kubernetes, such as:

| Label | Descriptive meaning |
| --- | --- |
| `app.kubernetes.io/name` | Name of the application |
| `app.kubernetes.io/component` | Component in the architecture, such as frontend or database |
| `app.kubernetes.io/part-of` | Larger system to which the component belongs |
| `app.kubernetes.io/version` | Version recorded by maintainers |
| `app.kubernetes.io/managed-by` | Tool managing the resource |

This is a metadata convention, not a mechanism that automatically computes values. Writing a version on an Application does not change the image and does not automatically update with deployed revisions. If displaying versions, ensure there is a reliable update source. [Recommended Labels](https://kubernetes.io/docs/concepts/overview/working-with-objects/common-labels/)

In particular, `app.kubernetes.io/instance` can also be involved in Argo CD's resource tracking mechanism under certain configurations. Do not use this key as an arbitrary team label; tracking is explained below.

## 3. Selecting and Inspecting Applications with Labels

Assume the Application lives in the `argocd` namespace on the cluster running Argo CD. With the right Kubernetes context, you can display labels as columns:

```bash
kubectl -n argocd get applications.argoproj.io -L training.example.com/team,training.example.com/environment
```

Filter by one label:

```bash
kubectl -n argocd get applications.argoproj.io -l training.example.com/team=platform
```

Or filter by two conditions:

```bash
kubectl -n argocd get applications.argoproj.io -l 'training.example.com/team=platform,training.example.com/environment=lab'
```

With the Argo CD CLI logged into the right server and permission to view applications:

```bash
argocd app list --app-namespace argocd -l 'training.example.com/team=platform,training.example.com/environment=lab'
```

`list` supports label selectors, including equality, set-based matching, and key existence checks. Conditions combined in a single selector must all hold simultaneously. Use simple, well-understood selectors when building lists for operational actions. [argocd app list](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_app_list/)

An empty filter result does not prove the Application was deleted: the label may not have been written properly, the value may differ from convention, the Application namespace may be different, the CLI may target another instance, or your account may lack view permission. Inspect a specific Application and compare its metadata.

Before running a selector-driven action affecting multiple applications, always preview the matching list first. Changing a label can move an application into or out of a set targeted by other tooling; metadata must also be reviewed with awareness of systems consuming it.

## 4. Annotations Store Data and Tool Directives by Key

### 4.1. Annotation Values Are Strings

Example organizational notes:

```yaml
metadata:
  annotations:
    training.example.com/description: "Web application for the GitOps hands-on lab."
    training.example.com/change-record: "LAB-104"
    training.example.com/reviewed: "true"
```

Annotation keys and values are strings. Annotations can hold content unsuitable for labels; still, do not treat metadata as a document store or credential vault. Keep notes brief and link to managed documentation. Kubernetes does not use annotations like label selectors to group objects. [Annotations](https://kubernetes.io/docs/concepts/overview/working-with-objects/annotations/)

A custom annotation only has effect when a human or tool knows to read it. Setting `training.example.com/reviewed: "true"` does not create an approval workflow in Argo CD. Document such conventions clearly so operators do not confuse self-declared data with enforced control evidence.

### 4.2. Not Every Annotation Is Just Informational

Argo CD uses many behavior-controlling keys: requesting refresh, skipping reconciliation, configuring sync options, hooks, or sync waves. Each key has a specific resource scope and supported values. An annotation containing "skip" or "ignore" can alter how the system observes or deploys resources, so never copy one just to make the UI look nicer.

Check the official key reference to see whether a key applies to an Application, an ApplicationSet, or a child resource. A key placed on the wrong object may fail to affect your intended target. Transient request keys like refresh may also be consumed and removed by the controller, so do not blindly hardcode them in long-term declarative files. [Annotations and Labels used by Argo CD](https://argo-cd.readthedocs.io/en/stable/user-guide/annotations-and-labels/)

## 5. Adding Readable Details on the Details Page with `spec.info`

`spec.info` is a list of `name` and `value` pairs:

```yaml
spec:
  info:
    - name: "Operating Unit"
      value: "Platform"
    - name: "Purpose"
      value: "Lab for syncing a Kubernetes app from Git"
    - name: "Support Guide"
      value: "Open the runbook before troubleshooting sync errors"
```

This information is displayed on the Application details page. It is an Application spec field—not `metadata.info`, not an arbitrary map, and not `status`. Each item must preserve the structured `name`/`value` format. [Add extra Application info](https://argo-cd.readthedocs.io/en/stable/user-guide/extra_info/)

Use `info` for content operators need to read quickly. If you need a clickable link in the UI, use the external link mechanism rather than relying on how a URL string inside `info` might happen to render.

Avoid misleading lines like a hardcoded `Status: Healthy`. Sync and health must come from reconciliation results, not manual notes. Similarly, a note saying "deployed commit X" can go stale right after the next deployment unless an update process maintains it.

## 6. Attaching Operational Links and UI Preferences

### 6.1. External Links Pointing to Runbooks or Dashboards

Argo CD supports annotations formatted as `link.argocd.argoproj.io/{name}`. Example on a resource:

```yaml
metadata:
  annotations:
    link.argocd.argoproj.io/runbook: "https://docs.example.com/runbooks/first-web"
    link.argocd.argoproj.io/dashboard: "https://monitoring.example.com/d/first-web"
```

The key suffix distinguishes each link. Values are HTTP(S) URLs; in the lab, replace sample URLs with real pages you have permission to access. Links appear attached to the corresponding resource in the Argo CD details view. Auto-detecting URLs from Ingress is a separate mechanism; adding a link annotation does not create an Ingress or route traffic to the app. [External URL Links](https://argo-cd.readthedocs.io/en/stable/user-guide/external-url/)

To attach a link to a Deployment in the resource tree, place the annotation on the Deployment manifest. Placing it on the Application makes it Application metadata; verify the exact display location in your running UI version.

Pick stable URLs to shared runbooks or dashboards. Never include tokens in query strings, use temporary secret-bearing share links, or assume anyone with Argo CD read access automatically has access to external systems.

### 6.2. Default View Mode per Application

Example choosing the resource tree when opening details:

```yaml
metadata:
  annotations:
    pref.argocd.argoproj.io/default-view: "tree"
```

UI documentation lists `tree`, `pods`, `network`, and `list`. For the Pods view, `pref.argocd.argoproj.io/default-pod-sort` can pick default grouping such as `node`, `parentResource`, or `topLevelResource`. These are display preferences; they do not schedule Pods onto nodes or change sync ordering. [UI Customization](https://argo-cd.readthedocs.io/en/stable/operator-manual/ui-customization/)

Example using Pods view grouped by node:

```yaml
metadata:
  annotations:
    pref.argocd.argoproj.io/default-view: "pods"
    pref.argocd.argoproj.io/default-pod-sort: "node"
```

Choose the mode suited to your team's common workflow. The resource tree makes resource relationships easy to inspect; Pods view is handy when reading Pod status. Operators still need to inspect sync, health, and messages rather than relying solely on UI layout.

### 6.3. Application-Specific Notices When Supported by Version

Current documentation includes an Application Notice mechanism using annotations on the Application:

```yaml
metadata:
  annotations:
    notice.argocd.argoproj.io/content: "Lab application; check the runbook before changing configuration."
    notice.argocd.argoproj.io/severity: "info"
    notice.argocd.argoproj.io/url: "https://docs.example.com/runbooks/first-web"
```

Notices can appear on the details page and as an indicator in the applications list. The `info`, `warning`, and `critical` severity levels describe notice style; they do not replace health status and do not block sync. Check your installed version's documentation before using this, as older UI versions may not support it. Remove or update notices when the context no longer applies. [Application Notice](https://argo-cd.readthedocs.io/en/stable/user-guide/application-notice/)

Notice annotations are an optional extension; the basic lab below does not depend on this feature.

## 7. Metadata Does Not Automatically Propagate from Application to Workloads

These three places belong to three distinct objects/scopes:

| Declaration location | Where metadata is applied |
| --- | --- |
| `Application.metadata.labels` | The Application object |
| `Deployment.metadata.labels` | The Deployment object created from the source |
| `Deployment.spec.template.metadata.labels` | The Pod template used to create Pods |

For example, adding `training.example.com/team: platform` on the Application only helps select Applications by label. To filter Pods by team, manage labels in the workload's Pod template via manifests or the corresponding renderer. Adding a label to Deployment metadata does not automatically add it to the Pod template either.

With Helm, look for chart-supported values or appropriate templates; with Kustomize, choose the configured labels/annotations mechanism and transformation scope. Always inspect rendered output. Do not assume all common labels should be added to Service/Deployment selectors, as selectors control workload matching and some selectors are immutable after creation.

Changing a display annotation on an Application normally does not trigger a workload rollout. However, changing the Pod template can create new Pods, and other controllers may watch labels to trigger actions. When reviewing metadata, know which object it sits on and what reads that key.

## 8. Keep Classification Labels Separate from Tracking Metadata

Argo CD needs to identify which resources belong to which application. Depending on instance configuration, it may use the `argocd.argoproj.io/tracking-id` annotation, a label, or a combination of annotation and label. `app.kubernetes.io/instance` may be used for tracking in label mode; organizations can also configure a custom key.

Therefore, do not manually edit or remove `tracking-id` or tracking keys to "clean up labels." Do not copy tracking metadata from another application's resources onto a new workload. Altering these can disrupt resource identification, comparison, and pruning. [Resource Tracking](https://argo-cd.readthedocs.io/en/stable/user-guide/resource_tracking/)

To record team/environment, use dedicated classification keys as in the lab. Changing tracking mechanisms is an instance-level administrative configuration and migration requiring a dedicated process; this lesson only manages team-owned metadata.

## 9. Managing Metadata from the Right Declarative Source

### 9.1. Applications Managed Directly or from Git

If the Application manifest lives in Git and is managed by a parent Application, edit labels, annotations, and `info` in the source file and review the change. A child Application having its own workload source does not mean the child Application's own metadata lives in that same workload directory.

In a lab managing the Application directly, you can edit the created file and reapply it. Do not take a full live export containing `uid`, `resourceVersion`, `managedFields`, and `status` as your new declarative file just to change one label.

Commands like `kubectl label` or `kubectl annotate` can be handy for intentional direct changes. However, direct edits must be reflected in the managing source to persist. When a key unexpectedly reverts to its old value, find the controller or declarative source owning it before overwriting it again.

### 9.2. Applications Generated by an ApplicationSet

Metadata meant for generated Applications usually belongs in `spec.template.metadata` or generator templates, not solely on `metadata` of the ApplicationSet object itself. Directly editing a generated child Application can be reverted to the template by the controller.

ApplicationSet provides `preservedFields` to retain certain labels/annotations by design. Do not assume every key edited outside the template will survive; check preservation settings and controller-managed fields. [Controlling Resource Modification](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Controlling-Resource-Modification/)

If a team wants another tool to update a specific key, agree on who owns that key and how it is preserved. Avoid two controllers continually overwriting the same metadata field.

## 10. Lab: Adding Metadata and Verifying What Operators See

### 10.1. Prepare the Lab Application

Assume Argo CD is in namespace `argocd`, workload namespace `gitops-demo` exists, your repository has `apps/first-web` on branch `main`, the `default` project permits source/destination, and Argo CD has required permissions. Replace the `your-org` URL. Use a new lab Application or edit your existing source file after checking the other fields.

```yaml
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: first-web
  namespace: argocd
  labels:
    training.example.com/team: platform
    training.example.com/environment: lab
    app.kubernetes.io/name: first-web
    app.kubernetes.io/part-of: learning-platform
  annotations:
    training.example.com/description: "Application for practicing metadata in Argo CD."
    link.argocd.argoproj.io/runbook: "https://docs.example.com/runbooks/first-web"
    pref.argocd.argoproj.io/default-view: "tree"
spec:
  project: default
  source:
    repoURL: https://github.com/your-org/gitops-demo.git
    targetRevision: main
    path: apps/first-web
  destination:
    server: https://kubernetes.default.svc
    namespace: gitops-demo
  info:
    - name: "Operating Unit"
      value: "Platform"
    - name: "Environment"
      value: "Lab for GitOps hands-on practice"
```

This is a manual Application without automated sync. Replace the runbook URL with a real page to test the link. For an existing Application, do not overwrite its active source, destination, or policy just to copy the metadata fields from this example. `info` structure and Application fields are described in [Application Specification Reference](https://argo-cd.readthedocs.io/en/stable/user-guide/application-specification/).

### 10.2. Save and Read Back Metadata

If the lab is managed directly via `first-web-application.yaml`, run against the cluster hosting Argo CD:

```bash
kubectl config current-context
kubectl apply --dry-run=server -f first-web-application.yaml
kubectl apply -f first-web-application.yaml
kubectl -n argocd get application first-web --show-labels
kubectl -n argocd get application first-web -o yaml
```

If the Application is managed via Git/ApplicationSet, apply the change at the corresponding source and read back the live object. Do not apply a direct configuration in parallel to compete with the managing controller.

Verify: labels are stored properly as strings; annotations preserve exact URLs; `spec.info` is a properly structured list; source/destination/policy were not unintentionally altered. The API accepting the file does not prove the runbook URL exists or that the UI supports every optional annotation.

### 10.3. Verify Queries and UI Display

```bash
argocd app list --app-namespace argocd -l 'training.example.com/team=platform,training.example.com/environment=lab'
argocd app get first-web --app-namespace argocd -o yaml
```

In the UI, open `argocd/first-web`, inspect labels and extra info on the details page, check the default view mode, and locate the runbook link on the corresponding resource. Click the link to confirm it reaches the intended documentation and that users have permission to read that page.

You do not need to sync the workload merely to verify a display-only edit written directly on the Application. If metadata resides in an Application file managed by a parent application, you still need that parent layer's sync flow to update the Application object. Distinguish an operation updating the Application from an operation deploying its workload.

### 10.4. Update and Clean Up Metadata Across the Lifecycle

Try editing the description or adding an info item in the lab source, save it, and verify the UI updates. When removing a key, remove it from the authoritative source and inspect the live object; do not assume applying a file missing a key removes every key previously added by other tools.

Remove maintenance notices once the window ends, update links when documentation moves, and update team ownership during handovers. Even "display-only" fields need an owner; otherwise they easily go stale right when an incident strikes.

## 11. Isolating Common Issues

| Symptom | Where to check |
| --- | --- |
| API rejects label | Length/characters, string type, URL or long text put in the wrong place |
| API rejects annotation | Value parsed by YAML as boolean/number or map/list |
| Selector finds no Applications | Namespace, instance, view permissions, key/value, and selector combination |
| Info lines missing | Placement of `spec.info`, list structure, and live object |
| Link does not appear as expected | Exact prefix, URL, object holding annotation, and UI version |
| Link opens wrong page or fails access | Current URL, login, and permissions in the external system |
| Annotation changes and reverts | Git, ApplicationSet, another tool, or preservation settings managing the key |
| Team label missing on Pods | Whether label was placed on Application, Deployment, or Pod template |
| Resources suddenly change tracking | Whether someone edited `tracking-id` or the instance label in use |

After this lesson, you should be able to build a small, trustworthy metadata set for operators: labels to locate the right set of Applications, info to read context, links to open the right support resources, and keys with clear owners responsible for updates. At the same time, you should be able to pinpoint which object each field lives on and whether any tool interprets it as operational behavior.
