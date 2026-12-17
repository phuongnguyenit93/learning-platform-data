# Connecting Jira, Bamboo, or Jenkins in a Self-Managed System

## 1. Objectives and Scope

Bitbucket Data Center manages Git repositories, branches, pull requests, and code reviews inside organization-operated infrastructure. In an end-to-end development workflow, Jira Software tracks issues and progress, while Bamboo or Jenkins executes builds, tests, and deployments. When systems are properly integrated, developers trace work from issue to commit, pull request, build result, and release right where they work.

This lesson walks through connecting Bitbucket Data Center with:

- **Jira Software Data Center:** linking issue keys with branches, commits, pull requests, and build/deployment information.
- **Bamboo Data Center:** checking out source from Bitbucket, triggering builds on repository changes, and reporting build statuses/test results back to Bitbucket.
- **Jenkins:** receiving webhooks, checking out source, running Jenkins Pipelines, and publishing build statuses so Bitbucket displays results on commits and pull requests.

This lesson belongs to the **Data Center** chapter of the **COLLABORATION_BITBUCKET** module. The module focuses on collaborative development via workspaces, Git repositories, permissions, branches, pull requests, and code reviews; learners apply merge checks, webhooks, runners, and security practices to govern code changes and team releases.

After this lesson, you will be able to:

1. Describe integration flows across Bitbucket, Jira Software, and CI systems.
2. Create and verify Application Links across Atlassian Data Center applications.
3. Choose OAuth authentication or OAuth with impersonation based on user directories and access needs.
4. Link Bitbucket with Jira to surface development information on issues.
5. Configure Bamboo to consume Bitbucket repositories and react to push/branch events.
6. Install the Jenkins Bitbucket Server Integration plugin and configure instances, credentials, consumers, and webhooks.
7. Distinguish webhook triggers from build status callbacks.
8. Grant least-privilege permissions to service accounts, tokens, and users.
9. Configure Required Builds merge checks to block merges when CI fails.
10. Troubleshoot URL, TLS, OAuth, permissions, webhook delivery, and build status issues.
11. Complete a lab tracing from a Jira issue to a pull request with Bitbucket build status.

> **Product scope:** This lesson covers self-managed Bitbucket Data Center. Bitbucket Data Center does not include native Bitbucket Pipelines like Bitbucket Cloud; CI is typically supplied by Bamboo, Jenkins, or equivalent servers. UI examples may differ across product and plugin versions. Compatibility milestones here were reviewed on **December 15, 2026**; verify the supported-version matrix for your exact running releases before production rollout.

## 2. Integration Architecture and Data Flows

### 2.1. Role of Each System

| System | Responsibility | Shared data |
| --- | --- | --- |
| Bitbucket Data Center | Git repositories, branches, pull requests, reviews, and merge policies | Commit SHAs, branches, PRs, issue keys, webhook events, build statuses |
| Jira Software | Issues, backlogs, workflows, project permissions, and development panel | Issue keys, branches, commits, PRs, builds, and deployments |
| Bamboo | Build plans, plan branches, tests, artifacts, and deployments | Source checkouts, build results, test summaries, build URLs |
| Jenkins | Freestyle jobs, Pipeline, Multibranch Pipeline, and build automation | Source checkouts, webhook events, build statuses, test summaries, build URLs |
| Application Links | Establish trust and authentication between applications | OAuth authorization, app identity, request/response |
| Webhooks | Notify CI of repository events | Push, branch, and pull request events |
| Build status API/plugin | Report CI results back to commits | `SUCCESSFUL`, `FAILED`, `INPROGRESS`, URL, build key, and test summary |

Application Links and webhooks solve two distinct problems. Application Links establish authenticated trust between applications; webhooks announce specific repository events so CI starts work. Build status is CI's callback on a commit after running. Creating only a webhook without build status lets Jenkins run without Bitbucket showing results. Conversely, posting build statuses never triggers builds on pushes.

### 2.2. Overall Flow

~~~mermaid
flowchart TD
    A["Developer creates Jira issue"] --> B["Create branch and commit with issue key"]
    B --> C["Push source to Bitbucket Data Center"]
    C --> D["Bitbucket links issue and emits event"]
    D --> E["Bamboo or Jenkins receives event"]
    E --> F["Check out commit and run build/tests"]
    F --> G{"Build succeeded?"}
    G -->|Yes| H["Send SUCCESSFUL build status"]
    G -->|No| I["Send FAILED build status"]
    H --> J["Bitbucket updates commit and PR"]
    I --> J
    J --> K["Merge checks evaluate PR"]
    K --> L{"Approvals and required builds met?"}
    L -->|No| M["Block PR from merging"]
    L -->|Yes| N["Reviewer/maintainer merges PR"]
    N --> O["Jira shows development progress"]
~~~

### 2.3. Directional Flows

- **Bitbucket → Jira:** issue keys in branches, commits, or pull requests let Jira link development info onto issues.
- **Bitbucket → Bamboo/Jenkins:** push or pull request events trigger builds.
- **Bamboo/Jenkins → Bitbucket:** CI posts build state, test summaries, and result links.
- **Bitbucket → developers:** commits and pull requests display build statuses so reviewers know whether commits passed tests.
- **Bitbucket merge checks:** verify approvals, tasks, build statuses, and other conditions before allowing merge.

## 3. Verifying Versions and Compatibility Before Connecting

Never start by blindly installing plugins or creating links. First compile a version table covering every application and plugin.

### 3.1. Key Compatibility Milestones

