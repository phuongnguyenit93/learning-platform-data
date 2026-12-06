# Revoking Schedules or Tokens When Ownership Changes

This lesson belongs to the **Schedules and Triggers** chapter of the **DEVOPS_DELIVERY_AUTOMATION_CI_CD_GITLAB_CI** module. The module teaches how to design GitLab CI/CD pipelines with `.gitlab-ci.yml`, from jobs, stages, rules, and runners to building, testing, packaging, and deploying. Learners also practice managing artifacts, caches, secrets, merge requests, and release environments to automate software delivery safely.

Scheduled pipelines and token-triggered pipelines can depend on the identity of their creator. When that person switches teams, changes roles, leaves the project, or has their account blocked, pipelines can lose access to resources or stop running. Without planned handovers, recurring jobs such as security scans, data syncs, backups, and deployments can be disrupted.

GitLab manages these two resource types differently:

- A **Pipeline Schedule** has an owner and supports transferring ownership via the Take ownership action. Recurring pipelines run with the current owner's permissions.
- A **Pipeline trigger token** is bound to the identity of the user who created it. The token impersonates that user's project access permissions; when responsibility changes, you must create a replacement token under the new owner's identity, update calling systems, and revoke the old token.

After this lesson, you will be able to:

- Identify the owner and status of pipeline schedules and trigger tokens.
- Explain why a schedule can become Inactive when its owner loses permissions.
- Transfer schedule ownership via the UI or API.
- Pause, update, or delete schedules when tasks are no longer needed.
- Rotate trigger tokens when the creator changes or an account is deactivated.
- Audit CI/CD variables, inputs, protected refs, and deploy permissions after handover.
- Establish an offboarding workflow to avoid orphaned schedules and unmanaged credentials.

## 1. Why does an ownership change affect pipelines?

GitLab does not merely store a cron expression or a token string. When creating a pipeline, GitLab must determine an identity authorized to perform actions in the project.

For a pipeline schedule, the creator becomes the schedule owner. Every time the schedule runs, the pipeline uses the owner's permissions, including access to project resources, protected environments, and the CI/CD job token under that user's permission level.

For a pipeline trigger token, the token represents the creator's project permissions. External systems can send requests to trigger pipelines, but the permissions the pipeline receives depend on the identity tied to the token.

This means changing who is responsible for a task does not automatically change the execution identity of the schedule or token. Permissions and credentials must be handed over explicitly before revoking the previous owner's access.

| Resource | Identity affecting execution | Handover approach |
|---|---|---|
| Pipeline Schedule | Schedule owner | Take ownership to change the owner; then verify permissions and schedule config. |
| Pipeline trigger token | Token creator | Create a new token under the new owner, switch callers to the new token, then revoke the old token. |
| Shared CI/CD variable | Variable access rights and allowed refs/jobs | Review project/group scope, protected, and masked settings; rotate secrets if needed. |
| Already-running pipeline | Identity and permissions at pipeline creation time | Monitor or cancel running pipelines per incident procedures; changing owner/token does not alter already-created pipelines. |

## 2. Pipeline Schedules run with the owner's permissions

When creating a schedule in **Build → Pipeline schedules**, the creator becomes the owner. Recurring pipelines use that person's permissions rather than those of the last person who edited the YAML file or opened the project page.

The owner's permissions can affect:

- Ability to create pipelines on the target branch or tag.
- Ability to read the repository and projects included in the configuration.
- Ability to access protected environments.
- Permissions of `CI_JOB_TOKEN` when jobs access other projects or APIs.
- Ability to use protected resources and variables per project policy.

A schedule may remain listed but switch to **Inactive** if the owner is blocked, removed from the project, or no longer permitted to create pipelines on the target ref—for example, if the owner loses permission to merge into a protected branch or create protected tags.

### Checking owner and status

Open **Build → Pipeline schedules** in the project. Inspect these fields:

- **Description**: purpose of the schedule and responsible system.
- **Owner**: account whose permissions the pipeline will use on scheduled runs.
- **Target branch or tag**: target ref of the schedule.
- **Interval Pattern** and **Timezone**: cadence and timezone.
- **Next run** and Active/Inactive status.
- **Inputs** and **Variables**: schedule-specific parameters or configuration.

You can list schedules via the API:

~~~sh
curl --fail --silent --show-error \
  --header "PRIVATE-TOKEN: $GITLAB_ACCESS_TOKEN" \
  "$GITLAB_URL/api/v4/projects/$PROJECT_ID/pipeline_schedules"
~~~

To view only active or inactive schedules, pass the `scope` parameter:

~~~sh
curl --fail --silent --show-error \
  --header "PRIVATE-TOKEN: $GITLAB_ACCESS_TOKEN" \
  "$GITLAB_URL/api/v4/projects/$PROJECT_ID/pipeline_schedules?scope=inactive"
~~~

The API returns the ID, description, cron, timezone, ref, status, owner, and last run info. For a specific schedule, use:

~~~sh
curl --fail --silent --show-error \
  --header "PRIVATE-TOKEN: $GITLAB_ACCESS_TOKEN" \
  "$GITLAB_URL/api/v4/projects/$PROJECT_ID/pipeline_schedules/$SCHEDULE_ID"
~~~

Inputs and variables in the response are shown only to Maintainers/Owners or the schedule owner themselves. Do not log responses that may contain sensitive values to public logs.

## 3. Transferring schedule ownership via the UI

When the previous owner is no longer available and a schedule becomes Inactive, an authorized member can take ownership.

Requirements for Take ownership:

- Have the **Maintainer** or **Owner** role in the project.
- Have the required permissions on the branch/tag targeted by the schedule.
- Have access to the resources the pipeline needs after taking ownership.

Steps:

1. Open the project and go to **Build → Pipeline schedules**.
2. Locate the Inactive schedule or the schedule to be handed over.
3. Select **Take ownership** on the corresponding row.
4. Confirm **Take ownership** in the dialog.
5. Verify that Owner has updated to the new account.
6. Verify whether the schedule is active again or needs Active enabled.
7. Review ref, cron, timezone, inputs, and variables before the next run.

After taking ownership, scheduled runs use the new owner's permissions. Because execution permissions changed, the schedule may need to be re-tested even when cron and ref are unchanged.

### Checking permissions for protected refs

If the schedule targets a protected branch, the new owner needs permission to merge into that branch. If the schedule targets a protected tag, the new owner must be allowed to create protected tags per project policy.

If the schedule invokes a production deploy job, confirm the new owner is allowed to deploy to the protected environment. Taking ownership does not automatically grant deploy permissions and does not bypass approval rules.

### Take ownership API

You can transfer the owner via the Pipeline schedules API:

~~~sh
curl --fail --silent --show-error \
  --request POST \
  --header "PRIVATE-TOKEN: $GITLAB_ACCESS_TOKEN" \
  "$GITLAB_URL/api/v4/projects/$PROJECT_ID/pipeline_schedules/$SCHEDULE_ID/take_ownership"
~~~

No request body is needed. The token used to call the API must belong to a user with the Maintainer or Owner role in the project. The response returns the schedule and new owner; check the `owner` field rather than relying solely on the HTTP status code.

## 4. When to edit, pause, or delete a schedule?

Not every change in personnel requires deleting and recreating a schedule. Choose the action that fits the goal:

| Scenario | Appropriate action |
|---|---|
| Schedule still needs to run, previous owner unavailable | Take ownership and verify the new owner's permissions. |
| Schedule still needs to run, but ref, cron, or timezone changed | Transfer ownership if needed, then Edit schedule. |
| Need to pause temporarily during investigation | Set Active to false; preserve configuration to restore later. |
| Task is retired or schedule is duplicated | Delete the schedule after confirming no systems depend on it. |
| Current owner is about to leave the project | Perform handover before the offboarding date; do not wait for the schedule to go Inactive. |

### Pausing via the UI

In **Build → Pipeline schedules**, open Edit schedule, uncheck Active, and save. The schedule remains stored but will not create cron-triggered pipelines until re-enabled.

