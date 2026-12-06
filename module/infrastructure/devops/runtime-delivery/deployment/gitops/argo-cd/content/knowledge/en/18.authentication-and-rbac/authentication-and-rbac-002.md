# Managing Local Accounts and Tokens for Automation

## Objectives and Context

A pipeline may need to request Argo CD to sync an Application after a Git change is approved. The pipeline needs a clear identity, permissions scoped to the task, and a credential with a manageable lifecycle. Using personal login sessions or an admin account for every job makes accountability and permission revocation difficult.

This lesson belongs to the Authentication and RBAC section of DEVOPS_ARGO_CD. You will create a local account for automation, grant least-privilege permissions, issue a token with an expiration, use the token in a CI environment, rotate it, and verify revocation.

End-to-end scenario:

~~~text
Account: svc-ci-sync-lab
Purpose: read and sync only Application gitops-lab/automation-demo
Not needed: editing source/destination, creating projects, managing cluster entries
Credential: API token with a dedicated ID and defined expiration
~~~

The configuration examples and operations are hands-on lab instructions. This lesson does not require generating real tokens in chat or including token values in reports.

## 1. Distinguishing Account, Capability, RBAC, and Token

| Component | Example | Role |
| --- | --- | --- |
| Local account | `svc-ci-sync-lab` | Identity existing in Argo CD configuration |
| Capability | `apiKey`, `login` | Enables the corresponding authentication/credential management mode |
| RBAC | get/sync on one Application | Defines actions the identity is allowed to perform |
| API token | Bearer credential string | Used to prove identity when calling the API |
| AppProject | `gitops-lab` | Restricts Application sources, destinations, and resources |
| Git/Kubernetes credentials | Git token, ServiceAccount/IAM | Used by Argo CD when accessing sources or target clusters |

An Argo CD API token is not the pipeline's Git credential, not the controller's Kubernetes token, and does not contain the desired state to be deployed.

An account with `apiKey` is not automatically allowed to sync every application. A token that authenticates successfully can still be blocked by RBAC or an AppProject in subsequent operations.

### 1.1. What needs are local accounts suited for?

Argo CD supports local accounts for narrowly scoped automation or small teams. Local accounts do not provide full identity governance features like an SSO system; usernames have a 32-character length limit.

