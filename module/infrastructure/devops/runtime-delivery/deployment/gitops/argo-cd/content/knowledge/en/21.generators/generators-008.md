# Creating Preview Environments with the Pull Request Generator

## Objective and Opening Scenario

When a pull request changes UI or deployment configuration, reviewers often need to inspect the running application before merging. Sharing a single test environment across all branches easily causes overwrites: someone testing one PR might end up looking at another PR's version.

The Pull Request generator enables ApplicationSet to detect eligible PRs and generate one Application per PR. Each Application can point to the PR's commit and deploy into its own namespace. When a PR no longer meets the criteria, the generated Application set changes according to management policy.

This lesson falls within the scope of DEVOPS_ARGO_CD: using Git as the source of desired state, Argo CD distributing Kubernetes applications and reconciling against clusters. The goal is creating clearly identified previews, verifying the exact commit, and cleaning up resources when the PR lifecycle ends.

After this lesson, learners can:

- Explain the roles of the PR generator, CI, and the application controller.
- Select PRs using labels and filters with exact semantics.
- Name Applications/namespaces stably by PR number.
- Use `head_sha` to pin the deployed source commit.
- Separate SCM API credentials, Git credentials, and cluster credentials.
- Practice creating, updating, inspecting, and cleaning up a lab preview.
- Identify risks from forks, untrusted code, real data, and cleanup.
- Diagnose failures at the right layer instead of blaming the generator for every unready environment.

Manifests, URLs, and expected results in this lesson are for lab environments. This lesson does not claim PRs were created or commands were run on a specific system.

## 1. What does the PR generator do in a preview pipeline?

### 1.1. Discover PRs and generate parameters

The PR generator calls the SCM provider's API to fetch PRs/MRs matching its configuration. Parameters such as PR number, branch, and head SHA are fed into the ApplicationSet template.

~~~mermaid
flowchart TB
    A[Pull request and SCM metadata] --> B[PR generator]
    B --> C[Parameters number, branch, head_sha]
    C --> D[ApplicationSet template]
    D --> E[PR Application]
    E --> F[Argo CD reads source]
    F --> G[Sync into preview area]
    H[CI build and checks] --> I[Artifact or image]
    I --> G
~~~

The generator discovers PRs. It does not build images, run unit tests, create databases, or prove the application is ready. [Pull Request generator](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Generators-Pull-Request/).

### 1.2. Separate three outcomes

| Outcome | Evidence to inspect |
|---|---|
| PR selected | PR/metadata list and generator output |
| Application generated right | Child name, project, source SHA, and destination |
| Preview working | Sync, health, workloads, app content, and access path |

Having an Application does not equate to having a working preview. Having a Ready Deployment also does not guarantee the app runs the right commit's artifact if image selection is independent of source manifests.

### 1.3. A preview is not an automatically scaled-down production deployment

Preview environments need their own scope for data, identities, and resources. Do not copy full production secrets or share a writable database just to make previews feel more realistic.

A dedicated namespace isolates resource names, yet does not by itself create a sufficient boundary for all untrusted code. Credentials, admission, Pod policies, networking, and external services still must be designed.

## 2. Lifecycle contract of a preview

A basic model:

~~~text
PR opens and meets criteria
  → Parameter set exists
  → Desired Application exists
  → Syncs per policy
  → Preview ready if deployment steps succeed

PR receives a new commit
  → head_sha changes
  → Application keeps identity, revision updates
  → Preview moves to new commit per sync policy

PR closes or stops meeting criteria
  → Application no longer in generated set
  → Child handled per delete policy
  → Workloads handled per finalizers/lifecycle
  → Namespace and external services cleaned up by separate owner
~~~

This is the contract to verify. Removing a label can affect lifecycle just like leaving the set; it is not a harmless pause button across all configurations.

Decide up front:

- Will previews auto-sync?
- Who authorizes a PR to join preview?
- Must new commits re-evaluate participation approval?
- Should children be deleted when PRs close?
- Who cleans up workloads, namespaces, PVCs, and external resources?
- What is the maximum lifetime of a preview if SCM or cleanup fails?

## 3. Selecting PRs by labels and filters

### 3.1. GitHub example

This lesson uses GitHub for illustration. Other providers have distinct fields, states, and credentials; do not copy a GitHub block to GitLab and merely rename the section.

Example:

~~~yaml
pullRequest:
  github:
    owner: example
    repo: preview-lab
    labels:
      - preview
  requeueAfterSeconds: 180
~~~

For GitHub, the `labels` list selects PRs carrying all required labels per documented behavior. Versions supporting `excludedLabels` or similar options must be verified against your CRD and controller before use.

Without labels/filters, the evaluated PR set may be broader than intended. Explicitly identify trusted PR sources instead of deploying every public PR.

### 3.2. Conditions within one filter vs. across multiple filters

Example requiring source branch starting with `preview/` and target branch `main`:

~~~yaml
filters:
  - branchMatch: '^preview/.*$'
    targetBranchMatch: '^main$'
~~~

Both conditions inside the same filter must match. Splitting them into two filter items can turn them into an OR choice across filters per documented behavior:

~~~yaml
# Not equivalent to the example above
filters:
  - branchMatch: '^preview/.*$'
  - targetBranchMatch: '^main$'
~~~

Do not copy a multi-line example assuming all conditions are ANDed globally.

Branch/title matching uses filter regexes, not Git directory globs. Use anchors when matching the full value. A title containing an approved word is also not proof that PR contents were approved.

### 3.3. A label is an opt-in condition, not blanket approval for future commits

A PR granted the `preview` label can receive new commits while keeping that label. If the environment auto-syncs to `head_sha`, new commits can deploy without a fresh label approval.

Therefore, if labels gate untrusted code, you need a review mechanism tied to **specific SHAs** or an equivalent trusted workflow. Restricting who can apply labels alone does not cover subsequent commit lifecycles.

The PR generator does not automatically wait for all CI checks to pass simply because the repository requires checks to merge. Merge gates and preview deployment gates are two separate things.

## 4. Choosing identity and revision

### 4.1. Use PR number for stable names

Example:

~~~yaml
metadata:
  name: 'demo-pr-{{.number}}'
spec:
  destination:
    namespace: 'demo-pr-{{.number}}'
~~~

When PR 42 gets a new commit, the Application stays `demo-pr-42`. Its revision updates instead of creating a brand-new Application per commit.

Do not include `head_sha` in the name if the goal is one continuously updated environment per PR. Changing names on every SHA creates many new resources and complicates cleanup.

PR numbers are unique only within their repository/provider scope. If multiple repositories share a system, add a stable distinguishing prefix.

### 4.2. Do not use raw branch names for every identifier

Branch names can contain slashes, special characters, or lengths invalid for Kubernetes/hostname names. PR generator offers slug parameters depending on version capabilities, though normalization can create collisions or lose clarity.

PR number plus repository prefix is usually easier to manage for namespaces. Branch/title can go into annotations for observability after evaluating what data enters metadata.

### 4.3. Head SHA pins the source commit

~~~yaml
source:
  targetRevision: '{{.head_sha}}'
~~~

Head SHA is the PR's head commit observed by the generator. When new commits are pushed, it updates per SCM data.

This ties source manifests to a specific commit. It does not prove that commit built cleanly or that image tags point to the matching artifact.

For forks, `repoURL` and ability to fetch the SHA must be verified per provider, Argo CD repo reading method, and credentials. Do not assume a fork's `head_sha` can always be fetched via the base repository's `repoURL` in every environment.

This lab restricts PRs to branches inside a team-controlled repository. Supporting forks requires its own source/credential design and trust boundary.

## 5. Three non-interchangeable credential types