| Component | Docs baseline reviewed Dec 15, 2026 | Significance |
| --- | --- | --- |
| Bitbucket Data Center | 11.0 released Dec 8, 2026 | Feature and REST API examples use 11.0 docs where available. |
| Application Links on Bitbucket 11.0 | AppLinks 12.0.6 listed in version matrix | Check bundled AppLinks versions on both sides. |
| OAuth 2.0 for Bitbucket | Bitbucket 10.1+ | OAuth 2.0 usable for Application Links when peer also supports it. |
| OAuth 2.0 for Jira Software | Jira Software 11.2+ | Older Jira versions may need OAuth methods compatible with that version. |
| OAuth 2.0 for Bamboo | Bamboo 12.0+ | Check AppLinks and matching Bamboo release. |
| Bamboo Data Center | Latest Bamboo docs show 13.0 | Follow integration guide for actual version; never rely solely on `latest` labels. |
| Required Builds with Bamboo | Bamboo 7.1+ | Supported build integration needed to post required build statuses. |
| Required Builds with Jenkins | Bitbucket Server Integration plugin 2.0.0+ | Use plugin supporting Integrated CI/CD; not all generic webhook plugins are equivalent. |
| Jenkins Bitbucket Server Integration plugin | Jenkins 2.492.3+, Bitbucket Server 8.19+, Java 17+ per current plugin page | Verify plugin compatibility with exact Jenkins and Bitbucket versions. |

Bitbucket Data Center 11.0 bundles AppLinks 12.0.6 per the version matrix. Atlassian products can ship different AppLinks versions, so always check the incompatibility list. If one side uses a very old AppLinks version, linking may fail or require upgrades.

### 3.2. Two Version Caveats

1. OAuth 2.0 works only when **both sides** meet supported versions. Bitbucket 11.0 does not make Jira 10.x suddenly support OAuth 2.0.
2. The Jenkins plugin has its own Application Link consumer flow. Do not mechanically apply OAuth 2.0 instructions meant for two Atlassian apps onto the Jenkins plugin; current plugin docs state External Product OAuth 2.0 links are unsupported by this plugin.

Before production, document product versions, AppLinks versions, plugin versions, Java runtimes, and compatibility evidence. Never stop at confirming a plugin installs; verify webhooks, checkouts, build statuses, and PR merge checks end-to-end.

## 4. Infrastructure Prerequisites and Admin Rights

### 4.1. Preparing URLs and Networking

Each application requires a stable Base URL, e.g.:

~~~text
Bitbucket: https://bitbucket.example.com
Jira:      https://jira.example.com
Bamboo:    https://bamboo.example.com
Jenkins:   https://jenkins.example.com
~~~

These hostnames are illustrative. Use public Base URLs actually seen by the applications, including any context paths.

Check:

- DNS resolves cleanly from application nodes.
- Reverse proxies forward scheme, host, and context path accurately.
- TLS certificates are valid, match hostnames, and include full chains.
- Bitbucket can reach Jira, Bamboo, or Jenkins endpoints as required.
- CI can check out repositories from Bitbucket over SSH or HTTPS.
- Webhook receivers accept incoming requests from Bitbucket.
- Firewalls permit only required flows; never open broad inbound access just to test.
- Applications never redirect to internal hostnames or `localhost`.

If applications share one host, use distinct context paths to avoid session and OAuth callback collisions. Never put Jira and Bamboo at root context on the exact same host/port.

### 4.2. Required Permissions

| Role | Required permissions |
| --- | --- |
| Bitbucket administrator | Manage Application Links and system configuration |
| Jira System Administrator | Create reciprocal links and configure Jira integration |
| Bamboo administrator | Create links, configure linked repositories, and build plans |
| Jenkins administrator | Install plugins, configure credentials, instances, and consumers |
| Project administrator | Manage project permissions and linked repositories per policy |
| Repository administrator | Manage webhooks, repository settings, and Required Builds |
| Developer/reviewer | Read repositories, view PRs, and conduct reviews per role |
| CI service identity | Read source, post build statuses, and access needed APIs |

Two-way Application Links normally require administrator privileges on both instances. With admin rights on one side only, a one-way link may work for limited flows, yet features needing callbacks or link-backs remain incomplete.

## 5. Application Links and Authentication Models

### 5.1. What Is an Application Link?

Application Links is an integration framework bundled inside Atlassian applications. A link stores the trust relationship between a local application and a remote application, authenticating requests and letting apps exchange data using user or integration permissions.

An Application Link does not automatically let everyone view every repository, Jira issue, or Bamboo plan. Users still need permissions on the target application.

### 5.2. Creating a Two-Way Application Link

Can start from Bitbucket or Jira. Example from Bitbucket:

1. Log in to Bitbucket as a system administrator.
2. Open **Administration → Application Links**.
3. Enter Jira Software's Base URL.
4. Select **Create new link**.
5. Verify detected application details.
6. Choose to create the reciprocal link from Jira back to Bitbucket if offered by the wizard.
7. Log in to Jira as a System Administrator to complete the reciprocal link.
8. Select the appropriate authentication mode.
9. Save and run test connection/diagnostics if available.
10. Open Application Links on both sides to confirm two-way linking.

For Bamboo, repeat similarly from Bitbucket to Bamboo. For Jenkins, follow the plugin's dedicated consumer registration flow in Section 8.

### 5.3. OAuth Authentication vs. OAuth with Impersonation

Application Links has two primary OAuth modes:

| Mode | How it works | When to use |
| --- | --- | --- |
| OAuth authentication | Users are redirected to the remote app to authorize; requests run under the remote authenticated account's rights | Two apps have distinct user directories or mismatched usernames |
| OAuth with impersonation | Local app sends requests on behalf of the signed-in user; remote app enforces that user's rights | Two Atlassian apps share the identical userbase, typically via LDAP/Crowd/identity directory |

OAuth with impersonation requires both sides to be Atlassian applications sharing the exact same userbase. Never pick this mode merely because a few usernames happen to match.

For Jira Software's Development panel, Application Links docs require OAuth authentication to show full development details. Using impersonation or mismatched auth may limit users to summary views lacking details.

### 5.4. OAuth 2.0 and Legacy Methods

Atlassian recommends OAuth 2.0 for Application Links between supporting product versions. Per current docs:

- Jira Software 11.2+ supports OAuth 2.0 for Application Links.
- Bitbucket Data Center 10.1+ supports OAuth 2.0.
- Bamboo Data Center 12.0+ supports OAuth 2.0.

Trusted Applications and Basic Access are no longer supported in Application Links 5.2+. For older systems, consult the version matrix and auth upgrade guides. Never revert to Basic authentication just as a quick workaround.

### 5.5. Checking Application Link Status

Application Links displays statuses such as:

| Status | Meaning | Action |
| --- | --- | --- |
| CONNECTED | Link active with supported connection type | Proceed to verify permissions in each app |
| CONFIGURED | OAuth 2.0 link configured, status not auto-verified | Use More → Test connection |
| Authenticate to see status | Remote authorization needed before displaying status | Complete authorization |
| UPGRADE CONFIG | Link may use legacy/deprecated auth type | Migrate to supported method per version matrix |

`CONFIGURED` status does not prove all workflows work. Test real actions such as opening a Jira issue from Bitbucket, checking out a repo in Bamboo, or triggering a Jenkins webhook.

## 6. Connecting Bitbucket Data Center to Jira Software Data Center

### 6.1. Creating the Link from Bitbucket

1. Open **Bitbucket Administration → Application Links**.
2. Enter Jira Software Data Center URL.
3. Select Create link.
4. Complete the wizard and enable link-back from Jira to Bitbucket.
5. Choose OAuth authentication or OAuth with impersonation matching the userbase.
6. Confirm the Application Link appears in both applications.

Bitbucket docs state full integration requires automatic link-back from Jira to Bitbucket. A one-way link may serve basic requests, yet should not be treated as complete development integration.

### 6.2. Linking Issue Keys to Development Work

Bitbucket detects Jira issue keys across development work. Example:

~~~text
Jira issue: PAY-123
Branch:     feature/PAY-123-add-validation
Commit:     PAY-123 Add validation for payment request
Pull request title: [PAY-123] Add payment validation
~~~

Once recognized, Jira can display:

- Branches referencing the issue.
- Commits containing the issue key.
- Linked pull requests.
- Review and PR states.
- Build/deployment info if CI is integrated.

Bitbucket begins scanning commit messages for issue keys after the first push following Application Link creation. Syncing may take a moment; do not declare the integration broken immediately after link creation.

### 6.3. Permissions in Jira and Bitbucket

For users to see Jira's Development panel:

- Users need **View Development Tools** permission in Jira.
- Users need Browse Projects or view permission on the issue.
- Bitbucket must allow the user to read the referenced repository, branch, or pull request.
- Jira permissions still govern workflow transitions; users lacking transition rights will not see transition actions from Bitbucket.

Required system plugins for Jira development integration must remain enabled. In Bitbucket, navigation and development summary plugins are bundled and usually enabled by default; if disabled, inspect Manage apps/System plugins.

### 6.4. Jira Software Cloud Is a Separate Flow

If Jira is Jira Software Cloud while Bitbucket remains self-managed:

- An Application Link can display issue context and selected interactive features.
- Dedicated OAuth credentials can push development info from Bitbucket Data Center up to Jira Cloud.
- If Bitbucket sits behind a firewall, Atlassian recommends Application Tunnels where appropriate.
- Without a tunnel, the server needs a valid SSL certificate and reachability from Atlassian Cloud per firewall/IP range docs.

Never configure Jira Cloud as if it were an internal Jira Data Center server. Create OAuth credentials and scopes per current Jira Cloud documentation.

## 7. Connecting Bitbucket Data Center to Bamboo

### 7.1. Creating an Application Link

1. Log in to Bitbucket as an administrator.
2. Open **Bitbucket → Application Links**.
3. Enter Bamboo's Base URL.
4. Select Create new link.
5. Complete the reciprocal link if full integration is needed.
6. Choose authentication matching the userbase.
7. Confirm Bamboo appears under linked applications.

### 7.2. Creating a Linked Repository in Bamboo

Atlassian recommends defining linked source repositories globally so plans reuse centrally managed connections.

In Bamboo:

1. Open **Administration → Linked repositories** or the version's source repository management area.
2. Select Add repository.
3. Choose **Bitbucket Data Center** (or legacy **Stash** label depending on version) as repository host.
4. Pick the linked Bitbucket instance.
5. Select project, repository, and branch.
6. Check authentication/checkout access.
7. Test repository connection and save.

If only one plan needs a repo, it can be configured at plan/job level; however, global linked repositories ease credential governance and reuse.

### 7.3. SSH and HTTPS Checkout

Bamboo needs to check out source from Bitbucket:

- Native Bitbucket Data Center integration may require SSH access enabled on Bitbucket.
- If SSH is disabled or blocked by network policy, configure supported HTTP repository types and credentials.
- Confirm Bamboo agents can connect to Bitbucket's hostname/port.
- If using SSH, deploy trusted host keys and dedicated private keys on agents per security policy.
- Never hardcode private keys inside plan scripts or repositories.

### 7.4. Push Triggers and Plan Branches

Once the linked repository is set up cleanly, Bamboo can:

- Automatically trigger builds when developers push changes.
- Automatically create/update plan branches when branches are created or updated.
- Sync changes when branches are deleted.
- Display commits inside build details.
- Send build results and test feedback back to Bitbucket.

Bamboo 6.0+ supports creating plan branches from pull requests per integration docs. Bamboo docs note limitations for forked repositories; check exact version behavior if workflows rely on PRs from forks.

When using native Bitbucket Data Center integration, avoid adding periodic polling per branch or manual webhooks if the integration already registers events automatically. Inspect plan repository triggers and event flows before adding manual webhooks to avoid duplicate builds.

### 7.5. Build Status and Test Results

Bamboo sends build results, test summaries, and links to build logs/artifacts back to Bitbucket. Results show up in commit, branch, and pull request views.

Certain actions triggered from Bitbucket to Bamboo require user authorization. Each user authorizes via the UI flow. Actual execution depends on Bamboo configuration and user permissions; Application Links do not let every developer run every build.

## 8. Connecting Bitbucket Data Center to Jenkins

### 8.1. Choosing the Right Plugin

For Integrated CI/CD with Bitbucket Data Center, evaluate the **Atlassian Bitbucket Server Integration** plugin on Jenkins. Despite keeping "Server" in its name, current plugin docs cover Bitbucket Server/Data Center integration.

The plugin supports:

- Jenkins Freestyle jobs.
- Jenkins Pipeline.
- Multibranch Pipeline.
- Secure credential management for source cloning/fetching.
- Automatic repository webhook creation.
- Posting build statuses back to Bitbucket.
- Displaying test summaries, duration, and links to build logs.

