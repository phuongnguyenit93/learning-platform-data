# Revoking, Replacing Tokens, and Checking Affected Pipelines

A Maven Central user token is typically stored in a secret store and used by multiple pipelines to upload artifacts. When a token nears expiration, leaks, an owner leaves the team, or publish permissions change, simply creating a new token is not enough: you must know where the old token is used, update each place, verify that publishing flows work, and then revoke the old credentials according to the appropriate urgency level.

This lesson belongs to the **Publishing Tokens** chapter of the `DEVOPS_DELIVERY_AUTOMATION_ARTIFACT_MANAGEMENT_MAVEN_CENTRAL` module. The content covers managing the Central Publisher Portal token lifecycle, inventorying dependent pipelines, safely rotating credentials, and confirming no jobs still use the revoked token.

## 1. Understanding Which Token Is Being Managed

The Central Publisher Portal requires a **user token** to publish artifacts. Tokens are created from the [User Tokens](https://central.sonatype.com/usertoken) page and consist of a credential pair: token username and token password. At creation time, the Portal lets you set a display name and expiration. Credentials are displayed only in the token creation dialog; after closing it, users cannot reopen it to read old values. Therefore, save them immediately into an appropriate secret manager.

Distinguishing credential types:

| Component | Used For | Changed When Rotating Central User Token? |
| --- | --- | --- |
| Central Portal user token username/password | Authenticating the publisher when uploading, publishing, or calling Publisher APIs. | Yes. This is the target being replaced/revoked in this lesson. |
| Central Portal login password | Signing in to the Portal UI. | No. Rotating a user token does not change the account password. |
| GPG/PGP private key and passphrase | Signing artifacts to verify provenance/integrity. | No. This is a separate mechanism; do not change merely because the Central token rotated. |
| Maven server ID | Linking the publishing plugin with credentials in `settings.xml`. | Usually unchanged; ensure IDs still match after updating credentials. |
| Namespace permission | Account permission to publish under a namespace/groupId. | Does not automatically change when creating a new token. Manage separately when members/permissions change. |

**A token is not an artifact signature.** If a user token is revoked, already published artifacts are not deleted or modified; consumers can still download public releases. What is affected are publishing operations requiring authentication to Central Portal.

A token is also not a general Maven Central read credential. Maven Central lets users consume public artifacts without needing a Central publishing token. Never place publishing tokens into runtime applications, library config files, or published packages.

## 2. When Must a Token Be Revoked or Replaced?

Common scenarios:

- **Scheduled rotation:** token nears expiration or security policy requires periodic replacement.
- **Token exposed:** appeared in logs, commits, issues, chat, build files, or dumped environment variables.
- **Personnel change:** token owner leaves the team, changes roles, or no longer holds release responsibility.
- **Scope change:** one token previously shared across multiple projects/pipelines needs splitting into dedicated tokens with clear names and expirations.
- **Authentication errors:** token expired, revoked, or pipeline is still using old credentials.
- **Account/permission incident:** suspected account compromise, namespace permission change, or anomalous deployment.

Choose the response order by risk level:

| Situation | Appropriate Sequence |
| --- | --- |
| Planned rotation, old token shows no signs of exposure | Create new token, update and test consumers, then revoke old token. |
| Token approaching expiration | Create replacement token before expiry date; update and test pipelines without waiting for release jobs to fail. |
| Token suspected or confirmed exposed | Revoke affected token immediately, then create new token and update consumers; do not keep old token as fallback. |
| Token owner leaves the team | Revoke their tokens while also auditing membership and namespace permissions; issue tokens for the newly responsible release account. |
| Unknown where token is used | Inventory secret references, logs/audits, and configs before planned rotation; if exposure is suspected, prioritize immediate revocation and remediate disrupted pipelines afterward. |

**Do not assume creating a new token automatically invalidates the old token.** Manage each token by its name and status displayed in the Portal, and confirm the old token is revoked or expired. If the UI does not display a revoke action for a token needing handling, contact Central Support for guidance; do not rely on creating a new token as proof the old token is invalidated.

## 3. Inventorying Everywhere the Token Is Used

Before a planned rotation, identify where the token is referenced. Do not search by printing all secret values to logs. Use secret names, token names, server IDs, and reference configs to build the list.

| Storage/Consumption Place | Where to Check | Example Details to Record |
| --- | --- | --- |
| GitHub Actions | Repository secrets, environment secrets, organization secrets, reusable workflows, and actions calling release. | Secret name, repository/environment using it, workflow, and branch/tag trigger. |
| GitLab CI/CD | Project/group variables, protected/masked variables, runner variables, and include templates. | Variable key, project/group, protected status, environment scope. |
| Jenkins | Credentials Store, folder credentials, credential bindings, and shared libraries. | Credential ID, folder/job, credentials binding. |
| Azure DevOps | Pipeline variables, variable groups, secure files, or related service configurations. | Variable group, pipeline, environment/approval. |
| Buildkite or other CI | Secret store, pipeline settings, agent environment, and plugin configurations. | Secret key, pipeline, agent queue. |
| Developer release machine | `~/.m2/settings.xml`, `~/.gradle/gradle.properties`, JReleaser config, or personal secret manager. | Config path, server ID/property key, owner. |
| Publishing API client | Secret used to construct the Authorization header. | Secret reference, API client, deployment job. |
| Shared release scripts | Templates, scripts, container images, or variables injected at runtime. | Definition location and all consumers of the template. |

One token can be shared across multiple repositories. For example, a GitHub Actions organization-level secret can be referenced by many workflows; changing the secret in one place can affect multiple projects. Conversely, the same secret name in two different repositories may hold two independent values. Record the true scope of each secret before updating.

Create an inventory with columns:

| Field | Purpose |
| --- | --- |
| Token display name | Cross-reference the token in Central Portal. |
| Owner/account | Identify the Portal account that issued the token. |
| Expiration/status | Know how long the token remains valid. |
| Secret reference | Key name/credential ID in each system, never recording the value. |
| Pipeline/project/environment | Identify which jobs need updating. |
| Last successful publish | Helps prioritize active pipelines. |
| Responsible owner | Person confirming the pipeline after rotation. |
| Migration status | Not updated, updated, tested, completed. |

Never store token username/password in inventory tables, tickets, or runbook docs. Store only token names and reference paths to protected secrets.

## 4. Planned Rotation: Create New Token First, Revoke Old Token Later

When the old token has not been exposed, you can perform rotation with a brief transition window to avoid disruption:

1. **Lock down scope:** identify the Portal account, old token display name, expiration date, and all pipelines using it.
2. **Create replacement token:** sign in to the right Central Portal account, open [User Tokens](https://central.sonatype.com/usertoken), select Generate User Token, choose a recognizable name by system/project/environment, and set an expiration matching policy.
3. **Save credentials once:** copy both token username and token password directly from the dialog. Put them straight into the secret manager; never paste into chat, tickets, or commits.
4. **Update consumers:** replace secret references or credential values across every inventoried pipeline and release machine.
5. **Verify configuration:** ensure the publishing client reads the new secret and the server ID was not unintentionally altered.
6. **Verify each pipeline:** run an authentication check that does not alter deployments or run a release test per approved process.
7. **Monitor release jobs:** confirm logs show no authentication/authorization errors and valid deployments progress to the desired state.
8. **Revoke old token:** on the User Tokens page, locate the exact old token by display name and use the corresponding Revoke/Remove action if shown by the Portal; confirm the action. If no revoke control is visible, ask Central Support instead of assuming the token is disabled.
9. **Post-revocation check:** confirm the old token no longer works and pipelines have switched to the new token.
10. **Close rotation:** update inventory, new expiration date, responsible owner, and test evidence.

The Portal shows credentials only when creating the token; values cannot be retrieved after closing the dialog. Therefore, if the new token is saved wrongly or lost, generate another token and handle the unneeded token through the revocation workflow.

Public Publisher API documentation covers authentication and deployment operations, and does not provide an endpoint to manage/revoke user tokens. Do not use upload, status, publish, or drop deployment endpoints to try revoking credentials; manage tokens on the User Tokens page or request Central Support assistance when needed.

### Choosing Manageable Token Names

Names should help administrators identify purpose without revealing secret details. Example:

```text
acme-retry-client-github-actions-prod
acme-platform-release-jenkins
acme-sdk-release-local-maintainer
```

Do not include passwords, tokens, sensitive personal emails, or secret contents in names. If one token is shared across multiple pipelines, list all consumers in the inventory; using separate tokens per workload is better when processes and account limits allow.

## 5. Emergency Case: Token Exposed or Suspected Exposed

When a token is exposed, prioritize blocking use of the compromised credential. Do not wait until all pipelines are ready or wait for a normal rotation schedule.

Response sequence:

1. Identify the Central Portal account and affected token based on display name/owner, without copying the token into tickets.
2. Revoke the exposed token in Central Portal; if unable to act, contact Central Support immediately and request credential revocation.
3. Create a replacement token after securing account control, selecting an appropriate name/expiration.
4. Update secrets across affected release pipelines and release machines.
5. Check deployment history in the Portal for unrecognized deployments, anomalous states, or unexpected timestamps.
6. Check CI logs, organizational audit logs, and commit history to identify the leak source.
7. Delete or mask logs/files containing secrets if supported by the system; scrub commits per repository policy, without treating content deletion as sufficient to revoke credentials.
8. Check other credentials sharing the same exposure scope. If login passwords, GPG private keys, or other service tokens also leaked, handle each type separately.
9. Notify security/release owners per your organization's incident process.

If a token leaked in Git, the secret may still reside in commit history, forks, caches, logs, or mirrors. **Revoking the token is what invalidates the credential; deleting the string from a file only reduces visibility and cannot restore the secrecy of an already public token.**

During an incident, never use the old token as a rollback plan. Once the exposed token is revoked, pipelines must use new credentials. Also inspect deployment history: an abused publish token may have been used to submit unexpected artifacts into namespaces the account is authorized to manage.

## 6. Updating Maven, Publisher API, and CI Systems

### Maven settings.xml

Maven Central publishing plugin references a server ID, such as `central`, in `publishingServerId`. That ID must match `<server><id>` in Maven `settings.xml`.

```xml
<settings>
    <servers>
        <server>
            <id>central</id>
            <username><!-- Central token username from secret store --></username>
            <password><!-- Central token password from secret store --></password>
        </server>
    </servers>
</settings>
```

Example plugin configuration:

```xml
<plugin>
    <groupId>org.sonatype.central</groupId>
    <artifactId>central-publishing-maven-plugin</artifactId>
    <extensions>true</extensions>
    <configuration>
        <publishingServerId>central</publishingServerId>
    </configuration>
</plugin>
```

During rotation, you usually only replace the two credential values injected into server `central`; there is no need to change the ID. If you change the ID, update both the plugin and settings across every pipeline. Never commit settings with real credentials to the source repository.

### Publisher API

Central Publisher API uses a user token for authentication. Per Portal documentation, the username/password pair is joined with a colon and Base64-encoded; the value is sent in the `Authorization: Bearer ...` header. Base64 is only encoding, not security encryption. Never store the Base64 string in source code or logs because it can be used directly to authenticate.

Example header generation flow in Bash, using environment variables injected from a secret manager:

```bash
set +x
AUTH_B64="$(printf '%s:%s' "$CENTRAL_TOKEN_USERNAME" "$CENTRAL_TOKEN_PASSWORD" | base64 | tr -d '\r\n')"

curl --silent --show-error --fail \
  --request POST \
  --header "Authorization: Bearer $AUTH_B64" \
  "https://central.sonatype.com/api/v1/publisher/status?id=$CENTRAL_DEPLOYMENT_ID"

unset AUTH_B64
```

The status call requires a real deployment ID and corresponding access permissions. This is a status check that does not upload a new bundle; never enable `--verbose` or shell tracing when working with secrets. Never use publish/drop endpoints to test credentials.

### GitHub Actions and Other CI

Update secrets in the exact inventoried scope. For example, with GitHub Actions:

- If the workflow reads a repository secret, update the value under repository Settings → Secrets and variables → Actions.
- If using an environment secret, update it in the corresponding environment and confirm the release job actually runs with that environment.
- If using an organization secret, check the list of repositories allowed to access the secret.
- If the workflow uses reusable workflows or shared actions, check whether secrets are passed via `secrets: inherit` or explicit mapping.

For GitLab, Jenkins, Azure DevOps, Buildkite, and other tools, update the exact variable/credential ID in the corresponding secret system. Variable names are a project/plugin convention; there is no single universal name across all Gradle or JReleaser integrations.

Never pass tokens directly via command-line arguments like `-Dtoken=...`, never print the environment to logs, never enable `set -x`/debug in steps holding secrets, and never create debug artifacts containing `settings.xml` contents. Use secret injection and masking per CI platform mechanisms.

## 7. Verifying the New Token Without Creating an Unintended Release

A good check should prove the pipeline reads the new token properly without accidentally publishing a test bundle.

You can use the Publisher API to query the status of a known deployment. The Bash example above calls the status endpoint with a real deployment ID. In logs, retain only the deployment state and necessary result code; never log the Authorization header.

Verification indicators:

- The API returns deployment info the account is permitted to view, rather than an authentication error.
- The pipeline fetches the right new secret version from the secret manager.
- No logs expose token username/password or the Base64 Authorization value.
- Maven publishing plugin reads credentials from the exact server ID.
- On the next valid release run, the deployment is created and progresses through the expected Portal states.
- After revoking the old token, pipelines no longer use the old credential.

If no suitable deployment ID exists, do not upload dummy artifacts just to test. You can safely verify that secret references are updated and wait for an approved release to verify end-to-end. If a test publish is unavoidable, use a test artifact/version and namespace approved by the organization, then handle the deployment per Portal workflow.

### Interpreting Common Errors

| Result | Possibilities to Check |
| --- | --- |
| `401 Unauthorized` | Wrong token username/password, expired, revoked, or API header constructed incorrectly. |
| `403 Forbidden` | Account authenticated yet lacks permission for the operation/namespace, or policy rejected it. |
| Maven reports server credentials not found | `publishingServerId` does not match `settings.xml`, settings file not loaded, or secret injection missing. |
| Status API cannot find deployment | Wrong deployment ID, deployment does not belong to account, or inappropriate state/endpoint; do not rush to conclude token is wrong. |
| Local pipeline succeeds yet CI fails | CI uses a different secret scope, environment protection, stale runner, or different settings. |
| Pipeline succeeds yet old token is still used | A workflow/runner/credential binding was not updated; check inventory and reference logs without printing secret values. |

HTTP status is only the first signal. Read Portal errors, deployment ID, and namespace permissions to distinguish authentication from authorization. Do not retry uploads repeatedly without knowing whether the previous attempt created a deployment.

## 8. Checking Every Pipeline After Replacement

After secrets are updated, run checks across the consumer matrix. A pipeline is marked complete only when it proves it uses the new token and still retains proper release permissions.

| Pipeline/Consumer | Post-Update Check | Completion Evidence |
| --- | --- | --- |
| Maven release on GitHub Actions | Check server ID, secret scope, workflow trigger, and publish job. | Job reads new secret; approved release authenticates and uploads successfully. |
| Maven release on Jenkins | Check credential ID, folder scope, and `withCredentials`. | Release job no longer references old credential. |
| GitLab CI | Check protected/masked variables and environment scope. | Pipeline on release branch/tag receives the right new variables. |
| Azure DevOps/Buildkite | Check variable group/secret store and pipeline permissions. | Agent/job uses new secret without leaking in logs. |
| Publisher API client | Check how Base64 pair and Authorization Bearer are constructed. | Status query for valid deployment succeeds. |
| Developer release machine | Check `~/.m2/settings.xml`, `~/.gradle/gradle.properties`, and JReleaser config. | No old token remains in active configuration. |
| Shared release script/container | Check templates, images, and secret injection. | All consumers migrated to the new secret reference. |

Also check paused pipelines or scheduled-only jobs. A monthly cron release might not run on the rotation day; if you only inspect recently run jobs, the old token might remain undetected inside an unexecuted workflow.

After verifying each consumer, revoke the old token and run a check that does not use the old token. If a job starts failing, isolate by secret scope/credential reference before changing shared configs.

## 9. Consequences of Token Revocation

| Impact | Result |
| --- | --- |
| Job uploading new bundle with old token | Rejected on authentication once the token is invalidated. |
| Job querying Publisher API with old token | Cannot authenticate with that credential. |
| Artifacts already published on Maven Central | Not deleted or altered by token revocation. |
| Users downloading public dependencies | Do not need a Central publishing token and are not directly affected. |
| GPG signatures of already signed artifacts | Unchanged; GPG keys are a separate mechanism. |
| Pipelines using the new token | Continue working if account and namespace permissions remain valid. |
| Unupdated pipelines | May fail on the next publish/API call. |

Revoking a token does not automatically alter namespace permissions, revoke GPG keys, or delete credentials from CI files. When someone leaves the organization, handle **Central user token**, **organization membership**, and **namespace permission** together. Each layer has its own lifecycle.

If a pipeline is interrupted because the old token was revoked, never re-enable an exposed token just to restore publishing. Update the new secret, check account permissions, and re-run the job after determining the prior deployment's state to avoid sending duplicate bundles.

## 10. Hands-On Exercise: Replacing a Shared Token Across Three Pipelines

The `Acme` team currently uses one Central Portal token named `acme-release-shared` for three consumers:

- GitHub Actions of repository `retry-client`, secrets `CENTRAL_USERNAME` and `CENTRAL_PASSWORD`.
- Jenkins job `platform-release`, credential ID `central-publisher`.
- Maintainer's release machine, credentials in `~/.m2/settings.xml` with server ID `central`.

The token has 10 days before expiration. The team wants to replace the token with `acme-retry-client-github-actions` and `acme-platform-jenkins` to isolate pipelines. A deployment uploaded yesterday is already in `PUBLISHED` state.

**Questions:**

1. Before creating new tokens, what details besides the token name must be inventoried?
2. Should the old token be revoked immediately after creating the new GitHub token?
3. Which places must be updated before revoking the shared token?
4. Can yesterday's deployment ID be used to verify the new token? Why?
5. If the old token is found in public logs, how does the sequence change?

**Solution guide:**

1. Confirm the Portal account, expiration, owner, namespace permissions, and secret/credential references across all three consumers. Record who is responsible for verifying each pipeline.
2. In a planned rotation, not yet. Create all needed new tokens, update each consumer, verify, and only then revoke the old token. Do not revoke right after updating one pipeline because Jenkins and the maintainer machine still depend on the old token.
3. Update GitHub repository/environment secrets, the Jenkins credential ID, and the corresponding secret on the maintainer machine. If the old token is shared across any other projects, check those consumers too.
4. Yes, you can use the PUBLISHED deployment ID to call the status endpoint with the new token, provided the deployment falls within the account's accessible scope. This is an API check that avoids uploading a new release.
5. Revoke the exposed token immediately, with no overlap period. Create replacement tokens, update all three consumers, inspect deployment history and logs, and rotate other secrets if there is evidence they were also exposed.

## 11. Rotation Closure Checklist

| Item | Completion Condition |
| --- | --- |
| Inventory | Listed token display name, owner, expiry, and all consumers. |
| New token | Created with appropriate name and expiration; credentials stored safely. |
| Secret references | Updated across relevant GitHub/GitLab/Jenkins/Azure/Buildkite/release machines. |
| Maven config | Server ID still matches `publishingServerId`; settings contain no old token. |
| API client | Authorization Bearer built from new credential pair; header not logged. |
| Pipeline tests | Each consumer verified; scheduled jobs and shared scripts also reviewed. |
| Old token | Revoked or confirmed expired; no remaining consumers using it. |
| Security review | If token leaked, reviewed logs, commit history, and anomalous deployments. |
| Access review | Account and namespace permissions remain appropriate; membership updated if owner left team. |
| Evidence | Recorded rotation timestamp, token display name, secret references, verifier, and test results; never stored credentials. |

## Official References

- [Generating a Portal Token for Publishing](https://central.sonatype.org/publish/generate-portal-token/) — creating tokens, setting name/expiration, and saving one-time visible credentials.
- [Publishing by Using the Portal Publisher API](https://central.sonatype.org/publish/publish-portal-api/) — Bearer token authentication, checking deployment status, and Publisher API operations.
- [Maven Publishing](https://central.sonatype.org/publish/publish-portal-maven/) — configuring Maven `settings.xml`, server ID, and publishing plugin.
- [Organization Management](https://central.sonatype.org/publish/publish-portal-organizations/) — managing members, namespace permissions, and audit trails.
- [Support](https://central.sonatype.org/pages/support/) — contacting Central Support when credential or access handling is needed; never send tokens or private keys to support.

The rotation process is complete when the new token is safely stored, all related pipelines use and have verified the new credentials, the old token is revoked or expired, and the team holds evidence for each consumer. This approach minimizes downtime, avoids missing scheduled jobs, and preserves accountability for every release.
