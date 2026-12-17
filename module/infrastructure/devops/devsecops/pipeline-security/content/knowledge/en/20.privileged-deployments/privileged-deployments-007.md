# Issuing Deployment Secrets Just-in-Time and Revoking After Use

In the **DEVSECOPS_PIPELINE_SECURITY** module, deployment jobs often require credentials to access cloud APIs, Kubernetes control planes, registries, database migration services, secret managers, or configuration systems. Storing these credentials long-term in CI variables, configuration files, runner images, or repositories allows a compromised job to use them outside deployment windows and beyond intended scopes. Sharing credentials across services also makes attribution and incident revocation difficult.

The **just-in-time (JIT) secret access** model issues credentials right before the privileged operation, binding them to workload identity, purpose, target, permissions, and a specific expiration window. Once the operation completes, the pipeline proactively revokes the lease/session/credential if supported by the system; short expirations act as a fallback defense when jobs crash or fail to run cleanup. Jobs receive only the exact credentials needed and only for the duration required.

JIT does not mean merely swapping static passwords for short-lived tokens. The pipeline must verify who is requesting, which workflow is running, which artifact is deployed, what the target environment is, whether approval remains valid, and whether granted permissions are properly constrained. Secret brokers or identity providers must verify these conditions before issuing credentials. Issuance and revocation must be audited without logging secret values.

## Learning Objectives

After this lesson, learners will be able to:

- Explain the risks of long-lived, shared credentials stored in CI configurations.
- Design just-in-time secret/credential issuance flows built on workload identity.
- Distinguish static secrets, dynamic secrets, short-lived tokens, leases, and workload identities.
- Bind credentials to repository, workflow, run, artifact, environment, and permitted actions.
- Choose minimal scope, TTL, audience, and target for deployment credentials.
- Deliver secrets to jobs safely while avoiding logs, command lines, artifacts, and shared workspaces.
- Revoke leases/sessions immediately after use and handle cancellations, timeouts, and runner crashes.
- Audit issuance, usage, renewal, and revocation without storing secret values.
- Test negative cases and respond when credentials leak or cannot be revoked.

## 1. Why Must Deployment Credentials Be Issued on Demand?

Deployment credentials can allow modifying production resources, updating workloads, reading secrets, publishing artifacts, or executing migrations. If credentials exist persistently, any weakness able to access them becomes an entry point into the target environment.

Risks of long-lived credentials:

- Credentials stored in CI variables can be read by workflows/jobs that do not require those privileges.
- Reused runners can retain files, process environments, or caches holding secrets.
- Copied tokens can be used long after the job finishes.
- Sharing one credential across multiple services weakens accountability.
- Permissions are typically over-provisioned to cover many deployment types.
- Scheduled rotation may lag behind the time an attacker needs to exploit them.
- During incidents, determining where a credential was used becomes difficult.

JIT reduces the window and scope of abuse by issuing credentials only after pipelines clear required gates. Credentials can be issued for a single job, service, environment, action set, and timeframe.

JIT does not eliminate the need to protect secret stores, identity providers, runners, or deploy tools. If a job receives a valid token while executing malicious code, the token can still be abused within its granted lifetime and scope. Therefore, combine JIT with least privilege, runner isolation, approval binding, network controls, and auditing.

## 2. Distinguishing Credential Types

Not every credential is a password. Pipelines use multiple credential forms with different lifecycles and revocation mechanics.

| Type | Characteristics | Appropriate management |
|---|---|---|
| Static secret | Long-lived password, API key, or private key | Minimize strictly; store in secret manager, rotate, and dispense only via broker when needed. |
| Short-lived token | Access token with expiry and scope | Issue by workload identity, audience, target, and short TTL. |
| Dynamic secret | Secret generated per request/lease, e.g., temporary database user | Bind lease ID, TTL, specific privileges, and revoke endpoint. |
| Workload identity | Job/runner identity verified via token or federation | Exchange for target credentials, avoiding static bootstrap secrets. |
| SSH certificate | Short-lived certificate replacing long-lived private keys | Issue by principal, host, validity, and CA policy. |
| Cloud session/STS | Short-lived role session from identity provider | Restrict role, session policy, audience, resource, and duration. |
| Kubernetes service account token | Token representing workload/service account | Constrain audience, namespace, service account, and expiry; prefer short-lived projected tokens. |
| Signing operation | Permission to ask KMS/HSM to sign rather than receiving private key | Grant permission to invoke exact key/operation; private keys never leave signing service. |

