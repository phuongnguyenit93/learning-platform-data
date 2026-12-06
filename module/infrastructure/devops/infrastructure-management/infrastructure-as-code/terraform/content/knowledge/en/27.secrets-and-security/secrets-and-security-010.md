# Responding When Tokens or State Are Exposed and Assessing Blast Radius

## 1. Why Does Terraform Need a Dedicated Incident Response Process?

An exposure of a token or Terraform state can simultaneously impact data security, infrastructure modification rights, and operational reliability. Tokens can grant access to APIs, cloud accounts, CI/CD systems, or secret managers. State can reveal network topology, resource identifiers, endpoints, outputs, and sensitive values saved by providers.

When an incident is detected, teams must quickly restrict ongoing access, identify affected data and systems, revoke at-risk credentials, preserve evidence, and restore a secure deployment workflow. Deleting a file from a repository or re-running `terraform apply` is not enough to close the incident.

This lesson focuses on two common scenarios:

- **Token exposure:** a credential could be used to call APIs or assume roles without authorization.
- **State exposure or tampering:** state data was read by an unauthorized party, or state integrity can no longer be trusted.

Both scenarios can occur together. For example, a CI artifact containing both a saved plan and logs can expose state-derived data alongside a token printed during execution. Assess each data type and access path independently.

## 2. Distinguishing Token Exposure, State Exposure, and State Tampering

| Incident | What May Be Affected | Primary Risk |
| --- | --- | --- |
| Token/API key exposed | The identity and API permissions represented by the token | Unauthorized actors can call APIs, read data, or alter resources within scope |
| Terraform state exposed | Stored resource attributes, outputs, endpoints, metadata, and sensitive values | Exposure of internal details, application secrets, or infrastructure structure |
| Backend credential exposed | Access to state storage/backend | Reading, downloading, altering, or deleting state and backups within granted rights |
| Saved plan/plan JSON exposed | Planned values, inputs, and information required to execute the plan | Exposes sensitive data and deployment details; artifact could be misused outside procedure |
| State modified or replaced | Bindings, resource addresses, metadata, and state contents | Terraform may plan inaccurately, miss resources, or propose destructive changes |
| Both token and state exposed | Infrastructure data and API access rights | Actor understands system structure and also holds permissions to operate on it |

Do not assume state always holds provider access keys. Terraform state usually stores resource, data source, and output data; backend/provider credentials are typically supplied via separate authentication mechanisms. However, if credentials were passed into a resource, data source, output, or other persisted configuration, those values can appear in state or plans. Identify the exact credential type and its flow.

State exposure is a security incident even if no cloud credential leak is observed. Conversely, unexposed state does not mean tokens in logs or pipelines remain safe.

## 3. Recognizing Incident Indicators

Common indicators include:

- Secret scanner flags a token in a Git diff, commit history, or pull request.
- A token appears in CI logs, shell traces, crash logs, or provider error messages.
- A saved plan, plan JSON, state backup, or `terraform.tfstate` file is downloaded by an unknown account.
- The backend logs unusual reads, writes, deletions, or permission changes.
- API calls originate from an IP, principal, runner, or time outside deployment schedules.
- Cloud audit logs show IAM, network, storage, or resource changes unlinked to any ticket/PR.
- State version/serial changes outside approved pipelines.
- A plan suddenly proposes massive destroys or replacements without matching HCL changes.
- Resources are imported, dropped from management, renamed in state, or vanish unexpectedly.

An unusual plan alone does not prove state tampering; it may stem from drift, a provider upgrade, or configuration edits. However, when combined with abnormal backend access or token indicators, open an incident and verify before running apply.

## 4. Activating an Incident and Assigning Responsibilities

When reasonable evidence points to token or state exposure, open an incident under your organization's security procedure. Designate a coordinator so multiple teams do not alter credentials or state in conflicting ways.

Typical roles involved:

| Role | Responsibility |
| --- | --- |
| Incident commander | Coordinate decisions, severity, scope, and response timeline |
| Security/IAM owner | Assess tokens, identities, permissions, audit logs, and revoke credentials |
| Terraform/platform owner | Halt affected pipelines, secure backends, and inspect state and plans |
| Cloud/service owner | Verify live resources, service impact, and data impact |
| CI/CD owner | Inspect runners, jobs, secret injection, artifacts, and pipeline permissions |
| Evidence custodian | Preserve logs/artifacts needed for investigation and manage evidence access |

