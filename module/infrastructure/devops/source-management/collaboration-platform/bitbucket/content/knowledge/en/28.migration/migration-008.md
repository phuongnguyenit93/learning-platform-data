# Updating Remotes, Tokens, Webhooks, CI, and Jira Links

After moving Bitbucket to a new server, a new workspace, or Bitbucket Cloud, repositories may already exist at the destination, yet the team's work is not finished. Developer machines may push to the old remote; CI may check out the old URL; bot tokens may lack permissions; webhooks still call old endpoints; Jira stops receiving branch, commit, and pull request updates. These connections typically live outside Git data and therefore must be inventoried, updated, and tested separately.

This lesson guides you through completing post-migration connections: **Git remotes, SSH/HTTP credentials, access tokens, webhooks, CI/CD, runners, build statuses, and Jira Application Links**. Workflows are organized around three scenarios: moving Bitbucket Data Center to a new server; transferring repositories between two Bitbucket Cloud workspaces; and moving Bitbucket Server/Data Center to Cloud via Bitbucket Cloud Migration Assistant (BCMA). Each path has a different migrated data scope.

This lesson belongs to the **Migration** chapter of the **COLLABORATION_BITBUCKET** module. Learners apply these tasks in a development collaboration system spanning Git repositories, branches, pull requests, code reviews, merge checks, Bitbucket Pipelines, runners, webhooks, and Jira. **Bitbucket Pipelines is Bitbucket Cloud's CI/CD service; Bitbucket Data Center integrates CI with Bamboo, Jenkins, or other CI servers via REST/API.** Do not conflate the two models when planning.

> **Operational Principle:** treat migration as repointing the entire development chain. Repositories are only one link; remotes, credentials, webhooks, CI, and Jira must all point to the new destination, hold proper permissions, and be verified through real operations.

## 1. Learning Objectives

After this lesson, learners will be able to:

1. Distinguish moving Data Center to another server, moving Cloud workspaces, and moving Data Center to Cloud.
2. Read new clone URLs and identify HTTPS versus SSH.
3. Update `origin`, `upstream`, and other Git remotes while preserving the working tree.
4. Distinguish Bitbucket base URL, SSH base URL, SSH port, and context path.
5. Plan verification for SSH keys, host fingerprints, HTTP access tokens, and API credentials.
6. Create new tokens following least privilege, switch integrations, then revoke old tokens.
7. Inventory webhooks at project/repository levels, URLs, events, secrets, and receiving endpoints.
8. Update Bamboo/Jenkins/CI servers for Data Center or Pipelines variables/runners for Cloud.
9. Verify build statuses, deployment credentials, runner labels, and build agents.
10. Re-establish Jira Application Links, OAuth, and verify bidirectional integration.
11. Locate leftover URLs in submodules, scripts, manifests, documentation, and Git LFS.
12. Execute cutover in sequence, run post-migration tests, and handle rollback.

## 2. Identify the Exact Migration Type

Before replacing URLs or recreating tokens, identify the source and destination. Features and configuration types differ between Data Center and Cloud.

| Scenario | Primary Items Transferred | Items Requiring Verification/Reconfiguration |
| --- | --- | --- |
| **Data Center → Data Center, new server** | Bitbucket home, database, plugins, and configurations may move via physical move process | Base URL, SSH base URL/port, reverse proxy, database connection, Jira links, CI endpoints, external integrations |
| **Cloud workspace A → workspace B** | Repository is transferred to new workspace; new workspace ID may change URL | Groups/grants, project settings, deployment variables, workspace variables, workspace SSH keys, runners, and local remotes |
| **Server/Data Center → Cloud via BCMA** | Git history and many pull request fields; users selected per migration plan | Webhooks, build statuses, merge checks, default reviewers, branch policies/settings, app data, SSH keys, secrets, LFS, submodules, and permissions audited per migration report |

### 2.1. Data Center Moving to a New Server

This is typically a single-instance move. Atlassian describes a general process covering migration preparation, moving data, moving installation, and updating `BITBUCKET_HOME`; if the database is exported/imported, `bitbucket.properties` must be updated to point to the new database. Keeping the database/home and full configuration intact allows many tokens, webhooks, and application data to carry over, though endpoints, certificates, networking, and real credentials still require verification upon startup.

### 2.2. Cloud Workspace Moving to Another Workspace

A new workspace with a different ID changes the repository URL. Once repository transfer completes, Bitbucket updates URLs server-side; local clones and automation still must update remotes. Atlassian notes deployment variables are not transferred during the workspace-to-workspace process; groups, permissions, project settings, and workspace settings such as SSH keys, runners, and workspace variables must be configured at the destination.

### 2.3. Data Center Moving to Cloud

BCMA can transfer Git repository information and certain pull request details. However, BCMA does not transfer all settings and integrations. Atlassian's post-migration documentation requires creating groups/grants, adding default reviewers, configuring branch permissions, merge checks, webhooks, and reconnecting Jira. Git LFS content and URLs in `.gitmodules` require manual handling per guidance.

### 2.4. Use the Migration Report Instead of Assumptions

With BCMA, read the **pre-migration report** for each migration plan; review warnings/errors and selected objects. Scope can change by tool version, workspace type, and migration options. With Cloud workspace transfers, review Atlassian's post-migration task list. Do not assume a setting transferred merely because the repository appeared at the destination.

## 3. Pre-Cutover Inventory

Build an inventory with owners, sources, targets, authentication methods, and verification steps. An unowned connection is often forgotten.

