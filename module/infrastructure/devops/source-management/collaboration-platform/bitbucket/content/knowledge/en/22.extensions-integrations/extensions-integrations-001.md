# Connecting Jenkins or Bamboo and Returning Build Status to Bitbucket Cloud

> **Chapter:** Extensions and Integrations  
> **Module:** `COLLABORATION_BITBUCKET` — organizing collaborative development on Bitbucket using workspaces, Git repositories, permissions, branches, pull requests, code review, merge checks, Bitbucket Pipelines, webhooks, runners, and security.  
> **Scope:** **Bitbucket Cloud** as the source code host displaying **commit build statuses** from external CI; **Jenkins** or **Bamboo Data Center** executes builds. Exercises use the workspace `commerce-team`, repository `payment-api`, a Jenkins/Bamboo sandbox, and placeholder addresses. Do not configure on production CI or repositories without authorization.

The `payment-api` development team hosts Git on Bitbucket Cloud, while CI still runs on Jenkins due to internal toolchains. Another team uses Bamboo Data Center to build and test on available agents. Reviewers want to see directly inside the pull request (PR): **has the latest commit been built, is the build running or failing, and which URL links to the logs?** If results reside only in Jenkins/Bamboo, reviewers must switch tools manually and may mistake a green build from an old commit for the current commit.

The solution is to connect **two flows**:

1. **Bitbucket → CI:** a webhook or change detection mechanism notifies Jenkins/Bamboo that there is a commit, branch, or PR to check.
2. **CI → Bitbucket:** Jenkins/Bamboo sends a **build status** tied to a **Git commit SHA**, including state, `key`, name, description, and a URL to the build run.

**Core idea:** webhooks are used to **trigger/wake up CI**; commit statuses are used to **return results to Bitbucket**. These are two independent directions: a successful webhook delivery to Jenkins does not prove Jenkins sent a build status, and posting a `SUCCESSFUL` build status does not prove the webhook ever worked.

## 1. Learning Objectives

After this lesson, you can:

1. Diagram the Bitbucket Cloud → Jenkins/Bamboo → Bitbucket Cloud flow and identify both integration channels.
2. Distinguish between `push` webhooks, PR webhooks, SCM polling, branch indexing, and the commit-status REST API.
3. Choose **Jenkins Bitbucket Branch Source** for Multibranch Pipelines/Organization Folders and recognize that the legacy **Bitbucket** plugin uses a different webhook endpoint.
4. Configure a Jenkins Multibranch Pipeline: Bitbucket branch source, credentials, branch/PR discovery, Jenkinsfile, webhook, and build-status notification.
5. Understand when **Bitbucket Build Status Notifier** or manual API calls are needed; avoid sending duplicate statuses.
6. Connect **Bamboo Data Center** using a **Bitbucket Cloud source repository**, plan/branch detection, webhook triggers, and credentials.
7. Explain how Bamboo can automatically update build statuses when configured with the right repository type and API token.
8. Create/read build statuses using the REST API `/2.0/repositories/{workspace}/{repo_slug}/commit/{sha}/statuses/build`.
9. Use `key`, `state`, `name`, `description`, `url`, and `refname` for their intended purposes.
10. Design a stable `key` for reruns so historical FAILED statuses do not accidentally block PRs.
11. Distinguish **source HEAD SHA**, merge test commits, and build run numbers; attach statuses to the correct PR commit.
12. Combine build statuses with PR reviews, merge checks, and branch restrictions without treating green CI as an approval.
13. Protect tokens, webhook secrets, Jenkins agents, Bamboo agents, and untrusted PR sources.
14. Diagnose non-triggering builds, webhook 4xx/5xx errors, build status 401/403/404 errors, wrong SHAs, duplicate keys, and stuck `INPROGRESS` statuses.
15. Complete the lab safely with a sandbox repository without using production credentials.

**Prerequisites:** Familiarity with Git SHAs, PRs, YAML, and basic Jenkins Pipeline or Bamboo plans. Appropriate webhook/CI administrative permissions are required; use minimum-scope accounts/tokens. Menus may vary by plugin/Bamboo version; verify against official documentation before taking action.

## 2. Two-Way Architecture: Outbound Events, Inbound Statuses

```text
Developer pushes commit abc123 to feature/payment-timeout
                           │
                           ▼
                Bitbucket Cloud repository
                           │
                           │ repo:push / PR event
                           ▼
                Bitbucket Cloud webhook
                           │ HTTPS + signature
                 ┌─────────┴─────────┐
                 ▼                   ▼
               Jenkins             Bamboo
        (Multibranch job)        (Plan/branch)
                 │                   │
                 ├── Checkout Git SHA
                 ├── Build / lint / test
                 ├── Scan / package
                 └── Record CI outcome
                 │                   │
                 └─────────┬─────────┘
                           │
                           │ POST/PUT commit build status
                           ▼
                 Bitbucket Cloud REST API
                           │
                           ▼
               Build status on commit SHA
                           │
                  Commit / PR Builds panel
                           │
                 Reviewer + merge checks
                           │
                           ▼
                     Merge decision
```

Both Jenkins and Bamboo do not necessarily run on the same repository. If both run, clearly define which tool checks what, avoid duplicate jobs, and separate the two status keys.

### 2.1. Scope of Responsibilities

| Component | Responsible for | Does not replace |
| --- | --- | --- |
| **Bitbucket repository** | Git commits, branches, PRs, permissions, and merge policies | CI runtime |
| **Bitbucket webhook** | Delivering events to an external CI endpoint | Guaranteeing build completion |
| **Jenkins** | Scheduling and running Jenkinsfiles/jobs/agents | PR approvals |
| **Bamboo** | Running plans/jobs/stages/agents based on triggers | Bitbucket branch restrictions |
| **Commit status** | Reporting the result of a check attached to a commit | Detailed Code Insights reports |
| **Merge checks** | Evaluating merge conditions by configuration/plan | Substantive testing |
| **Runner/agent** | Machine executing CI commands | Webhook receiver or source repo |

### 2.2. Status on a PR Is Not Necessarily Full Deployment

A CI build may succeed on a commit, yet that revision has not been deployed to Staging or Production. Avoid naming a status `PRODUCTION-READY` if the job only runs unit tests. Important checks should each have their own status and a clearly descriptive name.

## 3. Choosing an Integration Approach: Native Plugin or Manual REST API?

| Need | Preferred approach | What to verify |
| --- | --- | --- |
| Jenkins auto-discovers branches/PRs | **Bitbucket Branch Source** + Multibranch | Branch/PR discovery, Jenkinsfile, and webhook |
| Simple Jenkins freestyle job | **Bitbucket** plugin or appropriate SCM trigger | `/bitbucket-hook/` endpoint and SCM mapping |
| Jenkins needs custom status or key naming | Build Status Notifier or REST API | Not reporting the status twice |
| Bamboo Data Center with Bitbucket Cloud repo source | **Native Bamboo Bitbucket Cloud integration** | API token, plan trigger, FQDN |
| Other CI or Bamboo not publishing statuses | **Commit status REST API** | Accurate SHA/key/auth |
| Enforce passing build before merge | **Bitbucket merge checks** | Latest-commit evaluation rule and Premium enforcement |

Do not attach three status notifiers to the same Jenkins job just because each tool exists. First verify whether the plugin already sends statuses automatically.

### 3.1. Two Easily Confused "Build" Terms

- **Jenkins/Bamboo build run:** a CI execution with a build number, agent, logs, and artifacts.
- **Bitbucket build status:** a metadata object in Bitbucket attached to a **commit**; it has a `key` to identify the check.

One build run can produce one or several statuses, but it **does not automatically** create a new status in Bitbucket unless plugin/REST integration is working.

## 4. Preparing the Integration and Least-Privilege Permissions

### 4.1. Input Checklist

Before configuring, identify:

```text
Workspace slug: commerce-team
Repository slug: payment-api
Jenkins URL: https://jenkins.example.test
Bamboo URL: https://bamboo.example.test
Branch: feature/payment-timeout
PR destination: main
Source HEAD: a full commit SHA, obtained from Bitbucket
Webhook events: push and/or PR created/updated
Status keys: ci/jenkins/unit, ci/bamboo/integration
```

The `example.test` addresses are illustrative only; do not use them as real webhooks.

### 4.2. Required Permissions to Verify