For incidents involving production, customer data, or administrative rights, trigger the corresponding escalation process. Never post tokens, full state, or plan JSON in broadly accessible chat channels or tickets.

## 5. Prioritized Response Steps

General sequence:

1. **Confirm and classify:** identify the type of token/state/artifact exposed, timing, and discovery source.
2. **Contain access:** lock sharing permissions, revoke public links, and restrict affected artifacts, backends, or runners.
3. **Revoke at-risk credentials:** disable/revoke exposed tokens or access keys; replace backend credentials if those credentials leaked.
4. **Preserve evidence:** save metadata, audit logs, commit IDs, artifact IDs, and protected investigation copies.
5. **Scope exposure:** locate all copies and every system/role accessible via the credential or state.
6. **Inspect activity:** correlate audit logs, API calls, state versions, and resource changes.
7. **Recover safely:** issue new credentials, fix storage sources, and verify state and live infrastructure.
8. **Post-recovery verification:** run a reviewed plan, check for drift, and confirm access restrictions hold.
9. **Close incident:** document root cause, impact, decisions, evidence, and recurrence prevention.

If a token remains valid and could be abused, prioritize revoking/disabling it immediately per procedure. Do not delay revocation just to finish collecting logs; preserve available evidence before or alongside containment whenever feasible.

## 6. Responding to an Exposed Token

Handle tokens based on credential type and actual permissions, not just variable names. Examples include cloud access keys, session tokens, OIDC tokens, personal access tokens, secret manager API keys, Terraform platform tokens, or CI system tokens.

Key steps:

1. Identify the issuer, principal, token ID, or key ID without copying the secret value into tickets.
2. Check scope, roles, resources, account/project, and validity window.
3. Disable or revoke the exposed token/key at the issuing system.
4. If the token spawns sessions or child credentials, check session revocation capabilities and invalidate derived credentials per platform mechanics.
5. Issue replacement credentials via secret manager or workload identity with least privilege.
6. Update token consumers, check pipelines/apps, and confirm no jobs still use the old value.
7. Inspect audit logs from the earliest possible exposure time through revocation.
8. Monitor for failed authentications or attempted reuse of the old token.

Do not merely delete the token from the current file. The token may already reside in Git history, forks, clones, caches, artifacts, runner logs, or shell history. Revoking invalidates the old value at the issuer; cleaning up copies remains necessary but never replaces revocation.

## 7. Assessing Token Blast Radius

To determine blast radius, answer:

- Which user, workload, service principal, or runner received the token?
- Does the token hold permissions to read, write, delete, assume roles, or create other credentials?
- Which accounts/projects/subscriptions can the token access?
- Does the token have permission to read backend state, backups, or artifacts?
- Can it access secret managers, registries, repositories, or CI systems?
- What is the token's lifetime, and can it mint longer-lived sessions?
- When and where did the token first appear, and who could have downloaded it?
- Which API calls appear in audit logs during the suspected window?

Inventory all resources, services, and data reachable by that principal. Distinguish granted permissions from observed actions: a token with destroy rights does not prove a destroy occurred, yet remains a risk requiring mitigation.

If audit logs are incomplete or retention does not span the full window, explicitly record the investigative gap. Never conclude "no access occurred" based on missing logs from incomplete sources.

## 8. Responding to Exposed Terraform State

Exposed state can reveal far more than a resource list. Depending on providers and modules, state may contain:

- Resource IDs, ARNs, project IDs, account IDs, and service names.
- IP addresses, hostnames, endpoints, ports, and network topology.
- Usernames, connection strings, certificates, or authentication attributes stored by resources.
- Sensitive outputs or data source values.
- Tags, policies, role mappings, and dependency relationships.
- Environment details, naming conventions, and deployment structure.

When state is exposed:

1. Identify the accessed state file, backend, workspace, object key, and version.
2. Revoke or restrict read permissions of unauthorized principals.
3. Inspect backend access logs, object access logs, download events, and share links.
4. Identify which secrets actually reside in state and which systems accept them.
5. Rotate/revoke secrets with evidence or reasonable likelihood of exposure.
6. Check state copies: versioning, backups, local downloads, artifacts, and caches.
7. Evaluate whether exposed infrastructure details require changes to networking, access policies, or monitoring.
8. Reapply backend least-privilege permissions and confirm encryption/versioning/locking.

