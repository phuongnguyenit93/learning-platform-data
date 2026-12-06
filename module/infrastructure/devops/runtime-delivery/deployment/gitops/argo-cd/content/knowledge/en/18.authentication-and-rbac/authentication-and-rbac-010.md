# Rotating Tokens, Revoking Permissions, and Retaining Access Evidence

Creating a new token does not invalidate an old token. Removing a secret from a CI variable does not revoke the credential on the server. Removing a policy line may remove one specific permission, yet that identity may still retain other permissions.

A complete workflow must manage **credentials**, **effective permissions**, and **verification evidence**. Operators must know which tokens are active, who owns them, when they need replacement, and how to prove an old access path was closed while valid workflows continue working.

This lesson belongs to the **Authentication and RBAC** chapter of module **DEVOPS_ARGO_CD**, focusing on Argo CD access tokens, revoking permissions at the proper layer, and keeping records sufficient to correlate with real GitOps behavior.

## 1. Distinguish Credential Rotation from Permission Revocation

| Action | Question resolved | What remains unresolved |
|---|---|---|
| Create new token | Which replacement credential exists? | Has the old token been revoked? |
| Update CI secret | Which value will workflows read? | Have all runners/caches stopped using the old version? |
| Revoke token | Is a specific credential still accepted by the server? | What permissions do other tokens of the same principal hold? |
| Edit role/policy | Which actions/objects can the principal perform? | Have active credentials or open sessions been handled? |
| Remove group membership | Does the user still receive permissions via that group? | By what mechanism do old claims/sessions update? |
| Logout | How is the login session/config ended on that path? | Have all sessions, tokens, and upstream systems been revoked? |

If you need both credential replacement and permission reduction, record two separate goals. Verification must then prove both that the new token works for retained permissions and that out-of-scope requests are denied.

### An ambiguous conclusion invites oversights

"Rotation complete" should be broken down into concrete states:

```text
New credential issued and delivered to the right consumer.
New consumer runs successfully using that credential.
Old credential revoked and retries no longer work.
Final effective permissions match requirements.
Evidence contains no bearer tokens and is reproducible.
```

## 2. Inventory Token Types and Issuance Locations

| Type | Primary lifecycle management point | What to record |
|---|---|---|
| Project role token | Project/role and Argo CD token mechanism | Project, role, ID/issued-at/expiry, and consumer |
| Local account API token | Argo CD local account | Account, token ID/expiry, policy, and consumer |
| SSO/OIDC/Dex session | IdP, sessions/tokens, and Argo CD handling per config | Issuer, subject/groups, lifetime, and logout/revocation path |
| Credential Argo CD uses toward clusters | Cluster identity/secret/IAM per option | Execution identity and Kubernetes scope |
| Git/Helm registry credential | Source system and corresponding secret | Source, owner, and provisioning path |

This lesson focuses on the first three rows. Do not run a project-token revocation command and assume the controller's Kubernetes or Git credentials were also rotated.

### Do not confuse OIDC client secrets with user sessions

A client secret enables a client to perform the appropriate protocol exchange with the IdP. It differs from a user's bearer token or a project role token.

Rotating a client secret requires coordinating IdP registration and Argo CD/Dex secrets/config. It is not by default a way to revoke a specific CI token or a single user session.

## 3. Keep a Credential Registry Containing Only Necessary Metadata

A useful record:

```text
Internal credential code:
Argo CD instance/endpoint:
Credential type:
Project/role or account:
ID and issued-at per actual metadata:
Expiry:
Business owner and operational owner:
Pipeline/job/consumer:
Secret store path and reference version:
Required action/object scope:
Last verification date:
Replacement credential and revocation status:
```

Do not store token strings in this registry. Do not paste truncated characters of a token to identify credentials in tickets; use ID/metadata or the secret store's reference identifier.

### Token and subject are not the same identifier

Multiple project tokens can belong to the same role and thus share the same role subject. A log recording only subject cannot necessarily tell an old token apart from a new one.

