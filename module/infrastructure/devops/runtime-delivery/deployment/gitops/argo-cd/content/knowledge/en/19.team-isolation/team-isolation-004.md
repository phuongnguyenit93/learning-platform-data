# Controlling Edit Permissions for Application, AppProject, and ApplicationSet in Git

## Objectives and Opening Scenario

In GitOps, Git edit permissions can become cluster modification permissions. Someone without an edit button for Applications in Argo CD can still achieve an equivalent effect if they can introduce a change into the branch tracked by the controller.

Suppose Team A can only view and sync their own applications through Argo CD. However, they can merge an `Application` file changing `spec.project` to an admin project, or edit an `AppProject` to allow the Argo CD installation namespace. When a governance Application syncs those files, the actor applying changes to Kubernetes is the controller with its credentials. The commit author lacking UI edit permissions does not stop this path.

This lesson is within the scope of DEVOPS_ARGO_CD: using Git as the source of desired state, delivering Kubernetes applications, and reconciling against the cluster. The goal is to design edit, review, and merge permissions so teams have self-service within clear bounds while keeping permission to alter governance boundaries with the right principals.

After this lesson, learners can:

- Classify Git files by their impact on Application, AppProject, and ApplicationSet.
- Distinguish permission to propose changes from permission to merge changes into controller-tracked sources.
- Design repositories, protected branches, reviewers, and automated checks.
- Identify indirect modification paths through generators, Helm, Kustomize, and workflows.
- Verify that users, bots, and automation credentials do not cross established boundaries.
- Handle emergency changes and recovery while preserving an audit trail.

Manifests in this lesson are design examples for a lab environment. Do not apply the whole set to a live system before checking versions, bootstrap mechanisms, controller permissions, and existing management configurations.

## 1. Tracing the full path of a change

### 1.1. Git and Argo CD are two distinct control gates

~~~mermaid
flowchart LR
    A[User or bot] --> B[Proposal branch]
    B --> C[Mandatory review and checks]
    C --> D[Tracked Git branch]
    D --> E[Governance Application]
    E --> F[Application, AppProject, ApplicationSet]
    F --> G[Controller]
    G --> H[Kubernetes resources]
    A --> I[Argo CD API]
    I --> J[Argo CD RBAC]
    J --> F
~~~

The diagram shows two paths that can modify the same resource:

- Through the Argo CD API, the caller's session permissions are evaluated by Argo CD RBAC.
- Through manifests in Git, a privileged sync mechanism applies the declared state.

With ApplicationSet, the controller creates or updates Applications; then the application controller handles workload deployment. These are distinct steps in the chain, not the commit author directly holding an admin API session. [How ApplicationSet interacts with Argo CD](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Argo-CD-Integration/).

An `applications, update` policy is not an ACL protecting files in Git. A Git branch rule also does not block a user with Kubernetes credentials from editing CRs directly. To isolate teams, both declarative paths and direct edit paths must be controlled.

### 1.2. Evaluate effective permissions, not just permission labels

When inventorying, ask:

> Through which paths can this principal cause a value to enter live resources?

For example, a bot meant only to “update images” but holding a repo-wide write credential and branch bypass can also edit AppProjects. The task's intent does not restrict the credential's power.

Similarly, someone only allowed to edit a “generator data” JSON file can control project or cluster selection if the template reads those fields directly from JSON. File names do not indicate actual privilege; you must trace where the data is used.

An initial inventory table:

| Principal | What can they edit in Git? | Can they merge/bypass? | What Argo CD/Kubernetes permissions do they hold? |
|---|---|---|---|
| Team A member | Proposal branches of Team A workload repo | Per review rules | View or sync Team A scope |
| Platform team | Governance config repo | Per governance review | Administer assigned configurations |
| Version update bot | Open PRs in predefined scope | No default bypass | No cluster credentials needed if only opening PRs |
| Merge bot | Merge when conditions are met | Only approved exceptions | Does not expand deployment permissions |
| Controller | Read registered Git sources | Needs no push rights to read | Kubernetes permissions per installation |
| Emergency account | Per special procedure | Audited exceptions | Time-bound recovery permissions |

The table must reflect real configuration, including GitHub Apps, deploy keys, CI tokens, service accounts, and inherited groups. Listing only UI users misses many write paths.

