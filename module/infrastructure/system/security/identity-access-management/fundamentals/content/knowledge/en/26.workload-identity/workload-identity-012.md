# Workload decommissioning: revoking identities when retiring workloads

## 1. Stopping execution does not mean ending access permissions

A Java service being replaced, a batch job finishing its project, or a deployment pipeline being retired all leave behind more than a running process. Service accounts, database permissions, API keys, certificates, identity federation configurations, and issued tokens can continue existing after the workload disappears from monitoring dashboards.

**Workload decommissioning** is the controlled end-of-life process for a workload, including halting execution, terminating the ability to receive new credentials, removing residual access permissions, and retaining evidence for auditing. In IAM, the goal is not merely “deleting an account,” but ensuring the old identity can no longer generate unintended access.

Workloads here can be backend services, virtual machines, containers, scheduled tasks, event-driven functions, automation agents, or CI/CD pipelines. What gets revoked is the **machine identity and its permissions**, not the personal account of the developer who created the workload.

For example, `invoice-exporter` is a batch job using a dedicated principal to read invoices and write reports to object storage. When migrating to a new reporting system, merely deleting the run schedule does not solve the following issues:

- A copy of the job is still running in a standby environment.
- Access keys copied into old configurations still work.
- Tokens issued prior to retirement remain valid.
- Trust policy still lets an old pipeline exchange assertions for new tokens.
- Configuration management systems can recreate the principal and permissions on the next sync.

Complete decommissioning must address each of those access paths.

## 2. Distinguishing terminating an instance from terminating an identity

In autoscaling systems, hundreds of instances can share a single logical identity. Terminating one container does not mean deleting the service account still used by other replicas. Conversely, when an entire service is retired, stopping one instance is insufficient to terminate the logical identity.

| Scenario | Termination scope | IAM considerations |
|---|---|---|
| Replacing a faulty replica | One instance | Cancel instance-specific credentials or sessions if any; keep shared identity for valid replicas |
| Ending a single batch run | One execution | Expire or revoke execution credentials; schedule and identity for future runs may still be needed |
| Pausing a service | Operational activity | Reduce permissions or lock access capability per plan; retain config needed for controlled recovery |
| Replacing a shared identity with separate ones | Old identity after migration | Verify every consumer has migrated before revoking the shared identity |
| Permanently retiring a service | Entire logical workload | Terminate instances, credential-issuance sources, permissions, trust, and configs that could recreate the workload |

Before revoking, clearly answer: **are we ending a single execution, a single environment, or the entire workload?** The answer defines which principals and consumers are in scope.

If an identity is shared, one cannot assume every access bearing that identity comes from the workload being retired. Inventory and migrate valid consumers to other identities before deleting or disabling the shared identity. Do not reassign the exact old identity to a new application merely to avoid configuring permissions.

## 3. Inventorying all paths that grant and use permissions

A useful inventory connects three questions: who proves who the workload is, who issues credentials to it, and which systems accept those credentials?

| Component | Examples | Question to resolve |
|---|---|---|
| Canonical identifier | Principal ID, service account ID, workload subject | Which exact identity is being terminated, and in which environment? |
| Execution sources | Deployment, scheduler, pipeline, trigger, DR system | Where else could the workload still run or restart? |
| Initial attestation mechanism | Federated assertion, machine identity, bootstrap credential | Can the workload still prove identity to the token issuer? |
| Issued credentials | Access tokens, refresh tokens, API keys, certificates | Which credentials remain live, where do they reside, and how are they revoked? |
| Permissions and memberships | Role bindings, groups, ACLs, database grants | Which direct and indirect permissions still grant access? |
| Trust policies | Token exchange rules, subject mappings, cross-environment trust | Which external sources are still allowed to act as this identity? |
| Intermediate access | Database sessions, secret leases, admin sessions | Do open channels continue working after permissions are removed? |
| Configuration sources | IaC, GitOps, job templates, config backups | Will the next reconcile or restore recreate the old permissions? |
| Evidence | Audit logs, approval decisions, verification results | Can we demonstrate which object had revocation applied? |

Do not search solely by display name. The name `invoice-exporter` may exist in multiple environments or be reused. Retirement records should log the platform-provided immutable principal ID, environment, owner, target resources, and associated change ID.

“No access logs seen in seven days” is only one signal. Month-end jobs or standby systems can stay silent longer. Combine logs with deployment configurations, run schedules, owners, and dependency lists. Observation windows must match the workload's actual operational cycle.