To trace consumers, combine credential metadata, secret version, CI run ID, and request timestamps. If the system does not log token ID per request, state that limitation rather than claiming you traced individual tokens from logs.

### Role permissions are mutable state

Project tokens use the corresponding role's policies; changing policies can alter permissions of still-valid tokens. They are not immutable snapshots of permissions at issuance time. [Project Roles and Tokens](https://argo-cd.readthedocs.io/en/stable/user-guide/projects/#project-roles).

Therefore, when widening a role, inventory living tokens of that role. When narrowing, verify consumers continue functioning with remaining permissions.

## 4. Choose Lifetimes Alongside Re-Issuance Capability

Expiring tokens limit how long a credential persists without review. However, lifetimes only work operationally when a valid re-issuance path and owner tracking exist.

| Workflow | Considerations |
|---|---|
| Frequently running job | Automatically fetch/issue credentials per design, lifetime matched to run window |
| Monthly job | Do not wait until runtime to discover the token expired |
| Temporary integration | Short lifetime tied to the work and revoke upon completion |
| Human user accounts | Use appropriate SSO/session mechanisms rather than a shared long-lived token |

Do not pick one uniform expiration number for every consumer without considering run cadence, re-issuance method, and failure impact.

### Project role token

Example syntax for creating an expiring token:

```bash
argocd proj role create-token catalog-staging ci-catalog --expires-in 24h --token-only
```

Output is a sensitive credential. In real workflows, pass it into a managed secret store and keep stdout out of shared logs. [argocd proj role create-token](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_proj_role_create-token/).

### Local account API token

Example:

```bash
argocd account generate-token --account ci-catalog --expires-in 24h
```

The account and policies must be prepared first; generating a token does not automatically turn an account into a single-app scoped role. The CLI supports expiration and ID options depending on version. [argocd account generate-token](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_account_generate-token/).

### Short-lived tokens do not grant self-renewal

A pipeline holding a read-only token does not by default hold permission to issue replacement tokens. Design a separate re-issuance path, or choose another platform-supported integrated identity option where appropriate.

Do not solve re-issuance by giving every CI token project/account admin permissions.

## 5. Rotation Sequence with a Clear Overlap Window

```mermaid
flowchart LR
    A[Inventory T0 and consumers] --> B[Issue scoped T1]
    B --> C[Verify T1]
    C --> D[Update secret and run new consumer]
    D --> E[Revoke T0]
    E --> F[Verify T1 succeeds, T0 blocked]
    F --> G[Close record and handle old version]
```

T0 is the active credential; T1 is the replacement. In scheduled rotation, an overlap window may be deliberately designed to transition consumers. Document the duration/scope and criteria for closing that window.

### Verify T1 before cutting T0

Use a harmless read request against an object the workflow is allowed to access, then check required actions/objects with permission queries. If runtime operation testing is required, use a reviewed scope.

A token that logs in yet fails to read the right app does not meet consumer needs. A new token that accidentally holds broader permissions than T0 also fails the scope-preserving rotation goal.

### Consumer updates must trigger a fresh use

An already-running job may still hold the old value in its environment. Updating the secret store does not prove that process reloaded the secret.

Verify via a fresh run or a defined reload mechanism. Record CI run ID, secret version, and endpoint; do not print the token value to logs to prove it is new.

### Credential exposure incidents follow urgency over routine

If a token is exposed or unintended access occurs, plans may require immediate revocation before completing transition. Lock down blast radius and service recovery path according to the live situation.

Do not prolong the life of a suspected compromised credential just to keep a tidy scheduled rotation sequence.

## 6. Revoking the Right Credential with the Right Mechanism

### Project role token

CLI syntax described in documentation:

```text
argocd proj role delete-token PROJECT ROLE-NAME ISSUED-AT
```