| Category | Data to Record | Example |
| --- | --- | --- |
| Git remotes | Repo, remote name, old URL, new URL, protocol | `origin`, `upstream`, HTTPS/SSH |
| SSH | User keys, repository access keys, host fingerprint, SSH port/base URL | Developer laptop, deployment key |
| Tokens | Token owner/scope, permissions, expiry, integration consumer | CI bot, deployment bot, REST client |
| Webhooks | Project/repository, event list, endpoint, secret owner, receiver owner | Jenkins, chat notification, deployment service |
| CI/CD | CI server URL, checkout URL, credentials, triggers, build status callback | Bamboo, Jenkins, custom CI |
| Pipelines Cloud | `bitbucket-pipelines.yml`, variables, deployment environments, runner labels | Workspace/repo/deployment settings |
| Jira | Jira URL, Bitbucket URL, Application Links, OAuth, user mapping | Jira DC, Jira Cloud |
| Other URLs | `.gitmodules`, Git LFS, scripts, badges, package registries, docs | Submodules, artifact stores |

### 3.1. Collect Remotes from Developers and Automation

- Run `git remote -v` in every important clone.
- Check `origin`, `upstream`, remotes for forks, and remotes used for mirroring.
- Search for old Bitbucket URLs in pipeline YAML, Jenkinsfiles, Bamboo Specs, deployment scripts, container build files, and documentation.
- Check Git submodules and Git LFS.
- Pull the list of jobs/agents checking out from the CI server.

### 3.2. Verify Permissions and Freeze

Before cutover:

1. Announce move timing and when pushes to source stop.
2. Define who is permitted to write to the target during testing.
3. Close or restrict writes at the source during final sync.
4. Record final commits and migration reports.
5. Keep source read-only or runbook-restricted during the transition period.
6. Confirm backup/recovery points and the rollback decision owner.

Do not let both source and target accept free writes concurrently without a bidirectional sync strategy. That easily creates two diverging development histories.

## 4. Determine New Clone URLs

Always copy the URL from the **Clone** button on the destination repository. Do not piece URLs together by guesswork because project keys, workspace IDs, context paths, SSH ports, and clone paths may differ.

### 4.1. Common URL Formats

| Platform | HTTPS | SSH |
| --- | --- | --- |
| Bitbucket Data Center | `https://bitbucket.example.com/scm/PROJ/repo.git` | `ssh://git@bitbucket.example.com:7999/PROJ/repo.git` |
| Bitbucket Cloud | `https://bitbucket.org/workspace/repo.git` | `git@bitbucket.org:workspace/repo.git` |

These are formatting examples. Actual clone URLs may differ depending on server, reverse proxy, project key, and SSH settings.

### 4.2. Base URL and SSH Base URL in Data Center

**Bitbucket base URL** is the root URL Bitbucket uses for links generated outside the current request, such as email notifications. System Admins set it under **Administration → Settings → Server settings → Base URL**.

**SSH base URL** and SSH port are configured separately for Git SSH. When SSH base URL is unset, Bitbucket uses the host of the base URL with the SSH port. With non-standard ports, URLs typically take the form `ssh://git@host:port/PROJECT/repo.git`.

Post-migration, verify both:

- Base URL uses HTTPS and the public hostname users access.
- SSH base URL uses the hostname/port exposed by the load balancer or port forwarding.
- SSH enabled, SSH port, and firewall rules.
- Whether the new server's host fingerprint is distributed/verified securely.

### 4.3. Context Path

If Data Center uses a context path such as `/bitbucket`, configure `server.context-path` in `shared/bitbucket.properties`, and update the base URL and reverse proxy. Application Links created before changing the context path must be recreated using the new URL. **SSH clone URLs do not carry a context path**; the SSH endpoint and port are configured separately.

## 5. Update Local Git Remotes

There is no need to re-clone solely because a hostname or workspace ID changed. You can keep the working tree and update the remote URL.

### 5.1. Inspect Current Remotes

~~~bash
git remote -v
git remote get-url --all origin
git status --short
~~~

Check working tree state before changing URLs. Commit or stash unfinished work per team workflow; changing a remote does not automatically save or sync local files.

### 5.2. Update `origin`

~~~bash
git remote set-url origin https://bitbucket.org/new-workspace/payment-api.git
git remote -v
~~~

SSH example:

~~~bash
git remote set-url origin git@bitbucket.org:new-workspace/payment-api.git
git remote -v
~~~

For Data Center, use the exact URL provided by the Clone button, e.g.:

~~~bash
git remote set-url origin https://git.example.com/scm/PAY/payment-api.git
~~~

### 5.3. Update Multiple Remotes

If a repository uses a fork workflow, `upstream` may point to the source repository while `origin` points to the personal fork. Update each remote by role:

~~~bash
git remote set-url origin <URL-new-fork>
git remote set-url upstream <URL-new-main-repository>
git remote -v
~~~

Do not point both `origin` and `upstream` to the same URL if workflows still depend on forks.

### 5.4. Verify Connectivity Before Pushing

~~~bash
git ls-remote origin
git fetch origin --prune
git branch -vv
~~~

Check that branches/tags are present and upstream tracking is accurate. Then push an authorized test branch; do not use `git push --force` to test connectivity. To test write access, create a dedicated branch and delete it afterward.

### 5.5. Update CI Checkout URLs

Replace remote URLs in:

- Jenkins job/folder/shared library configurations.
- Bamboo plan/repository configurations and Specs.
- Scripts invoking `git clone`, `git fetch`, or `git submodule update`.
- Container builds, deployment scripts, and automation running outside CI.

After editing, run a test build on a safe branch and confirm the job fetches the right repository/branch/commit.

## 6. SSH Keys and Host Fingerprints

Distinguish two SSH key types:

1. **User/client SSH key:** public key bound to a user or repository access key, used to authenticate the actor performing Git operations.
2. **Server host key/fingerprint:** identifies the SSH server, letting clients verify they are connecting to the right endpoint.

### 6.1. After Moving a Data Center Server