| Task | Who/what permission should perform it |
| --- | --- |
| Add webhook in Bitbucket | Repository administrator or appropriate webhook permission |
| Configure Jenkins plugins/credentials | Jenkins administrator |
| Create Multibranch Pipeline | Authorized Jenkins project/job owner |
| Configure Bamboo repository and plan | Bamboo admin/project admin per setup |
| Clone private repo | Identity with repository read permission |
| Post commit status to repo | Identity/token with appropriate API scopes and repo permissions |
| Configure merge checks | Repository/project administrator per policy |
| Auto-create webhooks | Credential permitted to manage webhooks, not read-only by default |

**Do not use a full-privilege workspace admin token** when a CI system only needs to read code and write statuses. Determine scopes for the exact plugin/version and API endpoint instead of copying a broad scope set from an old example.

### 4.3. Separating Three Credential Types

1. **SCM checkout credential:** reads private Git source; only grant write access if pushing is genuinely required.
2. **Webhook management credential:** creates/edits webhooks if auto-registration is chosen.
3. **Commit-status credential:** calls the REST API to update build statuses.

An integration can reuse credentials when valid, but separating them enables per-function revocation and reduces blast radius if compromised.

## 5. Network Requirements, HTTPS, and Webhook Security

Bitbucket Cloud must send HTTPS requests to a CI endpoint it is permitted to reach.

- Jenkins/Bamboo running on a private network may need a controlled reverse proxy/gateway.
- HTTPS certificates must be valid; never disable TLS verification as a "quick fix."
- On Jenkins, **Manage Jenkins → System → Jenkins Location** needs the correct base URL for auto-registration to work.
- For Bamboo, the external URL must be an **FQDN** so build-status links function properly according to Atlassian.
- Proxies/firewalls must allow protected inbound webhooks and outbound REST API calls to Bitbucket.
- Avoid exposing the Jenkins/Bamboo dashboard, credentials, and administrative endpoints broadly to the Internet.

### 5.1. Verifying Webhook Signatures

With Bitbucket Branch Source, plugin documentation guides configuring a **webhook secret** and enabling **signature verification** in the Bitbucket Endpoint. The secret is used to verify that payloads originate from a trusted source and have not been altered according to the signing mechanism.

Requirements:

1. Generate a strong secret and store it in the Jenkins credentials store.
2. Enable signature verification for the Bitbucket endpoint in Jenkins.
3. Configure the exact same secret on the Bitbucket Cloud webhook.
4. Do not log the raw secret.
5. Rotate/reconfigure on both sides when changing it.
6. Restrict event types; prevent webhook listeners from executing code based on unverified URLs.

**A webhook receiving a valid request does not prove the sender is authorized to run production jobs.** Job authorization and secret access still must be controlled in Jenkins/Bamboo.

### 5.2. Why Not Put Tokens in Webhook URLs?

URLs containing tokens can appear in web server logs, reverse proxies, monitoring systems, or tickets. Avoid query tokens; prefer signature/header authentication mechanisms supported by the integration. Do not copy anonymous trigger endpoints outside official plugin guidance.

## 6. Bitbucket Webhook Events to Subscribe To

Bitbucket Cloud webhooks provide events such as:

| Event family | Practical purpose | Notes |
| --- | --- | --- |
| Repository **Push** | Detect new commits/refs | Usually the primary CI trigger |
| Pull request **Created** | Build new PRs | Requires plugin/plan PR support |
| Pull request **Updated** | Rebuild when source/metadata changes | Avoid generating unnecessary builds |
| Pull request **Merged** | Handle merged PR state or release triggers | Target-branch builds may be separate |
| Pull request **Declined** | Stop/clean up PR jobs or branch plans | Avoid running CI for closed PRs |
| Commit status created/updated | Detect when a new build status is posted | **Do not select as the main CI rebuild trigger** |

### 6.1. Avoiding Webhook Loops

A dangerous design flaw:

```text
External CI finishes
   → posts commit status
   → Bitbucket emits commit-status-updated event
   → webhook triggers same CI again
   → another status posted
   → loop
```

Subscribe only to genuinely needed events: code-changing pushes/PRs. If status events are received as well, the listener must ignore them when deciding whether to trigger builds. Implement idempotency keyed by `(repo, event, commit SHA, logical job)` to handle webhook retries.

### 6.2. One Event Does Not Guarantee Exactly One Build

Webhooks can be redelivered; plugins may scan branches twice; pushing to a branch with an open PR may trigger both a branch job and a PR job. Therefore, log:

- Delivery/event identifier if available.
- Repository, branch, PR ID, source SHA.
- Selected job/plan.
- Build number/run URL.
- Trigger reason.
- Appropriate deduplication/throttling mechanism.

Do not expect webhooks to have exactly-once delivery.

## 7. Jenkins: Choosing the Right Plugin

Two popular plugins have similar names but are not equivalent.

| Jenkins Plugin | Commonly used for | Illustrative Webhook URL |
| --- | --- | --- |
| **Bitbucket Branch Source** | Multibranch Pipeline, Organization Folder, branch/PR discovery | `/bitbucket-scmsource-hook/notify` |
| **Bitbucket** (legacy-style webhook integration) | Freestyle/jobs with "Build when a change is pushed to Bitbucket" trigger | `/bitbucket-hook/` |
| **Bitbucket Build Status Notifier** | Explicitly sending statuses via a build/Pipeline step | Does not necessarily provide this webhook itself |

**These are two different webhook paths.** Do not point a Bitbucket Branch Source webhook to `/bitbucket-hook/` and expect multibranch auto-discovery to work. Conversely, the traditional Bitbucket plugin endpoint requires a **trailing `/`**.

The Bitbucket Branch Source plugin documentation is maintained within the Jenkins project; when choosing a version, check Jenkins core compatibility, plugin dependencies, security advisories, and changelogs.

### 7.1. When to Use Branch Source

- You have many feature branches.
- You want automatic PR discovery and PR job creation.
- You keep a Jenkinsfile in Git.
- You want organization-level management by workspace/Organization Folder.
- You want the plugin to report build status automatically after checkout and upon completion.

### 7.2. When the Legacy Plugin Is Still Used

- A simple Freestyle job already exists.
- The organization has not migrated to Multibranch yet.
- You only need to trigger on pushes to a pre-configured repo/branch.

Do not blindly migrate production CI between the two plugins without checking build history, credentials, webhook paths, and status keys.

## 8. Configuring Jenkins Bitbucket Branch Source

### 8.1. Installing and Verifying the Plugin

In a Jenkins sandbox you administer:

1. Go to **Manage Jenkins → Plugins**.
2. Install/verify **Bitbucket Branch Source** and its dependencies.
3. Check Jenkins version/plugin compatibility.
4. Go to **Manage Jenkins → System** and locate Bitbucket Endpoints/Jenkins Location.
5. Confirm the Jenkins URL is the correct public HTTPS URL behind your reverse proxy.
6. Prepare credentials of the type supported by the plugin.

### 8.2. Bitbucket Cloud Credentials

The Branch Source plugin currently supports Cloud authentication types such as:

- Scoped repository/project/workspace **access tokens**: typically stored as a Jenkins **Secret text** credential.
- User **Atlassian API token with scopes**: per the plugin user guide, use a Jenkins **Username with password** credential, where the username is the **Atlassian account email** and the password is the API token.
- OAuth consumer when needed, per plugin instructions.

**Do not confuse with Git HTTPS:** Atlassian notes that Git clone via API token can use a **Bitbucket username** or static username; however, **when the Branch Source plugin calls Bitbucket APIs using a user API token, it requires the account email** as described in the plugin configuration docs.

**Do not use legacy app passwords** in new designs: Atlassian deprecated them in 2026 per documentation. All credentials must have expiry/rotation and be stored in the Jenkins credential store, never hardcoded in a Jenkinsfile.

### 8.3. Creating a Multibranch Pipeline

1. Jenkins → **New Item**.
2. Select **Multibranch Pipeline**.
3. Under **Branch Sources**, select **Bitbucket**.
4. Select the Bitbucket Cloud endpoint and credentials.
5. Enter **repository owner** as the Bitbucket **workspace slug**, e.g., `commerce-team`.
6. Enter **repository name/slug**, e.g., `payment-api`.
7. Configure branch/PR discovery traits as needed, considering fork PR trust.
8. Verify the appropriate **Script Path**, typically `Jenkinsfile` by default.
9. Save and run **Scan Multibranch Pipeline Now** initially.
10. Confirm branches and PR jobs are discovered, then check builds/logs.

### 8.4. Organization Folder

If a workspace contains many repositories, you can use an **Organization Folder** with the Bitbucket Team/Project repository source to automatically discover readable repos.