## 4. Three different actions: stopping new issuance, blocking permissions, and handling issued credentials

Plans often fail by treating all revocation actions as equivalent. In practice, three layers must be resolved separately.

### 4.1. Terminating the ability to obtain new credentials

This stops the workload from continuing to acquire new keys, tokens, certificates, or leases. Measures can include disabling the principal, removing token-exchange permissions, removing workload-specific federation mappings, or revoking bootstrap credentials.

With workload federation, deleting only a local secret may have no effect: the workload can still fetch fresh assertions from the trusted source and exchange them for target tokens. The trust rule or token-exchange permission bound to the retired workload must be addressed directly.

Do not remove an entire shared identity provider simply because one workload retires. Revocation must target the exact subject, trust relationship, or binding in scope; other consumers of that provider may still be valid.

### 4.2. Removing access permissions at decision enforcement points

A cryptographically valid token does not guarantee data-read permission remains. Resources may check current permissions, local policies, or permissions embedded in the token, depending on architecture.

Therefore, inventory and remove permissions on every target system: object storage, databases, message brokers, internal APIs, secret stores, and managed services. Removing a role in central IAM may not delete a separately created database user or ACL.

Indirect permissions also matter: the principal may still belong to a group, be able to assume another role, or be able to call an intermediary service that performs operations on its behalf. Revoking one visible grant may not sever all access paths.

### 4.3. Handling already-issued credentials and existing sessions

Issued credentials have their own lifecycles. Some systems support immediate revocation; others check only signature and expiration, allowing credentials to remain accepted until expiration unless an additional blocking mechanism exists.

| Credential or session type | What to verify when decommissioning |
|---|---|
| API key or static secret | Disabled or deleted at the verifier; deleting copies in config does not invalidate leaked copies |
| Refresh token | Revoked ability to obtain new access tokens; also handle already-issued access tokens |
| Self-contained access token | Whether receivers check revocation or current permissions; if not, apply suitable blocking or wait out real expiration |
| Online-checked token | Whether inactive status is enforced by receivers, and whether caches delay it |
| mTLS certificate | Where it is still accepted; whether revocation, status checks, or allowlists are enforced |
| Dynamic credentials or leases | Whether leases can be revoked; whether backend accounts or sessions have been handled |
| Database sessions or long-lived connections | Whether removing permissions or locking accounts terminates open sessions, or if sessions must be closed separately |

Do not rotate an organization-wide signing key merely to retire one workload if narrower revocation exists. That action can disrupt many out-of-scope systems. Similarly, deleting a shared trust anchor to block one certificate is a far broader change than revoking one workload's identity.

The rule to remember is: **stopping new issuance does not automatically cancel old credentials; deleting local credentials does not automatically remove permissions; deleting a principal does not guarantee all open sessions end immediately**.

## 5. Controlled decommissioning procedure

The procedure below applies to planned retirement. If compromise is suspected, priorities must shift to block dangerous access immediately.

### Step 1: Confirm scope, owner, and exit criteria

Document which workload will stop, which environments are involved, which identities are in scope, cutover timing, and the accountable person. Identify shared consumers, infrequent schedules, standby systems, and parties taking over remaining data or work.

Exit criteria should describe verifiable behavior, such as “old principal cannot obtain new credentials or read the invoice store,” rather than merely “delete service account ticket completed.”

### Step 2: Migrate dependencies and drain work

Shift traffic, schedulers, or producers to the replacement workload. Let valid in-flight tasks complete or cancel them per plan. For queue consumers, clearly define how held messages and retries are handled to avoid business data loss or duplicate processing.

The replacement workload should have its own verified identity and permissions before cutover. Copying the old workload's credentials verbatim prevents later revocation from cleanly separating the two systems.

Do not leave broad permissions indefinitely just because “rollback might be needed.” If a recovery window is required, set an expiration, an owner, and a least-privilege re-grant procedure.

### Step 3: Stop execution sources and recreation sources

Stop deployments, schedules, triggers, and pipelines in scope. Also check autoscaling, retry mechanisms, schedules in DR environments, and backup restoration workflows.

Update configuration sources that automation treats as desired state. Deleting resources directly while IaC or GitOps still declares them causes resources and permissions to reappear on the next sync.

Ordering between updating config sources and direct changes must fit the deployment mechanism. The goal is to leave no window where automation accidentally restores old state during revocation.

### Step 4: Block new credential issuance and revoke permissions

