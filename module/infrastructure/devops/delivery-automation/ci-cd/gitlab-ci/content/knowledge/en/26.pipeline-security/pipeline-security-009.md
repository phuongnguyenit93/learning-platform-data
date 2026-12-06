# Recording Sensitive Actions and Secret Leak Response Procedures

GitLab CI/CD pipelines can read registry tokens, cloud keys, SSH keys, database passwords, and many other credentials. If a secret is written into logs, commits, artifacts, caches, or sent to an external service, others can use it to access resources with the owner's privileges. Removing the line containing the secret from source code does not invalidate the old credential.

To respond to incidents with solid evidence, teams need to record who changed configurations, tokens, or access permissions; which pipelines and jobs ran; where the secret may have appeared; and which credentials must be revoked. GitLab provides audit events, CI/CD job logs, and Secret Detection. Self-Managed systems also have application logs; cloud platforms and registries maintain their own usage logs.

This lesson guides you through building an audit trail for sensitive actions, investigating a secret leak, and executing a response workflow from detection through post-remediation verification.

## 1. Distinguishing Evidence Sources

No single log source answers every question. Combine sources by purpose:

| Source | Answers the question | Examples |
|---|---|---|
| Audit events | Who performed an action recorded by GitLab, on which object, when, and from what IP address? | Creating/deleting CI/CD variables, creating Deploy Tokens, changing Runners or security settings. |
| CI/CD job logs | What commands did a job run and what were the results? | Registry login commands, deploys, test scripts, or error messages. |
| Pipeline/job metadata | Which pipeline ran, on which commit/ref, who triggered it, and which jobs succeeded/failed? | Pipeline ID, job ID, commit SHA, Runner, start/end timestamps. |
| Git history and merge requests | How did source code or CI configuration change, and who reviewed and merged it? | Editing .gitlab-ci.yml, adding a script that exfiltrates variables, or changing include files. |
| Application logs | Which HTTP requests, Git operations, and internal jobs occurred in GitLab? | Failed requests, endpoints without audit events, background jobs. |
| External system logs | Was the credential used after exposure? | AWS CloudTrail, Google Cloud Audit Logs, database, registry, or SaaS logs. |

Audit events record critical security actions in a structured way; they are not a complete record of every request. Application logs have more operational detail, while job logs show what pipeline code executed. When investigating, correlate timestamps, actors, projects, pipeline IDs, IPs, and target objects to connect trails.

An audit event does not necessarily contain the secret value. Do not expect audit logs to state which specific token was read or what the secret value is. Use event metadata to locate the exact variable, token, or system to inspect, then cross-reference against your credential inventory and the credential issuer's logs.

## 2. What Actions Do Audit Events Record?

GitLab provides audit events at project, group, and instance scopes. An event typically indicates the actor, action, target object, timestamp, and source IP when available. Some events are sent only to external streaming destinations and are not stored in the database for UI/API viewing.

Useful events when investigating pipeline security include:

| Action group | Typical event types | Investigation significance |
|---|---|---|
| Project CI/CD variables | **ci_variable_created**, **ci_variable_updated**, **ci_variable_deleted** | Who added, modified, or deleted a project variable. |
| Group CI/CD variables | **ci_group_variable_created**, **ci_group_variable_updated**, **ci_group_variable_deleted** | Variable changes that may affect multiple child projects. |
| Instance CI/CD variables | **ci_instance_variable_created**, **ci_instance_variable_updated**, **ci_instance_variable_deleted** | Variable changes applying instance-wide. |
| Personal tokens | **personal_access_token_created**, **personal_access_token_revoked** | Detecting newly created or revoked tokens. |
| Deploy Tokens | **deploy_token_created**, **deploy_token_revoked**, **deploy_token_destroyed** | Tracking credentials used for registries or repositories. |
| Runners | **ci_runner_registered**, **ci_runner_token_reset**, **ci_runner_unregistered**, **ci_runner_tags_updated** | Detecting new Runners, reset tokens, or execution scope changes. |
| Secret push protection | **skip_secret_push_protection**, **spp_push_blocked**, **spp_scan_timeout**, **spp_ruleset_error** | Detecting blocked pushes, users bypassing checks, or incomplete scans. |
| Security settings | **project_security_setting_updated**, **project_security_exclusion_created**, **project_security_exclusion_updated** | Detecting scanner setting changes or added exclusions. |
| Deployments | **deployment_approved**, **deployment_rejected**, **deployment_started** | Tracking approvals and starts of deployments into protected environments. |
| Membership permissions | **member_created**, **member_updated**, **member_destroyed** | Detecting new accounts, role changes, or member removals. |