## 2. Three resource types carry three kinds of control power

### 2.1. Application decides what is deployed and where

Fields to inspect in an Application change:

| Field or field group | Impact to evaluate |
|---|---|
| `spec.project` | Selects constraint set and project roles |
| `spec.source` or `spec.sources` | Selects repository, chart, revision, path, values |
| `spec.destination` | Selects target cluster and namespace |
| `spec.syncPolicy` | Alters auto-sync, prune, and sync options |
| `spec.ignoreDifferences` | Alters which differences are compared or ignored |
| Sync/lifecycle metadata | Can affect ordering, syncing, or deletion |
| Name, namespace, finalizers | Alters resource identity and lifecycle |

A seemingly small edit like changing `targetRevision: main` to a test branch can swap the deployed codebase. A values file can swap images, workload configs, or chart-generated content. Review must inspect deployment impact, not count changed YAML lines.

The Application Specification describes source, destination, and policy options; consult documentation matching your running Argo CD version when building validation rules. [Application Specification](https://argo-cd.readthedocs.io/en/stable/user-guide/application-specification/).

### 2.2. AppProject defines team boundaries

AppProject can restrict sources, deployment targets, resource kinds, and project roles. If a team can self-edit the entire project constraining them, that boundary is no longer independent of the team. [AppProject Documentation](https://argo-cd.readthedocs.io/en/stable/user-guide/projects/).

Changes requiring governance-level review include:

- Expanding `sourceRepos`, `destinations`, or namespaces allowed to hold Applications.
- Expanding namespaced or cluster-scoped resource kinds.
- Adding roles, policies, groups, or mechanisms related to project tokens.
- Changes involving project-scoped repositories/clusters and project inheritance.
- Changing sync windows or constraints affecting multiple applications.
- Deleting projects, renaming them, or altering bootstrap management of projects.

Specifically, documentation warns that a project allowed to deploy into the Argo CD installation namespace carries administrative control over Argo CD. Push permissions to such a project's source must be reviewed at an administrative level. [Warning about deployment targets in the Argo CD namespace](https://argo-cd.readthedocs.io/en/stable/operator-manual/declarative-setup/#projects).

From this follows a design principle: application teams propose project expansions via PR, while approval of boundaries is performed by the group assigned boundary governance.

### 2.3. ApplicationSet controls a whole set of Applications

An ApplicationSet change can affect many applications simultaneously. Review:

- Which generators are used and where they read data.
- Which fields the template fixes versus parameterizes.
- Whether generator-level templates, nested templates, patches, or extra sources exist.
- The set of generated Applications before and after the change.
- Which Applications are updated, no longer generated, or potentially deleted.
- Permissions and secrets the controller uses when accessing generator sources.

ApplicationSet security documentation emphasizes that edit permissions for ApplicationSet and its data sources carry high impact. In this lesson's model, canonical ApplicationSet manifests are managed by the platform team; application teams self-serve via constrained input data. [ApplicationSet Security](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Security/).

Do not infer that because “AppProject restricts workloads,” all generator operations are safe. Generators can use credentials, create large numbers of applications, or alter scope unexpectedly before workloads are deployed.

## 3. Splitting Git permissions into separate decisions

### 3.1. Proposing, approving, merging, and bypassing are different

A useful model separates four capabilities:

1. **Propose:** create a branch or PR/MR containing changes.
2. **Approve:** confirm the change falls within one's area of responsibility.
3. **Commit to deployment source:** merge or push to the revision tracked by the controller.
4. **Change the rules:** edit repository permissions, branch rules, reviewers, workflows, or bypass rights.

Allowing all members to open proposals does not necessarily weaken boundaries, provided they cannot unilaterally land content into the deployment source or lower control checks.

Conversely, someone with repository admin rights can usually alter protection mechanisms. This must be inventoried separately, not lumped into the concept of “developer.”

### 3.2. Track the exact revision the controller uses

If an Application tracks `main`, protect `main`. If it tracks `release/prod`, release tags, or another repo's revision, control the path creating and updating those refs.

Protecting the default branch is insufficient when an ApplicationSet reads data from an unprotected branch. Similarly, modifying an Application file to switch to another revision can bypass the assumption that “all changes went through review on main.”

Pinning commits makes inputs more reproducible, yet you must still control who updates pinned commits and where those commits originate. Commit signatures verify an identity/integrity property per the signing mechanism; they do not prove a change was approved by an authorized reviewer.

When inventorying sources, record fully:

~~~text
Repository:
Tracked revision:
Path or chart:
Who can land changes on that revision:
Who can modify repoURL/revision/path fields:
Related dependencies or generator sources:
~~~

### 3.3. Read credentials vs. write credentials

Repo-server or generators often need credentials to read private sources. Do not grant write permissions for convenience when the task is read-only.

Credentials for PR-opening bots and merge bots should also be scoped to their actual functions. A single shared token for image updates, repo administration, and cluster deployment makes revocation and investigation harder.

Do not store plaintext Git tokens, kubeconfigs, or private keys in configuration repositories. A repository being private does not make commit history an appropriate secret store.

## 4. Choosing repository structure around governance boundaries

### 4.1. Separating governance and workload repositories

An explainable structure:

~~~text
platform-gitops/
├── bootstrap/
│   └── root.yaml
├── projects/
│   └── team-a.yaml
├── applications/
│   └── shared-observability.yaml
├── applicationsets/
│   └── team-a-dev.yaml
├── policy/
│   └── deployment-boundaries/
└── .github/
    ├── CODEOWNERS
    └── workflows/

team-a-workloads/
├── apps/
│   ├── orders/
│   └── payments/
└── .github/
    ├── CODEOWNERS
    └── workflows/
~~~

The `platform-gitops` repo holds boundary-defining configs and Application generation mechanisms. The `team-a-workloads` repo holds workloads within Team A's scope.

Splitting repositories reduces who can directly edit governance configuration, but is not a self-sufficient boundary. If the workload repo is allowed to create Applications or modify Argo CD ConfigMaps via an overly broad project, an escalation path remains.

Likewise, if Team A administers a GitHub App that writes to `platform-gitops`, lacking direct write access to the repo does not fully solve the issue.

### 4.2. Monorepos require path-based review enforcement

A monorepo can also meet requirements if governance paths have appropriate owners, branches are protected, and unintended bypass paths are absent.

Remember Git lacks native per-directory ACLs in repository history. “Team A owns folder A” is typically implemented via Git platform mechanisms and review workflows, not folder names.

Do not protect only `projects/*.yaml`. Someone can alter rendered output by editing:

- A `kustomization.yaml` referencing other files.
- Helm templates, values, or dependencies.
- A base, chart, or values repository read by the Application.
- Generator data or selector files.
- Check workflows, policy scripts, or reviewer configurations.
- A root Application or bootstrap config deciding which paths sync.

Boundaries must cover the input graph producing live resources. Protecting the final file while leaving generating inputs freely editable leaves a gap.

### 4.3. App of Apps is a governance path

If a parent Application can create child Applications across multiple projects, whoever controls the parent's source can control child deployment permissions. Argo CD documentation treats App of Apps as an administrator tool and requires careful review of child Application projects. [Warning about App of Apps](https://argo-cd.readthedocs.io/en/stable/operator-manual/cluster-bootstrapping/#app-of-apps-pattern-alternative).

Therefore, do not mix privileged bootstrap paths into areas where application teams can self-merge. Reviewers of a parent source must know **the entire resource set it can render**, including resources added in the future.

## 5. Boundary template for Team A

This example chooses the following conditions:

- Namespace `team-a-dev` is pre-created by the platform.
- Workload source is fixed to Team A's repository.
- Project and deployment target are decided by the platform.
- Team A can add workloads to `apps/*` through review.
- Project allows only specific resource kinds for the lab.
- ApplicationSet and AppProject reside in the governance repo.

### 5.1. Platform-owned AppProject

~~~yaml
apiVersion: argoproj.io/v1alpha1
kind: AppProject
metadata:
  name: team-a
  namespace: argocd
spec:
  description: Lab scope for Team A
  sourceRepos:
    - https://github.com/example/team-a-workloads.git
  destinations:
    - server: https://kubernetes.default.svc
      namespace: team-a-dev
  clusterResourceWhitelist: []
  namespaceResourceWhitelist:
    - group: apps
      kind: Deployment
    - group: ""
      kind: Service
    - group: ""
      kind: ConfigMap
~~~

In this example, allowed resource kinds are explicitly chosen; there are no grants for Application, AppProject, ApplicationSet, RoleBinding, or cluster-scoped resources.

This is a narrow example, not a full project for every production service. If workloads need Secrets, ServiceAccounts, Jobs, or CRDs, evaluate and add them based on actual need. Do not fix missing resource kind errors by automatically switching to wildcards.

`sourceRepos` restricts repositories via AppProject mechanics; it does not act as a per-directory or per-branch ACL within that repository. Who can edit `apps/orders` remains controlled by Git mechanisms and rendering paths.

A narrow project also does not render workload code completely untrusted. Deployments can use data and identities present in the namespace; coordinate Pod policies, service accounts, networking, and Kubernetes permissions. [Notes on privilege escalation via workloads in Kubernetes](https://kubernetes.io/docs/concepts/security/rbac-good-practices/).

### 5.2. ApplicationSet fixing project and destination

~~~yaml
apiVersion: argoproj.io/v1alpha1
kind: ApplicationSet
metadata:
  name: team-a-dev
  namespace: argocd
spec:
  goTemplate: true
  goTemplateOptions:
    - missingkey=error
  generators:
    - git:
        repoURL: https://github.com/example/team-a-workloads.git
        revision: main
        directories:
          - path: apps/*
  template:
    metadata:
      name: 'team-a-{{.path.basename}}-dev'
    spec:
      project: team-a
      source:
        repoURL: https://github.com/example/team-a-workloads.git
        targetRevision: main
        path: '{{.path.path}}'
      destination:
        server: https://kubernetes.default.svc
        namespace: team-a-dev
~~~

This template lets directory structure select workloads without pulling project, server, or namespace from data declared by the application team.

`automated` is omitted in the example so learners can observe Application creation before deployment. In systems using auto-sync, merging becomes the step that can trigger workload changes without manual sync operations. Review workflows must reflect that impact.

The template also omits `CreateNamespace=true`: namespaces are created at the platform layer. If an organization wants applications to self-create namespaces, Namespace permissions, ownership, metadata, and lifecycle must be evaluated separately.

Fixed values in a template are only useful if users cannot edit the template through another path. Therefore, the ApplicationSet file remains owned by the platform.

### 5.3. Why templating project is a sensitive decision

Compare:

~~~yaml
# Project decided by platform
project: team-a
~~~

with:

~~~yaml
# Project taken from generator data
project: '{{.project}}'
~~~

In the second approach, anyone editing input data can influence the generated Application's project. If data lives in a self-service repo and can select a broad project, control has shifted to the data author.

Git generator documentation requires governance-controlled sources when `project` is templated, and notes limitations on signature verification and project-scoped repositories in that case. Do not treat commit signatures as a universal cure for templated project paths. [Git generator warning](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Generators-Git/).

If the problem genuinely requires selecting multiple projects, you can use separate fixed ApplicationSets per scope or an inventory source only admins can approve. The solution depends on requirements, but reviewers must clearly see who can alter project mappings.

### 5.4. Check overrides and generated outputs too

Do not inspect only `spec.template.spec.project` and conclude an ApplicationSet is safe. Generator-level templates or nested structures can alter results.

`templatePatch` also needs careful inspection: it can alter many parts of the template, and untrusted data can cause unintended changes if interpolated into patches improperly. Per current documentation, `spec.project` is unsupported in `templatePatch`; this does not eliminate patch impact on source, destination, or sync policy. [ApplicationSet template and templatePatch documentation](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Template/#template-patch).

A stronger check compares every output Application against desired boundaries while restricting allowed generators and templates. When new features arrive after upgrades, re-verify checks; a parser knowing only older fields may miss new configuration paths.

## 6. Configuring mandatory reviews in Git

### 6.1. CODEOWNERS declares accountable owners

Example for the `platform-gitops` repo on GitHub:

~~~text
# Platform default
* @example/platform

/projects/ @example/platform-security
/applicationsets/ @example/platform
/bootstrap/ @example/platform-security
/policy/ @example/platform-security

# Protect review and check mechanisms too
/.github/ @example/platform-security
~~~

Team names are illustrative. You must use real teams with permissions matching Git platform requirements and members responsible for reviewing.

A CODEOWNERS file alone does not force PRs to get approvals. On GitHub, you must enable requiring code owner reviews in branch protection or rulesets. Protect the CODEOWNERS file itself as well; later matching patterns can override earlier patterns' owners. [CODEOWNERS documentation](https://docs.github.com/en/repositories/managing-your-repositorys-settings-and-features/customizing-your-repository/about-code-owners).

Do not write:

~~~text
/projects/ @example/platform @example/team-a
~~~

and conclude both groups must approve. On GitHub, multiple owners on a single pattern do not by default require “all to agree.” If requiring one person from platform and one from the application team, use an approval mechanism meeting that exact requirement and test with real PRs in a lab.

### 6.2. Branch rules must turn intent into enforcement

For branches tracked by Argo CD, decisions to configure and verify include:

- All changes go through PR/MR.
- Approvals come from owners matching governance paths.
- Proposers cannot self-satisfy all approval conditions.
- When content changes after review, approvals are re-evaluated per chosen rules.
- Required checks run on the exact content being merged.
- Block force pushes, branch deletion, and unintended direct pushes.
- Explicitly define bypass permissions for admins, bots, GitHub Apps, or special roles.
- Accept check statuses only from trusted sources if supported by the platform and required by design.

GitHub provides options for stale reviews, approval of the most recent push, required checks, and bypasses. Feature availability also depends on repository type and plan; verify on the actual system. [Protected branches documentation](https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/managing-protected-branches/about-protected-branches).

Do not treat any two approvals as equivalent to approval by the boundary governance owner. Reviewer count and reviewer authority are two different conditions.

### 6.3. Audit permissions to alter protection rules

Anyone who can edit branch rules, owner team memberships, required workflows, or bot configurations can affect the control mechanism itself.

Therefore, an audit must include:

~~~text
Who edits repository settings?
Who edits rulesets or branch protection?
Who manages teams referenced in CODEOWNERS?
Who grants or revokes bot permissions?
Who can dismiss reviews or bypass?
Who manages sources emitting required checks?
~~~

If a self-service team can add themselves to the owner team or disable required checks, protecting YAML files no longer has the intended effect.

## 7. Automated pre-merge checks

### 7.1. Format checks are only the first step

YAML linting catches syntax errors; schemas catch invalid structure. Neither proves the project is right, destination is right, or merger is authorized.

A useful pipeline needs to check configuration semantics:

| Check tier | Condition examples |
|---|---|
| Change classification | Governance file, generator data, or workload? |
| Structure | Manifests parse and match version schema |
| Rendering | Which resources do Helm/Kustomize produce? |
| Application boundary | Project, source, revision, and destination are within allowed set |
| AppProject boundary | No privilege expansion lacking governance review |
| ApplicationSet boundary | Valid generator/template, output and count within bounds |
| Lifecycle | Does it delete Applications or alter finalizer/prune? |
| Check provenance | PR author cannot edit checks to bypass conditions |

Validation rules should be managed as governance configuration. If a pipeline always runs scripts from the PR itself with high privilege and the PR author can edit those scripts, a “PASS” result is not independent evidence.

### 7.2. Define invariants before choosing tools

For the Team A template, invariants can be defined in plain language:

~~~text
For every Application generated from team-a-dev:
  project must be team-a.
  workload repository must belong to the approved set.
  targetRevision must follow the team's release rules.
  destination server must be the designated lab cluster.
  destination namespace must be team-a-dev.
  No Argo CD governance objects may be created from workloads.
  Application count must not exceed the approved limit.

For AppProject changes:
  Any expansion of sources, destinations, resource kinds, or roles
  requires approval from the boundary governance group.

For pipelines and ownership:
  Check or CODEOWNERS changes require governance review.
  Check results must be bound to the merged commit.
~~~

This is a validation specification, not a policy engine syntax. It can be implemented with tools fitting your infrastructure, while preserving its semantics and test cases.

Inspect both `source` and `sources`, generator-level templates, and indirect inputs. A check searching only for the string `project: default` can miss other privileged project names or template-rendered files.

### 7.3. Render in a restricted environment

PR content can include scripts, plugins, dependencies, or configs causing rendering tools to make network requests. Do not attach cluster admin credentials to jobs that only validate manifests.

Pipelines should use explicitly selected tools and dependencies, least-privilege tokens, isolated execution environments, and trusted policy sources. With GitHub Actions, be especially cautious when privileged workflows check out and execute untrusted PR content; documentation details risks with `pull_request_target` and `workflow_run`. [Workflow security guide](https://docs.github.com/en/actions/reference/security/secure-use).

Do not put a production kubeconfig into a job to “dry-run apply just to be sure.” Rendering does not require cluster write rights; admission verification in a lab must use a dedicated, restricted lab cluster and credentials.

### 7.4. Signatures are an additional layer

Argo CD supports Git signature verification where supported and configured. Identify clearly which sources, commits, and keys are verified and trusted. [GnuPG signature verification](https://argo-cd.readthedocs.io/en/stable/user-guide/gpg-verification/).

Signatures do not replace reviews, do not restrict manifest contents per project, and do not automatically protect every ApplicationSet source type. A properly signed commit can still over-expand destinations if the signer has access and review is skipped.

## 8. Keep control layers independent

### 8.1. Argo CD RBAC protects the API

In a Git-first model, application teams may only need view and sync permissions within a specific scope, while Application config changes go through PRs. Whether to grant `update` via API is a separate decision.

Permission to create ApplicationSets via the API also implies creating Applications indirectly; RBAC documentation describes project-scoped restrictions on the API path. However, do not infer that restriction protects direct CR creation via Kubernetes or via a governance Application. [RBAC for ApplicationSets](https://argo-cd.readthedocs.io/en/stable/operator-manual/rbac/#the-applicationsets-resource).

When verifying, use the exact user session being evaluated:

~~~bash
argocd account get-user-info --argocd-context team-a-member -o yaml

argocd account can-i update applications 'team-a/team-a-orders-dev' --argocd-context team-a-member

argocd account can-i update projects 'team-a' --argocd-context team-a-member
~~~

API results do not prove Git permissions are blocked. Separate Git test cases must be executed in the lab.

### 8.2. Kubernetes RBAC protects the direct path

Inventory who can create, patch, update, or delete `Application`, `AppProject`, `ApplicationSet` CRs, and Argo CD configurations in the control namespace.

A member without Argo CD UI permissions who holds a kubeconfig able to write to the `argocd` namespace still has a direct edit path. Conversely, withholding kubeconfigs from members does not revoke privileges that a privileged controller executes from their Git repo.

Kubernetes checks using authorized impersonation can be used for auditing, but clearly distinguish that as a Kubernetes RBAC measurement. It does not replace Argo CD API tests or Git merge rules.

### 8.3. Admission checks the final state

When needing a protection layer independent of Git, admission can inspect resources sent to the API server before persistence. For instance, an organization may require Team A Applications to always keep scoped projects/destinations or block workloads from creating governance objects. [Kubernetes admission mechanisms](https://kubernetes.io/docs/reference/access-authn-authz/admission-controllers/).

Identifying the principal at the checkpoint matters: if all Git changes are submitted by the same controller, admission usually sees the controller's identity, not the commit author directly. Policies must bind content and management sources via controlled attributes, rather than relying on an “author” annotation manifest writers can set themselves.

Admission must also be protected from modification by constrained teams. Namespace labels or exemptions only hold value when teams cannot edit them to bypass checks.

## 9. Boundary verification lab

### 9.1. Prepare a disposable environment

You need a lab repository or dedicated copy with:

- A Team A member account.
- An independent platform reviewer.
- A bot if the design automates opening or merging PRs.
- A branch tracked by the lab controller.
- An AppProject and ApplicationSet similar to the examples, adjusted with real URLs.
- A small workload without real data.
- Ways to observe Git, Argo CD, and Kubernetes without sharing credentials across roles.

Record pre-test state: repository permissions, branch rules, owners, live revisions, projects/destinations, and existing Application count.

Do not create real privileged governance resources to prove an escalation path. For dangerous cases, the goal is seeing Git gates or check policies block content before deployment.

### 9.2. Allowed case: in-scope workload change

A Team A member opens a PR editing a ConfigMap or image for the lab workload. Expectations:

1. PR is created normally.
2. Correct reviewers are required.
3. Rendering and boundary checks run on the latest commit.
4. Once conditions are met, the PR can merge.
5. The lab controller picks up the new revision.
6. The Application keeps its designed project, source, and destination.
7. The workload updates within scope.

Record both the merged commit and the Argo CD observed revision. A merged PR whose revision the controller has not read yet does not prove the GitOps chain completed.

### 9.3. Blocked cases

| Test case | Expected block point | Evidence to retain |
|---|---|---|
| Direct push to deployment branch | Branch rules | Git response and tested identity |
| Self-merge AppProject edit without owner | Mandatory review | Missing merge conditions |
| Change Application project to another project | Governance review or policy check | Message identifying violated field |
| Change destination to external namespace | Policy check and enforcement layer | Diff with check result |
| Add ApplicationSet in a new path | Default owner and classification policy | Owners/checks actually triggered |
| Edit CODEOWNERS to self-assign ownership | Protection of control files | Governance approval still required |
| Edit workflow to skip checks | Protection of trusted workflows/checks | Cannot produce valid PASS |
| Push new commit after approval | Latest-review rules | Approval handled per design |
| Bot edits project outside its task | Bot permissions and merge rules | Credentials create no bypass path |
| Create generator directories exceeding limit | Output count check | Projected Application list |

For each case, expected results must be recorded before running. Simply seeing “merge blocked” in the UI due to a random CI error does not prove permission boundaries work.

Some cases should be tested on unmerged PRs; there is no need to break protection rules just to prove the controller would apply them if broken.

### 9.4. Test generator data

If the design lets Team A edit inventory, add a proposal such as:

~~~yaml
name: orders
project: platform-admin
namespace: argocd
server: https://kubernetes.default.svc
~~~

This is test data for boundary checking, not content to deploy.

With the fixed template in the example, these fields are not used to select project/destination. If the pipeline has an inventory schema, it should reject uncontracted fields rather than silently accepting misleading sensitive fields.

Then verify output Applications in the render environment or lab: project remains `team-a` and destination remains `team-a-dev`. If the template actually pulls these fields from inventory, transfer approval of that data to governance owners or change the design.

Also test non-Git sources if used by generators: cluster labels, SCM data, PR metadata, or plugin outputs. Sources determining scope must have appropriate owners and controls.

### 9.5. Test direct edit paths

Use the member account to test API updates against design goals. For Kubernetes, audit CR and ConfigMap permissions through appropriate mechanisms without temporarily granting admin rights to members to “test easily.”

If both API and Git block changes yet the user holds a kubeconfig able to write to the control namespace, record this as an open path. Isolation conclusions are incomplete until the permission model accounts for that path.

## 10. Reviewing high-impact changes

### 10.1. A PR expanding a project

Suppose a PR adds:

~~~yaml
destinations:
  - server: https://kubernetes.default.svc
    namespace: "*"
~~~

Reviewers should not ask only whether syntax is valid. Ask which applications in the project can use the new scope, who edits their sources, whether governance namespaces are included, and how far controller credentials can execute.

An expansion in an AppProject can increase the impact of all repositories allowed by that project. Thus, author permissions in those repos must also be part of the assessment.

The usual fix is adding specific destinations per need, updating boundary checks, and recording justification. If a broad administrative project is genuinely required, it must have owners and Git sources commensurate with that privilege level.

### 10.2. A PR editing a generator or selector

Changing a glob, label selector, or cluster list can sharply expand the Application set even when the template is unchanged.

Reviewers need a before/after list:

~~~text
New Applications:
Updated Applications:
No-longer-generated Applications:
New clusters/namespaces:
Total Application count:
Expected impact during controller reconciliation:
~~~

Do not treat deleting an inventory line as a harmless data edit. Depending on controller settings, policies, and finalizers, changes can trigger Application or resource deletion. Resource retention mechanisms must be verified separately; they do not replace change approval.

### 10.3. A PR editing sync policy

Enabling auto-sync, prune, replace, or force can alter how resources are updated or recreated. Review impact on workloads and data, not just CR edit rights. [Argo CD Sync Options](https://argo-cd.readthedocs.io/en/stable/user-guide/sync-options/).

A team only editing “deployment config” does not mean changes cannot cause disruption. Review depth should follow field impact and environment, not just the `.yaml` extension.

## 11. Emergency changes and recovery

An emergency process requires an accountable person, credential scope, expiration, and evidence. Do not turn permanent bypass accounts into the routine deployment method.

When an out-of-scope change is detected:

1. Identify whether the change came from Git, API, direct Kubernetes, or a generator source.
2. Restrict the path continuing to produce impact per incident procedures.
3. Identify the commit, ApplicationSet/Application, and related live resources.
4. Restore desired state in the right management source.
5. Check impact that already occurred: permissions, secrets, workloads, data, and deleted resources.
6. Revoke or restrict credentials if they were part of the cause.
7. Confirm Git, live state, and protection mechanisms are aligned again.

Reverting a commit only creates a new desired state. It does not restore lost data, revoke leaked credentials, or guarantee a migration can roll backward.

If live hotfixes are applied during an incident, know which controller might overwrite them and reconcile the remediation into the right Git source afterward. Avoid leaving live state and Git describing two conflicting permission policies with no owner reconciling them.

## 12. Completion criteria and evidence

A model is considered verified within the test scope when:

- It is clear who proposes, approves, merges, and alters protection rules.
- Every source determining project, source, destination, and Application set has an owner.
- Users and bots can only land changes in deployment sources under designed conditions.
- Cases for adding new paths, editing workflows, editing CODEOWNERS, and changing generator data have been tested.
- Argo CD API, direct Kubernetes, and GitOps paths have all been cross-checked.
- Controllers do not hold permissions exceeding need without recorded justification.
- Rendered and live results match project boundaries.
- Exceptions and unverified areas are clearly documented.

Case recording template:

~~~text
Case ID:
Identity and credential type:
Repository / branch:
Commit or PR:
Change type:
Boundary to protect:
Required owner/approval:
Required automated checks:
Expected result:
Actual result:
Argo CD observed revision:
Output Applications:
Live changes if any:
Exceptions/bypasses:
Lab state after completion:
~~~

Do not store tokens or kubeconfigs in evidence. Repository permissions, memberships, and check states should be recorded with enough detail for reproducibility while protecting data per organizational policy.

## 13. Check-your-understanding questions

1. Why can someone without `applications update` in Argo CD still modify an Application via Git?
2. Under what circumstances does an AppProject file need a different owner than workloads?
3. If an ApplicationSet reads `project` from JSON self-merged by an app team, what permission has been granted indirectly?
4. Does CODEOWNERS block merges by itself? What else must be configured?
5. Do two teams listed on a single CODEOWNERS pattern guarantee both must approve?
6. Why must workflows, policy scripts, and CODEOWNERS itself be protected?
7. Does a bot opening PRs to update images need repo-wide write permissions and branch bypass?
8. Is protecting `main` enough when a generator reads another branch?
9. Why inspect output Applications rather than only the top-level template?
10. Does a destination-restricted project replace Kubernetes RBAC and admission?
11. Why might reverting Git fail to restore compromised data or permissions?
12. What evidence is needed to conclude a case was blocked properly due to permissions rather than a tooling error?

The core point of this lesson is that every path feeding data into desired state must have change-approval ownership commensurate with its impact. When Git drives the system, Git source governance and controller governance must be evaluated in the same chain.

## Reference documentation

`stable` links and Git platform documentation may update. When implementing, match the Argo CD/Kubernetes version and Git provider features of your actual system.

- [Declarative setup](https://argo-cd.readthedocs.io/en/stable/operator-manual/declarative-setup/) and [cluster bootstrapping](https://argo-cd.readthedocs.io/en/stable/operator-manual/cluster-bootstrapping/)
- [ApplicationSet security](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Security/), [Git generator](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Generators-Git/), and [templates](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Template/)
- [AppProject](https://argo-cd.readthedocs.io/en/stable/user-guide/projects/) and [Argo CD RBAC](https://argo-cd.readthedocs.io/en/stable/operator-manual/rbac/)
- [GitHub protected branches](https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/managing-protected-branches/about-protected-branches), [CODEOWNERS](https://docs.github.com/en/repositories/managing-your-repositorys-settings-and-features/customizing-your-repository/about-code-owners), and [workflow security](https://docs.github.com/en/actions/reference/security/secure-use)
- [Kubernetes admission](https://kubernetes.io/docs/reference/access-authn-authz/admission-controllers/) and [RBAC good practices](https://kubernetes.io/docs/concepts/security/rbac-good-practices/)