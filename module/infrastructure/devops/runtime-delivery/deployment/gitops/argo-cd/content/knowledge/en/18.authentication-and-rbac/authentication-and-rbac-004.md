# Mapping Identity Groups to Argo CD Roles

Group mapping grants Argo CD permissions according to team responsibilities: viewer, deployer, or administrator of a specific scope. Instead of adding individuals one by one to policies, the system uses group values received from the identity source to link to roles with defined permissions.

A working mapping requires three links: Argo CD receives the right group claim, the evaluator uses that claim during authorization, and the group is bound to a role with policies for the right actions/objects. A successful SSO login only proves the identification flow succeeded; it does not prove the user has been assigned the desired role.

## 1. Chain from Identity Group to Permission Decision

```mermaid
flowchart LR
    I[Groups and members in IdP] --> C[Claims received by Argo CD]
    C --> S[Claims selected for RBAC]
    S --> G[Group-to-role mapping]
    G --> P[Role policies]
    P --> R[Decision on action and object]
```

Hypothetical example:

```json
{
  "sub": "user-12345",
  "groups": [
    "org:payments:readers",
    "org:payments:deployers"
  ]
}
```

This is illustrative data, not a real token. In a given environment, groups may be represented by name, path, or ID depending on provider configuration. You must use the exact value Argo CD actually receives, not a display name guessed from another screen.

Intended mapping:

```text
org:payments:readers
    -> role:payments-reader
    -> view Applications in project payments

org:payments:deployers
    -> role:payments-deployer
    -> view and sync only payments/checkout-prod
```

A `groups` claim carries no inherent administrative meaning. Argo CD's policy determines what a group value is allowed to do.

## 2. Three Easily Confused Meanings of "Scope"

| Concept | Example | Question answered |
|---|---|---|
| Scopes requested in OIDC flow | `openid`, `profile`, `email`, or provider-supported group scope | What type of info/protocol access is the client requesting from the IdP? |
| `scopes` in Argo CD RBAC ConfigMap | `'[groups]'` | Which claims are evaluated for authorization besides `subject`? |
| Object scope in policy | `payments/checkout-prod` | Which Argo CD objects can the role operate on? |

You cannot fix one layer and assume the other two are right. For example, adding `scopes: '[groups]'` in RBAC does not make the IdP emit a `groups` claim. Conversely, a token having groups while RBAC uses the wrong claim or lacks a mapping will still leave permissions missing.