Event names and scopes vary across GitLab versions. Some newer events exist only in recent versions; check the event types list for your exact instance version before building SIEM rules.

### Which Events Might Not Appear in the UI?

In the event types list, the **Saved to database** column shows whether an event is stored for UI/API querying. For example:

- **variable_viewed_api** records accessing a CI/CD variable via API and is not saved in the database.
- **variable_viewed_graphql** records accessing variable values via GraphQL and is not saved in the database.
- **project_cicd_settings_accessed** records a user opening the CI/CD Settings page and is not saved in the database.
- **job_artifact_downloaded** and **user_authenticated_using_job_token** are events that may be available only via streaming.

If an organization views audit events only in the UI, some sensitive activities may not appear there. When continuous monitoring is needed, configure streaming to a SIEM or collect periodically via API within GitLab's supported limits.

## 3. Audit Event Scope and Limits by GitLab Tier

Collection capabilities depend on offering, subscription tier, and configuration:

| Capability | GitLab.com | GitLab Self-Managed |
|---|---|---|
| View audit events and query via API | Premium, Ultimate | Premium, Ultimate |
| Stream audit events to SIEM or external destinations | Ultimate | Ultimate |
| Collect GitLab application logs | GitLab operates and retains logs; customers have no direct access | All tiers, per instance admin permissions |
| View user's own sign-in events | All tiers | All tiers |

On Free, users can view their own sign-in events in the Authentication log. That does not mean full project/group audit events are available.

On Premium, audit events can be viewed in GitLab or retrieved via API. UI/API queries are capped at a maximum 30-day time window and detailed search capabilities are limited. On Ultimate, events can be streamed to a SIEM for search, correlation, and long-term retention. Certain events are provided solely via streaming.

On Self-Managed, application logs help investigate failed requests, endpoints lacking audit events, and internal operations. On GitLab.com, GitLab operates and holds application logs; customers must use provided telemetry sources such as audit events, job logs, security reports, and external system logs.

Audit events supplement organizational logging and monitoring workflows. They do not replace centralized logging, cloud audit logs, backups, or incident response procedures.

## 4. Viewing and Retrieving Audit Events

### In the GitLab UI

For a project or group on Premium/Ultimate:

1. Open the project or group to investigate.
2. Select **Secure > Audit events**.
3. Filter by actor and date range.
4. Open an event to view the actor, target object, change details, and timestamp.

On GitLab Self-Managed, administrators can view instance-wide audit events in **Admin > Monitoring > Audit events**. Instance-level audit events are not exposed on GitLab.com in the Self-Managed instance admin manner.

The UI suits quick checks and investigating a single actor/project over a time window. For deep searches, cross-project correlation, or long-term evidence retention, use the Audit Events API or event streaming.

### Querying the Project Audit Events API

Endpoint to fetch project audit events:

~~~text
GET /api/v4/projects/:id/audit_events
~~~

Example querying events in a time window:

~~~sh
curl --fail --silent --show-error \
  --header "PRIVATE-TOKEN: $AUDIT_READ_TOKEN" \
  --url "$GITLAB_URL/api/v4/projects/$PROJECT_ID/audit_events?created_after=2026-12-01T00:00:00Z&created_before=2026-12-02T00:00:00Z"