The benefit is reducing per-repo configuration overhead. The risk is that a broad access token or webhook can affect many repositories; scope and rate limits must be reviewed. Do not open an organization folder to every sensitive repository if the CI team lacks isolation policies.

## 9. Jenkins Branch Source Webhooks

### 9.1. Auto-Registration When Permitted

In **Manage Jenkins → System → Bitbucket Endpoints**, if the integration supports it:

1. Select **Manage hooks**.
2. Use a credential with sufficient permissions to create/edit webhooks in Bitbucket.
3. Provide the correct Jenkins public URL.
4. Configure webhook signing secret/verification.
5. Save and verify the webhook appears in repository settings.

When Bitbucket sends an event, Jenkins Branch Source can reindex the repo/PR and trigger the matching job.

### 9.2. Manual Registration When Jenkins Does Not Manage Webhooks

In the Bitbucket Cloud repository:

1. **Repository settings → Webhooks → Add webhook**.
2. Give it a name, e.g., `jenkins-branch-source`.
3. URL:

```text
https://jenkins.example.test/bitbucket-scmsource-hook/notify
```

4. Select the events required by the plugin, typically Push and PR updates depending on traits/workflow.
5. Configure the shared secret if signature verification is enabled.
6. Save, send a test push on the sandbox.
7. Check **View requests** and the Jenkins indexing log.

**Do not append the `server_url` query parameter meant for Bitbucket Data Center** to a Cloud webhook unless documentation requires it.

### 9.3. Verifying the Webhook from Both Sides

| Location | What to inspect |
| --- | --- |
| Bitbucket → Webhooks → View requests | HTTP status and response, event type, timestamp |
| Reverse proxy | Whether the request reached the exact endpoint, TLS/ACL not blocking |
| Jenkins system log | Webhook received, signature/matching |
| Multibranch → Scan log | PR/branch discovered |
| Branch/PR job | Scheduled and assigned a build number |
| Bitbucket commit/PR | Build status attached to the right SHA and Jenkins link |

An HTTP `2xx` on the webhook only confirms the **request-receiving** layer; it does not guarantee checkout/test/status publishing succeeded.

## 10. Sample Jenkinsfile and Automatic Status Notification

A simple Jenkins Multibranch Pipeline in a sandbox repository might use:

```groovy
pipeline {
    agent any

    options {
        timestamps()
        timeout(time: 20, unit: 'MINUTES')
    }

    stages {
        stage('Checkout') {
            steps {
                checkout scm
                sh 'git rev-parse HEAD'
            }
        }

        stage('Validate') {
            steps {
                sh 'echo "Run the project checks here"'
                sh 'test -f README.md'
            }
        }
    }

    post {
        always {
            echo "Jenkins result: ${currentBuild.currentResult}"
            echo "Build URL: ${env.BUILD_URL}"
        }
    }
}
```

**Assumption:** The Jenkins agent is Unix/Linux and the repository contains `README.md`. For Windows agents, replace the shell commands with corresponding PowerShell/batch commands. This is a lab build, not a production test suite.

### 10.1. Automatic Status via Branch Source

According to the plugin user guide, **Bitbucket Branch Source** can:

- Send `INPROGRESS` after SCM checkout succeeds.
- Send the final status when the build finishes.
- Map Jenkins `SUCCESS` → Cloud `SUCCESSFUL`, `FAILURE` → `FAILED`.
- Optionally map `UNSTABLE` to `SUCCESSFUL` or `FAILED`.
- Map `ABORTED`/`NOT_BUILT` to `FAILED` or `STOPPED` per configuration.

There is no need to add `curl` just to produce an identical status if the plugin is already working.

### 10.2. If the Build Fails Before Checkout

Because the plugin typically creates the `INPROGRESS` status **after checkout**, a configuration error prior to checkout may leave Bitbucket without the expected status. When investigating, check Jenkins build logs and plugin notification logs rather than assuming Bitbucket lost data.

### 10.3. PR Merge Builds and Source SHA

Multibranch PR jobs may check out a **synthetic merge/test commit** to test integration with the destination branch. The `git rev-parse HEAD` SHA on the worker **does not necessarily equal** the PR's source branch HEAD.

When creating a status manually for a PR, you must retrieve the **source HEAD SHA** from appropriate SCM/PR metadata; do not blindly take the merge test SHA. This determines whether Bitbucket associates the status with the current PR.

## 11. Legacy Jenkins Bitbucket Plugin

The **Bitbucket** plugin uses a Cloud webhook in the form:

```text
https://jenkins.example.test/bitbucket-hook/
```

Note the **trailing slash**. This plugin is commonly used with jobs enabling the option:

```text
Build when a change is pushed to Bitbucket
```

Upon receiving a push, it checks jobs with that trigger enabled, matching SCM URLs, and changes detected by Git SCM, then schedules builds.

### 11.1. Differences from Branch Source

| Aspect | Branch Source | Traditional Bitbucket Plugin |
| --- | --- | --- |
| Purpose | Multibranch, PR discovery | Triggering jobs with configured SCM |
| Cloud Endpoint | `/bitbucket-scmsource-hook/notify` | `/bitbucket-hook/` |
| Branch indexing | Core capability | Depends on multibranch trigger config |
| Auto-send status | Yes via plugin trait | Not implied by default; check notifier |
| When to choose | Jenkinsfile projects with many branches/PRs | Simple existing jobs |

Do not mix both endpoints in the same webhook. If both plugins are installed, clearly separate which webhook serves which job to avoid triggering jobs twice.

## 12. Jenkins Build Status Notifier: When Manual Control Is Needed

The **Bitbucket Build Status Notifier** plugin provides a Pipeline step such as:

```groovy
bitbucketStatusNotify(
    buildState: 'INPROGRESS',
    buildKey: 'ci-jenkins-unit',
    buildName: 'Jenkins unit tests'
)
```

After tests pass:

```groovy
bitbucketStatusNotify(
    buildState: 'SUCCESSFUL',
    buildKey: 'ci-jenkins-unit',
    buildName: 'Jenkins unit tests'
)
```

On failure:

```groovy
bitbucketStatusNotify(
    buildState: 'FAILED',
    buildKey: 'ci-jenkins-unit',
    buildName: 'Jenkins unit tests'
)
```

These are **independent examples** of the plugin API, not three commands called unconditionally in sequence regardless of build result. Required plugin credentials, status write permissions, and the proper Git SCM context are needed.

### 12.1. Do Not Send Duplicate Statuses

If Branch Source already publishes a status automatically for the same build, do not also enable the notifier **with a different key** just to create an equivalent build status. Doing so can cause:

- Two build statuses for the same job and SHA.
- An old red status never getting updated.
- Merge checks miscounting the number of builds.
- Reviewers not knowing which status is authoritative.

Choose one primary notifier; if customization is required, disable auto-notification via the **supported trait** and configure an explicit key.

### 12.2. How Should `UNSTABLE` Be Mapped?

`UNSTABLE` in Jenkins typically indicates tests or quality checks with warnings. Deciding whether to map it to FAILED or SUCCESSFUL must follow policy. For mandatory tests, it should generally map to FAILED or a gate-failing state. Do not automatically map all UNSTABLE → SUCCESSFUL just to make PRs green.

## 13. Bamboo Data Center: Connecting a Bitbucket Cloud Repository

**Bamboo** in this lesson refers to Atlassian's **Data Center** CI system; **Bitbucket Cloud** remains the host for source code and commit statuses. Do not confuse Bamboo Data Center with Bitbucket Data Center/Server.

Per current Bamboo Data Center documentation, Bitbucket Cloud repositories can be configured at:

- **Global linked repositories:** reused across multiple plans.
- **Plan-level repositories:** used within a plan.
- **Job-level repositories:** used within a job.

Atlassian guidance prefers **global linked source repositories** when multiple plans need reuse.

### 13.1. Prerequisites Before Configuration

- Bamboo server/agents have the appropriate Git capability installed and declared.
- Bamboo has network connectivity to Bitbucket Cloud for cloning/API calls.
- Credentials have sufficient permissions to read the repository and PRs if needed.
- The Bamboo URL is a **fully qualified domain name (FQDN)**, important for status links.
- Plans/jobs have appropriate permissions and agent requirements.
- If using webhooks, Bitbucket Cloud must be able to send HTTPS requests to the Bamboo endpoint.
- Select account/token types according to the documentation for the **Bamboo version in use**.