Workload identity is not necessarily an application secret. It is identity proof used by the job to request downstream credentials. However, workload tokens still require protection against leaks and replay; never log or artifact them.

## 3. Just-in-Time Credential Issuance Architecture

A JIT flow can comprise these components:

| Component | Responsibility |
|---|---|
| CI control plane | Verifies repository, workflow, run, ref, job, environment, and gate status. |
| Workload identity provider | Issues short-lived identity tokens to authenticated jobs. |
| Policy/approval service | Checks change approval, artifact digest, target, action, and policy version. |
| Secret broker | Exchanges workload identity for target credentials or generates dynamic secrets. |
| Secret manager/KMS | Stores, issues, signs, or revokes credentials per policy. |
| Deployment job | Uses credentials strictly for the approved operation. |
| Target system | Authenticates credentials and executes actions within scope. |
| Audit service | Records issuance, leases, accesses, actions, revocations, and outcomes. |

Standard flow:

1. CI control plane starts the deploy job from a protected workflow.
2. Job completes builds, scans, provenance verification, and required approvals.
3. Runner receives a workload identity token with issuer, audience, subject, and expiry.
4. Job sends a request to the broker with change ID, artifact digest, environment, and action.
5. Broker verifies token, workflow claims, approval, and policy.
6. Broker issues a dynamic credential or short-lived session with restricted scope/TTL.
7. Job uses the credential to deploy the exact artifact to the exact target.
8. Job reports outcomes and requests lease/session revocation.
9. Broker/target confirms revocation; audit service saves the receipt.
10. If the job crashes or cannot revoke, TTL and a lease reaper expire/revoke it per policy.

Brokers must pull critical data from authoritative sources. Never trust JSON sent by repository scripts self-declaring repository, role, or target.

## 4. Verifying Workload Identity

Workload identity lets jobs prove who they are without storing a static API key to reach the secret manager. Typically the identity provider issues a token with claims; the broker validates issuer, audience, subject, and other conditions before issuing credentials.

Claims/conditions to inspect:

- Issuer matches a trusted identity provider.
- Audience targets specifically the secret broker or target service.
- Subject binds repository/project and workflow/environment.
- Ref/branch/tag resides on the allowlist.
- Workflow revision or reusable workflow is pinned/approved.
- Trigger type is permitted; e.g., fork PRs cannot request production credentials.
- Run/job identity matches the CI control plane.
- Runner group/identity belongs to an accepted pool.
- Token is unexpired and not replayed per policy.
- Environment protections and required approvals succeeded.

Never use overly broad claims like an entire organization if only one repository needs to deploy. Split trust policies by service and environment. If workflows can be invoked by multiple callers, verify both the executed workflow identity and caller identity per platform policy.

### Do Not Place Workload Tokens in Artifacts

Tokens used to exchange for credentials must stay in memory or protected transport channels. Never upload tokens inside debug bundles, environment dumps, build artifacts, caches, or crash reports. When investigating, store token ID/subject/audience and timestamp—not token bytes.

## 5. Binding Secret Requests to Deployment Requests

Credential requests must clearly define the action and target. Never issue a generic production role to every job in a repository.

Requests can include:

- Service and change/deployment request ID.
- Repository/workflow/run/job identity.
- Approved source commit and artifact digest.
- Environment, cloud account/project, cluster, namespace, or host group.
- Permitted actions: deploy, update service, migrate, or read specific config.
- Resource scope and permission profile.
- Approval ID and expiry.
- Desired maximum TTL and session/audience.
- Correlation ID for linking audits.