- If it is the exact same instance moved intact, user keys may persist in data; still verify permissions and authentication.
- If creating a new instance, importing repositories, or moving to Cloud, do not assume key mappings transfer automatically.
- Register public keys on new accounts/targets per policy.
- Verify new host fingerprints over a trusted admin channel before accepting them.
- Update `known_hosts` per guidance; never disable host key checking to bypass errors.

### 6.2. Test SSH

~~~bash
ssh -T git@bitbucket.org
git ls-remote git@bitbucket.org:new-workspace/payment-api.git
~~~

For Data Center, substitute host and port per the SSH clone URL. Bitbucket's SSH server is not an interactive shell SSH; the goal is verifying Git authentication and repository authorization.

### 6.3. CI and Deployment Keys

Inspect deploy keys/repository access keys, workspace SSH keys, and keys in CI credential stores. Name them by consumer, owner, and environment; avoid sharing one private key across unrelated pipelines.

## 7. HTTP Access Tokens and API Credentials

Tokens are credentials with access rights. Migration is the right time to review scopes, owners, and expiries, then replace tokens as needed.

### 7.1. Bitbucket Data Center

Data Center supports HTTP access tokens for users, projects, and repositories:

- Personal tokens work for Git over HTTPS or REST API.
- Project/repository tokens grant rights at team/repository scope, suitable for integrations.
- Tokens cannot sign in to the web UI.
- Project/repository tokens can use Bearer authentication; check version guidance when using Git LFS.
- Once an expiry is set on a token, its expiration date cannot be edited after creation.

Atlassian recommends **one token per integration** so it can be revoked individually if a credential leaks or an integration retires.

### 7.2. Bitbucket Cloud

Cloud provides scoped access token types, such as workspace-level and repository-level access tokens, alongside user credentials. Pick the token type matching the consumer and needed permissions; do not use a single personal token as a long-term credential across all CI jobs.

### 7.3. Safe Token Transition Workflow

1. Inventory existing tokens: name, owner, scope, consumer, expiry, and storage location.
2. Verify whether the target supports the corresponding token type.
3. Create new tokens at the target with least privilege.
4. Update tokens in the secret manager/CI credential store.
5. Run Git fetch/clone, REST API, or deployment tests.
6. Monitor logs and confirm integrations use the new tokens.
7. Revoke old tokens once all consumers have switched.
8. Record expiration dates and owners of the new tokens.

Never record tokens in command history, remote URLs, repositories, pipeline YAML, tickets, or logs. If a token was ever committed to Git or sent over chat, treat it as compromised and rotate immediately.

### 7.4. HTTP Token Example for Git

For a Data Center personal token, Git may prompt for username and accept the token as password:

~~~text
HTTPS remote: https://git.example.com/scm/PAY/payment-api.git
Username: account-name
Password: <personal-http-access-token>
~~~

For project/repository tokens, follow the authentication method supported by your version's docs; do not assume tokens of every scope share Basic Auth. A Bearer header example for REST/API:

~~~bash
curl -H "Authorization: Bearer <TOKEN>" \
  https://git.example.com/rest/api/latest/projects/PAY/repos/payment-api
~~~

The `TOKEN` string above is a dummy placeholder for illustration, not a usable token.

## 8. Secret Stores and Credential Mapping

Tokens may reside in many places outside Bitbucket:

- Jenkins Credentials, folder credentials, or credential bindings.
- Bamboo shared credentials and plan variables.
- Bitbucket Cloud workspace/repository/deployment variables.
- Vault, AWS Secrets Manager, Azure Key Vault, or internal secret managers.
- Kubernetes Secrets, runner environments, and deployment platforms.
- Developer credential helpers/keychains.

Build a mapping table:

| Consumer | Old Credential | Target Credential | Required Scope | Owner |
| --- | --- | --- | --- | --- |
| Jenkins checkout | DC HTTP token | Target token | Read repository | CI owner |
| Release pipeline | Deployment token | New token | Deploy staging/prod per environment | Release owner |
| Webhook receiver | Webhook secret | Synced/rotated secret | Verify payload | Integration owner |
| Jira integration | Application Link/OAuth | New Link/OAuth | Read development data | Jira + Bitbucket admins |

When rotating secrets, replace the value in the secret manager first, test the consumer, then revoke the old credential. Do not leave old and new tokens coexisting indefinitely.

## 9. Webhooks: URLs, Events, and Secrets

Webhooks allow Bitbucket to send events to a CI server or external service on pushes, pull requests, and selected events. A webhook has a URL, event subscriptions, and optional authentication.

### 9.1. Webhook Inventory

In Data Center, webhooks can be created at project or repository level; project-level webhooks are inherited by repositories in the project. Therefore, inspect both levels to avoid omissions or duplicate webhooks.

Inventory each webhook:

- Project/repository scope.
- Selected event types.
- Old endpoint URL and new endpoint URL.
- HTTP auth or webhook secret.
- Receiver's TLS certificate/CA.
- Receiver owner.
- Expected response and error monitoring method.

### 9.2. Data Center Webhook Security

Atlassian supports securing webhooks via secret tokens or Basic Authentication. When a secret is set, requests are signed with HMAC (default HMAC-SHA256) and sent with the `X-Hub-Signature` header. The receiver must recompute HMAC over the raw request body with the same secret and compare signatures.

~~~text
X-Hub-Signature: sha256=<HMAC-SHA256-signature>
~~~

Always use HTTPS. Never log secrets or full Authorization headers. Receivers should compare signatures in constant time, guard against replay per application design, and handle duplicate payloads idempotently.

### 9.3. Post-Migration

- If an endpoint changed hostname/path, update the webhook URL at the target.
- If the receiver rotates its secret, coordinate secret rotation on both sides.
- If the endpoint stayed the same, still check TLS, allowlists, DNS, and auth.
- With BCMA, webhooks are not migrated to Cloud by the assistant; recreate them per the post-migration runbook.
- With Cloud workspace transfers, inspect and confirm every webhook at the target instead of assuming they transferred automatically.