### 13.2. Creating a Bitbucket Cloud Source Repository

1. Open Bamboo Data Center in the linked/global or plan/job repository configuration area.
2. Select **Add repository**.
3. Choose source repository type **Bitbucket Cloud** (do not select Generic Git if you want native integration).
4. Name the repository clearly.
5. Configure credentials for private repositories: **Atlassian API token with scopes** or another method genuinely supported by your Bamboo version.
6. Select the appropriate **Workspace**, **Repository**, and **Branch**.
7. Enable **Enable webhooks** if you want event-driven triggers and branch/PR detection support.
8. Save and verify Bamboo can clone/check out the code.
9. Create or link a Bamboo plan using this repository.
10. Run a test build on a sandbox branch and check the Bitbucket status.

**Important for 2026:** app passwords were deprecated per Atlassian documentation as of **June 9, 2026**. Do not use old examples requiring app passwords as the default approach. Use scoped API tokens and check authentication requirements for your Bamboo version.

### 13.3. Relationship Between Repository Type and Build Statuses

Atlassian states that **Bamboo automatically updates build statuses in Bitbucket Cloud** when a plan is configured with a supported repository type (**Bitbucket Cloud**, among the eligible types) and valid credentials (email + API token).

Build statuses can appear on **commit, branch, and pull request** screens in Bitbucket. When configured properly, there is no need to add a separate `curl` script just to resend statuses for the same plan.

## 14. Bamboo Webhooks: Triggering Plans from Push and PR Events

### 14.1. Auto-Registering Webhooks from Bamboo

If the Bamboo credentials have webhook administration permissions in Bitbucket Cloud:

1. In the Bamboo source repository, enable **Enable webhooks**.
2. Use the **Register webhook** button.
3. Choose credentials with appropriate permissions for repository webhooks.
4. Configure a Bamboo URL reachable by Bitbucket Cloud.
5. Verify the new webhook appears in Bitbucket Cloud Repository settings.
6. Push a change or create a sandbox PR.
7. Check plan triggers, build results, and statuses in Bitbucket.

### 14.2. Manual Registration from Bitbucket

In **Repository settings → Webhooks → Add webhook**, per Bamboo documentation:

```text
https://bamboo.example.test/rest/bitbucket-cloud/latest/webhooks
```

Recommended events:

- **Repository Push**.
- **Pull request Created**.
- **Pull request Updated**.
- **Pull request Merged**.
- **Pull request Declined**.

Then in the Bamboo plan:

```text
Actions → Configure plan → Triggers → Add trigger
→ Bitbucket Cloud repository trigger
```

Bamboo documentation notes that repository event triggers differ from polling. Do not enable two mechanisms unnecessarily and then wonder why builds repeat.

### 14.3. When the Webhook Exists but the Plan Does Not Build

- Verify **Enable webhooks** in the Bamboo source repository.
- Verify the **Bitbucket Cloud repository trigger** is present in the plan.
- Check the event type Bitbucket is sending.
- Check webhook request/response history in Bitbucket settings.
- Verify Bamboo receives the request, plus credentials/permissions.
- Check which repo/branch/PR the plan is actually monitoring.
- Check the build queue and agent availability.

A successful webhook HTTP status only proves the request was received; the plan still must detect changes and be permitted/scheduled to run.

## 15. Bamboo Build Status: Automatic or REST API?

When Bamboo uses the **Bitbucket Cloud** repository type and valid credentials, Atlassian documentation confirms **build status updates are configured automatically** for private/public repositories.

### 15.1. Verification Steps

1. Run a Bamboo plan build on a new commit.
2. Open the build result in Bamboo, noting plan key/build number/source SHA.
3. Open the exact commit in Bitbucket Cloud.
4. Check the build status and URL pointing back to Bamboo.
5. Open the PR containing the commit and check the Builds panel.
6. If missing, check Bamboo integration logs and credentials.
7. Only add custom REST notifications after confirming native integration does not meet the requirement.

### 15.2. Troubleshooting Logging per Atlassian

Bamboo Support recommends inspecting these logger packages:

```text
com.atlassian.bamboo.plugins.bitbucket.events
com.atlassian.bamboo.plugins.bitbucket.impl
```

Operations teams can enable controlled logging to see why a status update failed to send or why an API response failed. Enable verbose logging only during the investigation window; do not push tokens or sensitive payloads into long-term storage.

### 15.3. Do Not Assume All Bamboo Plans Have Statuses

If a Bamboo plan uses the **Generic Git repository type**, lacks an API token, or Git checkout does not resolve the repository properly, native behavior may not work as expected. Compare against documented integration requirements; do not assume Bamboo Server and Bitbucket Cloud both being Atlassian products guarantees statuses appear automatically.

## 16. REST API: Returning Status from Any CI

Bitbucket Cloud provides the **Commit statuses** API group, typically:

```text
POST /2.0/repositories/{workspace}/{repo_slug}/commit/{commit}/statuses/build
GET  /2.0/repositories/{workspace}/{repo_slug}/commit/{commit}/statuses
GET  /2.0/repositories/{workspace}/{repo_slug}/commit/{commit}/statuses/build/{key}
PUT  /2.0/repositories/{workspace}/{repo_slug}/commit/{commit}/statuses/build/{key}
```

Base URL:

```text
https://api.bitbucket.org
```

### 16.1. Creating a Build Status

JSON example:

```json
{
  "key": "ci-jenkins-unit",
  "state": "SUCCESSFUL",
  "name": "Jenkins unit tests",
  "description": "Unit tests passed",
  "url": "https://jenkins.example.test/job/payment-api/42/",
  "refname": "feature/payment-timeout"
}
```

The request path contains **workspace slug, repository slug, and Git commit SHA**, not the PR number in place of the SHA.

### 16.2. Meaning of Each Field

| Field | Role | Notes |
| --- | --- | --- |
| `key` | Logical identity of the build check on the commit | Keep stable across reruns |
| `state` | Current state | `INPROGRESS`, `SUCCESSFUL`, `FAILED`, `STOPPED` as supported |
| `name` | Display label | Should be readable and distinguish the suite |
| `description` | Short summary | Must not contain tokens/sensitive logs |
| `url` | Link to build details page | HTTPS, access-controlled |
| `refname` | Ref name, important for PR association | For PRs, use the **source branch name** |

### 16.3. Difference Between POST and PUT

Per the REST API:

- **POST:** creates a build status; if `(commit, key)` already exists, **overwrites** the corresponding status.
- **PUT:** updates the status for the same `(commit, key)` at the endpoint with `/statuses/build/{key}`.
- **GET list:** reads all statuses attached to a commit.
- **GET by key:** reads a specific status.

An initial `INPROGRESS` status and the final `SUCCESSFUL`/`FAILED` result can use the **same `key`** to represent one logical check over time.

### 16.4. Associating Statuses with a PR

The REST documentation explicitly states: for a build status to be associated with a PR, the payload should include **`refname` equal to the PR's source branch**.

Example:

```json
{
  "key": "ci-jenkins-unit",
  "state": "INPROGRESS",
  "url": "https://jenkins.example.test/job/payment-api/42/",
  "refname": "feature/payment-timeout"
}
```

If a status appears on the commit but **not in the PR**, check `refname`, SHA, source repository/fork context, and PR source HEAD rather than only checking for a `201` response.

## 17. What Do the States Mean?

| CI state | Bitbucket Cloud state | When to use |
| --- | --- | --- |
| Job currently checking | `INPROGRESS` | Build started, no final result yet |
| Tests/build passed | `SUCCESSFUL` | The exact check suite executed and passed |
| Build/test error | `FAILED` | A required step failed |
| Job stopped/canceled/not run | `STOPPED` if plugin/API supports that case | Do not treat as passed |

Jenkins Branch Source notes that `ABORTED`/`NOT_BUILT` can be mapped to `FAILED` or `STOPPED` according to configuration.

**Never use `SUCCESSFUL` to report a job that never ran.** Do not flip `FAILED` to green to bypass a merge check without fixing and re-verifying the root cause.

### 17.1. When Tests Are Flaky

A rerun may pass after an earlier failure due to an unstable test. If policy allows treating the latest rerun as the outcome, you must:

- Keep the same SHA and `key` for the same logical check.
- Record the new build URL and retry count in CI.
- Track flaky failures in a separate report.
- Avoid hiding the issue by creating multiple status keys and counting only the green one.

### 17.2. When a Job Crashes Before Sending the Final Status