### Pausing via the API

~~~sh
curl --fail --silent --show-error \
  --request PUT \
  --header "PRIVATE-TOKEN: $GITLAB_ACCESS_TOKEN" \
  --form "active=false" \
  "$GITLAB_URL/api/v4/projects/$PROJECT_ID/pipeline_schedules/$SCHEDULE_ID"
~~~

To re-enable, call the same endpoint with `active=true` after verifying the owner and permissions:

~~~sh
curl --fail --silent --show-error \
  --request PUT \
  --header "PRIVATE-TOKEN: $GITLAB_ACCESS_TOKEN" \
  --form "active=true" \
  "$GITLAB_URL/api/v4/projects/$PROJECT_ID/pipeline_schedules/$SCHEDULE_ID"
~~~

### Deleting a schedule

If the schedule is no longer needed, delete it via the UI or API:

~~~sh
curl --fail --silent --show-error \
  --request DELETE \
  --header "PRIVATE-TOKEN: $GITLAB_ACCESS_TOKEN" \
  "$GITLAB_URL/api/v4/projects/$PROJECT_ID/pipeline_schedules/$SCHEDULE_ID"
~~~

Deleting a schedule does not delete previously created pipelines. If you need to stop an in-progress pipeline, inspect that pipeline separately and cancel it per operational procedures.

## 5. Trigger tokens are tied to their creator

Pipeline trigger tokens are created under **Settings → CI/CD → Pipeline trigger tokens**. The token creator needs the Maintainer or Owner role in the project. The token impersonates the creator's project permissions; pipelines triggered by the token run under the token owner's identity, not the identity of the external system sending the request.

When the token creator:

- Leaves the project or moves to another team.
- Is blocked or has their account deactivated.
- Is downgraded in role and loses required permissions.
- Is no longer responsible for the integration.
- Has an account or credential suspected of compromise.

you must review the token and any pipelines relying on it.

There is no equivalent **Take ownership** action for pipeline trigger tokens. The token management API supports listing, creating, updating descriptions, and deleting tokens; changing who is responsible is done by creating a replacement token under a new identity, updating callers, and revoking the old token.

### Inventorying tokens before handover

Open **Settings → CI/CD → Pipeline trigger tokens**. For each token, record:

- ID and description.
- Creator/owner if displayed.
- Systems or webhooks storing and using the token.
- Target project and ref called by the system.
- Last-used timestamp if available.
- Inputs/variables passed by the caller.

Other members see only the first four characters of tokens created by someone else. You do not need to—and should not—copy old token values for handover; create a new token and replace the secret in the calling system.

You can list trigger tokens via the API:

~~~sh
curl --fail --silent --show-error \
  --header "PRIVATE-TOKEN: $GITLAB_ACCESS_TOKEN" \
  "$GITLAB_URL/api/v4/projects/$PROJECT_ID/triggers"
~~~

The response can include ID, description, `created_at`, `last_used`, `owner`, and `token`. The full token is shown only in permitted contexts, such as for tokens created by the caller. Avoid writing the entire response to logs since it may contain secrets.

## 6. Rotating trigger tokens when ownership changes

The token replacement workflow should avoid any window where neither the calling system nor GitLab has a valid credential.

Follow this sequence:

1. **Identify the old token:** record its ID, description, owner, and every place where it is used.
2. **Choose the new owner:** the new token creator must hold Maintainer or Owner in the target project and have required permissions for the ref/jobs.
3. **Create the new token:** open Settings → CI/CD → Pipeline trigger tokens, select Add new token, and set a description identifying the system.
4. **Store the new token:** place the value into the calling system's secret manager or masked CI/CD variable. Never commit tokens to repositories.
5. **Update callers:** replace the old secret with the new token; check project ID, ref, inputs, and variables.
6. **Controlled testing:** send a request to a test ref or run an approved test pipeline. Confirm the pipeline is created under the new owner and required jobs succeed.
7. **Revoke the old token:** after confirming all callers have switched over completely, revoke the old token.
8. **Re-verify:** call the API with the new token, confirm no valid requests still rely on the old token, and update operational documentation.