### 9.4. Prevent Duplicate Events

If both source and target fire webhooks during cutover, CI may run builds/deployments twice. Steps:

1. Pick a time to disable source webhooks or pause consumers.
2. Create/configure webhooks at target.
3. Send a test event or push to a test branch.
4. Confirm the receiver processes exactly one event.
5. Switch traffic and disable source webhooks per plan.

## 10. CI/CD in Bitbucket Data Center

Bitbucket Data Center integrates **Bamboo or Jenkins** via Application Links and supported integrations/plugins. Other CI servers can post build information to Bitbucket via REST API.

### 10.1. What Needs Updating

- Repository clone URLs and credentials.
- Webhook trigger endpoints.
- Build plan/job source configurations.
- Build status/reporting callback URLs.
- CI-to-Bitbucket Application Links/OAuth.
- Agent/runner network access and certificate trust.
- Shared libraries, build scripts, and submodule URLs.
- Deployment credentials, artifact registries, and package registries.
- Environment variables, secure variables, and service accounts.

### 10.2. Bamboo/Jenkins

After Data Center moves:

1. Check the Application Link between Bitbucket and the CI server.
2. Check that the CI server calls the right Bitbucket base URL.
3. Update repository URLs in each plan/job or source control config.
4. Update HTTP tokens/SSH credentials in the credential store.
5. Check webhook triggers and build status callbacks.
6. Run a test build, open Builds/Build Status in Bitbucket, and confirm commits/PRs show results.

Atlassian states Integrated CI/CD for Data Center supports Bamboo and Jenkins; other CI tools can integrate via REST resources. Fixing only the webhook URL is insufficient for build statuses and log/artifact links to appear properly in Bitbucket.

### 10.3. Do Not Confuse with Bitbucket Pipelines

**Bitbucket Pipelines is Bitbucket Cloud's CI/CD.** In Data Center, pipelines may run on Bamboo/Jenkins/custom CI, lacking the same `bitbucket-pipelines.yml` and Cloud runners model.

When migrating from Data Center to Cloud, choose one of two paths:

- Keep using Bamboo/Jenkins/custom CI and repoint connections to Cloud.
- Move workflows to Bitbucket Pipelines by redesigning steps, caches, artifacts, deployments, variables, and runners. This is a CI/CD migration effort, not merely copying YAML or auto-migrating every build plan.

## 11. Bitbucket Pipelines and Runners After Cloud Migration

### 11.1. Pipeline File and Settings

The `bitbucket-pipelines.yml` file lives inside the Git repository, so its contents move with the repository if the repository transfers cleanly. However, variables, credentials, runner registrations, and workspace-level settings are managed outside the file and must be checked and configured in the target workspace.

### 11.2. Variable Scopes

| Scope | Reach | What to Check |
| --- | --- | --- |
| Workspace | Shared across repositories in workspace | Recreate/reconcile in new workspace |
| Repository | Scoped to one repository | Verify existence, permissions, and values |
| Deployment | Bound to deployment environment | Atlassian notes deployment variables do not transfer in Cloud workspace-to-workspace transfers |
| Secured | Sensitive values masked | Create or replace with new secrets; secured variables can only be replaced/deleted, not edited directly |

Atlassian documents precedence when names collide as Pipeline → Deployment → Repository → Workspace. Record variable names, scopes, and consumers; never export plaintext secrets into inventory files.

### 11.3. Runners

Bitbucket Cloud provides **repository runners** and **workspace runners**:

- A repository runner executes only for a single repository.
- A workspace runner can serve multiple repositories in a workspace.

After switching workspaces:

1. Check which runners are in use.
2. Install/register runners at the new workspace/repository.
3. Verify runner labels in `bitbucket-pipelines.yml`.
4. Update network egress, proxies, allowlists, certificates, and access to private registries.
5. Check concurrency/queues and capacity.
6. Run test pipelines on every required runner type.

Do not treat an intact pipeline file as proof that runners work.

### 11.4. Secrets and Deployment Variables

Secured variables are encrypted and masked in build logs; Atlassian notes secured variables can only be replaced or deleted. During migration, create new values in the right scope and run controlled test deployments. Never place tokens directly in `bitbucket-pipelines.yml`.

## 12. Jira Links and Application Links

Bitbucket can link to Jira Data Center or Jira Cloud. Migration can change hostnames, base URLs, userbases, OAuth credentials, or platforms; check links on both sides.

### 12.1. Data Center ↔ Jira Data Center

Full integration requires a **bidirectional Application Link**:

- Bitbucket has a link pointing to Jira.
- Jira has a link pointing back to Bitbucket.
- Authentication modes match on both ends.
- Users have permissions to view related data.

If Jira or Bitbucket URLs change, check Application Links. If Jira reports the application offline and offers a Relocate option, confirm the new URL and run the relocation wizard; if Bitbucket's context path changed, Atlassian requires recreating Application Links with the new URL.

### 12.2. Bitbucket Data Center ↔ Jira Cloud

Bitbucket Data Center documentation supports linking to Jira Cloud via Application Links and OAuth. If Bitbucket sits behind a firewall, evaluate application tunnels; if not using a tunnel, the endpoint needs valid HTTPS/certificates and the firewall must permit connections per current Atlassian IPs/domains.

### 12.3. Bitbucket Cloud ↔ Jira

After moving Data Center to Cloud, reconnect the workspace to Jira per instructions for Jira Data Center or Jira Cloud respectively. Do not assume an old Data Center AppLink automatically works in Cloud.

### 12.4. Verify Jira Integration