A commit can remain stuck at `INPROGRESS` if the CI server crashes before the final POST/PUT. Implement a stale-build reconciliation mechanism: verify whether the CI run is still active, check timeouts, and update according to policy using an authorized identity.

Do not automatically send `SUCCESSFUL` simply because no error log was found.

## 18. Safe REST API Example Using Standard Python

The goal is a **reusable** notifier when automatic plugins do not meet requirements. This example uses the Python standard library with no extra dependencies. **This is reference code within the lesson**; do not create files in a real repository.

### 18.1. Input Variables

```text
BB_WORKSPACE=commerce-team
BB_REPO=payment-api
BB_SOURCE_SHA=<full Git commit SHA of PR source>
BB_SOURCE_BRANCH=feature/payment-timeout
BB_BUILD_KEY=ci-jenkins-unit
BB_BUILD_STATE=INPROGRESS or SUCCESSFUL or FAILED
BB_BUILD_URL=https://jenkins.example.test/job/payment-api/42/
BB_API_TOKEN=<Atlassian API token injected from CI secret store>
```

The token must be injected from the Jenkins/Bamboo credential store. Do not commit `.env` files containing real values, do not print tokens, and do not embed tokens in URLs.

### 18.2. Python Notifier

```python
#!/usr/bin/env python3
"""Publish a commit build status to Bitbucket Cloud using an API token."""
import json
import os
import re
import sys
from urllib.error import HTTPError, URLError
from urllib.parse import quote, urlparse
from urllib.request import Request, urlopen

def required(name):
    value = os.environ.get(name, "").strip()
    if not value:
        raise ValueError(f"Missing {name}")
    return value

def main():
    workspace = required("BB_WORKSPACE")
    repo = required("BB_REPO")
    sha = required("BB_SOURCE_SHA")
    key = required("BB_BUILD_KEY")
    state = required("BB_BUILD_STATE")
    build_url = required("BB_BUILD_URL")
    token = required("BB_API_TOKEN")

    if not re.fullmatch(r"[0-9a-fA-F]{40,64}", sha):
        raise ValueError("Use a full Git commit SHA, not a build number")
    if state not in {"INPROGRESS", "SUCCESSFUL", "FAILED", "STOPPED"}:
        raise ValueError("Unsupported build state")
    if urlparse(build_url).scheme != "https":
        raise ValueError("A valid HTTPS build URL is required")

    payload = {
        "key": key,
        "state": state,
        "name": os.environ.get("BB_BUILD_NAME", "External CI"),
        "description": os.environ.get("BB_DESCRIPTION", "External build"),
        "url": build_url,
    }
    branch = os.environ.get("BB_SOURCE_BRANCH", "").strip()
    if branch:
        payload["refname"] = branch

    url = (
        "https://api.bitbucket.org/2.0/repositories/"
        + quote(workspace, safe="")
        + "/"
        + quote(repo, safe="")
        + "/commit/"
        + quote(sha, safe="")
        + "/statuses/build"
    )
    data = json.dumps(payload).encode("utf-8")
    request = Request(
        url,
        data=data,
        method="POST",
        headers={
            "Authorization": "Bearer " + token,
            "Accept": "application/json",
            "Content-Type": "application/json",
        },
    )
    try:
        with urlopen(request, timeout=20) as response:
            print("Commit status API HTTP", response.status)
    except HTTPError as error:
        # Report only HTTP status, never dump credentials/headers.
        print("Commit status API failed with HTTP", error.code, file=sys.stderr)
        raise
    except URLError:
        print("Commit status API network/TLS failure", file=sys.stderr)
        raise

if __name__ == "__main__":
    main()
```

**Security notes:** The Bearer API token is read from the environment/secret store and never placed in the URL; logs output only the HTTP status, not the Authorization header or raw responses that might include unnecessary data.

**Limitations:** This is a simple sandbox notifier without retry/backoff, rate limiting, circuit breaking, optimistic concurrency, or a dead-letter queue. Real systems need observability, timeouts, proper permissions, HTTP 429/5xx handling, and protection against older jobs overwriting newer job results.

### 18.3. Checking Scope and Token Type

Atlassian supports **Bearer authentication for Atlassian API tokens**, or Basic with **Atlassian account email + API token**. API token scopes **differ** from OAuth or repository/project access token scopes.

Notably, the Commit statuses REST page currently lists `read:repository:bitbucket` for API tokens when calling POST/PUT; some plugins require additional scopes for checkout, PR indexing, or webhook management. **Do not assume having an API token scope equals having actual repository permissions.** Verify the token type, the account's repository access, endpoint scopes, and plugin behavior before granting broader privileges.

## 19. Sending Status with cURL to Test the REST API

Run only on a **sandbox repository**, after obtaining an appropriate token and a valid commit SHA.

```bash
# Values must be supplied by the secret store/CI; never hardcode real tokens here.
test -n "$BB_API_TOKEN"
test -n "$BB_SOURCE_SHA"

curl --fail-with-body --silent --show-error \
  --request POST \
  --url "https://api.bitbucket.org/2.0/repositories/commerce-team/payment-api/commit/$BB_SOURCE_SHA/statuses/build" \
  --header "Authorization: Bearer $BB_API_TOKEN" \
  --header "Content-Type: application/json" \
  --header "Accept: application/json" \
  --data '{
    "key": "ci-jenkins-unit",
    "state": "INPROGRESS",
    "name": "Jenkins unit tests",
    "description": "Sandbox notification",
    "url": "https://jenkins.example.test/job/payment-api/42/",
    "refname": "feature/payment-timeout"
  }'
```

**Warning:** `curl --fail-with-body` requires a recent curl version; in older environments use `--fail --silent --show-error`. Do not use `-v`/`--trace` or print commands containing tokens to shared consoles. On Jenkins agents where command lines may be visible to other processes, prefer a client library or safe credential binding instead of passing secret Authorization headers via process arguments.

### 19.1. Reading Created Statuses

```bash
curl --silent --show-error \
  --header "Authorization: Bearer $BB_API_TOKEN" \
  --header "Accept: application/json" \
  "https://api.bitbucket.org/2.0/repositories/commerce-team/payment-api/commit/$BB_SOURCE_SHA/statuses"
```

The output is the list of statuses for that SHA. Verify `key`, `state`, `refname`, `url`, and update timestamp. Do not rely solely on the status color in the PR, as you might be looking at the wrong commit.

### 19.2. Updating via PUT

```text
PUT https://api.bitbucket.org/2.0/repositories/
    commerce-team/payment-api/commit/<sha>/statuses/build/ci-jenkins-unit
```

The body contains `state: SUCCESSFUL` or `FAILED` along with updated metadata. The `key` in the URL is an immutable identifier for the PUT. If the URL contains characters requiring percent-encoding, use proper HTTP client encoding; for example, keep keys alphanumeric with hyphens for simplicity.

## 20. Designing `key` So Reruns Do Not Break Merge Checks

**This is the most critical part of manual status reporting.**

Bitbucket stores **one build status object per `(commit SHA, key)`**. When posting again with the same key on the same SHA, the previous status can be overwritten.

### 20.1. Wrong Approach: Using Build Numbers as Keys

```text
Commit abc123
  key=JENKINS-101   FAILED
  key=JENKINS-102   FAILED
  key=JENKINS-103   SUCCESSFUL
```

Bitbucket sees **three separate statuses** on the same commit. A merge check like "minimum successful builds with no failed builds" can still **block merging** because the two older FAILED statuses remain present.

### 20.2. Right Approach for the Same Check

```text
Commit abc123, key=ci-jenkins-unit
  Build #101 → FAILED
  Build #102 → INPROGRESS (overwrite)
  Build #102 → SUCCESSFUL (overwrite)

Final visible state of this logical check: SUCCESSFUL
```

Use a stable key based on **system + logical check name**, not the build number:

```text
ci-jenkins-unit
ci-jenkins-security
ci-bamboo-integration
```

The build number belongs in `url`, `description`, or CI log history. When two suites test **different things**, use **two distinct keys** so they do not overwrite each other's results.

### 20.3. Not Every Rerun Should Overwrite Everything

If policy requires keeping every run's outcome for audit, retain full run history in Jenkins/Bamboo and maintain one **representative** status for the latest logical check in Bitbucket. You cannot create a new status key per run and expect a merge check to **automatically ignore** historical FAILED statuses.

### 20.4. Preventing Older Jobs from Overwriting Newer Jobs

Overlapping reruns:

```text
Build #202 starts → INPROGRESS
Build #203 starts → INPROGRESS
Build #203 succeeds → SUCCESSFUL
Build #202 fails late → FAILED  (stale overwrite!)
```