~~~

Replace **AUDIT_READ_TOKEN**, **GITLAB_URL**, and **PROJECT_ID** with your collector's values. Users with Maintainer role or higher can retrieve audit events for everyone in the project; Developers see only events associated with their own actions.

The API returns 20 events per page by default. Read the **Link** header to fetch subsequent pages and use keyset pagination for consecutive queries. Each created_after/created_before query cannot span more than 30 days.

Corresponding endpoints:

| Scope | Endpoint |
|---|---|
| Project | **GET /api/v4/projects/:id/audit_events** |
| Group | **GET /api/v4/groups/:id/audit_events** |
| Instance | **GET /api/v4/audit_events** |

Instance audit events require administrator privileges on GitLab Self-Managed/Dedicated. Group/project APIs require appropriate permissions at each scope. The Audit Events API is available on Premium and Ultimate.

Never store access tokens for reading audit events in repositories or logs. Collector accounts should have read-only least privilege, use dedicated credentials, and follow a rotation schedule.

## 5. Centralizing Audit Events in a SIEM

If near-real-time detection is needed, configure audit event streaming to a SIEM or an organization-managed destination. Depending on the offering, GitLab supports destinations such as HTTP endpoints, Amazon S3, or Google Cloud Logging. Verify supported destinations and event types for your exact version.

Typical collection flow:

~~~mermaid
flowchart LR
    A["GitLab project/group/instance"] --> B["Audit event stream"]
    B --> C["SIEM or log platform"]
    C --> D["Normalize actor, IP, project, event type"]
    D --> E["Correlate with job/pipeline logs"]
    E --> F["Alert and incident case"]
    F --> G["Contain, revoke, rotate, and verify"]
~~~

When configuring streaming:

- Select event types related to tokens, variables, Runners, security settings, secret push protection, and deployments.
- Protect receiving endpoints with TLS and request authentication.
- Store events in a system independent of GitLab so users with project permissions cannot easily delete centralized evidence.
- Preserve timestamps, actors, IPs, entity/project paths, event types, and event IDs.
- Monitor delivery failures, retries, and gaps in event delivery.
- Set retention per investigative, legal, and internal policy requirements.
- Test periodically using an approved test configuration change.

Without Ultimate, you can query the Audit Events API on a schedule and ingest data into a log platform. This approach does not provide streaming-only events and may be constrained by the 30-day window, pagination, and rate limits. Do not poll so infrequently that data can be missed before querying.

## 6. Recording Sensitive Actions in CI/CD Workflows

Audit events are more valuable when an organization defines upfront which actions require monitoring:

| Action | Trail to monitor | Audit question |
|---|---|---|
| Add/edit/delete CI/CD variable | Variable events at project/group/instance, actor, timestamp. | Does the change have a ticket, owner, and valid purpose? |
| Create or revoke tokens | PAT, Deploy Token, access token, runner token, and job token events. | Who owns the token, what is its scope, expiry, and which system uses it? |
| Runner changes | Registration, token resets, tags, project assignments, unregistration. | Is the new Runner approved, isolated, and assigned to the right projects? |
| Pipeline security changes | Secret detection, push protection, scanner exclusions, and policy settings. | Did anyone disable scanners or add unusual exclusions? |
| Project/group permission changes | Member create/update/destroy, roles, and access levels. | Are there new accounts or roles outside the provisioning workflow? |
| Artifact downloads | Job artifact download events if streamed; job metadata and access permissions. | Who downloaded sensitive artifacts, from which project/pipeline? |
| Production approval/deploy | Deployment approved/rejected/started, job logs, and deployment records. | Who approved, who triggered, and which commit and artifact were deployed? |
| Bypassing secret push protection | skip_secret_push_protection and bypass reason if provided. | Was there an approved exception or is a user trying to push a secret? |