- Commit messages include issue keys such as `PAY-123`.
- Jira issues display branch, commit, pull request, and build/deployment information.
- Users have appropriate Jira permissions to view the development panel.
- Issue/repository links open the right new host.
- Smart Commits/issue transitions work per policy.
- OAuth/Application Link authentication succeeds without errors.

Bitbucket Data Center begins scanning commit messages for issue keys on the first push after an Application Link is created; data may take time to appear.

## 13. Other URLs and Links to Find Post-Migration

Git remotes and webhooks are not the only URLs in the system.

| Location | Example | Resolution |
| --- | --- | --- |
| `.gitmodules` | Submodule URL | Update URL then run `git submodule sync` |
| Git LFS | LFS endpoint and object store | Reconfigure LFS and migrate objects if needed |
| Pipeline/Jenkinsfile | Clone URL, REST URL, API endpoint | Update and run test build |
| README/docs | Clone badges, links, instructions | Fix URLs and notify team |
| Deployment scripts | Git/API/package endpoints | Update secrets and endpoints |
| Container/package registry | Registry URL, credentials | Test login/pull/push |
| Web application | Webhook receiver URL | Check DNS, TLS, allowlist, and auth |
| Jira/Confluence | Application Links, issue links | Recreate/relocate and test |
| Monitoring | Health checks, log collectors | Update endpoints/labels |

### 13.1. Git Submodules

If `.gitmodules` still points to the old source, cloning the main repository may succeed while `git submodule update --init --recursive` fails or checks out code from the old source.

~~~bash
git config -f .gitmodules --get-regexp url
git submodule sync --recursive
git submodule update --init --recursive
~~~

After fixing `.gitmodules`, commit that change and verify all members/CI use the new URL.

### 13.2. Git LFS

In BCMA, Git LFS content requires manual migration per Atlassian guidance. After setting up LFS in Cloud, verify:

~~~bash
git lfs env
git lfs fetch --all
git lfs fsck
~~~

Run in a test repository or controlled plan; confirm the new LFS endpoint holds required objects before retiring the old source.

## 14. Recommended Cutover Sequence

A migration with many consumers should transition in phases:

1. **Inventory:** gather remotes, tokens, webhooks, CI, Jira, and external URLs.
2. **Prepare target:** configure base URL, SSH, permissions, projects, groups, and integration endpoints.
3. **Provision credentials:** create new tokens/SSH keys/webhook secrets and store in secret manager.
4. **Configure integrations:** update CI, webhook receivers, Jira Application Links, and Pipelines.
5. **Freeze source writes:** lock final commits and prevent simultaneous writes to source and target.
6. **Update remotes:** distribute target clone URLs and instructions to developers/automation.
7. **Validate:** Git clone/fetch/push, webhooks, CI builds/statuses, Jira development panel.
8. **Switch traffic:** update DNS/proxies or direct usage to the new target.
9. **Monitor:** watch for auth failures, failed webhooks, failed builds, and Jira link issues.
10. **Retire source:** retire source only once owners confirm all consumers switched and the rollback window closes.

~~~mermaid
flowchart TD
    A["Inventory connections"] --> B["Prepare target URLs and access"]
    B --> C["Create target tokens and secrets"]
    C --> D["Reconfigure webhook, CI and Jira"]
    D --> E["Freeze source writes"]
    E --> F["Update remotes and automation"]
    F --> G["Run acceptance tests"]
    G --> H{"All integrations pass?"}
    H -->|No| I["Fix target or rollback by runbook"]
    I --> G
    H -->|Yes| J["Switch users and traffic to target"]
    J --> K["Monitor and retire source after approval"]
~~~

## 15. Runbook: Updating Remotes and Verifying Developers

Example of a team moving repository `payment-api` from an old Data Center to a new Cloud workspace.

### Pre-Cutover

- Record final commit SHA on source.
- Confirm target has all branches/tags/commits.
- Confirm permissions and branch restrictions.
- Prepare HTTPS tokens or SSH keys at target.
- Announce new URL to the team.

### In Local Clone

~~~bash
git status --short
git remote -v
git remote set-url origin git@bitbucket.org:new-workspace/payment-api.git
git remote -v
git ls-remote origin
git fetch origin --prune
git branch -vv
~~~

### Final Checks

1. Compare main branch commit SHA against migration report.
2. Check out needed branches and verify upstream tracking.
3. Push a test branch if authorized.
4. Create a test PR if permitted by migration plan.
5. Confirm no further pushes go to the old source.

## 16. Runbook: Rotating CI Tokens

Example where Jenkins used an old personal HTTP token to check out code.

1. Create a new token at target, preferring a project/repository token or dedicated service identity.
2. Grant Read only if the job only checks out; grant needed extra rights if the job makes API calls.
3. Set expiry and record owner/consumer.
4. Update Jenkins Credentials via secret manager or admin UI.
5. Run a checkout/test job.
6. Confirm logs do not expose the token.
7. Revoke the old token.

~~~text
Credential name: bitbucket-payment-api-read
Owner: team-ci
Scope: repository payment-api / read
Consumer: Jenkins folder payments
Expiry: per policy
Rotation contact: ci-oncall
~~~

Do not treat the sample credential name as a secret. Real tokens never appear in this file.

## 17. Runbook: Recreating Webhooks

1. Open the target repository/project.
2. Create a webhook with the new receiver URL.
3. Select the exact event types needed by CI/receiver.
4. Create or sync the webhook secret via secret manager.
5. Update the receiver to verify `X-Hub-Signature`.
6. Check TLS certificates and network routes.
7. Send a test push/PR event on a test branch.
8. Inspect receiver logs and confirm the payload was processed once.
9. Disable source webhooks per cutover plan.

If the webhook receiver changed domains, check DNS, firewall allowlists, proxies, rate limits, and certificate chains. Never use unencrypted HTTP for webhooks carrying sensitive payloads/credentials.

