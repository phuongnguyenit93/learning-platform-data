# Revoking Runners and Credentials Upon Decommissioning

In the **DEVOPS_DELIVERY_AUTOMATION_CI_CD_GITLAB_CI** module, learners practice designing GitLab CI/CD pipelines using `.gitlab-ci.yml`, from jobs, stages, rules, and runners to building, testing, packaging, and deploying. A runner executes source code and can access internal networks, registries, artifacts, and credentials granted to jobs. When a runner is no longer used, the organization must revoke its connection permissions, stop runner manager processes, and handle credentials previously used on that machine.

This lesson explains how to decommission a runner in a planned manner, how to respond when a token or runner machine is compromised, and how to verify that revocation is complete. After this lesson, learners can:

- Distinguish pausing a runner, deleting a runner record, and revoking a runner authentication token.
- Inventory dependent projects, jobs, runner managers, and credentials before decommissioning a runner.
- Execute a runner decommissioning procedure ordered to minimize disruption and revoke access.
- Distinguish runner authentication tokens from secrets provided to job scripts.
- Revoke or rotate related CI/CD variables, deploy keys, deploy tokens, and cloud credentials.
- Clean up configuration, caches, and runtime resources on the runner host in a controlled way.
- Respond rapidly when a runner or token is compromised and verify it can no longer pick up jobs.

## 1. Why Must Runners Be Revoked Upon Decommissioning?

An active runner can continue picking up jobs as long as it remains permitted by GitLab and has a connected runner manager. The runner machine may also retain configuration, tokens, caches, workspaces, temporary files, and credentials used by jobs. Merely shutting down the machine or uninstalling GitLab Runner can leave the runner record and token active on the GitLab side.

Runner decommissioning commonly occurs when:

- Replacing a virtual machine, physical server, or Kubernetes cluster.
- Migrating jobs to shared runners or another CI platform.
- Sunsetting a project or retiring a deployment environment.
- An older runner is unpatched, no longer meets security requirements, or lacks an owner.
- A runner manager is found compromised or a runner authentication token is exposed.

Complete revocation prevents the old runner from picking up future jobs, reduces the risk of token reuse, and avoids leaving stale credentials on unmanaged machines.

## 2. Distinguishing Pause, Delete, and Revoke

These actions serve different purposes:

| Action | Primary effect | When to use |
| --- | --- | --- |
| Pause runner | Temporarily stops accepting new jobs per GitLab settings. | Maintenance, migration, or starting a job drain phase. |
| Resume runner | Allows the runner to resume picking up matching jobs. | Restoring after maintenance when the runner remains trusted. |
| Delete runner record from GitLab | Removes the runner from management scope and prevents continued use under the deleted record. | Permanent decommissioning or replacing the runner with a new identity. |
| Reset/revoke runner authentication token | Invalidates the old token per GitLab's token management mechanism. | Token exposed or needing rotation while keeping the runner record. |
| Stop GitLab Runner/runner manager | Stops the process connecting and executing jobs on the machine. | Decommissioning one manager or shutting down the entire runner infrastructure. |
| Uninstall application and delete local config | Removes software, tokens, and data on the machine. | Completing decommissioning on a host, VM, or node. |

Pausing is only a scheduling control. It does not delete the runner record, does not revoke the token, and does not necessarily stop running jobs. Deleting a runner record also does not automatically revoke separate credentials used by scripts, such as cloud tokens or SSH keys stored in CI/CD variables.

If moving a runner to a new host while retaining the runner identity, use the token reset/rotation workflow and update authorized managers. If decommissioning permanently, delete the runner record or revoke the token per GitLab's workflow while stopping and cleaning up all managers.

## 3. Inventorying Information Before Decommissioning a Runner

Before changing status, identify what the runner serves. A group or instance runner can be used by many projects; a single runner record can also be served by multiple runner managers. Shutting down just one machine is insufficient if other managers remain connected under the same runner identity.

Your inventory checklist should include:

| Item | Details to identify |
| --- | --- |
| Runner record | ID, name, project/group/instance scope, tags, status, and protected setting. |
| Runner managers | All hosts, VMs, containers, or pods running GitLab Runner with the matching configuration. |
| Jobs and projects | Which projects use the runner, job types, schedules, and pipelines depending on those tags. |
| Executor | Shell, Docker, Kubernetes, or other executor; attached volumes, sockets, workspaces, and resources. |
| Runner credentials | Runner authentication token, `config.toml` location, service account permissions, and infrastructure access info. |
| Job secrets | Project/group/instance CI/CD variables, deploy keys, deploy tokens, cloud credentials, SSH keys, registry credentials, and service accounts. |
| Locally stored data | Caches, workspaces, temporary files, images/containers, volumes, and logs that may contain sensitive data. |

Check both runners assigned directly to a project and shared runners from groups or the instance. If the runner carries tags like `deploy-staging` or `production`, identify which jobs will migrate to other runners and verify that replacement runners hold appropriate permissions.

## 4. Planned Runner Decommissioning Workflow

For a runner that remains trusted with no signs of compromise, decommission in the following order:

1. **Plan job migration.** Select a replacement runner; verify scope, tags, executor, images, network access, and deployment permissions.
2. **Update job configuration.** Adjust tags or related settings in `.gitlab-ci.yml` if needed. Run representative test jobs on the new runner.
3. **Pause the old runner.** Prevent it from accepting new jobs during the drain period.
4. **Handle in-flight jobs.** Wait for running jobs to complete if safe and appropriate; if cancellation is needed, assess impact on deployments, releases, or data writes.
5. **Revoke runner identity.** If retiring permanently, delete the runner record or revoke the token per GitLab workflow. If keeping the record for a host move, reset the token and supply the new credential only to authorized managers.
6. **Stop all runner managers.** Stop services or processes on every inventoried host, container, and pod.
7. **Revoke job credentials.** Rotate or delete secrets accessible to jobs based on actual exposure scope.
8. **Clean up local resources.** Remove configurations containing tokens, workspaces, caches, temporary files, and unneeded container/VM resources.
9. **Verify and document.** Confirm the state of the runner, managers, tokens, secrets, and resources after decommissioning.

Do not destroy the machine before inventorying and identifying credentials requiring revocation. Once the machine is deleted, logs, configuration, and forensic details may no longer be available to determine which systems the runner could access.

## 5. Revoking the Runner Authentication Token

The runner authentication token authenticates a runner manager with GitLab. The token is typically stored in GitLab Runner's `config.toml` and lets the manager bind to the runner record to poll and receive jobs. If the token is exposed, unauthorized parties can attempt to connect an unauthorized manager under that runner identity.

When retiring a runner permanently:

- Use the runner management UI or supported API to delete the runner record or revoke/reset the token.
- Verify the old token is no longer accepted and the runner no longer picks up jobs.
- Stop all managers using the old token.
- Remove copies of the token from `config.toml`, secret stores, backup files, and configuration management systems per retention policy.

When replacing a host while retaining the runner record, reset the token and update the new token on authorized managers. Do not leave old and new managers running with a revoked configuration. If multiple managers share a runner record, inventory every manager before rotating the token to avoid disrupting hosts that remain authorized.

Illustrative tokens in configuration examples should always be redacted:

```toml
[[runners]]
  name = "linux-docker-runner"
  url = "https://gitlab.example.com"
  token = "glrt-REDACTED"
  executor = "docker"
```

`glrt-REDACTED` is only a placeholder string, not a valid token. Never paste real tokens into tickets, chats, documentation, or logs. If you suspect a token appeared in an unsafe location, treat it as compromised and revoke/rotate it immediately.

The runner authentication token differs from legacy registration tokens. If a GitLab instance still has legacy registration tokens enabled, administrators should review disabling or rotating that mechanism per instance policy to prevent unauthorized registration of new runners. Revoking one runner authentication token does not disable other mechanisms capable of creating runners.

## 6. Revoking Secrets Previously Used by Jobs

The runner authentication token only authenticates the runner manager. Meanwhile, job scripts may receive many kinds of credentials. Deleting a runner record does not automatically revoke these credentials.

Examples of secrets to review:

| Credential type | Common source | Action upon decommissioning runner |
| --- | --- | --- |
| CI/CD variables | Project, group, or instance settings | Delete, rotate, or narrow scope if only used by the old runner/jobs. |
| Deploy token | Project or group | Revoke old token; create a new least-privilege token if needed. |
| Deploy key/SSH key | Repository or target system | Remove public key from target hosts and revoke private key stored on the runner. |
| Cloud access key | IAM user, service principal, or secret manager | Disable key, rotate credential, and review IAM permissions. |
| Kubernetes credentials | Kubeconfig, service account, or token | Revoke token, remove role bindings, and update secrets on replacement pipelines. |
| Registry credentials | Container/package registry | Revoke old credential or issue a new scoped, time-bound credential. |
| Certificate/private key | Host file, secret store, or CI variable | Revoke certificate if needed and replace private key. |

Before deleting a variable, check whether other projects or runners share it. For shared credentials, coordinate migrating consumers to the new value before revoking the old one. If secret exposure is suspected, prioritize disabling or rotating immediately per incident response procedures.

Long-term risk-reduction practices include:

- Provide secrets only to the jobs and environments that require them.
- Use protected variables and protected environments where appropriate.
- Prefer short-lived credentials or workload identity over long-lived access keys.
- Restrict service account permissions following the principle of least privilege.
- Avoid storing long-lived secrets on runner hosts or writing secrets into artifacts and logs.
- Review credential usage history and access permissions before closing the change.

## 7. Stopping Services and Cleaning Up Data on the Runner Machine

After pausing/draining jobs and handling the runner identity, stop GitLab Runner processes on all affected hosts. How you stop them depends on deployment: OS service, container, Kubernetes pod, service manager, or another platform-managed process.

Example on Linux where the runner runs as a system service:

```bash
sudo systemctl stop gitlab-runner
sudo systemctl status gitlab-runner
```

Example on Windows where the runner is installed as a service:

```powershell
Stop-Service -Name gitlab-runner
Get-Service -Name gitlab-runner
```

These illustrate two common setups. If the runner runs in containers or Kubernetes, stop the workload and ensure no controller recreates the pod automatically. If the service is managed by configuration management or autoscaling systems, update the source configuration so the runner is not redeployed automatically.

After stopping the service, handle local data per organizational policy:

- Remove tokens and connection details from `config.toml` and managed copies.
- Delete workspaces and build directories that may contain source code, artifacts, or temporary files.
- Clean local caches if caches may contain private packages or sensitive data.
- Remove containers, images, and volumes no longer used by other workloads.
- Uninstall the service, GitLab Runner package, and service account if the machine no longer hosts runners.
- Revoke SSH access, network access, cloud roles, and administrative rights provisioned specifically for the host.
- Delete or retain logs according to organizational audit, security, and retention policies.

Do not delete shared caches or volumes without confirming owners and other consumers. Cleanup must avoid destroying artifacts or logs needed for investigations or retention compliance.

## 8. Responding When a Runner or Token Is Compromised

If a runner manager is compromised, a token is leaked, or unauthorized jobs are detected running on a runner, treat it as a security incident. The primary goal is stopping unauthorized execution and revoking privileges an attacker may have accessed.

Emergency response procedure:

1. **Isolate the runner.** Pause the runner to block new jobs; block network connectivity or stop suspected managers if needed to halt ongoing execution.
2. **Revoke the token.** Reset/revoke the runner authentication token or delete the runner record depending on severity. Check whether other managers share the same identity.
3. **Revoke at-risk secrets.** Disable or rotate CI/CD variables, deploy keys, cloud credentials, registry tokens, and service accounts that could have appeared in jobs.
4. **Preserve evidence.** Save runner logs, job traces, audit events, host information, and relevant timestamps per incident response procedures.
5. **Investigate impact scope.** Identify jobs executed, projects served, reachable internal networks, exposed artifacts/logs, and potentially read credentials.
6. **Rebuild or replace the host.** Re-image from a trusted image if needed; do not return a suspected compromised machine to the runner pool without verification.
7. **Recover in a controlled manner.** Create a new runner record/token if needed, grant least-privilege access, and test pipelines before opening job acceptance.

Pausing does not guarantee termination of running jobs. If an in-flight job risks continuing to access resources, terminate the process or isolate the host while revoking affected credentials. Do not wait until the investigation finishes before revoking a token or secret known to be compromised.

## 9. Verifying That Revocation Is Complete

After decommissioning a runner, verify each layer rather than merely confirming the machine is powered off:

| Layer | Verification signal |
| --- | --- |
| GitLab runner record | Runner is deleted or in a non-accepting state as planned. |
| Authentication token | Old token has been reset/revoked or runner record deleted; old token cannot authenticate new managers. |
| Runner managers | No stale managers remain connected or auto-restarting. |
| Pipelines | Jobs migrated to replacement runners; no new jobs execute on the retired runner. |
| Job credentials | Targeted secrets are deleted, disabled, or rotated; legitimate consumers migrated to new credentials. |
| Host and resources | Services, containers, pods, VMs, caches, and volumes are cleaned up or handed over as planned. |
| Audit | Timestamp, operator, runner ID, handled tokens/credentials, and verification outcomes are recorded. |

You can trigger a test job after revoking the old runner to confirm pipelines are picked up by the replacement runner. Never intentionally embed an old token in scripts or logs to test authentication. Use the runner management page, manager status, and GitLab-supported token verification workflows instead.

## 10. Example Plan for Decommissioning a Staging Runner

Suppose a project has a runner `staging-linux` with tag `deploy-staging`. It runs on a Linux host using the Docker executor and has access to the staging environment. The team prepares to migrate to a new runner.

| Phase | Action | Expected outcome |
| --- | --- | --- |
| Preparation | Create new runner, configure tags and staging permissions; run test deploy job in a test environment. | New runner picks up matching jobs and deploys successfully. |
| Cutover | Update deploy jobs to use the new runner; verify default branch pipeline and release workflow. | Jobs no longer depend on the old runner. |
| Drain | Pause old runner and wait for running jobs to finish. | Old runner accepts no new jobs. |
| Revocation | Delete runner record or reset token per permanent retirement decision; stop all managers. | Old identity is no longer used. |
| Secrets | Rotate deploy tokens, SSH keys, or cloud credentials previously present on the old runner. | Old credentials lose access. |
| Cleanup | Remove `config.toml`, workspaces, caches, and Docker/VM resources per policy. | Host holds no stale runner data or config. |
| Verification | Check runner record, managers, tokens, secrets, and new pipelines. | Evidence confirms old runner is retired and new runner operates cleanly. |

If multiple projects use the old runner, migrate all dependent jobs before deletion. If token exposure is suspected, skip an extended drain and prioritize immediate isolation and revocation of tokens and at-risk credentials.

## 11. Common Mistakes When Revoking Runners

| Mistake | Consequence | How to avoid |
| --- | --- | --- |
| Stopping the service on only one host | Other managers can still pick up jobs under the same runner record. | Inventory and stop every runner manager. |
| Only pausing the runner | Token and runner record still exist; running jobs may continue. | Delete/revoke on permanent retirement and handle in-flight jobs. |
| Only deleting the runner record | Secrets previously used by jobs may remain valid. | Revoke job credentials separately. |
| Only deleting `config.toml` | Copies of the token elsewhere can still be used. | Revoke the token on GitLab before or alongside host cleanup. |
| Deleting the host before inventorying | Loss of visibility into managers, jobs, tokens, and incident evidence. | Build an inventory and preserve required logs before deletion. |
| Deleting shared variables without checking consumers | Other projects or runners break. | Identify usage scope and coordinate rotation. |
| Failing to clean caches and volumes | Private data or credentials remain on the old machine. | Clean up per inventory while preserving audit-required data. |
| Overlooking legacy registration tokens | Unauthorized parties can still register new runners if the old flow remains enabled. | Audit and disable/rotate registration tokens per instance policy. |

## 12. Runner Lifecycle Management Principles

- Track owners, scope, managers, tags, and purpose for every runner.
- Use dedicated runners for sensitive work and restrict permitted projects.
- Store runner authentication tokens in protected configs; never put them in repositories or logs.
- Maintain pause, drain, revoke, and cleanup procedures for planned decommissioning.
- Maintain a rapid response procedure for exposed tokens or compromised hosts.
- Revoke job secrets independently of deleting runner records.
- Clean up workspaces, caches, volumes, and infrastructure resources after confirming ownership.
- Record runner ID, rotated credentials, operator, and verification results.

Decommissioning a runner is an access revocation process on both the GitLab side and the execution infrastructure side. When the runner record, token, runner managers, job credentials, and local data are all addressed, organizations can retire old runners while keeping pipelines running on replacement infrastructure and reducing the risk of lingering active credentials.