| Credential | Purpose |
|---|---|
| SCM API token or GitHub App | List PRs and metadata via API |
| Argo CD repository credential | Fetch Git/chart/Application source |
| Cluster credential / deployment identity | Create or update Kubernetes resources |

An SCM API token that reads PRs does not mean repo-server can fetch private sources. Being able to clone a repository also does not mean the generator has permission to list PRs.

In the example:

~~~yaml
tokenRef:
  secretName: github-preview-token
  key: token
~~~

That Secret must be provisioned by the platform via the chosen secret management mechanism within the corresponding controller namespace/scope. Never commit real tokens to Git or embed tokens in URLs.

Select minimal API permissions suited to the provider and token type; plan for token expiration, revocation, or lost repository access. If using a GitHub App, use the Secret fields and format supported by your version without declaring multiple mechanisms simultaneously and guessing which wins.

Omitting a token can result in anonymous requests, tighter rate limits, and visibility restricted to public sources per provider. That is not a general setup for private previews. [Argo CD repository credentials](https://argo-cd.readthedocs.io/en/stable/user-guide/private-repositories/).

## 6. Lab: HTTP preview for an internal PR

### 6.1. Scope and preconditions

Use a lab cluster with no production data, Argo CD with ApplicationSet, and a GitHub repository controlled by your team.

Prepare:

- Real repository replacing `example/preview-lab`.
- `main` branch and a `preview/hello` branch.
- ApplicationSet manifest in a platform-managed source, preventing workload PRs from editing it.
- SCM API credential to read PRs if needed.
- Separate repository credential if source is private.
- Kubernetes context `platform-lab` and Argo CD context `lab` pointing to the right environment.
- Platform-driven preview namespace provisioning.
- Project and admission restricting preview workloads.
- No conflicting existing lab resources.

The lab starts with manual sync so learners inspect the output Application before running workloads. Auto-sync is examined in a separate step.

### 6.2. Workload source inside the PR

In the repository, place `preview/manifests/demo.yaml` containing the following three resources.

ConfigMap holding the preview page:

~~~yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: preview-page
data:
  index.html: |
    <!doctype html>
    <html lang="en">
      <meta charset="utf-8">
      <title>PR preview lab</title>
      <h1>Pull request preview</h1>
      <p>This content comes from the commit selected by the Application.</p>
    </html>
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: preview-web
spec:
  replicas: 1
  selector:
    matchLabels:
      app: preview-web
  template:
    metadata:
      labels:
        app: preview-web
    spec:
      automountServiceAccountToken: false
      securityContext:
        runAsNonRoot: true
        runAsUser: 1000
        seccompProfile:
          type: RuntimeDefault
      containers:
        - name: web
          image: busybox:1.37.0
          command:
            - httpd
            - -f
            - -p
            - "8080"
            - -h
            - /www
          ports:
            - name: http
              containerPort: 8080
          readinessProbe:
            httpGet:
              path: /
              port: http
          securityContext:
            allowPrivilegeEscalation: false
            readOnlyRootFilesystem: true
            capabilities:
              drop:
                - ALL
          resources:
            requests:
              cpu: 10m
              memory: 16Mi
            limits:
              cpu: 100m
              memory: 64Mi
          volumeMounts:
            - name: page
              mountPath: /www
              readOnly: true
      volumes:
        - name: page
          configMap:
            name: preview-page
---
apiVersion: v1
kind: Service
metadata:
  name: preview-web
spec:
  type: ClusterIP
  selector:
    app: preview-web
  ports:
    - name: http
      port: 80
      targetPort: http
~~~

The resources omit `namespace`; each Application uses its own namespace per design.

BusyBox `httpd` serves static files on an unprivileged port in the lab. Image/tag choices must be approved and verified by your environment; in real deployments, use artifacts and pinning per organizational policy. [BusyBox httpd reference](https://busybox.net/downloads/BusyBox.html).

The lab does not build application code. Modifying the HTML page demonstrates PR source tracking without depending on a separate build pipeline.

### 6.3. Open a PR and record number plus SHA

Create a PR from `preview/hello` into `main` in the lab repository. This is an action learners perform in their own system, not an instruction for an agent to post notifications or open PRs in the lesson.

Record:

~~~text
Repository:
PR number:
Head SHA:
Target branch:
preview label:
Author and source type: controlled internal branch
~~~

Assume PR number is `42` for the illustrative commands below. Replace with the real number; do not mistakenly create a namespace based on the example number.

Do not enable auto-sync or attach real data yet. The platform provisions the namespace based on the verified PR.

### 6.4. Platform prepares the namespace

Example namespace for PR 42:

~~~yaml
apiVersion: v1
kind: Namespace
metadata:
  name: demo-pr-42
  labels:
    preview.example.com/repository: demo
    preview.example.com/pr: "42"
    pod-security.kubernetes.io/enforce: restricted
    pod-security.kubernetes.io/enforce-version: latest
    pod-security.kubernetes.io/audit: restricted
    pod-security.kubernetes.io/warn: restricted
~~~

PSA labels and standard versions must follow platform policy. `latest` works for lab illustration; operational environments may pin a tested version.

The namespace is created and managed by the platform, not included in PR sources. In real environments, add quotas, network policies, service accounts, and appropriate access controls.

Do not put admin credentials or production secrets into the namespace. Do not treat `restricted` as limiting every referenced service account or Secret; add policies where the model requires them.

### 6.5. Fixed project for the lab

For a single-PR lab, the project can scope exactly to the prepared namespace:

~~~yaml
apiVersion: argoproj.io/v1alpha1
kind: AppProject
metadata:
  name: preview-lab
  namespace: argocd
spec:
  description: Preview lab for one reviewed pull request
  sourceRepos:
    - https://github.com/example/preview-lab.git
  destinations:
    - server: https://kubernetes.default.svc
      namespace: demo-pr-42
  clusterResourceWhitelist: []
  namespaceResourceWhitelist:
    - group: ""
      kind: ConfigMap
    - group: ""
      kind: Service
    - group: ""
      kind: Pod
    - group: apps
      kind: Deployment
    - group: apps
      kind: ReplicaSet
~~~

Replace URL and PR number before applying. Child kinds such as `Pod`/`ReplicaSet` are listed to support observation alongside your version's constraints.

When scaling to multiple PRs, use a managed destination pattern suited to the preview namespace range. Do not open cluster-wide namespace wildcards or permit the `argocd` namespace just to avoid updating the project.

The project controls sources, destinations, and resource kinds; it does not prove Pod templates or PR code are safe. [AppProject](https://argo-cd.readthedocs.io/en/stable/user-guide/projects/).

### 6.6. ApplicationSet

Save `pr-preview.yaml`:

~~~yaml
apiVersion: argoproj.io/v1alpha1
kind: ApplicationSet
metadata:
  name: demo-pr-preview
  namespace: argocd
spec:
  goTemplate: true
  goTemplateOptions:
    - missingkey=error
  generators:
    - pullRequest:
        github:
          owner: example
          repo: preview-lab
          tokenRef:
            secretName: github-preview-token
            key: token
          labels:
            - preview
        filters:
          - branchMatch: '^preview/.*$'
            targetBranchMatch: '^main$'
        requeueAfterSeconds: 180
  syncPolicy:
    preserveResourcesOnDeletion: false
  template:
    metadata:
      name: 'demo-pr-{{.number}}'
      labels:
        app.kubernetes.io/part-of: demo-pr-preview
      annotations:
        preview.example.com/head-sha: '{{.head_sha}}'
        preview.example.com/branch: '{{.branch}}'
    spec:
      project: preview-lab
      source:
        repoURL: https://github.com/example/preview-lab.git
        targetRevision: '{{.head_sha}}'
        path: preview/manifests
      destination:
        server: https://kubernetes.default.svc
        namespace: 'demo-pr-{{.number}}'
~~~

Key choices:

- Owner/repo, source repo, path, project, and cluster are fixed and platform-managed.
- The `preview` label and filters select PRs.
- Application/namespace names derive from PR number.
- Source revision derives from head SHA.
- Child automatic sync is not enabled yet.
- `preserveResourcesOnDeletion: false` fits cleaning up disposable workloads when a child is deleted; check actual finalizers.
- The namespace is outside the child-managed workload set and therefore has its own lifecycle.

If the repo is public and the lab uses anonymous API calls, you can omit `tokenRef` per design, accepting the corresponding scope and rate limits. Do not leave `tokenRef` pointing to a missing Secret and interpret the error as "no PRs."

### 6.7. Apply label and preview output

Attach the `preview` label only after verifying the lab PR and internal source are appropriate. If the parent is not applied yet, use `generate` to check the set first:

```bash
argocd appset generate pr-preview.yaml --argocd-context lab -o yaml
```

Expect one Application `demo-pr-42`:

~~~text
project: preview-lab
repoURL: exact lab repository
targetRevision: exact observed head SHA
destination server: lab cluster
destination namespace: demo-pr-42
~~~

If other PRs also match, output may include multiple Applications. Do not ignore those members; narrow the lab source or review the full set.

`generate` does not build images or create namespaces. It also does not prove the source SHA is fetchable or workloads deploy cleanly. [CLI appset generate](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_appset_generate/).

### 6.8. Controlled apply and sync

After replacing placeholders, preparing namespace/project/credentials, and confirming the set:

~~~bash
kubectl --context platform-lab apply -f pr-preview.yaml

kubectl --context platform-lab -n argocd get applicationset demo-pr-preview -o yaml

kubectl --context platform-lab -n argocd get application demo-pr-42 -o yaml
~~~

Inspect owner reference, finalizers, and revision. Then:

~~~bash
argocd app get demo-pr-42 --argocd-context lab

argocd app diff demo-pr-42 --argocd-context lab

argocd app sync demo-pr-42 --argocd-context lab
~~~

Observe workloads:

~~~bash
kubectl --context platform-lab -n demo-pr-42 get deployment,replicaset,pod,service,configmap

kubectl --context platform-lab -n demo-pr-42 rollout status deployment/preview-web
~~~

If the target cluster differs from the control cluster, use the right target context for workload commands. Do not conclude Pods are missing because you are reading the wrong cluster.

### 6.9. View the page via port-forward

~~~bash
kubectl --context platform-lab -n demo-pr-42 port-forward service/preview-web 8080:80
~~~

Open `localhost` on port `8080` on the learner's machine. Stop `port-forward` after verifying.

The lab does not create a public Ingress. When exposing real preview URLs, design DNS, Ingress, TLS, authentication, and access controls; do not treat a templated hostname as sufficient protection for an unmerged application.

## 7. New commits and accuracy of the preview version

Edit the HTML content on the PR branch and push a new commit. Record the new head SHA.

Observation sequence:

1. SCM API sees the new head SHA.
2. Generator updates the parameter set.
3. Application keeps name `demo-pr-42` while `targetRevision` changes.
4. Argo CD compares the new source.
5. In this manual-sync lab, sync again after reading the diff.
6. Check the live ConfigMap and displayed page.

ConfigMap volumes propagate updates per Kubernetes mechanics; do not assume the browser displays changes at the exact instant of patching. Check ConfigMap content, Pod state, and browser cache before concluding the wrong SHA is used.

If child auto-sync is enabled, deployment happens automatically. However, an old `preview` label can persist after pushes. Trust workflows must evaluate new commits, not only previously applied label state.

## 8. From manual-sync lab to automated previews

You can add child sync policy after boundaries are verified:

~~~yaml
spec:
  template:
    spec:
      syncPolicy:
        automated:
          enabled: true
          prune: true
          selfHeal: true
~~~

This snippet extends the template; it is not a standalone manifest replacement. The `enabled` field must be supported by your version; adjust to match your release.

Auto-sync changes the approval relationship: new PRs or new head SHAs can trigger workload execution without manual sync actions. Enable only when sources, admission, credentials, data, and gating match your trust model.

Disabling `selfHeal` is not a reliable way to block all source updates. When needing a pause, handle child auto-sync and ApplicationSet ownership properly. [Automated sync](https://argo-cd.readthedocs.io/en/stable/user-guide/auto_sync/).

### 8.1. Real application images

For applications requiring a build:

~~~text
PR head SHA
  → CI checks and builds
  → Artifact/image tagged with SHA or digest
  → Deployment source references that artifact
  → Argo CD syncs
  → Preview health and tests
~~~

The PR generator does not wait for an image to exist merely because the template references a tag matching the SHA. If the Application runs before the build finishes, `ImagePullBackOff` or other errors can occur.

You need a reliable gate keyed by SHA/artifact or a mechanism updating deployment sources post-build. Do not treat a long-lived label as proof that all subsequent head SHAs built and passed checks.

Untrusted PR CI should also not receive admin credentials to patch Applications directly. With GitHub Actions, privileged workflows processing untrusted PR content must follow security guidance. [GitHub Actions workflow security](https://docs.github.com/en/actions/reference/security/secure-use).

## 9. Polling, webhooks, and latency

### 9.1. Polling

The PR generator periodically polls the API per `requeueAfterSeconds`. Current documentation describes a 30-minute default; the lab example picks 180 seconds for easier observation.

Lowering the interval does not mean previews are ready in that exact number of seconds. There are still generation, rendering, sync, scheduling, image pull, and readiness times.

With many ApplicationSets or repositories, aggressive polling increases API load and rate-limit pressure. Pick an interval suited to scale.

### 9.2. Webhooks

ApplicationSet has its own webhook server per its deployment model. Do not assume the Argo CD API server webhook used for Git sources automatically serves the PR generator.

Configure the endpoint, relevant events, HTTPS, and secret verification per provider/Argo CD docs. A webhook is a signal to reprocess data, not approval of PR content. [GitHub webhook best practices](https://docs.github.com/en/webhooks/using-webhooks/best-practices-for-using-webhooks).

Test open, close, reopen, label change, and commit update events supported by your version. A successful delivery does not prove workloads rolled out.

Polling remains valuable for reconciliation when deliveries are missed or webhook infrastructure briefly fails; plan latency around actual system mechanics.

## 10. Cleanup when PR leaves the set

### 10.1. PR closes, merges, or loses label

When a PR no longer meets criteria, the generator stops returning that member. If ApplicationSet policy permits deletion, the child may be deleted.

In the lab, verify:

~~~text
PR 42 no longer meets conditions.
Application demo-pr-42 was handled per delete policy.
Child resources finalizer cleaned up managed workloads if configured.
Deployment/Service/ConfigMap are gone.
Namespace demo-pr-42 retains its separate lifecycle owner.
~~~

If controller policy is `create-only` or `create-update`, the child can remain live even after the PR leaves generation. A lingering child with auto-sync is a separate issue; do not claim the preview is shut down.

### 10.2. Prune and Application deletion are two distinct mechanisms

`automated.prune` handles resources no longer in source during Application sync. Deleting an Application triggering workload cleanup via finalizer is a different lifecycle path.

Disabling prune does not preserve workloads when an Application with a resources finalizer is deleted. Conversely, `preserveResourcesOnDeletion` does not protect against every namespace/PVC deletion. [ApplicationSet lifecycle](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Application-Deletion/).

Inspect live finalizers; do not infer everything from parent fields, especially for children surviving from earlier configurations.

### 10.3. Namespaces need a separate cleanup owner

The lab creates namespaces via the platform, while children manage only Deployment/Service/ConfigMap. Therefore, closing a PR does not prove the namespace is deleted.

After confirming the child is no longer generated, workloads are cleaned up, and the namespace holds only that PR's lab resources, the platform can delete that specific disposable namespace:

~~~bash
kubectl --context platform-lab delete namespace demo-pr-42
~~~

Replace with the real PR number and verify target before running. Never delete shared namespaces or namespaces holding data to retain.

If PVCs, databases, buckets, DNS, or external cloud resources exist, separate owners, retention/deletion policies, and verification are needed. An empty namespace does not prove zero external cost remains.

### 10.4. TTL cleanup and orphan detection

Beyond PR triggers, maintain reports for aged resources or those lacking a matching PR. TTL does not replace primary triggers, yet helps catch failed cleanups.

A check can surface:

~~~text
Live preview Application whose PR is already closed.
Preview namespace with no remaining Application.
PVCs or external resources past retention period.
Pending finalizers.
Previews tied to SHAs no longer valid per policy.
~~~

Do not auto-delete merely because a name starts with `demo-pr-`. Use ownership inventory and approved policies to identify targets.

## 11. API errors differ from an empty PR set

A repository having zero matching PRs differs from expired tokens, rate limits, timeouts, or lost repository access.

Do not convert all API errors into empty lists in pipelines. Doing so turns access outages into signals to wipe environments.

Some versions offer an option to continue when a repository is not found, returning an empty set instead of an error. When using that option, understand providers can return 404 when tokens lose access; an empty set can trigger child deletion if policy permits.

Exact behavior and fields must be checked for your release. Do not enable error-ignoring options just to clear controller red status before assessing cleanup and credential outages.

Test credential revocation in a dedicated lab and retain child state evidence. Never use production tokens to induce errors intentionally.

## 12. Trust boundaries with PRs and forks

### 12.1. PRs can modify manifests and runnable code

If the source path resides at the PR's head SHA, authors can edit Deployments, hooks, images, or other project-allowed resources. A project restricting only destination does not analyze all workload contents.

Enforce Pod policies, least-privilege service accounts, Secret/PVC reference limits, quotas, and network controls per your model. Never let preview workloads modify Argo CD, cluster RBAC, or management namespaces.

### 12.2. Keep governance templates out of PR workload control

Projects, clusters, source repos, and credential setups belong in reviewed platform configuration. Do not take sensitive values directly from titles, branches, or files controlled by untrusted PRs.

ApplicationSet documentation specifically warns about templated projects paired with untrusted PR sources selecting overly broad projects. [ApplicationSet security](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Security/).

### 12.3. Separate namespaces do not replace all isolation layers

A Pod in its own namespace can still call network services, consume node resources, or abuse granted permissions. For untrusted external code, dedicated clusters/runtimes/nodes and hardened build isolation may be necessary.

This lab limits sources to controlled internal branches. Do not expand to "deploy every public fork" merely by dropping labels/filters.

### 12.4. Preview URLs also need controls

Unmerged applications can carry security bugs or expose data that should not be public. For real preview URLs, consider authentication, network restrictions, TLS, DNS, and caching.

A URL containing a PR number or hard-to-guess token is not authentication. Closing a PR must also clean up ingress/DNS/certificates and external resources via their owners, not only Deployments.

## 13. Complete test case suite

| Case | Expectation to prove |
|---|---|
| PR open without label | Excluded from preview set per sample |
| PR with label, right branch and target | Generates exactly one Application for PR |
| PR with wrong target branch | Excluded cleanly by filter |
| Two PRs in same repository | Two distinct identifiers and namespaces |
| Push new commit | Child name preserved, revision updates to exact SHA |
| Build lacks image yet | Generator does not wait automatically; deployment gate handles it |
| PR from fork | Excluded by policy or handled through separately verified mechanism |
| Remove label / close PR | Child leaves set, cleanup follows policy |
| Reopen while label still fits | May regenerate per SCM data; inspect stale namespace/data |
| Expired or revoked token | Classified as error, not treated as zero PRs |
| Resource stuck on finalizer | Reported with remediation procedure |
| Namespace remains after cleanup | Platform owner cleans up within exact scope |
| PR modifies privileged manifest | Blocked by project/admission per design |
| Missed webhook delivery | Caught by polling/reconciliation within designed interval |

Each case should record PR number, head SHA, timestamp, parent revision, child revision, and workload result where applicable. Never store tokens or Secret contents.

## 14. Layer-by-layer diagnostics

| Symptom | What to check |
|---|---|
| No Application | PR state, label/filter, API credentials, rate limit, generator conditions |
| Too many PRs selected | Filter AND/OR, regex, labels, repo/owner |
| Child exists but source fails to fetch | Repo credentials, SHA, fork/ref, and URL |
| Child exists but namespace errors | Namespace not provisioned by platform or destination blocked by project |
| Child revision unchanged | Polling/webhook, SCM data, update policy, ignore, or controller |
| ImagePullBackOff | Build/artifact registry, tag/digest, pull credentials; not just generator |
| Stale page | Source SHA, live ConfigMap, rollout/volume update, access cache |
| PR closed yet child remains | Delete policy, API error, polling, ownership |
| Child gone yet workload remains | Finalizer/preserve or failed cleanup |
| Workload gone yet namespace remains | Namespace has its own owner by design |
| Webhook returns 2xx yet preview unready | Queue, reconciliation, source, sync, and rollout |
| All previews affected after repo error | Error/empty-set behavior and version lifecycle policy |

Do not grant broader admin permissions or disable TLS validation to fix errors. Identify the failing layer and fix the lab's corresponding configuration.

## 15. Self-check questions

1. Does the PR generator automatically build images or wait for CI to pass?
2. Why must source branch and target branch sit inside the same filter item when wanting AND?
3. Does the `preview` label automatically approve every new commit in the PR?
4. What advantage does naming by PR number have over naming with SHA?
5. Does the source's head SHA prove the image matches that commit?
6. Why must API tokens, Git credentials, and cluster credentials be distinguished?
7. For forks, what must be verified about fetching source?
8. Does closing a PR always delete the namespace?
9. Does disabling prune preserve workloads when an Application is deleted?
10. Why should 404 errors or lost repository access not automatically turn into an empty set?
11. Is a dedicated namespace sufficient isolation for untrusted public code?
12. What evidence is required to conclude a preview is running the right SHA and has been completely cleaned up?

The lab meets its goal when learners create a preview for a clearly selected PR, verify the exact commit, update across a new commit, and demonstrate Application, workload, and namespace lifecycles under their respective owners.

## Reference Documentation

Provider fields, filters, and error behaviors evolve across releases. Check your exact Argo CD/CRD version and SCM provider before automating the full lifecycle.

- [Pull Request generator](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Generators-Pull-Request/)
- [ApplicationSet security](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Security/)
- [ApplicationSet resource modification](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Controlling-Resource-Modification/) and [deletion](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/Application-Deletion/)
- [AppProject](https://argo-cd.readthedocs.io/en/stable/user-guide/projects/), [private repositories](https://argo-cd.readthedocs.io/en/stable/user-guide/private-repositories/), and [auto-sync](https://argo-cd.readthedocs.io/en/stable/user-guide/auto_sync/)
- [CLI appset generate](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_appset_generate/)
- [GitHub webhook best practices](https://docs.github.com/en/webhooks/using-webhooks/best-practices-for-using-webhooks) and [GitHub Actions security](https://docs.github.com/en/actions/reference/security/secure-use)