Accounts are declared in `argocd-cm`. The `apiKey` capability enables issuing API tokens; `login` supports password login. Each account still needs an appropriate RBAC policy, otherwise it receives permissions from `policy.default`. [Argo CD Local Users/Accounts](https://argo-cd.readthedocs.io/en/stable/operator-manual/user-management/#local-usersaccounts).

### 1.2. Different tokens of the same account do not automatically have different permissions

Two tokens for `svc-ci-sync-lab` can have different IDs, issuance times, and expirations, yet still represent the same account. They are subject to that account's effective permissions.

Do not use a token ID like `prod-token` or `read-only-token` to infer that the token is restricted separately. If two tasks require different permission scopes, design separate identities or appropriate token/project role mechanisms instead of just renaming the ID.

RBAC changes can affect existing valid tokens of an account. Do not treat permissions at issuance time as a frozen privilege set baked into the token.

## 2. Declaring an Automation Account

Merge the following into the existing `argocd-cm` configuration:

~~~yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: argocd-cm
  namespace: argocd
  labels:
    app.kubernetes.io/name: argocd-cm
    app.kubernetes.io/part-of: argocd
data:
  accounts.svc-ci-sync-lab: apiKey
  accounts.svc-ci-sync-lab.enabled: "true"
~~~

The example only grants `apiKey` because the task does not require password login. There is no need to add `login` just for a pipeline to use an API token.

This is a configuration snippet to merge, not a replacement for the entire ConfigMap containing SSO, URL, or resource customizations. If Argo CD is managed by Git/Helm/Kustomize, edit the owning source so the configuration is not reverted.

### 2.1. Capabilities are not application administration permissions

Compare:

~~~yaml
accounts.human-lab: login
accounts.svc-ci-sync-lab: apiKey
accounts.operator-lab: apiKey, login
~~~

These lines determine each account's capabilities. Application create, update, sync, and delete permissions must still be granted via RBAC.

An `apiKey` account does not need a password just to authenticate tokens. For accounts with `login`, manage passwords through the corresponding account command/workflow; do not put plaintext passwords in the ConfigMap.

### 2.2. Enabling, disabling, and deleting are different decisions

| Operation | Meaning |
| --- | --- |
| `accounts.<name>.enabled: "false"` | Disables the account once the server evaluates the new configuration |
| Removing `apiKey` capability | Changes the account's ability to use API tokens |
| Deleting a token by ID | Revokes a specific credential from the token list |
| Removing account declaration | Deletes the configured identity; related metadata/credentials must be cleaned up per procedure |
| Removing account RBAC | Changes effective permissions; does not mean tokens are revoked |

Do not treat disabling and re-enabling an account as rotation. If token metadata still exists, re-enabling can allow unexpired tokens to be accepted again. When the goal is revocation, handle the token itself and verify that goal directly.

## 3. Granting Task-Scoped Permissions

### 3.1. Example: get and sync only one Application

Merge into `argocd-rbac-cm`:

~~~yaml
data:
  policy.svc-ci-sync-lab.csv: |
    p, svc-ci-sync-lab, applications, get, gitops-lab/automation-demo, allow
    p, svc-ci-sync-lab, applications, sync, gitops-lab/automation-demo, allow
~~~

This is a policy assigned directly to the local account. If the environment uses `policy.csv` as the single source, merge these lines into the managed configuration.

You do not need to grant `applications, *`, `projects, *`, or `clusters, *` to perform the defined get/sync task. If the pipeline also needs to create Applications or edit sources, describe that task separately and grant corresponding permissions after evaluation.

In environments allowing Applications in namespaces other than the control plane, the RBAC object format may include the Application namespace. Do not blindly apply `project/app` to every configuration.

### 3.2. Checking default permissions and other policies

An account receives permissions from the entire effective RBAC configuration. If `policy.default` or another policy already grants broad permissions, the two narrow lines above will not narrow the account as intended.

Check:

- `policy.default` and the default role.
- Merged policy files/fields.
- Direct account policies.
- Relevant role/group mappings.
- Permissions on `accounts`, projects, repositories, and cluster entries.
- Direct Kubernetes permissions of the runner if the runner also has a kubeconfig.

Permissions from the default policy have specific semantics; do not rely on an extra deny rule to assume all permissions granted from default have been reduced. [Argo CD RBAC Configuration](https://argo-cd.readthedocs.io/en/stable/operator-manual/rbac/).

### 3.3. Avoiding ambiguity between local account names and SSO groups

A local account name can collide with an SSO claim/group value. In particular, a mapping like `g, <name>, <role>` can make a role's scope broader than the administrator intended.

Choose a distinct naming convention for automation and inspect active claims. RBAC documentation recommends direct policies for local users in ambiguous situations rather than attaching a privileged role by a collision-prone name. [RBAC Local Users/Accounts](https://argo-cd.readthedocs.io/en/stable/operator-manual/rbac/#local-usersaccounts).

### 3.4. Sync is an operational permission with impact

The sync permission can apply the current desired state, run hooks, or participate in cleanup depending on Application configuration. An account does not need Application `delete` permission for a sync with prune/hooks to cause resource deletion.

Therefore, the Git source, AppProject, and Application sync settings must still be governed. "A sync-only token" does not mean the token only performs read operations.

## 4. Issuing a Token with Expiration and Dedicated ID

### 4.1. Inspecting the account with an administrative identity

In an administrative session without any CI token loaded into environment variables:

~~~powershell
argocd account get --account svc-ci-sync-lab --argocd-context bootstrap-admin
if ($LASTEXITCODE -ne 0) { throw 'Failed to read automation account' }
~~~

`bootstrap-admin` is an Argo CD context with permissions to manage lab accounts. Read enabled/capability status and existing token metadata.

Do not assume `account list` for a given user returns every account in the instance; output also depends on account read permissions.

### 4.2. Capturing the token without printing its value

PowerShell example for issuing a lab token:

~~~powershell
$tokenIdV1 = 'lab-sync-' + [Guid]::NewGuid().ToString('N')

$tokenOutputV1 = argocd account generate-token --account svc-ci-sync-lab --expires-in 1h --id $tokenIdV1 --argocd-context bootstrap-admin
$tokenCreateExitCode = $LASTEXITCODE

if ($tokenCreateExitCode -ne 0) { throw 'Token issuance failed' }

$tokenV1 = ($tokenOutputV1 -join '').Trim()
if ([string]::IsNullOrEmpty($tokenV1)) { throw 'No token received' }
~~~

Do not type `$tokenV1` to view the value, do not pass it to `Write-Output`, and do not save it to artifacts/logs. The next step is transferring it to the CI secret store or a controlled lab client session.

The `--expires-in` flag sets the expiration. If omitted, the current CLI default is `0s`, meaning no expiration. `--id` sets a token identifier; when omitted, the CLI/server generates an appropriate value. [argocd account generate-token](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_account_generate-token/).

`1h` is a choice for the lab, not a universal lifetime for every pipeline. Choose lifetimes based on job duration, re-issuance capability, and rotation workflows.

### 4.3. ID is administrative metadata; token is a secret

Records can log:

~~~text
Account: svc-ci-sync-lab
Token ID: lab-sync-<unique value>
Purpose: sync automation-demo in lab
Owner: CI operations team
Storage location: pipeline secret reference
Issued/expires at: ...
Rotation/revocation date: ...
~~~

Do not record the full JWT string in logs or inventories. The token ID is for inventory and revocation; it does not replace the bearer token during authentication.

Use a new ID for every issuance, even after an old token has been revoked. Do not reuse a fixed ID like `ci-token` across generations and assume new metadata cleanly distinguishes old credentials.

### 4.4. Do not accidentally issue a token for the logged-in account

If `--account` is omitted, the CLI creates a token for the current account. In an admin session, this can unintentionally issue a high-privilege token.

Explicitly specify the account in issuance and revocation commands. Cross-check metadata with `account get` after issuance without needing to decode or paste the token onto a website to tell which workflow it belongs to.

## 5. Using the Token in CI

### 5.1. Separating credentials from source and logs

The CI secret store injects the token into `ARGOCD_AUTH_TOKEN` at runtime. The server is configured separately, for example:

~~~text
ARGOCD_SERVER=argocd.lab.example.com
ARGOCD_AUTH_TOKEN=<injected by CI from secret store>
~~~

Protect the variable from debug output and keep secrets out of logs, caches, artifacts, URLs, or commands containing literal tokens. Environment variables are still sensitive credentials inside a runner, so do not share that secret scope with untrusted jobs/branches.

An Argo CD token is not something a pipeline needs to commit into Git for Argo CD to read manifests. Git and the Argo CD API are two separate authentication paths.

### 5.2. The runner must use the exact token under test

Use a runner/client session isolated from administrative sessions, without unintended admin contexts or admin kubeconfigs.

For the lab, you can pick a fresh client config file to avoid using stored credentials:

~~~powershell
$ciClientConfig = Join-Path ([System.IO.Path]::GetTempPath()) ('argocd-ci-' + [Guid]::NewGuid().ToString('N') + '.yaml')
$ciServer = 'argocd.lab.example.com'

if ([string]::IsNullOrEmpty($env:ARGOCD_AUTH_TOKEN)) {
    throw 'CI has not received token from secret store'
}

$clientArgs = @('--server', $ciServer, '--config', $ciClientConfig)
~~~

Subsequent commands use `@clientArgs` and the token from the environment variable. Do not use `--core` in this lesson: that mode uses the direct Kubernetes path and does not verify Argo CD API tokens.

If the server sits behind a proxy requiring gRPC-Web, configure the transport appropriate for the system. Configure CA/trust properly; do not disable TLS verification by default to fix connection errors.

### 5.3. Script performing the exact task

~~~powershell
argocd app get automation-demo @clientArgs
$getExitCode = $LASTEXITCODE
if ($getExitCode -ne 0) { throw 'Failed to read Application with CI identity' }

argocd app sync automation-demo --prune=false --dry-run=false @clientArgs
$syncExitCode = $LASTEXITCODE
if ($syncExitCode -ne 0) { throw 'Sync failed; inspect operation and specific error' }
~~~

This is an example for a lab Application with governed source/destination. If waiting for sync/health status is needed, add a wait step with appropriate conditions and verify the actual revision/operation.

`--prune=false` only expresses the prune choice for that sync run. It does not automatically disable hooks or every deletion mechanism in the Application; the lab avoids hooks/recreate to keep scope clear.

If you only want Argo CD to auto-sync after Git changes, the pipeline may only need Git update permissions and not need to call the sync API at all. When a task does not need an Argo CD token, do not create one simply because it is a deployment pipeline.

### 5.4. Revoking a token does not stop an already accepted operation

Tokens authenticate API requests. A sync operation already accepted by the server has its own lifecycle on the controller.

After revocation, the controller continuing an already started operation does not prove the old token is still accepted by the API. If an operation needs to be terminated, that is a separate operational action handled within appropriate scope and permissions.

## 6. Token Lifecycle: Issue, Use, Rotate, Revoke

~~~mermaid
flowchart LR
    A[Create account and RBAC] --> B[Issue V1 token with expiry and ID]
    B --> C[Load into CI secret store]
    C --> D[Verify task and scope]
    D --> E[Issue V2 token, new ID]
    E --> F[Switch jobs to V2]
    F --> G[Revoke V1]
    G --> H[Verify V1 rejected, V2 works]
    H --> E
~~~

### 6.1. Controlled overlap during rotation

A sequence:

1. Identify all pipelines using token V1.
2. Issue V2 with a new ID and appropriate expiration.
3. Load V2 into the secret store and run a canary/verification job.
4. Confirm identity, get/sync permissions, and new outcome.
5. Switch all consumers to V2.
6. Revoke V1 by ID.
7. Verify V1 can no longer authenticate while V2 still works.
8. Update inventory and the next rotation date.

Two tokens can coexist briefly to transition consumers. Do not leave V1 active indefinitely just because the V2 job succeeded.

### 6.2. Revoking by ID

In a separate administrative session:

~~~powershell
argocd account delete-token --account svc-ci-sync-lab TOKEN_ID_TO_REVOKE --argocd-context bootstrap-admin
if ($LASTEXITCODE -ne 0) { throw 'Token revocation request failed' }

argocd account get --account svc-ci-sync-lab --argocd-context bootstrap-admin
if ($LASTEXITCODE -ne 0) { throw 'Failed to verify metadata after revocation' }
~~~

Substitute the saved ID; do not pass the JWT string as the ID argument. Read the response to ensure the operation ran; a canceled confirmation prompt is not a successful revocation. [argocd account delete-token](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_account_delete-token/).

Then, from an isolated client loaded only with V1, send a new request that previously succeeded. Inspect the appropriate authentication/token error. From a client loaded only with V2, re-verify the valid task.

Do not use results from a job that might fall back to an admin context, another credential, or `--core` as proof of revocation.

### 6.3. Why can the server reject an unexpired token?

Referenced local token validation code also checks account enabled status, capabilities, token ID in metadata, and password changes. Expiration is one condition, not the only one. [Local token verification code](https://github.com/argoproj/argo-cd/blob/master/util/session/sessionmanager.go).

Implications:

- A token with a valid signature and unexpired timestamp may still have been revoked.
- A disabled account does not need to wait for token expiration to take effect once the server observes the config.
- Changing an account's password can invalidate previously issued tokens via the password modification time mechanism.
- Disabling/re-enabling an account does not automatically clear the old token list.
- Token IDs should not be reused for a new credential generation.

In multi-replica setups, verify configuration/metadata synchronization and fresh request outcomes, rather than reading one admin response and assuming all clients are checked.

### 6.4. Understanding an account's self-management of tokens

In referenced account API code, a local account has a permission check path for itself; issuing/deleting tokens also checks capabilities and metadata. Therefore, you should not promise that "not granting `accounts, update` via RBAC guarantees an `apiKey` account cannot manage its own tokens." [Account token API code](https://github.com/argoproj/argo-cd/blob/master/server/account/account.go).

When evaluating automation tokens, treat the credential as a sensitive identity with a managed lifecycle, not merely a string with an expiry. If exposure is suspected, inventory unexpected new tokens as well and use appropriate disable/revocation mechanisms.

This lesson does not use self-issuance of tokens as a needed permission for sync jobs; this section helps avoid false conclusions about capability boundaries.

## 7. Lab: Scoped Account and Two Token Generations

### 7.1. Lab preparation

Requirements:

| Component | Example |
| --- | --- |
| Automation account | `svc-ci-sync-lab` |
| Project | `gitops-lab` |
| Permitted Application | `automation-demo` |
| Out-of-scope test Application | `other-demo` |
| Workload namespace | `automation-token-lab` |
| Argo CD admin context | `bootstrap-admin` |
| CI client server | `argocd.lab.example.com` |

Administrators prepare the project/source/destination and two lab ConfigMap Applications with controlled content. No hooks, auto-sync, or real data.

The lab's default RBAC must be understood and must not automatically grant out-of-scope sync permissions. If the default role grants broad read access, note that when interpreting out-of-scope read tests; do not alter shared system-wide RBAC just to force lab results.

### 7.2. Creating account, policy, and live checks

Merge the `apiKey` account configuration and the two Application-specific get/sync policies from sections 2 and 3. Read back the account via API using an administrative identity.

Verify the declarative source is not reverted by another controller. The account does not need `login` or a CI password to use API tokens.

The admin account only serves setup and lab credential issuance steps. The pipeline uses its dedicated account token.

### 7.3. Issuing V1 and loading into an isolated client

Issue V1 with the capture command in section 4, keeping the ID and token in an appropriate secret management channel. In a separate lab client session, load V1 as `ARGOCD_AUTH_TOKEN` without echoing the value.

Use the server and fresh client config as in section 5. Check:

~~~powershell
argocd account get --account svc-ci-sync-lab @clientArgs
if ($LASTEXITCODE -ne 0) { throw 'Token failed to authenticate the expected account' }

argocd account can-i get applications gitops-lab/automation-demo @clientArgs
argocd account can-i sync applications gitops-lab/automation-demo @clientArgs
argocd account can-i sync applications gitops-lab/other-demo @clientArgs
argocd account can-i delete applications gitops-lab/automation-demo @clientArgs
argocd account can-i update projects gitops-lab @clientArgs
~~~

Read each yes/no answer per question. Do not treat the exit code of a single `can-i` command as the entire permission matrix.

Expected per lab design:

| Operation | Result |
| --- | --- |
| Get automation-demo | Allow |
| Sync automation-demo | Allow |
| Sync other-demo | Deny |
| Delete automation-demo | Deny |
| Update AppProject | Deny |

This is an Argo CD API RBAC check. The AppProject must still allow the Application's source/destination/resources for sync to succeed.

### 7.4. Performing a ConfigMap update using token V1

Manifest managed by Application `automation-demo`, for example:

~~~yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: automation-token-marker
  namespace: automation-token-lab
data:
  generation: v1-check
~~~

An administrator or authorized actor updates Git/revision per the lab model. The client using V1 only calls get/sync on the allowed Application:

~~~powershell
argocd app get automation-demo @clientArgs
if ($LASTEXITCODE -ne 0) { throw 'V1 failed to read permitted Application' }

argocd app sync automation-demo --prune=false --dry-run=false @clientArgs
if ($LASTEXITCODE -ne 0) { throw 'V1 failed to sync permitted Application' }
~~~

Read the target ConfigMap using the prepared verification channel, confirming `generation: v1-check` and the corresponding revision/operation.

Do not attempt to sync or delete real out-of-scope resources just to prove denial. The `can-i` checks and controlled lab operations suffice for the lesson's objective.

### 7.5. Issuing V2, switching consumer, and revoking V1

In a separate administrative session, issue V2 with a different ID:

~~~powershell
$tokenIdV2 = 'lab-sync-' + [Guid]::NewGuid().ToString('N')
$tokenOutputV2 = argocd account generate-token --account svc-ci-sync-lab --expires-in 1h --id $tokenIdV2 --argocd-context bootstrap-admin
$tokenV2ExitCode = $LASTEXITCODE
if ($tokenV2ExitCode -ne 0) { throw 'Failed to issue V2' }

$tokenV2 = ($tokenOutputV2 -join '').Trim()
if ([string]::IsNullOrEmpty($tokenV2)) { throw 'V2 is empty' }
~~~

Load V2 into the secret store/fresh client, confirming it reads the account and permitted Application. Once the consumer has switched, revoke V1's ID from the administrative session.

Do not let the CI session's `ARGOCD_AUTH_TOKEN` accidentally override the identity intended for the administrative session. Use an isolated session with verified credentials.

### 7.6. Proving revocation took effect

From an isolated client using only V1, retry an account read request that previously succeeded:

~~~powershell
argocd account get --account svc-ci-sync-lab @clientArgs
$oldTokenReadExitCode = $LASTEXITCODE
if ($oldTokenReadExitCode -eq 0) {
    throw 'V1 client still reads account; check actual token used and revocation status'
}
~~~

Inspect the error to confirm authentication/token rejection rather than a DNS/TLS failure. Do not print the token to prove "it was the right value"; rely on the defined secret injection and isolated client config.

From a client using only V2, reading the account must succeed. Then update the lab ConfigMap in Git to `generation: v2-check` and sync the right revision with V2 to prove the new consumer works.

Evidence to retain:

- V1 ID is no longer present in active metadata per administrative check.
- Fresh requests using V1 are rejected due to token/authentication.
- V2 authenticates the right account and performs the right task.
- Out-of-scope policies remain blocked.
- Consumer secret has switched; no jobs remain on V1 per inventory.
- No bearer tokens appear in logs/reports.

### 7.7. Cleaning up lab credentials

Revoke remaining tokens issued for the lab. If the account is no longer needed, disable/delete the account and clean up RBAC/metadata in the managed source.

Do not leave a non-expiring token around "for trying again next time." Do not delete the entire `argocd-secret` to clean up one account: that Secret holds other sensitive system configuration.

Clean up the lab ConfigMap/Application/namespace according to the defined resource lifecycle; revoking tokens does not automatically delete workloads.

## 8. Managing Local Accounts with Login

The automation account in this lesson only needs `apiKey`. If there are local accounts for human operators:

1. Grant `login` only when needed.
2. Set/change passwords via administrative account procedures.
3. Grant RBAC according to responsibilities.
4. Record owner, purpose, and review schedule.
5. Account for password change impacts on existing tokens/sessions.
6. Use SSO when groups, identity governance, and proper user lifecycles are needed.

When an admin sets a password for another account, the "current password" in the workflow is the password of the executing administrative identity per CLI/API mechanics, not a nonexistent old password of the new account.

Do not embed real passwords in command examples saved to history or documentation. Prefer environment secret input/management flows and check version-specific help.

Only disable the built-in admin after an alternative administrative path is verified and a recovery procedure exists. Creating one narrow sync account does not replace all instance administration needs.

## 9. Choosing the Right Automation Mechanism

| Mechanism | When to consider |
| --- | --- |
| Local account API token | Machine identity with clear RBAC and issuance/rotation/revocation process |
| AppProject role token | Tasks tied to a single project and that project's role policies |
| OIDC/workload identity per environment capability | CI provides short-lived identities integrable with the version/system |
| Kubernetes direct/core mode | A different auth and permission path; requires separate Kubernetes governance |

This lesson focuses on local accounts and does not assume every pipeline must use static tokens. Other mechanisms have their own configuration, supported versions, and revocation models.

If choosing a project role token, use the corresponding project role token management commands; do not run `account delete-token` expecting it to revoke all token types.

## 10. Layered Diagnostics

| Symptom | First check |
| --- | --- |
| Token generation fails | Right account, has `apiKey`, caller authorized to manage that account |
| Token created for wrong account | Was `--account` omitted, falling back to current identity? |
| Token can read but sync gets permission denied | RBAC object/action, default policy, and Application's project |
| Can sync out-of-scope Application | Aggregate account permissions, default role, merged policies, and SSO mappings |
| Token expired | Expiry and system clock; issuance/rotation workflow, not widening permissions to fix |
| Token unexpired but rejected | Revoked ID, account enabled/capability, password modification time, right instance/issuer |
| Job still runs after revocation | Which credential is the job using, is there admin/core fallback, was operation accepted pre-revoke? |
| Disable then enable account, old token still works | Token metadata not revoked and token still meets validity checks |
| Account missing from list | Caller's account `get` permissions or config not yet observed |
| Pipeline fails after rotation | Consumer/secret version, token ID/expiry, server/context, and cutover timing |
| TLS/transport error | Trust, endpoint, proxy/gRPC-Web; distinguish from authentication/RBAC |

Do not fix RBAC errors by enabling `admin` or adding wildcard permissions before identifying which object/action is missing. Do not fix TLS errors by issuing more tokens; they belong to different layers.

## 11. Responding to Suspected Token Exposure

A sequence to adapt to the actual incident:

1. Identify the account, token ID if known, and all consumers.
2. Disable the account or revoke relevant tokens per required containment scope.
3. Inventory unexpected tokens; do not inspect only the known ID.
4. Review audit/logs for accepted requests and operations.
5. Check changes to RBAC, Applications, sources/destinations, and resources the account could affect.
6. Issue a new credential with a new ID via a secured secret channel.
7. Verify the old credential is rejected and the new consumer works properly.
8. Fix the leak vector in logs, artifacts, source, or runners.

Revocation does not roll back changes already executed. Remaining resources and operations must be assessed separately within the scope of permissions the credential held.

## 12. Self-Check and Completion Criteria

**Does `apiKey` allow syncing every Application?**

No. Capabilities and RBAC are distinct; AppProjects also enforce source/destination/resource checks.

**Does naming a token ID `read-only` make the token read-only?**

No. The ID is administrative metadata. Permissions come from the account and effective policies.

**Does omitting `--expires-in` cause the token to expire soon automatically?**

Per referenced CLI behavior, the default is no expiration. Set explicit expirations and manage rotation clearly.

**Is deleting the token from the CI secret store sufficient to revoke it in Argo CD?**

Not yet. You must revoke by ID in Argo CD and verify new requests with the old token are rejected.

**Does disabling and re-enabling an account guarantee old tokens are permanently invalid?**

No. You must inspect token metadata, expiration, and verification conditions. Disabling is not an automatic token deletion operation.

**Does a job continuing to sync after revocation prove the old token still works?**

No. The operation may have been accepted by the server earlier, or the job may be using another credential. Verify via a new request from a client loaded only with the token under test.

**Does withholding `accounts/update` guarantee an account cannot manage its own tokens?**

You should not assume so. Local accounts have a self-permission check path in the referenced API; understand capabilities and version behavior.

You have completed the lesson when you can provide secret-free evidence showing:

- The automation account has a clear purpose, owner, and appropriate capability.
- RBAC get/sync works for the target Application and out-of-scope cases are tested.
- Default policies and merged permissions have been reviewed.
- Tokens have unique IDs, expirations, and tracked secret references.
- The runner genuinely uses the intended token, isolated from administrative credentials.
- A lab update is performed at the expected revision using the token.
- V1 → V2 rotation includes canary results and verified V1 revocation.
- Unexpected metadata/tokens are controlled; lab accounts/tokens are cleaned up upon completion.

Automation identities have operational value when both permissions and credential lifecycles are clear. Tokens authenticate Argo CD API calls; managed Git sources, AppProjects, and practical operation verification continue to govern how applications are delivered.