The broker must validate critical fields against the approval service and release record. If digest, target, or action mismatches, deny credential issuance. Never allow callers to pick arbitrary roles or increase TTL via request parameters.

## 6. Least Privilege: Constraining Credentials by Action

JIT credentials must be restricted by resource and operation, not merely by time.

Examples:

- Deploy service A into namespace A, not administer the entire cluster.
- Update one specific deployment or release, not delete namespaces.
- Read one specific secret reference, not list the entire secret store.
- Pull images from one repository, with no push/delete rights.
- Run database migrations inside a designated schema, not global DBA privileges.
- Invoke a specific KMS key operation, not export private keys.
- Update one service account binding if change-approved, not modify account-wide IAM.

Session policies or permission boundaries should further constrain base roles. Do not infer permissions from a role name like `deployer`; verify effective policies at issuance time.

### Separating Privileges by Stage

Build, scan, publish, approve, and deploy are distinct operations. Build jobs need no production credentials; scanners need no deploy permissions; publishers need no cloud admin rights; deployers need no source modification permissions. When one workflow requires multiple privilege types, separate into distinct jobs/service identities.

## 7. TTL, Leases, and Validity Windows

TTL is how long a credential remains usable. A lease is an issuance record carrying ID, expiration, owner, and state to manage dynamic credentials.

A lease should capture:

- Unique lease ID.
- Requester/workload identity.
- Target/resource scope and permissions.
- Issued-at, expires-at, and maximum TTL.
- Credential type or reference, storing no plaintext in audits.
- State: active, revoked, expired, or failed.
- Revocation method and revocation result.
- Correlation ID linking to job/deployment request.

TTL must suffice for the approved operation while remaining as short as possible. If migrations run long, design controlled lease renewal rather than issuing multi-hour tokens upfront. Renewal must re-verify that the job remains valid, approval has not expired, and target/scope remain unchanged.

Never allow jobs to renew indefinitely. Brokers must cap total lifetime, renewal counts, and renewal conditions; approval expiry remains the ultimate boundary.

## 8. Dynamic Secrets and Temporary Credentials

Dynamic secrets are generated on demand and revoked/expired when the lease ends. Examples include temporary database users, cloud session credentials, short-lived certificates, or scoped registry tokens.

Advantages:

- Eliminates sharing long-lived passwords across jobs.
- Gives each request its own identity, scope, and timeframe.
- Allows revoking one lease without rotating system-wide credentials.
- Enables audits to link credentials to specific jobs and deployments.
- Credentials expire automatically even if cleanup fails to run.

Limitations:

- Targets must support creating/revoking credentials or sessions.
- Revocation is not instantaneous on all systems; issued tokens may remain valid until expiry.
- Some systems cache authorization or session states.
- Dynamic users can leave behind objects if lease reapers fail.
- Excessive lease issuance can exhaust quotas or overload targets.

Verify validity lifetimes on both broker and target sides. Revoking in the secret manager does not guarantee all downstream sessions terminate immediately if the target lacks introspection or revocation support.

## 9. Secret Brokers and Issuance Policy Decisions

The secret broker serves as the central control point verifying identity, approval, and scope before issuing credentials. Brokers should enforce policies server-side rather than letting jobs decide their own privileges.

Policies can verify:

- Correct issuer/audience/subject and token expiration.
- Repository, workflow, ref, run, attempt, and runner identity.
- Deployment environment and target ID.
- Artifact digest, provenance, and scan gates.
- Approval status, approver authority, and expiry.
- Action/resource scope.
- Change windows and maintenance policies.
- Issuance frequency, active lease counts, and anomalies.
- Break-glass/exception states.

Brokers deny requests when data is missing, unverifiable, or conflicting. Log safe reason codes without placing tokens or secret values in logs. Policy versions must be recorded in issuance records to explain why credentials were granted.

## 10. Approval Before Issuing Credentials

Privileged credentials should be issued only after release/deployment requests meet all required criteria. Approvals must bind to exact artifact digest, target, action, and timeframe.