Control strategies are required:

- Serialize/cancel outdated runs for the same commit + logical job.
- Maintain run-generation tracking or a coordinator ensuring only the latest run updates the status.
- Check CI state before publishing; do not rely solely on timestamps.
- Mark superseded jobs so they do not publish the representative status.
- Audit build history inside CI.

**A stable key solves status proliferation, but by itself does not solve race conditions between builds.**

## 21. Identifying the Correct PR Source SHA

In Jenkins/Bamboo, a PR job may use:

1. **Source branch HEAD commit** — the code actually pushed by the author.
2. **Synthetic merge commit** — CI tests merging source into destination.
3. **Destination branch commit** — a commit on the target branch, not the PR source.

When sending a status for a PR, Bitbucket requires mapping the exact **source HEAD** and `refname` per the API docs.

### 21.1. Verification Procedure

1. Open the PR and note **source repository, source branch, and HEAD commit SHA**.
2. Open the build job and check the checkout mode: source-only or PR merge strategy.
3. Compare the built commit against the PR SHA.
4. If checking out a synthetic merge, extract the source SHA from SCM/PR metadata provided by the plugin.
5. Post the commit status to the **correct repository containing the matching SHA**, with `refname` set to the source branch.
6. Verify in the PR Builds panel.
7. When the PR receives a new commit, wait for the build/report on the **new SHA**; do not treat an old SHA's status as sufficient.

**Do not blindly use `GIT_COMMIT` or `git rev-parse HEAD`** as the source SHA in a PR merge job. Never use a destination commit as the PR commit.

### 21.2. Fork PRs

A fork PR can have a different source repository from the target repository, and Jenkins needs credentials/permissions to read the source. The status API endpoint, commit ownership, and refname must be verified for the actual PR/fork layout.

Never use production credentials to build untrusted PR code. Isolate build environments and secrets; showing status on forks never takes precedence over security.

## 22. Build Status, PR Builds Panel, and Merge Checks

Bitbucket Cloud displays build statuses on commits and inside PRs:

- **Commits:** column or details of builds per commit.
- **PR Builds panel:** statuses associated with the corresponding PR/commit.
- `url` link: opens the Jenkins/Bamboo build run and logs, subject to CI permissions.

According to Atlassian, the aggregate indicator can reflect:

- All relevant statuses are green.
- None failed, with at least one in progress.
- At least one build failed.

### 22.1. Enforcing Green Builds Before Merge

Repository admins can configure merge checks such as:

- Minimum number of successful builds on the last commit.
- No failed builds on the last commit.
- No remaining INPROGRESS builds depending on check selection.
- Approvals/unresolved tasks and other checks.

**Premium** provides enforcement to actually block merging when unmet; on other plans, some checks act as warnings. Combine with **branch restrictions** so there is no bypass via direct push to `main`.

### 22.2. Builds from External CI Work Too

Bitbucket Cloud merge checks can evaluate statuses coming from:

- Bitbucket Pipelines.
- Jenkins/Bamboo integrations.
- Marketplace Apps/integrations.
- Commit status REST API.

You do not need to run Bitbucket Pipelines solely to have build statuses on PRs, but you must ensure the status source is trustworthy and CI actually runs the relevant tests.

### 22.3. A Green Build Does Not Replace Code Review

Jenkins `SUCCESSFUL` proves the steps in the Jenkinsfile passed at that moment; it does not prove:

- No security vulnerabilities exist outside the test suite.
- Business requirements are correct.
- A reviewer has examined the diff.
- Merge conflicts are absent.
- Production deployment is authorized.

Separate review, approvals, merge checks, and deployment gates are required.

## 23. Security for Webhooks, Tokens, and External CI

### 23.1. Trust-Zone Segmentation Principles

| Component | Trust considerations | Controls |
| --- | --- | --- |
| Bitbucket webhook endpoint | HTTP endpoint receiving external payloads | HTTPS, signatures, event allowlist |
| Jenkins controller | Holds credentials/manages agents | RBAC, plugin patching, never run untrusted code on controller |
| Jenkins agents | Executes repository code | Network/secret isolation, ephemeral agents where appropriate |
| Bamboo server | Manages plans, credentials, webhooks | RBAC, security updates, backups |
| Bamboo agents | Runs builds | Never run untrusted PRs alongside production credentials |
| Bitbucket API token | Clone/PR/status/webhook permissions | Least privilege, expiry, rotation |
| Commit status | Metadata capable of affecting merge checks | Traceable source identity and status key |

### 23.2. Preventing Webhook Spoofing and SSRF

- Verify HMAC signatures where the endpoint supports it.
- Do not trust repository URLs or build URLs inside payloads without validation.
- Do not fetch arbitrary URLs supplied in payloads.
- Do not pass webhook bodies into shell commands.
- Restrict anonymous endpoints and enforce rate limits.
- Log request ID/event/repo/SHA; never log Authorization secrets.
- Implement deduplication and retry handling.

### 23.3. Preventing Token Leakage

- Use Jenkins Credentials, Bamboo shared credentials, or a secret manager.
- Never place API tokens in a Jenkinsfile or Specs in Git.
- Never embed tokens into persisted Git remote URLs.
- Never `echo` tokens or enable shell `set -x` while a token is in scope.
- Never send tokens into PR comments, build artifacts, or stdout/debug logs.
- Rotate on personnel changes or suspected compromise.
- Separate credentials for cloning, creating webhooks, and publishing statuses by permission.

### 23.4. Securing Untrusted PRs

A PR can modify the Jenkinsfile, build scripts, dependency hooks, and tests. If a Jenkins agent runs with cloud credentials or SSH keys holding production access, building unreviewed code can abuse them.

Solution: separate jobs/agents for PRs, restrict secrets to trusted branches/release jobs, require code review on CI configuration changes, and limit network egress. Do not broaden permissions just to make a pipeline "green."

## 24. Avoiding Duplicate Runs, Loops, and Overlapping Integrations

A single repo could simultaneously have enabled:

- Bitbucket Pipelines `default`/PR.
- Jenkins Branch Source webhook.
- Legacy Jenkins Bitbucket plugin webhook.
- Bamboo webhooks.
- SCM polling.
- Scheduled builds.

If all run the same tests:

```text
One push → 2 Jenkins runs + 1 Bamboo run + 1 Pipelines run
```

Consequences: wasted resources, multiple build statuses, complex merge checks, and noise on PRs.

### 24.1. CI Ownership Matrix

| Check | CI Owner | Trigger | Status key |
| --- | --- | --- | --- |
| Unit tests | Jenkins | PR source update | `ci-jenkins-unit` |
| Integration tests | Bamboo | PR/branch event | `ci-bamboo-integration` |
| Static analysis | One approved scanner | PR update | `ci-security` |
| Packaging | Jenkins/Bamboo release plan | Approved main/tag | `ci-package` |

Do not let two systems write to the **same status key** unless explicitly coordinated. Likewise, do not keep two independent notifiers for the **same job**.

### 24.2. Choosing One Primary Webhook Source

For Jenkins Multibranch: use the Branch Source webhook + deliberate polling fallback; do not add the legacy Bitbucket plugin hook for the same job.

For Bamboo: use the native Bitbucket Cloud webhook trigger or polling as needed; do not register duplicate legacy remote triggers.

If additional CI systems exist, define required status check names clearly to avoid key contention.

## 25. End-to-End Observability and Troubleshooting