The current plugin page lists minimums of Jenkins 2.492.3+, Bitbucket Server 8.19+, and Java 17+. Verify current release/plugin compatibility before installing or upgrading.

Do not confuse this with the generic **Bitbucket** webhook plugin. Generic webhook plugins can trigger jobs on pushes, yet lack full Application Links, build actions, and Required Builds integration.

### 8.2. Installing the Plugin

In Jenkins:

1. Open **Manage Jenkins → Plugins**.
2. Search **BitBucket Server Integration**.
3. Verify publisher, version, and compatibility.
4. Install within a change window.
5. Check installation status and restart if prompted by plugin version.

Never install unverified or abandoned plugins onto production Jenkins.

### 8.3. Registering the Bitbucket Instance in Jenkins

1. Open **Manage Jenkins → Configure System**.
2. Locate the Bitbucket Server Integration section.
3. Click Add a Bitbucket Server instance.
4. Enter instance name and Bitbucket Base URL.
5. Select an HTTP access token created specifically for the integration.
6. Store the token in Jenkins Credentials Store.
7. Click Test connection.
8. Save settings.

The plugin requires at least a Bitbucket HTTP access token with project admin permissions to auto-create build triggers when Jenkins jobs are configured. Because that permission is broad, isolate the token to a dedicated service account/identity, monitor usage, and rotate/revoke upon integration changes. Never reuse a human admin's personal token long-term.

### 8.4. Creating the Application Link Consumer per Jenkins Plugin Guide

The plugin uses a dedicated consumer registration flow:

**In Jenkins**

1. Open **Manage Jenkins → Manage Bitbucket Server consumers**.
2. Select Register new consumer.
3. Enter Consumer name.
4. Generate a unique Consumer key.
5. Generate a strong Shared secret.
6. Enter Callback URL as Jenkins's Base URL or callback URL per plugin config.
7. Save and keep the Application Link details page open for the next steps.

**In Bitbucket**

1. Open **Administration → Application Links**.
2. Enter the application URL shown in Jenkins consumer details.
3. Click Create new link.
4. On Bitbucket Data Center 7.21+, the plugin guide requires choosing **Atlassian Product**.
5. On the next screen, set Application Type to Generic Application.
6. Populate Consumer Key, Shared Secret, Request Token URL, Access Token URL, and Authorize URL from Jenkins's Application Link details page.
7. Leave Create incoming link unchecked if instructed by the plugin guide.
8. Save and verify the linked application.

**Important note:** the plugin guide states that External Product OAuth 2.0 links are not supported by this plugin. Follow the exact consumer flow for your plugin version rather than substituting a generic OAuth 2.0 Application Link.

### 8.5. Creating a Jenkins Job

For a Freestyle job:

1. Select New Item.
2. Under Source Code Management, select Bitbucket Server.
3. Select the configured instance.
4. Pick project/repository/branch.
5. Under Build Triggers, enable the Bitbucket webhook trigger.
6. Select triggers for all pushes or pull request opened/source branch updated.
7. Add build steps.
8. Save and verify the webhook appeared in the repository.

For Pipeline or Multibranch Pipeline:

- Commit a `Jenkinsfile` in the repository/branch.
- Create a Pipeline or Multibranch Pipeline job.
- Choose Bitbucket Server SCM integration.
- Enable triggers/discovery per plugin version.
- Confirm Jenkins discovers intended branches and PRs.

### 8.6. Illustrative Jenkinsfile

The snippet below shows a simple Maven pipeline assuming agents hold compatible JDK and Maven:

~~~groovy
pipeline {
    agent any

    stages {
        stage('Checkout') {
            steps {
                checkout scm
            }
        }

        stage('Build and test') {
            steps {
                sh 'mvn -B -ntp clean verify'
            }
        }

        stage('Package evidence') {
            steps {
                archiveArtifacts artifacts: 'target/*.jar',
                                 fingerprint: true
            }
        }
    }
}
~~~

The Bitbucket Server Integration plugin automatically posts build status to the matching commit. When using other plugins or custom APIs to post status, ensure status ties to the exact commit SHA and build key.

## 9. Webhooks: Triggering Builds at the Right Moment

### 9.1. When Are Webhooks Needed?

Webhooks deliver Bitbucket events to CI to start builds. Common events:

- Branch push.
- Branch created or deleted.
- Pull request opened.
- PR source branch updated.
- Pull request merged or declined if downstream workflows trigger.

Native Bamboo integration and the Jenkins plugin can manage webhooks automatically. Before adding manual webhooks, check whether the integration already created one.

### 9.2. Inspecting Webhooks in Bitbucket

Repository administrators can open **Repository settings → Webhooks** to:

1. View existing webhooks.
2. Confirm endpoints match the target Base URL.
3. Confirm webhooks are active.
4. Confirm required event types are selected.
5. Check SSL verification.
6. Inspect delivery history/responses if supported by version and UI.
7. Send a test event if test functionality is available.

Webhook endpoints require HTTPS and valid certificates. Never leave unauthenticated public endpoints open if the CI server supports endpoint protection.

### 9.3. Managing Webhooks via REST API

Bitbucket Data Center REST API provides repository webhook endpoints:

~~~text
GET  /rest/api/latest/projects/{projectKey}/repos/{repositorySlug}/webhooks
POST /rest/api/latest/projects/{projectKey}/repos/{repositorySlug}/webhooks
~~~

Creating webhooks requires `REPO_ADMIN` permission on the repository. If managing webhooks via API, verify payloads, event names, and authentication against your version's REST API reference. Never copy Bitbucket Cloud webhook payloads onto Data Center without validating schemas.

## 10. Build Status and REST API

### 10.1. Build Status Ties to Commits

Build status reflects CI outcomes on a specific commit. Bitbucket displays states:

- `INPROGRESS`.
- `SUCCESSFUL`.
- `FAILED`.
- `CANCELLED` or `UNKNOWN` depending on version/API.

Each build status should supply a stable build key, URL to CI results, commit SHA, and plan/job metadata. Optional fields include `duration`, `testResults`, `ref`, and `description`.

### 10.2. Endpoint for Posting Build Status

In Bitbucket Data Center 11.0, the REST resource storing build statuses is:

~~~text
POST /rest/api/latest/projects/{projectKey}/repos/{repositorySlug}/commits/{commitId}/builds
~~~

JSON example:

~~~json
{
  "key": "PAY-VERIFY",
  "state": "SUCCESSFUL",
  "url": "https://jenkins.example.com/job/PAY/job/COREBUILDS/42/",
  "name": "Payment verification",
  "parent": "PAY/COREBUILDS",
  "ref": "refs/heads/feature/PAY-123",
  "buildNumber": "42",
  "description": "Unit and integration tests passed",
  "testResults": {
    "successful": 128,
    "failed": 0,
    "skipped": 2
  }
}
~~~

Required fields include `key`, `state`, and `url`. The `parent` field identifies the parent plan/job and is essential for Required Builds merge checks.

### 10.3. REST API Call Examples

Example with personal HTTP access token:

~~~bash
curl --request POST \
  --user "$BB_USER:$BB_PERSONAL_HTTP_TOKEN" \
  --url "$BB_BASE_URL/rest/api/latest/projects/PAY/repos/payments-api/commits/$COMMIT_SHA/builds" \
  --header "Content-Type: application/json" \
  --data @build-status.json
~~~

When using a project-level or repository-level HTTP access token, use Bearer authentication per Bitbucket Data Center token docs:

~~~bash
curl --request POST \
  --url "$BB_BASE_URL/rest/api/latest/projects/PAY/repos/payments-api/commits/$COMMIT_SHA/builds" \
  --header "Authorization: Bearer $BB_PROJECT_TOKEN" \
  --header "Content-Type: application/json" \
  --data @build-status.json
~~~

Never place tokens directly in URLs, commits, or build logs. Store tokens in Jenkins Credentials Store or a secret manager.

### 10.4. Build Status API Permissions and Limits

Per Bitbucket Data Center 11.0 REST API docs:

- Authenticated users need `REPO_READ` permission on the repository to store build statuses.
- The build status endpoint supports anonymous 2-legged OAuth per API docs.
- Forge apps and OAuth2 apps cannot invoke this resource.
- The `parent` field is needed for Required Builds merge checks to evaluate.
- Deleting build statuses requires `REPO_ADMIN`.

Do not assume AppLinks OAuth 2.0 credentials work on every REST resource. If a custom integration hits 401/403, inspect token type, API version, and endpoint auth constraints.

## 11. Required Builds and Pull Request Merge Checks

### 11.1. Common Merge Checks

Bitbucket Data Center can block PR merges until conditions pass:

- All reviewers approve.
- Minimum approvals.
- Minimum successful builds.
- No changes requested.
- No incomplete tasks.
- Required builds for named CI jobs.
- Code Insights report requirements.

Merge checks can be configured at project level and inherited by repositories. Repository admins can override if project policy allows.

### 11.2. Configuring Required Builds

Required Builds is included with Bitbucket Data Center licenses. To configure:

1. Open the repository.
2. Go to **Repository settings → Required builds**.
3. Click Add required builds.
4. Enter the CI plan/job build key.
5. Choose protected target branches.
6. Specify exempted source branches only if policy permits.
7. Save and test with a PR.

Version requirements:

- Bamboo 7.1+; or
- Bitbucket Server Integration plugin 2.0.0+ for Jenkins.

### 11.3. Bamboo and Jenkins Build Keys

Build key examples:

| CI system | Structure | Example |
| --- | --- | --- |
| Bamboo | Project key + plan key | `PROJ-COREBUILDS` |
| Jenkins | Folder/job path | `PROJ/COREBUILDS` |

Build status must be reported on the exact commit. For Required Builds, payloads need the matching `parent` key. If status supplies `key` without `parent`, status may render on the commit yet fail recognition by Required Builds.

### 11.4. Testing the Merge Check

Run two scenarios:

1. Build FAILED: PR cannot merge into protected target branch.
2. Build SUCCESSFUL on latest commit: PR clears the build condition, though still subject to approvals, tasks, and remaining checks.

Do not test only on an old PR holding stale build statuses. Required Builds checks passing statuses on the source branch's latest commit.

## 12. Access Permissions Across Each Integration

### 12.1. Jira Software

| Subject | Required permission or condition |
| --- | --- |
| Application Link setup | Jira System Administrator and Bitbucket System Administrator for reciprocal link |
| Jira issue viewer | Browse Projects and View Development Tools |
| Jira workflow transition | Issue transition permissions per Jira workflow |
| Bitbucket development data | User holds read permission on referenced repository/PR |

### 12.2. Bamboo

| Subject | Required permission or condition |
| --- | --- |
| Application Link | Administrators on both apps to establish reciprocal link |
| Linked repository | Bamboo needs read access to repository and branches |
| Build plan | User needs view/run permissions per Bamboo plan permissions |
| Build result notification | Integration configured to report statuses to Bitbucket |
| Bamboo actions from Bitbucket | User must authorize and hold permissions in Bamboo |

### 12.3. Jenkins

| Subject | Required permission or condition |
| --- | --- |
| Plugin configuration | Jenkins administrator |
| Bitbucket instance token | HTTP access token with project admin permissions per plugin setup to auto-create triggers |
| Repository checkout | Credential with repository read access |
| Webhook creation | Token/identity with sufficient rights to manage webhooks |
| Build execution | Jenkins job permissions and agent permissions |
| Build status | Plugin/API identity permitted to post status per chosen endpoint |

Never grant one instance-wide Admin token across all Jenkins jobs. Separate tokens per integration, narrow scope, set expirations, and rotate periodically.

## 13. Integration Security

### 13.1. Authentication and Secret Storage

- Use OAuth 2.0 for Atlassian Application Links when both product versions support it.
- Use OAuth with impersonation only when both apps share the same userbase.
- Avoid Basic Access and Trusted Applications on unsupported AppLinks versions.
- For the Jenkins plugin, follow the plugin's supported consumer flow and link type; do not switch to External Product OAuth2 when unsupported.
- Use HTTP access tokens with expirations and least privilege for REST/checkout.
- Store tokens and shared secrets in Jenkins Credentials Store or secret managers.
- Rotate consumer secrets/tokens upon suspected exposure or owner changes.
- Never commit credentials inside `Jenkinsfile`, Bamboo Specs, scripts, or repositories.