There is no need to rotate every password in the organization merely because one state file was downloaded. Classify the values actually present in state, the rights they represent, and their usability. However, if you cannot determine what state contains or where it was copied, escalate the investigation and coordinate with the security owner.

## 9. Responding When State May Have Been Modified

State modification is an integrity issue, distinct from unauthorized reading. Someone with unauthorized write access can alter bindings, resource addresses, metadata, or state values to make Terraform misinterpret remote infrastructure.

Indicators:

- State version or serial changes unlinked to an approved run.
- Backend audit logs show Put/Write/Delete actions from an unfamiliar principal.
- Resource addresses disappear or point to different IDs without valid migrations.
- Plans propose recreating or destroying many resources despite unchanged HCL.
- State lineage/metadata mismatches prior records.
- Unusual `state push`/`import`/`mv`/`rm` activity.

When state tampering is suspected:

- Halt applies and any jobs capable of writing the affected state.
- Restrict backend write permissions; block other pipelines from continuing to update state.
- Preserve the current state version and prior versions in a controlled evidence store.
- Reconcile state against audit logs, plan/apply runs, and cloud inventory/APIs.
- Verify actual remote infrastructure before deciding how to restore state.
- Restore state only from a trusted version via an owner-approved procedure.

Never blindly run `terraform state push` with an old backup file. An old state may omit resources created after the backup or hold stale bindings. State recovery must reconcile remote objects, lineage, serials, resource addresses, and legitimate post-backup changes.

## 10. Preserving Evidence Without Leaking More Data

Evidence helps identify root cause and scope. However, investigations themselves can create extra copies of secrets or state.

Record:

- Incident ID, discovery timestamp, and discoverer.
- Affected repository, commit SHA, PR ID, and pipeline run ID.
- Artifact name, object key, state version/serial, and timestamps.
- Principal/role/token ID or key ID; never store the token value.
- Audit events, source IPs, API actions, and outcomes.
- Hashes of evidence files and their controlled storage location.
- List of containment actions, approvers, and timestamps.

If a copy of state/plan must be retained for analysis, store it in an encrypted investigation repository with restricted access and download auditing. Never paste state contents into tickets, emails, or chat. When extracting an attribute, extract the bare minimum and scrub secrets before sharing.

Retain evidence per incident/legal-hold policy. Never delete logs or artifacts needed for investigation until the evidence custodian confirms proper preservation.

## 11. Finding Everywhere a Token or State May Have Been Copied

A value can exist across multiple layers after initial exposure. Your search scope should include:

| Source | Examples to Check |
| --- | --- |
| Git repository | Working tree, commit history, tags, branches, pull request diffs, and forks |
| Developer workstations | Shell history, editor backups, local `.terraform`, tfvars files, and downloads folders |
| CI/CD | Job logs, debug traces, environment dumps, runner workspaces, and caches |
| Artifact store | Saved plans, plan JSON, state backups, crash logs, and archives |
| Backend | Current state, object versions, snapshots, replication, and access logs |
| Secret manager | Older versions, audit events, token access, and secret replication |
| Ticketing/chat systems | Attachments, pastes, share links, and comments |
| Observability systems | Log aggregation, tracing, error reports, and crash dumps |

For each copy, record its owner, access permissions, retention window, and remediation action. Deleting copies does not invalidate credentials; revocation/rotation remains mandatory whenever a secret is usable.

## 12. Inspecting Audit Logs and Observed Activity

Correlate the potential exposure window against logs from relevant systems:

- Cloud audit logs: principal, API action, resource, source IP, user agent, and result.
- Backend/storage logs: reads, writes, lists, object deletes, ACL/policy edits, and versions.
- CI/CD audits: job triggers, actors, runners, environment approvals, artifact downloads, and secret access.
- Git audits: clones, fetches, forks, token usage, and repository permission changes.
- Secret manager audits: secret reads, version access, token creation, and rotations.
- Terraform platform audits: workspace/run access, state downloads, and token operations where provided.

Search for sensitive actions such as creating access keys, assuming roles, altering IAM policies, modifying network exposure, reading databases, downloading state, or minting new tokens. Check whether actions match approved pipelines and change requests.

