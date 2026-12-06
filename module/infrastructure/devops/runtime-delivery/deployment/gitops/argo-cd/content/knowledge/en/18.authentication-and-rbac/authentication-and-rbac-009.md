# Auditing Effective Policies and Default Permissions of Logged-In Users

## Objectives and Opening Scenario

In Argo CD, a successful login only proves the system recognizes a session. To conclude whether someone can view, sync, or edit an Application, you must know **the exact identity of the session, the exact policy currently loaded, and the exact authorization request**. A CSV snippet that looks tight is not enough to prove actual permissions are tight.

Suppose the platform team wants new members to see only their own team's applications. An administrator adds a `deny` line for `team-b/private`, yet the user can still open that application. The cause may lie in `policy.default: role:readonly`: read access was granted at the default layer before the account's individual policy was reached. Another possibility is testing with an administrator session cached in the CLI.

This lesson sits within DEVOPS_ARGO_CD: GitOps delivery for Kubernetes applications, using Git as desired state and Argo CD reconciling against clusters. RBAC here protects requests sent to Argo CD. It must be verified alongside AppProjects and controller permissions to conclude what changes a user can cause in Kubernetes.

After this lesson, learners can:

- Determine whether the session sending requests is a local account, SSO user, or project token.
- Locate all policy sources, including default permissions and merged policy segments.
- Distinguish syntax validation, subject simulation, and real-session permission checks.
- Build test cases for allowed operations, denied operations, and accounts without dedicated groups.
- Explain why a `yes` result does not guarantee a deployment operation will finish.
- Capture enough evidence for others to reproduce conclusions without sharing tokens.

Commands in this lesson are examples to run in your own environment; lab result tables are **expectations to verify**, not execution reports from a specific cluster.

## 1. What Does "Effective Policy" Consist Of?

An authorization decision can be framed as:

> Is this session allowed to perform action A on resource R for object O, under the configuration effective at time T?

Example:

~~~text
Identity:  lab.member
Resource:  applications
Action:    sync
Object:    team-a/dev-demo
Time:      after the server has loaded the new RBAC configuration
~~~

Do not reduce the question to "which role does `lab.member` belong to?". One role can inherit another; every logged-in user has a baseline from `policy.default`; SSO users carry multiple claims; AppProjects can add roles for project-related requests.

To investigate systematically, collect these input groups:

| Input group | What to know | Common pitfalls |
|---|---|---|
| API-calling session | Server, account, issuer, groups, login method | CLI still using an admin token |
| Global RBAC config | `policy.default`, `policy.csv`, `policy.*.csv` segments, `policy.matchMode`, `scopes` | Reading only one CSV file in Git |
| Project policy | Roles, groups, and policies inside relevant AppProjects | Missing project-granted permissions |
| Request shape | Exact resource, action, object | Confusing app name with RBAC object name |
| Server version and config | RBAC behavior of running release, relevant parameters | Using newer docs to explain an older server |
| Downstream execution layer | AppProject, repository access, cluster credentials, admission | Calling every deployment failure a user permission error |

A sound workflow starts from one specific operation and traces permission sources backward. Do not start by adding wildcards to "see if the error goes away," because doing so alters the very thing you are trying to measure.

## 2. Default Permissions Are the Session Baseline

### 2.1. Three concepts of "default" to separate

`policy.default` lives in `argocd-rbac-cm` and names the role used as the authorization baseline. The AppProject named `default` is a different resource. Kubernetes' `default` namespace or Argo CD's installation namespace is yet another thing.

Example:

~~~yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: argocd-rbac-cm
  namespace: argocd