Before issuance, verify:

- Artifact digest and provenance match release records.
- Mandatory security gates passed on the exact artifact.
- Deployment manifests/plans were checked.
- Change approval remains valid.
- Approvers hold authority for that service/environment.
- Target is not quarantined or maintenance-locked.
- Identity and permission profile match the request.
- Current policy version does not mandate re-evaluation.

Never rely on boolean approval statuses submitted by the job itself. Brokers should query the approval service or verify immutable signed records. If approval is revoked or inputs change, issue no new tokens.

## 11. Delivering Secrets into Deployment Jobs Safely

Secrets must reach only the exact process needing them and persist no longer than required. Choose delivery mechanisms suited to platform and deployment tools.

| Delivery method | When suitable | Risks/controls |
|---|---|---|
| Direct workload identity | Target supports federation/OIDC or service identities | Keep tokens in-process; constrain audience and TTL. |
| Secret manager agent/sidecar | Job needs secrets or lease-based refreshes | Separate agent identity; restrict path/secrets; do not expose endpoints to other processes. |
| Temporary file on memory-backed filesystem | Tools only read credentials from files | Tight permissions, no symlinks, delete after use; control core dumps and backups. |
| Environment variable | Tools only support env vars and jobs are isolated | Can leak via debug dumps, child processes, or crash reports; avoid for long-lived secrets if better options exist. |
| File descriptor/pipe | Tools support reading streams | Avoid writing to disk; manage process lifetimes and read permissions. |
| Credential helper | Registry/SSH/cloud CLIs support helpers | Helpers fetch credentials only on demand; never store plaintext in home/cache. |

Prefer workload identity/federation whenever targets support it. When secret values are necessary, retrieve from the broker immediately before use and pass only to the required process. Never put secrets in command-line arguments, URLs, Git remotes, build metadata, or artifacts.

### Environment Variables Are Not Absolute Secrets

Environment variables are convenient yet can leak via shell tracing, debug dumps, child processes, crash handlers, or environment collectors. When forced to use them, isolate jobs/processes, disable debug logging around sensitive steps, never dump environments, and terminate processes promptly. CI secret masking is only an auxiliary layer; it does not guarantee every encoding or variant is masked.

## 12. Using Temporary Secret Files Safely

Some deployment tools accept credentials only via files. In those cases:

- Create files in a private temporary directory with owner-only read/write permissions.
- Use memory-backed filesystems if supported by the environment and permitted by policy.
- Never use predictable paths inside shared workspaces.
- Never follow symlinks or paths supplied by untrusted inputs.
- Never include files in caches, artifacts, or backups.
- Never print file contents to logs.
- Delete files immediately after the tool exits.
- Revoke credentials at the broker/target; deleting files does not replace revocation.
- Control core dumps, swap, and process snapshots per host policy.

On container runners, ensure secret volumes are not mounted into auxiliary containers or other jobs. On reusable runners, deleting files and cleaning workspaces are minimal requirements; ephemeral runners reduce residue risks.

## 13. Using Secrets During Deployment

Deploy jobs should execute short, explicit steps:

1. Verify release snapshot, digest, and approval.
2. Verify target and deployment plan.
3. Obtain workload identity token from the CI platform.
4. Request lease from broker with approved scope/TTL.
5. Verify lease response and credential metadata.
6. Deliver credential to the exact deployment process.
7. Deploy artifact by immutable digest.
8. Record deployment result and request ID.
9. Terminate the credential-using process.
10. Revoke lease/session and confirm status.
11. Wipe temporary files/buffers and close job.

Never build source or resolve dependencies after production credentials have been issued unless unavoidable. Avoid running arbitrary repository scripts inside the same process holding production privileges. Deployment tools should come from managed, pinned images/tool repositories.

### Avoid Storing Secrets in Plans, States, or Logs

Some IaC or deployment tools can record sensitive values in plans, state files, debug outputs, or error messages. Marking fields `sensitive` only directs tools to format/display them under certain rules; it does not prevent values from appearing in state. Use secret references instead of plaintext when supported by targets, encrypt backend states, restrict read access, and inspect artifact contents before uploading.