OpenID Connect uses claims to carry information about a user. Group details and how groups are requested/received depend on the provider and SSO configuration. Do not treat `groups` as a list automatically sent by every IdP under identical rules. [OpenID Connect Core](https://openid.net/specs/openid-connect-core-1_0.html), [Argo CD: User Management](https://argo-cd.readthedocs.io/en/stable/operator-manual/user-management/).

### Argo CD RBAC scopes

Relevant configuration snippet:

```yaml
# Illustrative fields in argocd-rbac-cm
scopes: '[groups]'
```

Argo CD documentation describes `scopes` as controlling which claims/scopes are considered in addition to `sub`, defaulting to `groups`. Email can also be configured in an appropriate design, but doing so introduces additional identity values into authorization checks; do not add it merely because a group mapping is not working yet. [Argo CD: Using SSO Users/Groups](https://argo-cd.readthedocs.io/en/stable/operator-manual/rbac/#using-sso-usersgroups).

When investigating, record:

```text
SSO flow/provider:
Identified subject:
Claim containing groups:
Actual group values:
Current RBAC scopes:
Group mapping and target role:
Action/object to verify:
```

Do not put raw tokens, cookies, or client secrets in the checklist. Group data can be internal information; share only necessary fields with the owner.

## 3. Policy and Mapping Structure

Argo CD RBAC has two common line formats:

```text
p, <subject or role>, <resource>, <action>, <object>, <effect>
g, <subject or group>, <inherited role>
```

Example:

```csv
p, role:payments-reader, applications, get, payments/*, allow
g, org:payments:readers, role:payments-reader
```

A `p` line defines permissions. A `g` line links a group to a role; it does not create a group in the IdP, add members to the IdP, or authenticate a user.

For Applications in the default management namespace, objects typically follow `<project>/<application>`. When using Applications in any namespace, use the object identifier containing the Application namespace component per supported configuration. `payments` in the example is an Argo CD project, not implicitly a Kubernetes namespace.

### Group matching and object wildcards are two different things

```csv
g, org:payments:deployers, role:payments-deployer
p, role:payments-deployer, applications, sync, payments/*, allow
```

The group in the mapping must match the exact identity value under evaluation. Do not assume `policy.matchMode: glob` enables wildcards across every part of every `g` line. The RBAC model uses separate role relations and glob/regex functions for resource, action, and object fields in policies. [Official RBAC model](https://github.com/argoproj/argo-cd/blob/stable/assets/model.conf).

For example, `payments/*` is the policy's object scope. It does not mean group `org:payments:anything` is automatically mapped to the role. A capitalization difference, separator, or different group path can prevent the mapping from matching.

## 4. Mapping Using Global Roles

Global RBAC is stored in the `argocd-rbac-cm` ConfigMap in the installation's namespace. The example below illustrates two roles and one inheritance relation:

```yaml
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
    p, role:payments-reader, projects, get, payments, allow
    p, role:payments-reader, applications, get, payments/*, allow
    p, role:payments-deployer, applications, sync, payments/checkout-prod, allow
    g, role:payments-deployer, role:payments-reader
    g, org:payments:readers, role:payments-reader
    g, org:payments:deployers, role:payments-deployer
```

`role:authenticated` in the example has no rules granted, expressing a minimal baseline for illustration. This configuration must be merged with your installation's design; do not apply a stripped-down manifest to replace the entire running policy. When changing real configurations, keep other valid policies and a verified admin/recovery path.

From the example:

| Group | Key permissions |
|---|---|
| `org:payments:readers` | View the `payments` project and Applications within that project |
| `org:payments:deployers` | Inherits read permissions, adds sync specifically for `checkout-prod` |
| Unmapped groups | Receive no permissions from these two mappings; must still evaluate default and other policies |

The inheritance direction is:

```text
role:payments-deployer -> role:payments-reader
```

Do not invert the `g` line if you want deployers to be able to read. Readers do not automatically gain sync permissions just because deployers inherit from them.

Argo CD supports group mappings, local users, and role inheritance per RBAC configuration. Policies can be assembled from multiple matching keys in the ConfigMap, so you must read the effective config rather than just part of a template. [Argo CD: RBAC Configuration](https://argo-cd.readthedocs.io/en/stable/operator-manual/rbac/), [Sample RBAC ConfigMap](https://github.com/argoproj/argo-cd/blob/stable/docs/operator-manual/argocd-rbac-cm.yaml).

### When to use global roles?

Global roles fit when permissions are centrally managed, span multiple projects, or involve permissions outside a single project's application scope. However, "global" describes where the policy is defined, not a requirement that policies use system-wide wildcards. The example above defines global roles whose permissions only target the `payments` project and a single deployed Application.

Do not map an application team group to `role:admin` just to solve a missing view or sync permission on one object. A trustworthy-sounding group name does not replace specifying the required actions and scopes.

## 5. Mapping Using Roles in AppProject

An AppProject can hold its own roles and `groups` list. Relevant snippet of the `payments` project:

```yaml
apiVersion: argoproj.io/v1alpha1
kind: AppProject
metadata:
  name: payments
  namespace: argocd
spec:
  # sourceRepos, destinations, and resource policy managed per separate design
  roles:
    - name: reader
      description: "Read Applications in the payments project"
      groups:
        - org:payments:readers
      policies:
        - p, proj:payments:reader, applications, get, payments/*, allow
    - name: deployer
      description: "Read payments Applications and sync checkout-prod"
      groups:
        - org:payments:deployers
      policies:
        - p, proj:payments:deployer, applications, get, payments/*, allow
        - p, proj:payments:deployer, applications, sync, payments/checkout-prod, allow
```

This is an example snippet to add to a fully configured AppProject, not a complete deployment project. Inside a project role's policy, the subject must follow the form:

```text
proj:<project-name>:<role-name>
```

For role `deployer` in project `payments`, the subject is `proj:payments:deployer`, not `role:deployer` or just `deployer`. Argo CD builds runtime policies and associates groups with the corresponding role. [Argo CD: Project Roles](https://argo-cd.readthedocs.io/en/stable/user-guide/projects/#project-roles).

Conceptually, the deployers group has an equivalent link:

```csv
g, org:payments:deployers, proj:payments:deployer
```

You do not need to duplicate this line into the global ConfigMap when already using the project role's `groups` list to create that link. If intentionally configuring in multiple places, understand the aggregate permissions granted; avoid copying two designs and forgetting that both remain active.

### A project role does not narrow another global grant

If a user also belongs to a group granted sync on all Applications by global policy, a read-only project role does not make them read-only. A role named "reader" is not a permission ceiling. You must evaluate default policies, global mappings, project roles, and related sources together.

Similarly, an AppProject role does not grant Kubernetes Role/ClusterRole permissions to users. It governs operations through Argo CD. Controller operations on the target cluster continue to use the corresponding deployment credentials and permission mechanisms.

## 6. Multiple Groups and Effective Permissions

A single person may simultaneously belong to readers, deployers, and a general operations group. When investigating their permissions, do not stop at the group you just edited.

Example:

```text
groups:
- org:payments:readers
- org:payments:deployers
- org:platform:operators
```

If the operators group has broader permissions, removing the user from deployers is not enough to revoke the same action. You must enumerate all grant paths, not just direct role names.

| Permission source | What to check |
|---|---|
| Default policy | What baseline permissions does every authenticated principal receive? |
| Direct subject policy | Are there per-user/subject rules? |
| SSO groups | All group values present in the session |
| Role inheritance | Does the target role inherit permissions from another role? |
| AppProject roles | Is the group bound to a role in the project under review? |
| Policies merged from multiple parts | Are there rules in other keys/templates? |

### Default policy must be checked first

`policy.default` can grant permissions to logged-in users even without any individual group mapping. Permissions granted by the default policy cannot be assumed to be narrowed by a user-specific deny. Therefore, choose an appropriate baseline and grant additional permissions via groups. [Argo CD: Default Policy for Authenticated Users](https://argo-cd.readthedocs.io/en/stable/operator-manual/rbac/#default-policy-for-authenticated-users).

In standard policy decisions, a matching deny takes precedence per the documented model; however, do not treat a "general deny group" as a kill switch revoking every grant from every source without verifying an actual multi-group session on your running version. When revoking permissions, identify and remove the corresponding grant paths, check default, and verify effective permissions.

### Local account names and group claims can collide

If using both local accounts and SSO, a group/claim value matching a principal name mapped to a broad role can create unintended associations. Follow version guidance and use clear identity conventions; do not assume a string looking like a username can only appear as a username. Argo CD documentation explicitly highlights the risk of ambiguous group assignments. [Argo CD: Local Users/Accounts in RBAC](https://argo-cd.readthedocs.io/en/stable/operator-manual/rbac/#local-usersaccounts).

## 7. Local Practice: Testing Group-to-Role Mapping

The lab uses a local CSV policy, creates no real groups or users, needs no raw tokens, and applies no configuration to a shared installation. The goal is to verify the group → role → permission chain with both allow and deny cases.

You need an Argo CD CLI matching your version. Some versions of `admin settings` commands still initialize a Kubernetes client/config before reading a policy file; if a valid kubeconfig is required, use your existing lab config per version guidance. File-based checks do not require cluster write permissions.

### 7.1. Input policy

Save as `group-mapping-lab.csv` in a local lab directory:

```csv
p, role:payments-reader, applications, get, payments/*, allow
p, role:payments-deployer, applications, sync, payments/checkout-prod, allow
g, role:payments-deployer, role:payments-reader
g, org:payments:readers, role:payments-reader
g, org:payments:deployers, role:payments-deployer
```

There is no default grant in the file. The commands will pass an empty lab default role and disable built-in policies so results depend solely on the policy file being read.

Predictions:

| Subject passed to evaluator | Action/object | Expected |
|---|---|---|
| `org:payments:readers` | get `payments/checkout-prod` | Allow |
| `org:payments:readers` | sync `payments/checkout-prod` | Deny |
| `org:payments:deployers` | get `payments/checkout-prod` | Allow via inheritance |
| `org:payments:deployers` | sync `payments/checkout-prod` | Allow |
| `org:payments:deployers` | sync `payments/another-app` | Deny |
| `org:payments:deployers` | delete `payments/checkout-prod` | Deny |
| `org:other:deployers` | sync `payments/checkout-prod` | Deny |

Here the evaluator takes the group string directly as the subject. The result does not prove the IdP emits that group or that a real user holds that group in a session.

### 7.2. Validate syntax

```bash
argocd admin settings rbac validate --policy-file group-mapping-lab.csv
```

Validation checks policy syntax. It knows nothing about IdP organization structure, does not check whether the group exists, and does not prove `payments/checkout-prod` is a real Application. [Argo CD CLI: rbac validate](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_admin_settings_rbac_validate/).

### 7.3. Permission checks

```bash
argocd admin settings rbac can org:payments:readers get applications payments/checkout-prod \
  --policy-file group-mapping-lab.csv --default-role role:lab-empty \
  --use-builtin-policy=false

argocd admin settings rbac can org:payments:readers sync applications payments/checkout-prod \
  --policy-file group-mapping-lab.csv --default-role role:lab-empty \
  --use-builtin-policy=false

argocd admin settings rbac can org:payments:deployers get applications payments/checkout-prod \
  --policy-file group-mapping-lab.csv --default-role role:lab-empty \
  --use-builtin-policy=false

argocd admin settings rbac can org:payments:deployers sync applications payments/checkout-prod \
  --policy-file group-mapping-lab.csv --default-role role:lab-empty \
  --use-builtin-policy=false

argocd admin settings rbac can org:payments:deployers sync applications payments/another-app \
  --policy-file group-mapping-lab.csv --default-role role:lab-empty \
  --use-builtin-policy=false

argocd admin settings rbac can org:payments:deployers delete applications payments/checkout-prod \
  --policy-file group-mapping-lab.csv --default-role role:lab-empty \
  --use-builtin-policy=false
```

Argument order is subject, action, resource, and object. Compare `Yes`/`No` output against the table. Denied cases may return exit code 1 per CLI behavior; that is an expected negative test, not proof of a broken file. [Argo CD CLI: rbac can](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_admin_settings_rbac_can/).

Do not omit `--policy-file` in the lab and accidentally evaluate another cluster's policy. `--use-builtin-policy=false` only applies to the command's evaluator and does not alter built-in roles on any running installation.

### 7.4. Testing a mismatched group value

Try a differently cased value:

```bash
argocd admin settings rbac can org:Payments:deployers sync applications payments/checkout-prod \
  --policy-file group-mapping-lab.csv --default-role role:lab-empty \
  --use-builtin-policy=false
```

Expect it not to match the `org:payments:deployers` mapping. This exercise highlights why exact claim values must be inspected rather than retyping names from memory.

Next, test a group absent from the policy:

```bash
argocd admin settings rbac can org:other:deployers sync applications payments/checkout-prod \
  --policy-file group-mapping-lab.csv --default-role role:lab-empty \
  --use-builtin-policy=false
```

If baseline file results differ from expectations, re-read the file, default role, and evaluator flags before editing the policy. Do not add group/object wildcards just to make every case pass.

### 7.5. Proving policy changes do not create new groups

In the lab file, add a mapping:

```csv
g, org:payments:auditors, role:payments-reader
```

Validate and check `auditors` getting `payments/checkout-prod`. The evaluator result becomes allow. Yet no API in this lesson created `org:payments:auditors` in the IdP or assigned anyone to it. You only changed the authorization link, not the identity source.

Restore the file after the experiment and record results so the baseline is not confused with the expanded policy.

### 7.6. Limitations of local checks

Policy file tests do not prove that:

- Real users can log in.
- The `groups` claim reaches Argo CD via SSO.
- The server's RBAC `scopes` points to the right claim.
- Live AppProject roles are merged into runtime decisions.
- Every other group held by the user was considered in the test case.
- Actual syncs are allowed by windows, projects, and Kubernetes.

In particular, do not pass a raw AppProject YAML into `--policy-file` and assume the tool will construct full runtime project roles identically to the server. When testing actual project roles, use appropriate configs/evaluators or verify with a real session in a lab environment.

## 8. End-to-End Verification Using a Real Session

If an SSO lab environment and testable Applications are available, perform the following read-only steps. There is no need to sync or delete a real application just to test whether permissions exist.

### 8.1. Confirm server and session details

```bash
ARGO_CONTEXT=training-argocd

argocd account get-user-info --argocd-context "$ARGO_CONTEXT"
```

Compare the displayed principal and groups against your mappings. If a required custom claim does not appear in what the command outputs, ask an operator to check via supported observable mechanisms rather than assuming a claim definitely exists or is missing solely from a screen that does not display that field. [Argo CD CLI: get-user-info](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_account_get-user-info/).

CLI and UI can use different sessions. If the CLI is configured with an environment token, confirm the actual principal without printing the token into reports. Do not use an admin session to represent a member of a readers group.

### 8.2. Query permissions of the current principal

```bash
argocd account can-i get applications payments/checkout-prod \
  --argocd-context "$ARGO_CONTEXT"

argocd account can-i sync applications payments/checkout-prod \
  --argocd-context "$ARGO_CONTEXT"

argocd account can-i delete applications payments/checkout-prod \
  --argocd-context "$ARGO_CONTEXT"

argocd account can-i sync applications other-team/demo \
  --argocd-context "$ARGO_CONTEXT"
```

Expectations depend on actual groups and actual policies; do not assume everyone matches the lab table. Use a matrix defined by the permission owner: who is read-only, who syncs which specific app, and who must be denied deletion or cross-project operations. [Argo CD CLI: account can-i](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_account_can-i/).

Negative tests are crucial. Proving a deployer can sync one app is not enough to prove they cannot sync all other projects.

### 8.3. Separating RBAC permissions from deployment outcomes

`can-i sync` returning allow still does not guarantee a deployment operation will succeed. AppProjects still govern sources, destinations, and resource kinds; sync windows may block; target cluster credentials may lack API permissions.

Do not change group mappings when the real error is missing controller Kubernetes permissions or failed manifest rendering. Mapping is only one piece of the decision chain.

## 9. Operationalizing Mappings and Revoking Permissions

A change workflow can include:

1. **Lock down required permissions.** List actions/objects and operations that must be denied; avoid writing just "deployer group."
2. **Verify group source.** Is the group actually emitted as name, path, or ID; who can modify membership?
3. **Choose definition layer.** Global RBAC or AppProject role by management scope; is inheritance needed?
4. **Test policy beforehand.** Validate and run allow/deny tests on a file or isolated environment.
5. **Edit the owning source.** If RBAC/projects are managed in Git, avoid temporary manual edits that Git will overwrite.
6. **Verify a representative real session.** Inspect groups/identity and effective permissions, especially for users with multiple groups.
7. **Record ownership.** Who manages membership in the IdP, who manages Argo CD policies, and who reviews permissions periodically?

When revoking permissions, distinguish three actions:

| Change | Impact to check |
|---|---|
| Removing someone from an IdP group | Do current sessions/claims reflect it yet; what is the system's refresh/revocation mechanism? |
| Removing a group-to-role mapping | Has the effective policy updated; do other grant paths remain? |
| Removing an action from a role | Do other roles, default policy, or direct policies still grant that action? |

Do not assume every active session immediately changes groups just because the IdP membership list was edited. Conversely, do not assume permissions are permanently frozen in a token and policy edits must wait for token expiration to take effect. Check the session/token and policy-reloading behavior of your exact version.

Self-service groups, groups synced from another system, or multipurpose groups must be evaluated under their membership governance model. If membership determines deployment permissions, whoever manages membership also affects those deployment permissions.

## 10. Troubleshooting Unexpected Mapping Behavior

| Symptom | First question |
|---|---|
| SSO succeeds but no permissions | Did the group claim arrive; do RBAC `scopes` and mappings match? |
| Group visible in IdP but absent in session | Does the provider emit that claim; are there group limits/filters or another claim-fetch flow needed? |
| Local `can` allows but real session denies | Did the test use the exact group value, server policy, scopes, and runtime project roles? |
| Reader can still sync | Is there another group, global grant, default policy, or direct subject policy? |
| Deployer can read but syncing intended app is blocked | Is the policy object restricted to a single app as designed? |
| Project role not working | Is subject formatted `proj:<project>:<role>`, are groups exact, and is project name right? |
| CLI and UI differ | Different context/server/token/session or unrefreshed claims? |
| Mapping edit reverts | Which GitOps or configuration tool owns RBAC/projects? |
| Group rename broke permissions | Did the claim use display name instead of a stable ID, or did the IdP change group format? |

Evidence sheet:

```text
Argo CD server/version:
Principal and auth source:
Claim key used for groups:
Relevant group values permitted to record:
RBAC scopes:
Global mappings and role inheritance:
Project role if any:
Default policy:
Action/resource/object tested:
Expected vs. actual result:
```

Do not ask users to send raw tokens to fix a mapping. Also do not temporarily grant an admin role just to check if a group matched; scoped read/sync checks provide much clearer evidence.

## 11. What Mappings Do Not Do Automatically

- Do not create groups or memberships in the IdP.
- Do not create Kubernetes RoleBindings for logged-in users.
- Do not bypass AppProject source/destination/resource limits.
- Do not bypass sync windows or supply new cluster credentials.
- Do not turn a local account into an SSO account of the same name.
- Do not guarantee least privilege if broad default/global grants exist elsewhere.

A correct group mapping still needs properly scoped policies and an appropriately governed group source. Do not evaluate solely by whether a `g` line exists in a ConfigMap.

## 12. Self-Check

**1. A token has `groups: [org:payments:deployers]`, but no related mapping/policy exists. Can it sync automatically?**

No permissions arise from the group name alone. Existing policies and default permissions still govern.

**2. Does adding `scopes: '[groups]'` automatically tell the IdP to send `groups`?**

No. RBAC `scopes` determines what information is evaluated during authorization; requesting/emitting claims belongs to SSO flow and provider configuration.

**3. In project `payments`, does a role named `deployer` using subject `role:deployer` follow the project role pattern?**

No. The pattern is `proj:payments:deployer`.

**4. Does mapping a group to a read-only role restrict that person to read-only?**

Not necessarily. They may still hold permissions from other groups/roles/default; a read-only role does not revoke other grants.

**5. Does testing a CSV file with a group as subject prove a real user holds that group?**

No. It only proves the policy relationship for the input string. Real sessions and claims must be checked to complete the chain.

**6. Why test that cross-project access or `delete` actions are denied?**

Because allow tests only prove the intended grant path exists; negative tests verify the mapping does not unintentionally broaden scope.

Group mappings are reliable when claim values are verified, roles have clear permissions, object scopes are constrained, and results are tested with both policy tests and real sessions. Effective permissions must be viewed across all grant sources for a principal, not just the mapping line you just added.