### Creating a new token via the API

~~~sh
curl --fail --silent --show-error \
  --request POST \
  --header "PRIVATE-TOKEN: $GITLAB_ACCESS_TOKEN" \
  --form "description=release-orchestrator-2026" \
  "$GITLAB_URL/api/v4/projects/$PROJECT_ID/triggers"
~~~

The API returns the token value in the creation response. Transfer that value to a secret manager immediately; never save the response in artifacts, tickets, or CI logs.

### Updating descriptions or revoking tokens via the API

Update the description to accurately reflect the system using it:

~~~sh
curl --fail --silent --show-error \
  --request PUT \
  --header "PRIVATE-TOKEN: $GITLAB_ACCESS_TOKEN" \
  --form "description=release-orchestrator-current" \
  "$GITLAB_URL/api/v4/projects/$PROJECT_ID/triggers/$TRIGGER_ID"
~~~

Revoke the old token:

~~~sh
curl --fail --silent --show-error \
  --request DELETE \
  --header "PRIVATE-TOKEN: $GITLAB_ACCESS_TOKEN" \
  "$GITLAB_URL/api/v4/projects/$PROJECT_ID/triggers/$TRIGGER_ID"
~~~

Once revoked, the old token cannot be restored. If the system still needs to trigger pipelines, create a new token and update the caller.

## 7. Notes when a user is blocked or leaves the organization

When an account is blocked or removed from a project, resources tied to that identity can lose access:

- Schedules may become Inactive if the owner can no longer create pipelines.
- Trigger tokens continue representing the creator's permissions; permissions needed by pipelines may no longer be satisfied.
- Pipelines using protected branches, protected tags, protected environments, or project includes may fail after owner permissions change.
- Secrets known to or managed by that person may still exist in systems outside GitLab.

Do not wait until pipelines fail to hand over ownership. During offboarding planning, list schedules and trigger tokens owned by the departing member, designate new owners, and migrate integrations before revoking membership or blocking the account.

### If an account is suspected of compromise

When there are signs that credentials or an account were exposed, prioritize preventing unauthorized access:

1. Coordinate with administrators to block or restrict the account per incident response procedures.
2. Revoke affected trigger tokens immediately; do not wait to complete standard handover steps if a token is at risk of abuse.
3. Audit schedules owned by the account and transfer ownership to a trusted Maintainer/Owner.
4. Rotate secrets the account could access, including project/group variables and external system credentials.
5. Inspect pipelines, jobs, deployments, and API activity during the suspicious timeframe.
6. Create new credentials under a managed identity and test with least-privilege permissions.

Revoking a trigger token blocks new requests using that token. It does not automatically cancel pipelines already created; inspect and cancel running pipelines separately if needed.

## 8. Reviewing inputs, variables, and permissions after handover

Changing owners does not automatically refresh secrets or guarantee schedule configuration remains valid. After taking ownership or rotating a token, check:

| Component | Question to verify |
|---|---|
| Target ref | Does the new owner have permission to run on this branch/tag? |
| Protected branch/tag | Do they have merge or protected tag creation rights per policy? |
| Protected environment | Does the new owner have deploy permission and satisfy approval rules? |
| Schedule variables | Do any values hold tokens, passwords, or credentials of the old owner? |
| Pipeline inputs | Are input values valid and appropriate for the target environment? |
| CI/CD variables | Are variables properly protected/masked and scoped appropriately? |
| `CI_JOB_TOKEN` | Are job token permissions and allowlists sufficient for projects jobs must access? |
| Included configuration | Does the new owner have read access to projects referenced via `include`? |
| Token callers | Has the new secret been updated across all callers, webhooks, and secret stores? |

Schedules can store their own variables. When changing owners, do not assume those values automatically change for the new person. Never use schedule-specific variables as a long-term secret store; prefer masked/protected project or group CI/CD variables or an external secret provider. If a variable holds personal secrets or credentials no longer allowed, replace it with a service-managed secret for the integration. For non-sensitive configuration parameters, consider typed pipeline inputs instead of variables.