| Symptom | Possible cause | Where to verify | Remediation |
| --- | --- | --- | --- |
| Push occurs but Jenkins does not run | Wrong webhook URL or trigger not enabled | Bitbucket View requests, Jenkins scan | Fix endpoint to match plugin |
| `/bitbucket-hook/` does not trigger Multibranch | Using legacy endpoint instead of Branch Source | Jenkins plugin/docs | Use `/bitbucket-scmsource-hook/notify` |
| Webhook 401/403 | Signature, reverse proxy, RBAC | Proxy/Jenkins logs | Configure valid secret/endpoint |
| Webhook 404 | Wrong path or plugin missing | Jenkins plugin list | Install/select the right plugin |
| Webhook 5xx | Controller/agent/network error | Jenkins/Bamboo server logs | Fix service error, controlled retry |
| Webhook 2xx but no build | Event does not match branch, SCM indexing/trigger disabled | Jenkins scan/Bamboo plan triggers | Adjust branch/PR discovery |
| Jenkins branch job does not see PRs | PR discovery trait/credential missing | Multibranch configuration | Fix traits and PR read scope |
| Jenkins builds but Bitbucket lacks status | Auto-notification disabled or API auth error | Jenkins plugin notifications | Enable/investigate notifier |
| Bamboo plan build does not appear | Generic Git repo type or missing token | Bamboo repository config | Select Bitbucket Cloud source repo |
| Bamboo webhook does not trigger plan | `Enable webhooks` or plan trigger missing | Bamboo plan trigger, View requests | Enable the proper trigger |
| Bamboo status missing | Wrong FQDN/token or REST callback error | Bamboo bitbucket loggers | Fix credentials/URL |
| API POST 401 | Wrong/expired token | Secret store, auth method | Rotate/verify token |
| API POST 403 | Insufficient repo permissions/scopes | Account role, scopes | Grant exact minimum level |
| API POST 404 | Wrong workspace/repo/commit or no read access | URL, SHA | Verify ref and permissions |
| Build status on commit but missing in PR | Missing/wrong `refname`, wrong source SHA | REST GET, PR source | Set source branch and exact SHA |
| Status green but PR still blocked | Other FAILED/INPROGRESS keys exist | List statuses on PR HEAD SHA | Resolve actual check; stabilize keys |
| Reruns leave historical FAILED statuses | `key` includes build number | Status list | Stable key per logical job |
| Two CI systems overwrite each other | Using the same key | Build metadata | Separate keys |
| Build stuck INPROGRESS | Job crashed/final status unpublished | CI job/logs | Reconcile stale state |
| CI reports FAIL despite passing tests | Notifier/credential error | Post-build logs | Separate CI tests from status writes |
| Job runs twice | Two webhooks or polling plus webhook | Triggers/delivery records | Deduplicate/throttle |
| Build URL fails to open | Private Jenkins/Bamboo URL or wrong FQDN | Browser/proxy | Accessible HTTPS URL with auth |
| Build on stale SHA | PR got a new commit, job hasn't run yet | PR HEAD and build SHA | Rebuild/latest status |
| Fork PR fails to check out | Credentials/PR trust policy | Plugin and Git logs | Isolate and grant appropriate read access |

### 25.1. Layer-by-Layer Verification Flow

1. **Bitbucket event:** did the push/PR update actually occur, and what is the source SHA?
2. **Webhook:** right plugin URL, right events, HTTP response, and signature?
3. **CI ingestion:** did Jenkins branch indexing or the Bamboo trigger receive it?
4. **Job scheduling:** does the job/plan match repo/branch/PR, and is an agent available?
5. **Checkout:** which commit did CI check out (source SHA or merge test SHA)?
6. **Tests:** actual results, exit codes, logs?
7. **Notifier:** plugin auto-send or custom REST script; does it run for every outcome?
8. **API response:** status create/update HTTP code, auth scope, commit URL?
9. **Bitbucket GET:** correct `(SHA, key, state, refname, url)`?
10. **PR:** which latest commit and status keys are merge checks evaluating?

Do not fix a Layer 2 issue by granting an admin token or disabling merge checks at Layer 10.

## 26. End-to-End Scenario: Jenkins and Bamboo Supporting the Same PR

### 26.1. Context

```text
Workspace: commerce-team
Repository: payment-api
PR #42
Source: feature/payment-timeout
Destination: main
Source HEAD: abc123 (abbreviated for illustration)

CI system A: Jenkins unit tests
CI system B: Bamboo integration tests
```

### 26.2. Workflow

1. Developer pushes source commit.
2. Bitbucket sends Push/PR Updated webhooks.
3. Jenkins Branch Source selects the PR job and builds/tests in an isolated environment.
4. Bamboo Plan triggers for the matching repository and runs integration tests.
5. Jenkins sends `ci-jenkins-unit` to the **source HEAD SHA**.
6. Bamboo sends `ci-bamboo-integration` to the same SHA, via native integration or REST per configuration.
7. Bitbucket displays both statuses and links.
8. Reviewer inspects the diff and logs, checking approvals/tasks.
9. Configured merge checks evaluate build statuses on the latest commit.
10. Only after both checks genuinely pass and review approvals are met does an authorized person merge.

### 26.3. Case: Jenkins Green, Bamboo Red

```text
Commit abc123:
  ci-jenkins-unit         SUCCESSFUL
  ci-bamboo-integration   FAILED
```

Do not merge if policy requires no failed builds. Investigate the Bamboo integration failure and fix code/tests/infrastructure accordingly. Do not rename Bamboo's key to create an extra green status.

### 26.4. Case: Bamboo Rerun Passes

```text
Commit abc123:
  ci-bamboo-integration   FAILED → INPROGRESS → SUCCESSFUL
```

Use the same logical key (if using manual API) so Bitbucket reflects the updated state. Audit trails of the failed/passed runs remain in Bamboo run history.

### 26.5. Case: A New Commit Arrives

The developer pushes commit `def456` to the PR. The green build on `abc123` **is no longer evidence for the new HEAD**. The system must build and report statuses for `def456`, preserving the proper `refname`, before merging under policy.

## 27. Hands-On Labs

### Lab A — Draw the Two-Way Diagram

Diagram from:

```text
Bitbucket Cloud → Webhook → Jenkins/Bamboo → Build →
Commit status REST API → Bitbucket PR Builds panel
```

Annotate each arrow with:

- Who sends the request?
- What type of URL?
- What credentials are needed?
- Can it return 2xx while downstream still fails?
- What evidence proves that integration direction works?

### Lab B — Jenkins Multibranch Sandbox

If you administer a Jenkins sandbox:

1. Verify the Bitbucket Branch Source plugin.
2. Create a scoped credential with appropriate access.
3. Create a Multibranch Pipeline pointing to the Bitbucket Cloud sandbox repo.
4. Enable branch/PR discovery and run a scan.
5. Create a Jenkinsfile that only runs `echo`, checkout, and safe file checks.
6. Configure the webhook to `/bitbucket-scmsource-hook/notify`.
7. Trigger with a small commit.
8. Verify the status in Bitbucket and the Jenkins build link.
9. Push another commit and verify the new SHA and build.
10. Do not add a second notifier if the plugin already publishes statuses.

### Lab C — Compare Endpoints

Given two Jenkins plugins:

```text
Bitbucket Branch Source:
  /bitbucket-scmsource-hook/notify

Bitbucket:
  /bitbucket-hook/
```

Explain which plugin fits Multibranch PR discovery, why the trailing slash matters on the legacy endpoint, and how to inspect webhook requests in Bitbucket.

### Lab D — Bamboo Plan Sandbox

1. In Bamboo Data Center, choose source repository type **Bitbucket Cloud**.
2. Use a scoped API token (not legacy app passwords).
3. Enable webhooks (`Enable webhooks`).
4. Choose Register webhook or create it manually in Bitbucket.
5. If creating manually, use `/rest/bitbucket-cloud/latest/webhooks`.
6. Select Push and appropriate PR events.
7. Configure the Bitbucket Cloud repository trigger on the plan.
8. Push a test commit.
9. Check the Bamboo build result and status on the commit/PR.
10. Do not add a curl notifier if native integration already works.

### Lab E — REST Sandbox Without Real CI

For an existing commit in a sandbox repo:

1. Prepare an Atlassian API token with proper scope/permissions stored in a secret store.
2. Create an `INPROGRESS` status with key `ci-training-unit`.
3. Update using the same key to `SUCCESSFUL` or `FAILED` (per simulation scenario).
4. GET the status list and verify.
5. If the commit is the PR's source HEAD, set the proper `refname`.
6. Document that the lab status **is not a real test**; do not configure it as a required check in production.
7. Revoke the lab token upon completion per policy.

### Lab F — Fix Wrong Keys

A job ran three builds on the same commit:

```text
KEY=UNIT-101 FAILED
KEY=UNIT-102 FAILED
KEY=UNIT-103 SUCCESSFUL
```

Redesign using `KEY=ci-jenkins-unit`, placing the build number in the URL and `description`, and explain why PR merge checks could remain blocked if the three old keys are kept.

### Lab G — Handling Synthetic Merge SHA

A Jenkins PR job checks out a synthetic test-merge commit, while the Bitbucket PR HEAD is a different source commit. State why:

- You must not blindly use the workspace HEAD SHA in Jenkins.
- You must extract the source SHA via appropriate SCM/PR metadata.
- You must post the status to the right repository/commit.
- You must supply the source branch in `refname`.
- You must verify the Bitbucket PR Builds panel before considering the integration complete.

