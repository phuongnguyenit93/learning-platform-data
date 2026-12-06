# Standardizing Self-Service Workflows with Clear Boundaries and Approval Permissions

A team can self-register applications, propose releases, and track results without needing Argo CD administrative permissions. The prerequisite is that the self-service path has an input contract, enforced boundaries, and designated decision owners for each approval.

If every request requires the platform team to edit YAML manually, the workflow scales poorly. If broad Application creation or ApplicationSet edit permissions are simply handed out, teams may receive power exceeding agreed boundaries. Standardizing the workflow lets repetitive operations follow a clear path while boundary changes are handled by authorized principals.

This lesson belongs to the **Team Isolation** chapter of the **DEVOPS_ARGO_CD** module. Its focus is designing a self-service GitOps flow, linking Git permissions with AppProject, RBAC, and Kubernetes policies, and retaining approval and deployment evidence.

## 1. Define the self-service unit and its owners

Before choosing a portal or generator, describe what teams may request. Example:

```text
Product: registering Red's application in the dev environment
Inputs: application name, verified workload commit
Output: one Application from the standard template
Scope: Red workload repository, namespace team-red-dev
Business owner: team Red
Template and boundary owner: platform
Request path: pull request in the declarative repository
```

The self-service unit may be an Application, an ephemeral environment, or a promotion. Do not bundle everything into a free-form intake accepting raw governance manifests.

### Distinguish in-scope operations from scope changes

Changing the revision of Red's application in the provisioned dev namespace is an in-scope operation. Adding a cluster, permitting CRDs, switching projects, or granting `exec` is a scope change.

Both request types can share an intake system, yet require different approvers and execution paths. Release reviewers are not automatically authorized to expand team-wide permissions.

### Everything needs a clear management source

A sample design can assign:

| Object | Management source | Owner |
|---|---|---|
| Workload, Helm values, or Kustomize overlays | Workload repository | Application team |
| Registration/promotion requests | Declarative request repository | Proposing team, assigned reviewers |
| ApplicationSets and templates | Platform repository | Platform |
| AppProject, RBAC, credentials | Governance repository or corresponding governance mechanism | Platform/identity governance |
| Quotas, admission, baseline namespaces | Cluster configuration source | Cluster owner |

Applications generated from an ApplicationSet are modified at their generating source. Editing a child Application directly while forgetting the template can cause changes to be overwritten on the next reconciliation cycle.

## 2. A standard workflow with visible decision points

Illustrative flow:

```mermaid
flowchart TD
    A[Team creates request in Git] --> B[Schema and policy validation]
    B --> C[Render projected Application set]
    C --> D[In-scope reviewer inspects diff]
    D --> E[Merge into protected branch]
    E --> F[ApplicationSet creates or updates Application]
    F --> G[Argo CD reconciles workload]
    G --> H[Verify revision, result, and owner]
    B -->|Failed| R[Return specific error to requester]
    C -->|Out of bounds| R
```

Arrows do not appear automatically just because Argo CD is installed. Git provider, CI, generators, and sync settings must be wired according to design.

### Self-service does not mean every request waits for the same person

An in-contract dev change may require a team reviewer. A production promotion may require designated release owners. Adding a new destination requires infrastructure and platform owners.

Standardization means knowing upfront which category a request belongs to, what gets checked, and who decides. Routine requests do not need to be re-interpreted from scratch by the platform team.

### Do not treat form state as execution authority

A field like `approved: true`, a `ready` label, or an annotation holding a ticket ID can aid tracking. If requesters can edit them themselves, they do not prove an authorized person approved the change.

Execution decisions must rely on controlled mechanisms: required reviews, repository rules, trusted workflows, or integrated approval systems. Metadata only points to corresponding evidence.

## 3. Write a permissions matrix before issuing credentials

Example matrix for Red:

| Action | Proposer | Approver | Enforcement mechanism |
|---|---|---|---|
| Register dev app within granted scope | Red member | Red reviewer per team rules | Valid PR, platform-managed ApplicationSet |
| Change dev revision | Red member/assigned CI | Per dev policy | Merge followed by automated sync |
| Production promotion | Red member | Designated release reviewer | Production PR, merge to tracked source |
| Open new repository or namespace | Requesting team | Platform and target owner | Policy edit in governance source |
| Grant logs, exec, actions, or tokens | Owner proposes | Corresponding permission admin | Verified binding/policy change |
| Delete application with data | Application owner | Data and operations owner | Dedicated lifecycle plan |
| Emergency handling | Assigned on-call | Per organization's emergency mechanism | Scoped, time-bound permission with evidence |

This is a sample design policy, not a default Argo CD role set.

### Separate three distinct decisions

**Content approval** answers whether the change is suitable. **Scope-expansion approval** answers what extra actions a team is allowed to take. **Execution authorization at the present moment** answers whether an approved change may deploy now.

A Sync button is only an execution action using corresponding permissions. It does not require another person to have reviewed the content beforehand.

If organizational policy requires proposer and approver to be different people, that rule must be enforced in the approval system. Two group names in documentation do not guarantee the same person is not in both roles.

## 4. Boundaries must be placed at the right layer

No single Argo CD field controls every part of the workflow.

| What to restrict | Appropriate layer in design |
|---|---|
| Who edits requests, who merges | Repository permissions, branch protection/ruleset |
| Permitted input fields | Schema and CI validation |
| Project/repository/destination of generated Applications | Platform-owned templates and AppProject |
| Who operates via Argo CD API/UI | Argo CD RBAC |
| Who edits Applications/AppProjects directly via kubectl | Kubernetes RBAC and matching admission |
| CPU, RAM, object count in namespace | ResourceQuota/LimitRange and cluster policies |
| Number of Applications generated from request set | Full input-set checks, self-service limits |
| Acceptable workload shape | Render checks and admission policies |
| Sync timing | Release policies and sync windows if used |