Inspect metadata for the exact token and provide the argument required by your CLI version. Do not replace `issued-at` with UUID simply because management views show both identifier types. [argocd proj role delete-token](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_proj_role_delete-token/).

Inspect the target token, execute revocation, and re-read metadata/requests. A successful command response does not replace testing the old credential; implementations may treat some missing-target cases as no-op successes. [Project token deletion implementation](https://raw.githubusercontent.com/argoproj/argo-cd/stable/server/project/project.go).

### Local account token

Different syntax:

```text
argocd account delete-token --account ACCOUNT_NAME TOKEN_ID
```

Use the token ID of the right account, not `issued-at` out of habit from project commands. [argocd account delete-token](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_account_delete-token/).

### Avoid breaking system-wide signing keys for one token

When the goal is revoking a single credential, prefer scoped mechanisms. Deleting or replacing core installation keys without evaluation can disrupt unrelated sessions/consumers.

Rotating signing keys, disabling accounts, or revoking an entire role are broader changes requiring corresponding scope and recovery plans.

## 7. Revoking User or Integration Permissions

A credential may remain valid for authentication yet no longer be allowed to sync an app after policies change. That is a permission check, distinct from proving a token was revoked.

| Objective | Action to evaluate | Verification |
|---|---|---|
| Remove sync access for a group | Corresponding role/policy/group binding | `sync` denied, retained `get` still works |
| Retire a pipeline | Revoke credential and remove secret/re-issuance path | Old requests blocked, job cannot unexpectedly fetch a new token |
| Revoke an entire account | Disable/remove account and related permissions/credentials | Login/token paths for account no longer accepted |
| Offboard an SSO user | IdP membership/account, sessions, and RBAC | Fresh sessions/requests and active sessions properly handled |

### Check remaining aggregate permissions

Someone can receive permissions from default, global roles, project roles, or multiple groups. Removing one binding does not prove all permission paths are gone.

Default permissions follow separate effective rules and cannot be assumed to be arbitrarily revoked by adding a deny to a project. [RBAC Default Policy](https://argo-cd.readthedocs.io/en/stable/operator-manual/rbac/#default-policy-for-authenticated-users).

### Do not use network errors as proof of revocation

Request timeouts or DNS resolution failures do not prove a credential was blocked. Against the same server/target, verify a valid credential still works and check error types alongside appropriate logs.

When the API intentionally returns minimal error details, record exactly what is observed. Do not invent a specific authentication cause from a generic rejection message.

## 8. SSO Sessions and Logout Follow the Deployment Path

SSO sessions involve the IdP, tokens/claims, and Argo CD/Dex handling by version. Changing membership in the IdP does not guarantee every already-issued session immediately receives updated claims.

Current documentation describes server-side revocation during logout and cases where only local logout finishes when the server is unreachable. Therefore, inspect actual outcomes, not just a local "logged out" message. [Token Revocation and Session Management](https://argo-cd.readthedocs.io/en/stable/operator-manual/user-management/#token-revocation-and-session-management).

### Distinguish actions that may be required

```text
Close local session/config
Handle Argo CD session or token
Terminate upstream session if configured
Remove membership or disable account in IdP
Verify permissions and already-open connections
```

Do not treat logging out on one laptop as revoking all project tokens for a team. Do not treat revoking a CI token as proof the owner's SSO account was disabled.

### New requests vs. already-running operations

Revoking credentials does not undo a sync already accepted by the server or workload changes that already happened. Inspect operations, live resources, and active sessions/connections under separate operational procedures.

For open terminals or streams, verify termination/re-authorization behavior on your exact version. A fresh `can-i` does not describe all pre-existing connections.

## 9. Access Evidence Requires Multiple Sources

| Source | What it can prove | Limitations to state |
|---|---|---|
| Git/PR | Policy/manifest content changes, author, and review | Does not map one-to-one to every runtime request |
| IdP | Authentication events, membership/sessions per system capability | Does not prove Argo CD actions were permitted |
| Argo CD events/logs | Recorded requests/operations and app context | Field/audit granularity varies by path/version |
| CI/job | Consumer, run instance, and referenced secret version | Does not prove server used that token without correlation |
| Proxy/ingress | Requests/source addresses per logging config | Must understand proxy chain and which fields are trustworthy |
| Kubernetes audit | Cluster API requests by executing identity | May show controller identity rather than end user |
| Live resources | UID, status, or content after operation | Does not narrate the full history of who requested it |

Argo CD security documentation distinguishes Git history from cluster events and describes events/logging. [Security — Auditing and Logging](https://argo-cd.readthedocs.io/en/stable/operator-manual/security/#auditing).

Kubernetes auditing has its own policies/backends and capture levels. Do not assume every cluster retains full request bodies or long-term logs. [Kubernetes Auditing](https://kubernetes.io/docs/tasks/debug/debug-cluster/audit/).

### Committer and syncer can be two different people

A change merged by person A may be synced later by person B or a controller. When attributing deployment actions, connect commit/revision to the operation and corresponding subject.

Similarly, Kubernetes audit logs showing a ServiceAccount cannot attribute an action to an individual if many requests flow through the same controller. Additional evidence from the Argo CD/consumer layer is required.

### Do not claim granularity the system does not record

A terminal-open log may not record every command. A log showing a role subject may not record token ID. A token-creation event may not identify which secret version a pipeline used.

Separate directly observed facts from inferences drawn from timestamp/consumer correlation. State inference conditions so reviewers understand confidence levels.

## 10. Retaining Records Without Turning Them into a Credential Store

A minimum rotation record:

```text
Change ID and objective:
Instance/endpoint:
Project/role or account:
T0/T1 credentials: ID/issued-at/expiry, no bearer values:
Owner and consumer:
Before/after secret versions:
UTC timestamps for each milestone:
Verification request/target:
T1 results before/after revocation:
T0 results before/after revocation:
Related policy and operation evidence:
Executor/reviewer:
Uncovered areas:
```

### Events and Pod logs are not long-term archives by default

If evidence must be retained longer than event or Pod lifecycles, ship data to a managed collection system. Define retention, read access, searchability, and tamper protection per organizational policy.

Do not hardcode one universal retention period across every organization without requirements. What matters is operators knowing which data remains retrievable and who can read it.

### Collect only what the objective requires

Example reading events for a lab Application:

```bash
kubectl get events -n argocd --field-selector involvedObject.kind=Application,involvedObject.name=rotation-demo
```

Record collection timestamp and namespace/cluster. If multiple Applications share a name across namespaces, include the corresponding identity in the record.

When pulling server/proxy logs, filter by timeframe and installation labels, and scrub sensitive data before moving into reports. Never attach raw tokens, authorization headers, client secrets, or secret payloads to prove access.

## 11. Lab: Rotating Two Read-Only Project Tokens

The lab does not need to deploy production workloads. Prepare a dedicated Argo CD, pre-existing target namespace `rotation-lab`, lab repository, and an appropriately authorized admin context `rotation-lab-admin`.

### 11.1. Target Project, role, and Application

```yaml
apiVersion: argoproj.io/v1alpha1
kind: AppProject
metadata:
  name: rotation-lab
  namespace: argocd
spec:
  sourceRepos:
    - https://git.example.com/training/argo-labs.git
  destinations:
    - server: https://kubernetes.default.svc
      namespace: rotation-lab
  clusterResourceWhitelist: []
  namespaceResourceWhitelist:
    - group: ""
      kind: ConfigMap
  roles:
    - name: ci-reader
      description: Read-only Application rotation-demo for credential verification
      policies:
        - p, proj:rotation-lab:ci-reader, applications, get, rotation-lab/rotation-demo, allow
---
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: rotation-demo
  namespace: argocd
spec:
  project: rotation-lab
  source:
    repoURL: https://git.example.com/training/argo-labs.git
    targetRevision: main
    path: labs/token-rotation
  destination:
    server: https://kubernetes.default.svc
    namespace: rotation-lab
```

The application path contains a ConfigMap named `rotation-demo-settings` in namespace `rotation-lab` with non-sensitive lab data. An administrator prepares the source, creates/syncs baseline, and records the existing Application/ConfigMap.

The role token in this lesson only reads the app and is not granted sync or replacement-token issuance. Issuance/revocation is performed by the lab admin identity.

### 11.2. Create T0 and verify baseline

In a session with no other CI token overriding admin credentials:

```powershell
$labTokenT0 = argocd --argocd-context rotation-lab-admin proj role create-token `
    rotation-lab ci-reader --expires-in 30m --token-only
if ($LASTEXITCODE -ne 0 -or [string]::IsNullOrWhiteSpace($labTokenT0)) {
    throw 'Failed to create T0'
}
$labTokenT0 = $labTokenT0.Trim()
```

Do not print the token variable or capture transcripts containing its value. Read role/token metadata via admin path and record T0's ID, `issued-at`, and `expiry`.

In this lab, keep the two tokens clearly distinguishable in metadata. If CLI revocation requires `issued-at`, ensure T0 and T1 have distinct `issued-at` values before continuing; do not issue repeatedly and guess which target to revoke.

### 11.3. Read-check function without printing tokens

PowerShell example running a read request with a passed credential and restoring the environment:

```powershell
function Test-RotationLabRead {
    param([Parameter(Mandatory = $true)][string]$Bearer)
    $savedRotationAuth = $env:ARGOCD_AUTH_TOKEN
    try {
        $env:ARGOCD_AUTH_TOKEN = $Bearer
        argocd --argocd-context rotation-lab-admin app get rotation-demo --output json |
            Out-Null
        $readExitCode = $LASTEXITCODE
        [PSCustomObject]@{
            CheckedAtUtc = [DateTime]::UtcNow.ToString('o')
            ExitCode = $readExitCode
            Target = 'rotation-lab/rotation-demo'
        }
    }
    finally {
        if ($null -eq $savedRotationAuth) {
            Remove-Item Env:ARGOCD_AUTH_TOKEN -ErrorAction SilentlyContinue
        }
        else {
            $env:ARGOCD_AUTH_TOKEN = $savedRotationAuth
        }
    }
}
```

Use:

```powershell
Test-RotationLabRead -Bearer $labTokenT0
```

A zero exit code is evidence of a successful read request at that moment. Also record sanitized error causes if a request fails; do not automatically assume every non-zero exit code means revocation.

The context in the example selects the endpoint. The environment variable inside the function supplies the lab token; ensure the CLI has no overriding flags or other credential paths. Do not use `--core` for this test.

### 11.4. Create T1 and simulate consumer cutover

Using the restored admin identity, create a new expiring token:

```powershell
$labTokenT1 = argocd --argocd-context rotation-lab-admin proj role create-token `
    rotation-lab ci-reader --expires-in 30m --token-only
if ($LASTEXITCODE -ne 0 -or [string]::IsNullOrWhiteSpace($labTokenT1)) {
    throw 'Failed to create T1'
}
$labTokenT1 = $labTokenT1.Trim()
Test-RotationLabRead -Bearer $labTokenT1
```

Record T1 metadata and confirm the read request succeeds before revoking T0. Also verify T0's actual validity status; creating T1 must not be treated as proof that T0 expired automatically.

If a lab pipeline exists, put T1 into a new secret version via managed mechanisms and run a job reading the new state. Record run ID/secret version; do not echo environment variables.

If practicing solely in a shell, note clearly that this simulates a consumer via the read function and does not verify a CI platform's secret injection.

### 11.5. Revoke exact T0

With admin credentials restored, re-read metadata and select T0's `issued-at` per your CLI version:

```text
argocd --argocd-context rotation-lab-admin proj role delete-token rotation-lab ci-reader T0_ISSUED_AT
```

Replace the last argument with the actual value and confirm the exact lab token. Do not pass the token string as the identifier argument.

After the revoke command, verify the pair:

```powershell
Test-RotationLabRead -Bearer $labTokenT1
Test-RotationLabRead -Bearer $labTokenT0
```

The goal is T1 continuing to read the same Application/endpoint while T0 is no longer accepted. Check error types and metadata/logs to rule out wrong target, deleted app, or server downtime.

### 11.6. Complete the record and finish the lab

Build the table:

| Credential | Before consumer cutover | After issuing T1 | After revoking T0 |
|---|---|---|---|
| T0 | Readable per baseline | Verified live | Denied |
| T1 | Did not exist | Readable | Still readable |

Attach metadata, UTC timestamps, target, request results, and corresponding consumer evidence. Do not attach tokens.

Upon finishing, revoke T1 using its exact metadata following the same procedure, confirm no consumer still needs it, and clear variables:

```powershell
$labTokenT0 = $null
$labTokenT1 = $null
```

Clearing variables does not replace the server-side revocation operation. Clean up lab resources using a properly scoped admin identity if needed; do not grant delete permissions to the reader role just to clean up the lab.

## 12. Handling Unexpected Rotation or Revocation Outcomes

| Symptom | What to inspect |
|---|---|
| T1 cannot read app | Right endpoint, project/role/account, and target policy? |
| New secret saved yet job uses old version | Fresh process/job, variable scope, cache, or secret injection path |
| Revoke reports success yet T0 still works | Exact token metadata, exact server, credential fallback, and real request outcome |
| Both T0 and T1 fail | Network, app/target, expiration, or shared policy changed? |
| T0 fails yet T1 is unverified | Insufficient evidence to conclude rotation succeeded |
| Group removed yet CI token still works | Which role/account owns the token; did revocation hit the right credential? |
| Local logout succeeds while server errors | Did server-side/upstream revocation actually complete? |
| Sync still running after revocation | Was the operation accepted prior to the revocation timestamp? |
| Role narrowed yet principal retains permissions | Still granted via default/global/project/other groups? |
| Old credential reappears after restore | Which old secret version, token metadata, or config source was restored? |

### Do not roll back to a compromised credential

If T1 fails before cutting T0 during scheduled rotation, you may remain in the planned overlap state and fix the cause. However, once T0 is known to be exposed or requires revocation, do not restore it just to make workflows pass quickly.

Issue a new properly scoped credential and fix the consumer path. Service recovery decisions must keep clear which credentials remain trustworthy.

## 13. Maintaining Control After Every Change Cycle

A rotation cycle can close once confirmed that:

- The new credential serves the right consumers with required permissions.
- The old credential is revoked and fresh requests with it are blocked.
- Old secret versions/configs are handled per retention policy.
- Unintended permissions were not widened while troubleshooting errors.
- Records contain complete metadata and links to retrievable evidence sources.

### Check timestamp consistency

Use UTC or state explicit timezones for issuance, secret update, request, and revocation milestones. When clocks skew or log shipping lags, note that limitation during correlation.

Do not adjust timestamps by fabricating values in reports to make event timelines appear aligned.

### Preserve retrievability

Check reviewer read access and evidence storage locations. If using checksums to verify archived records remain unchanged, understand that checksums only check integrity of the saved copy; they do not prove the log source recorded everything or that attributed identities are accurate.

Design audit trails around the questions your organization needs to answer: who was granted access, which credential was used, which actions were accepted, and how old access was revoked.

## 14. Target Outcomes

You should be able to distinguish replacing tokens, revoking credentials, and revoking permissions; execute a verified consumer cutover; and prove old tokens are blocked while valid paths keep working.

Good evidence connects credential metadata, policies, consumers, and actual requests without storing bearer tokens. When this workflow has clear ownership and repeats at an appropriate operational cadence, Argo CD access becomes a cleanly governed part of the GitOps system.