### Lab H — Threat Model

An external contributor opens a PR and can edit the Jenkinsfile. The Jenkins agent holds credentials with production access.

List the risks and redesign:

- Use isolated agents for PRs.
- Do not supply secrets/deploy tokens.
- Restrict network access.
- Protect Jenkins configuration changes.
- Do not let PR scripts publish `SUCCESSFUL` status in place of real tests.
- Enforce branch permissions and review before merge.

## 28. Self-Assessment Questions

1. Why is Jenkins/Bamboo integration two-way?
2. What is the role of webhooks versus commit statuses?
3. How does a build run differ from a Bitbucket commit status?
4. When should you use Jenkins Bitbucket Branch Source?
5. When might the legacy Bitbucket plugin still be suitable?
6. What are the two corresponding Jenkins Cloud webhook endpoints?
7. Why should you not mix the two webhook endpoints?
8. How does a Multibranch Pipeline discover PRs?
9. How does an Organization Folder differ in scope from Multibranch?
10. Why must the Jenkins base URL be configured accurately?
11. What does HMAC signature verification protect against?
12. Does an HTTP 2xx webhook response prove CI passed?
13. For a user API token, what username format do Jenkins Branch Source docs require?
14. Why should legacy app passwords not be used in 2026?
15. What is needed for Bamboo to send build statuses automatically?
16. Why is the **Bitbucket Cloud** source repository type important in Bamboo?
17. What is the Bamboo webhook REST endpoint?
18. Which Bamboo trigger events are commonly used?
19. What is `POST /statuses/build` used for?
20. How does `PUT /statuses/build/{key}` differ from POST?
21. What role does `key` play?
22. Why shouldn't build numbers be embedded in `key` when you want one representative status?
23. When should multiple keys be used on the same commit?
24. What do `INPROGRESS`, `SUCCESSFUL`, `FAILED`, and `STOPPED` signify?
25. Which branch must `refname` match when reporting status for a PR?
26. Why does the source SHA differ from a synthetic merge SHA?
27. Why is a green build on an old SHA insufficient for a new commit?
28. When does a plugin already send statuses so no REST script is needed?
29. Why can an old FAILED status block merging even after a newer rerun passes?
30. Does a stable key completely prevent race conditions between concurrent reruns?
31. Can merge checks evaluate statuses from external CI?
32. How does Premium enforcement differ from advisory-only checks?
33. Does a green build replace code review?
34. Why shouldn't you blindly use an admin token to fix a 403 error?
35. How do you investigate an HTTP 404 from the status API?
36. How can you tell if a webhook retried or a job ran twice?
37. Why shouldn't CI be triggered on its own `repo:commit_status_updated` events?
38. With fork PRs, what must be done to keep secrets safe?
39. If Bamboo automatic statuses work, what risk comes from adding an extra curl call?
40. Where should full rerun audit history be stored if Bitbucket status only represents the latest?

**Completion criteria:** Learners can describe and configure at least one Jenkins or Bamboo path receiving events from Bitbucket; verify statuses attach to the right source commit/PR; use stable keys and accurate refnames; avoid duplicate notifications; and separate webhook, SCM, and status/merge check permissions.

## 29. Production Deployment Checklist

### Before Connecting

- [ ] Confirm Bitbucket **Cloud** (do not use Bitbucket Data Center API URLs).
- [ ] Record workspace slug, repo slug, PR source branch, and full SHA.
- [ ] Choose Jenkins Branch Source, legacy plugin, or Bamboo integration matching the use case.
- [ ] Check plugin/Bamboo versions, security advisories, and compatibility.
- [ ] Build a CI ownership table: logical job, status key, trigger, link.
- [ ] Identify who has permission to create webhooks, read source, and publish statuses.

### Webhooks and CI

- [ ] Valid HTTPS endpoint/FQDN and valid certificate.
- [ ] Correct webhook path for the plugin (Branch Source differs from legacy).
- [ ] Signature secret configured and verified where supported.
- [ ] Subscribe only to necessary Push/PR events.
- [ ] Do not select commit-status events that create a build loop.
- [ ] Deduplication, rate limiting, and retry handling in place.
- [ ] Jenkins Multibranch/PR discovery or Bamboo plan trigger operational.
- [ ] Job actually runs tests with failure exit codes preserved.

### Posting Statuses

- [ ] Do not send manual notifications if the plugin already publishes statuses properly.
- [ ] Cloud REST endpoint matches workspace/repo/SHA.
- [ ] `key` is stable per logical job, not per build number.
- [ ] Different suites use distinct keys.
- [ ] `state` reflects actual results; never create fake greens.
- [ ] `refname` equals the source branch when PR association is required.
- [ ] SHA is the PR's source HEAD, not blindly a merge-test SHA.
- [ ] Status `url` is an HTTPS link to the specific run.
- [ ] Token has sufficient but not excessive permissions, stored in a credential store.
- [ ] Re-GET statuses and check the PR Builds panel.

### Merge and Security

- [ ] Merge checks configured on the destination branch.
- [ ] Premium enforcement enabled if hard merge blocking is required.
- [ ] Branch restrictions prevent direct-push bypasses.
- [ ] PR review/approval remains an independent process.
- [ ] Untrusted PRs never run with production secrets.
- [ ] Older jobs cannot overwrite statuses from newer reruns.
- [ ] Logs/audits record run IDs, SHAs, keys, states, and HTTP outcomes.
- [ ] Procedures exist for stale INPROGRESS cleanup, token rotation, and webhook failures.

## 30. Official References

The sources below clearly distinguish **Bitbucket Cloud**, **Jenkins plugins**, and **Bamboo Data Center**:

- [Integrate your build system with Bitbucket Cloud — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/integrate-your-build-system-with-bitbucket-cloud/)
- [Bitbucket Cloud REST API — Commit statuses](https://developer.atlassian.com/cloud/bitbucket/rest/api-group-commit-statuses/)
- [Check build status in a pull request — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/check-build-status-in-a-pull-request/)
- [Suggest or require checks before a merge — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/suggest-or-require-checks-before-a-merge/)
- [Webhooks — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/manage-webhooks/)
- [Event payloads — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/event-payloads/)
- [API token permissions — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/api-token-permissions/)
- [Using API tokens — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/using-api-tokens/)
- [Create an API token — Atlassian Support](https://support.atlassian.com/bitbucket-cloud/docs/create-an-api-token/)
- [Jenkins Bitbucket Branch Source — plugin user guide](https://github.com/jenkinsci/bitbucket-branch-source-plugin/blob/master/docs/USER_GUIDE.adoc)
- [Jenkins Bitbucket plugin — Jenkins Plugins](https://plugins.jenkins.io/bitbucket/)
- [Jenkins Bitbucket Build Status Notifier — Jenkins Plugins](https://plugins.jenkins.io/bitbucket-build-status-notifier/)
- [Bamboo Data Center — Bitbucket Cloud repository integration](https://confluence.atlassian.com/bamboo/bitbucket-289277000.html)
- [Bamboo Data Center — Triggering a build using Bitbucket Cloud webhooks](https://confluence.atlassian.com/bamboo1000/triggering-a-bamboo-build-from-bitbucket-cloud-using-webhooks-1431537900.html)
- [Bamboo Support — Troubleshooting Bitbucket Cloud](https://support.atlassian.com/bamboo/kb/troubleshooting-bitbucket-cloud/)
- [Bamboo Data Center — Repository triggers when changes are committed](https://confluence.atlassian.com/bamboo/repository-triggers-the-build-when-changes-are-committed-289276902.html)
- [Bitbucket Cloud KB — Merge check fails with multiple commit statuses](https://support.atlassian.com/bitbucket-cloud/kb/bitbucket-cloud-pull-request-merge-check-functionality-doesnt-work-for-commit-build-status-updated-through-api/)

**Key takeaways:** Connecting Jenkins/Bamboo to Bitbucket Cloud requires the **right webhook so CI receives events**, the **right checkout/PR source SHA**, and the **right build status so Bitbucket displays results**. For Jenkins, distinguish Branch Source webhooks from the legacy Bitbucket plugin; for Bamboo, prefer native Bitbucket Cloud repository integration before writing custom notifiers. When using REST, fix `key` per logical check so reruns update the same status, set `refname` to the PR source branch, link `url` to the build run, and verify merge checks on the latest commit. Least-privilege tokens/permissions, webhook signatures, and isolating untrusted PR code are non-negotiable requirements.