data:
  policy.default: role:authenticated
  policy.matchMode: glob
  policy.csv: |
    p, role:team-a-reader, applications, get, team-a/*, allow
    g, lab.member, role:team-a-reader
~~~

In this example, the string `role:authenticated` carries no special meaning from its name alone. Role names do not create permissions. Without policies granting permissions to that role, the baseline gets no business permissions from the `p` lines shown; `lab.member`'s ability to view team A apps comes from its dedicated role.

Do not assume every role must be named `role:authenticated`, or that it is a built-in role. It is a name chosen by the operator to express intent.

### 2.2. Why adding `deny` fails to revoke default permissions

Argo CD documentation explicitly notes that permissions granted via the default policy cannot be blocked by a user-level `deny`. Therefore, when narrowing scope for newly logged-in users, design an appropriate baseline first. Setting a broad baseline and trying to patch it with many deny lines will not achieve the goal. [RBAC documentation on default policy](https://argo-cd.readthedocs.io/en/stable/operator-manual/rbac/#default-policy-for-authenticated-users).

Case to investigate:

~~~yaml
data:
  policy.default: role:readonly
  policy.csv: |
    p, new-user, applications, get, team-b/private, deny
~~~

`role:readonly` is a built-in role with broad read permissions. Do not interpret "readonly" as "read-only for apps in my own project." Upstream built-in definitions also include read access to administrative resources and logs; check the exact deployed version tag for its specific permission set. [Argo CD built-in policy definition](https://github.com/argoproj/argo-cd/blob/master/assets/builtin-policy.csv).

At the implementation level, the enforce function checks the default role first and returns success immediately if the default role allows it. That explains the example above. This analysis addresses **an allow from the default role**; do not overgeneralize it into claiming any `deny` in a default role acts as a global block overriding every other grant path. [RBAC enforcer source code](https://github.com/argoproj/argo-cd/blob/master/util/rbac/rbac.go).

The operational lesson is to ask: "What can a newly created account with no explicit roles do?". That account is the clearest test of your baseline.

### 2.3. Anonymous access changes who receives the baseline

If `users.anonymous.enabled` is turned on in `argocd-cm`, evaluate permissions for unauthenticated users separately. A broad read baseline can turn into data accessible anonymously rather than only to authenticated employees.

Do not use a browser holding a login cookie to conclude anonymous access is locked down. Test with a credential-free session while confirming server configuration and actual responses. If the environment does not allow anonymous access, do not enable it just to run this lesson.

## 3. Identifying Who Is Actually Sending Requests

### 3.1. Separate auditing sessions from permission-testing sessions

An operator often needs two roles during verification:

- An audit session with permissions to read configs and inspect the server.
- A member session holding the exact identity under evaluation.

Do not substitute the audit session's results for the member's. Do not use `--core` to test Argo CD API RBAC, because that mode talks directly to Kubernetes instead of passing through the API server's authorization path.

The examples below assume an Argo CD context `member-lab` is logged in as the user under test. Use a separate terminal or CLI config file for that session. Check flags or environment variables supplying tokens/servers so unintended credentials do not override the context.

~~~bash
argocd account get-user-info --argocd-context member-lab -o yaml

argocd version --argocd-context member-lab
~~~

The first command fetches user info for the current session. When recording evidence, save username, issuer, and necessary groups after redacting sensitive personal data; do not save tokens. [get-user-info reference](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_account_get-user-info/).

A useful record looks like:

~~~text
Argo CD endpoint: cd.lab.example
Context: member-lab
Authentication: SSO
Verified username/subject: <verified>
Relevant groups: academy:dev
Client/server versions: <recorded>
Token value: not collected
~~~

Do not swap subject for email just because email is easier to read. Identity mapping depends on SSO configuration, claims received by the server, and system policies.

### 3.2. Groups must reach Argo CD and be selected for authorization

A group appearing in the IdP admin portal does not prove it is present in the Argo CD session. The verification chain includes: user belongs to group in IdP, group is included in claims per SSO config, server receives the claim, and RBAC `scopes` selects the appropriate claim.

`scopes` in `argocd-rbac-cm` configures which claims are evaluated for RBAC; it does not force the IdP to emit extra claims. For example, `'[groups, email]'` also brings email into subject matching under that config. Whenever expanding used claims, re-evaluate the risk of a colliding string unintentionally receiving permissions.

If you just changed groups in the IdP, inspect the current session's claims and log in again when needed to obtain a fresh session. Do not assume old tokens automatically reflect new memberships just because the IdP list changed. [SSO and claims configuration guide](https://argo-cd.readthedocs.io/en/stable/operator-manual/user-management/).

### 3.3. Local accounts and SSO groups can share identical strings

For example, a local account named `academy:dev` matching an SSO group name can make policy reading confusing. Line:

~~~csv
g, academy:dev, role:team-a-reader
~~~

must be interpreted in the context of the real identity calling the API. Simulating string `academy:dev` is insufficient to prove a specific JWT will traverse the exact same steps.

In new naming designs, avoid collisions between local accounts, SSO groups, and role names. When auditing existing systems, record both identity type and identifier string; do not rush to rename before finding every place it is referenced.

### 3.4. Do not overgeneralize `deny` across all groups

Within a single policy evaluation, a matching deny line carries weight regardless of whether it appears before or after an allow line. However, an SSO user with multiple groups is not simply equivalent to a single subject owning all policy lines.

Upstream claim-processing code evaluates the subject and groups alongside runtime project policies. Therefore, when the goal is blocking an operation for someone in multiple groups, test **the exact multi-group session** on your running version. Do not use a `No` result from a single group name to conclude that the user's combined permissions are also denied. [Claim- and AppProject-based authorizer](https://github.com/argoproj/argo-cd/blob/master/server/rbacpolicy/rbacpolicy.go).

A valuable test pattern is:

| Test session | Measurement role |
|---|---|
| User without business groups | Measures baseline |
| User with only group A | Measures grant path A |
| User with only group B | Measures grant path B |
| User belonging to both A and B | Measures interaction of grant paths |
| Local account named similarly to group | Catches string or session mix-ups |

If you must ensure a group does not get production sync access, design grant paths so they do not receive broad grants elsewhere. Correctness should not depend solely on adding a deny to one group while ignoring remaining groups.

## 4. Inventorying the Full Effective Configuration

### 4.1. Read live configuration and compare against owning source

With a Kubernetes session holding appropriate audit permissions, inspect live ConfigMaps:

~~~bash
kubectl --context platform-lab -n argocd get configmap argocd-rbac-cm -o yaml

kubectl --context platform-lab -n argocd get configmap argocd-cm -o yaml

kubectl --context platform-lab -n argocd get appproject team-a -o yaml
~~~

These commands inspect configuration, not test `member-lab` permissions. Kubeconfig `platform-lab` and Argo CD context `member-lab` belong to two different configuration systems.

Do not paste full SSO configs or user info into public tickets. Audit archives must follow organizational data protection rules.

Compare live state with Git or whatever tool manages the installation. If Argo CD self-manages its ConfigMaps, manual edits may be reverted by reconciliation. If Helm, an operator, or another tool co-manages them, identify the owning declaration before proposing changes.

### 4.2. Fields that must be inspected

| Location | Audit question |
|---|---|
| `argocd-rbac-cm.data.policy.default` | Which permissions do accounts with no dedicated grants receive? |
| `argocd-rbac-cm.data.policy.csv` | Which grants, denies, and role bindings exist? |
| `argocd-rbac-cm.data.policy.<name>.csv` | Are permissions added from another policy segment? |
| `argocd-rbac-cm.data.policy.matchMode` | Are patterns evaluated as glob or regex? |
| `argocd-rbac-cm.data.scopes` | Which claims are evaluated besides subject? |
| `argocd-cm.data.users.anonymous.enabled` | Are unauthenticated users within test scope? |
| `AppProject.spec.roles` | Are there roles and groups granting access to this project? |
| Version-specific settings | Does any special RBAC mechanism affect the operation under test? |

ConfigMap YAML is a convenient simulation input because it preserves the CSV along with default role and match mode. A raw CSV file alone omits those fields. [Sample argocd-rbac-cm structure](https://argo-cd.readthedocs.io/en/stable/operator-manual/argocd-rbac-cm-yaml/).

Policy segments named `policy.<name>.csv` are merged with `policy.csv`. Never treat a segment as an "inactive extra" just because it is outside the main key. Key merge order does not turn policies into a first-match firewall; do not rely on reordering lines as a revocation method.

When capturing evidence, record key names, relevant policy text, `resourceVersion`, and source revision. Simply writing "checked RBAC today" makes it hard for others to know whether you checked before or after a given update.

### 4.3. AppProject roles are also a permission source

An AppProject can define roles with subjects shaped `proj:<project>:<role>` and map groups. Consequently, reading only `argocd-rbac-cm` is not enough to explain a user's permissions within a project.

Beyond roles, AppProjects enforce constraints such as repository sources and deployment destinations. That is a different control layer from the API caller's permissions. Someone with Application `sync` permission can still hit errors if the Application is disallowed from using that source or destination. [Projects and project roles guide](https://argo-cd.readthedocs.io/en/stable/user-guide/projects/).

When global projects or other project config mechanisms exist, inspect all configs related to the target project for your installed version. Avoid concluding "no grants exist" from a truncated UI YAML view.

## 5. Standardizing Resource, Action, and Object

A common mistake is testing the right action on the wrong object and calling the result the application's permission.

For regular Applications in Argo CD's control plane namespace, the object typically takes `<project>/<application>`. For example, app `dev-demo` in project `team-a` corresponds to `team-a/dev-demo`.

When using Applications in any namespace, the format adds the **Application CR's namespace**, such as `team-a/team-a-cd/dev-demo`. This namespace is not the namespace where workloads deploy. Check representation and compatibility for your running version. [Application RBAC documentation for multiple namespaces](https://argo-cd.readthedocs.io/en/stable/operator-manual/app-any-namespace/#application-rbac).

Tuples to separate when building a matrix:

| Intent | Resource | Action | Sample object |
|---|---|---|---|
| View Application | `applications` | `get` | `team-a/dev-demo` |
| Send sync request | `applications` | `sync` | `team-a/dev-demo` |
| Edit Application config | `applications` | `update` | `team-a/dev-demo` |
| Delete Application | `applications` | `delete` | `team-a/dev-demo` |
| Read logs via Argo CD | `logs` | `get` | `team-a/dev-demo` |
| Open exec via Argo CD | `exec` | `create` | `team-a/dev-demo` |
| View project | `projects` | `get` | `team-a` |

Do not use `get applications` permission as proof that logs or exec are allowed. Conversely, if the built-in baseline grants extra permissions, the absence of a `logs` line in custom policy does not prove logs are blocked.

Repositories and clusters have their own object rules and may carry project scoping. For clusters, use the server URL in the proper RBAC format rather than substituting the cluster display name. When unsure of format, consult version-matched docs and sanitized denial logs instead of testing global wildcards.

Two notes when writing patterns:

- In glob mode, `/` does not create directory boundaries as many expect. Test names outside intended scope, especially when using `*`.
- Actions related to managed resources, resource actions, or rollback have version- and config-dependent behavior. An action rejected by the CLI as invalid is not equivalent to an RBAC `no` decision.

To check a specific application, use the specific object. Querying object `*` is a pattern match; it does not iterate over all existing Applications and prove the user has access to each one.

## 6. Three Complementary Verification Levels

### 6.1. Syntax validation: `validate`

~~~bash
argocd admin settings rbac validate --policy-file candidate-rbac.yaml
~~~

This checks the input policy syntax per the CLI tool. A syntactically valid config can still grant overly broad access, pick the wrong subject, or omit project policies. Thus `validate` is the first gate, not the final audit result. [rbac validate reference](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_admin_settings_rbac_validate/).

### 6.2. Simulating a subject: `admin settings rbac can`

Syntax places subject before action:

~~~bash
argocd admin settings rbac can lab.member get applications 'team-a/dev-demo' --policy-file candidate-rbac.yaml
~~~

Input can be a CSV file or ConfigMap YAML. When default role and match mode matter, prefer keeping the full ConfigMap rather than copying only `policy.csv`. The tool also supports reading the ConfigMap from a Kubernetes namespace:

~~~bash
argocd admin settings rbac can lab.member get applications 'team-a/dev-demo' --namespace argocd --context platform-lab
~~~

In the second command, `--context` is the **Kubernetes context** used to read the configuration; it does not log in as `lab.member` on Argo CD. Pick one input source matching your CLI usage: file or namespace. [rbac can reference](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_admin_settings_rbac_can/).

The simulation command does not mint a JWT for the subject, go through SSO login, or reconstruct all AppProject runtime roles. In particular, Kubernetes `--as` or `--as-group` flags do not simulate SSO claims for the Argo CD API.

When automating, distinguish `Yes`, `No`, and tool errors. In the referenced upstream CLI implementation, simulation returns exit code 0 for allow and 1 for deny; invalid input errors can also exit non-zero. Inspect both stdout and stderr rather than treating every non-zero exit code as "the policy blocked properly." [RBAC simulator CLI source](https://github.com/argoproj/argo-cd/blob/master/cmd/argocd/commands/admin/settings_rbac.go).

### 6.3. Testing a real session: `account can-i`

This syntax takes no leading subject argument:

~~~bash
argocd account can-i get applications 'team-a/dev-demo' --argocd-context member-lab

argocd account can-i sync applications 'team-a/dev-demo' --argocd-context member-lab

argocd account can-i get applications 'team-b/private' --argocd-context member-lab
~~~

It queries the API server using the current session's credentials. This step is required to verify claims, server policy, and the live authorization path. [account can-i reference](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_account_can-i/).

Still understand its limits: the answer applies to the queried tuple; it does not execute a full sync, prove repository reachability, or guarantee Kubernetes admission accepts the resources.

CLI `account can-i` prints the value returned by the API; a valid `no` answer does not necessarily make the CLI process fail. When scripting, parse the output text and handle API errors separately rather than relying solely on exit codes as with the simulation command. [account can-i CLI source](https://github.com/argoproj/argo-cd/blob/master/cmd/argocd/commands/account.go), [server-side CanI handler](https://github.com/argoproj/argo-cd/blob/master/server/account/account.go).

## 7. Local Lab: Demonstrating Default Role Impact

### 7.1. Scope and preparation

This section only creates policy files for simulation. Do not apply the two sample ConfigMaps to a user-facing Argo CD instance. You need a CLI matching your environment; some CLI versions still require a valid kubeconfig to initialize commands even when reading policy from files.

Use Bash for commands. Create YAML files with a text editor, checking `--help` when using a different CLI version. Do not pass `--default-role` arbitrarily during measurements because that flag can make results diverge from the file's config.

We want `lab.member` to view team A apps, sync dev apps, not sync production, and not view team B apps. `new-user` represents a logged-in user with no individual grants.

### 7.2. Sample A: overly broad read baseline

Save the following to `baseline-wide.yaml`:

~~~yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: argocd-rbac-cm
  namespace: argocd
data:
  policy.default: role:readonly
  policy.matchMode: glob
  policy.csv: |
    p, role:team-a-reader, applications, get, team-a/*, allow
    g, lab.member, role:team-a-reader
    p, new-user, applications, get, team-b/private, deny
~~~

Run:

~~~bash
argocd admin settings rbac validate --policy-file baseline-wide.yaml

argocd admin settings rbac can new-user get applications 'team-b/private' --policy-file baseline-wide.yaml

argocd admin settings rbac can lab.member get applications 'team-b/private' --policy-file baseline-wide.yaml
~~~

Expect both permission queries to return `Yes` because the built-in default role already grants application read access. `new-user`'s individual deny line fails to block this application. If results differ from expectations, record CLI version, actual file, and parameters to investigate; do not change the answer by swapping environments mid-test.

A variant to sharpen understanding: change the queried username to a string absent from the CSV. If it can still read, that signals permissions come from the baseline rather than registered grouping policies.

### 7.3. Sample B: minimal baseline and explicit business permissions

Save as `candidate-rbac.yaml`:

~~~yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: argocd-rbac-cm
  namespace: argocd
data:
  policy.default: role:authenticated
  policy.matchMode: glob
  scopes: '[groups]'
  policy.csv: |
    p, role:team-a-reader, applications, get, team-a/*, allow

    p, role:team-a-deployer, applications, sync, team-a/*, allow
    p, role:team-a-deployer, applications, sync, team-a/prod-*, deny

    g, role:team-a-deployer, role:team-a-reader
    g, lab.member, role:team-a-deployer
    g, academy:dev, role:team-a-reader

    p, new-user, applications, get, team-b/private, deny
~~~

Baseline `role:authenticated` in the example intentionally has no granting `p` lines. This choice serves measurement, not a recommendation to replace the baseline for every organization. Teams may require a different baseline; that permission set must be described and tested separately.

`new-user`'s deny line is kept to contrast with Sample A. In Sample B, lacking other grant sources, that account would already be barred from viewing team B apps even without this deny line.

Run validate first:

~~~bash
argocd admin settings rbac validate --policy-file candidate-rbac.yaml
~~~

Then use the same file for all simulations:

~~~bash
argocd admin settings rbac can new-user get applications 'team-b/private' --policy-file candidate-rbac.yaml

argocd admin settings rbac can lab.member get applications 'team-a/dev-demo' --policy-file candidate-rbac.yaml

argocd admin settings rbac can lab.member get applications 'team-a/prod-demo' --policy-file candidate-rbac.yaml

argocd admin settings rbac can lab.member sync applications 'team-a/dev-demo' --policy-file candidate-rbac.yaml

argocd admin settings rbac can lab.member sync applications 'team-a/prod-demo' --policy-file candidate-rbac.yaml

argocd admin settings rbac can lab.member get applications 'team-b/private' --policy-file candidate-rbac.yaml

argocd admin settings rbac can lab.member update applications 'team-a/dev-demo' --policy-file candidate-rbac.yaml

argocd admin settings rbac can lab.member delete applications 'team-a/dev-demo' --policy-file candidate-rbac.yaml
~~~

Expected matrix:

| Subject | Action | Object | Expected | Meaning |
|---|---|---|---|---|
| `new-user` | `get` | `team-b/private` | No | Baseline does not grant global read |
| `lab.member` | `get` | `team-a/dev-demo` | Yes | Receives reader permission via deployer role |
| `lab.member` | `get` | `team-a/prod-demo` | Yes | Can observe production |
| `lab.member` | `sync` | `team-a/dev-demo` | Yes | Allowed to sync within example dev scope |
| `lab.member` | `sync` | `team-a/prod-demo` | No | Matching deny blocks production in same role path |
| `lab.member` | `get` | `team-b/private` | No | No read grant outside team A |
| `lab.member` | `update` | `team-a/dev-demo` | No | Sync does not grant Application editing |
| `lab.member` | `delete` | `team-a/dev-demo` | No | Sync does not grant Application deletion |

Add two checks to avoid inferring from role names:

~~~bash
argocd admin settings rbac can lab.member get logs 'team-a/dev-demo' --policy-file candidate-rbac.yaml

argocd admin settings rbac can lab.member create exec 'team-a/dev-demo' --policy-file candidate-rbac.yaml
~~~

In this sample, both expectations are `No`. If logs are needed in a real product, add intentional grants and update both allow and deny cases.

### 7.4. Exercise discovering permissions from another policy segment

Make a copy for simulation and add a key alongside `policy.csv`:

~~~yaml
  policy.90-legacy.csv: |
    p, role:legacy-viewer, applications, get, team-b/*, allow
    g, lab.member, role:legacy-viewer
~~~

Keep proper indentation inside `data`. Run validate and retry `lab.member get applications team-b/private` on the copy.

Expect it to flip to `Yes` because another grant source was merged in. Do not add this segment to the original candidate file and forget to remove it: the point of the exercise is seeing how reading only `policy.csv` can miss permissions.

Testing further with subject `academy:dev` separates the question "which role does this group string match in the file?" from "does a real SSO user's JWT hold that group and how does the server evaluate it?". The second conclusion requires moving to real-session checks.

## 8. Verifying with Logged-In Users in a Lab Environment

### 8.1. Prerequisites before live testing

Use a dedicated lab Argo CD or a test scope prepared by the platform team. You must have a way to revert configurations and an independent working admin session. Tightening default permissions can affect all accounts; never apply a lab file straight to production just to take a measurement.

The lab environment should already have three Applications containing no real data:

~~~text
team-a/dev-demo
team-a/prod-demo
team-b/private
~~~

To test project grants as well, record which AppProject holds which roles. To measure baseline, add an account or SSO user without business groups. If the tester already holds multiple high-privilege groups, results do not represent the baseline.

Deploy policies through the lab's proper configuration source, preserving other necessary system settings. Do not `kubectl apply` a minimal sample ConfigMap to replace an entire configuration managed by another tool.

### 8.2. Measurement sequence

1. Record source revision and live state before changes; measure current permissions.
2. Deploy the candidate config in the lab via the chosen management mechanism.
3. Read back live config; verify the server picked up the config with no policy load errors.
4. Fetch `member-lab` session info and verify subject/groups.
5. Run the same `account can-i` suite using that session.
6. Use non-mutating read API calls to verify endpoint paths.
7. Only when lab goals include executing sync, use a disposable application to test write operations.
8. Record results, restore lab config when finished, and confirm post-restore state.

When changing policies while claims remain unchanged, do not assume all of Argo CD must be restarted. Observe the installation's config reload capability and when each API server receives the change. When changing group claims, getting a fresh login session is a different issue; do not use one fix for both situations.

Sample queries:

~~~bash
argocd account get-user-info --argocd-context member-lab -o yaml

argocd account can-i get applications 'team-a/dev-demo' --argocd-context member-lab

argocd account can-i sync applications 'team-a/dev-demo' --argocd-context member-lab

argocd account can-i sync applications 'team-a/prod-demo' --argocd-context member-lab

argocd account can-i get applications 'team-b/private' --argocd-context member-lab

argocd account can-i update applications 'team-a/dev-demo' --argocd-context member-lab

argocd account can-i delete applications 'team-a/dev-demo' --argocd-context member-lab
~~~

For the baseline measurement account, use a separate context and repeat read, sync, update, and delete queries. Do not simulate baseline by taking an admin account and mentally crossing out a group in a notebook.

### 8.3. Cross-checking a real read endpoint

For apps in Argo CD's control plane namespace:

~~~bash
argocd app get dev-demo --argocd-context member-lab

argocd app get private --argocd-context member-lab
~~~

The goal is verifying the read API actually permits the intended application and denies out-of-scope applications. Both apps must exist and be pre-verified by the auditor. If names collide across namespaces, specify the Application namespace per your CLI version.

A `not found` does not by itself prove policy blocked properly; you may be querying the wrong endpoint or name. A TLS error, timeout, or expired token is also not proof of a deny.

Do not run `app sync --prune`, `app delete`, or data-mutating actions just to prove access is blocked. For write actions, `can-i` is the non-mutating measurement; when full endpoint proof is required, prepare a disposable application and inspect actual results in the lab.

Even an allowed sync can run hooks or prune depending on operation config. Lacking `applications delete` does not mean all workload-deleting impacts are eliminated. Permission matrices must be paired with understanding the behavior of granted operations.

## 9. Reading Results Accurately and Classifying Errors

### 9.1. Do not equate "failed to run" with "lacks permission"

| Symptom | What to inspect next |
|---|---|
| Cannot connect to server | Endpoint, DNS, TLS, proxy, network |
| API reports unauthenticated | Credentials, session expiry, issuer, account status |
| `can-i` returns `no` for exact tuple | Default role, grants/denies, subject/groups, project roles |
| `can-i` returns `yes` but endpoint rejects | Endpoint needs multiple permissions, object normalization, version config, input data |
| Endpoint accepts sync but sync fails | AppProject conditions, repo access, rendering, cluster credentials, admission |
| Only UI hides a button | UI cache, session, how UI infers permissions; still cross-check API |
| Simulation `Yes` but real session `no` | Claims, grouping policy, AppProject runtime, live config, or different session |
| Simulation `No` but real session `yes` | Missed grant source, different default, privileged session, project role |

A quality conclusion must name the exact error layer. For example: "API accepted sync request; controller was denied by Kubernetes creating Deployment" describes a different problem from "user was denied by Argo CD submitting sync."

### 9.2. Investigation tree when permissions are broader than expected

Start by confirming the result reproduces with a fresh request, then proceed step by step:

1. Use `get-user-info` to confirm the right user and endpoint.
2. Test an account without individual roles to measure the baseline.
3. Inspect `policy.default` and the role definition it points to.
4. Read all policy keys, not only `policy.csv`.
5. Trace the subject's grouping policies and role inheritance chains.
6. Verify all group claims and active `scopes`.
7. Read roles in relevant AppProjects.
8. Normalize resource/action/object and inspect match mode.
9. Compare Git source against live state and policy reload status.
10. If still unexpected, keep a minimal reproduction case with version details to investigate behavior.

Do not randomly delete roles mid-investigation. Doing so can erase the trail of grant paths or disrupt other users.

### 9.3. When `deny` in production has no effect

There are three different questions:

- Does the deny match the exact queried tuple?
- Is a default-role allow letting the request pass earlier?
- Does the user have another grant path via subject, group, or project?

Only the first question can be solved by adjusting patterns in the deny line itself. If the cause is the baseline, fix the baseline. If the cause is another group granting broadly, adjust that grant path and re-test using someone with the exact same group set.

Do not treat moving the deny line to the bottom of the file as a fix. Before making changes, describe desired outcomes with a concrete matrix so you can verify after the change.

## 10. Evidence Template for an Inspection

A short yet reproducible report should contain:

~~~text
Objective:
  Team A members can view team A apps.
  Can sync only dev apps per lab policy.
  Users without business groups cannot view team B apps.

Environment:
  Argo CD endpoint:
  Argo CD installation namespace:
  Client version / server version:
  Config source revision:
  Inspected ConfigMap ResourceVersion:
  Relevant AppProject:

Identity:
  Authentication type:
  Verified subject/username:
  Relevant groups:
  Timestamp of session info capture:
  Do not store tokens or passwords.

Measurements:
  Resource / action / object:
  Simulated policy source:
  Validate result:
  Expected:
  Simulation result:
  account can-i result:
  Endpoint result if tested:
  Network/auth/config errors if any:

Conclusion:
  Grant path explaining result:
  Uncovered scope:
  Lab state after completion:
~~~

Save both passing and denied cases. A test suite containing only allowed operations can miss a wildcard granting access to another project.

You do not need to test every app manually when policies are cleanly structured, but you must include representative boundary cases: another project, production, similar names, another Application namespace, and multi-group users. When changing policy structure, update corresponding boundary cases.

Permissions are a point-in-time result. Adding groups, adding policy segments, changing projects, or upgrading versions can invalidate old conclusions. Evidence must be tied to revisions and versions so you know when re-measurement is required.

## 11. Self-Check Questions

1. A user with no individual `g` line can still view every application. Which field do you check first, and why?
2. Why might adding a `deny` for a user fail to revoke permissions coming from `policy.default`?
3. Does `role:readonly` mean "view only applications in my own project"? What evidence must you inspect?
4. A CSV file in Git gives `No` yet the API returns `yes`. Which additional inputs must you collect before concluding the server is wrong?
5. Why does the simulation tool's `--context platform-lab` differ from `--argocd-context member-lab`?
6. How can a script checking only `account can-i` exit codes misreport a `deny` result?
7. How might someone in two groups require different tests from someone in only one group?
8. Why is testing `team-a/*` insufficient to prove a user only has access to one specific app?
9. When `can-i sync` returns `yes` yet a Deployment cannot be created, which error layers must be distinguished?
10. If policies are managed by GitOps, how can editing a live ConfigMap for a "quick test" make results hard to reproduce?

The lab achieves its goal when learners can point out the source of each observed permission, prove out-of-scope boundaries, and clearly explain which parts were simulations versus verified with real sessions.

## Version-Specific Reference Documentation

`stable` links reflect stable documentation at the time of reading, whereas `master` tracks active development code. When investigating real systems, select the tag or commit matching your server/CLI version, especially if you observe differences in claim handling, namespaces, or new actions.

- [RBAC Configuration](https://argo-cd.readthedocs.io/en/stable/operator-manual/rbac/)
- [Sample RBAC ConfigMap](https://argo-cd.readthedocs.io/en/stable/operator-manual/argocd-rbac-cm-yaml/)
- [CLI validate](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_admin_settings_rbac_validate/) and [CLI permission simulator](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_admin_settings_rbac_can/)
- [Current session info](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_account_get-user-info/) and [current session permissions](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_account_can-i/)
- [Project roles](https://argo-cd.readthedocs.io/en/stable/user-guide/projects/) and [Applications in any namespace](https://argo-cd.readthedocs.io/en/stable/operator-manual/app-any-namespace/)