AppProject can restrict source repositories, destinations, and resource kinds; this is an application policy layer, not a replacement for the entire review workflow. [Argo CD Projects](https://argo-cd.readthedocs.io/en/stable/user-guide/projects/).

### Checks in CI and at the API serve different purposes

CI gives early errors on content proposed for merge. Admission inspects actual requests entering Kubernetes against active policies.

If a valid direct write path is granted, CI checks alone do not cover that path. Conversely, admission does not know all business semantics—such as whether a service has an on-call owner—unless the system is designed to supply and validate that information.

Kubernetes supports declarative admission validation in CEL via ValidatingAdmissionPolicy; policies and bindings must be configured to take effect. [Validating Admission Policy](https://kubernetes.io/docs/reference/access-authn-authz/validating-admission-policy/).

## 5. Small, versioned input contracts

Example self-service contract version `application-registration-v1` accepting only two fields:

```json
{
  "appName": "catalog",
  "revision": "0123456789abcdef0123456789abcdef01234567"
}
```

The SHA above only illustrates format; replace with a real verified commit in the workload repository.

Sample contract:

| Field/condition | Rule |
|---|---|
| appName | Name registered to the team, simple DNS format and bounded length |
| revision | Full commit in the granted workload repository with matching check results |
| Unknown fields | Rejected so users do not assume uncontracted fields take effect |
| Unique registration | One `appName` per team/environment scope |
| Source path | Derived from standard template and validated `appName` |
| Dev registration count | E.g., max 20; checked across the full projected post-merge set |
| Owner | Pulled from managed ownership registry, not freely self-edited |

A regex checking SHA format does not prove the commit exists, belongs to a release branch, or passed checks. A name regex does not prove the team holds rights to that name. Semantic validation is also required.

### Boundary fields stay out of ordinary forms

In this design, requesters do not freely choose `project`, `repoURL`, cluster server, destination namespace, plugins, credentials, or sync options.

Platform fixes those fields in templates. When needing to change them, users follow a scope-expansion request rather than adding a key to JSON and expecting the controller to accept it.

### Names and paths must be validated before rendering

`appName` is used to derive the Application name and source path. Allow only values matching the contract; reject arbitrary paths or using unvalidated strings in templates.

After rendering, still verify valid names, no collision with other Applications, and no multiple sources managing the same Kubernetes identity. Two differently named Applications can render the exact same ConfigMap or Deployment.

## 6. Organizing repositories and reviews by ownership

Illustrative declarative repository:

```text
self-service-config/
  requests/
    team-red/
      dev/
        catalog.json
      prod/
        catalog.json
  platform/
    applicationsets/
    projects/
  policies/
  .github/
    CODEOWNERS
    workflows/
```

A single repository is only one illustrative choice. If write permissions, rules, and trust levels are hard to separate, use a dedicated governance repository.

On GitHub, an illustrative CODEOWNERS:

```text
/requests/team-red/dev/  @example/red-reviewers
/requests/team-red/prod/ @example/red-release-approvers
/platform/              @example/platform-owners
/policies/              @example/platform-owners
/.github/               @example/platform-owners
```

These teams must exist and hold appropriate permissions. Place CODEOWNERS on the target branch and protect the files governing reviews/CI themselves.

### CODEOWNERS must be paired with mandatory rules

GitHub CODEOWNERS designates responsible reviewers; required code-owner review must be enabled for reviews to become a merge condition. When multiple owners appear on one line, one owner's approval may satisfy that rule; do not assume listing two teams forces both teams to agree. [About code owners](https://docs.github.com/en/repositories/managing-your-repositorys-settings-and-features/customizing-your-repository/about-code-owners).

If production policy demands two independent approver types, implement and verify rules/workflows capable of enforcing that exact condition.

### Approvals must bind to the final content

Require status checks and reviews on the final diff; configure stale-approval handling when diffs change per organizational requirements. Control bypass and direct-push rights for humans, bots, and delegated admins as well.

GitHub branch protection includes options for required reviews, required checks, and bypass restrictions. Exact capabilities depend on repository type and plan. [About protected branches](https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/managing-protected-branches/about-protected-branches).

A PR with an “approved” comment is not guaranteed to be blocked from merging when conditions are missing. Test the actual merge path with appropriate identities in a lab.

## 7. AppProject for the granted scope

Example Red dev project for a practice service deploying only ConfigMaps:

```yaml
apiVersion: argoproj.io/v1alpha1
kind: AppProject
metadata:
  name: team-red-dev
  namespace: argocd
spec:
  description: Red dev applications created through the approved catalog
  sourceRepos:
    - https://git.example.com/teams/red-workloads.git
  destinations:
    - server: https://kubernetes.default.svc
      namespace: team-red-dev
  clusterResourceWhitelist: []
  namespaceResourceWhitelist:
    - group: ""
      kind: ConfigMap
```

The workload namespace is pre-provisioned by the platform. This template creates no Namespaces, CRDs, RoleBindings, or Argo CD governance objects.

When evolving the service to real Deployments/Services, the platform releases a new template version and opens resource kinds intentionally, paired with workload policies. Do not add wildcards just so any manifest passes.

### An allowed repository does not mean every path is authorized

An AppProject allowing Red's repository does not create per-directory Git ACLs. In this lesson's design, source paths are structurally fixed and additionally validated in CI.

If multiple teams hold different permissions in the same repository, evaluate every source each team can edit and the workloads those sources generate. Destination rights must also match actual rendered resource namespaces.

### Do not place governance resources in tenant workload sources

Workload edit rights should not automatically allow changing AppProjects, RBAC, templates, or boundary-defining credentials. Those objects belong in governance sources with separate owners.

Do not use a project permitted to write into `argocd` as a convenient default for every team. This lesson keeps workload namespaces separate from the control plane.

## 8. Platform-managed ApplicationSets, team-proposed inputs

The Git file generator can read parameters from JSON/YAML to generate Applications. The following example uses Go templates and errors on missing required keys. [Git Generator](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Generators-Git/).

```yaml
apiVersion: argoproj.io/v1alpha1
kind: ApplicationSet
metadata:
  name: team-red-dev-catalog
  namespace: argocd
spec:
  goTemplate: true
  goTemplateOptions:
    - missingkey=error
  generators:
    - git:
        repoURL: https://git.example.com/platform/self-service-config.git
        revision: main
        files:
          - path: requests/team-red/dev/*.json
  template:
    metadata:
      name: 'red-{{.appName}}-dev'
      labels:
        owner-team: red
        environment: dev
        catalog-version: application-registration-v1
    spec:
      project: team-red-dev
      source:
        repoURL: https://git.example.com/teams/red-workloads.git
        targetRevision: '{{.revision}}'
        path: 'apps/{{.appName}}'
      destination:
        server: https://kubernetes.default.svc
        namespace: team-red-dev
      syncPolicy:
        automated:
          enabled: true
          prune: false
          selfHeal: true
          allowEmpty: false
```

Replace input URLs and revisions with real sources; verify version/CRD support for fields. The generator repository and workload repository serve distinct roles. Credentials to read them are provisioned by the platform per installation mechanisms, never pulled from request contents.

### This template is not a complete validation engine

`missingkey=error` catches missing parameters; it does not check whether the name belongs to Red, whether the SHA was approved, total app count, or schemas forbidding unknown fields. Those checks must run on the request intake/merge path.

Project, repo, and destination in the template are fixed values. Teams cannot edit the ApplicationSet or its source via ordinary self-service paths.

### Permission to edit generator sources also carries impact

ApplicationSet can create/update/delete many Applications. Input sources must be controlled even when users lack rights to edit the ApplicationSet CR; for instance, adding many files can multiply generated applications.

Keep ApplicationSet administration with the platform and review generator sources against service limits. In particular, avoid interpolating arbitrary projects from requests into templates. [ApplicationSet Security](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Security/).

### Do not use child Application edits as a customization path

If a new field is needed, release a contract/template version with checks and owners. Avoid establishing a habit of editing child Applications in the UI expecting the controller to preserve them.

For temporary actions like pausing automated sync, find the exact source actually controlling that field. Editing only the child Application may not produce durable state in an ApplicationSet model.

## 9. Argo CD permissions tailored to observation and operations

The lesson's primary flow deploys via approved Git changes and automated sync. Red members only need Application read access to monitor; portals do not need admin tokens to call the Sync API for every request.

Example policy lines added to the managed RBAC source:

```csv
p, role:red-observer, applications, get, team-red-dev/red-*-dev, allow
p, role:red-observer, applications, get, team-red-prod/red-*-prod, allow
g, org:red-members, role:red-observer
```

The example assumes Applications reside in the control plane namespace and SSO groups are verified. If placing Applications in other namespaces, RBAC objects include the Application namespace; adjust identifiers accordingly.

Keep `policy.default` appropriately minimal. Permissions from the default role are not revoked solely by a deny rule in another policy. See [RBAC Configuration](https://argo-cd.readthedocs.io/en/stable/operator-manual/rbac/).

### Grant additional permissions per specific operation

Reading an Application does not automatically grant viewing logs, exec, restart, editing fields, or deleting resources. If teams need further operations, specify the action type, app scope, and permission approver.

Do not grant `applications, *` just for users to check status. Do not share admin accounts between humans and portals; if a service needs API access, it uses a dedicated scoped identity with managed lifecycle.

### Kubernetes paths must align with the Git design

If members still hold permission to patch Applications or AppProjects directly via Kubernetes, they have a path outside the described PR workflow. Check actual RoleBindings/ClusterRoleBindings and related admission policies.

In the model with Applications in `argocd`, teams are not given direct write permissions into the control plane namespace. If adopting Applications in any namespace, coordinate global namespace scope, `sourceNamespaces`, and Kubernetes RBAC per feature documentation. [Applications in any namespace](https://argo-cd.readthedocs.io/en/stable/operator-manual/app-any-namespace/).

## 10. Promotion approvals and deployment timing

A production design can use a separate ApplicationSet, separate project, separate destination, and protected production request source. The template fixes production scope; requests select only qualified revisions.

If automated sync is enabled, merging a production request is the action moving approved desired state into deployment. Workflows must state this clearly so reviewers know their approval can trigger automatic deployment.

Argo CD can reconcile automatically when detecting drift between desired source and live state. Pipelines do not necessarily need to call the Sync API under this flow. [Automated Sync Policy](https://argo-cd.readthedocs.io/en/stable/user-guide/auto_sync/).

### Approved revisions must match executed revisions

Full commit pinning identifies a concrete workload source. With Helm/Kustomize or multiple sources, actual dependencies, values, overlays, and artifacts used must also be known; a SHA field in a request does not prove all external inputs are fixed.

Manifests hardcoding a dev namespace do not become production manifests just by changing the destination namespace. Prepare production sources/overlays and inspect rendered outputs per environment.

### If a manual execution step is required after approval

Automated sync can be kept off with a separate executor performing releases after verifying conditions. In that case, document who invokes the executor, which approvals the executor verifies, and which revisions are permitted.

Argo CD's `sync` permission does not express “only the SHA in the approved ticket.” The sync command can specify revisions; API permissions must be evaluated alongside the call path and executor policy. [argocd app sync](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_app_sync/).

If strict revision binding is required, do not hand broad Sync permissions to humans and rely on runbook reminders. The executor is a trusted component that must hold credentials, validate inputs, and record appropriate evidence.

### Sync windows are time conditions

Sync windows can allow/deny syncs on schedule, affecting both manual and automated syncs; configuration also offers options for manual syncs. They do not verify that reviewers approved a change. [Sync Windows](https://argo-cd.readthedocs.io/en/stable/user-guide/sync_windows/).

An approved change outside hours may be waiting for a window. An open window also does not replace the requirement that content be approved in the governance source.

## 11. Resource and workload volume limits

Limiting total app count must pair with workload limits. Example of a platform-managed quota for a dev namespace:

```yaml
apiVersion: v1
kind: ResourceQuota
metadata:
  name: team-red-dev-budget
  namespace: team-red-dev
spec:
  hard:
    requests.cpu: "2"
    requests.memory: 4Gi
    limits.cpu: "4"
    limits.memory: 8Gi
    pods: "20"
    configmaps: "40"
```

This is an example budget to tune to real needs. When the service permits Pods/Deployments, workload sources must satisfy requests/limits and corresponding policies.

ResourceQuota caps total resources or object counts per namespace. It does not act as a quota of “20 Applications for project Red” when multiple projects store Applications inside the same `argocd` namespace. [Resource Quotas](https://kubernetes.io/docs/concepts/policy/resource-quotas/).

### Validate the resulting set rather than individual files alone

CI should evaluate the projected post-change Application set: total count, names, owners, sources, destinations, and apps dropped from generation.

A schema-valid file can still conflict with another file. Multiple PRs checked concurrently against an old base can also collectively exceed quotas after merge; pick merge-state checking mechanisms suited to your Git provider.

### Balance control plane serving capacity too

Do not count workload CPU alone. App count, object count, change frequency, Helm/Kustomize rendering, and generator polling also create operational load.

Set initial limits based on measured capacity, monitor request latency and reconcile queues, and adjust via owned policy changes. An arbitrary number in documentation is not an enforced limit.

## 12. Checks and error messages in the self-service path

A pre-merge pipeline can run in order:

1. Validate edit permissions on paths and request schema; reject unsupported fields.
2. Check that the name is allocated, revision exists, and release prerequisites are met.
3. Generate the projected Application set using tools matching the chosen version.
4. Check project, source, destination, policies, and count limits.
5. Render workloads at the exact revision with matching Helm/Kustomize; inspect resource kinds, namespaces, and lifecycle changes.
6. Output diffs and check results for reviewers on the final content slated for merge.

Do not treat successful JSON parsing as having validated manifests, target permissions, and change impact.

### Untrusted inputs must not alter validation rules

Workflows, policies, and templates are part of the governance source. A PR altering rules to pass checks must be reviewed with corresponding governance authority.

Design PR CI not to execute untrusted code with privileged deployment credentials. Credentials used for source checks, if needed, carry scoped permissions; secrets must never print to logs or enter diff artifacts.

### Errors should lead to concrete actions

Example good message:

```text
Request: team-red/dev/catalog
Failed: revision lacks required release check results
Checked value: <commit SHA>
Action: complete workload pipeline and resubmit an eligible revision
Support owner: workload pipeline management team
```

A generic “insufficient permissions” message makes self-service difficult. Distinguish contract errors, policy errors, unreadable source errors, window-blocked apps, and post-deployment workload errors.

Do not loosen policies or switch projects when hitting errors. If scope expansion is needed, route the request to the proper change type for decision.

## 13. Mini-lab: register an app through the standard path

The lab uses a dedicated Argo CD instance, a pre-provisioned `team-red-dev` namespace, and the two illustrative repositories replaced with real URLs. Deploy only a ConfigMap to observe the workflow without external applications.

### 13.1. Prepare sources and identities

Platform manages the projects/templates from earlier sections. The Git provider has review rules and checks per design. Red users can propose dev requests, read Applications, and cannot edit governance directly.

In the workload repository, path `apps/catalog` contains the manifest:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: catalog-settings
  namespace: team-red-dev
data:
  release: lab-v1
  owner: red
```

Commit the manifest, obtain the real SHA, and run prescribed workload checks. Request `requests/team-red/dev/catalog.json` uses `appName: catalog` and that SHA.

If recreating the lab, confirm a ConfigMap with the same identity does not already belong to another app. Do not use a resource with another owner as a self-service test target.

### 13.2. Walk through request, review, and merge

Open the request PR. Inspect schema, revision, projected Application set, and workload render results. An in-scope reviewer inspects the diff and approves per configured rules.

After merge, the ApplicationSet is expected to create `red-catalog-dev` in `argocd`. Do not manually create the child Application to simulate success.

With an identity granted observation rights:

```bash
argocd app get red-catalog-dev --refresh
argocd app wait red-catalog-dev --sync --health --timeout 180
```

A lab admin or user with Kubernetes permissions inspects the workload:

```bash
kubectl get configmap catalog-settings -n team-red-dev -o yaml
```

Check desired revision, sync status, conditions, and `data.release` value. If `wait` times out, read the actual error rather than assuming a timeout proves policies are blocking properly.

### 13.3. Test disallowed paths as well

| Lab test | Result to prove |
|---|---|
| Add `project` field to request | Schema rejects uncontracted field |
| Use nonexistent revision | Source check errors before merge |
| Change `appName` to an unallocated name | Ownership check rejects |
| Exceed allowed registration count | Post-change full-set check fails |
| Edit platform/template as Red identity | Cannot merge via ordinary team review rights |
| Missing mandatory reviewer | Merge blocked on Git provider |
| Call Sync API as observer | RBAC denies per design |
| Write Application directly via kubectl | Kubernetes authorization disallows that write path |

Some tests need new branches/requests without breaking the deployed baseline. Policy tests should stop at permission checks or merge gates once proven; no real cross-sync is needed.

Example Argo CD RBAC check under an observer identity:

```bash
argocd account can-i get applications team-red-dev/red-catalog-dev
argocd account can-i sync applications team-red-dev/red-catalog-dev
argocd account can-i update projects team-red-dev
```

Expect `get` allowed, and `sync` and `update projects` denied. Verify exact server/context, groups, and default role to explain results.

### 13.4. Change revision via the same workflow

Commit a new workload with `data.release: lab-v2`, complete checks, and propose updating the request to the new SHA. After review/merge, watch the Application update and verify the ConfigMap.

Do not edit the live ConfigMap to represent a release. With the template's `selfHeal`, live edits can also be reconciled back to the desired source.

The lab is complete when an approved request change traces cleanly to the exact Application and live ConfigMap, while out-of-scope paths are blocked by their designed layers.

## 14. Deletion, rollback, and exceptions are separately defined flows

### Deleting a registration file can have lifecycle impact

ApplicationSet can drop an Application from the generated set when a request disappears. Subsequent impact depends on controller policies, `ownerReferences`, finalizers, and actual deletion behavior.

Do not interpret `prune: false` on an Application as a guarantee that all resources remain when the Application/ApplicationSet is deleted. ApplicationSet's `create-update` policy also does not guard every deletion path arising from ownership relationships. [Controlling Resource Modification](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Controlling-Resource-Modification/).

For self-service, deletion changes must display dropped apps, resources/data to retain, consumers, owners, and how cleanup completion is verified. Retire the lab with this same plan rather than deleting randomly to infer production behavior.

### Rollback must return to an agreed desired state

In a revision-pinned request flow, one option is re-proposing a known-good revision through the matching approval path. Assess data compatibility and side effects that already occurred; returning to an old manifest does not undo migrations or external side effects.

If live emergency actions are taken, record them and bring Git sources back to the desired operational state. If Git still points to a faulty version, the next reconciliation cycle can push the application back to it.

### Exceptions have owners and termination conditions

Example exception record:

```text
Request/incident:
App, environment, and operation scope:
Why standard path did not suffice:
Decision maker and executor:
Expiration or revocation condition:
Revision/state before and after:
How to return to standard managed source:
Evidence of permission revocation and result verification:
```

Do not turn emergency credentials into the portal's default account. When exceptions repeat, revisit the self-service product to add properly scoped capabilities rather than extending broad permissions indefinitely.

## 15. Evidence and metrics for an operable workflow

Every change needs enough information to link systems together:

| Evidence | What it helps answer |
|---|---|
| PR, final commit, and check results | Which content passed validation? |
| Review/merge rules and decision makers | Who approved within which scope? |
| Template/policy version | Under which contract was the Application generated? |
| Application namespace/name/project | Which Argo CD object processed the change? |
| Workload revision and operation result | Which source was reconciled, and how did it go? |
| Namespace/resource identity and live state | Where does the application actually run? |
| Incidents/exceptions if any | What went outside the normal path? |

The Git author is not automatically who clicked Sync. With automated sync, API actions can be performed by the controller; Kubernetes audit logs often see the Argo CD component's identity. Link evidence rather than assuming one identity represents every step.

Do not store bearer tokens or Secrets in evidence artifacts. Store only identifiers and details necessary under the evidence system's access controls.

### Monitoring self-service quality

Track time from request to merge, merge to reconciliation result, rejection rates by error category, requests requiring escalation, and open exceptions.

Distinguish time waiting for reviewers, waiting for windows, source errors, and workload errors. If every delay is blamed on Argo CD, teams will struggle to fix the real bottleneck.

## 16. Expected outcomes

A solid self-service workflow lets teams know what they may request, which inputs are valid, who approves, and where results appear. Platform retains ownership of boundaries and templates; teams carry out daily work within granted scopes.

In actual implementation, prove both allow and deny paths, keep approvals bound to final content, and trace Git through to Applications and cluster state. That is the foundation for scaling self-service while keeping decision authority clear.