Require tickets or change records for high-risk actions. Store ticket reference IDs in change descriptions or change management systems so investigators can link events to approvals.

Audit events record that a change occurred; they do not by themselves prove the change was approved. Cross-check against tickets, merge requests, deployment approvals, and access provisioning workflows.

## 7. How Does Secret Detection Help Catch Leaks?

GitLab provides multiple layers of secret detection:

| Mechanism | Scan timing | Purpose |
|---|---|---|
| Secret push protection | When pushing commits to GitLab | Blocks pushes containing recognized secrets before commits are accepted. |
| Pipeline secret detection | After content is pushed and runs in CI/CD | Detects secrets already in the repository and produces a JSON report. |
| Client-side secret detection | When typing issue or merge request content | Warns about secrets in descriptions/comments before saving. |

Pipeline secret detection can run on all GitLab tiers and generates a JSON report artifact. Displaying findings in merge requests/security dashboards, vulnerability management, and security policies depend on Ultimate. The scanner requires a Linux Runner with the Docker or Kubernetes executor; verify version and Runner architecture requirements before enabling.

Example adding pipeline secret detection:

~~~yaml
include:
  - template: Security/Secret-Detection.gitlab-ci.yml

stages:
  - test
  - build
  - deploy
~~~

If the project already has a custom stages list, ensure the stage used by the secret_detection job is present in the configuration. Read job logs and download the JSON report when detailed inspection is needed. By default, pipeline secret detection scans commits on the default branch; it can be enabled for merge request pipelines to detect issues early on development branches.

Secret push protection is part of GitLab Ultimate. When a secret is detected, GitLab can block the push and show the commit, file, line, and secret type. If a user bypasses it or the scanner cannot scan due to errors/timeouts/oversized input, inspect audit events such as **skip_secret_push_protection**, **spp_scan_timeout**, **spp_too_many_changed_paths**, and **spp_too_many_lines**.

Do not treat scanners as an absolute guarantee. Scanners can miss unrecognized secret formats, encoded/transformed secrets, or secrets written to logs/artifacts after the pipeline runs.

## 8. Why Do Masked Variables Not Prevent Leaks?

Masked variables replace matching values in job logs with a mask string. They do not stop scripts from reading variables and sending values elsewhere. Secrets can still leak via:

- HTTP or DNS requests sent to external servers.
- Uploaded artifact, cache, or report files.
- Docker image layers or build metadata.
- Shell tracing, debug traces, verbose tool output.
- Configuration files or command history inside the Runner workspace.
- Logs of clouds, registries, or services receiving the credentials.
- Pipelines from forks or untrusted source code running with project permissions.

Risk-reduction principles:

- Store secrets in a secret manager or external secrets provider when possible.
- Use OIDC/workload identities or short-lived credentials instead of long-lived tokens.
- When using CI/CD variables, enable Masked, Hidden, and Protected as appropriate; limit environment scopes.
- Never echo, printenv, or enable debug tracing in jobs with secrets.
- Never pass secrets via pipeline inputs, pipeline variables, or manual job forms.
- Never store files containing credentials in artifacts or caches.
- Grant least privilege to tokens, projects, Runners, and cloud roles.
- Never run pipelines from forks or unreviewed code with production secrets.
- Use file-type variables or secret managers when tools must read credentials from files.

GitLab recommends storing secrets outside repositories. When using variables, Masked/Hidden/Protected only reduce exposure risk; code running in a job can still read whatever values the job is granted.

## 9. Incident Response Workflow When a Secret Leak Is Detected

Once you confirm a secret may have been exposed, prioritize controlling the credential and limiting blast radius. Adapt the workflow below to your organization's incident response policy:

~~~mermaid
flowchart TD
    A["Secret detected in commit/log/artifact"] --> B["Open incident and preserve evidence"]
    B --> C["Identify secret type, owner, scope, and exposure window"]
    C --> D["Contain pipeline, Runner, or related permissions"]
    D --> E["Revoke/rotate credential and update consumers"]
    E --> F["Remove secret from source, logs/artifacts per policy"]
    F --> G["Search for unauthorized use in audit/cloud logs"]
    G --> H["Rescan, test new credential, and verify"]
    H --> I["Close incident, document lessons learned"]
~~~

### Step 1: Open an Incident and Preserve Evidence

Record:

- Discovery timestamp and suspected start of exposure.
- Repository, branch, commit SHA, file/line, or job ID containing the secret.
- Credential type: PAT, Project/Group Access Token, Deploy Token, CI_JOB_TOKEN, cloud key, SSH key, database password, or webhook secret.
- Owner, scope, expiry, project/group, and systems the credential can access.
- Where the secret appeared: Git history, job logs, artifacts, caches, image layers, issues/MRs, external services.
- Pipeline ID, job ID, Runner ID, and related actor.

Save necessary log/artifact copies in a controlled investigation location with restricted read permissions and clear retention. Never copy the verbatim secret into tickets, chats, emails, or incident titles. In notes, use variable names, token types, and a safe fingerprint if allowed by procedure.

Do not delete logs or artifacts immediately upon discovery. Evidence may be needed to determine who accessed it, how long the secret was exposed, and what actions occurred. Restrict access first, then preserve evidence per policy.

### Step 2: Determine Scope and Impact

Determine the credential's permissions:

| Question | Examples |
|---|---|
| Which system does the credential belong to? | GitLab, AWS, GCP, Kubernetes, databases, package registries. |
| What permissions does it have? | Read, write, deploy, admin, create tokens, access production data. |
| Where does it apply? | One project, group, namespace, cloud account, or organization-wide. |
| Does it expire? | Job-scoped token, token with expiry, non-expiring key. |
| Who could read the exposure location? | Project members, public internet, Runners, artifact downloaders. |
| Are there signs of use? | Unusual API calls, unfamiliar IPs, unfamiliar pipelines, anomalous deployments or data access. |

Prioritize credentials with write/deploy/admin rights, credentials accessing production data, or secrets exposed in public repositories. However, read-only tokens also require handling if they can access internal source, packages, or data.

### Step 3: Contain the Leak Path

Depending on where exposure occurred, take one or more actions:

- Stop or cancel suspicious pipelines/jobs if they continue transmitting secrets externally.
- Temporarily disable abused jobs, Runners, or webhooks.
- Restrict access to the project, artifacts, or logs; temporarily adjust visibility if content became public.
- Pause deployments or publish jobs if the credential holds production permissions.
- Isolate self-managed Runners if workspace, Docker socket, or host compromise is suspected.
- If a user account was compromised, follow account lockout procedures and reset related credentials.

Containment does not replace revocation/rotation. It only reduces continued credential use or ongoing data dissemination during investigation.

### Step 4: Revoke or Rotate the Credential

Revoke or rotate secrets at the issuing system, not merely by deleting the variable in GitLab:

- PAT: revoke the old token and create a new one if still needed.
- Project/Group Access Token: revoke the exposed token; create a replacement with least-privilege role/scope.
- Deploy Token: revoke or destroy the token and update pull/push systems.
- Cloud access keys: disable/delete old keys, issue new credentials, or migrate to workload identity.
- SSH keys: remove the public key from associated accounts/authorized_keys and generate a new pair.
- Database passwords: change the password, update secret stores, and verify connection pools/jobs.
- CI_JOB_TOKEN: expires when the job ends; if exposed while the job ran, inspect the triggering user's permissions, pipeline, Runner, and actions taken. Handle any long-lived credentials accessible via that job token.

For production tokens, assess availability impact before revoking to avoid unplanned outages. Any delay must have an explicit owner, deadline, and compensating risk-reduction controls. Never keep using a confirmed exposed credential simply because you deleted it from the repository.