## 14. Revoking Immediately After Use

Once deployment finishes, the job must request lease/session revocation. Deleting variables or files on the runner does not revoke credentials on the target.

Revocation procedure:

- Identify lease/session ID from issuance response.
- Stop processes using the credential.
- Call revoke endpoints or close sessions per broker/target APIs.
- Verify lease status is `revoked`, `revocation pending`, or `expired`.
- Revoke sub-sessions or child credentials if any were spawned.
- Record revocation timestamp, actor/workload identity, and outcome.
- Wipe temporary files/buffers and credential helper state.
- Close network connections and processes still holding tokens if needed.

If targets lack instant revocation, use the shortest feasible TTL, revoke at gateway/session manager layers where possible, and document the limitation. Never claim credentials are invalidated solely because runner files were deleted.

## 15. Cleanup Hooks and Their Limitations

CI platforms commonly support `finally`/`always`/post-job steps or shell traps for cleanup. These are helpful layers yet cannot be the sole safeguard.

Cleanup can fail to run when:

- Runner hosts are terminated or lose power.
- Processes receive hard kills.
- Control planes destroy VMs/containers immediately.
- Networks drop before sending revoke requests.
- Job timeouts hit hard deadlines.
- Credentials were copied into separate processes.
- Targets spawned independent sessions decoupled from the original process.

Therefore, pair cleanup with TTLs, broker lease reapers, credential expiration, and target-side session policies. Set TTLs short enough to bound damage if cleanup fails.

### Best-Effort Cleanup

Jobs can register traps or `finally` handlers to revoke and delete files. Yet assume handlers may not execute. If cleanup fails, record an unrevoked status and raise an alert; never report complete success solely because earlier deploy steps succeeded.

## 16. Handling Cancellations, Timeouts, and Runner Crashes

If a job is canceled while credentials remain active:

1. CI control plane records the cancellation event and job/run identity.
2. Broker receives lease ID or correlation ID to revoke if integration supports it.
3. Target sessions are closed or flagged for revocation.
4. Credentials expire via TTL even if revoke requests fail.
5. Runners/instances are destroyed or quarantined per policy.
6. Audits store issuance, executed actions, cancellation, and revocation status.

If a runner crashes before sending a lease ID, the broker must correlate leases with workload identity, job/run ID, and timestamps to find active leases. Use a lease reaper to revoke overdue leases or leases bound to finished runs.

Never auto-issue new credentials for retries without checking the previous run's state. Deployment might have partially applied despite client timeouts. Inspect target state and audits before retrying to avoid duplicate actions.

## 17. Credential Renewal and Session Extension

Some deployments or migrations run longer than initial TTLs. Renewal must be treated as a new decision with fresh verification.

Brokers should verify:

- Workload identity remains valid and belongs to the same run/job.
- Job has not been canceled or terminated.
- Approval has not expired or been revoked.
- Artifact digest and target have not changed.
- Permission scope still matches the initial request.
- Cumulative TTL and renewal count remain within policy caps.
- Target session has not been revoked or flagged for suspected abuse.

If scope, target, or actions need changing, submit a new request and obtain appropriate approval. Never use renewals to silently escalate privileges.

## 18. Rotating and Revoking Static Credentials

Not all targets support dynamic secrets. For systems still relying on static credentials:

- Store secrets in secret managers, never in repositories or runner images.
- Create separate credentials per service/environment where possible.
- Restrict permissions and allowed network sources.
- Rotate on schedule and immediately upon suspected exposure.
- Use versioned secret references to identify active versions.
- Transition to new credentials with brief overlap, then revoke old ones.
- Track everywhere credentials are provisioned and updated.
- Never keep old versions active indefinitely for rollback convenience.

If rotation requires downtime or application changes, plan and test transitions beforehand. When old credentials leak, prioritize revocation and inspecting spawned sessions; changing a password alone might not invalidate already issued sessions/tokens.