Close the inventoried new-issuance paths: principal, federation bindings, impersonation permissions, bootstrap credentials, or secret-read permissions. Then handle grants at target resources per the revocation plan.

During a controlled cutover window, these steps may need coordination so remaining work finishes. However, the “no new issuance” cutoff must be explicit; after that moment, do not renew credentials for the workload simply because an old process keeps retrying.

Revoking permissions at resources and blocking new issuance complement each other. If target systems still accept permissions embedded in old credentials, add handling in the next step.

### Step 5: Revoke issued credentials and terminate sessions

Disable static keys, revoke refresh tokens and leases, handle certificates, and close sessions requiring termination. For tokens that cannot be revoked individually, evaluate receiver-side blocking paths and the latest possible expiration time.

Do not infer the safe cutoff time solely from current TTL settings. Tokens issued prior to a configuration change may carry a different lifetime. Account for actual remaining credentials, caches, policy propagation latency, and clock skew allowed by authentication mechanisms.

If you cannot be certain which credentials remain live, do not record that blocking took immediate effect. Maintain constraints at target systems or appropriate blocking measures until sufficiently reliable evidence exists.

### Step 6: Verify before deleting remaining identifiers

Test both obtaining new credentials and using already-issued credentials. Negative tests must be performed within authorized scope, against test resources, or in ways causing no business side effects. Do not paste real secrets or tokens into tickets as evidence.

Verify that replacement workloads and valid consumers still operate. Revoking the right target is part of completion; breaking an unmigrated shared identity indicates scope was left unresolved.

Only after meeting established criteria should remaining principals, mappings, or IAM resources be deleted if platform and retention policies permit. Some systems need to retain a principal in a disabled state temporarily to preserve log links or handle legacy references. That must be a state with an owner and a cleanup deadline, not a forgotten account.

### Step 7: Clean up credential copies and store evidence

Delete in-scope credential copies in secret stores, deployment configs, pipeline environment variables, and appropriate operational stores. This reduces future reuse or leak risk, but must follow or coincide with disabling at the issuer; do not confuse cleaning up copies with revoking credentials.

Record the principal identifier, time new issuance was blocked, time permissions were removed, verification results, and audit log references. Keeping secrets is not required to prove secrets were revoked. Evidence can use credential IDs, certificate fingerprints, or event IDs instead of secret values.

## 6. Example: retiring the invoice-export batch job

Suppose `invoice-exporter` runs nightly in production. It reads the invoice database, retrieves dynamic credentials from a secret store, and writes files to a reporting bucket. A new system `reporting-events` has taken over this function with its own identity.

Through inventory, the operations team finds four access paths for the old identity:

1. A primary scheduler and a standby scheduler can start the job.
2. A federation binding lets the job exchange assertions for a secret-store access token.
3. The database has leased dynamic accounts and still holds open sessions.
4. The bucket has a grant for the old principal, plus a static key sitting in a long-dormant maintenance pipeline.

If the team deletes only the service account in the job-running platform, the static key or database sessions can remain independent access paths. Remediation must follow every discovered path.

| Milestone | Change | Expected evidence |
|---|---|---|
| Pre-cutover | Shift work to `reporting-events`, verify output data | New system covers full scope; owner confirms old job has no remaining duties |
| Stop execution | Disable both schedulers, terminate runs, and update deployment configs | No old executions remain; reconcile does not recreate schedules |
| Block new issuance | Remove old job's dedicated binding and dynamic-credential permissions | Requests by old identity for new credentials are denied by policy |
| Revoke existing access | Revoke leases, handle database sessions, disable static key, and remove bucket grant | Old credentials or sessions no longer produce unauthorized access |
| Observe and confirm | Monitor retries, verify replacement system | No unintended successful access; old retry errors traced to source |
| Closeout | Clean up configs and principal per retention policy | No recreation sources remain; record has IDs, timestamps, and outcomes |

The names and milestones in the example are an illustrative model. No single waiting interval fits every system: confirmation time depends on credential lifecycles, session traits, job cycles, and evidence latency.

## 7. Verifying via observable results

A “connection failed” check does not prove IAM revoked properly. Failures can stem from DNS, network paths, or a temporarily down service. During verification, distinguish infrastructure errors from authentication or authorization denials.

A verification suite typically covers these groups:

- **New issuance:** the old principal cannot obtain tokens, renew credentials, or exchange assertions via previously allowed paths.
- **Resource permissions:** operations representing old permissions are denied at corresponding resources; do not test only signing in to the IAM system.
- **Old credentials and sessions:** issued keys are disabled; tokens, certificates, leases, and long-lived connections are handled per each system's actual mechanisms.
- **Recreation:** schedulers, pipelines, restores, or routine reconciles do not restore the workload alongside old permissions.
- **Still-valid subjects:** replacement workloads and out-of-scope consumers continue performing required business work.
- **Audit:** revocation decisions and verification runs have timestamps, principal IDs, and reconcilable outcomes.

Audit logs must be viewed alongside log ingestion latency and resource logging coverage. Absence of successful access logs is meaningful only when you know log coverage is sufficient, observation time is appropriate, and tests actually traversed the access paths under inspection.

Closing conditions can be expressed with the following pseudocode; this is not a specific platform's API:

```text
close_decommission_request when:
    no unintended execution sources remain in scope
    AND no new credential-issuance paths remain for old workload
    AND old permissions have been removed or blocked at target systems
    AND issued credentials/sessions have been revoked or verified expired
    AND automation does not recreate removed identities and permissions
    AND valid dependencies have been migrated or confirmed unused
    AND verification evidence has been stored
```

If a condition is not yet met, document what remains, active mitigations, and the accountable person. Do not close the work simply because the object disappeared from one admin console.

## 8. Incident case: block access first, finish cleanup after

When suspecting a workload or credential is compromised, do not wait to drain business traffic as in a normal retirement. Prioritize blocking access, halting new credential issuance, disabling affected credentials, and handling active sessions per incident scope.

Evidence collection and isolation must be coordinated so dangerous access is not prolonged. Do not immediately wipe all logs or deployment trails, as they help determine which credentials were used, which resources were accessed, and what else needs revocation.

After blocking, still finish commonly missed items: indirect permissions, accounts on target systems, automated recreation sources, and standby configs. Disabling one leaked key does not guarantee the attacker did not create other credentials or permissions earlier; incident investigation determines additional check scope.

If business recovery is needed, use verified-clean deployments and credentials with least privilege. Do not restore the exact suspected-compromised credentials from backup to bring the system back online.

## 9. Common mistakes

### Deleting the workload while keeping the principal “just in case”

Abandoned principals accumulate permissions and lack real operational ownership. If a waiting period is needed, move to a blocked state with a clear handling deadline. Exceptions retaining permissions require specific justification and an end date.

### Deleting secrets only from the secret store

A copy of the secret may still sit on runtime machines, in pipelines, or outside the system. Copies lose access capability only when the verifier stops accepting them. Revoking at the verifier and cleaning up copies are two separate tasks.

### Assuming all access tokens are canceled when deleting an account

This depends on how resources verify tokens and policy. For tokens accepted independently via signatures and expiration, verify blocking mechanisms or wait out expiration instead of inferring from account state.

### Missing identity federation and impersonation rights

Revoking existing credentials while leaving new-issuance paths open lets the workload return with different credentials. Block in-scope trust, mappings, and impersonation rights as well.

### Deleting a shared identity before separating consumers

This breaks other workloads and forces operations to hastily restore permissions. Inventorying and migrating valid consumers beforehand enables accurate revocation while reducing reasons to keep shared identities.

### Letting automation restore old permissions

Manual changes can be overwritten by IaC, GitOps, or a maintenance pipeline. Completing decommissioning includes fixing desired state and checking related automation cycles.

### Reusing a name and assuming all old permissions are gone

Platforms bind permissions to IDs or names differently. A binding referencing a name or subject may continue matching a new object. Before reusing a name, check policies still referencing it and separate historical identifiers from new ones.

### Deleting evidence along with the account

Deleting a principal does not replace audit retention policies. Retain enough identifiers and timestamps so old logs remain explainable after the object no longer exists.

## 10. Making decommissioning the final part of the workload lifecycle

Decommissioning is easier when identities are designed with an owner, environment, purpose, and lifetime from initial issuance. Short-lived credentials, least privilege, per-workload identity separation, and centralized auditing all reduce the number of paths to handle at retirement.

However, short-lived credentials do not eliminate the need for revocation. If new-issuance sources stay open, the workload can obtain new credentials continuously. If permissions live in another system or open sessions outlive tokens, handling is still needed there.

A workload completes its IAM lifecycle only when it no longer executes unintentionally, cannot receive new credentials, cannot use old permissions, and is not automatically recreated with access rights. Evidence of those conditions—rather than merely confirming an account deletion—is the basis for closing the task.