Record the discovery time, disable/revoke timestamp, operator, token ID or safe fingerprint, and updated systems.

### Step 5: Remove the Secret from Code and Storage

After the old credential has been invalidated:

1. Remove the secret from files, replacing it with variable references or secret manager lookups.
2. Verify new commits and merge requests contain no sensitive values.
3. Delete artifacts/caches containing secrets per authorization and retention policies after preserving required evidence.
4. Delete or replace images/packages with baked-in secrets.
5. Consider rewriting Git history if the secret was committed to the repository and policy requires it.
6. Notify owners of forks/clones or mirrors that copies of the repository require cleanup.

History rewrites only reduce the chance someone accidentally views the secret in the current repository. They do not revoke credentials and do not purge secrets from forks, clones, mirrors, caches, or already downloaded copies. Thus, revocation/rotation is always mandatory when a secret is genuinely exposed.

### Step 6: Investigate Activity After the Exposure Time

Search across the window from before detection until after credential revocation:

- Audit events for creating/editing/deleting CI/CD variables, tokens, SSH keys, members, Runners, webhooks, and project settings.
- Pipelines/jobs triggered by unusual actors; newly appearing commits or CI config files.
- Job logs, artifact downloads, caches, and downstream pipelines that may have contained or used the secret.
- IPs, user agents, token owners, and timestamps in GitLab logs.
- AWS CloudTrail, Google Cloud Audit Logs, Kubernetes audit logs, database logs, registry logs, or token-issuing SaaS logs.
- Changes to IAM roles, policies, access keys, deployments, data exports, or resources created outside normal workflows.

Cross-check actors and IPs against work schedules, Runners, CI systems, and known network locations. An unfamiliar IP address is a signal to investigate, not proof of malicious activity on its own. Likewise, a bot-triggered pipeline may be legitimate if started by an approved workflow.

### Step 7: Post-Remediation Verification

Close the incident only with evidence that:

- The old credential is no longer accepted.
- The new credential is stored properly, with least-privilege scope/role and clear expiry.
- Pipelines succeed using the new credential.
- The secret is absent from current source, artifacts, caches, and published images.
- Suspicious pipelines/jobs/webhooks/Runners have been addressed.
- No unexplained unauthorized activity appears in GitLab or external systems.
- Secret Detection or historical scans have been re-run where appropriate.
- Vulnerability/secret findings are transitioned to the proper state after the credential was revoked/rotated and content remediated.

Never mark a finding Resolved merely because the secret line was removed from source. GitLab keeps findings open because the old credential may still work. After revoking/rotating and completing remediation, update vulnerability status per project workflow.

## 10. Automatic Secret Revocation: Useful but Limited

GitLab can automatically respond to certain detected secret types. Depending on the credential type and offering, the action may revoke a GitLab token or notify the credential provider to handle it.

For example, GitLab Secret Detection can automatically revoke certain GitLab personal access tokens and email the owner. For some AWS, Google Cloud, or Postman credentials, GitLab can notify the issuing partner. Capabilities depend on secret type, tier, project visibility, and instance configuration.

On GitLab.com, automatic response is enabled by default for supported cases. On GitLab Self-Managed/Dedicated, administrators must enable the corresponding configuration and partner integrations as needed. Current GitLab documentation describes this feature in Ultimate and covering only certain recognized secrets in public projects.

Do not assume every secret is automatically revoked. For unsupported tokens, private projects, or unconfigured instances, owners must still revoke/rotate manually. Always verify credential status at the issuing system after receiving automated notifications.

## 11. Recording Incidents and Timelines

An incident record should allow others to reconstruct events without reading the secret:

| Field | Information to record |
|---|---|
| Incident ID | Incident identifier in the incident management system. |
| First observed | Timestamp when the secret was first discovered. |
| Exposure window | Time span during which the secret may have been accessible. |
| Secret type | PAT, Deploy Token, cloud key, SSH key, password, etc. |
| Owner/system | Credential owner and consuming services. |
| Scope/permissions | Project/group/account and credential privileges. |
| Exposure locations | Commits, files, job logs, artifacts, caches, images, issues/MRs. |
| Related pipeline/job | Pipeline ID, job ID, Runner ID, commit SHA. |
| Audit evidence | Event IDs, actor, IP, timestamp, and related changes. |
| Containment | Actions taken, executor, and timestamps. |
| Revocation/rotation | Token ID/safe fingerprint, disable timestamp, and replacement credential. |
| Verification | Test results for the new credential and checks for anomalous activity. |
| Closure | Approver closing the incident, root cause, and preventive actions. |

Normalize timeline timestamps to UTC when correlating APIs, SIEMs, and cloud logs. The GitLab UI may display local time, whereas the Audit Events API typically returns UTC timestamps. State timezones explicitly to avoid skew when establishing event order.

## 12. Investigation Example: PAT Appearing in a Job Log

Suppose a debug job accidentally prints the **DEPLOY_API_TOKEN** variable to the log. Job logs can be read by users with project permissions, and pipeline artifacts still exist.

~~~text
10:02 UTC  Pipeline 84521 started
10:04 UTC  Job debug_config wrote token value to log
10:07 UTC  Pipeline finished
10:20 UTC  Maintainer discovered credential in log
10:24 UTC  Incident opened, log access permissions reviewed
10:31 UTC  Old PAT revoked
10:38 UTC  Replacement PAT created with minimal scope
10:45 UTC  CI/CD variable updated and test pipeline re-run
11:05 UTC  Audit and cloud logs showed no unauthorized access
11:20 UTC  Job logs/artifacts handled per retention policy
~~~

Response steps:

1. Record project, pipeline ID, job ID, commit SHA, and when the log first appeared.
2. Identify owner, scope, expiry, and services accessible to the PAT.
3. Inspect the job script, shell tracing, includes, and commits around discovery time.
4. Revoke the old PAT; if used for production services, coordinate with the owner to update without unplanned disruption.
5. Create a replacement token with read/write access limited to the exact required APIs and store it in a secret store.
6. Fix the job so it does not print variables; disable debug tracing and purge artifacts/logs per policy after preserving evidence.
7. Search audit events for tokens, CI variables, members, Runners, and project settings; inspect logs of APIs the PAT could call.
8. Re-run the test pipeline, confirm the new token works, and verify the old token is rejected.
9. Record root cause, e.g., debug script using echo or enabling CI_DEBUG_TRACE, and add checks to prevent recurrence.

Deleting the token line from logs or rewriting commits is insufficient to close the incident. The old token must be revoked or rotated first.

## 13. Common Mistakes During Investigation

| Symptom | Cause | Remediation |
|---|---|---|
| Variable access not seen in audit UI | API/GraphQL variable access events may be streamed only, not stored in the database. | Check SIEM destinations and event types list; do not rely solely on UI. |
| Older events not found | API query exceeded 30-day window or logs passed retention. | Use SIEM/archives; split queries into chunks of at most 30 days. |
| Audit event lacks secret value | Audits record actions and metadata, not secret storage. | Cross-reference variable/token inventory and the credential issuer. |
| Masked variable still leaked | Script sent secret externally or wrote it to artifacts/caches. | Revoke/rotate, inspect network egress, artifacts, caches, and external logs. |
| Secret removed from Git but finding stays open | Old credential can still be used. | Revoke/rotate first, then transition finding to Resolved. |
| History rewritten but fork still holds secret | Forks/clones/mirrors kept old copies. | Revoke credential and notify copy holders per procedure. |
| Job token exposed after job ended | Token expired, yet actions during the job still require investigation. | Check actor, token permissions, Runner, pipeline, and long-lived credentials the job accessed. |
| No application logs on GitLab.com | GitLab operates and retains GitLab.com application logs. | Use audit events, job logs, pipeline metadata, and cloud/service logs. |
| Audit event streaming missing | Destination, network, auth header, or event type filter misconfigured. | Check destination status, delivery failures, filters, and event types. |
| Revoking token breaks systems | Token shared across services or no replacement prepared. | Map dependencies before rotating, notify owners, and test each consumer. |
| Secret scanner missed it | Secret did not match supported patterns, lived in unscanned files, or scanner never ran. | Maintain secret inventory, custom detection, and history checks; never treat a clean scan as proof. |