### 13.2. Networking and TLS

- Enforce HTTPS with valid certificates.
- Verify hostnames and certificate chains in both directions.
- Restrict firewall rules strictly to required sources/destinations.
- Never expose Jenkins/Bamboo admin consoles to the Internet needlessly.
- Behind reverse proxies, keep Base URLs, forwarded headers, and callback URLs consistent.
- Verify DNS resolution from application nodes and CI agents.
- Enforce allowlists and network segmentation per organizational architecture.

### 13.3. Webhook Security

- Use HTTPS endpoints.
- Limit webhook create/edit permissions to repository admins.
- Enable only event types CI requires.
- Monitor delivery logs and request origins.
- Never log tokens, shared secrets, or sensitive payloads.
- Handle duplicate webhooks idempotently so one event does not spawn redundant builds.
- Update endpoints and certificates whenever hostnames or reverse proxies change.

### 13.4. Build Status Integrity

Build status directly gates merge decisions. Therefore:

- Allow only authorized CI identities to post build statuses.
- Bind build statuses to exact commit SHAs.
- Keep build keys stable and distinct per job.
- Map Required Builds to exact `parent` keys.
- Prevent untrusted users from forging `SUCCESSFUL` statuses on protected commits.
- Audit changes to Required Builds and merge policies.

## 14. Troubleshooting Application Links

| Symptom | Possible cause | Check |
| --- | --- | --- |
| Cannot create link | Wrong Base URL, DNS, or TLS error | Reach Base URL from app node; verify certificate and redirects |
| Link works one way only | Missing reciprocal link or missing remote admin rights | Check Application Links on both applications |
| OAuth authorization fails | Mismatched userbase, callback URL, or OAuth version | Compare OAuth mode, consumer/client settings, and callback URL |
| 401 Unauthorized | Expired token, wrong consumer secret, or unauthenticated user | Rotate/refresh credential and retest |
| 403 Forbidden | User lacks permissions on target app | Inspect permissions of the requesting user |
| 404 Not Found | Wrong context path/Base URL or bad proxy rewrite | Compare public Base URL and internal URL |
| SSL handshake error | Untrusted certificate or hostname mismatch | Check CA chain and JVM truststore |
| Link CONFIGURED but not CONNECTED | OAuth 2.0 connection unverified | Click Test connection and inspect diagnostics |
| Development panel missing data | Link lacks OAuth, malformed issue key, or missing user permission | Check issue key, View Development Tools, and Browse Projects |

Use Application Links diagnostics to inspect link states. When needed, compare logs from both applications by timestamp and request correlation ID.

## 15. Troubleshooting Jira Integration

### 15.1. Issues Do Not Appear in Bitbucket

Check:

1. Does the issue key exist in Jira?
2. Does the commit message/branch/PR contain the properly formatted issue key?
3. Is the Application Link working two-way?
4. Does the user hold Browse Project permission in Jira?
5. Is Bitbucket's Dev Summary system plugin enabled?
6. Does Jira's development panel require View Development Tools permission?

By default, Bitbucket recognizes issue keys formatted like `PAY-123`. If your organization uses custom issue key formats, verify custom issue key settings and docs for your version.

### 15.2. Development Panel Missing in Jira

- Check View Development Tools permission.
- Check Jira Browse Projects.
- Check Application Link OAuth authentication.
- Confirm branch/commit/PR actually references the issue key.
- Verify development info sync after the first push.
- Check system plugins supporting development summaries.

### 15.3. Duplicate Development Information

If Jira Cloud receives development data through both an Application Link and an OAuth connection, duplicate entries can appear. Review Smart Commits/development tool data settings and follow Atlassian guidance to pick one reporting path.

## 16. Troubleshooting Bamboo Integration

| Symptom | Possible cause | Resolution |
| --- | --- | --- |
| Bamboo does not see repository | Incomplete Application Link or missing user permission | Check linked applications and repository permissions |
| Build does not run on push | Plan not using linked Bitbucket repository or event integration broken | Check plan source repository and integration logs |
| SSH checkout fails | SSH access disabled, wrong host key, or wrong key | Check SSH service, port, keys, and agent |
| HTTP checkout fails | Wrong credential or token | Check HTTP repository type and token scope |
| Build runs yet Bitbucket shows no status | Notification/integration error or mismatched build plan mapping | Check Bamboo notifications, Bitbucket link, and commit mapping |
| Missing test summary | Test parser or report path unconfigured | Check test result parser and report file paths |
| PR plan branch not created | Bamboo version or plan branch detection mismatch | Check Bamboo version and branch/PR plan configuration |
| User cannot trigger build from Bitbucket | Actions unauthorized or missing Bamboo permission | Complete authorization and inspect plan permissions |

With native integration, avoid hastily adding extra polling or manual webhooks. First confirm the plan points to the linked repository and Bamboo receives repository events.

## 17. Troubleshooting Jenkins Integration

| Symptom | Possible cause | Resolution |
| --- | --- | --- |
| Jenkins cannot test Bitbucket instance | Wrong URL, token, or TLS | Check Base URL, HTTP access token, and certificate |
| Fails to auto-create webhook | Token lacks project admin permission or plugin version incompatible | Check plugin compatibility and token scope |
| Webhook created yet job does not run | Job mismatches repo/branch or trigger unchecked | Check SCM URL, trigger option, and webhook deliveries |
| Push runs yet PR does not | PR trigger/discovery disabled or incompatible job type | Enable PR opened/source branch updated trigger |
| Multibranch misses branches | Missing Jenkinsfile or branch discovery config | Check Jenkinsfile and Multibranch settings |
| Build runs yet Bitbucket lacks status | Incomplete AppLink consumer flow or status publisher error | Check Jenkins consumer, Bitbucket AppLink, and plugin logs |
| Required Builds ignores build | Outdated plugin, wrong build key, or missing `parent` field | Check plugin >=2.0.0 and build status payload |
| OAuth callback error | Jenkins Base URL/callback URL mismatches reverse proxy | Align Jenkins URL, forwarded headers, and consumer callback |
| Build status attached to wrong commit | Pipeline sent branch HEAD instead of actual checked-out SHA | Post status for the exact commit SHA checked out in build |