## 19. Credentials by Target Type

| Target | Preferred mechanism | Controls to apply |
|---|---|---|
| Cloud APIs | Federation/OIDC exchanged for STS/session roles | Account/project, resource, action, audience, session duration, and session policy. |
| Kubernetes | Workload identity or short-lived service account tokens | Cluster, namespace, service account, verbs/resources, and audience. |
| Container registries | Short-lived pull/push tokens scoped per repository | Required repository and actions only; separate pull from publish/delete. |
| Database migrations | Dynamic database users or lease-scoped dedicated credentials | Database/schema, migration role, TTL, and connection limits. |
| SSH/servers | Short-lived SSH certificates or brokered access | Host group, principal, command restrictions, validity, and session audits. |
| KMS/HSM | Workload identity invoking key service | Specific key ID and operation; never export private keys. |
| Secret/config stores | Broker granting read access to exact path/version | Secret path, environment, read-only, and lease TTL. |
| Deployment platforms | Short-lived service identities | Specific service/environment, rollout action, and change reference. |

If a target lacks fine-grained scoping, introduce an intermediate gateway/broker or segregate accounts/namespaces/roles to shrink blast radius. Never compensate for weak target authorization by issuing admin credentials and hoping scripts behave.

## 20. Lease Issuance and Revocation Pseudoworkflow Example

The example below illustrates general logic. Command names are placeholders; replace with organization-approved APIs/CLIs.

~~~bash
set -euo pipefail

LEASE_ID=""
SECRET_FILE=""

cleanup() {
  if [ -n "$LEASE_ID" ]; then
    ./trusted-tools/revoke-lease --lease-id "$LEASE_ID" || true
  fi
  if [ -n "$SECRET_FILE" ] && [ -f "$SECRET_FILE" ]; then
    rm -f -- "$SECRET_FILE"
  fi
}
trap cleanup EXIT INT TERM

./trusted-tools/verify-release \
  --change-id "$CHANGE_ID" \
  --artifact-digest "$ARTIFACT_DIGEST" \
  --environment production

./trusted-tools/request-jit-lease \
  --audience deployment-broker \
  --change-id "$CHANGE_ID" \
  --artifact-digest "$ARTIFACT_DIGEST" \
  --target service-api-production \
  --ttl-policy deploy-short

LEASE_ID="$(./trusted-tools/current-lease-id)"
SECRET_FILE="$(./trusted-tools/materialize-lease-file)"
chmod 600 "$SECRET_FILE"

./trusted-tools/deploy-by-digest \
  --artifact-digest "$ARTIFACT_DIGEST" \
  --credential-file "$SECRET_FILE"

./trusted-tools/verify-deployment \
  --change-id "$CHANGE_ID" \
  --artifact-digest "$ARTIFACT_DIGEST"

./trusted-tools/revoke-lease --lease-id "$LEASE_ID"
LEASE_ID=""
~~~

This is a pseudoworkflow illustrating sequence and responsibilities. Secret files must be created inside secure temporary directories and never printed via stdout; real implementations must receive lease IDs/secret metadata directly from verified broker responses. Cleanup commands are best-effort and do not replace TTLs/lease reapers. If revocation fails, the system must retain a `pending`/`failed` status and trigger an alert rather than silently assuming revocation succeeded.

Never pass secret values in command-line arguments. In the example, credentials are passed via a temporary file; if tools support direct workload identity or file descriptors, prefer options avoiding plaintext disk writes.

## 21. Broker Policy Condition Examples

A credential issuance policy may simultaneously require:

- Exact issuer and audience.
- Subject belonging to an allowlisted repository/workflow/environment.
- Trigger from a trusted push or protected release workflow.
- Run status and mandatory gates completed.
- Artifact digest matching the release snapshot.
- Valid approval ID for the exact target/action.
- Runner identity belonging to an accepted deployment pool.
- TTL within caps for the operation type.
- No active incident hold, revocation, or quarantine.