## 14. Hands-on Exercise

Create a test project containing no real secrets. Use a mock token with an easily recognizable format and a mock service:

1. Create a test CI/CD variable and record metadata: owner, scope, expiry.
2. Create a merge request changing a variable or CI/CD setting; view the corresponding audit event if your tier supports it.
3. Enable pipeline secret detection and run a scan against a test string recognized by the tool.
4. If the project has Ultimate, test secret push protection in a sandbox project; record events when a push is blocked and when an authorized user bypasses it.
5. Create a test job writing a mock value to logs; determine who has permission to read logs and artifacts.
6. Open a mock incident record noting discovery time, pipeline/job ID, secret type, and exposure location.
7. Revoke the mock token, create a new token with narrower scope, and update the variable.
8. Remove the mock value from test source and artifacts after preserving required evidence.
9. Re-run the pipeline and verify the old token no longer works while the new token works with expected permissions.
10. Locate audit events related to variables/tokens/Runners; note events absent from the UI that require streaming if your instance supports it.
11. Write a timeline and lessons learned, proposing a change to stop jobs from printing secrets or saving secrets into artifacts.

Do not use production credentials, never intentionally send real secrets onto the Internet, and do not modify audit/Runner settings of user-facing projects.

## 15. Self-Check

- [ ] I can distinguish audit events, application logs, job logs, and cloud audit logs.
- [ ] I know audit events record actor, action, target object, timestamp, and IP when available.
- [ ] I know some audit events are streaming-only and do not appear in UI/API.
- [ ] I know tier limits: Premium view/API, Ultimate streaming; Self-Managed has application logs per configuration.
- [ ] I can identify events related to CI variables, tokens, Runners, secret push protection, and deployments.
- [ ] I know how to query the Audit Events API by project/group/instance and the 30-day limit.
- [ ] I understand Masked does not prevent scripts from sending secrets externally or writing to artifacts/caches.
- [ ] I can distinguish secret push protection and pipeline secret detection.
- [ ] I can execute opening an incident, scoping, containing, revoking/rotating, cleaning up, and verifying.
- [ ] I understand removing a secret from Git history does not revoke credentials and does not purge forks/clones.
- [ ] I know how to correlate GitLab audit events with cloud, registry, and token-consuming service logs.
- [ ] I record timelines and evidence without copying verbatim secrets into tickets/logs.

## References

- [GitLab Docs: Security telemetry](https://docs.gitlab.com/security/security_telemetry/)
- [GitLab Docs: Audit event types](https://docs.gitlab.com/user/compliance/audit_event_types/)
- [GitLab Docs: Audit Events API](https://docs.gitlab.com/api/audit_events/)
- [GitLab Docs: Security incident response](https://docs.gitlab.com/security/responding_to_security_incidents/)
- [GitLab Docs: Secret detection](https://docs.gitlab.com/user/application_security/secret_detection/)
- [GitLab Docs: Pipeline secret detection](https://docs.gitlab.com/user/application_security/secret_detection/pipeline/)
- [GitLab Docs: Secret push protection](https://docs.gitlab.com/user/application_security/secret_detection/secret_push_protection/)
- [GitLab Docs: CI/CD variables](https://docs.gitlab.com/ci/variables/)
- [GitLab Docs: Automatic response to leaked secrets](https://docs.gitlab.com/user/application_security/secret_detection/automatic_response/)