## 18. Runbook: Reconnecting CI/CD

### Data Center

- Recreate/verify Application Links between Bitbucket and Bamboo/Jenkins.
- Fix checkout URLs and credentials.
- Fix webhook triggers and callback/build status URLs.
- Check agent network connectivity to the new Bitbucket.
- Check artifact/deployment endpoints.
- Run a test build and confirm build statuses display on commits/PRs.

### Cloud Pipelines

- Check `bitbucket-pipelines.yml` and runner labels.
- Recreate required workspace variables and deployment variables.
- Check repository variables; replace secured secrets per policy.
- Register workspace/repository runners at the right scope.
- Check runner labels, architecture, images, networking, and proxies.
- Run a test pipeline on a safe branch.
- Check deployment environments and deploy permissions.

## 19. Runbook: Reconnecting Jira

### Data Center

1. Check Bitbucket base URL and Jira URL.
2. Open Application Links in Bitbucket and Jira.
3. Use Relocate or recreate links depending on scenario.
4. Check bidirectional links and authentication modes.
5. Check OAuth connections.
6. Push a commit with a test issue key.
7. Confirm Jira's Development panel shows branches/commits/PRs/builds.

### Cloud

1. Choose the guide to connect Bitbucket Cloud with Jira Cloud or Jira Data Center.
2. Grant necessary admin rights to connect.
3. Configure Application Link/OAuth per the product pair's instructions.
4. Verify users have permission to view development information.
5. Check issue keys, commits, branches, PRs, and build statuses.

## 20. Post-Migration Test Matrix

| Scenario | Expected Outcome | Evidence |
| --- | --- | --- |
| Local clone via HTTPS | Authentication succeeds | `git ls-remote` |
| Local clone via SSH | Host fingerprint and user key valid | `ssh -T`, `git ls-remote` |
| Fetch branches/tags | Accurate refs at target | `git fetch`, `git branch -a` |
| Push test branch | Allowed per policy | Commit/branch at target |
| Push to protected branch | Blocked per branch permissions | Server response |
| CI checkout token | New token has right scope | Masked CI job log |
| REST API token | API returns data matching rights | API response |
| Webhook push event | Receiver receives event once | Receiver log/event ID |
| Webhook PR event | Payload and signature valid | HMAC validation log |
| CI trigger | Job runs from target repo | Build ID/commit SHA |
| Build status | Result attaches to right commit/PR | Bitbucket Builds panel |
| Cloud Pipelines | YAML runs on right runner label | Pipeline run |
| Deployment | Uses target environment secrets | Deployment log |
| Jira issue key | Issue shows development activity | Jira Development panel |
| AppLink/OAuth | Both apps communicate | Application Links status |
| Submodule | Clone/init succeeds | `git submodule update` |
| Git LFS | Objects fetch and integrity passes | `git lfs fsck` |
| Old source | No unplanned writes | Audit/source access log |

## 21. Troubleshooting

| Symptom | Common Cause | Resolution |
| --- | --- | --- |
| `repository not found` | Wrong remote URL/project key/workspace ID or missing permission | Re-copy Clone URL and check permissions |
| HTTPS 401/403 | Token expired, wrong scope, or user lacks permission | Create new token with least privilege and update credential |
| SSH `Permission denied (publickey)` | Public key not registered at target or wrong account | Check key mapping and SSH enabled |
| SSH host key warning | Endpoint host fingerprint changed | Verify fingerprint via admin channel before updating `known_hosts` |
| SSH connects on wrong port | SSH base URL/port/firewall not updated | Check Clone URL and SSH settings |
| Clone URL contains wrong context path | Bad Base URL/context path or reverse proxy | Check `server.context-path`, Base URL, and proxy |
| Webhook does not reach receiver | Old URL, DNS/firewall/TLS, or receiver down | Send test event and inspect delivery/receiver logs |
| Webhook signature invalid | Mismatched secrets or body modified | Sync secrets and verify raw-body HMAC |
| Webhook receives events twice | Source and target both active | Disable old source per cutover plan, handle idempotency |
| Jenkins/Bamboo fails checkout | Old credential/remote URL | Update SCM URL and credential store |
| Build runs but status missing | Bad AppLink/plugin/callback or build status API | Check CI integration and callback URL |
| Pipeline cannot find runner | Runner unregistered or wrong label | Register runner and match labels |
| Pipeline deploys to wrong environment | Missing deployment variables or environment mapping | Recreate variables and check deployment config |
| Secured variable cannot be edited | Cloud only allows replace/delete | Create new value then update consumer |
| Jira does not show commits/PRs | One-way AppLink/OAuth, old URL, or missing permission | Check both sides, authentication, and View Development Tools |
| Jira reports application offline | Jira/Bitbucket URL moved | Use Relocate or recreate Application Link |
| Issue key unrecognized | Commit message lacks key or link created afterward | Push test commit with issue key after creating link |
| Submodule checkout fails | `.gitmodules` still points to old source | Fix URL and run `git submodule sync` |
| Missing LFS objects | LFS content outside migration assistant | Migrate objects and check LFS endpoint |
| Build agent cannot reach target | Firewall, proxy, CA, or DNS | Test network from the agent/runner itself |

### Diagnostic Order

~~~text
1. Identify migration type and source/target platforms.
2. Copy the new clone URL directly from target.
3. Check DNS, TLS, proxy, context path, and SSH port.
4. Check local remotes and credentials.
5. Check user/group/repository permissions.
6. Check token scope, expiry, and consumer credential store.
7. Check webhook URL, events, secret, and receiver logs.
8. Check CI SCM URL, triggers, build status, and runners.
9. Check bidirectional Jira Application Links/OAuth.
10. Check submodules, LFS, and external URLs.
11. Save evidence and retire source only upon owner approval.
~~~