## 9. Verifying execution after ownership transfer

Do not merely check that Take ownership or the API returned success. Confirm that the next recurring pipeline actually runs with the new permissions.

Verification workflow:

1. Re-read the schedule and confirm the `owner` field reflects the new person.
2. Confirm the schedule is Active and `next_run_at` is reasonable.
3. Verify ref, cron, timezone, inputs, and variables.
4. Confirm the new owner has permissions on protected refs and environments.
5. If testing immediately, use Run scheduled pipeline and remember a manual run uses the permissions of the user clicking Run, not the schedule owner's permissions.
6. Monitor the next scheduled run to confirm the pipeline uses the owner's identity.
7. Verify the pipeline source is scheduled and inspect logs of jobs accessing protected resources.

With a new trigger token, call the API from the integrating system or a controlled test job. Confirm the pipeline is created on the right ref, rules select the right jobs, and protected resources work under the new owner's permissions.

## 10. Example handover workflow before offboarding

Suppose a Maintainer named An owns a nightly dependency-scan schedule and created a trigger token for a release service. An will leave the project at the end of the week; Binh is the Maintainer taking over.

| Stage | Dependency-scan schedule | Release service trigger token |
|---|---|---|
| Before handover | Binh inspects cron, ref, timezone, inputs, variables, and dependency registry permissions. | Binh inventories token ID, description, caller, ref, secret store, and last-used time. |
| Preparation | Binh uses Take ownership if available; verifies protected branch permissions if needed. | Binh creates a new token under their account or an organization-managed automation identity. |
| Cutover | Confirm new owner and Active status; run a controlled test. | Update secret in the release service and send a test request. |
| Post-test | Monitor the next cron-triggered run. | Confirm callers no longer use the old token; revoke the old token. |
| Completion | Document the new owner and operational point of contact. | Update description, secret location, responsible owner, and next rotation schedule. |

If schedule ownership could not be transferred before An left the project, a remaining Maintainer/Owner can Take ownership once the schedule becomes Inactive. If the task is no longer needed, pause or delete the schedule after confirming nothing depends on it.

## 11. Troubleshooting issues after an owner change

| Symptom | Possible cause | Resolution |
|---|---|---|
| Schedule becomes Inactive | Owner was blocked, removed from project, or lost ref permissions. | A Maintainer/Owner takes ownership, checks protected ref rights, and re-enables Active if needed. |
| Edit schedule button unavailable | Operator is not the owner or lacks sufficient role. | Current owner edits, or a Maintainer/Owner takes ownership first. |
| Take ownership succeeds, but deploy job fails | New owner is not allowed to deploy to the protected environment. | Grant permissions per policy or choose an eligible owner; check approval rules. |
| Schedule runs on branch but not on tag | New owner lacks permission to create protected tags or ref is misconfigured. | Check tag protection and the ref field. |
| Trigger API returns 401 | Old token was revoked, caller secret is wrong, or new token was not updated. | Update secret store, verify token belongs to the right project, and retry. |
| Trigger API returns 404 | Incorrect project ID/path or trigger ID, or token was deleted. | Check target project and ID; create a new token if needed. |
| Pipeline created but jobs missing | `rules`/workflow or include access permissions changed with the owner. | Check `CI_PIPELINE_SOURCE`, `workflow:rules`, project includes, and read access. |
| Pipeline cannot access CI/CD variable | Variable is protected or scoped to an environment/ref; new owner lacks permission. | Check variable scope and ref permissions; do not weaken protections just to make the pipeline pass. |
| Pipeline runs but uses old credentials | Schedule variables or secret store were not rotated. | Replace credentials, verify callers, and audit secret storage. |
| New token works, yet old token is still called | An overlooked caller or webhook was not updated. | Locate remaining callers, update secrets, and revoke old token once confirmed. |

When debugging, distinguish pipeline creation failures from job failures. A schedule can trigger a pipeline successfully while jobs still fail because repository read permissions, protected environments, or secrets changed.