Policy evaluation should produce a decision with a reason code and policy version. Brokers must not return secrets if any mandatory condition is unverified. Identity provider or approval service errors must be distinguished from policy denials; neither may default to `allow`.

## 22. Auditing Issuance, Usage, and Revocation

Audits must suffice to determine which credential was issued to which workload, with what permissions, used on which target, and revoked when.

Record:

- Request ID, lease ID, and correlation ID.
- Workload identity subject, issuer, audience, repository/workflow/run/job.
- Change/approval ID and approver reference.
- Service, environment, target/resource scope, and action.
- Credential type, role/profile, and policy version.
- Issued-at, expires-at, renewal count, and revocation timestamp.
- Target session ID or API request ID where available.
- Deployment outcome and revocation status.
- Reason codes for denials, revocation failures, or lease expirations.

Never log passwords, tokens, private keys, or secret values. Never store raw workload identity tokens. Audit logs must ship to an independent system with restricted access; deploy jobs must not have permission to edit/delete their own issuance logs.

### Confirming Credentials Were Actually Revoked

A successful client-side revoke request proves only that the request was sent or accepted by the broker. Verify lease status, target session state, or credential status according to platform capabilities. If targets only support expiration, record when the credential remains valid until and monitor for anomalous activity post-job.

## 23. Responding to Exposed Credentials

If secrets appear in logs, artifacts, caches, process dumps, or are sent to unintended endpoints:

1. Identify secret reference/lease ID and credential type.
2. Revoke lease/session/token if supported by the target.
3. Disable or rotate static credentials if needed.
4. Revoke child sessions, certificates, or tokens derived from that credential.
5. Identify affected job/run/runner and the window during which credentials could have been accessed.
6. Inspect broker, secret manager, cloud, registry, and target audit logs.
7. Quarantine involved runners or artifacts.
8. Scrub copies in caches/artifacts/logs per procedure while preserving restricted forensic originals.
9. Assess privileges and resources accessed/modified.
10. Create an incident record and improve redaction/permission policies.

Never merely delete a log line and consider the incident closed. Credentials may already have been copied; revoke/rotate and assess all spawned sessions or actions.

## 24. Break-Glass and Exceptions

Incidents may require emergency deployments when brokers or identity providers are unavailable. Break-glass must be a separate procedure with independent approval, narrow scope, and post-incident review.

A break-glass process should:

- Specify incident/change ID and emergency justification.
- Authenticate requester and approver.
- Use dedicated credentials with short lifetimes and least possible privilege.
- Bind target/action and record artifact digest.
- Monitor sessions live where appropriate.
- Revoke immediately upon completion or at the incident owner's request.
- Re-inspect all post-deployment actions.
- Document why the regular JIT broker failed to operate.
- Enforce expirations and owners on all exceptions.

Never use break-glass as a routine pipeline shortcut. Never store emergency credentials in regular CI variables or runner images. Break-glass credentials require isolated management, periodic testing, and access auditing.

## 25. Negative and Revocation Testing

Test in staging/sandbox environments to prove brokers reject invalid requests and leases revoke properly.

| Scenario | Expected result |
|---|---|
| Fork PR requests production credentials | Broker denies; no lease issued. |
| Incorrect audience or issuer | Identity verification fails. |
| Workflow/ref not in allowlist | Deny and log reason code. |
| Approval expired or revoked | No credentials issued. |
| Artifact digest differs from release snapshot | Halts before issuance. |
| Request asks for out-of-scope role/resource | Policy denies. |
| TTL exceeds cap | Broker rejects or enforces policy maximum TTL. |
| Canceled job requests renewal | Denies and revokes active lease. |
| Normal job completion | Revocation confirmed; temporary files/processes wiped. |
| Runner crashes before cleanup | Lease reaper revokes upon expiry; alert if needed. |
| Revoke API unavailable | `pending`/`failed` state recorded and tracked; TTL still bounds exposure. |
| Token appears in test logs | Secret detection catches it; credential revoked/rotated per test procedure. |
| Retry after timeout | Checks target state and old lease before issuing new lease. |
| Renewal alters target or scope | Requires new request/approval. |
| Audit service unavailable | Issues no further privileged credentials if mandatory evidence cannot be guaranteed. |