## 22. Hands-On Exercise 1: Switching Local Remotes

**Context:** repository `inventory-api` moved from old Data Center to Cloud workspace `platform-team`.

Execute:

1. Run `git status --short` and save working tree state.
2. Run `git remote -v`.
3. Obtain HTTPS or SSH Clone URL from the new repository.
4. Run `git remote set-url origin <NEW_URL>`.
5. Run `git ls-remote origin`.
6. Run `git fetch origin --prune`.
7. Compare branches/tags and commit SHAs.
8. Push a test branch if authorized.

**Deliverables:** new remote, output confirming secrets removed, reconciled commit SHAs, and test push result.

## 23. Hands-On Exercise 2: Rotating Tokens and Webhooks

**Context:** Jenkins and a webhook receiver are using old Bitbucket endpoints/tokens.

1. Inventory tokens, webhook URLs, event subscriptions, and owners.
2. Create a new token at target with Read repository permission.
3. Update Jenkins Credentials.
4. Create a target webhook with the receiver endpoint and new secret.
5. Verify receiver validates `X-Hub-Signature`.
6. Run a test Jenkins build using a new commit.
7. Confirm the webhook triggers only one build.
8. Revoke old token and disable source webhook once owner confirms.

**Deliverables:** token/consumer table, secret-masked test logs, webhook event, and build status.

## 24. Hands-On Exercise 3: Completing Jira and Cloud Pipelines

**Context:** team moved Data Center to Cloud; Jira remains Jira Cloud.

1. Review BCMA migration report and list of non-migrated webhook/build settings.
2. Connect the Bitbucket Cloud workspace to Jira Cloud per current documentation.
3. Verify issue keys in a test commit.
4. Recreate required workspace/repository/deployment variables.
5. Register new runners and verify labels in pipeline YAML.
6. Run a build/test pipeline on a test branch.
7. Check deployment environments and secret scopes.
8. Confirm Jira's Development panel shows branches/commits/PRs.

**Deliverables:** Application Link/OAuth status, pipeline run, runner status, and Jira issue test.

## 25. Self-Check Questions

1. **Why is migration not finished once repositories appear at the target?** Because remotes, credentials, webhooks, CI, and Jira are independent connections requiring transition.
2. **What are the three migration types in this lesson?** DC to new server, Cloud workspace to another workspace, and Server/DC to Cloud.
3. **Where do you obtain the new clone URL?** From the Clone button of the target repository.
4. **What command updates a remote URL?** `git remote set-url`.
5. **Does changing a remote delete the working tree?** No; however, it also does not save uncommitted local changes.
6. **Why inspect `upstream`?** Fork workflows may use `origin` for the fork and `upstream` for the main repository.
7. **What is the Bitbucket base URL used for?** It is the root URL for links generated outside requests, such as email notifications.
8. **Is the SSH base URL identical to the web base URL?** No; SSH base URL/port is configured separately.
9. **Does the SSH clone URL include the context path?** No; SSH uses a separate endpoint/port.
10. **How do SSH user keys and host keys differ?** User keys authenticate the user; host keys verify the server.
11. **What are Data Center HTTP access tokens used for?** Git HTTPS and REST API, not web UI login.
12. **Should one token be shared across multiple integrations?** No; use one token per integration.
13. **Which authentication method do Data Center project/repository tokens support?** Per docs, Bearer authentication; verify version and Git LFS compatibility.
14. **Why should new tokens have small scopes?** Limits blast radius if a credential leaks.
15. **What components make up a webhook?** Event subscriptions, endpoint URL, and optional authentication.
16. **How do Data Center webhook secrets sign payloads?** HMAC-SHA256 by default and the `X-Hub-Signature` header.
17. **Why disable source webhooks after cutover?** Prevents the same event from triggering two consumers/builds.
18. **Which CI products does Data Center integrate with under Integrated CI/CD?** Bamboo and Jenkins; other CIs can use the REST API.
19. **Which platform does Bitbucket Pipelines belong to?** Bitbucket Cloud.
20. **Where does `bitbucket-pipelines.yml` reside?** Inside the repository under version control.
21. **Are deployment variables transferred during Cloud workspace transfer?** Atlassian states they are not transferred; record and recreate them.
22. **What scopes exist for Cloud runners?** Repository runners and workspace runners.
23. **Does BCMA migrate webhooks?** No; recreate them post-migration.
24. **Does BCMA migrate build statuses and merge checks?** Per current lists, these repository settings are not migrated.
25. **Does BCMA migrate Git LFS content?** Manual migration is required per guidance.
26. **Why must `.gitmodules` be updated?** Submodule URLs do not update automatically when a repository moves.
27. **What does a bidirectional Application Link mean?** Both Bitbucket and Jira link to each other for full integration.
28. **When Jira reports an Application Link offline after URL change, what should you do?** Verify URL/network and use Relocate or recreate the link depending on scenario.
29. **When does Jira start scanning commit messages for issue keys?** Starting on the first push after the Application Link is created.
30. **When can the source be retired?** When owners confirm all remotes, tokens, webhooks, CI, Jira, and development workflows operate at the target.

## 26. Migration Completion Checklist

**Scope and Inventory**

- [ ] Clearly identified source/target and migration type.
- [ ] Read BCMA pre-migration report or Cloud workspace transfer checklist if applicable.
- [ ] Inventoried remotes, tokens, SSH, webhooks, CI, Jira, and external URLs.
- [ ] Locked source writes and final commit SHAs.

**Git and Credentials**

- [ ] Base URL, context path, reverse proxy, and SSH base URL/port accurate.
- [ ] Developer remotes and CI checkout URLs point to target.
- [ ] SSH user keys bound to right accounts at target.
- [ ] Host fingerprints verified securely.
- [ ] New tokens have least-privilege scope, owner, and expiry.
- [ ] CI/secret managers use new credentials.
- [ ] Old tokens revoked once transition completes.