Inspect Jenkins system logs and plugin logs to isolate webhook trigger, SCM checkout, and status publishing failures. These are three distinct phases; one can succeed while another fails.

## 18. Lab Exercise: Linking Issues, PRs, and CI Builds

### 18.1. Lab Environment

Use a test environment hosting:

~~~text
Bitbucket Data Center: https://bitbucket.lab.example
Jira Software DC:      https://jira.lab.example
Bamboo DC:             https://bamboo.lab.example
Jenkins:               https://jenkins.lab.example

Project key: PAY
Repository: payments-api
Jira issue: PAY-123
Branch: feature/PAY-123-add-validation
Pull request: [PAY-123] Add payment validation
~~~

URLs and names above are examples. Never use production credentials or sensitive repositories in labs.

Pick either Bamboo or Jenkins as primary CI. To compare both, use two separate lab branches to avoid duplicate build triggers on the same repository.

### 18.2. Part A — Create Jira Issue and Repository

1. Create project `PAY` in Jira.
2. Create issue `PAY-123`.
3. Create repository `payments-api` in Bitbucket project `PAY`.
4. Clone the repository locally.
5. Create branch `feature/PAY-123-add-validation`.
6. Include the issue key in both branch name and commit message.

Commit example:

~~~bash
git switch -c feature/PAY-123-add-validation
git add .
git commit -m "PAY-123 Add payment validation"
git push -u origin feature/PAY-123-add-validation
~~~

### 18.3. Part B — Connect Jira Software

1. Create a reciprocal Application Link between Bitbucket and Jira.
2. Choose appropriate OAuth authentication.
3. Verify link status.
4. Confirm user holds Browse Projects and View Development Tools.
5. Open issue `PAY-123`.
6. Confirm branch/commit appear in the Development panel after syncing.

If development data is missing, check issue keys in commits, Jira permissions, and link-back.

### 18.4. Part C — Connect Bamboo

1. Create an Application Link between Bitbucket and Bamboo.
2. Create a global linked repository pointing to `payments-api`.
3. Create Bamboo plan `PAY-COREBUILDS`.
4. Configure default branch or plan branch checkout.
5. Add build/test tasks suited to the sample app.
6. Choose trigger on repository changes.
7. Run a test build.
8. Confirm build status and test summary appear on the Bitbucket commit.
9. Create a PR to test PR build/plan branch behavior.

The build key for Required Builds can be `PAY-COREBUILDS`.

### 18.5. Part D — Connect Jenkins Instead of Bamboo

1. Install a compatible Atlassian Bitbucket Server Integration plugin.
2. Create a dedicated HTTP access token for Jenkins integration.
3. Add the Bitbucket instance in Jenkins Configure System.
4. Test connection.
5. Register the Jenkins consumer and create the Application Link per plugin instructions.
6. Create a Pipeline job with `Jenkinsfile` or Multibranch Pipeline.
7. Choose Bitbucket Server SCM and enable push/PR triggers.
8. Confirm the webhook was created in the repository.
9. Push a new commit and observe the Jenkins build.
10. Check build status on the commit/PR in Bitbucket.

Example Jenkins folder/job build key can be `PAY/COREBUILDS`.

### 18.6. Part E — Required Builds Merge Check

1. Select active CI.
2. Verify Bamboo 7.1+ or Jenkins plugin 2.0.0+.
3. Confirm build status arrived on the latest commit.
4. Confirm build status includes the right `parent` key.
5. Open Repository settings → Required builds.
6. Add build key `PAY-COREBUILDS` or `PAY/COREBUILDS`.
7. Select target branch `main`.
8. Save merge check.
9. Create a PR and inspect mergeability status.

### 18.7. Part F — Pass/Fail Verification

**Scenario 1: Build Fails**

- Introduce an intentional test failure.
- Push branch.
- Confirm CI receives webhook.
- Confirm build status reports `FAILED`.
- Confirm PR cannot merge due to Required Builds.

**Scenario 2: Build Passes**

- Fix the test.
- Push a new commit.
- Confirm build status reports `SUCCESSFUL` on the latest commit.
- Confirm the merge check clears.
- Complete review and merge PR per policy.

### 18.8. Lab Report Template

~~~text
Bitbucket version: ...
Jira version: ...
Bamboo version: ...
Jenkins version/plugin: ...
Application Links: PASS / FAIL
Authentication mode: OAuth / OAuth with impersonation / plugin consumer
Jira issue development panel: PASS / FAIL
Branch and commit issue-key linking: PASS / FAIL
CI repository checkout: PASS / FAIL
Push webhook trigger: PASS / FAIL
Pull Request trigger: PASS / FAIL
Build status on commit: PASS / FAIL
Build status on PR: PASS / FAIL
Test summary visible: PASS / FAIL
Required Builds merge check: PASS / FAIL
Failing build blocks merge: PASS / FAIL
Successful build allows next merge checks: PASS / FAIL
Root cause and remediation: ...
Final result: COMPLETE / BLOCKED
~~~

## 19. Integration Handover Checklist

### Application Links and Authentication

- [ ] Verified Base URLs for Bitbucket, Jira, and Bamboo/Jenkins.
- [ ] DNS, TLS, reverse proxy, and firewalls operate in all needed directions.
- [ ] Reciprocal Application Link created when full integration is needed.
- [ ] OAuth mode matches userbase.
- [ ] OAuth 2.0 used only when both product versions support it.
- [ ] No Trusted Applications or Basic Access on unsupported AppLinks versions.
- [ ] Jenkins plugin consumer flow follows exact plugin docs.
- [ ] AppLinks diagnostics/Test connection passed.

### Jira

- [ ] Issue keys included in branches/commits/PRs per convention.
- [ ] Users hold Browse Projects and View Development Tools.
- [ ] Jira Application Link works bidirectionally.
- [ ] Development panel displays branches, commits, and PRs.
- [ ] Jira workflow permissions remain enforced.

### Bamboo/Jenkins