Inspect audit records as well: they must contain request/lease ID, identity, scope, TTL, issuance, revocation status, and target action, with zero secret values.

## 26. Operational Metrics

Monitor JIT effectiveness and revocation hygiene:

- Percentage of deployments using workload identity/JIT instead of static credentials.
- Count of remaining long-lived credentials and their owners.
- Average and maximum TTLs by target type.
- Leases proactively revoked vs. merely expired.
- Time from deploy completion to revocation confirmation.
- Count of overdue leases still active or in unknown state.
- Count of requests denied due to identity, approval, digest, or scope mismatches.
- Renewal counts and cumulative credential active durations.
- Count of credentials detected in logs/artifacts/caches.
- Break-glass count and on-time post-incident review rate.
- Percentage of audit records linkable to deployment/change IDs.

Do not optimize by setting TTLs so short that jobs constantly renew or fail mid-operation. Choose TTLs matching real durations, yet enforce caps and verified renewals. The goal is shrinking abuse windows while ensuring operations complete safely.

## 27. Checklist for Issuing Deployment Secrets Just-in-Time and Revoking After Use

- [ ] Build, scan, and publish jobs hold no production credentials.
- [ ] Deployment jobs use workload identity or authentication mechanisms requiring no static bootstrap secrets where possible.
- [ ] Brokers verify issuer, audience, subject, repository, workflow, run, ref, and runner identity.
- [ ] Credential requests bind change/approval ID, artifact digest, target, action, and expiry.
- [ ] Approval remains valid and covers exact artifact, environment, resource, and permissions.
- [ ] Credentials hold only necessary scope; separate services, environments, and actions.
- [ ] Dynamic secrets/short-lived tokens carry lease ID, TTL, owner, and revocation path.
- [ ] TTLs are bounded; renewals re-verify job, approval, digest, target, and scope.
- [ ] Secrets are delivered via identity, broker/agent, temporary file, or suitable stream; never via command lines.
- [ ] Environment variables, debug outputs, process dumps, caches, and artifacts are controlled.
- [ ] Secret files have tight permissions, do not follow symlinks, stay outside shared workspaces, and are deleted post-use.
- [ ] Deployment tools do not persist plaintext into plans/states/logs; backend states are protected.
- [ ] Jobs terminate credential-using processes and proactively revoke leases/sessions.
- [ ] Cleanup hooks act only as supplementary layers; TTLs and lease reapers cover crashes/cancellations/timeouts.
- [ ] Revocation status is verified; failed/pending revocations trigger alerts and audits.
- [ ] Retries check target state and prior leases before issuing new credentials.
- [ ] Remaining static credentials have owners, rotation plans, scopes, and expiration/retirement targets.
- [ ] Break-glass has independent approval, TTL, scope, auditing, and post-incident review.
- [ ] Audits log issuance, identity, scope, target, action, renewal, and revocation without logging secret values.
- [ ] Negative tests exist for forks, identity mismatches, approval expiry, scope escalation, cancellations, crashes, and revocation failures.

If an item is unmet, document target, credential type, scope, TTL, revocation mechanism, owner, and prerequisites before permitting privileged deployments. Prioritize removing static production credentials from CI variables and binding leases to specific workloads/runs.

## Conclusion

Just-in-time secret issuance limits the duration and scope of deployment credentials. Pipelines must verify workload identity, approval, artifact digest, target, and action before a broker issues a short-lived lease or session with least privilege. Secrets are delivered strictly to required processes and never appear in logs, command lines, caches, or artifacts. Once operations finish, jobs must stop processes and proactively revoke credentials; TTLs, expirations, and lease reapers serve as fallbacks when runners crash or cleanup fails. Audits must link request, identity, scope, target, issuance, and revocation without retaining secret values. Binding issuance and revocation to individual deployments reduces the risk of credentials outliving their necessity and limits blast radius if a job or runner is compromised.