**Webhooks and CI/CD**

- [ ] Webhooks created at right project/repository scope.
- [ ] Event subscriptions and endpoints accurate.
- [ ] Webhook secrets/HMAC verified.
- [ ] Source and target no longer trigger duplicate builds simultaneously.
- [ ] Bamboo/Jenkins AppLinks or CI REST integrations work.
- [ ] Build statuses attach to right commits/PRs.
- [ ] Cloud Pipelines variables and deployment environments verified.
- [ ] Workspace/repository runners registered with matching labels.

**Jira and Links**

- [ ] Jira Application Links/OAuth recreated or relocated.
- [ ] Bidirectional links and authentication modes valid.
- [ ] Issue keys, branches, commits, PRs, and builds appear in Jira.
- [ ] `.gitmodules`, Git LFS, registry, and deployment URLs updated.

**Acceptance and Closing Migration**

- [ ] Clone/fetch/push tests succeed.
- [ ] Webhook test receives exactly one event.
- [ ] CI/Pipelines build and deployment tests succeed.
- [ ] Branch restrictions/merge checks and reviewer settings verified.
- [ ] Team received announcement of new URLs and usage instructions.
- [ ] Owner, rollback window, and source retirement criteria defined.

## 27. Official Atlassian References Cross-Checked

1. [Migrating Bitbucket Data Center to another server — Bitbucket Data Center 10.1](https://confluence.atlassian.com/bitbucketserver101/migrating-bitbucket-data-center-to-another-server-1721011373.html) — moving home/database/installation, `BITBUCKET_HOME`, and `bitbucket.properties`.
2. [Specify the Bitbucket base URL — Bitbucket Data Center 10.1](https://confluence.atlassian.com/bitbucketserver101/specify-the-bitbucket-base-url-1721011544.html) — base URL and email links.
3. [Change Bitbucket's context path — Bitbucket Data Center 10.1](https://confluence.atlassian.com/bitbucketserver101/change-bitbucket-s-context-path-1721011591.html) — `server.context-path`, proxy, AppLinks, and SSH URL.
4. [Enable SSH access to Git repositories — Bitbucket Data Center 10.1](https://confluence.atlassian.com/bitbucketserver101/enable-ssh-access-to-git-repositories-1721011696.html) — SSH keys, SSH base URL, and port.
5. [HTTP access tokens — Bitbucket Data Center 11.0](https://confluence.atlassian.com/bitbucketserver/http-access-tokens-939515499.html) — personal/project/repository tokens, scopes, and authentication.
6. [Managing HTTP access tokens — Bitbucket Data Center 10.1](https://confluence.atlassian.com/bitbucketserver101/managing-http-access-tokens-1721011870.html) — editing/deleting tokens and expiry policies.
7. [Manage webhooks — Bitbucket Data Center 10.2](https://confluence.atlassian.com/bitbucketserver102/manage-webhooks-1791787843.html) — event URLs, project/repository webhooks, and HMAC secrets.
8. [Integrate your CI/CD pipeline — Bitbucket Data Center 10.3](https://confluence.atlassian.com/bitbucketserver103/integrate-your-ci-cd-pipeline-1822722435.html) — Bamboo/Jenkins and integrated CI/CD.
9. [Link your CI server — Bitbucket Data Center 10.3](https://confluence.atlassian.com/bitbucketserver103/link-your-ci-server-1822722437.html) — Application Links and build statuses.
10. [Link Bitbucket with Jira — Bitbucket Data Center 11.0](https://confluence.atlassian.com/bitbucketserver/link-bitbucket-with-jira-776640408.html) — Jira Data Center/Cloud, Application Links, and OAuth.
11. [Troubleshooting Jira Integration](https://confluence.atlassian.com/bitbucketserverkb/troubleshooting-jira-integration-779171834.html) — bidirectional links and Relocate when URLs change.
12. [Cloud migration methods for Bitbucket](https://support.atlassian.com/migration/docs/cloud-migration-methods-for-bitbucket/) — BCMA and migration limits.
13. [What gets migrated with Bitbucket Cloud Migration Assistant](https://support.atlassian.com/migration/docs/what-gets-migrated-with-bitbucket-cloud-migration-assistant/) — migrated/non-migrated data, Git LFS, submodules, and repository settings.
14. [After migrating to Bitbucket Cloud](https://support.atlassian.com/migration/docs/after-migrating-to-bitbucket-cloud/) — groups, permissions, webhooks, merge checks, Jira, and local remotes.
15. [Migrate a Bitbucket Cloud workspace to another workspace](https://support.atlassian.com/bitbucket-cloud/kb/how-to-migrate-a-bitbucket-cloud-workspace-to-another-workspace/) — workspace ID, deployment variables, runners, SSH keys, and local remotes.
16. [Variables and secrets — Bitbucket Cloud](https://support.atlassian.com/bitbucket-cloud/docs/variables-and-secrets/) — workspace/repository/deployment variables and secured variables.
17. [Runners — Bitbucket Cloud](https://support.atlassian.com/bitbucket-cloud/docs/runners/) — workspace runners and repository runners.

*Version and Scope Note:* Content cross-checked against Atlassian documentation on **15/12/2026**. Data Center pages currently reflect 10.1–11.0 depending on feature; Cloud migration guidance and workspace-transfer behavior may change by BCMA version, workspace type, and migration plan. With BCMA, always read the latest pre-migration report and "What gets migrated" page prior to cutover. Never place real tokens, private keys, webhook secrets, or passwords in labs, Git, manifests, or logs. Do not retire the source before owners confirm Git, webhooks, CI, and Jira work at the target.