- [ ] Linked repository points to exact Bitbucket project/repository.
- [ ] CI holds permission to check out source.
- [ ] SSH/HTTPS authentication verified.
- [ ] Webhook triggers fire on push.
- [ ] Pull Request triggers/discovery work.
- [ ] Build status reports against exact commit SHA.
- [ ] Test summaries and build URLs display cleanly.
- [ ] Jenkins plugin/version or Bamboo version confirmed compatible.

### Pull Request Policy

- [ ] Required Builds holds exact build key.
- [ ] Build status includes `parent` key.
- [ ] Required Builds covers intended protected target branches.
- [ ] Failing builds block merging.
- [ ] Passing builds still satisfy approvals/tasks/other checks.
- [ ] Owner and process exist to update build keys if jobs/plans rename.

### Security and Operations

- [ ] Tokens/consumer secrets stored in credential stores.
- [ ] Token scopes and permissions follow least privilege.
- [ ] Tokens have owners, expirations, and rotation schedules.
- [ ] Webhook endpoints enforce HTTPS and access controls.
- [ ] Logs never contain tokens, shared secrets, or credentials.
- [ ] Monitoring tracks Application Links, webhook deliveries, and CI status.
- [ ] Owners assigned for troubleshooting Bitbucket, Jira, Bamboo, and Jenkins.

## 20. Key Takeaways

- Bitbucket Data Center manages Git/PRs; Jira manages issues; Bamboo or Jenkins executes CI/CD.
- Application Links establish trust/auth; webhooks emit events; build statuses return CI results to commits.
- Full Jira integration requires reciprocal links; users still need permissions in both Jira and Bitbucket.
- OAuth authentication suits apps with separate userbases; OAuth with impersonation requires two Atlassian apps sharing the same userbase.
- OAuth 2.0 support depends on product versions: Jira 11.2+, Bitbucket 10.1+, Bamboo 12.0+ per reviewed docs.
- Bamboo receives push/branch events and reports build statuses automatically once linked repositories are configured properly.
- The Jenkins Atlassian Bitbucket Server Integration plugin creates webhooks and reports build statuses; follow the plugin's dedicated consumer/Application Link flow.
- Required Builds needs Bamboo 7.1+ or Jenkins Bitbucket Integration plugin 2.0.0+.
- Required Builds must match exact CI build keys; custom build statuses need the `parent` field.
- Bitbucket Data Center 11.0 build status REST API requires `REPO_READ`; webhook creation requires `REPO_ADMIN`; OAuth2 apps cannot call this build status resource.
- Build statuses must target exact commit SHAs and come only from authorized CI identities.
- Merge checks protect PRs; passing builds do not replace approvals, task resolution, or other checks.
- Never treat an Application Link showing Connected as proof that the entire workflow works; test issues, checkouts, webhooks, statuses, and PR merges end-to-end.

## Official References

The sources below were reviewed on December 15, 2026. Pick documentation matching your exact running product versions; `latest` pages may describe menus or features differing from older releases.

- [Atlassian — Integrated CI/CD, Bitbucket Data Center 10.5](https://confluence.atlassian.com/bitbucketserver105/integrated-ci-cd-1904481759.html)
- [Atlassian — Link Bitbucket with Jira, Bitbucket Data Center 10.3](https://confluence.atlassian.com/bitbucketserver103/link-bitbucket-with-jira-1822721863.html)
- [Atlassian — Integrating with development tools using AppLinks, Jira Software Data Center 11.2](https://confluence.atlassian.com/adminjiraserver112/integrating-with-development-tools-using-app-links-1688896460.html)
- [Atlassian — Link Atlassian applications to work together, Application Links](https://confluence.atlassian.com/applinks/link-atlassian-applications-to-work-together-785449117.html)
- [Atlassian — OAuth security for application links](https://confluence.atlassian.com/applinks/oauth-security-for-application-links-774045732.html)
- [Atlassian — Application Links version matrix](https://confluence.atlassian.com/applinks/application-links-version-matrix-779174762.html)
- [Atlassian — Application Links diagnostics](https://confluence.atlassian.com/applinks/application-links-diagnostics-790630384.html)
- [Atlassian — Troubleshoot Application Links](https://confluence.atlassian.com/applinks/troubleshoot-application-links-779160796.html)
- [Atlassian — Link Bitbucket with Bamboo, Bitbucket Data Center 10.4](https://confluence.atlassian.com/bitbucketserver104/link-bitbucket-with-bamboo-1822592144.html)
- [Atlassian — Link your CI server, Bitbucket Data Center 10.0](https://confluence.atlassian.com/bitbucketserver100/link-your-ci-server-1680279432.html)
- [Atlassian — Bamboo integration, Bitbucket Data Center](https://confluence.atlassian.com/bitbucketserver/bamboo-integration-776639871.html)
- [Atlassian — Bitbucket Data Center integration, Bamboo Data Center](https://confluence.atlassian.com/bamboo/bitbucket-data-center-779302738.html)
- [Jenkins — Atlassian Bitbucket Server Integration plugin](https://plugins.jenkins.io/atlassian-bitbucket-server-integration/)
- [Jenkins — Bitbucket Server integration](https://www.jenkins.io/solutions/bitbucketserver/)
- [Atlassian — Checks for merging pull requests, Bitbucket Data Center 11.0](https://confluence.atlassian.com/bitbucketserver/checks-for-merging-pull-requests-776640039.html)
- [Atlassian Developer — Build status and deployments REST API, Bitbucket Data Center 11.0](https://developer.atlassian.com/server/bitbucket/rest/v1100/api-group-builds-and-deployments/)
- [Atlassian Developer — Repository and webhook REST API, Bitbucket Data Center 11.0](https://developer.atlassian.com/server/bitbucket/rest/v1100/api-group-repository/)
- [Atlassian — HTTP access tokens, Bitbucket Data Center 11.0](https://confluence.atlassian.com/bitbucketserver/http-access-tokens-939515499.html)
- [Atlassian — Troubleshooting Jira integration with Bitbucket](https://confluence.atlassian.com/bitbucketserverkb/troubleshooting-jira-integration-779171834.html)
- [Atlassian — Bitbucket Data Center 11.0 release notes](https://confluence.atlassian.com/bitbucketserver/bitbucket-data-center-release-notes-872139866.html)