## 12. Standard lifecycle management procedures

### Schedule handover

1. Inventory schedules and current owners.
2. Determine whether the schedule is still needed or can be deleted.
3. Select a new owner with Maintainer/Owner role and permissions on the target ref/environment.
4. Take ownership when the previous owner is unavailable or the schedule is Inactive.
5. If ownership cannot be transferred during handover, prepare a replacement schedule and verify cron, ref, timezone, inputs, and variables before disabling the old schedule.
6. Test-run, monitor the scheduled execution, and update documentation.

### Trigger token handover

1. List tokens by project and description.
2. Identify owner, callers, permissions, and sensitivity of triggered pipelines.
3. Create a new token under the new owner.
4. Store the new token in a secret manager or masked/protected variable.
5. Update all callers and test the request.
6. Revoke the old token after confirming callers have migrated.
7. Audit related logs, pipelines, and secrets; update the responsible owner.

### Retiring a schedule or integration

- Pause the schedule first if time is needed to verify dependencies.
- Delete the schedule once the recurring job has ended and has no consumers.
- Revoke trigger tokens when integrations are decommissioned.
- Rotate secrets that the former owner could access.
- Retain non-sensitive inventory records: ID, description, owner, ref, cron, caller, and handover date.

## 13. Self-check

**Scenario 1:** A schedule becomes Inactive immediately after its owner is removed from the project. What should the new Maintainer do?

Answer: verify the ref and required permissions, select Take ownership, confirm the new owner, then check Active status, cron, inputs, and variables. The next scheduled pipeline will run with the new owner's permissions.

**Scenario 2:** A Maintainer takes ownership of a schedule, but the production deploy job fails because the protected environment rejects it. Why?

Answer: Take ownership changes the execution identity; it does not grant deploy permissions. You must verify permission to deploy to the protected environment and satisfy approval rules.

**Scenario 3:** A trigger token created by An is used by the release system. An leaves the company. Can that token be transferred to Binh using the Take ownership API?

Answer: no. Pipeline trigger tokens have no Take ownership operation like schedules do. Binh must create a new token, update the secret in the release system, test it, and then revoke the old token.

**Scenario 4:** After Take ownership, a manual run of the schedule succeeds, yet the cron-triggered run fails. What should be checked?

Answer: a manual run uses the permissions of the person clicking Run. Check the schedule owner's permissions, Active status, protected refs, and monitor an actual scheduled execution.

**Scenario 5:** A schedule stores an `API_KEY` variable managed by the previous owner. Does the variable need to be changed when changing owners?

Answer: you must verify the credential's origin and permissions. If it is a personal secret or one the former owner can still use, rotate and replace it with a team/system-managed value; changing the owner does not rotate secrets automatically.

**Scenario 6:** The external system is already using the new token successfully. When should the old token be revoked?

Answer: after confirming all callers, webhooks, and secret stores have switched to the new token and the test pipeline runs properly. If the old token was exposed or an account was compromised, revoke immediately and handle running pipelines separately.

Both schedules and trigger tokens bind CI/CD execution to a permissioned identity in GitLab. Schedules can transfer ownership; trigger tokens must be replaced and revoked through a rotation workflow. By handing over before personnel leave, and verifying protected refs, environments, variables, and callers, scheduled pipelines and external integrations continue operating with clearly governed permissions.

## References

- [GitLab: Scheduled pipelines](https://docs.gitlab.com/ci/pipelines/schedules/)
- [GitLab Pipeline schedules API](https://docs.gitlab.com/api/pipeline_schedules/)
- [GitLab: Trigger pipelines with the API](https://docs.gitlab.com/ci/triggers/)
- [GitLab Pipeline trigger tokens API](https://docs.gitlab.com/api/pipeline_triggers/)
- [GitLab CI/CD job token](https://docs.gitlab.com/ci/jobs/ci_job_token/)
- [GitLab Security incident response](https://docs.gitlab.com/security/responding_to_security_incidents/)