If logs have gaps, note the missing sources and time ranges. Blast radius conclusions must state both confirmed findings and possibilities that cannot be ruled out.

## 13. Recovering and Verifying Terraform State

Once access is under control, determine whether the current state is trustworthy.

Reference procedure:

1. Confirm no legitimate Terraform process is actively writing state.
2. Identify the backend, state key, workspace, and current version.
3. Preserve the current version and prior versions.
4. Reconcile state against cloud inventory/APIs and approved apply runs.
5. Identify missing, extra, or invalidly altered resource bindings.
6. Select a trusted state version or plan binding repairs per Terraform guidance.
7. Execute state operations during a change window with locking and approvals.
8. Run a plan to inspect what Terraform proposes against the recovered state.
9. Review every create/update/replace/destroy before running apply.
10. Confirm state and remote infrastructure match after recovery.

Do not use legacy `terraform refresh` as a blind fix for state. Use `terraform plan -refresh-only` to review proposed state updates; run `terraform apply -refresh-only` only after deciding to accept observed remote data into state.

If a trustworthy state version cannot be identified, halt apply and engage the Terraform/platform owner alongside the cloud owner to plan recovery. Never manually edit state JSON in a text editor or overwrite the backend with an unverified backup.

## 14. Recovering After Token Exposure

After revoking the old token, verify all workloads have switched to new credentials:

- Update the secret manager or workload identity configuration.
- Grant new permissions with accurate scope, resources, and lifetimes.
- Update pipeline variables/secret references if legacy mechanisms remain.
- Restart or redeploy workloads if credentials are loaded at startup.
- Verify new jobs operate properly using the new credentials.
- Confirm the old token is rejected or expired at the issuer.
- Check that no unexpected child credentials or sessions remain valid.
- Monitor audit logs post-rotation to catch reuse attempts.

Never commit a new token to replace an exposed one. Whenever possible, migrate from long-lived keys to OIDC/workload identity or short-lived credentials. If a static secret is unavoidable, use a secret manager, restrict read access, and schedule rotation.

## 15. Classifying Severity and Impact Scope

Incident severity should reflect usability, privileges, data sensitivity, environment, and access evidence:

| Severity | Example | Action |
| --- | --- | --- |
| Critical | Production admin token exposed with signs of use; state tampering misaligning critical resources; sensitive secret data made public | Immediate incident response, revoke/containment, escalate to security and service owners |
| High | Production write token exposed with no observed activity yet; production state containing sensitive secrets downloaded by unknown principal | Emergency revocation/restriction, audit investigation, and state/infrastructure verification |
| Medium | Narrow-scoped sandbox token or test state exposed containing internal data needing protection | Rotate/revoke, inspect copies, audit, and remediate per SLA |
| Low | Access-restricted artifact containing no usable secrets and exposing only low-sensitivity metadata | Record, evaluate evidence, and fix storage weakness |

These are example classifications; apply your organization's severity matrix and internal reporting rules. Never downgrade severity solely because no anomalous API calls were seen if logs are incomplete or the token remains valid.

## 16. Sample Response Playbook: Token Printed in CI Log

Suppose an API token is printed in a Terraform pipeline log:

1. Stop or restrict jobs/runners that could continue printing or using the token.
2. Identify the issuer, token ID, scope, and owner without copying the token into the incident ticket.
3. Revoke the token at the issuing system; if the token represents a session, terminate the session per issuer mechanics.
4. Restrict log and artifact read access; preserve evidence in an investigation store.
5. Search logs, artifacts, caches, and shared copies across the relevant timeframe.
6. Inspect API audit logs to determine whether the token was used.
7. Issue new credentials or migrate to OIDC/short-lived identity.
8. Update the pipeline, disable shell tracing, and fix the step that printed the secret.
9. Re-run the pipeline in a protected environment and verify the new token works.
10. Confirm the old token is rejected, enforce log retention restrictions, and document the incident.

Deleting or redacting logs may be necessary to prevent further exposure, but only after preserving required evidence per incident procedure.

## 17. Sample Response Playbook: Production State Downloaded

Suppose audit logs show production state was downloaded by a principal outside the operations team:

1. Confirm object key, version, principal, timestamp, and access origin.
2. Revoke or restrict that principal's backend read permissions.
3. Check whether the principal had permissions to download backups, plan artifacts, or state from other workspaces.
4. Preserve backend access logs, object versions, and download metadata.
5. Identify the accessed state version and attributes/outputs likely holding secrets.
6. Cross-check secrets in state against the secret manager and rotate potentially exposed values.
7. Inspect cloud audit logs for any usage of exposed secrets or infrastructure details.
8. Verify whether current state was modified or only read; compare versions/serials and legitimate runs.
9. Review backend encryption, RBAC, versioning, access logging, and pipeline permissions.
10. Run a plan once permissions are restored to confirm state and remote infrastructure remain consistent.

Download state for investigation only into a controlled store. Never share state files across the whole team or attach them to standard tickets.

## 18. What Not to Do During Response

- Do not simply delete the token from the current file and consider the incident closed.
- Do not paste tokens, state, or plan JSON into chat/tickets for others to inspect.
- Do not keep using a suspected-exposed token during investigation.
- Do not rotate unrelated secrets without dependency checks; uncoordinated rotation can cause outages.
- Do not delete audit logs or evidence artifacts before preserving them per procedure.
- Do not run `terraform apply` before knowing whether state is trustworthy.
- Do not blindly `terraform state push` an old backup.
- Do not edit state JSON directly in a text editor.
- Do not disable state locking so multiple people can recover simultaneously.
- Do not assume state exposure guarantees provider credentials are inside state.
- Do not conclude there was no unauthorized access when logs are incomplete.
- Do not treat one successful plan as sole proof that the incident is resolved.

## 19. Incident Reporting and Closure Evidence

An incident record should include:

| Field | Contents |
| --- | --- |
| Incident ID | Unique incident identifier |
| Secret/state type | Token, backend credential, state, plan, output, or log |
| Exposure source | Git, CI log, artifact, backend, workstation, or other system |
| First/last known exposure | Potential exposure window |
| Principal and scope | Identity, role, account/project, and associated permissions |
| Containment | Revocation timestamp, permission restrictions, and sharing locks |
| Blast radius | Affected data, state, resources, accounts, and services |
| Audit findings | API events, backend access, pipeline runs, and confirmed actions |
| Recovery | New credentials, state recovery, fixed policies and configurations |
| Validation | Old token invalidated, trustworthy state, reviewed plan, and health checks |
| Follow-up | Owner, due date, new controls, and lessons learned |

When closing the incident, document what was confirmed, what cannot be ruled out, missing log sources, and who accepts residual risk. Never include secret values in the report; record only token IDs/key IDs or references to the secure evidence store.

## 20. Checklist for Responding to Exposed Tokens or State

- [ ] Incident opened and coordinator assigned.
- [ ] Distinguished token leak, state leak, backend credential leak, or state tampering.
- [ ] Identified issuer/principal, scope, backend, workspace, and environment involved.
- [ ] Contained access permissions and revoked at-risk tokens.
- [ ] Preserved audit logs and evidence metadata in a controlled store.
- [ ] Searched for copies across Git, CI, artifacts, backends, caches, and tickets/chat.
- [ ] Inspected API audits, backend access, and CI/CD audits over the suspected window.
- [ ] Identified which secrets actually reside in state/plans/logs and require rotation.
- [ ] Checked state version/serial and state integrity.
- [ ] Reconciled state against remote infrastructure before recovery.
- [ ] Issued new least-privilege credentials and verified old tokens are rejected.
- [ ] Audited pipelines, runners, backend RBAC, encryption, locking, and retention.
- [ ] Ran a reviewed plan post-recovery; avoided applying untrusted state.
- [ ] Documented blast radius, investigation limits, owners, and follow-up actions.

## 21. Conclusion

When a token or Terraform state is exposed, distinguish credentials that grant API access from state containing infrastructure descriptions and sensitive values. State does not hold provider access keys by default, yet can still reveal application secrets, endpoints, network structure, and outputs. If state was modified, risks also include inaccurate planning or broken links to remote resources.

Open an incident, restrict access, revoke at-risk credentials, preserve evidence, and hunt down copies across Git, CI, artifacts, backends, backups, and logs. Determine blast radius by comparing principal permissions against actual audit events. Before resuming deployments, verify state via version history, cloud inventory, and a reviewed plan; never overwrite state with an old backup without reconciliation. An incident should close only once old tokens are invalidated, state/infrastructure are trustworthy, impact scope is documented, and remediation actions have clear owners.
